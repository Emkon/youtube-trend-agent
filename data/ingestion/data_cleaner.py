"""
data/ingestion/data_cleaner.py
────────────────────────────────
Transforms raw YouTube API JSON blobs into flat, typed Python dicts
ready for a Google Sheet row, then assembles a clean DataFrame.

Column schema (must match Google Sheet header exactly):
  video_id | title | channel_id | channel_name | publish_date |
  view_count | like_count | subscriber_count | channel_age_days |
  tags | description_snippet | fetched_at
"""

import logging
from datetime import datetime, timezone

import pandas as pd

logger = logging.getLogger(__name__)

# Ordered column names — must stay in sync with sheets_writer.py HEADER
COLUMNS = [
    "video_id",
    "title",
    "channel_id",
    "channel_name",
    "publish_date",
    "view_count",
    "like_count",
    "subscriber_count",
    "channel_age_days",
    "tags",
    "description_snippet",
    "fetched_at",
]

# ── Topic keyword map ─────────────────────────────────────────────────────────
# Used by analytics/compute.py to derive a topic from title/tags.
# Keys are topic labels; values are keyword substrings (case-insensitive).
TOPIC_KEYWORDS: dict[str, list[str]] = {
    "Python": ["python"],
    "AI / Machine Learning": ["artificial intelligence", "machine learning", "deep learning", "neural network", " ai ", "llm", "gpt", "chatgpt", "gemini", "claude"],
    "Data Science": ["data science", "data analysis", "pandas", "numpy", "jupyter", "tableau", "power bi", "excel"],
    "Web Development": ["web dev", "javascript", "typescript", "react", "next.js", "vue", "angular", "html", "css", "node", "django", "flask", "fastapi"],
    "Cloud & DevOps": ["aws", "azure", "gcp", "google cloud", "docker", "kubernetes", "devops", "terraform", "ci/cd"],
    "Cybersecurity": ["cybersecurity", "hacking", "ethical hack", "penetration test", "security"],
    "Mobile Dev": ["android", "ios", "flutter", "swift", "kotlin", "react native"],
    "Blockchain & Web3": ["blockchain", "web3", "crypto", "nft", "solidity", "ethereum"],
    "Programming Fundamentals": ["programming", "coding", "algorithm", "data structure", "leetcode", "interview"],
    "Tech News & Reviews": ["tech news", "review", "unboxing", "gadget", "iphone", "samsung", "laptop"],
}


def _safe_int(value, default: int = 0) -> int:
    """Safely convert a value to int, returning default on failure."""
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _channel_age_days(channel_created_at: str) -> int:
    """Compute the number of days from channel creation date to today (UTC)."""
    if not channel_created_at:
        return 0
    try:
        created_dt = datetime.fromisoformat(channel_created_at.replace("Z", "+00:00"))
        delta = datetime.now(timezone.utc) - created_dt
        return max(0, delta.days)
    except ValueError:
        return 0


def clean_video_record(raw_video: dict, channel_details: dict) -> dict:
    """
    Transform one raw YouTube API video item into a flat dict matching COLUMNS.

    Args:
        raw_video:       Single item dict from videos.list API response.
        channel_details: Mapping of channel_id → {subscriber_count, channel_created_at}
                         from youtube_client.fetch_channel_details().

    Returns:
        Flat dict with keys matching COLUMNS. Missing/disabled stats default to 0/"N/A".
    """
    snippet = raw_video.get("snippet", {})
    statistics = raw_video.get("statistics", {})

    video_id: str = raw_video.get("id", "")
    channel_id: str = snippet.get("channelId", "")

    # Channel details (may be absent if channel fetch partially failed)
    ch_info = channel_details.get(channel_id, {})
    subscriber_count = _safe_int(ch_info.get("subscriber_count", 0))
    channel_age = _channel_age_days(ch_info.get("channel_created_at", ""))

    # Tags — join into a pipe-separated string for sheet compatibility
    tags_list = snippet.get("tags", [])
    tags_str = " | ".join(tags_list[:20]) if tags_list else "N/A"

    # Description — truncate to first 200 chars
    description = snippet.get("description", "")
    description_snippet = description[:200].replace("\n", " ").strip() if description else "N/A"

    return {
        "video_id": video_id,
        "title": snippet.get("title", "N/A"),
        "channel_id": channel_id,
        "channel_name": snippet.get("channelTitle", "N/A"),
        "publish_date": snippet.get("publishedAt", "N/A"),
        "view_count": _safe_int(statistics.get("viewCount", 0)),
        "like_count": _safe_int(statistics.get("likeCount", 0)),
        "subscriber_count": subscriber_count,
        "channel_age_days": channel_age,
        "tags": tags_str,
        "description_snippet": description_snippet,
        "fetched_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
    }


def build_dataframe(records: list[dict]) -> pd.DataFrame:
    """
    Convert cleaned record dicts to a deduplicated, sorted DataFrame.

    Args:
        records: List of dicts from clean_video_record().

    Returns:
        pandas DataFrame with columns matching COLUMNS, sorted by view_count desc.
    """
    if not records:
        logger.warning("build_dataframe called with empty records list.")
        return pd.DataFrame(columns=COLUMNS)

    df = pd.DataFrame(records, columns=COLUMNS)

    # Deduplicate on video_id, keeping the first occurrence
    before = len(df)
    df = df.drop_duplicates(subset="video_id", keep="first")
    after = len(df)
    if before != after:
        logger.info("Deduplicated %d duplicate video(s).", before - after)

    # Coerce numeric columns
    for col in ("view_count", "like_count", "subscriber_count", "channel_age_days"):
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0).astype(int)

    df = df.sort_values("view_count", ascending=False).reset_index(drop=True)
    logger.info("DataFrame built: %d rows × %d columns.", len(df), len(df.columns))
    return df


def derive_topic(title: str, tags: str) -> str:
    """
    Derive a topic label for a video based on its title and tags.
    Used by analytics/compute.py.

    Returns the first matching topic from TOPIC_KEYWORDS, or "Other Tech".
    """
    text = f"{title} {tags}".lower()
    for topic, keywords in TOPIC_KEYWORDS.items():
        if any(kw in text for kw in keywords):
            return topic
    return "Other Tech"
