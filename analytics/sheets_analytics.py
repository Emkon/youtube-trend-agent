"""
analytics/sheets_analytics.py
──────────────────────────────
Writes the analytics summary dict to the 'Analytics' tab
in the same Google Spreadsheet.
"""

import logging

import gspread

logger = logging.getLogger(__name__)

ANALYTICS_TAB_NAME = "Analytics"


def ensure_analytics_tab(spreadsheet: gspread.Spreadsheet) -> gspread.Worksheet:
    """
    Create or clear the 'Analytics' worksheet.

    Returns:
        gspread.Worksheet (empty, ready to write).
    """
    try:
        ws = spreadsheet.worksheet(ANALYTICS_TAB_NAME)
        logger.info("Found existing '%s' tab — clearing it.", ANALYTICS_TAB_NAME)
        ws.clear()
    except gspread.exceptions.WorksheetNotFound:
        logger.info("Creating '%s' tab.", ANALYTICS_TAB_NAME)
        ws = spreadsheet.add_worksheet(title=ANALYTICS_TAB_NAME, rows=500, cols=10)
    return ws


def _df_to_rows(df) -> list[list]:
    """Convert a DataFrame to a list of lists (header + data)."""
    header = list(df.columns)
    rows = df.astype(str).values.tolist()
    return [header] + rows


def write_analytics(spreadsheet: gspread.Spreadsheet, summary: dict) -> None:
    """
    Write the full analytics summary to the 'Analytics' tab.
    Each section is separated by a blank row and preceded by a bold-like label row.

    Args:
        spreadsheet: The open gspread.Spreadsheet object.
        summary:     Dict returned by compute.compile_analytics_summary().
    """
    ws = ensure_analytics_tab(spreadsheet)

    all_rows: list[list] = []

    def section(title: str, rows: list[list]) -> None:
        """Append a labeled section block."""
        all_rows.append([f"=== {title} ==="])
        all_rows.extend(rows)
        all_rows.append([])  # blank separator row

    # ── Overview ──────────────────────────────────────────────────────────────
    mtt = summary["most_trending_topic"]
    mwv = summary["most_watched_video"]

    section("OVERVIEW", [
        ["Total Videos Analyzed", str(summary["total_videos"])],
        ["Total Views (all videos)", f"{summary['total_views']:,}"],
        [],
        ["Most Trending Topic", mtt["topic"]],
        ["  Total Views in Topic", f"{mtt['total_views']:,}"],
        ["  Video Count in Topic", str(mtt["video_count"])],
        [],
        ["Most Watched Video", mwv["title"]],
        ["  Channel", mwv["channel_name"]],
        ["  Views", f"{mwv['view_count']:,}"],
        ["  Likes", f"{mwv['like_count']:,}"],
        ["  Published", mwv["publish_date"]],
        ["  Topic", mwv["topic"]],
    ])

    # ── Most Popular Channel by Topic ─────────────────────────────────────────
    section(
        "MOST POPULAR CHANNEL BY TOPIC",
        _df_to_rows(summary["most_popular_channel_by_topic"]),
    )

    # ── Longest-Established Popular Channel by Topic ──────────────────────────
    section(
        "LONGEST-ESTABLISHED POPULAR CHANNEL BY TOPIC",
        _df_to_rows(summary["longest_existing_popular_channel"]),
    )

    # ── Top Videos by Engagement Ratio ────────────────────────────────────────
    section(
        "TOP VIDEOS BY ENGAGEMENT RATIO (Likes/Views)",
        _df_to_rows(summary["engagement_ratio"]),
    )

    # ── Top Channels: Views per Subscriber ────────────────────────────────────
    section(
        "TOP CHANNELS BY VIEWS PER SUBSCRIBER",
        _df_to_rows(summary["views_per_subscriber"]),
    )

    # ── Topic Views Summary ───────────────────────────────────────────────────
    section(
        "TOPIC VIEWS SUMMARY",
        _df_to_rows(summary["topic_views_summary"]),
    )

    # ── Write all rows in one batch call ─────────────────────────────────────
    logger.info(
        "Writing %d rows to '%s' tab…", len(all_rows), ANALYTICS_TAB_NAME
    )
    ws.update(
        range_name=f"A1",
        values=all_rows,
        value_input_option="USER_ENTERED",
    )
    logger.info("Analytics tab updated successfully.")
