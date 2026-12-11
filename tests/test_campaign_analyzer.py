"""Unit and integration tests for campaign and daily performance analytics."""

import pandas as pd
import pytest

from src.campaign_analyzer import (
    analyze_campaigns,
    analyze_daily_performance,
    evaluate_objectives,
)
from src.data_cleaner import clean_campaign_data, clean_crm_leads
from src.data_loader import load_all_data
from src.lead_classifier import classify_leads


def test_campaign_calculations_and_zero_lead_edge_case():
    camp = clean_campaign_data(
        pd.DataFrame(
            [
                {
                    "Date": "2026-11-26",
                    "Platform": "Google Ads",
                    "Campaign": "Google Search – Brand",
                    "Bid Strategy": "Manual CPC",
                    "Target CPA (₹)": None,
                    "Max CPC (₹)": 25,
                    "Daily Budget (₹)": 1500,
                    "Impressions": 500,
                    "Clicks": 50,
                    "Cost (₹)": 1200,
                    "Leads (platform)": 0,
                    "Search Impr. Share (%)": 60,
                    "Impr. Share Lost – Budget (%)": 35,
                    "Impr. Share Lost – Rank (%)": 5,
                    "Frequency": None,
                }
            ]
        )
    )
    crm = classify_leads(
        clean_crm_leads(
            pd.DataFrame(
                [
                    {
                        "Lead ID": "L1",
                        "Date": "2026-11-26",
                        "Time": "10:00",
                        "Source": "Google Search – Brand",
                        "Name": "Priya Joshi",
                        "Phone": "9811223344",
                        "Email": "priya@example.com",
                        "City": "Pune",
                        "Course Interested": "MBA",
                        "Message": "Please call",
                    },
                    {
                        "Lead ID": "L2",
                        "Date": "2026-11-26",
                        "Time": "11:00",
                        "Source": "Google Search – Brand",
                        "Name": "Rohan Kale",
                        "Phone": "9811223345",
                        "Email": "rohan@example.com",
                        "City": "Pune",
                        "Course Interested": "PGDM",
                        "Message": "Fee structure?",
                    },
                ]
            )
        )
    )

    summary = analyze_campaigns(camp, crm)
    row = summary.iloc[0]
    assert row["Total Spend (₹)"] == 1200
    assert row["CTR (%)"] == pytest.approx(10.0)
    assert row["Platform Leads"] == 0
    assert pd.isna(row["Cost Per Platform Lead (₹)"])
    assert row["Valid CRM Leads"] == 2
    assert row["Cost Per Valid Lead (₹)"] == pytest.approx(600.0)
    assert row["Valid CRM Conv. Rate (%)"] == pytest.approx(4.0)
    assert row["Daily Budget Utilisation (%)"] == pytest.approx(80.0)


def test_full_dataset_campaign_analytics():
    raw_camp, raw_crm = load_all_data()
    camp = clean_campaign_data(raw_camp)
    crm = classify_leads(clean_crm_leads(raw_crm))

    camp_summary = analyze_campaigns(camp, crm)
    daily_summary = analyze_daily_performance(camp, crm)
    objectives = evaluate_objectives(camp_summary, daily_summary)

    assert len(camp_summary) == 4
    assert len(daily_summary) == 14
    assert objectives["total_spend"] == pytest.approx(164922.0)
    assert objectives["total_budget"] == pytest.approx(189000.0)
    assert objectives["total_platform_leads"] == 585
    assert objectives["total_crm_enquiries"] == 436
    assert objectives["total_valid_leads"] == 304
    assert objectives["avg_valid_leads_per_day"] == pytest.approx(21.71, abs=0.01)
    assert objectives["overall_cost_per_valid_lead"] == pytest.approx(542.51, abs=0.01)
    assert objectives["meets_daily_lead_goal"] is False
    assert objectives["meets_cpvl_goal"] is True
