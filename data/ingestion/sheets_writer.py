"""
data/ingestion/sheets_writer.py
─────────────────────────────────
Manages all write operations to the Google Sheet's 'Raw Data' tab.
Uses gspread with service account authentication.
"""

import logging

import gspread
import pandas as pd
from google.oauth2.service_account import Credentials

from config import settings
from data.ingestion.data_cleaner import COLUMNS

logger = logging.getLogger(__name__)

RAW_TAB_NAME = "Raw Data"

_SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
]


def get_gspread_client() -> gspread.Client:
    """
    Authenticate with Google Sheets using a service account JSON key file.

    The service account's client_email must have been granted Editor access
    to the target Google Sheet before this will work.

    Returns:
        Authenticated gspread.Client
    """
    path = str(settings.SERVICE_ACCOUNT_PATH)
    logger.info("Authenticating gspread with service account: %s", path)
    creds = Credentials.from_service_account_file(path, scopes=_SCOPES)
    client = gspread.authorize(creds)
    logger.info("gspread authentication successful.")
    return client


def open_spreadsheet(client: gspread.Client) -> gspread.Spreadsheet:
    """
    Open the target Google Spreadsheet by its ID from settings.

    Returns:
        gspread.Spreadsheet
    """
    sheet_id = settings.GOOGLE_SHEET_ID
    logger.info("Opening Google Sheet ID: %s", sheet_id)
    spreadsheet = client.open_by_key(sheet_id)
    logger.info("Opened spreadsheet: '%s'", spreadsheet.title)
    return spreadsheet


def ensure_raw_tab(spreadsheet: gspread.Spreadsheet) -> gspread.Worksheet:
    """
    Open the 'Raw Data' worksheet, creating it if it doesn't exist.
    If the sheet already has rows, verifies the header matches COLUMNS.
    If the sheet is new, writes the header row.

    Returns:
        gspread.Worksheet for the 'Raw Data' tab.

    Raises:
        ValueError: If an existing header row does not match expected COLUMNS.
    """
    # Try to get existing worksheet
    try:
        ws = spreadsheet.worksheet(RAW_TAB_NAME)
        logger.info("Found existing '%s' tab.", RAW_TAB_NAME)

        # Verify header if data already exists
        existing_values = ws.get_all_values()
        if existing_values:
            existing_header = existing_values[0]
            if existing_header != COLUMNS:
                raise ValueError(
                    f"Header mismatch in '{RAW_TAB_NAME}' tab.\n"
                    f"Expected: {COLUMNS}\n"
                    f"Found:    {existing_header}\n"
                    "Delete or rename the existing tab and re-run to create a fresh one."
                )
            logger.info("Header row verified (%d existing data rows).", len(existing_values) - 1)
        else:
            # Tab exists but is empty — write header
            ws.append_row(COLUMNS, value_input_option="USER_ENTERED")
            logger.info("Wrote header row to empty '%s' tab.", RAW_TAB_NAME)

    except gspread.exceptions.WorksheetNotFound:
        logger.info("'%s' tab not found — creating it.", RAW_TAB_NAME)
        ws = spreadsheet.add_worksheet(title=RAW_TAB_NAME, rows=2000, cols=len(COLUMNS))
        ws.append_row(COLUMNS, value_input_option="USER_ENTERED")
        logger.info("Created '%s' tab and wrote header row.", RAW_TAB_NAME)

    return ws


def append_rows(worksheet: gspread.Worksheet, df: pd.DataFrame) -> int:
    """
    Append all rows from the DataFrame to the worksheet.

    Converts DataFrame to a list of lists in column order matching COLUMNS.
    The `fetched_at` column is already set by data_cleaner.clean_video_record().

    Args:
        worksheet: Target gspread.Worksheet (the 'Raw Data' tab).
        df:        DataFrame with columns matching COLUMNS.

    Returns:
        Number of rows appended.
    """
    if df.empty:
        logger.warning("append_rows called with empty DataFrame — nothing to write.")
        return 0

    # Ensure column order matches COLUMNS exactly
    df_ordered = df.reindex(columns=COLUMNS, fill_value="")

    # Convert to list of lists (all values as strings for Sheets compatibility)
    rows = df_ordered.astype(str).values.tolist()

    logger.info("Appending %d rows to '%s' tab…", len(rows), worksheet.title)
    worksheet.append_rows(rows, value_input_option="USER_ENTERED")
    logger.info("Successfully appended %d rows.", len(rows))

    return len(rows)
