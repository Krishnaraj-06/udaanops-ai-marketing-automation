"""Load Campaign Data and CRM Leads sheets from the source Excel workbook."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.config import CAMPAIGN_SHEET_NAME, CRM_SHEET_NAME, DEFAULT_INPUT_FILE

REQUIRED_CAMPAIGN_COLUMNS = [
    "Date",
    "Platform",
    "Campaign",
    "Bid Strategy",
    "Target CPA (₹)",
    "Max CPC (₹)",
    "Daily Budget (₹)",
    "Impressions",
    "Clicks",
    "Cost (₹)",
    "Leads (platform)",
    "Search Impr. Share (%)",
    "Impr. Share Lost – Budget (%)",
    "Impr. Share Lost – Rank (%)",
    "Frequency",
]

REQUIRED_CRM_COLUMNS = [
    "Lead ID",
    "Date",
    "Time",
    "Source",
    "Name",
    "Phone",
    "Email",
    "City",
    "Course Interested",
    "Message",
]


def _validate_columns(df: pd.DataFrame, required: list[str], sheet_name: str) -> None:
    missing = [col for col in required if col not in df.columns]
    if missing:
        raise ValueError(
            f"Sheet '{sheet_name}' is missing required columns: {missing}"
        )


def load_campaign_data(excel_path: str | Path = DEFAULT_INPUT_FILE) -> pd.DataFrame:
    """Load and validate the Campaign Data sheet."""
    path = Path(excel_path)
    if not path.exists():
        raise FileNotFoundError(f"Input Excel file not found: {path}")

    excel_file = pd.ExcelFile(path)
    if CAMPAIGN_SHEET_NAME not in excel_file.sheet_names:
        raise ValueError(f"Missing expected sheet '{CAMPAIGN_SHEET_NAME}' in {path}")

    df = pd.read_excel(path, sheet_name=CAMPAIGN_SHEET_NAME)
    _validate_columns(df, REQUIRED_CAMPAIGN_COLUMNS, CAMPAIGN_SHEET_NAME)
    return df


def load_crm_leads(excel_path: str | Path = DEFAULT_INPUT_FILE) -> pd.DataFrame:
    """Load and validate the CRM Leads sheet."""
    path = Path(excel_path)
    if not path.exists():
        raise FileNotFoundError(f"Input Excel file not found: {path}")

    excel_file = pd.ExcelFile(path)
    if CRM_SHEET_NAME not in excel_file.sheet_names:
        raise ValueError(f"Missing expected sheet '{CRM_SHEET_NAME}' in {path}")

    df = pd.read_excel(
        path,
        sheet_name=CRM_SHEET_NAME,
        dtype={"Lead ID": str, "Phone": str, "Time": str},
    )
    _validate_columns(df, REQUIRED_CRM_COLUMNS, CRM_SHEET_NAME)
    return df


def load_all_data(
    excel_path: str | Path = DEFAULT_INPUT_FILE,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Load both Campaign Data and CRM Leads sheets from the workbook."""
    campaign_df = load_campaign_data(excel_path)
    crm_df = load_crm_leads(excel_path)
    return campaign_df, crm_df
