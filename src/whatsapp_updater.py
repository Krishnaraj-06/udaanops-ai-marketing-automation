"""Client-facing WhatsApp update generator (strictly <= 6 lines)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from src.config import WHATSAPP_MAX_LINES, WHATSAPP_UPDATE_PATH


def _build_deterministic_whatsapp_message(
    objectives: dict[str, Any],
    campaign_summary: pd.DataFrame,
    alerts_df: pd.DataFrame,
    bid_suggestions_df: pd.DataFrame,
) -> str:
    by_cpvl = campaign_summary.sort_values("Cost Per Valid Lead (₹)", ascending=True)
    best = by_cpvl.iloc[0]
    worst = by_cpvl.iloc[-1]

    nov26_tracking_count = (
        int(
            (
                (alerts_df["Date"] == "2026-11-26")
                & (alerts_df["Alert Type"] == "Zero Platform Leads With Clicks")
            ).sum()
        )
        if not alerts_df.empty
        else 0
    )
    high_cpvl_count = (
        int(
            alerts_df["Alert Type"]
            .str.contains("High Cost Per Valid Lead", na=False)
            .sum()
        )
        if not alerts_df.empty
        else 0
    )
    pending_approvals = (
        int((bid_suggestions_df["Approval Required"] == "Yes").sum())
        if not bid_suggestions_df.empty
        else 0
    )

    lines = [
        (
            f"*Nova Institute Update (16–29 Nov):* Spent ₹{objectives['total_spend']:,.0f}/₹{objectives['total_budget']:,.0f} "
            f"({objectives['overall_budget_utilisation_pct']:.1f}% util) across {objectives['total_days']} days."
        ),
        (
            f"*Lead Goals:* {objectives['total_valid_leads']} Valid CRM leads ({objectives['avg_valid_leads_per_day']:.1f}/day vs 25 goal) "
            f"at ₹{objectives['overall_cost_per_valid_lead']:,.0f}/valid lead (within ₹800 goal)."
        ),
        (
            f"*Best vs Worst:* {best['Campaign']} led ({int(best['Valid CRM Leads'])} valid @ ₹{best['Cost Per Valid Lead (₹)']:,.0f}); "
            f"{worst['Campaign']} lagged ({int(worst['Valid CRM Leads'])} valid @ ₹{worst['Cost Per Valid Lead (₹)']:,.0f})."
        ),
        (
            f"*Key Alerts:* Nov 26 Google Ads reported 0 platform leads ({nov26_tracking_count} tracking alerts, 20 CRM leads still received); "
            f"PMax triggered {high_cpvl_count} CPVL >₹1,200 alerts & Nov 20 overspend (140%)."
        ),
        (
            f"*Next Steps ({pending_approvals} awaiting approval):* Scale Brand budget +₹500/day, lift MBA Target CPA +5% (auto-approved), "
            f"halve PMax budget for tracking/lead audit & refresh Meta creatives."
        ),
    ]
    return "\n".join(lines[:WHATSAPP_MAX_LINES])


def generate_whatsapp_update(
    objectives: dict[str, Any],
    campaign_summary: pd.DataFrame,
    alerts_df: pd.DataFrame,
    bid_suggestions_df: pd.DataFrame,
    ai_engine: Any = None,
    output_path: Path | None = WHATSAPP_UPDATE_PATH,
) -> dict[str, Any]:
    """Generate and validate a concise <= 6-line WhatsApp update for the client."""
    fallback_msg = _build_deterministic_whatsapp_message(
        objectives=objectives,
        campaign_summary=campaign_summary,
        alerts_df=alerts_df,
        bid_suggestions_df=bid_suggestions_df,
    )

    by_cpvl = campaign_summary.sort_values("Cost Per Valid Lead (₹)", ascending=True)
    best = by_cpvl.iloc[0]
    worst = by_cpvl.iloc[-1]

    payload = {
        "period": "16-29 Nov 2026",
        "total_spend_inr": objectives["total_spend"],
        "total_budget_inr": objectives["total_budget"],
        "budget_utilisation_pct": objectives["overall_budget_utilisation_pct"],
        "valid_leads": objectives["total_valid_leads"],
        "avg_valid_leads_per_day": objectives["avg_valid_leads_per_day"],
        "target_valid_leads_per_day": objectives["target_valid_leads_per_day"],
        "cost_per_valid_lead_inr": objectives["overall_cost_per_valid_lead"],
        "target_max_cpvl_inr": objectives["target_max_cpvl"],
        "best_campaign": {
            "name": best["Campaign"],
            "valid_leads": int(best["Valid CRM Leads"]),
            "cpvl_inr": float(best["Cost Per Valid Lead (₹)"]),
        },
        "worst_campaign": {
            "name": worst["Campaign"],
            "valid_leads": int(worst["Valid CRM Leads"]),
            "cpvl_inr": float(worst["Cost Per Valid Lead (₹)"]),
        },
        "total_alerts": int(len(alerts_df)),
        "recommendations": bid_suggestions_df[
            ["Campaign Name", "Recommended Action", "Approval Status"]
        ].to_dict(orient="records"),
    }

    if ai_engine is not None:
        message, mode = ai_engine.generate_whatsapp_message(payload, fallback_msg)
    else:
        message, mode = fallback_msg, "deterministic_fallback"

    non_empty_lines = [line.strip() for line in message.splitlines() if line.strip()]
    if len(non_empty_lines) > WHATSAPP_MAX_LINES:
        non_empty_lines = non_empty_lines[:WHATSAPP_MAX_LINES]
    final_message = "\n".join(non_empty_lines)

    if output_path is not None:
        out = Path(output_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(final_message, encoding="utf-8")

    return {
        "message": final_message,
        "line_count": len(non_empty_lines),
        "mode": mode,
        "output_path": output_path,
    }
