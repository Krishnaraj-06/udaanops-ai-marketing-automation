"""Unit and dataset-level tests for the lead classification engine."""

import pandas as pd

from src.data_cleaner import clean_crm_leads
from src.data_loader import load_crm_leads
from src.lead_classifier import classify_interest, classify_leads


def _make_crm(rows: list[dict]) -> pd.DataFrame:
    base = {
        "Lead ID": "L0001",
        "Date": "2026-11-16",
        "Time": "10:00",
        "Source": "Meta Lead Form",
        "Name": "Aarav Sharma",
        "Phone": "9812345670",
        "Email": "aarav@example.com",
        "City": "Pune",
        "Course Interested": "MBA",
        "Message": "What is the fee structure?",
    }
    records = [{**base, **row} for row in rows]
    return clean_crm_leads(pd.DataFrame(records))


def test_junk_classification_rules():
    df = _make_crm(
        [
            {"Lead ID": "L1", "Phone": "9999999999"},
            {"Lead ID": "L2", "Phone": "9876543210"},
            {"Lead ID": "L3", "Phone": "5551234567"},
            {"Lead ID": "L4", "Phone": "98765"},
            {"Lead ID": "L5", "Phone": "9812345671", "Name": "test"},
            {"Lead ID": "L6", "Phone": "9812345672", "Name": "asdf"},
            {"Lead ID": "L7", "Phone": "9812345673", "Name": "Test Lead"},
            {
                "Lead ID": "L8",
                "Phone": "9812345674",
                "Course Interested": "Other",
                "Message": "Want admission for 11th commerce",
            },
            {
                "Lead ID": "L9",
                "Phone": "9812345675",
                "Message": "Do you sell second hand laptops?",
            },
        ]
    )
    out = classify_leads(df)
    assert all(out["Label"] == "Junk")
    assert out["Interest"].isna().all()
    assert out["Classification Reason"].str.len().gt(0).all()


def test_junk_checked_before_duplicate():
    # Two rows with dummy 9999999999 must BOTH be Junk, never Duplicate
    df = _make_crm(
        [
            {"Lead ID": "L1", "Time": "09:00", "Phone": "+91 99999 99999"},
            {"Lead ID": "L2", "Time": "10:00", "Phone": "9999999999"},
        ]
    )
    out = classify_leads(df)
    assert list(out["Label"]) == ["Junk", "Junk"]
    assert out["Interest"].isna().all()


def test_duplicate_detection_across_sources_and_formats():
    df = _make_crm(
        [
            {
                "Lead ID": "L1",
                "Time": "09:00",
                "Source": "Google Search – MBA Admissions",
                "Name": "Omkar Bhat",
                "Phone": "+91 80768 49567",
                "Message": "Admission process kya hai?",
            },
            {
                "Lead ID": "L2",
                "Time": "11:00",
                "Source": "Google Performance Max",
                "Name": "omkar bhat",
                "Phone": "8076849567",
                "Message": "Please call",
            },
        ]
    )
    out = classify_leads(df)
    assert list(out["Label"]) == ["Valid", "Duplicate"]
    assert out.loc[0, "Interest"] == "Hot"
    assert pd.isna(out.loc[1, "Interest"])
    assert "L1" in out.loc[1, "Classification Reason"]


def test_valid_and_interest_classification_edge_cases():
    assert classify_interest("Admission process kya hai?")[0] == "Hot"
    assert classify_interest("Can I pay fees in instalments?")[0] == "Hot"
    assert classify_interest("Please call after 6 pm")[0] == "Hot"
    assert classify_interest("I want to visit the campus")[0] == "Hot"

    assert classify_interest("What is the fee structure?")[0] == "Warm"
    assert classify_interest("Please share placement details")[0] == "Warm"
    assert classify_interest("Is MAH-CET score required?")[0] == "Warm"
    assert classify_interest("Is any scholarship available?")[0] == "Warm"
    assert classify_interest("Do you have hostel facility?")[0] == "Warm"
    assert classify_interest("Weekend batches for Executive MBA?")[0] == "Warm"
    assert classify_interest("Which specialisations do you offer?")[0] == "Warm"

    assert classify_interest(None)[0] == "Cold"
    assert classify_interest("")[0] == "Cold"
    assert classify_interest(float("nan"))[0] == "Cold"


def test_full_dataset_436_records_exactly_one_classification():
    raw_crm = load_crm_leads()
    cleaned_crm = clean_crm_leads(raw_crm)
    classified = classify_leads(cleaned_crm)

    assert len(classified) == 436
    assert classified["Label"].isin(["Valid", "Junk", "Duplicate"]).all()
    assert classified["Label"].isna().sum() == 0

    valid_rows = classified[classified["Label"] == "Valid"]
    non_valid_rows = classified[classified["Label"] != "Valid"]

    assert valid_rows["Interest"].isin(["Hot", "Warm", "Cold"]).all()
    assert non_valid_rows["Interest"].isna().all()
    assert classified["Classification Reason"].str.len().gt(0).all()

    # Verified dataset totals
    assert len(valid_rows) == 304
    assert (classified["Label"] == "Junk").sum() == 99
    assert (classified["Label"] == "Duplicate").sum() == 33
