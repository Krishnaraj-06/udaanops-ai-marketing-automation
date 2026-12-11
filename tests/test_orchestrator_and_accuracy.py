"""Tests for Accuracy Monitor, WhatsApp Updater, and End-to-End Orchestrator."""

import openpyxl

from src.accuracy_monitor import evaluate_classification_accuracy
from src.ai_engine import GeminiAIEngine
from src.orchestrator import run_agent


def test_accuracy_monitor_evaluates_verified_ground_truth(tmp_path):
    history_file = tmp_path / "accuracy_history.json"
    report = evaluate_classification_accuracy(history_path=history_file)

    assert history_file.exists()
    label_m = report["label_metrics"]
    interest_m = report["interest_metrics"]

    assert label_m["total_evaluated"] == 40
    assert 0.0 <= label_m["accuracy"] <= 1.0
    assert 0.0 <= label_m["macro_precision"] <= 1.0
    assert 0.0 <= label_m["macro_recall"] <= 1.0
    assert 0.0 <= label_m["macro_f1"] <= 1.0
    assert interest_m["total_evaluated"] > 0
    assert report["mismatch_count"] == len(report["mismatches"])


def test_full_orchestrator_one_command_idempotency(tmp_path, monkeypatch):
    # Isolate unit test from live .env Google Sheets / Gemini network calls
    monkeypatch.setenv("GOOGLE_SHEETS_CREDENTIALS_PATH", "")
    monkeypatch.setenv("GOOGLE_SERVICE_ACCOUNT_JSON", "")
    monkeypatch.setenv("GOOGLE_SHEET_ID", "")
    offline_engine = GeminiAIEngine(api_key="")

    out_xlsx = tmp_path / "agent_report.xlsx"
    alerts_json = tmp_path / "alerts.json"
    chg_json = tmp_path / "change_log.json"
    acc_json = tmp_path / "accuracy.json"
    wa_txt = tmp_path / "whatsapp.txt"

    run1 = run_agent(
        output_report_path=out_xlsx,
        alert_history_path=alerts_json,
        change_log_path=chg_json,
        accuracy_history_path=acc_json,
        whatsapp_output_path=wa_txt,
        ai_engine=offline_engine,
    )

    assert run1["lead_stats"]["total_leads"] == 436
    assert run1["lead_stats"]["valid_count"] == 304
    assert len(run1["bid_suggestions_df"]) == 4
    assert run1["alerts"]["new_alerts_count"] == 13
    assert run1["alerts"]["total_alerts_count"] == 13
    assert run1["change_log"]["added_count"] == 4
    assert run1["whatsapp"]["line_count"] <= 6
    assert "3 tracking alerts" in run1["whatsapp"]["message"]
    assert run1["sheets_sync"].synced is False
    assert out_xlsx.exists()

    wb = openpyxl.load_workbook(out_xlsx, data_only=False)
    assert set(wb.sheetnames) == {
        "Summary",
        "CRM Leads",
        "Campaign Data",
        "Daily Performance",
        "Bid Suggestions",
        "Alerts",
        "Change Log",
        "Client Update & Accuracy",
    }

    # Re-run: zero duplicate alerts and zero duplicate Change Log entries
    run2 = run_agent(
        output_report_path=out_xlsx,
        alert_history_path=alerts_json,
        change_log_path=chg_json,
        accuracy_history_path=acc_json,
        whatsapp_output_path=wa_txt,
        ai_engine=offline_engine,
    )
    assert run2["alerts"]["new_alerts_count"] == 0
    assert run2["alerts"]["skipped_duplicates"] == 13
    assert run2["alerts"]["total_alerts_count"] == 13
    assert run2["change_log"]["added_count"] == 0
    assert run2["change_log"]["skipped_existing"] == 4
