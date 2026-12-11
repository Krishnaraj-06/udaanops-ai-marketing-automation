"""Focused tests for Human-in-the-Loop (HITL) lead review, approvals sync, and dual accuracy."""

import openpyxl
import pandas as pd

from src.accuracy_monitor import (
    evaluate_classification_accuracy,
    evaluate_human_verified_ground_truth,
    load_accuracy_history,
)
from src.ai_engine import GeminiAIEngine
from src.change_log import (
    ChangeLogManager,
    sync_bid_suggestions_with_change_log,
)
from src.data_cleaner import clean_crm_leads
from src.lead_classifier import classify_leads
from src.lead_review import LeadReviewManager
from src.orchestrator import run_agent


def _sample_classified_leads() -> pd.DataFrame:
    df = pd.DataFrame(
        [
            {
                "Lead ID": "L0001",
                "Date": "2026-11-16",
                "Time": "09:00",
                "Source": "Google Search – Brand",
                "Name": "Priya Kulkarni",
                "Phone": "9823011223",
                "Email": "priya@example.com",
                "City": "Pune",
                "Course Interested": "MBA",
                "Message": "Just checking details",
            },
            {
                "Lead ID": "L0002",
                "Date": "2026-11-16",
                "Time": "10:00",
                "Source": "Meta Lead Form",
                "Name": "Rohan Joshi",
                "Phone": "9823011224",
                "Email": "rohan@example.com",
                "City": "Mumbai",
                "Course Interested": "PGDM",
                "Message": "What is the fee structure?",
            },
        ]
    )
    return classify_leads(clean_crm_leads(df))


def test_lead_review_preserves_original_predictions_and_no_duplicates(tmp_path):
    reviews_file = tmp_path / "lead_reviews.json"
    gt_file = tmp_path / "human_gt.csv"
    mgr = LeadReviewManager(reviews_path=reviews_file, ground_truth_path=gt_file)

    classified = _sample_classified_leads()
    # L0001 is deterministically Valid / Cold
    row1 = classified[classified["Lead ID"] == "L0001"].iloc[0]
    assert row1["Label"] == "Valid"
    assert row1["Interest"] == "Cold"

    # Human corrects L0001 to Valid / Warm
    mgr.submit_review(
        lead_row=row1,
        human_label="Valid",
        human_interest="Warm",
        reviewer="Priya Reviewer",
        review_notes="Candidate asked about details; treat as Warm.",
        export_to_ground_truth=True,
    )

    # Identical repeat submission must NOT create duplicate review or duplicate history
    mgr.submit_review(
        lead_row=row1,
        human_label="Valid",
        human_interest="Warm",
        reviewer="Priya Reviewer",
        review_notes="Candidate asked about details; treat as Warm.",
        export_to_ground_truth=True,
    )
    assert len(mgr.load_reviews()) == 1
    assert len(mgr.load_feedback_history()) == 1

    # Ground truth CSV must contain ONLY the 1 human-verified lead (never unreviewed L0002)
    gt_df = pd.read_csv(gt_file, dtype={"Lead ID": str})
    assert len(gt_df) == 1
    assert gt_df.loc[0, "Lead ID"] == "L0001"
    assert gt_df.loc[0, "Expected Label"] == "Valid"
    assert gt_df.loc[0, "Expected Interest"] == "Warm"

    # Original predictions stay preserved separately from Human overrides
    applied = mgr.apply_reviews(classified)
    l1 = applied[applied["Lead ID"] == "L0001"].iloc[0]
    assert l1["Predicted Label"] == "Valid"
    assert l1["Predicted Interest"] == "Cold"
    assert l1["Human Label"] == "Valid"
    assert l1["Human Interest"] == "Warm"
    assert l1["Label"] == "Valid"
    assert l1["Interest"] == "Warm"
    assert l1["Review Status"] == "Corrected"

    # Unreviewed L0002 stays Auto-Classified and keeps its original prediction
    l2 = applied[applied["Lead ID"] == "L0002"].iloc[0]
    assert l2["Review Status"] == "Auto-Classified"
    assert l2["Label"] == "Valid"
    assert l2["Interest"] == "Warm"


