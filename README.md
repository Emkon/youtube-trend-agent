# YouTube Trends Agent

An automated Python agent that fetches YouTube trending videos, runs analytics, generates visual reports, and emails the results — all in a single command.

---

## What It Does

The agent runs a four-phase pipeline on a schedule or on-demand:

| Phase | Description |
|---|---|
| **1. Ingest** | Fetches trending videos from YouTube Data API v3, enriches with channel stats, and writes raw data to a Google Sheet |
| **2. Analyze** | Computes 7 analytics metrics (topic trends, engagement ratios, views-per-subscriber, etc.) and writes results to an Analytics tab |
| **3. Report** | Generates 6 charts (PNG), a PDF report, and a PowerPoint deck |
| **4. Distribute** | Emails the PDF and PPTX to a configured recipient via Gmail SMTP |

---

## Analytics Produced

- **Most trending topic** — topic with the highest total view count
- **Most popular channel per topic** — top channel ranked by views within each topic
- **Longest-established popular channels** — oldest channels still driving high views per topic
- **Most watched video** — single video with highest view count
- **Engagement ratio** — top 15 videos by likes ÷ views ratio
- **Views per subscriber** — top 10 channels by content efficiency
- **Views over time** — daily view volume across the 14-day window

---

## Project Structure

```
youtube-trend-agent/
├── orchestrator.py          # Entry point — runs all phases in sequence
├── config/
│   └── settings.py          # Loads .env, validates config, exposes typed constants
├── data/
│   └── ingestion/
│       ├── youtube_client.py  # YouTube Data API v3 interface
│       ├── data_cleaner.py    # Normalises raw API responses into DataFrames
│       └── sheets_writer.py   # Writes raw data to Google Sheets
├── analytics/
│   ├── compute.py             # All pandas aggregations and analytics logic
│   ├── charts.py              # Generates 6 PNG charts (matplotlib + seaborn)
│   └── sheets_analytics.py   # Writes analytics summary to Sheets
├── reporting/
│   ├── pdf_report.py          # Builds PDF report with charts embedded
│   ├── pptx_report.py         # Builds PowerPoint deck
│   └── email_sender.py        # Sends email with PDF + PPTX attachments
├── outputs/
│   ├── charts/                # Generated PNG charts (gitignored)
│   └── reports/               # Generated PDF and PPTX files (gitignored)
├── credentials/               # Service account JSON — gitignored, never committed
├── .env.template              # Copy this to .env and fill in your values
├── .gitignore
└── requirements.txt
```

---

## Prerequisites

- Python 3.10+
- A [Google Cloud](https://console.cloud.google.com/) project with:
  - **YouTube Data API v3** enabled
  - A **Service Account** with a downloaded JSON key
- A **Google Sheet** shared with the service account's `client_email` as Editor
- A **Gmail account** with [App Passwords](https://myaccount.google.com/apppasswords) enabled (requires 2-Step Verification)

---

## Setup

### 1. Clone the repository

```bash
git clone https://github.com/YOUR_USERNAME/youtube-trend-agent.git
cd youtube-trend-agent
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure environment variables

```bash
cp .env.template .env
```

Open `.env` and fill in all required values:

```env
YOUTUBE_API_KEY=your_youtube_api_key
GOOGLE_SHEET_ID=your_google_sheet_id
SERVICE_ACCOUNT_PATH=credentials/service_account.json
SMTP_USER=your_gmail@gmail.com
SMTP_APP_PASSWORD=your_16_char_app_password
RECIPIENT_EMAIL=recipient@example.com
```

### 4. Add your service account credentials

Place your downloaded service account JSON file at:

```
credentials/service_account.json
```

Then share your Google Sheet with the service account's `client_email` address as **Editor**.

### 5. Run the agent

```bash
python orchestrator.py
```

For a quick test (saves API quota), set `MAX_PAGES=1` in your `.env` before running.

---

## Configuration Reference

| Variable | Required | Default | Description |
|---|---|---|---|
| `YOUTUBE_API_KEY` | Yes | — | YouTube Data API v3 key |
| `GOOGLE_SHEET_ID` | Yes | — | Google Sheet ID from the URL |
| `SERVICE_ACCOUNT_PATH` | Yes | `credentials/service_account.json` | Path to service account JSON |
| `SMTP_USER` | Yes | — | Gmail address used to send reports |
| `SMTP_APP_PASSWORD` | Yes | — | Gmail App Password (16 characters) |
| `RECIPIENT_EMAIL` | Yes | — | Email address to receive the report |
| `TRENDING_REGION_CODE` | No | `US` | ISO 3166-1 alpha-2 country code |
| `YOUTUBE_CATEGORY_ID` | No | `28` | YouTube category (28 = Science & Technology) |
| `MAX_PAGES` | No | `4` | Pages to fetch (50 videos/page) |
| `DAYS_LOOKBACK` | No | `14` | Only include videos from the last N days |
| `LOG_LEVEL` | No | `INFO` | `DEBUG`, `INFO`, `WARNING`, or `ERROR` |

---

## Security

- **Never commit `.env` or `credentials/`** — both are gitignored
- All secrets are loaded exclusively via environment variables through `config/settings.py`
- No API keys or credentials are hardcoded anywhere in the source code
- Use the `.env.template` as a safe, shareable reference

---

## Tech Stack

| Layer | Libraries |
|---|---|
| YouTube API | `google-api-python-client`, `google-auth` |
| Google Sheets | `gspread` |
| Data Processing | `pandas`, `numpy` |
| Visualization | `matplotlib`, `seaborn`, `Pillow` |
| PDF Generation | `fpdf2` |
| PowerPoint | `python-pptx` |
| Configuration | `python-dotenv` |

---

## API Quota Usage

Each full run consumes approximately **8–12 YouTube Data API quota units** (well within the 10,000/day free limit):

- `videos.list` → 1 unit × `MAX_PAGES` pages
- `channels.list` → 1 unit per batch of 50 channels

---

## License

MIT
