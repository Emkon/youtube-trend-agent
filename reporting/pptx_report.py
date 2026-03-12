"""
reporting/pptx_report.py
──────────────────────────
Builds a PowerPoint slide deck (~10 slides) using python-pptx.
Widescreen format: 13.33" × 7.5".

Slide layout:
  1  Title
  2  Agenda
  3  Most Trending Topics
  4  Top Channels by Topic (table)
  5  Most Watched Video
  6  Channel Longevity Analysis
  7  Engagement Analysis (two charts)
  8  Views Timeline
  9  Key Takeaways
  10 Data & Methodology
"""

import logging
from datetime import datetime, timezone
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt, Emu

from config import settings

logger = logging.getLogger(__name__)

# ── Color constants ───────────────────────────────────────────────────────────
C_DARK_BLUE  = RGBColor(26, 35, 126)
C_MID_BLUE   = RGBColor(25, 118, 210)
C_LIGHT_GREY = RGBColor(245, 245, 245)
C_MED_GREY   = RGBColor(180, 180, 180)
C_DARK_GREY  = RGBColor(60, 60, 60)
C_WHITE      = RGBColor(255, 255, 255)
C_BLACK      = RGBColor(0, 0, 0)

# ── Slide dimensions: widescreen 13.33" × 7.5" ───────────────────────────────
SLIDE_W = Inches(13.33)
SLIDE_H = Inches(7.5)

# ── Standard zones ────────────────────────────────────────────────────────────
TITLE_TOP    = Inches(0.2)
TITLE_H      = Inches(0.9)
CONTENT_TOP  = Inches(1.25)
CONTENT_H    = SLIDE_H - CONTENT_TOP - Inches(0.3)
SIDE_MARGIN  = Inches(0.4)
CONTENT_W    = SLIDE_W - 2 * SIDE_MARGIN


# ── Helpers ───────────────────────────────────────────────────────────────────

def _new_presentation() -> Presentation:
    prs = Presentation()
    prs.slide_width = SLIDE_W
    prs.slide_height = SLIDE_H
    return prs


def _blank_slide(prs: Presentation):
    """Add a completely blank slide (no placeholders)."""
    blank_layout = prs.slide_layouts[6]
    return prs.slides.add_slide(blank_layout)


def _add_title_bar(slide, title_text: str):
    """Add a dark-blue title bar at the top of any content slide."""
    # Background bar
    bar = slide.shapes.add_shape(
        1,  # MSO_SHAPE_TYPE.RECTANGLE
        left=0, top=TITLE_TOP,
        width=SLIDE_W, height=TITLE_H,
    )
    bar.fill.solid()
    bar.fill.fore_color.rgb = C_DARK_BLUE
    bar.line.fill.background()

    # Title text box on top of bar
    txBox = slide.shapes.add_textbox(
        left=SIDE_MARGIN, top=TITLE_TOP + Inches(0.1),
        width=CONTENT_W, height=TITLE_H - Inches(0.1),
    )
    tf = txBox.text_frame
    tf.word_wrap = False
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.LEFT
    run = p.add_run()
    run.text = title_text
    run.font.bold = True
    run.font.size = Pt(24)
    run.font.color.rgb = C_WHITE
    run.font.name = "Calibri"


def _add_textbox(slide, left, top, width, height, text: str,
                 font_size: int = 14, bold: bool = False,
                 color: RGBColor = C_DARK_GREY, align=PP_ALIGN.LEFT,
                 word_wrap: bool = True):
    txBox = slide.shapes.add_textbox(left=left, top=top, width=width, height=height)
    tf = txBox.text_frame
    tf.word_wrap = word_wrap
    p = tf.paragraphs[0]
    p.alignment = align
    run = p.add_run()
    run.text = text
    run.font.size = Pt(font_size)
    run.font.bold = bold
    run.font.color.rgb = color
    run.font.name = "Calibri"
    return txBox


def _add_bullets(slide, left, top, width, height, bullets: list[str],
                 font_size: int = 14, color: RGBColor = C_DARK_GREY):
    txBox = slide.shapes.add_textbox(left=left, top=top, width=width, height=height)
    tf = txBox.text_frame
    tf.word_wrap = True
    for i, bullet in enumerate(bullets):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = PP_ALIGN.LEFT
        run = p.add_run()
        run.text = f"\u2022  {bullet}"
        run.font.size = Pt(font_size)
        run.font.color.rgb = color
        run.font.name = "Calibri"


