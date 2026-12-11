"""Unit tests for phone cleaning and Indian mobile validation."""

import pandas as pd

from src.data_cleaner import clean_crm_leads, clean_phone, is_valid_indian_mobile


def test_clean_phone_strips_prefix_spaces_and_hyphens():
    assert clean_phone("+91 80768 49567") == "8076849567"
    assert clean_phone("+91-7852243703") == "7852243703"
    assert clean_phone("96127 16301") == "9612716301"
    assert clean_phone(9262244229.0) == "9262244229"
    assert clean_phone(None) == ""
    assert clean_phone(float("nan")) == ""


def test_is_valid_indian_mobile_accepts_valid_prefixes():
    for prefix in ("6", "7", "8", "9"):
        ok, reason = is_valid_indian_mobile(f"{prefix}123450987")
        assert ok is True
        assert reason is None


def test_is_valid_indian_mobile_rejects_invalid_and_dummy():
    invalid_cases = [
        "",
        "98765",  # too short
        "98765432101",  # too long
        "5551234567",  # starts with 5
        "1234567890",  # starts with 1
        "0000000000",  # starts with 0
        "9999999999",  # dummy repeated
        "8888888888",  # dummy repeated
        "9876543210",  # dummy descending
        "98765abcde",  # non-digits
    ]
    for phone in invalid_cases:
        ok, reason = is_valid_indian_mobile(phone)
        assert ok is False, f"Expected {phone!r} to be invalid"
        assert reason is not None


def test_clean_crm_leads_handles_missing_and_chronological_order():
    df = pd.DataFrame(
        [
            {
                "Lead ID": "L0002",
                "Date": "2026-11-16",
                "Time": "14:00",
                "Source": "Meta Lead Form",
                "Name": "  Rohan  Wagh ",
                "Phone": "+91 92622 44229",
                "Email": None,
                "City": "Mumbai",
                "Course Interested": "MBA",
                "Message": float("nan"),
            },
            {
                "Lead ID": "L0001",
                "Date": "2026-11-16",
                "Time": "08:00",
                "Source": "Meta Lead Form",
                "Name": "Siddharth",
                "Phone": "8066556845",
                "Email": "sid@example.com",
                "City": "Pune",
                "Course Interested": "PGDM",
                "Message": "Fee structure?",
            },
        ]
    )
    cleaned = clean_crm_leads(df)
    assert list(cleaned["Lead ID"]) == ["L0001", "L0002"]
    assert cleaned.loc[1, "Name"] == "Rohan Wagh"
    assert cleaned.loc[1, "Cleaned Phone"] == "9262244229"
    assert pd.isna(cleaned.loc[1, "Email"])
    assert pd.isna(cleaned.loc[1, "Message"])
