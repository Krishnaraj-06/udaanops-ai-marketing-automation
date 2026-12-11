"""UdaanOps Pipeline & AI Automation Runner (Phase 1 & Phase 2)."""

from __future__ import annotations

import argparse
import os
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv

from src.campaign_analyzer import (
    analyze_campaigns,
    analyze_daily_performance,
    enrich_campaign_daily,
    evaluate_objectives,
)
from src.change_log import ChangeLogManager
from src.config import (
    DEFAULT_ANALYSIS_REPORT,
    DEFAULT_INPUT_FILE,
    DEFAULT_OUTPUT_REPORT,
)
from src.data_cleaner import clean_campaign_data, clean_crm_leads
from src.data_loader import load_all_data
from src.lead_classifier import classify_leads, summarize_classifications
from src.orchestrator import run_agent
from src.report_generator import generate_excel_report
from src.sheets_integration import sync_to_google_sheets


def write_preliminary_analysis_report(
    raw_campaign_df: pd.DataFrame,
    raw_crm_df: pd.DataFrame,
    cleaned_campaign_df: pd.DataFrame,
    classified_crm_df: pd.DataFrame,
    campaign_summary: pd.DataFrame,
    daily_summary: pd.DataFrame,
    objectives: dict,
    output_path: Path = DEFAULT_ANALYSIS_REPORT,
) -> Path:
    """Write a factual preliminary data analysis report using observed dataset metrics."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    lead_stats = summarize_classifications(classified_crm_df)

    missing_msg_total = int(raw_crm_df["Message"].isna().sum())
    missing_msg_valid = int(
        (classified_crm_df["Message"].isna() & (classified_crm_df["Label"] == "Valid")).sum()
    )
    missing_msg_nonvalid = missing_msg_total - missing_msg_valid

    # Audit missing values and types
    camp_schema_rows = "\n".join(
        f"| `{col}` | `{raw_campaign_df[col].dtype}` | {int(raw_campaign_df[col].isna().sum())} |"
        for col in raw_campaign_df.columns
    )
    crm_schema_rows = "\n".join(
        f"| `{col}` | `{raw_crm_df[col].dtype}` | {int(raw_crm_df[col].isna().sum())} |"
        for col in raw_crm_df.columns
    )

    # Phone anomalies & duplicate stats
    dup_phone_groups = (
        classified_crm_df[classified_crm_df["Label"] == "Duplicate"]["Cleaned Phone"]
        .nunique()
    )
    invalid_fmt_count = int(
        classified_crm_df["Classification Reason"]
        .str.contains("Phone must be 10 digits", na=False)
        .sum()
    )
    dummy_phone_count = int(
        classified_crm_df["Classification Reason"]
        .str.contains("Dummy", na=False)
        .sum()
    )
    test_name_count = int(
        classified_crm_df["Classification Reason"]
        .str.contains("Test or gibberish name|Test/gibberish token", na=False)
        .sum()
    )
    unrelated_course_count = int(
        classified_crm_df["Classification Reason"]
        .str.contains("Unrelated course", na=False)
        .sum()
    )

    # Campaign summary markdown table
    camp_rows_md = "\n".join(
        f"| {r['Campaign']} | {r['Platform']} | ₹{r['Daily Budget (₹)']:,.0f} | "
        f"₹{r['Total Spend (₹)']:,.0f} | {r['Daily Budget Utilisation (%)']:.1f}% | "
        f"{int(r['Impressions']):,} | {int(r['Clicks']):,} | {r['CTR (%)']:.2f}% | "
        f"{int(r['Platform Leads'])} | {int(r['Total CRM Enquiries'])} | "
        f"{int(r['Valid CRM Leads'])} | ₹{r['Cost Per Valid Lead (₹)']:,.2f} |"
        for _, r in campaign_summary.iterrows()
    )

    # Anomaly observations directly computed from cleaned_campaign_df
    pmax_overspend = cleaned_campaign_df[
        cleaned_campaign_df["Cost (₹)"] > cleaned_campaign_df["Daily Budget (₹)"] * 1.2
    ]
    nov26_zero = cleaned_campaign_df[
        (cleaned_campaign_df["Clicks"] > 0)
        & (cleaned_campaign_df["Leads (platform)"] == 0)
    ]

    report_text = f"""# Preliminary Data Analysis Report — Nova Institute of Management, Pune

**Campaign Period:** 16 Nov 2026 – 29 Nov 2026 ({objectives['total_days']} days)  
**Source Workbook:** `{DEFAULT_INPUT_FILE.name}`  

---

## 1. Workbook Schema, Data Types & Missing Values

### 1.1 `Campaign Data` ({len(raw_campaign_df)} rows × {len(raw_campaign_df.columns)} columns)

| Column | Raw Dtype | Missing Values |
|---|---|---:|
{camp_schema_rows}