def _add_image(slide, path: str, left, top, width, height=None):
    if not Path(path).exists():
        logger.warning("Image not found, skipping: %s", path)
        return
    if height:
        slide.shapes.add_picture(path, left=left, top=top, width=width, height=height)
    else:
        slide.shapes.add_picture(path, left=left, top=top, width=width)


def _add_slide_number(slide, number: int, total: int):
    _add_textbox(
        slide, left=SLIDE_W - Inches(1.2), top=SLIDE_H - Inches(0.35),
        width=Inches(1.0), height=Inches(0.3),
        text=f"{number} / {total}", font_size=9,
        color=C_MED_GREY, align=PP_ALIGN.RIGHT,
    )


# ── Slide builders ────────────────────────────────────────────────────────────

def _slide_title(prs: Presentation, date_range: str) -> None:
    slide = _blank_slide(prs)
    # Full dark-blue background
    bg = slide.shapes.add_shape(1, 0, 0, SLIDE_W, SLIDE_H)
    bg.fill.solid()
    bg.fill.fore_color.rgb = C_DARK_BLUE
    bg.line.fill.background()

    _add_textbox(slide, SIDE_MARGIN, Inches(2.0), CONTENT_W, Inches(1.2),
                 "YouTube Tech Trends Report",
                 font_size=40, bold=True, color=C_WHITE, align=PP_ALIGN.CENTER)
    _add_textbox(slide, SIDE_MARGIN, Inches(3.4), CONTENT_W, Inches(0.6),
                 date_range, font_size=16, color=RGBColor(180, 200, 255),
                 align=PP_ALIGN.CENTER)
    _add_textbox(slide, SIDE_MARGIN, Inches(4.2), CONTENT_W, Inches(0.4),
                 "Automated by YouTube Trends Agent", font_size=12,
                 color=RGBColor(140, 160, 220), align=PP_ALIGN.CENTER)


def _slide_agenda(prs: Presentation) -> None:
    slide = _blank_slide(prs)
    _add_title_bar(slide, "Agenda")
    items = [
        "Most Trending Topics by Total Views",
        "Top Channels by Topic",
        "Most Watched Video",
        "Channel Longevity Analysis",
        "Viewer Engagement Analysis",
        "Views by Publish Date Timeline",
        "Key Takeaways",
        "Data & Methodology",
    ]
    _add_bullets(slide, SIDE_MARGIN, CONTENT_TOP, CONTENT_W, CONTENT_H,
                 items, font_size=16)


def _slide_trending_topics(prs: Presentation, summary: dict, chart_paths: dict) -> None:
    slide = _blank_slide(prs)
    _add_title_bar(slide, "Most Trending Topics by Total Views")

    mtt = summary["most_trending_topic"]
    tvs = summary["topic_views_summary"].head(5)

    # Left panel: text summary
    lines = [f"Top Topic:  {mtt['topic']}",
             f"Views:  {mtt['total_views']:,}",
             f"Videos:  {mtt['video_count']}",
             "",
             "Top 5 Topics:"]
    for _, row in tvs.iterrows():
        lines.append(f"  {row['topic'][:28]}  —  {row['total_views']:,} views")

    _add_bullets(slide, SIDE_MARGIN, CONTENT_TOP, Inches(4.5), CONTENT_H,
                 lines, font_size=12)

    # Right panel: chart
    _add_image(slide, chart_paths.get("top_topics_views", ""),
               left=Inches(5.0), top=CONTENT_TOP,
               width=Inches(7.9))