def test_junk_or_duplicate_override_clears_interest(tmp_path):
    mgr = LeadReviewManager(
        reviews_path=tmp_path / "reviews.json",
        ground_truth_path=tmp_path / "gt.csv",
    )
    classified = _sample_classified_leads()
    row2 = classified[classified["Lead ID"] == "L0002"].iloc[0]

    rec = mgr.submit_review(
        lead_row=row2,
        human_label="Junk",
        human_interest="Hot",  # must be stripped automatically
        reviewer="Reviewer",
        review_notes="Spam inquiry confirmed on call",
    )
    assert rec["Human Label"] == "Junk"
    assert rec["Human Interest"] is None

    applied = mgr.apply_reviews(classified)
    l2 = applied[applied["Lead ID"] == "L0002"].iloc[0]
    assert l2["Predicted Label"] == "Valid"
    assert l2["Predicted Interest"] == "Warm"
    assert l2["Label"] == "Junk"
    assert pd.isna(l2["Interest"])


def test_dual_accuracy_datasets_evaluated_separately(tmp_path):
    acc_hist = tmp_path / "accuracy_history.json"
    gt_file = tmp_path / "human_gt.csv"
    mgr = LeadReviewManager(
        reviews_path=tmp_path / "reviews.json",
        ground_truth_path=gt_file,
    )

    # When no human-verified records exist yet, returns 0 evaluated cleanly
    empty_human = evaluate_human_verified_ground_truth(
        ground_truth_csv_path=gt_file, history_path=acc_hist
    )
    assert empty_human["status"] == "no_verified_records"
    assert empty_human["label_metrics"]["total_evaluated"] == 0

    classified = _sample_classified_leads()
    # Confirm L0002 (correct) and correct L0001 (Cold -> Hot)
    mgr.submit_review(classified.iloc[0], "Valid", "Hot", reviewer="QA")
    mgr.submit_review(classified.iloc[1], "Valid", "Warm", reviewer="QA")
    applied = mgr.apply_reviews(classified)

    bench = evaluate_classification_accuracy(history_path=acc_hist)
    human = evaluate_human_verified_ground_truth(
        ground_truth_csv_path=gt_file,
        classified_crm_df=applied,
        history_path=acc_hist,
    )

    assert bench["dataset_type"] == "benchmark"
    assert bench["label_metrics"]["total_evaluated"] == 40
    assert human["dataset_type"] == "human_verified_crm"
    assert human["label_metrics"]["total_evaluated"] == 2
    assert human["label_metrics"]["accuracy"] == 1.0
    # 1 of 2 Valid interest matched (L0002 Warm matched, L0001 Cold vs Hot missed)
    assert human["interest_metrics"]["accuracy"] == 0.5

    hist = load_accuracy_history(acc_hist)
    assert len(hist) == 2
    assert {h["dataset_type"] for h in hist} == {"benchmark", "human_verified_crm"}


