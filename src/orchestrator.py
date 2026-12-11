"""Central Phase 2 Automation Orchestrator for UdaanOps."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import pandas as pd
from dotenv import load_dotenv

from src.accuracy_monitor import (
    evaluate_classification_accuracy,
    evaluate_human_verified_ground_truth,
)
from src.ai_engine import GeminiAIEngine
from src.alert_engine import evaluate_daily_alerts
from src.bid_suggester import generate_bid_suggestions
from src.campaign_analyzer import (
    analyze_campaigns,
    analyze_daily_performance,
    enrich_campaign_daily,
    evaluate_objectives,
)
from src.change_log import (
    ChangeLogManager,
    sync_bid_suggestions_with_change_log,
)
from src.config import (
    ACCURACY_HISTORY_PATH,
    ALERT_HISTORY_PATH,
    CHANGE_LOG_PATH,
    DEFAULT_INPUT_FILE,
    DEFAULT_OUTPUT_REPORT,
    GOLD_EVAL_DATASET_PATH,
    HUMAN_VERIFIED_GROUND_TRUTH_PATH,
    LEAD_REVIEWS_PATH,
    WHATSAPP_UPDATE_PATH,
)
from src.data_cleaner import clean_campaign_data, clean_crm_leads
from src.data_loader import load_all_data
from src.lead_classifier import classify_leads, summarize_classifications
from src.lead_review import LeadReviewManager
from src.report_generator import generate_excel_report
from src.sheets_integration import sync_to_google_sheets
from src.whatsapp_updater import generate_whatsapp_update


def run_agent(
    input_path: str | Path = DEFAULT_INPUT_FILE,
    output_report_path: str | Path = DEFAULT_OUTPUT_REPORT,
    alert_history_path: Path = ALERT_HISTORY_PATH,
    change_log_path: Path = CHANGE_LOG_PATH,
    accuracy_history_path: Path | None = ACCURACY_HISTORY_PATH,
    whatsapp_output_path: Path | None = WHATSAPP_UPDATE_PATH,
    eval_dataset_path: Path = GOLD_EVAL_DATASET_PATH,
    lead_reviews_path: Path = LEAD_REVIEWS_PATH,
    human_ground_truth_path: Path = HUMAN_VERIFIED_GROUND_TRUTH_PATH,
    reference_date: str | None = None,
    ai_engine: GeminiAIEngine | None = None,
) -> dict[str, Any]:
    """Execute the complete Phase 2 AI Automation & Marketing Intelligence workflow.

    Order of execution:
    1. Load data
    2. Validate and clean data
    3. Classify leads
    4. Analyse campaigns
    5. Generate bid suggestions
    6. Generate alerts (post-day, duplicate-safe)
    7. Record suggestions in Change Log
    8. Generate WhatsApp update (<= 6 lines) & evaluate accuracy
    9. Export results to Excel workbook & Google Sheets (when configured)
    """
    load_dotenv()
    engine = ai_engine or GeminiAIEngine()

    # 1. Load data
    raw_campaign_df, raw_crm_df = load_all_data(input_path)

    # 2. Validate & clean data
    cleaned_campaign_df = clean_campaign_data(raw_campaign_df)
    cleaned_crm_df = clean_crm_leads(raw_crm_df)

    # 3. Classify leads (deterministic rules enforced in Python) + overlay HITL human reviews
    raw_classified_df = classify_leads(cleaned_crm_df)

    # Optional AI interpretation pass only for non-empty Valid Cold leads (ambiguous messages)
    ambiguous_df = raw_classified_df[
        (raw_classified_df["Label"] == "Valid")
        & (raw_classified_df["Interest"] == "Cold")
        & (raw_classified_df["Message"].notna())
    ]
    ambiguous_payload = [
        {"lead_id": str(r["Lead ID"]), "message": str(r["Message"])}
        for _, r in ambiguous_df.iterrows()
    ]
    ambiguous_result = engine.interpret_ambiguous_enquiries(ambiguous_payload)

    review_mgr = LeadReviewManager(
        reviews_path=lead_reviews_path,
        ground_truth_path=human_ground_truth_path,
    )
    classified_crm_df = review_mgr.apply_reviews(
        raw_classified_df,
        ai_interpretations=ambiguous_result.get("interpretations"),
    )
    lead_stats = summarize_classifications(classified_crm_df)
    review_stats = review_mgr.summarize_reviews(classified_crm_df)

    # 4. Analyse campaigns (reflects human-verified final labels when present)
    enriched_campaign_df = enrich_campaign_daily(cleaned_campaign_df, classified_crm_df)
    campaign_summary = analyze_campaigns(cleaned_campaign_df, classified_crm_df)
    daily_summary = analyze_daily_performance(cleaned_campaign_df, classified_crm_df)
    objectives = evaluate_objectives(campaign_summary, daily_summary)

    # 5. Generate bid suggestions (agency rules enforced in Python)
    bid_suggestions_df, bid_ai_mode = generate_bid_suggestions(
        campaign_summary_df=campaign_summary,
        campaign_daily_df=enriched_campaign_df,
        ai_engine=engine,
    )

    # 6. Generate daily alerts (post-day check, duplicate-prevented)
    alert_result = evaluate_daily_alerts(
        enriched_campaign_df=enriched_campaign_df,
        reference_date=reference_date,
        history_path=alert_history_path,
    )

    # 7. Record suggestions in Change Log (idempotent) & sync human approval state back
    change_manager = ChangeLogManager(log_path=change_log_path)
    change_log_result = change_manager.record_recommendations(bid_suggestions_df)
    change_log_df = change_manager.to_dataframe()
    bid_suggestions_df = sync_bid_suggestions_with_change_log(
        bid_suggestions_df, change_log_df
    )

    # 8. Generate WhatsApp client update & run dual accuracy evaluation
    whatsapp_result = generate_whatsapp_update(
        objectives=objectives,
        campaign_summary=campaign_summary,
        alerts_df=alert_result["all_alerts_df"],
        bid_suggestions_df=bid_suggestions_df,
        ai_engine=engine,
        output_path=whatsapp_output_path,
    )

    accuracy_result = evaluate_classification_accuracy(
        eval_csv_path=eval_dataset_path,
        history_path=accuracy_history_path,
        ai_mode=engine.last_mode,
    )
    human_accuracy_result = evaluate_human_verified_ground_truth(
        ground_truth_csv_path=human_ground_truth_path,
        classified_crm_df=classified_crm_df,
        history_path=accuracy_history_path,
        ai_mode=engine.last_mode,
    )

    # 9. Export workbook & attempt optional Google Sheets sync
    excel_path = generate_excel_report(
        campaign_df=cleaned_campaign_df,
        classified_crm_df=classified_crm_df,
        output_path=Path(output_report_path),
        bid_suggestions_df=bid_suggestions_df,
        alerts_df=alert_result["all_alerts_df"],
        change_log_df=change_log_df,
        whatsapp_update=whatsapp_result,
        accuracy_report=accuracy_result,
        human_accuracy_report=human_accuracy_result,
    )

    client_update_df = pd.DataFrame(
        [
            {"Section": "WhatsApp Client Update", "Detail": whatsapp_result["message"]},
            {
                "Section": "Fixed Benchmark Accuracy (verified_lead_eval_set.csv)",
                "Detail": (
                    f"Label: {accuracy_result['label_metrics']['accuracy']*100:.2f}% "
                    f"(F1: {accuracy_result['label_metrics']['macro_f1']*100:.2f}%) | "
                    f"Interest: {accuracy_result['interest_metrics']['accuracy']*100:.2f}%"
                ),
            },
            {
                "Section": "Human-Verified CRM Ground Truth (human_verified_crm_ground_truth.csv)",
                "Detail": (
                    f"Evaluated: {human_accuracy_result['label_metrics']['total_evaluated']} | "
                    f"Label: {human_accuracy_result['label_metrics']['accuracy']*100:.2f}% | "
                    f"Interest: {human_accuracy_result['interest_metrics']['accuracy']*100:.2f}%"
                ),
            },
        ]
    )

    sync_result = sync_to_google_sheets(
        summary_df=campaign_summary,
        campaign_df=enriched_campaign_df,
        classified_crm_df=classified_crm_df,
        daily_df=daily_summary,
        credentials_path=os.getenv("GOOGLE_SHEETS_CREDENTIALS_PATH"),
        spreadsheet_id=os.getenv("GOOGLE_SHEET_ID"),
        share_email=os.getenv("GOOGLE_SHARE_EMAIL"),
        extra_tabs={
            "Bid Suggestions": bid_suggestions_df,
            "Alerts": alert_result["all_alerts_df"],
            "Change Log": change_log_df,
            "Client Update & Accuracy": client_update_df,
        },
        excel_path=excel_path,
    )

    return {
        "lead_stats": lead_stats,
        "review_stats": review_stats,
        "ambiguous_interpretation": ambiguous_result,
        "objectives": objectives,
        "campaign_summary": campaign_summary,
        "daily_summary": daily_summary,
        "bid_suggestions_df": bid_suggestions_df,
        "bid_ai_mode": bid_ai_mode,
        "alerts": alert_result,
        "change_log": change_log_result,
        "change_log_df": change_log_df,
        "whatsapp": whatsapp_result,
        "accuracy": accuracy_result,
        "human_accuracy": human_accuracy_result,
        "ai_status": engine.get_status(),
        "excel_report_path": excel_path,
        "sheets_sync": sync_result,
    }
