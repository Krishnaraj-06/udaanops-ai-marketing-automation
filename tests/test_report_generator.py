"""Tests for Excel report generation and Google Sheets fallback behavior."""

import openpyxl

from src.data_cleaner import clean_campaign_data, clean_crm_leads
from src.data_loader import load_all_data
from src.lead_classifier import classify_leads
from src.report_generator import generate_excel_report
from src.sheets_integration import sync_to_google_sheets


def test_generate_excel_report_creates_tabs_formulas_and_chart(tmp_path):
    raw_camp, raw_crm = load_all_data()
    camp = clean_campaign_data(raw_camp)
    crm = classify_leads(clean_crm_leads(raw_crm))

    out_file = tmp_path / "test_report.xlsx"
    generated = generate_excel_report(camp, crm, output_path=out_file)
    assert generated.exists()

    wb = openpyxl.load_workbook(generated, data_only=False)
    assert wb.sheetnames == [
        "Summary",
        "CRM Leads",
        "Campaign Data",
        "Daily Performance",
    ]

    summary_ws = wb["Summary"]
    assert str(summary_ws["F11"].value).startswith("=SUMIF(")
    assert str(summary_ws["O11"].value).startswith("=COUNTIFS(")
    assert str(summary_ws["S11"].value).startswith("=IFERROR(")
    assert len(summary_ws.conditional_formatting) > 0

    daily_ws = wb["Daily Performance"]
    assert len(daily_ws._charts) == 1
    assert str(daily_ws["C5"].value).startswith("=SUMIF(")
    assert str(daily_ws["J5"].value).startswith("=COUNTIFS(")
    assert len(daily_ws.conditional_formatting) > 0

    crm_ws = wb["CRM Leads"]
    assert crm_ws.max_row == 437  # header + 436 leads


def test_sheets_sync_graceful_fallback_without_credentials(monkeypatch):
    monkeypatch.delenv("GOOGLE_SHEETS_CREDENTIALS_PATH", raising=False)
    monkeypatch.delenv("GOOGLE_SERVICE_ACCOUNT_JSON", raising=False)
    import pandas as pd

    empty = pd.DataFrame()
    res = sync_to_google_sheets(
        empty, empty, empty, empty, credentials_path="", credentials_json=""
    )
    assert res.synced is False
    assert res.spreadsheet_url is None
    assert "not configured" in res.message


def test_dashboard_state_loader_runs_cleanly():
    import app

    state = app.load_dashboard_state(
        str("Nova Institute Campaign Data.xlsx")
    )
    assert state["objectives"]["total_valid_leads"] == 304
    assert len(state["campaign_summary"]) == 4
    assert len(state["bid_suggestions"]) == 4
