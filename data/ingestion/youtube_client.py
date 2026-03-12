"""
data/ingestion/youtube_client.py
──────────────────────────────────
Sole interface to the YouTube Data API v3.
Handles authentication, pagination, quota-aware fetching,
and client-side date filtering.

Quota cost summary (default MAX_PAGES=4):
  • videos.list   → 1 unit/call  × 4 pages  =  4 units
  • channels.list → 1 unit/call  × ~4 calls =  ~4 units (batched 50/call)
  Total: ~8–12 units per full run (well within 10,000/day limit)
"""

import logging
import time
from datetime import datetime, timedelta, timezone

from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from config import settings

logger = logging.getLogger(__name__)

# YouTube API category ID for Science & Technology = 28
_PARTS_VIDEO = "snippet,statistics,contentDetails"
_PARTS_CHANNEL = "snippet,statistics"
_MAX_RESULTS_PER_PAGE = 50  # API maximum


def build_service():
    """
    Build and return an authenticated YouTube API v3 service resource.

    Returns:
        googleapiclient.discovery.Resource
    """
    logger.info("Building YouTube API service client…")
    service = build(
        "youtube",
        "v3",
        developerKey=settings.YOUTUBE_API_KEY,
        cache_discovery=False,
    )
    logger.info("YouTube API service client ready.")
    return service


def fetch_trending_videos(
    service,
    region_code: str = None,
    category_id: str = None,
    max_pages: int = None,
) -> list[dict]:
    """
    Fetch the most popular videos from the YouTube trending chart.

    Uses `videos.list` with chart="mostPopular" — costs 1 quota unit per page.
    Paginates via nextPageToken up to `max_pages`.

    Note: The mostPopular chart does NOT support publishedAfter/Before filters.
    Date filtering is applied client-side in filter_by_publish_date().

    Args:
        service:     Authenticated YouTube service resource.
        region_code: ISO 3166-1 alpha-2 code (e.g. "US").
        category_id: YouTube video category ID string (e.g. "28" for Tech).
        max_pages:   Maximum pages to fetch (50 videos each).

    Returns:
        List of raw video item dicts from the API response.
    """
    region_code = region_code or settings.TRENDING_REGION_CODE
    category_id = category_id or settings.YOUTUBE_CATEGORY_ID
    max_pages = max_pages if max_pages is not None else settings.MAX_PAGES

    all_videos: list[dict] = []
    next_page_token = None
    pages_fetched = 0
    units_used = 0

    logger.info(
        "Fetching trending videos | region=%s | category=%s | max_pages=%d",
        region_code, category_id, max_pages,
    )

    while pages_fetched < max_pages:
        try:
            request = service.videos().list(
                part=_PARTS_VIDEO,
                chart="mostPopular",
                regionCode=region_code,
                videoCategoryId=category_id,
                maxResults=_MAX_RESULTS_PER_PAGE,
                pageToken=next_page_token,
            )
            response = request.execute()
            units_used += 1

        except HttpError as exc:
            if exc.resp.status == 403:
                logger.warning(
                    "YouTube API quota exceeded or forbidden (HTTP 403). "
                    "Stopping pagination and returning %d videos collected so far.",
                    len(all_videos),
                )
                break
            else:
                logger.error("YouTube API error (HTTP %d): %s", exc.resp.status, exc)
                raise

        items = response.get("items", [])
        all_videos.extend(items)
        pages_fetched += 1
        logger.info(
            "  Page %d/%d fetched — %d videos on page, %d total so far.",
            pages_fetched, max_pages, len(items), len(all_videos),
        )

        next_page_token = response.get("nextPageToken")
        if not next_page_token:
            logger.info("No more pages available from the API.")
            break

        # Be polite to the quota — small sleep between pages
        time.sleep(0.5)

    logger.info(
        "Trending video fetch complete. Total videos: %d | Quota units used: %d",
        len(all_videos), units_used,
    )
    return all_videos


def fetch_channel_details(service, channel_ids: list[str]) -> dict[str, dict]:
    """
    Fetch subscriber count and channel creation date for a list of channel IDs.

    Batches requests in groups of 50 (API maximum per call).
    Costs 1 quota unit per batch call.

    Args:
        service:     Authenticated YouTube service resource.
        channel_ids: List of YouTube channel ID strings.

    Returns:
        Dict mapping channel_id → {subscriber_count: int, channel_created_at: str}
    """
    unique_ids = list(set(channel_ids))
    result: dict[str, dict] = {}
    batch_size = 50

    logger.info("Fetching details for %d unique channels…", len(unique_ids))

    for i in range(0, len(unique_ids), batch_size):
        batch = unique_ids[i : i + batch_size]
        try:
            response = service.channels().list(
                part=_PARTS_CHANNEL,
                id=",".join(batch),
                maxResults=batch_size,
            ).execute()
        except HttpError as exc:
            logger.error(
                "Error fetching channel details for batch %d: %s", i // batch_size + 1, exc
            )
            raise

        for item in response.get("items", []):
            cid = item["id"]
            stats = item.get("statistics", {})
            snippet = item.get("snippet", {})
            result[cid] = {
                "subscriber_count": int(stats.get("subscriberCount", 0)),
                "channel_created_at": snippet.get("publishedAt", ""),
            }

        logger.info(
            "  Channel batch %d fetched — %d/%d channels resolved.",
            i // batch_size + 1, len(result), len(unique_ids),
        )
        time.sleep(0.3)

    logger.info("Channel details fetch complete. %d channels resolved.", len(result))
    return result


def filter_by_publish_date(videos: list[dict], days: int = None) -> list[dict]:
    """
    Filter a list of raw video items to those published within the last `days` days.

    The mostPopular chart endpoint doesn't support date range filters natively,
    so we apply this filter client-side against snippet.publishedAt.

    Args:
        videos: Raw video item dicts from the API.
        days:   Number of days to look back (inclusive). Defaults to DAYS_LOOKBACK.

    Returns:
        Filtered list of video dicts.
    """
    days = days if days is not None else settings.DAYS_LOOKBACK
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)

    filtered = []
    for video in videos:
        published_str = video.get("snippet", {}).get("publishedAt", "")
        if not published_str:
            continue
        try:
            published_dt = datetime.fromisoformat(published_str.replace("Z", "+00:00"))
            if published_dt >= cutoff:
                filtered.append(video)
        except ValueError:
            logger.warning("Could not parse publishedAt '%s' — skipping video.", published_str)

    logger.info(
        "Date filter: %d/%d videos published within the last %d days.",
        len(filtered), len(videos), days,
    )
    return filtered
