"""
analytics/compute.py
──────────────────────
All pandas aggregations. Reads the 'Raw Data' tab from Google Sheets
and computes every required analytic, returning a structured summary dict
consumed by sheets_analytics, pdf_report, pptx_report, and email_sender.
"""

import logging

import gspread
import pandas as pd

from data.ingestion.data_cleaner import derive_topic

logger = logging.getLogger(__name__)

RAW_TAB_NAME = "Raw Data"
_NUMERIC_COLS = ["view_count", "like_count", "subscriber_count", "channel_age_days"]


# ── Data Loading ─────────────────────────────────────────────────────────────

def load_raw_data(spreadsheet: gspread.Spreadsheet) -> pd.DataFrame:
    """
    Read the 'Raw Data' worksheet into a pandas DataFrame.
    Coerces numeric columns and adds a derived 'topic' column.

    Returns:
        DataFrame with all raw data rows + 'topic' column.

    Raises:
        ValueError: If the 'Raw Data' tab is empty or missing.
    """
    logger.info("Loading raw data from Google Sheet…")
    try:
        ws = spreadsheet.worksheet(RAW_TAB_NAME)
    except gspread.exceptions.WorksheetNotFound:
        raise ValueError(
            f"'{RAW_TAB_NAME}' tab not found in the spreadsheet. "
            "Run Phase 1 (data ingestion) first."
        )

    records = ws.get_all_records()
    if not records:
        raise ValueError(
            f"'{RAW_TAB_NAME}' tab is empty. Run Phase 1 (data ingestion) first."
        )

    df = pd.DataFrame(records)
    logger.info("Loaded %d rows from '%s' tab.", len(df), RAW_TAB_NAME)

    # Coerce numeric columns
    for col in _NUMERIC_COLS:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0).astype(int)

    # Derive topic from title + tags
    df["topic"] = df.apply(
        lambda row: derive_topic(
            str(row.get("title", "")),
            str(row.get("tags", "")),
        ),
        axis=1,
    )

    logger.info("Derived 'topic' column. Topic distribution:\n%s", df["topic"].value_counts().to_string())
    return df


# ── Individual Analytics ──────────────────────────────────────────────────────

def most_trending_topic(df: pd.DataFrame) -> dict:
    """
    Return the topic with the highest total view count.

    Returns:
        {topic, total_views, video_count}
    """
    grouped = (
        df.groupby("topic")
        .agg(total_views=("view_count", "sum"), video_count=("video_id", "count"))
        .reset_index()
        .sort_values("total_views", ascending=False)
    )
    top = grouped.iloc[0]
    result = {
        "topic": top["topic"],
        "total_views": int(top["total_views"]),
        "video_count": int(top["video_count"]),
    }
    logger.info("Most trending topic: %s (%d views)", result["topic"], result["total_views"])
    return result


def most_popular_channel_by_topic(df: pd.DataFrame) -> pd.DataFrame:
    """
    For each topic, find the channel with the highest total views.

    Returns:
        DataFrame: [topic, channel_name, total_views, video_count]
        sorted by topic and total_views descending.
    """
    grouped = (
        df.groupby(["topic", "channel_name"])
        .agg(total_views=("view_count", "sum"), video_count=("video_id", "count"))
        .reset_index()
    )
    # Keep only the top channel per topic
    top_per_topic = (
        grouped.sort_values("total_views", ascending=False)
        .groupby("topic")
        .first()
        .reset_index()
        [["topic", "channel_name", "total_views", "video_count"]]
        .sort_values("total_views", ascending=False)
    )
    logger.info("Most popular channels computed for %d topics.", len(top_per_topic))
    return top_per_topic


def longest_existing_popular_channel_by_topic(df: pd.DataFrame) -> pd.DataFrame:
    """
    For each topic, find the channel with the most channel_age_days
    among those whose total views exceed the 25th percentile.

    Returns:
        DataFrame: [topic, channel_name, channel_age_days, total_views]
        sorted by channel_age_days descending.
    """
    # Compute per-channel stats
    channel_stats = (
        df.groupby(["topic", "channel_name"])
        .agg(
            total_views=("view_count", "sum"),
            channel_age_days=("channel_age_days", "max"),
        )
        .reset_index()
    )

    # Filter to channels above the 25th percentile of total views within their topic
    def filter_popular(group):
        threshold = group["total_views"].quantile(0.25)
        return group[group["total_views"] >= threshold]

    popular = channel_stats.groupby("topic", group_keys=False).apply(filter_popular)

    # For each topic, pick the channel with the highest channel_age_days
    top_oldest = (
        popular.sort_values("channel_age_days", ascending=False)
        .groupby("topic")
        .first()
        .reset_index()
        [["topic", "channel_name", "channel_age_days", "total_views"]]
        .sort_values("channel_age_days", ascending=False)
    )
    logger.info("Longest-established popular channels computed for %d topics.", len(top_oldest))
    return top_oldest


