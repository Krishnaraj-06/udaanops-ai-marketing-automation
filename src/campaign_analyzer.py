"""Campaign and daily performance analytics for Nova Institute of Management."""

from __future__ import annotations

from typing import Any

import pandas as pd

from src.config import (
    TARGET_MAX_COST_PER_VALID_LEAD,
    TARGET_VALID_LEADS_PER_DAY,
)


def _safe_div(numerator: float, denominator: float) -> float | None:
    if denominator == 0 or pd.isna(denominator):
        return None
    return float(numerator) / float(denominator)


def enrich_campaign_daily(
    campaign_df: pd.DataFrame, classified_crm_df: pd.DataFrame
) -> pd.DataFrame:
    """Enrich daily campaign rows with derived metrics and attributed CRM counts.

    Attribution relies on exact matching between CRM `Source` and `Campaign` name.
    Platform-reported `Leads (platform)` and CRM enquiries are kept strictly distinct.
    """
    enriched = campaign_df.copy()

    crm_daily = (
        classified_crm_df.groupby(["Date", "Source"])
        .agg(
            crm_total=("Lead ID", "count"),
            crm_valid=("Label", lambda s: int((s == "Valid").sum())),
            crm_junk=("Label", lambda s: int((s == "Junk").sum())),
            crm_duplicate=("Label", lambda s: int((s == "Duplicate").sum())),
        )
        .reset_index()
        .rename(columns={"Source": "Campaign"})
    )

    enriched = enriched.merge(crm_daily, on=["Date", "Campaign"], how="left")
    for col in ("crm_total", "crm_valid", "crm_junk", "crm_duplicate"):
        enriched[col] = enriched[col].fillna(0).astype(int)

    enriched = enriched.rename(
        columns={
            "crm_total": "Total CRM Enquiries",
            "crm_valid": "Valid CRM Leads",
            "crm_junk": "Junk CRM Leads",
            "crm_duplicate": "Duplicate CRM Leads",
        }
    )

    enriched["CTR (%)"] = (
        enriched["Clicks"] / enriched["Impressions"].replace(0, pd.NA) * 100
    ).round(2)
    enriched["Platform Conv. Rate (%)"] = (
        enriched["Leads (platform)"] / enriched["Clicks"].replace(0, pd.NA) * 100
    ).round(2)
    enriched["Valid CRM Conv. Rate (%)"] = (
        enriched["Valid CRM Leads"] / enriched["Clicks"].replace(0, pd.NA) * 100
    ).round(2)
    enriched["Cost Per Platform Lead (₹)"] = (
        enriched["Cost (₹)"] / enriched["Leads (platform)"].replace(0, pd.NA)
    ).round(2)
    enriched["Cost Per Valid Lead (₹)"] = (
        enriched["Cost (₹)"] / enriched["Valid CRM Leads"].replace(0, pd.NA)
    ).round(2)
    enriched["Daily Budget Utilisation (%)"] = (
        enriched["Cost (₹)"] / enriched["Daily Budget (₹)"].replace(0, pd.NA) * 100
    ).round(2)

    return enriched