def _slide_top_channels(prs: Presentation, summary: dict, chart_paths: dict) -> None:
    slide = _blank_slide(prs)
    _add_title_bar(slide, "Top Channels by Topic")

    df = summary["most_popular_channel_by_topic"].head(8)

    # Simple table
    col_widths = [Inches(3.5), Inches(3.8), Inches(2.5)]
    headers = ["Topic", "Channel", "Total Views"]
    table_left = SIDE_MARGIN
    table_top = CONTENT_TOP
    table_h = Inches(0.4) * (len(df) + 1)

    tbl = slide.shapes.add_table(
        len(df) + 1, 3,
        left=table_left, top=table_top,
        width=sum(col_widths), height=table_h,
    ).table

    for col_idx, (header, w) in enumerate(zip(headers, col_widths)):
        tbl.columns[col_idx].width = w
        cell = tbl.cell(0, col_idx)
        cell.text = header
        cell.fill.solid()
        cell.fill.fore_color.rgb = C_DARK_BLUE
        para = cell.text_frame.paragraphs[0]
        para.runs[0].font.color.rgb = C_WHITE
        para.runs[0].font.bold = True
        para.runs[0].font.size = Pt(10)
        para.runs[0].font.name = "Calibri"

    for r_idx, (_, row) in enumerate(df.iterrows()):
        fill_color = C_LIGHT_GREY if r_idx % 2 == 0 else C_WHITE
        vals = [row["topic"][:40], row["channel_name"][:40], f"{row['total_views']:,}"]
        for c_idx, val in enumerate(vals):
            cell = tbl.cell(r_idx + 1, c_idx)
            cell.text = str(val)
            cell.fill.solid()
            cell.fill.fore_color.rgb = fill_color
            para = cell.text_frame.paragraphs[0]
            para.runs[0].font.size = Pt(9)
            para.runs[0].font.color.rgb = C_DARK_GREY
            para.runs[0].font.name = "Calibri"

    # Chart below / right
    _add_image(slide, chart_paths.get("top_channels_by_topic", ""),
               left=SIDE_MARGIN, top=CONTENT_TOP + table_h + Inches(0.2),
               width=CONTENT_W)


def _slide_most_watched(prs: Presentation, summary: dict) -> None:
    slide = _blank_slide(prs)
    _add_title_bar(slide, "Most Watched Video")

    mwv = summary["most_watched_video"]
    _add_textbox(slide, SIDE_MARGIN, CONTENT_TOP, CONTENT_W, Inches(1.0),
                 mwv["title"], font_size=22, bold=True, color=C_DARK_BLUE)

    details = [
        f"Channel:     {mwv['channel_name']}",
        f"Views:       {mwv['view_count']:,}",
        f"Likes:       {mwv['like_count']:,}",
        f"Published:   {mwv['publish_date'][:10]}",
        f"Topic:       {mwv['topic']}",
        f"Subscribers: {mwv['subscriber_count']:,}",
    ]
    _add_bullets(slide, SIDE_MARGIN, CONTENT_TOP + Inches(1.2),
                 CONTENT_W, Inches(3.5), details, font_size=16)

    url = f"https://www.youtube.com/watch?v={mwv['video_id']}"
    _add_textbox(slide, SIDE_MARGIN, CONTENT_TOP + Inches(4.8),
                 CONTENT_W, Inches(0.4),
                 f"URL: {url}", font_size=11, color=C_MID_BLUE)


def _slide_channel_longevity(prs: Presentation, chart_paths: dict) -> None:
    slide = _blank_slide(prs)
    _add_title_bar(slide, "Channel Longevity vs Views")
    _add_image(slide, chart_paths.get("channel_age_vs_views", ""),
               left=SIDE_MARGIN, top=CONTENT_TOP, width=CONTENT_W)
    _add_textbox(slide, SIDE_MARGIN, SLIDE_H - Inches(0.55),
                 CONTENT_W, Inches(0.35),
                 "Older channels do not always dominate — content quality and SEO drive views.",
                 font_size=10, color=C_MED_GREY)


def _slide_engagement(prs: Presentation, chart_paths: dict) -> None:
    slide = _blank_slide(prs)
    _add_title_bar(slide, "Viewer Engagement Analysis")
    half_w = CONTENT_W / 2 - Inches(0.1)
    _add_image(slide, chart_paths.get("engagement_ratio", ""),
               left=SIDE_MARGIN, top=CONTENT_TOP, width=half_w)
    _add_image(slide, chart_paths.get("views_per_subscriber", ""),
               left=SIDE_MARGIN + half_w + Inches(0.2), top=CONTENT_TOP, width=half_w)


def _slide_timeline(prs: Presentation, chart_paths: dict) -> None:
    slide = _blank_slide(prs)
    _add_title_bar(slide, "Views by Publish Date")
    _add_image(slide, chart_paths.get("views_timeline", ""),
               left=SIDE_MARGIN, top=CONTENT_TOP, width=CONTENT_W)