def most_watched_video(df: pd.DataFrame) -> dict:
    """
    Return the single video with the highest view count regardless of subscriber count.

    Returns:
        Dict with keys: video_id, title, channel_name, view_count, like_count,
        subscriber_count, publish_date, topic
    """
    row = df.loc[df["view_count"].idxmax()]
    result = {
        "video_id": str(row.get("video_id", "")),
        "title": str(row.get("title", "")),
        "channel_name": str(row.get("channel_name", "")),
        "view_count": int(row.get("view_count", 0)),
        "like_count": int(row.get("like_count", 0)),
        "subscriber_count": int(row.get("subscriber_count", 0)),
        "publish_date": str(row.get("publish_date", "")),
        "topic": str(row.get("topic", "")),
    }
    logger.info("Most watched video: '%s' (%d views)", result["title"], result["view_count"])
    return result


def engagement_ratio(df: pd.DataFrame, top_n: int = 15) -> pd.DataFrame:
    """
    Compute like-to-view ratio per video and return top_n results.

    Returns:
        DataFrame: [title, channel_name, view_count, like_count, engagement_ratio]
        sorted by engagement_ratio descending.
    """
    subset = df[df["view_count"] > 0].copy()
    subset["engagement_ratio"] = (subset["like_count"] / subset["view_count"]).round(4)
    top = (
        subset[["title", "channel_name", "view_count", "like_count", "engagement_ratio"]]
        .sort_values("engagement_ratio", ascending=False)
        .head(top_n)
        .reset_index(drop=True)
    )
    logger.info("Engagement ratio computed for top %d videos.", len(top))
    return top


def views_per_subscriber(df: pd.DataFrame, top_n: int = 10) -> pd.DataFrame:
    """
    Compute views-per-subscriber per channel and return top_n results.
    Only considers channels with subscriber_count > 0.

    Returns:
        DataFrame: [channel_name, total_views, subscriber_count, views_per_subscriber]
        sorted by views_per_subscriber descending.
    """
    channel_df = (
        df[df["subscriber_count"] > 0]
        .groupby("channel_name")
        .agg(
            total_views=("view_count", "sum"),
            subscriber_count=("subscriber_count", "max"),
        )
        .reset_index()
    )
    channel_df["views_per_subscriber"] = (
        channel_df["total_views"] / channel_df["subscriber_count"]
    ).round(2)
    top = (
        channel_df.sort_values("views_per_subscriber", ascending=False)
        .head(top_n)
        .reset_index(drop=True)
    )
    logger.info("Views-per-subscriber computed for top %d channels.", len(top))
    return top


def topic_views_summary(df: pd.DataFrame) -> pd.DataFrame:
    """
    Aggregate total views and video count per topic.
    Used for the top-topics bar chart.

    Returns:
        DataFrame: [topic, total_views, video_count] sorted by total_views desc.
    """
    return (
        df.groupby("topic")
        .agg(total_views=("view_count", "sum"), video_count=("video_id", "count"))
        .reset_index()
        .sort_values("total_views", ascending=False)
        .reset_index(drop=True)
    )


def views_over_time(df: pd.DataFrame) -> pd.DataFrame:
    """
    Aggregate total views grouped by publish date (daily).
    Used for the views timeline chart.

    Returns:
        DataFrame: [publish_date, total_views] sorted by date ascending.
    """
    temp = df.copy()
    temp["publish_day"] = pd.to_datetime(
        temp["publish_date"], errors="coerce", utc=True
    ).dt.date
    timeline = (
        temp.dropna(subset=["publish_day"])
        .groupby("publish_day")
        .agg(total_views=("view_count", "sum"))
        .reset_index()
        .rename(columns={"publish_day": "publish_date"})
        .sort_values("publish_date")
        .reset_index(drop=True)
    )
    return timeline


# ── Master Summary ────────────────────────────────────────────────────────────

def compile_analytics_summary(df: pd.DataFrame) -> dict:
    """
    Call all analytic functions and bundle results into a single structured dict.
    This dict is passed to sheets_analytics, pdf_report, pptx_report, email_sender.

    Returns:
        {
          "most_trending_topic": dict,
          "most_popular_channel_by_topic": DataFrame,
          "longest_existing_popular_channel": DataFrame,
          "most_watched_video": dict,
          "engagement_ratio": DataFrame,
          "views_per_subscriber": DataFrame,
          "topic_views_summary": DataFrame,
          "views_over_time": DataFrame,
          "total_videos": int,
          "total_views": int,
        }
    """
    logger.info("Compiling analytics summary…")
    summary = {
        "most_trending_topic": most_trending_topic(df),
        "most_popular_channel_by_topic": most_popular_channel_by_topic(df),
        "longest_existing_popular_channel": longest_existing_popular_channel_by_topic(df),
        "most_watched_video": most_watched_video(df),
        "engagement_ratio": engagement_ratio(df),
        "views_per_subscriber": views_per_subscriber(df),
        "topic_views_summary": topic_views_summary(df),
        "views_over_time": views_over_time(df),
        "total_videos": len(df),
        "total_views": int(df["view_count"].sum()),
    }
    logger.info(
        "Analytics summary compiled. Total videos: %d | Total views: %s",
        summary["total_videos"],
        f"{summary['total_views']:,}",
    )
    return summary
