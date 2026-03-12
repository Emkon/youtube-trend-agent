"""
analytics/charts.py
─────────────────────
Generates all analytics charts as PNG files saved to outputs/charts/.
Returns file paths for use by pdf_report.py and pptx_report.py.

All charts use seaborn's whitegrid theme with the "muted" palette.
Figure sizes and DPI are tuned for crisp embedding in A4 PDF and widescreen PPTX.
"""

import logging
from pathlib import Path

import matplotlib
matplotlib.use("Agg")  # Non-interactive backend — must be set before pyplot import
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import pandas as pd
import seaborn as sns

from config import settings

logger = logging.getLogger(__name__)

# ── Global chart styling ──────────────────────────────────────────────────────
sns.set_theme(style="whitegrid", palette="muted")
CHART_DPI = 150
_TITLE_FONTSIZE = 14
_LABEL_FONTSIZE = 10


def _save(fig: plt.Figure, filename: str) -> str:
    """Save a figure to outputs/charts/ and return the full path string."""
    out_path = settings.OUTPUT_DIR_CHARTS / filename
    fig.savefig(out_path, dpi=CHART_DPI, bbox_inches="tight")
    plt.close(fig)
    logger.info("Chart saved: %s", out_path)
    return str(out_path)


def _fmt_millions(x, _):
    """Axis tick formatter: display large numbers as e.g. '12.3M'."""
    if x >= 1_000_000:
        return f"{x/1_000_000:.1f}M"
    if x >= 1_000:
        return f"{x/1_000:.0f}K"
    return str(int(x))


# ── Chart 1: Top Topics by Total Views ───────────────────────────────────────

def chart_top_topics_by_views(topic_views_df: pd.DataFrame) -> str:
    """
    Horizontal bar chart: top topics ranked by total views.
    """
    df = topic_views_df.head(10).sort_values("total_views")

    fig, ax = plt.subplots(figsize=(12, 6))
    bars = ax.barh(df["topic"], df["total_views"], color=sns.color_palette("muted"))
    ax.set_xlabel("Total Views", fontsize=_LABEL_FONTSIZE)
    ax.set_title("Top Tech Topics by Total Views (Last 14 Days)", fontsize=_TITLE_FONTSIZE, fontweight="bold")
    ax.xaxis.set_major_formatter(mticker.FuncFormatter(_fmt_millions))
    ax.bar_label(bars, labels=[_fmt_millions(v, None) for v in df["total_views"]], padding=4, fontsize=9)
    ax.margins(x=0.12)
    plt.tight_layout()
    return _save(fig, "top_topics_views.png")


# ── Chart 2: Top Channels by Topic (grouped bar) ─────────────────────────────

def chart_top_channels_by_topic(popular_channels_df: pd.DataFrame, raw_df: pd.DataFrame) -> str:
    """
    Grouped bar chart: top 3 channels per top-5 topic by total views.
    """
    # Get top 5 topics by total views
    top5_topics = (
        raw_df.groupby("topic")["view_count"].sum()
        .sort_values(ascending=False)
        .head(5)
        .index.tolist()
    )

    # Per topic, get top 3 channels
    top_channels = (
        raw_df[raw_df["topic"].isin(top5_topics)]
        .groupby(["topic", "channel_name"])["view_count"]
        .sum()
        .reset_index()
    )
    top_channels = (
        top_channels.sort_values("view_count", ascending=False)
        .groupby("topic")
        .head(3)
        .reset_index(drop=True)
    )
    # Truncate long channel names
    top_channels["channel_name"] = top_channels["channel_name"].str[:22]

    fig, ax = plt.subplots(figsize=(14, 7))
    palette = sns.color_palette("muted", n_colors=3)

    x_positions = []
    x_labels = []
    bar_offset = 0
    group_width = 0.25
    group_gap = 0.6

    for t_idx, topic in enumerate(top5_topics):
        group = top_channels[top_channels["topic"] == topic].reset_index(drop=True)
        for i, row in group.iterrows():
            pos = bar_offset + i * group_width
            ax.bar(pos, row["view_count"], width=group_width - 0.03,
                   color=palette[i], label=row["channel_name"] if t_idx == 0 else "")
        # Center label under group
        center = bar_offset + (len(group) - 1) * group_width / 2
        x_labels.append(topic)
        x_positions.append(center)
        bar_offset += len(group) * group_width + group_gap

    ax.set_xticks(x_positions)
    ax.set_xticklabels(x_labels, fontsize=9, rotation=15, ha="right")
    ax.set_ylabel("Total Views", fontsize=_LABEL_FONTSIZE)
    ax.set_title("Top Channels per Topic by Total Views", fontsize=_TITLE_FONTSIZE, fontweight="bold")
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(_fmt_millions))
    plt.tight_layout()
    return _save(fig, "top_channels_by_topic.png")


# ── Chart 3: Channel Age vs Views (Scatter) ───────────────────────────────────

