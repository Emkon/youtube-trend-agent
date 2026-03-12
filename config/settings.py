"""
config/settings.py
──────────────────
Central configuration hub. Loads all environment variables from .env,
validates that required keys are present, and exposes typed constants
consumed by every other module.

Import this module first before anything else:
    from config import settings
"""

import logging
import os
from pathlib import Path

from dotenv import load_dotenv

# ── Load .env from project root ──────────────────────────────────────────────
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(dotenv_path=_PROJECT_ROOT / ".env")


# ── Internal helper ───────────────────────────────────────────────────────────
def _require(key: str) -> str:
    """Return the env variable value or raise a clear error if missing."""
    value = os.getenv(key)
    if not value:
        raise EnvironmentError(
            f"Required environment variable '{key}' is missing or empty.\n"
            f"Copy .env.template → .env and fill in all values."
        )
    return value


def _optional(key: str, default: str) -> str:
    return os.getenv(key, default)


# ── YouTube ───────────────────────────────────────────────────────────────────
YOUTUBE_API_KEY: str = _require("YOUTUBE_API_KEY")
TRENDING_REGION_CODE: str = _optional("TRENDING_REGION_CODE", "US")
YOUTUBE_CATEGORY_ID: str = _optional("YOUTUBE_CATEGORY_ID", "28")
MAX_PAGES: int = int(_optional("MAX_PAGES", "4"))
DAYS_LOOKBACK: int = int(_optional("DAYS_LOOKBACK", "14"))

# ── Google Sheets ─────────────────────────────────────────────────────────────
GOOGLE_SHEET_ID: str = _require("GOOGLE_SHEET_ID")
SERVICE_ACCOUNT_PATH: Path = Path(_optional("SERVICE_ACCOUNT_PATH", "credentials/service_account.json"))

# If the path is relative, resolve it from the project root
if not SERVICE_ACCOUNT_PATH.is_absolute():
    SERVICE_ACCOUNT_PATH = _PROJECT_ROOT / SERVICE_ACCOUNT_PATH

# ── Email / SMTP ──────────────────────────────────────────────────────────────
SMTP_HOST: str = _optional("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT: int = int(_optional("SMTP_PORT", "587"))
SMTP_USER: str = _require("SMTP_USER")
SMTP_APP_PASSWORD: str = _require("SMTP_APP_PASSWORD")
RECIPIENT_EMAIL: str = _require("RECIPIENT_EMAIL")

# ── Output Paths ──────────────────────────────────────────────────────────────
OUTPUT_DIR_CHARTS: Path = _PROJECT_ROOT / _optional("OUTPUT_DIR_CHARTS", "outputs/charts")
OUTPUT_DIR_REPORTS: Path = _PROJECT_ROOT / _optional("OUTPUT_DIR_REPORTS", "outputs/reports")

# Ensure output directories exist at import time
OUTPUT_DIR_CHARTS.mkdir(parents=True, exist_ok=True)
OUTPUT_DIR_REPORTS.mkdir(parents=True, exist_ok=True)

# ── Logging ───────────────────────────────────────────────────────────────────
LOG_LEVEL: str = _optional("LOG_LEVEL", "INFO")

logging.basicConfig(
    level=getattr(logging, LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s  %(levelname)-8s  %(name)s — %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)


# ── Validation summary (runs once at import) ──────────────────────────────────
def validate_all() -> None:
    """
    Call this from orchestrator.py at startup to surface all missing
    variables at once rather than failing mid-run.
    """
    errors = []

    required = {
        "YOUTUBE_API_KEY": YOUTUBE_API_KEY,
        "GOOGLE_SHEET_ID": GOOGLE_SHEET_ID,
        "SMTP_USER": SMTP_USER,
        "SMTP_APP_PASSWORD": SMTP_APP_PASSWORD,
        "RECIPIENT_EMAIL": RECIPIENT_EMAIL,
    }
    for name, value in required.items():
        if not value:
            errors.append(f"  • {name} is not set")

    if not SERVICE_ACCOUNT_PATH.exists():
        errors.append(
            f"  • Service account JSON not found at: {SERVICE_ACCOUNT_PATH}\n"
            f"    Download it from GCP and place it there, then share your Sheet with its client_email."
        )

    if errors:
        raise EnvironmentError(
            "Configuration errors detected:\n" + "\n".join(errors) +
            "\n\nFix the above in your .env file and retry."
        )