def analyze_campaigns(
    campaign_df: pd.DataFrame, classified_crm_df: pd.DataFrame
) -> pd.DataFrame:
    """Compute campaign-level performance metrics across the full campaign period."""
    enriched = enrich_campaign_daily(campaign_df, classified_crm_df)

    # Include Hot/Warm/Cold breakdown per campaign
    valid_crm = classified_crm_df[classified_crm_df["Label"] == "Valid"]
    interest_by_camp = (
        valid_crm.groupby(["Source", "Interest"])
        .size()
        .unstack(fill_value=0)
        .reindex(columns=["Hot", "Warm", "Cold"], fill_value=0)
        .reset_index()
        .rename(
            columns={
                "Source": "Campaign",
                "Hot": "Hot Leads",
                "Warm": "Warm Leads",
                "Cold": "Cold Leads",
            }
        )
    )

    summary = (
        enriched.groupby("Campaign", as_index=False)
        .agg(
            Platform=("Platform", "first"),
            **{
                "Bid Strategy": ("Bid Strategy", "first"),
                "Active Days": ("Date", "nunique"),
                "Daily Budget (₹)": ("Daily Budget (₹)", "first"),
                "Total Budget (₹)": ("Daily Budget (₹)", "sum"),
                "Total Spend (₹)": ("Cost (₹)", "sum"),
                "Impressions": ("Impressions", "sum"),
                "Clicks": ("Clicks", "sum"),
                "Platform Leads": ("Leads (platform)", "sum"),
                "Total CRM Enquiries": ("Total CRM Enquiries", "sum"),
                "Valid CRM Leads": ("Valid CRM Leads", "sum"),
                "Junk Leads": ("Junk CRM Leads", "sum"),
                "Duplicate Leads": ("Duplicate CRM Leads", "sum"),
            },
        )
        .merge(interest_by_camp, on="Campaign", how="left")
    )

    for col in ("Hot Leads", "Warm Leads", "Cold Leads"):
        summary[col] = summary[col].fillna(0).astype(int)

    summary["Valid Lead Rate (%)"] = (
        summary["Valid CRM Leads"]
        / summary["Total CRM Enquiries"].replace(0, pd.NA)
        * 100
    ).round(2)
    summary["CTR (%)"] = (
        summary["Clicks"] / summary["Impressions"].replace(0, pd.NA) * 100
    ).round(2)
    summary["Platform Conv. Rate (%)"] = (
        summary["Platform Leads"] / summary["Clicks"].replace(0, pd.NA) * 100
    ).round(2)
    summary["Valid CRM Conv. Rate (%)"] = (
        summary["Valid CRM Leads"] / summary["Clicks"].replace(0, pd.NA) * 100
    ).round(2)
    summary["Cost Per Platform Lead (₹)"] = (
        summary["Total Spend (₹)"] / summary["Platform Leads"].replace(0, pd.NA)
    ).round(2)
    summary["Cost Per Valid Lead (₹)"] = (
        summary["Total Spend (₹)"] / summary["Valid CRM Leads"].replace(0, pd.NA)
    ).round(2)
    summary["Avg Daily Spend (₹)"] = (
        summary["Total Spend (₹)"] / summary["Active Days"].replace(0, pd.NA)
    ).round(2)
    summary["Daily Budget Utilisation (%)"] = (
        summary["Total Spend (₹)"] / summary["Total Budget (₹)"].replace(0, pd.NA) * 100
    ).round(2)
    summary["Valid Leads / Day"] = (
        summary["Valid CRM Leads"] / summary["Active Days"].replace(0, pd.NA)
    ).round(2)
    summary["Meets CPL Goal (<= ₹800)"] = summary["Cost Per Valid Lead (₹)"].apply(
        lambda v: "Yes" if pd.notna(v) and v <= TARGET_MAX_COST_PER_VALID_LEAD else "No"
    )

    return summary.sort_values("Valid CRM Leads", ascending=False).reset_index(
        drop=True
    )


def analyze_daily_performance(
    campaign_df: pd.DataFrame, classified_crm_df: pd.DataFrame
) -> pd.DataFrame:
    """Compute day-by-day spend, clicks, platform leads, and CRM lead breakdown."""
    camp_daily = campaign_df.groupby("Date", as_index=False).agg(
        **{
            "Total Daily Budget (₹)": ("Daily Budget (₹)", "sum"),
            "Total Spend (₹)": ("Cost (₹)", "sum"),
            "Impressions": ("Impressions", "sum"),
            "Clicks": ("Clicks", "sum"),
            "Platform Leads": ("Leads (platform)", "sum"),
        }
    )

    crm_daily = (
        classified_crm_df.groupby("Date", as_index=False)
        .agg(
            **{
                "Total CRM Enquiries": ("Lead ID", "count"),
                "Valid Leads": ("Label", lambda s: int((s == "Valid").sum())),
                "Junk Leads": ("Label", lambda s: int((s == "Junk").sum())),
                "Duplicate Leads": ("Label", lambda s: int((s == "Duplicate").sum())),
                "Hot Leads": ("Interest", lambda s: int((s == "Hot").sum())),
                "Warm Leads": ("Interest", lambda s: int((s == "Warm").sum())),
                "Cold Leads": ("Interest", lambda s: int((s == "Cold").sum())),
            }
        )
    )

    daily = camp_daily.merge(crm_daily, on="Date", how="outer").sort_values("Date")
    int_cols = [
        "Total Daily Budget (₹)",
        "Total Spend (₹)",
        "Impressions",
        "Clicks",
        "Platform Leads",
        "Total CRM Enquiries",
        "Valid Leads",
        "Junk Leads",
        "Duplicate Leads",
        "Hot Leads",
        "Warm Leads",
        "Cold Leads",
    ]
    for col in int_cols:
        daily[col] = daily[col].fillna(0).astype(int)

    daily["CTR (%)"] = (
        daily["Clicks"] / daily["Impressions"].replace(0, pd.NA) * 100
    ).round(2)
    daily["Budget Utilisation (%)"] = (
        daily["Total Spend (₹)"]
        / daily["Total Daily Budget (₹)"].replace(0, pd.NA)
        * 100
    ).round(2)
    daily["Cost Per Valid Lead (₹)"] = (
        daily["Total Spend (₹)"] / daily["Valid Leads"].replace(0, pd.NA)
    ).round(2)
    daily["Meets Daily Lead Goal (>= 25)"] = daily["Valid Leads"].apply(
        lambda v: "Yes" if v >= TARGET_VALID_LEADS_PER_DAY else "No"
    )
    daily["Meets CPL Goal (<= ₹800)"] = daily["Cost Per Valid Lead (₹)"].apply(
        lambda v: "Yes" if pd.notna(v) and v <= TARGET_MAX_COST_PER_VALID_LEAD else "No"
    )

    return daily.reset_index(drop=True)


