"""Daily campaign Alert Engine with post-day checks and duplicate prevention."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from src.config import (
    ALERT_BUDGET_UTIL_THRESHOLD_PCT,
    ALERT_CPVL_THRESHOLD,
    ALERT_HISTORY_PATH,
)

ALERT_COLUMNS = [
    "Campaign",
    "Date",
    "Alert Type",
    "Severity",
    "Supporting Metrics",
    "Explanation",
    "Recommended Action",
    "Status",
]


def load_alert_history(history_path: Path = ALERT_HISTORY_PATH) -> list[dict[str, Any]]:
    """Load persisted alert records from JSON."""
    if not history_path.exists():
        return []
    content = history_path.read_text(encoding="utf-8").strip()
    if not content:
        return []
    data = json.loads(content)
    return data if isinstance(data, list) else []


def save_alert_history(
    alerts: list[dict[str, Any]], history_path: Path = ALERT_HISTORY_PATH
) -> None:
    """Persist deduplicated alert history to JSON."""
    history_path.parent.mkdir(parents=True, exist_ok=True)
    history_path.write_text(
        json.dumps(alerts, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def evaluate_daily_alerts(
    enriched_campaign_df: pd.DataFrame,
    reference_date: str | pd.Timestamp | None = None,
    history_path: Path | None = ALERT_HISTORY_PATH,
) -> dict[str, Any]:
    """Evaluate daily campaign performance after each day ends and prevent duplicates.

    Triggers when, for a completed day (`date < reference_date`):
    A. Clicks > 0 and Leads (platform) == 0
    B. Cost per Valid CRM Lead > ₹1,200 (or Valid CRM Leads == 0 with spend > ₹1,200)
    C. Spend > 120% of Daily Budget
    """
    ref_dt = (
        pd.Timestamp(reference_date).normalize()
        if reference_date is not None
        else pd.Timestamp.today().normalize()
    )

    existing_history = (
        load_alert_history(history_path) if history_path is not None else []
    )
    seen_keys = {
        (item["Campaign"], item["Date"], item["Alert Type"])
        for item in existing_history
    }

    now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")
    new_alerts: list[dict[str, Any]] = []
    skipped_duplicates = 0
    skipped_ongoing_days = 0

    df_sorted = enriched_campaign_df.sort_values(["Date", "Campaign"]).reset_index(
        drop=True
    )

    for _, row in df_sorted.iterrows():
        row_dt = pd.Timestamp(row["Date"]).normalize()
        if row_dt >= ref_dt:
            skipped_ongoing_days += 1
            continue

        date_str = row_dt.strftime("%Y-%m-%d")
        campaign = str(row["Campaign"])
        clicks = int(row["Clicks"])
        platform_leads = int(row["Leads (platform)"])
        cost = float(row["Cost (₹)"])
        daily_budget = float(row["Daily Budget (₹)"])
        crm_total = int(row.get("Total CRM Enquiries", 0))
        valid_crm = int(row.get("Valid CRM Leads", 0))
        cpvl = row.get("Cost Per Valid Lead (₹)")
        budget_util = (cost / daily_budget * 100.0) if daily_budget > 0 else 0.0

        candidates: list[dict[str, Any]] = []

        # Condition A: Clicks > 0 with 0 platform-reported leads
        if clicks > 0 and platform_leads == 0:
            if crm_total > 0:
                explanation = (
                    f"Platform reported 0 leads despite {clicks} clicks and ₹{cost:,.0f} spend, "
                    f"whereas CRM captured {crm_total} enquiries ({valid_crm} Valid CRM leads) on {date_str}. "
                    "This points to a platform conversion tracking/tag outage rather than zero demand."
                )
                action = (
                    "Audit Google/Meta conversion tags and GTM triggers for "
                    f"{date_str} immediately; reconcile platform conversion import with CRM."
                )
            else:
                explanation = (
                    f"Campaign received {clicks} clicks (₹{cost:,.0f} spend) with 0 platform-reported leads "
                    f"and 0 CRM enquiries on {date_str}."
                )
                action = (
                    "Inspect landing page uptime, lead form submission flow, and keyword/audience relevance."
                )
            candidates.append(
                {
                    "Campaign": campaign,
                    "Date": date_str,
                    "Alert Type": "Zero Platform Leads With Clicks",
                    "Severity": "High",
                    "Supporting Metrics": (
                        f"Clicks: {clicks} | Platform Leads: 0 | Spend: ₹{cost:,.0f} | "
                        f"CRM Enquiries: {crm_total} (Valid: {valid_crm})"
                    ),
                    "Explanation": explanation,
                    "Recommended Action": action,
                    "Status": "New",
                    "Created At": now_iso,
                }
            )

        # Condition B: Cost per Valid CRM Lead > ₹1,200
        cpvl_triggered = False
        cpvl_display = "N/A (0 Valid Leads)"
        if valid_crm > 0 and pd.notna(cpvl) and float(cpvl) > ALERT_CPVL_THRESHOLD:
            cpvl_triggered = True
            cpvl_display = f"₹{float(cpvl):,.2f}"
        elif valid_crm == 0 and cost > ALERT_CPVL_THRESHOLD:
            cpvl_triggered = True

        if cpvl_triggered:
            candidates.append(
                {
                    "Campaign": campaign,
                    "Date": date_str,
                    "Alert Type": "High Cost Per Valid Lead (> ₹1,200)",
                    "Severity": "High",
                    "Supporting Metrics": (
                        f"Spend: ₹{cost:,.0f} | Valid CRM Leads: {valid_crm} | "
                        f"CPVL: {cpvl_display} | Platform Leads: {platform_leads} | CRM Total: {crm_total}"
                    ),
                    "Explanation": (
                        f"Daily cost per valid CRM lead reached {cpvl_display} on {date_str}, "
                        f"exceeding the ₹{ALERT_CPVL_THRESHOLD:,.0f} alert threshold "
                        f"(and 50%+ above the ₹800 client goal). Platform reported {platform_leads} leads, "
                        f"but only {valid_crm} of {crm_total} CRM enquiries were Valid."
                    ),
                    "Recommended Action": (
                        "Review search terms/placements and lead quality filters; "
                        "propose budget cut or pause via Change Log (requires human approval)."
                    ),
                    "Status": "New",
                    "Created At": now_iso,
                }
            )

        # Condition C: Spend > 120% of Daily Budget
        if budget_util > ALERT_BUDGET_UTIL_THRESHOLD_PCT:
            candidates.append(
                {
                    "Campaign": campaign,
                    "Date": date_str,
                    "Alert Type": "Daily Budget Overspend (> 120%)",
                    "Severity": "High",
                    "Supporting Metrics": (
                        f"Spend: ₹{cost:,.0f} | Daily Budget: ₹{daily_budget:,.0f} | "
                        f"Utilisation: {budget_util:.1f}% | Valid CRM Leads: {valid_crm}"
                    ),
                    "Explanation": (
                        f"Campaign spent ₹{cost:,.0f} against a ₹{daily_budget:,.0f} daily budget "
                        f"({budget_util:.1f}% utilisation) on {date_str}, exceeding the 120% agency ceiling."
                    ),
                    "Recommended Action": (
                        "Verify platform daily budget pacing/overdelivery and apply spend cap or "
                        "budget reduction via human-approved Change Log entry."
                    ),
                    "Status": "New",
                    "Created At": now_iso,
                }
            )

        for alert in candidates:
            key = (alert["Campaign"], alert["Date"], alert["Alert Type"])
            if key in seen_keys:
                skipped_duplicates += 1
                continue
            seen_keys.add(key)
            new_alerts.append(alert)

    # Mark previously stored alerts as "Logged" while keeping newly created ones "New"
    combined_history = []
    for old in existing_history:
        copy_old = dict(old)
        if copy_old.get("Status") == "New":
            copy_old["Status"] = "Logged"
        combined_history.append(copy_old)
    combined_history.extend(new_alerts)

    if history_path is not None:
        save_alert_history(combined_history, history_path)

    all_df = (
        pd.DataFrame(combined_history)[ALERT_COLUMNS]
        if combined_history
        else pd.DataFrame(columns=ALERT_COLUMNS)
    )
    new_df = (
        pd.DataFrame(new_alerts)[ALERT_COLUMNS]
        if new_alerts
        else pd.DataFrame(columns=ALERT_COLUMNS)
    )

    return {
        "new_alerts_df": new_df,
        "all_alerts_df": all_df,
        "new_alerts_count": len(new_alerts),
        "total_alerts_count": len(combined_history),
        "skipped_duplicates": skipped_duplicates,
        "skipped_ongoing_days": skipped_ongoing_days,
    }