def chart_channel_age_vs_views(raw_df: pd.DataFrame) -> str:
    """
    Scatter plot: channel_age_days vs view_count, color-encoded by topic.
    Includes a linear regression trend line.
    """
    df = raw_df[raw_df["channel_age_days"] > 0].copy()

    fig, ax = plt.subplots(figsize=(12, 7))
    topics = df["topic"].unique()
    palette = sns.color_palette("tab10", n_colors=len(topics))
    topic_colors = {t: palette[i] for i, t in enumerate(topics)}

    for topic, group in df.groupby("topic"):
        ax.scatter(
            group["channel_age_days"], group["view_count"],
            label=topic, alpha=0.65, s=45,
            color=topic_colors.get(topic, "grey"),
        )

    # Overall trend line
    if len(df) > 2:
        sns.regplot(
            data=df, x="channel_age_days", y="view_count",
            scatter=False, ax=ax,
            line_kws={"color": "darkred", "linewidth": 1.5, "linestyle": "--"},
        )

    ax.set_xlabel("Channel Age (days)", fontsize=_LABEL_FONTSIZE)
    ax.set_ylabel("Video View Count", fontsize=_LABEL_FONTSIZE)
    ax.set_title("Channel Age vs Video Views (by Topic)", fontsize=_TITLE_FONTSIZE, fontweight="bold")
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(_fmt_millions))
    ax.legend(fontsize=8, loc="upper right", bbox_to_anchor=(1.18, 1), borderaxespad=0)
    plt.tight_layout()
    return _save(fig, "channel_age_vs_views.png")


# ── Chart 4: Engagement Ratio ─────────────────────────────────────────────────

def chart_like_to_view_ratio(engagement_df: pd.DataFrame) -> str:
    """
    Horizontal bar chart: top 15 videos by likes-to-views ratio.
    """
    df = engagement_df.copy()
    df["short_title"] = df["title"].str[:40]
    df = df.sort_values("engagement_ratio")

    fig, ax = plt.subplots(figsize=(12, 7))
    bars = ax.barh(df["short_title"], df["engagement_ratio"],
                   color=sns.color_palette("muted"))
    ax.set_xlabel("Likes / Views Ratio", fontsize=_LABEL_FONTSIZE)
    ax.set_title("Top 15 Videos by Engagement Ratio (Likes ÷ Views)", fontsize=_TITLE_FONTSIZE, fontweight="bold")
    ax.bar_label(bars, fmt="%.3f", padding=3, fontsize=8)
    ax.margins(x=0.12)
    plt.tight_layout()
    return _save(fig, "engagement_ratio.png")


# ── Chart 5: Views per Subscriber ────────────────────────────────────────────

def chart_views_per_subscriber(vps_df: pd.DataFrame) -> str:
    """
    Bar chart: top 10 channels by views-per-subscriber ratio.
    """
    df = vps_df.copy()
    df["short_name"] = df["channel_name"].str[:25]

    fig, ax = plt.subplots(figsize=(12, 6))
    bars = ax.bar(df["short_name"], df["views_per_subscriber"],
                  color=sns.color_palette("muted"))
    ax.set_xlabel("Channel", fontsize=_LABEL_FONTSIZE)
    ax.set_ylabel("Views per Subscriber", fontsize=_LABEL_FONTSIZE)
    ax.set_title("Top 10 Channels by Views-per-Subscriber (Efficiency)", fontsize=_TITLE_FONTSIZE, fontweight="bold")
    ax.set_xticklabels(df["short_name"], rotation=30, ha="right", fontsize=9)
    ax.bar_label(bars, fmt="%.1f", padding=3, fontsize=9)
    plt.tight_layout()
    return _save(fig, "views_per_subscriber.png")


# ── Chart 6: Views Over Publish Date ─────────────────────────────────────────

def chart_views_over_publish_date(timeline_df: pd.DataFrame) -> str:
    """
    Area chart: total views grouped by publish date (daily).
    """
    df = timeline_df.copy()
    df["publish_date"] = pd.to_datetime(df["publish_date"])

    fig, ax = plt.subplots(figsize=(12, 5))
    ax.fill_between(df["publish_date"], df["total_views"], alpha=0.35, color="#1976D2")
    ax.plot(df["publish_date"], df["total_views"], color="#1976D2", linewidth=2)
    ax.set_xlabel("Publish Date", fontsize=_LABEL_FONTSIZE)
    ax.set_ylabel("Total Views", fontsize=_LABEL_FONTSIZE)
    ax.set_title("Total Views by Video Publish Date (Last 14 Days)", fontsize=_TITLE_FONTSIZE, fontweight="bold")
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(_fmt_millions))
    fig.autofmt_xdate()
    plt.tight_layout()
    return _save(fig, "views_timeline.png")


# ── Master Generator ──────────────────────────────────────────────────────────

def generate_all_charts(df: pd.DataFrame, summary: dict) -> dict[str, str]:
    """
    Generate all 6 charts and return a mapping of chart name → file path.

    Args:
        df:      Full raw DataFrame (with 'topic' column added by compute.load_raw_data).
        summary: Dict from compute.compile_analytics_summary().

    Returns:
        {
          "top_topics_views":      "/path/to/top_topics_views.png",
          "top_channels_by_topic": "/path/to/top_channels_by_topic.png",
          "channel_age_vs_views":  "/path/to/channel_age_vs_views.png",
          "engagement_ratio":      "/path/to/engagement_ratio.png",
          "views_per_subscriber":  "/path/to/views_per_subscriber.png",
          "views_timeline":        "/path/to/views_timeline.png",
        }
    """
    logger.info("Generating all charts…")
    paths = {}

    paths["top_topics_views"] = chart_top_topics_by_views(summary["topic_views_summary"])
    paths["top_channels_by_topic"] = chart_top_channels_by_topic(
        summary["most_popular_channel_by_topic"], df
    )
    paths["channel_age_vs_views"] = chart_channel_age_vs_views(df)
    paths["engagement_ratio"] = chart_like_to_view_ratio(summary["engagement_ratio"])
    paths["views_per_subscriber"] = chart_views_per_subscriber(summary["views_per_subscriber"])
    paths["views_timeline"] = chart_views_over_publish_date(summary["views_over_time"])

    logger.info("All %d charts generated.", len(paths))
    return paths