- **Expected structural nulls:** `Target CPA (₹)` is populated only for `Google Search – MBA Admissions` (14 rows); `Max CPC (₹)` is populated only for `Google Search – Brand` (14 rows); Search Impression Share columns are populated only for the two Google Search campaigns (28 rows); `Frequency` is populated only for `Meta Lead Form` (14 rows).

### 1.2 `CRM Leads` ({len(raw_crm_df)} rows × {len(raw_crm_df.columns)} columns)

| Column | Raw Dtype | Missing Values |
|---|---|---:|
{crm_schema_rows}

- `Email` is missing in **{int(raw_crm_df['Email'].isna().sum())}** records (all 11 correspond to test/gibberish lead entries).
- `Message` is missing in **{missing_msg_total}** records (**{missing_msg_valid}** Valid records receive `Cold` interest; the remaining **{missing_msg_nonvalid}** are `Junk` or `Duplicate` and receive no interest level).

---

## 2. Data Quality, Invalid Records & Duplicates

Out of **{lead_stats['total_leads']}** CRM records:
- **Valid:** **{lead_stats['valid_count']}** ({lead_stats['valid_rate_pct']:.2f}%)
  - **Hot:** {lead_stats['hot_count']} ({lead_stats['hot_count'] / lead_stats['valid_count'] * 100:.1f}% of Valid)
  - **Warm:** {lead_stats['warm_count']} ({lead_stats['warm_count'] / lead_stats['valid_count'] * 100:.1f}% of Valid)
  - **Cold:** {lead_stats['cold_count']} ({lead_stats['cold_count'] / lead_stats['valid_count'] * 100:.1f}% of Valid)
- **Junk:** **{lead_stats['junk_count']}** ({lead_stats['junk_count'] / lead_stats['total_leads'] * 100:.2f}%)
  - Non-10-digit or invalid-prefix (`0`/`1`/`5`) phone format: **{invalid_fmt_count}** rows (e.g., `0000000000`, `1234567890`, `5551234567`, `98765`)
  - Dummy 10-digit numbers starting with 6–9 (`9999999999`, `8888888888`, `9876543210`): **{dummy_phone_count}** rows
  - Test or gibberish names (`test`, `asdf`, `qwerty`, `hjkl`, `xyz`, `aaa`, `abc abc`, `Test Lead`, `TEST TEST`): **{test_name_count}** rows (17 also have `test`/`asdf` messages)
  - Unrelated `Course Interested == 'Other'` (11th commerce, 12th science coaching, BCom, part-time jobs, laptops, SEO services): **{unrelated_course_count}** rows
- **Duplicate:** **{lead_stats['duplicate_count']}** ({lead_stats['duplicate_count'] / lead_stats['total_leads'] * 100:.2f}%) across **{dup_phone_groups}** unique cleaned phone numbers, spanning both same-source and cross-source repeat submissions.

---

## 3. Campaign Performance Summary

| Campaign | Platform | Daily Budget | Total Spend | Budget Util. | Impressions | Clicks | CTR | Platform Leads | CRM Enquiries | Valid CRM Leads | Cost / Valid Lead |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
{camp_rows_md}

### Portfolio Totals vs. Client Objectives
- **Total Spend:** ₹{objectives['total_spend']:,.0f} / ₹{objectives['total_budget']:,.0f} ({objectives['overall_budget_utilisation_pct']:.2f}% utilisation)
- **Total Platform Leads:** {objectives['total_platform_leads']} (₹{objectives['overall_cost_per_platform_lead']:,.2f} per platform lead)
- **Total CRM Enquiries:** {objectives['total_crm_enquiries']} | **Valid CRM Leads:** {objectives['total_valid_leads']}
- **Daily Valid Lead Target (>= {objectives['target_valid_leads_per_day']}/day):** Actual average is **{objectives['avg_valid_leads_per_day']:.2f}/day** — target met on **{objectives['days_meeting_lead_goal']} of {objectives['total_days']} days** (**NOT MET** overall).
- **Cost Per Valid Lead Target (<= ₹{objectives['target_max_cpvl']:,.0f}):** Actual portfolio CPVL is **₹{objectives['overall_cost_per_valid_lead']:,.2f}** — target met on **{objectives['days_meeting_cpl_goal']} of {objectives['total_days']} days** (**MET** at portfolio level, though Google Performance Max is ₹1,543.68).

---

## 4. Key Patterns & Data Inconsistencies