def test_human_corrections_survive_subsequent_agent_runs(tmp_path, monkeypatch):
    monkeypatch.setenv("GOOGLE_SHEETS_CREDENTIALS_PATH", "")
    monkeypatch.setenv("GOOGLE_SERVICE_ACCOUNT_JSON", "")
    monkeypatch.setenv("GOOGLE_SHEET_ID", "")
    offline = GeminiAIEngine(api_key="")

    out_xlsx = tmp_path / "report.xlsx"
    alerts_json = tmp_path / "alerts.json"
    chg_json = tmp_path / "change_log.json"
    acc_json = tmp_path / "accuracy.json"
    wa_txt = tmp_path / "wa.txt"
    rev_json = tmp_path / "lead_reviews.json"
    gt_csv = tmp_path / "human_gt.csv"

    # First run
    run1 = run_agent(
        output_report_path=out_xlsx,
        alert_history_path=alerts_json,
        change_log_path=chg_json,
        accuracy_history_path=acc_json,
        whatsapp_output_path=wa_txt,
        lead_reviews_path=rev_json,
        human_ground_truth_path=gt_csv,
        ai_engine=offline,
    )
    assert run1["lead_stats"]["valid_count"] == 304

    # Human overrides L0001 (Valid/Hot -> Junk) and approves CHG-001
    mgr = LeadReviewManager(reviews_path=rev_json, ground_truth_path=gt_csv)
    mgr.submit_review(
        lead_row={
            "Lead ID": "L0001",
            "Date": "2026-11-16",
            "Time": "08:00",
            "Source": "Meta Lead Form",
            "Name": "Siddharth Agarwal",
            "Phone": "+918066556845",
            "Course Interested": "MBA",
            "Message": "Admission process kya hai?",
            "Predicted Label": "Valid",
            "Predicted Interest": "Hot",
        },
        human_label="Junk",
        human_interest=None,
        reviewer="QA Lead",
        review_notes="Test override surviving re-run",
    )
    ChangeLogManager(log_path=chg_json).approve("CHG-001", reviewer="Marketing Lead")

    # Second run must preserve both the human lead correction and Change Log approval
    run2 = run_agent(
        output_report_path=out_xlsx,
        alert_history_path=alerts_json,
        change_log_path=chg_json,
        accuracy_history_path=acc_json,
        whatsapp_output_path=wa_txt,
        lead_reviews_path=rev_json,
        human_ground_truth_path=gt_csv,
        ai_engine=offline,
    )
    assert run2["lead_stats"]["valid_count"] == 303
    assert run2["lead_stats"]["junk_count"] == 100
    assert run2["review_stats"]["corrected"] == 1
    assert run2["human_accuracy"]["label_metrics"]["total_evaluated"] == 1

    # Bid Suggestions status must be synchronized with Change Log approval
    brand_status = run2["bid_suggestions_df"].loc[
        run2["bid_suggestions_df"]["Campaign Name"] == "Google Search – Brand",
        "Approval Status",
    ].iloc[0]
    assert brand_status == "Approved"

    # Excel CRM Leads must preserve Predicted Label (Valid) alongside Final Label (Junk)
    wb = openpyxl.load_workbook(out_xlsx, data_only=False)
    crm_ws = wb["CRM Leads"]
    headers = [crm_ws.cell(1, c).value for c in range(1, crm_ws.max_column + 1)]
    assert "Predicted Label" in headers
    assert "Review Status" in headers
    assert crm_ws.cell(2, 12).value == "Junk"  # L0001 Final Label in col L
    assert crm_ws.cell(2, headers.index("Predicted Label") + 1).value == "Valid"


def test_sync_bid_suggestions_with_change_log_statuses():
    bid_df = pd.DataFrame(
        [
            {
                "Campaign Name": "Google Search – Brand",
                "Proposed Bid/Target Change": "Daily Budget +33.3%",
                "Approval Required": "Yes",
                "Approval Status": "Pending",
            },
            {
                "Campaign Name": "Google Search – MBA Admissions",
                "Proposed Bid/Target Change": "Target CPA +5.0%",
                "Approval Required": "No",
                "Approval Status": "Auto-Approved",
            },
        ]
    )
    chg_df = pd.DataFrame(
        [
            {
                "Campaign": "Google Search – Brand",
                "Proposed Change": "Daily Budget +33.3%",
                "Approval Required": "Yes",
                "Approval Status": "Rejected",
            },
            {
                "Campaign": "Google Search – MBA Admissions",
                "Proposed Change": "Target CPA +5.0%",
                "Approval Required": "No",
                "Approval Status": "Approved",
            },
        ]
    )
    synced = sync_bid_suggestions_with_change_log(bid_df, chg_df)
    assert synced.loc[0, "Approval Status"] == "Rejected"
    assert synced.loc[1, "Approval Status"] == "Auto-Approved"
