"""Clean and normalize Campaign Data and CRM Leads records."""

from __future__ import annotations

import re
from typing import Any

import pandas as pd

from src.config import DUMMY_PHONE_NUMBERS


def _clean_optional_text(value: Any) -> str | None:
    """Trim text values while preserving missing values as None."""
    if pd.isna(value):
        return None
    text = str(value).strip()
    if not text or text.lower() == "nan":
        return None
    return re.sub(r"\s+", " ", text)


def clean_phone(raw_phone: Any) -> str:
    """Normalize a phone string by removing spaces, hyphens, and leading +91.

    Follows the assignment rule: after removing +91, spaces and dashes, a valid
    Indian mobile number must be exactly 10 digits starting with 6, 7, 8, or 9.
    """
    if pd.isna(raw_phone):
        return ""
    text = str(raw_phone).strip()
    if not text or text.lower() == "nan":
        return ""
    if text.endswith(".0") and text[:-2].isdigit():
        text = text[:-2]
    cleaned = re.sub(r"[\s\-]", "", text)
    if cleaned.startswith("+91"):
        cleaned = cleaned[3:]
    return cleaned


def is_valid_indian_mobile(cleaned_phone: str) -> tuple[bool, str | None]:
    """Validate whether a cleaned phone is a genuine Indian 10-digit mobile number."""
    if not cleaned_phone:
        return False, "Missing phone number"

    if not re.fullmatch(r"[6-9]\d{9}", cleaned_phone):
        return (
            False,
            "Phone must be 10 digits starting with 6, 7, 8, or 9 after removing +91/spaces/hyphens",
        )

    if cleaned_phone in DUMMY_PHONE_NUMBERS or len(set(cleaned_phone)) == 1:
        return False, f"Dummy phone number ({cleaned_phone})"

    # Catch ascending or descending 10-digit sequences not explicitly listed
    ascending = "0123456789"
    descending = "9876543210"
    if cleaned_phone in ascending or cleaned_phone in descending:
        return False, f"Dummy sequential phone number ({cleaned_phone})"

    return True, None


def clean_campaign_data(df: pd.DataFrame) -> pd.DataFrame:
    """Clean and standardize types in the Campaign Data DataFrame."""
    cleaned = df.copy()
    cleaned["Date"] = pd.to_datetime(cleaned["Date"]).dt.normalize()

    for col in ("Platform", "Campaign", "Bid Strategy"):
        cleaned[col] = cleaned[col].apply(lambda v: _clean_optional_text(v) or "")

    numeric_cols = [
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
    for col in numeric_cols:
        cleaned[col] = pd.to_numeric(cleaned[col], errors="coerce")

    cleaned = cleaned.sort_values(["Date", "Platform", "Campaign"]).reset_index(
        drop=True
    )
    return cleaned


def clean_crm_leads(df: pd.DataFrame) -> pd.DataFrame:
    """Clean CRM Leads fields and add the normalized `Cleaned Phone` column.

    Preserves chronological order (`Date`, `Time`, original row order) so
    downstream duplicate detection consistently retains the earliest record.
    """
    cleaned = df.copy()
    cleaned["Date"] = pd.to_datetime(cleaned["Date"]).dt.normalize()
    cleaned["_orig_order"] = range(len(cleaned))

    for col in ("Lead ID", "Time", "Source", "Name", "City", "Course Interested"):
        cleaned[col] = cleaned[col].apply(lambda v: _clean_optional_text(v) or "")

    for col in ("Phone", "Email", "Message"):
        cleaned[col] = cleaned[col].apply(_clean_optional_text)

    cleaned["Cleaned Phone"] = cleaned["Phone"].apply(clean_phone)

    cleaned = (
        cleaned.sort_values(["Date", "Time", "_orig_order"])
        .drop(columns=["_orig_order"])
        .reset_index(drop=True)
    )
    return cleaned