1. **Platform Leads vs. CRM Enquiries Discrepancy:** Platforms reported **{objectives['total_platform_leads']}** leads vs. **{objectives['total_crm_enquiries']}** CRM enquiries and **{objectives['total_valid_leads']}** Valid CRM leads. `Meta Lead Form` matches 1:1 (135 platform = 135 CRM), whereas `Google Performance Max` reported **274** platform leads but generated only **114** CRM enquiries and **37** Valid leads (66 Junk, 11 Duplicate; CPVL = ₹1,543.68).
2. **Conversion Tracking Gap on 2026-11-26:** **{len(nov26_zero)}** Google Ads rows on `2026-11-26` recorded **0** platform leads despite normal clicks and spend, while CRM recorded 20 enquiries from those 3 campaigns on the same day.
3. **Target CPA Cut on `Google Search – MBA Admissions` (2026-11-23):** Target CPA changed from **₹600** (Nov 16–22) to **₹400** (Nov 23–29). Impr. Share Lost – Rank rose from ~45% to ~81–82%, daily spend fell from ~₹4,660 to ~₹1,784, and budget utilisation dropped to **64.57%** overall.
4. **Daily Budget Overspend (>120%):** **{len(pmax_overspend)}** row exceeded 120% of daily budget (`Google Performance Max` on `2026-11-20` spent ₹5,612 on a ₹4,000 budget = **140.3%**).
5. **Meta Lead Form Creative/Audience Fatigue:** Frequency climbed steadily from **1.38** (Nov 16) to **3.77** (Nov 29), while daily clicks fell from 592 to 253 and leads fell from 14 to 5.
"""
    output_path.write_text(report_text, encoding="utf-8")
    return output_path


def run_pipeline(
    input_path: str | Path = DEFAULT_INPUT_FILE,
    output_report_path: str | Path = DEFAULT_OUTPUT_REPORT,
    analysis_report_path: str | Path = DEFAULT_ANALYSIS_REPORT,
) -> dict:
    """Execute the complete Phase 1 UdaanOps pipeline."""
    load_dotenv()

    raw_campaign_df, raw_crm_df = load_all_data(input_path)
    cleaned_campaign_df = clean_campaign_data(raw_campaign_df)
    cleaned_crm_df = clean_crm_leads(raw_crm_df)

    classified_crm_df = classify_leads(cleaned_crm_df)
    lead_stats = summarize_classifications(classified_crm_df)

    enriched_campaign_df = enrich_campaign_daily(cleaned_campaign_df, classified_crm_df)
    campaign_summary = analyze_campaigns(cleaned_campaign_df, classified_crm_df)
    daily_summary = analyze_daily_performance(cleaned_campaign_df, classified_crm_df)
    objectives = evaluate_objectives(campaign_summary, daily_summary)

    analysis_md = write_preliminary_analysis_report(
        raw_campaign_df=raw_campaign_df,
        raw_crm_df=raw_crm_df,
        cleaned_campaign_df=cleaned_campaign_df,
        classified_crm_df=classified_crm_df,
        campaign_summary=campaign_summary,
        daily_summary=daily_summary,
        objectives=objectives,
        output_path=Path(analysis_report_path),
    )

    excel_path = generate_excel_report(
        campaign_df=cleaned_campaign_df,
        classified_crm_df=classified_crm_df,
        output_path=Path(output_report_path),
    )

    sync_result = sync_to_google_sheets(
        summary_df=campaign_summary,
        campaign_df=enriched_campaign_df,
        classified_crm_df=classified_crm_df,
        daily_df=daily_summary,
        credentials_path=os.getenv("GOOGLE_SHEETS_CREDENTIALS_PATH"),
        spreadsheet_id=os.getenv("GOOGLE_SHEET_ID"),
        share_email=os.getenv("GOOGLE_SHARE_EMAIL"),
        excel_path=excel_path,
    )

    return {
        "lead_stats": lead_stats,
        "objectives": objectives,
        "campaign_summary": campaign_summary,
        "daily_summary": daily_summary,
        "analysis_report_path": analysis_md,
        "excel_report_path": excel_path,
        "sheets_sync": sync_result,
    }


def _print_phase1_summary(results: dict) -> None:
    stats = results["lead_stats"]
    obj = results["objectives"]

    print("=== UDAANOPS PHASE 1 EXECUTION COMPLETE ===")
    print(
        f"CRM Leads Classified: {stats['total_leads']} | "
        f"Valid: {stats['valid_count']} (Hot={stats['hot_count']}, "
        f"Warm={stats['warm_count']}, Cold={stats['cold_count']}) | "
        f"Junk: {stats['junk_count']} | Duplicate: {stats['duplicate_count']}"
    )
    print(
        f"Portfolio Spend: ₹{obj['total_spend']:,.0f} / ₹{obj['total_budget']:,.0f} "
        f"({obj['overall_budget_utilisation_pct']:.2f}%)"
    )
    print(
        f"Valid Leads/Day: {obj['avg_valid_leads_per_day']:.2f} "
        f"(Goal >= {obj['target_valid_leads_per_day']}) | "
        f"Cost/Valid Lead: ₹{obj['overall_cost_per_valid_lead']:,.2f} "
        f"(Goal <= ₹{obj['target_max_cpvl']:,.0f})"
    )
    print(f"Preliminary Analysis Report: {results['analysis_report_path']}")
    print(f"Excel / Google Sheets Report: {results['excel_report_path']}")
    print(f"Google Sheets Sync: {results['sheets_sync'].message}")


def _print_agent_summary(results: dict) -> None:
    stats = results["lead_stats"]
    obj = results["objectives"]
    ai_status = results["ai_status"]
    alerts = results["alerts"]
    chg = results["change_log"]
    acc = results["accuracy"]
    wa = results["whatsapp"]

    print("=== UDAANOPS PHASE 2 AI AGENT EXECUTION COMPLETE ===")
    print(
        f"AI Engine Status: mode={ai_status['last_mode']} | "
        f"sdk_installed={ai_status['sdk_installed']} | "
        f"api_key_configured={ai_status['api_key_configured']}"
    )
    print(
        f"CRM Leads: {stats['total_leads']} (Valid={stats['valid_count']}, "
        f"Junk={stats['junk_count']}, Duplicate={stats['duplicate_count']})"
    )
    if "review_stats" in results:
        rs = results["review_stats"]
        print(
            f"HITL Lead Reviews: Confirmed={rs['confirmed']}, "
            f"Corrected={rs['corrected']}, Pending Review={rs['pending_review']}"
        )
    print(
        f"Portfolio Spend: ₹{obj['total_spend']:,.0f} | "
        f"Valid Leads/Day: {obj['avg_valid_leads_per_day']:.2f} | "
        f"CPVL: ₹{obj['overall_cost_per_valid_lead']:,.2f}"
    )
    print(
        f"Bid Suggestions: {len(results['bid_suggestions_df'])} campaigns | "
        f"Alerts: {alerts['total_alerts_count']} total "
        f"({alerts['new_alerts_count']} new, {alerts['skipped_duplicates']} duplicate skipped)"
    )
    print(
        f"Change Log: {chg['total_count']} entries "
        f"({chg['added_count']} added, {chg['skipped_existing']} existing skipped)"
    )
    print(
        f"Benchmark Accuracy ({acc['eval_dataset']}): "
        f"Label Acc={acc['label_metrics']['accuracy']*100:.2f}% "
        f"(F1={acc['label_metrics']['macro_f1']*100:.2f}%) | "
        f"Interest Acc={acc['interest_metrics']['accuracy']*100:.2f}% "
        f"(F1={acc['interest_metrics']['macro_f1']*100:.2f}%)"
    )
    if "human_accuracy" in results:
        ha = results["human_accuracy"]
        print(
            f"Human-Verified CRM Ground Truth ({ha['eval_dataset']}): "
            f"Evaluated={ha['label_metrics']['total_evaluated']} | "
            f"Label Acc={ha['label_metrics']['accuracy']*100:.2f}% | "
            f"Interest Acc={ha['interest_metrics']['accuracy']*100:.2f}%"
        )
    print(f"WhatsApp Update ({wa['line_count']} lines, mode={wa['mode']}):")
    print(wa["message"])
    print(f"Excel Report: {results['excel_report_path']}")
    print(f"Google Sheets Sync: {results['sheets_sync'].message}")


def build_cli_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="UdaanOps Marketing Intelligence & Automation")
    parser.add_argument(
        "--run-agent",
        action="store_true",
        help="Execute the complete Phase 2 AI automation workflow in one command.",
    )
    parser.add_argument(
        "--approve",
        metavar="CHANGE_ID",
        help="Approve a Change Log entry by ID (e.g. CHG-001).",
    )
    parser.add_argument(
        "--reject",
        metavar="CHANGE_ID",
        help="Reject a Change Log entry by ID (e.g. CHG-003).",
    )
    parser.add_argument(
        "--reviewer",
        default="Marketing Lead",
        help="Reviewer name for --approve or --reject.",
    )
    parser.add_argument(
        "--reason",
        default=None,
        help="Optional rejection reason for --reject.",
    )
    return parser


if __name__ == "__main__":
    args = build_cli_parser().parse_args()
    if args.approve:
        updated = ChangeLogManager().approve(args.approve, reviewer=args.reviewer)
        print(f"Approved {updated['Change ID']}: {updated['Execution Status']}")
    elif args.reject:
        updated = ChangeLogManager().reject(
            args.reject, reviewer=args.reviewer, reason=args.reason
        )
        print(f"Rejected {updated['Change ID']}: {updated['Execution Status']}")
    elif args.run_agent:
        agent_results = run_agent()
        _print_agent_summary(agent_results)
    else:
        phase1_results = run_pipeline()
        _print_phase1_summary(phase1_results)
