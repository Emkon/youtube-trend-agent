"""
orchestrator.py
─────────────────
Single entry point for the YouTube Trends Agent.
Runs all four phases in sequence with structured logging between steps.

Usage:
    python orchestrator.py

Prerequisites:
  1. Copy .env.template → .env and fill in all values.
  2. Place your Google service account JSON at credentials/service_account.json.
  3. Share your Google Sheet with the service account's client_email as Editor.
  4. Install dependencies:  pip install -r requirements.txt

Set MAX_PAGES=1 in .env for a quick test run (saves API quota).
"""

import logging
import sys

# ── Config must be imported first — it calls load_dotenv() ───────────────────
from config import settings

logger = logging.getLogger(__name__)


def run():
    """Execute the full agent pipeline: ingest → analyze → report → email."""

    # ── Startup validation ────────────────────────────────────────────────────
    logger.info("=" * 60)
    logger.info("YouTube Trends Agent — Starting")
    logger.info("=" * 60)

    try:
        settings.validate_all()
    except EnvironmentError as exc:
        logger.error("Startup validation failed:\n%s", exc)
        sys.exit(1)

    logger.info(
        "Config OK | Region: %s | Category: %s | Pages: %d | Days: %d",
        settings.TRENDING_REGION_CODE,
        settings.YOUTUBE_CATEGORY_ID,
        settings.MAX_PAGES,
        settings.DAYS_LOOKBACK,
    )

    # ─────────────────────────────────────────────────────────────────────────
    # PHASE 1: Data Ingestion & Storage
    # ─────────────────────────────────────────────────────────────────────────
    logger.info("")
    logger.info("── PHASE 1: Data Ingestion & Storage ──────────────────────")

    from data.ingestion import youtube_client, data_cleaner, sheets_writer

    # 1a. Fetch trending videos
    service = youtube_client.build_service()
    raw_videos = youtube_client.fetch_trending_videos(service)

    if not raw_videos:
        logger.error("No videos returned from YouTube API. Check your API key and quota.")
        sys.exit(1)

    # 1b. Apply date filter client-side
    recent_videos = youtube_client.filter_by_publish_date(raw_videos)

    if not recent_videos:
        logger.warning(
            "No videos found within the last %d days. "
            "Using all %d fetched videos instead.",
            settings.DAYS_LOOKBACK, len(raw_videos),
        )
        recent_videos = raw_videos

    # 1c. Fetch channel details for all channels in scope
    channel_ids = list({v.get("snippet", {}).get("channelId", "") for v in recent_videos})
    channel_ids = [cid for cid in channel_ids if cid]
    channel_details = youtube_client.fetch_channel_details(service, channel_ids)

    # 1d. Clean and build DataFrame
    records = [
        data_cleaner.clean_video_record(v, channel_details)
        for v in recent_videos
    ]
    df_raw = data_cleaner.build_dataframe(records)
    logger.info("Cleaned DataFrame: %d rows", len(df_raw))

    # 1e. Write to Google Sheet 'Raw Data' tab
    gs_client = sheets_writer.get_gspread_client()
    spreadsheet = sheets_writer.open_spreadsheet(gs_client)
    ws_raw = sheets_writer.ensure_raw_tab(spreadsheet)
    rows_written = sheets_writer.append_rows(ws_raw, df_raw)
    logger.info("Phase 1 complete — %d rows written to 'Raw Data' tab.", rows_written)

    # ─────────────────────────────────────────────────────────────────────────
    # PHASE 2: Analytics & Visuals
    # ─────────────────────────────────────────────────────────────────────────
    logger.info("")
    logger.info("── PHASE 2: Analytics & Visuals ────────────────────────────")

    from analytics import compute, sheets_analytics, charts

    # 2a. Load data back from Google Sheet (ensures analytics reflect persisted data)
    df = compute.load_raw_data(spreadsheet)

    # 2b. Compute all analytics
    summary = compute.compile_analytics_summary(df)

    # 2c. Write analytics to 'Analytics' tab
    sheets_analytics.write_analytics(spreadsheet, summary)
    logger.info("Analytics written to 'Analytics' tab.")

    # 2d. Generate all charts
    chart_paths = charts.generate_all_charts(df, summary)
    logger.info("Phase 2 complete — %d charts generated.", len(chart_paths))

    # ─────────────────────────────────────────────────────────────────────────
    # PHASE 3: Reporting & Distribution
    # ─────────────────────────────────────────────────────────────────────────
    logger.info("")
    logger.info("── PHASE 3: Reporting & Distribution ──────────────────────")

    from reporting import pdf_report, pptx_report, email_sender

    # 3a. Build PDF
    pdf_path = pdf_report.build_report(summary, chart_paths)
    logger.info("PDF report: %s", pdf_path)

    # 3b. Build PPTX
    pptx_path = pptx_report.build_deck(summary, chart_paths)
    logger.info("PPTX deck:  %s", pptx_path)

    # 3c. Send email
    email_sender.send_email(summary, pdf_path, pptx_path)

    # ─────────────────────────────────────────────────────────────────────────
    # Done
    # ─────────────────────────────────────────────────────────────────────────
    logger.info("")
    logger.info("=" * 60)
    logger.info("YouTube Trends Agent — All phases complete.")
    logger.info("  Google Sheet: https://docs.google.com/spreadsheets/d/%s", settings.GOOGLE_SHEET_ID)
    logger.info("  PDF report:   %s", pdf_path)
    logger.info("  PPTX deck:    %s", pptx_path)
    logger.info("  Email sent to: %s", settings.RECIPIENT_EMAIL)
    logger.info("=" * 60)


if __name__ == "__main__":
    run()