def _slide_takeaways(prs: Presentation, summary: dict) -> None:
    slide = _blank_slide(prs)
    _add_title_bar(slide, "Key Takeaways")

    mtt = summary["most_trending_topic"]
    mwv = summary["most_watched_video"]
    top_ch = summary["most_popular_channel_by_topic"].iloc[0]
    oldest = summary["longest_existing_popular_channel"].iloc[0]
    top_eng = summary["engagement_ratio"].iloc[0]

    bullets = [
        f'"{mtt["topic"]}" was the most dominant tech topic with {mtt["total_views"]:,} total views.',
        f'"{mwv["title"][:55]}" was the single most watched video with {mwv["view_count"]:,} views.',
        f'"{top_ch["channel_name"]}" led its topic category in total view count.',
        f'"{oldest["channel_name"]}" is the most established popular channel at {oldest["channel_age_days"]:,} days old.',
        f'"{top_eng["title"][:50]}" drove the highest viewer engagement at a {top_eng["engagement_ratio"]:.3f} ratio.',
        "Audience engagement (likes/views) is not directly correlated with raw view counts.",
    ]
    _add_bullets(slide, SIDE_MARGIN, CONTENT_TOP, CONTENT_W, CONTENT_H,
                 bullets, font_size=15)


def _slide_methodology(prs: Presentation) -> None:
    slide = _blank_slide(prs)
    _add_title_bar(slide, "Data & Methodology")
    text = (
        f"Data Source: YouTube Data API v3 — videos.list (chart='mostPopular', category 28: Science & Technology)\n\n"
        f"Region: {settings.TRENDING_REGION_CODE} | Date Filter: Last {settings.DAYS_LOOKBACK} days (applied client-side)\n\n"
        "Channel metadata (subscribers, creation date) fetched separately via channels.list (50/batch).\n\n"
        "Topic classification uses keyword matching on video titles and tags.\n\n"
        "Engagement Ratio = Likes ÷ Views | Views/Subscriber = Total Views ÷ Subscriber Count\n\n"
        "Quota usage: ~8–12 API units per run (free tier: 10,000 units/day)."
    )
    _add_textbox(slide, SIDE_MARGIN, CONTENT_TOP, CONTENT_W, CONTENT_H,
                 text, font_size=13, color=C_DARK_GREY)


# ── Public builder ────────────────────────────────────────────────────────────

def build_deck(summary: dict, chart_paths: dict, output_dir: Path = None) -> str:
    """
    Build the full PowerPoint deck and save it to output_dir.

    Args:
        summary:     Dict from compute.compile_analytics_summary().
        chart_paths: Dict from charts.generate_all_charts().
        output_dir:  Directory to save the file (defaults to settings.OUTPUT_DIR_REPORTS).

    Returns:
        Absolute path string to the saved PPTX file.
    """
    output_dir = output_dir or settings.OUTPUT_DIR_REPORTS
    Path(output_dir).mkdir(parents=True, exist_ok=True)

    now = datetime.now(timezone.utc)
    date_range = f"Last {settings.DAYS_LOOKBACK} Days | Generated {now.strftime('%Y-%m-%d')}"
    filename = f"youtube_trends_report_{now.strftime('%Y%m%d_%H%M')}.pptx"
    output_path = Path(output_dir) / filename

    logger.info("Building PPTX deck: %s", output_path)

    prs = _new_presentation()

    _slide_title(prs, date_range)
    _slide_agenda(prs)
    _slide_trending_topics(prs, summary, chart_paths)
    _slide_top_channels(prs, summary, chart_paths)
    _slide_most_watched(prs, summary)
    _slide_channel_longevity(prs, chart_paths)
    _slide_engagement(prs, chart_paths)
    _slide_timeline(prs, chart_paths)
    _slide_takeaways(prs, summary)
    _slide_methodology(prs)

    # Add slide numbers
    total = len(prs.slides)
    for i, slide in enumerate(prs.slides, start=1):
        _add_slide_number(slide, i, total)

    prs.save(str(output_path))
    logger.info("PPTX deck saved: %s", output_path)
    return str(output_path)
