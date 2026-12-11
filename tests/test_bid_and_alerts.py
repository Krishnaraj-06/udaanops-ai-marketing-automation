"""Tests for Bid Suggestion Engine (agency rules) and Alert Engine."""

import pandas as pd
import pytest

from src.alert_engine import evaluate_daily_alerts
from src.bid_suggester import evaluate_approval_rule, generate_bid_suggestions
from src.campaign_analyzer import (
    analyze_campaigns,
    enrich_campaign_daily,
)
from src.data_cleaner import clean_campaign_data, clean_crm_leads
from src.data_loader import load_all_data
from src.lead_classifier import classify_leads


def test_agency_approval_rules_exact_thresholds():
    # Exactly 5% (up or down) -> auto-approved
    assert evaluate_approval_rule("bid_or_target", 5.0) == ("No", "Auto-Approved")
    assert evaluate_approval_rule("bid_or_target", -5.0) == ("No", "Auto-Approved")
    assert evaluate_approval_rule("bid_or_target", 3.5) == ("No", "Auto-Approved")

    # Above 5% -> requires human approval
    assert evaluate_approval_rule("bid_or_target", 5.1) == ("Yes", "Pending")
    assert evaluate_approval_rule("bid_or_target", -8.0) == ("Yes", "Pending")

    # Any budget change requires human approval
    assert evaluate_approval_rule("budget", 0.0) == ("Yes", "Pending")
    assert evaluate_approval_rule("bid_and_budget", 2.0) == ("Yes", "Pending")

    # Pausing a campaign requires human approval
    assert evaluate_approval_rule("pause", 0.0) == ("Yes", "Pending")

    # Creative edits by AI are strictly prohibited
    with pytest.raises(ValueError, match="prohibited"):
        evaluate_approval_rule("creative_recommendation", 0.0, touches_creative_edit=True)


def test_bid_suggestions_generated_for_all_four_campaigns():
    raw_camp, raw_crm = load_all_data()
    camp = clean_campaign_data(raw_camp)
    crm = classify_leads(clean_crm_leads(raw_crm))
    enriched = enrich_campaign_daily(camp, crm)
    summary = analyze_campaigns(camp, crm)

    bid_df, mode = generate_bid_suggestions(summary, enriched, ai_engine=None)
    assert mode == "deterministic_fallback"
    assert len(bid_df) == 4
    assert set(bid_df["Campaign Name"]) == {
        "Google Search – Brand",
        "Google Search – MBA Admissions",
        "Google Performance Max",
        "Meta Lead Form",
    }

    mba_row = bid_df[bid_df["Campaign Name"] == "Google Search – MBA Admissions"].iloc[0]
    assert mba_row["Approval Required"] == "No"
    assert mba_row["Approval Status"] == "Auto-Approved"

    for camp_name in ("Google Search – Brand", "Google Performance Max", "Meta Lead Form"):
        r = bid_df[bid_df["Campaign Name"] == camp_name].iloc[0]
        assert r["Approval Required"] == "Yes"
        assert r["Approval Status"] == "Pending"


def _daily_row(
    date: str,
    campaign: str = "Test Campaign",
    budget: float = 1000.0,
    cost: float = 900.0,
    clicks: int = 50,
    platform_leads: int = 5,
    crm_total: int = 5,
    valid_crm: int = 4,
) -> pd.DataFrame:
    cpvl = round(cost / valid_crm, 2) if valid_crm > 0 else pd.NA
    return pd.DataFrame(
        [
            {
                "Date": pd.Timestamp(date),
                "Campaign": campaign,
                "Daily Budget (₹)": budget,
                "Cost (₹)": cost,
                "Clicks": clicks,
                "Leads (platform)": platform_leads,
                "Total CRM Enquiries": crm_total,
                "Valid CRM Leads": valid_crm,
                "Cost Per Valid Lead (₹)": cpvl,
            }
        ]
    )


def test_alert_zero_clicks_and_zero_leads_no_alert(tmp_path):
    df = _daily_row(
        "2026-11-25",
        cost=0.0,
        clicks=0,
        platform_leads=0,
        crm_total=0,
        valid_crm=0,
    )
    res = evaluate_daily_alerts(
        df, reference_date="2026-11-26", history_path=tmp_path / "alerts.json"
    )
    assert res["new_alerts_count"] == 0


def test_alert_clicks_with_zero_platform_leads_distinguishes_crm(tmp_path):
    df = _daily_row(
        "2026-11-26",
        campaign="Google Search – Brand",
        budget=1500.0,
        cost=1482.0,
        clicks=66,
        platform_leads=0,
        crm_total=8,
        valid_crm=8,
    )
    res = evaluate_daily_alerts(
        df, reference_date="2026-11-27", history_path=tmp_path / "alerts.json"
    )
    assert res["new_alerts_count"] == 1
    alert = res["new_alerts_df"].iloc[0]
    assert alert["Alert Type"] == "Zero Platform Leads With Clicks"
    assert "8 enquiries" in alert["Explanation"]
    assert "8 Valid CRM leads" in alert["Explanation"]


def test_alert_cpvl_above_1200_and_overspend_above_120_pct(tmp_path):
    df = pd.concat(
        [
            _daily_row(
                "2026-11-20",
                campaign="Google Performance Max",
                budget=4000.0,
                cost=5612.0,
                clicks=377,
                platform_leads=29,
                crm_total=11,
                valid_crm=2,
            ),
            # Exact boundary checks: 120.0% budget & ₹1,200 CPVL must NOT trigger
            _daily_row(
                "2026-11-21",
                campaign="Boundary Campaign",
                budget=1000.0,
                cost=1200.0,
                clicks=40,
                platform_leads=2,
                crm_total=1,
                valid_crm=1,
            ),
        ],
        ignore_index=True,
    )
    res = evaluate_daily_alerts(
        df, reference_date="2026-11-22", history_path=tmp_path / "alerts.json"
    )
    types = set(res["new_alerts_df"]["Alert Type"])
    assert types == {
        "High Cost Per Valid Lead (> ₹1,200)",
        "Daily Budget Overspend (> 120%)",
    }
    assert res["new_alerts_count"] == 2


def test_alert_respects_day_end_and_prevents_duplicates(tmp_path):
    history_file = tmp_path / "alerts.json"
    df = _daily_row(
        "2026-11-26",
        campaign="Google Search – Brand",
        budget=1500.0,
        cost=1482.0,
        clicks=66,
        platform_leads=0,
        crm_total=8,
        valid_crm=8,
    )

    # While 2026-11-26 is still ongoing (reference_date == 2026-11-26), no alert fires
    early = evaluate_daily_alerts(
        df, reference_date="2026-11-26", history_path=history_file
    )
    assert early["new_alerts_count"] == 0
    assert early["skipped_ongoing_days"] == 1

    # After day ends (2026-11-27), alert is created once
    first_run = evaluate_daily_alerts(
        df, reference_date="2026-11-27", history_path=history_file
    )
    assert first_run["new_alerts_count"] == 1
    assert first_run["total_alerts_count"] == 1

    # Repeated execution must NOT create duplicate alerts
    second_run = evaluate_daily_alerts(
        df, reference_date="2026-11-28", history_path=history_file
    )
    assert second_run["new_alerts_count"] == 0
    assert second_run["skipped_duplicates"] == 1
    assert second_run["total_alerts_count"] == 1