def evaluate_objectives(
    campaign_summary: pd.DataFrame, daily_summary: pd.DataFrame
) -> dict[str, Any]:
    """Compare portfolio totals against Nova Institute's business objectives."""
    total_days = int(len(daily_summary))
    total_spend = float(campaign_summary["Total Spend (₹)"].sum())
    total_budget = float(campaign_summary["Total Budget (₹)"].sum())
    total_impressions = int(campaign_summary["Impressions"].sum())
    total_clicks = int(campaign_summary["Clicks"].sum())
    total_platform_leads = int(campaign_summary["Platform Leads"].sum())
    total_crm_enquiries = int(campaign_summary["Total CRM Enquiries"].sum())
    total_valid_leads = int(campaign_summary["Valid CRM Leads"].sum())
    total_junk_leads = int(campaign_summary["Junk Leads"].sum())
    total_duplicate_leads = int(campaign_summary["Duplicate Leads"].sum())

    avg_valid_per_day = round(
        _safe_div(total_valid_leads, total_days) or 0.0, 2
    )
    overall_cpvl = round(
        _safe_div(total_spend, total_valid_leads) or 0.0, 2
    )
    overall_cppl = round(
        _safe_div(total_spend, total_platform_leads) or 0.0, 2
    )
    overall_ctr = round(
        (_safe_div(total_clicks, total_impressions) or 0.0) * 100, 2
    )
    overall_budget_util = round(
        (_safe_div(total_spend, total_budget) or 0.0) * 100, 2
    )
    days_meeting_lead_goal = int(
        (daily_summary["Valid Leads"] >= TARGET_VALID_LEADS_PER_DAY).sum()
    )
    days_meeting_cpl_goal = int(
        (daily_summary["Cost Per Valid Lead (₹)"] <= TARGET_MAX_COST_PER_VALID_LEAD).sum()
    )

    return {
        "total_days": total_days,
        "total_budget": total_budget,
        "total_spend": total_spend,
        "overall_budget_utilisation_pct": overall_budget_util,
        "total_impressions": total_impressions,
        "total_clicks": total_clicks,
        "overall_ctr_pct": overall_ctr,
        "total_platform_leads": total_platform_leads,
        "total_crm_enquiries": total_crm_enquiries,
        "total_valid_leads": total_valid_leads,
        "total_junk_leads": total_junk_leads,
        "total_duplicate_leads": total_duplicate_leads,
        "avg_valid_leads_per_day": avg_valid_per_day,
        "target_valid_leads_per_day": TARGET_VALID_LEADS_PER_DAY,
        "meets_daily_lead_goal": avg_valid_per_day >= TARGET_VALID_LEADS_PER_DAY,
        "days_meeting_lead_goal": days_meeting_lead_goal,
        "overall_cost_per_valid_lead": overall_cpvl,
        "overall_cost_per_platform_lead": overall_cppl,
        "target_max_cpvl": TARGET_MAX_COST_PER_VALID_LEAD,
        "meets_cpvl_goal": overall_cpvl <= TARGET_MAX_COST_PER_VALID_LEAD,
        "days_meeting_cpl_goal": days_meeting_cpl_goal,
    }
