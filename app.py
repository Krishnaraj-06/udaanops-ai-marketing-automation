"""UdaanOps — Product-Grade Marketing Intelligence & Human-in-the-Loop Dashboard."""

from __future__ import annotations

import os
from html import escape

import altair as alt
import pandas as pd
import streamlit as st
from dotenv import load_dotenv

from src.accuracy_monitor import (
    evaluate_classification_accuracy,
    evaluate_human_verified_ground_truth,
    load_accuracy_history,
)
from src.alert_engine import load_alert_history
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
    GOLD_EVAL_DATASET_PATH,
    HUMAN_VERIFIED_GROUND_TRUTH_PATH,
    LEAD_REVIEWS_PATH,
    TARGET_MAX_COST_PER_VALID_LEAD,
    TARGET_VALID_LEADS_PER_DAY,
    WHATSAPP_UPDATE_PATH,
)
from src.data_cleaner import clean_campaign_data, clean_crm_leads
from src.data_loader import load_all_data
from src.lead_classifier import classify_leads, summarize_classifications
from src.lead_review import VALID_INTERESTS, VALID_LABELS, LeadReviewManager
from src.orchestrator import run_agent

load_dotenv()

st.set_page_config(
    page_title="UdaanOps · Marketing Intelligence",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------------------------
# Product Styling (Clean Light SaaS Workspace — High Readability)
# ---------------------------------------------------------------------------
st.markdown(
    """
    <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

        html, body, [class*="css"] {
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
        }
        .stApp {
            background-color: #F6F8FB;
        }
        .block-container {
            padding-top: 1.25rem;
            padding-bottom: 2.5rem;
            max-width: 1280px;
        }

        /* Sidebar */
        section[data-testid="stSidebar"] {
            background-color: #FFFFFF;
            border-right: 1px solid #E5E7EB;
        }
        section[data-testid="stSidebar"] .block-container {
            padding-top: 1.2rem;
        }
        .brand-box {
            display: flex;
            align-items: center;
            gap: 0.65rem;
            padding: 0.25rem 0 0.85rem 0;
            border-bottom: 1px solid #F1F5F9;
            margin-bottom: 0.85rem;
        }
        .brand-icon {
            width: 34px;
            height: 34px;
            border-radius: 8px;
            background: #1E3A8A;
            color: #FFFFFF;
            display: flex;
            align-items: center;
            justify-content: center;
            font-weight: 700;
            font-size: 0.95rem;
        }
        .brand-title { font-size: 1.05rem; font-weight: 700; color: #0F172A; line-height: 1.1; }
        .brand-sub { font-size: 0.74rem; color: #64748B; }
        .nav-section {
            font-size: 0.68rem;
            font-weight: 700;
            letter-spacing: 0.08em;
            text-transform: uppercase;
            color: #94A3B8;
            margin: 0.85rem 0 0.35rem 0;
        }

        /* Header */
        .page-hdr {
            display: flex;
            justify-content: space-between;
            align-items: flex-start;
            flex-wrap: wrap;
            gap: 0.75rem;
            margin-bottom: 1rem;
        }
        .page-title {
            font-size: 1.55rem;
            font-weight: 700;
            color: #0F172A;
            letter-spacing: -0.02em;
            margin: 0;
        }
        .page-sub { font-size: 0.86rem; color: #64748B; margin-top: 0.2rem; }
        .pill-row { display: flex; flex-wrap: wrap; gap: 0.45rem; align-items: center; }
        .pill {
            display: inline-flex;
            align-items: center;
            gap: 0.3rem;
            font-size: 0.74rem;
            font-weight: 600;
            padding: 0.24rem 0.65rem;
            border-radius: 999px;
            border: 1px solid #E2E8F0;
            background: #FFFFFF;
            color: #334155;
        }
        .pill-green { background: #ECFDF5; border-color: #A7F3D0; color: #065F46; }
        .pill-amber { background: #FFFBEB; border-color: #FDE68A; color: #92400E; }
        .pill-blue { background: #EFF6FF; border-color: #BFDBFE; color: #1E40AF; }
        .pill-red { background: #FEF2F2; border-color: #FECACA; color: #991B1B; }

        /* KPI / Stat Cards */
        .stat-card {
            background: #FFFFFF;
            border: 1px solid #E5E7EB;
            border-radius: 12px;
            padding: 1rem 1.15rem;
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.03);
            display: flex;
            justify-content: space-between;
            align-items: center;
            height: 100%;
        }
        .stat-label {
            font-size: 0.72rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.04em;
            color: #64748B;
            margin-bottom: 0.25rem;
        }
        .stat-value {
            font-size: 1.55rem;
            font-weight: 700;
            font-variant-numeric: tabular-nums;
            line-height: 1.15;
        }
        .stat-sub { font-size: 0.76rem; color: #64748B; margin-top: 0.3rem; }
        .stat-icon {
            width: 36px;
            height: 36px;
            border-radius: 9px;
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 1rem;
            font-weight: 700;
            flex-shrink: 0;
        }
        .ic-amber { background: #FEF3C7; color: #D97706; }
        .ic-green { background: #DCFCE7; color: #16A34A; }
        .ic-red { background: #FEE2E2; color: #DC2626; }
        .ic-blue { background: #DBEAFE; color: #2563EB; }
        .val-amber { color: #D97706; }
        .val-green { color: #16A34A; }
        .val-red { color: #DC2626; }
        .val-blue { color: #2563EB; }
        .val-dark { color: #0F172A; }

        /* Funnel & Insight Cards */
        .insight-strip {
            background: #FFFFFF;
            border: 1px solid #E5E7EB;
            border-radius: 12px;
            padding: 0.95rem 1.15rem;
            margin-top: 0.75rem;
            margin-bottom: 0.9rem;
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.03);
        }
        .insight-title {
            font-size: 0.78rem;
            font-weight: 700;
            color: #0F172A;
            margin-bottom: 0.25rem;
        }
        .insight-text {
            font-size: 0.82rem;
            color: #475569;
            line-height: 1.45;
        }
        .funnel-step {
            background: #F8FAFC;
            border: 1px solid #E2E8F0;
            border-radius: 10px;
            padding: 0.75rem 0.9rem;
            text-align: center;
        }
        .funnel-num {
            font-size: 1.35rem;
            font-weight: 700;
            color: #0F172A;
            font-variant-numeric: tabular-nums;
        }
        .funnel-lbl { font-size: 0.74rem; font-weight: 600; color: #475569; margin-top: 0.15rem; }
        .funnel-sub { font-size: 0.7rem; color: #64748B; margin-top: 0.1rem; }

        /* Campaign & Review Cards */
        .panel-card {
            background: #FFFFFF;
            border: 1px solid #E5E7EB;
            border-radius: 12px;
            padding: 1.05rem 1.2rem;
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.03);
            margin-bottom: 0.85rem;
        }
        .camp-mini-card {
            background: #FFFFFF;
            border: 1px solid #E5E7EB;
            border-top: 3px solid #1E3A8A;
            border-radius: 10px;
            padding: 0.95rem 1.05rem;
            height: 100%;
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.03);
        }
        .camp-mini-ok { border-top-color: #059669; }
        .camp-mini-bad { border-top-color: #DC2626; }
        .review-card {
            background: #FFFFFF;
            border: 1px solid #E5E7EB;
            border-radius: 12px;
            padding: 1.15rem 1.3rem;
            margin-bottom: 0.85rem;
            box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
        }
        .review-card-hdr {
            display: flex;
            justify-content: space-between;
            align-items: flex-start;
            gap: 1rem;
            margin-bottom: 0.8rem;
        }
        .review-title { font-size: 1rem; font-weight: 700; color: #0F172A; }
        .review-meta-line { font-size: 0.78rem; color: #64748B; margin-top: 0.15rem; }

        .kv-grid {
            display: grid;
            grid-template-columns: repeat(2, minmax(0, 1fr));
            gap: 0.65rem;
            background: #F8FAFC;
            border: 1px solid #E2E8F0;
            border-radius: 8px;
            padding: 0.8rem 0.95rem;
        }
        .kv-item-full { grid-column: 1 / -1; }
        .kv-k {
            font-size: 0.68rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.04em;
            color: #64748B;
        }
        .kv-v { font-size: 0.84rem; font-weight: 500; color: #0F172A; margin-top: 0.12rem; }

        .ai-insights-box {
            background: #EFF6FF;
            border: 1px solid #BFDBFE;
            border-radius: 10px;
            padding: 0.9rem 1rem;
            margin-bottom: 0.75rem;
        }
        .ai-insights-hdr { font-size: 0.82rem; font-weight: 700; color: #1E3A8A; margin-bottom: 0.4rem; }
        .ai-insights-item { font-size: 0.81rem; color: #1E40AF; line-height: 1.5; margin-bottom: 0.2rem; }

        /* Alert Card */
        .alert-card {
            background: #FFFFFF;
            border: 1px solid #E5E7EB;
            border-left: 4px solid #DC2626;
            border-radius: 10px;
            padding: 0.85rem 1.05rem;
            margin-bottom: 0.6rem;
        }

        /* WhatsApp Bubble */
        .wa-shell {
            background: #F0FDF4;
            border: 1px solid #BBF7D0;
            border-radius: 12px;
            padding: 1.25rem;
        }
        .wa-bubble {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 10px;
            padding: 1.1rem 1.25rem;
            font-size: 0.92rem;
            line-height: 1.7;
            color: #0F172A;
            white-space: pre-line;
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
        }
        .wa-footer {
            margin-top: 0.55rem;
            font-size: 0.74rem;
            color: #15803D;
            font-weight: 500;
            text-align: right;
        }
    </style>
    """,
    unsafe_allow_html=True,
)


def _stat_card(label: str, value: str, sub: str, color_cls: str, icon_char: str) -> str:
    return (
        f'<div class="stat-card">'
        f'<div>'
        f'<div class="stat-label">{escape(label)}</div>'
        f'<div class="stat-value val-{color_cls}">{escape(value)}</div>'
        f'<div class="stat-sub">{sub}</div>'
        f'</div>'
        f'<div class="stat-icon ic-{color_cls}">{icon_char}</div>'
        f"</div>"
    )


def _status_pill(status: str) -> str:
    s = status.strip()
    if s in ("Approved", "Auto-Approved", "Confirmed", "Goal Met", "Within Goal"):
        cls = "pill-green"
    elif s in ("Pending", "Pending Review", "Corrected"):
        cls = "pill-amber"
    elif s in ("Rejected", "Junk", "Above ₹800", "High"):
        cls = "pill-red"
    else:
        cls = "pill-blue"
    return f'<span class="pill {cls}">{escape(s)}</span>'


@st.cache_data(show_spinner=False)
def load_dashboard_state(
    input_path: str,
    reviews_mtime: float = 0.0,
) -> dict:
    """Compute Phase 1, Phase 2 & HITL state directly from source files and saved reviews."""
    _ = reviews_mtime
    raw_camp, raw_crm = load_all_data(input_path)
    camp = clean_campaign_data(raw_camp)
    raw_classified = classify_leads(clean_crm_leads(raw_crm))

    review_mgr = LeadReviewManager(
        reviews_path=LEAD_REVIEWS_PATH,
        ground_truth_path=HUMAN_VERIFIED_GROUND_TRUTH_PATH,
    )
    crm = review_mgr.apply_reviews(raw_classified)
    review_stats = review_mgr.summarize_reviews(crm)

    enriched = enrich_campaign_daily(camp, crm)
    camp_summary = analyze_campaigns(camp, crm)
    daily_summary = analyze_daily_performance(camp, crm)
    objectives = evaluate_objectives(camp_summary, daily_summary)
    lead_stats = summarize_classifications(crm)
    bid_df, _ = generate_bid_suggestions(camp_summary, enriched, ai_engine=None)
    return {
        "crm_df": crm,
        "enriched_df": enriched,
        "campaign_summary": camp_summary,
        "daily_summary": daily_summary,
        "objectives": objectives,
        "lead_stats": lead_stats,
        "review_stats": review_stats,
        "bid_suggestions": bid_df,
    }


def _load_dual_accuracy(crm_df: pd.DataFrame) -> tuple[dict, dict]:
    bench = evaluate_classification_accuracy(
        eval_csv_path=GOLD_EVAL_DATASET_PATH,
        history_path=None,
    )
    human = evaluate_human_verified_ground_truth(
        ground_truth_csv_path=HUMAN_VERIFIED_GROUND_TRUTH_PATH,
        classified_crm_df=crm_df,
        history_path=None,
    )
    return bench, human


def _execute_agent_with_progress() -> None:
    """Run the full orchestrator cleanly with live status updates and rerun."""
    try:
        with st.status("Running UdaanOps AI Agent...", expanded=True) as status_box:
            st.write("1/4 · Loading, cleaning & classifying 436 CRM leads (preserving human overrides)...")
            res = run_agent()
            st.write(
                f"2/4 · AI Engine complete (`mode={res['ai_status']['last_mode']}`, "
                f"`model={res['ai_status']['model']}`)."
            )
            st.write(
                f"3/4 · Alerts ({res['alerts']['total_alerts_count']} total) & "
                f"Change Log ({res['change_log']['total_count']} entries) updated."
            )
            if res["sheets_sync"].synced:
                st.write(f"4/4 · Google Sheets synced: {res['sheets_sync'].spreadsheet_url}")
            else:
                st.write(f"4/4 · Local Excel updated ({res['sheets_sync'].message})")
            status_box.update(label="UdaanOps AI Agent run complete!", state="complete")

        st.cache_data.clear()
        st.session_state["last_agent_banner"] = (
            f"Agent executed successfully (`mode={res['ai_status']['last_mode']}`, "
            f"`model={res['ai_status']['model']}` · "
            f"Google Sheets synced: {res['sheets_sync'].synced})."
        )
        st.rerun()
    except Exception as exc:
        st.session_state["last_agent_error"] = f"Run AI Agent failed: {exc}"
        st.error(f"Run AI Agent failed: {exc}")


# ---------------------------------------------------------------------------
# Load Current Workspace State
# ---------------------------------------------------------------------------
reviews_mtime = (
    LEAD_REVIEWS_PATH.stat().st_mtime if LEAD_REVIEWS_PATH.exists() else 0.0
)
state = load_dashboard_state(str(DEFAULT_INPUT_FILE), reviews_mtime=reviews_mtime)
obj = state["objectives"]
lead_stats = state["lead_stats"]
review_stats = state["review_stats"]
camp_df = state["campaign_summary"]
daily_df = state["daily_summary"]
crm_df = state["crm_df"]

alerts_list = load_alert_history(ALERT_HISTORY_PATH)
alerts_df = pd.DataFrame(alerts_list) if alerts_list else pd.DataFrame()
change_mgr = ChangeLogManager(CHANGE_LOG_PATH)
change_df = change_mgr.to_dataframe()
bid_df = sync_bid_suggestions_with_change_log(state["bid_suggestions"], change_df)

review_mgr = LeadReviewManager(
    reviews_path=LEAD_REVIEWS_PATH,
    ground_truth_path=HUMAN_VERIFIED_GROUND_TRUTH_PATH,
)
feedback_history = review_mgr.load_feedback_history()

wa_text = (
    WHATSAPP_UPDATE_PATH.read_text(encoding="utf-8").strip()
    if WHATSAPP_UPDATE_PATH.exists()
    else "Run `python main.py --run-agent` or click 'Run AI Agent' to generate the client WhatsApp update."
)
bench_accuracy, human_accuracy = _load_dual_accuracy(crm_df)
accuracy_history = load_accuracy_history(ACCURACY_HISTORY_PATH)

sheet_id = os.getenv("GOOGLE_SHEET_ID", "").strip()
gemini_ready = bool(
    os.getenv("GEMINI_API_KEY", "").strip() or os.getenv("GOOGLE_API_KEY", "").strip()
)
pending_camp_count = (
    int((change_df["Approval Status"] == "Pending").sum()) if not change_df.empty else 0
)
total_pending_reviews = pending_camp_count + review_stats["pending_review"]

# ---------------------------------------------------------------------------
# Sidebar Navigation
# ---------------------------------------------------------------------------
with st.sidebar:
    st.markdown(
        """
        <div class="brand-box">
            <div class="brand-icon">U</div>
            <div>
                <div class="brand-title">UdaanOps</div>
                <div class="brand-sub">Nova Institute · Pune</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    nav_options = [
        "Dashboard",
        "Review & Approve",
        "Campaign Performance",
        "Lead Intelligence",
        "Alerts & Change Log",
        "Client Update",
    ]
    if "active_page" not in st.session_state:
        st.session_state["active_page"] = "Dashboard"

    st.markdown('<div class="nav-section">Workspace</div>', unsafe_allow_html=True)
    active_page = st.radio(
        "Navigation",
        options=nav_options,
        index=nav_options.index(st.session_state["active_page"]),
        label_visibility="collapsed",
        format_func=lambda name: (
            f"Review & Approve ({total_pending_reviews})"
            if name == "Review & Approve" and total_pending_reviews > 0
            else name
        ),
    )
    st.session_state["active_page"] = active_page

    st.markdown('<div class="nav-section">Connections</div>', unsafe_allow_html=True)
    if sheet_id:
        st.link_button(
            "Open Google Sheet ↗",
            f"https://docs.google.com/spreadsheets/d/{sheet_id}/edit",
            width="stretch",
        )
    st.caption(f"Sheets Sync: {'Connected' if sheet_id else 'Local Excel'}")
    st.caption(f"Gemini AI: {'Configured' if gemini_ready else 'Deterministic Fallback'}")
    st.caption(f"Verified Leads: {review_stats['total_human_verified']}")

# Persistent agent banners
if "last_agent_banner" in st.session_state:
    st.success(st.session_state.pop("last_agent_banner"))
if "last_agent_error" in st.session_state:
    st.error(st.session_state.pop("last_agent_error"))

# Top Page Header (Single Clear Run AI Agent CTA)
hdr_left, hdr_right = st.columns([4.5, 1.35], vertical_alignment="center")
with hdr_left:
    sheets_badge = (
        '<span class="pill pill-green">● Google Sheets Synced</span>'
        if sheet_id
        else '<span class="pill pill-amber">○ Local Excel Mode</span>'
    )
    ai_badge = (
        '<span class="pill pill-green">● Gemini Live</span>'
        if gemini_ready
        else '<span class="pill pill-blue">● Deterministic Rules</span>'
    )
    rev_badge = (
        f'<span class="pill pill-amber">{total_pending_reviews} Pending Review</span>'
        if total_pending_reviews > 0
        else '<span class="pill pill-green">0 Pending Reviews</span>'
    )
    st.markdown(
        f"""
        <div class="page-hdr">
            <div>
                <h1 class="page-title">{escape(active_page)}</h1>
                <div class="page-sub">
                    Nova Institute of Management, Pune · 16–29 Nov 2026 ·
                    Targets: &ge; {TARGET_VALID_LEADS_PER_DAY} Valid Leads/Day &amp; &le; ₹{TARGET_MAX_COST_PER_VALID_LEAD:,.0f} CPVL
                </div>
            </div>
            <div class="pill-row">
                {sheets_badge}
                {ai_badge}
                {rev_badge}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
with hdr_right:
    run_clicked = st.button(
        "▶ Run AI Agent", type="primary", width="stretch", key="top_run_btn"
    )

if run_clicked:
    _execute_agent_with_progress()

# ===========================================================================
# PAGE 1: DASHBOARD (Executive Overview)
# ===========================================================================
if active_page == "Dashboard":
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.markdown(
            _stat_card(
                "Total Ad Spend",
                f"₹{obj['total_spend']:,.0f}",
                f"{obj['overall_budget_utilisation_pct']:.1f}% of ₹{obj['total_budget']:,.0f} budget",
                "blue",
                "₹",
            ),
            unsafe_allow_html=True,
        )
    with c2:
        st.markdown(
            _stat_card(
                "Valid CRM Leads",
                f"{obj['total_valid_leads']}",
                f"{lead_stats['valid_rate_pct']:.1f}% valid ({obj['total_crm_enquiries']} CRM / {obj['total_platform_leads']} platform)",
                "green",
                "✓",
            ),
            unsafe_allow_html=True,
        )
    with c3:
        st.markdown(
            _stat_card(
                "Cost Per Valid Lead",
                f"₹{obj['overall_cost_per_valid_lead']:,.2f}",
                "Goal ≤ ₹800 (Met)" if obj["meets_cpvl_goal"] else "Above ₹800 Goal",
                "green" if obj["meets_cpvl_goal"] else "red",
                "◎",
            ),
            unsafe_allow_html=True,
        )
    with c4:
        st.markdown(
            _stat_card(
                "Avg Valid Leads / Day",
                f"{obj['avg_valid_leads_per_day']:.2f}",
                f"Goal ≥ 25/day ({obj['days_meeting_lead_goal']}/{obj['total_days']} days met)",
                "amber" if not obj["meets_daily_lead_goal"] else "green",
                "◔",
            ),
            unsafe_allow_html=True,
        )

    # Plain-English Executive Takeaway Strip + Lead Reconciliation Funnel
    best_c = camp_df.sort_values("Cost Per Valid Lead (₹)").iloc[0]
    worst_c = camp_df.sort_values("Cost Per Valid Lead (₹)").iloc[-1]
    st.markdown('<div class="insight-strip">', unsafe_allow_html=True)
    in1, in2, in3 = st.columns(3)
    with in1:
        st.markdown(
            f"""
            <div class="insight-title">1. Goal Summary</div>
            <div class="insight-text">
                Cost per valid lead is <strong>₹{obj['overall_cost_per_valid_lead']:,.2f}</strong> (within ₹800 target),
                while volume averaged <strong>{obj['avg_valid_leads_per_day']:.2f}/day</strong> (short of 25/day goal).
            </div>
            """,
            unsafe_allow_html=True,
        )
    with in2:
        st.markdown(
            f"""
            <div class="insight-title">2. Best Efficiency</div>
            <div class="insight-text">
                <strong>{escape(best_c['Campaign'])}</strong> delivered <strong>{int(best_c['Valid CRM Leads'])}</strong>
                valid leads at <strong>₹{best_c['Cost Per Valid Lead (₹)']:,.2f}</strong> each — scale candidate.
            </div>
            """,
            unsafe_allow_html=True,
        )
    with in3:
        st.markdown(
            f"""
            <div class="insight-title">3. Main Bottleneck</div>
            <div class="insight-text">
                <strong>{escape(worst_c['Campaign'])}</strong> spent ₹{worst_c['Total Spend (₹)']:,.0f} for only
                <strong>{int(worst_c['Valid CRM Leads'])}</strong> valid leads (<strong>₹{worst_c['Cost Per Valid Lead (₹)']:,.2f}/lead</strong>).
            </div>
            """,
            unsafe_allow_html=True,
        )
    st.markdown("</div>", unsafe_allow_html=True)

    # 4-Step Lead Reconciliation Funnel
    f_col1, f_col2, f_col3, f_col4 = st.columns(4)
    with f_col1:
        st.markdown(
            f'<div class="funnel-step"><div class="funnel-num">{obj["total_platform_leads"]}</div>'
            f'<div class="funnel-lbl">1. Platform Leads</div>'
            f'<div class="funnel-sub">Ad platform reported</div></div>',
            unsafe_allow_html=True,
        )
    with f_col2:
        st.markdown(
            f'<div class="funnel-step"><div class="funnel-num">{obj["total_crm_enquiries"]}</div>'
            f'<div class="funnel-lbl">2. CRM Enquiries</div>'
            f'<div class="funnel-sub">Actual college leads</div></div>',
            unsafe_allow_html=True,
        )
    with f_col3:
        st.markdown(
            f'<div class="funnel-step"><div class="funnel-num" style="color:#059669;">{obj["total_valid_leads"]}</div>'
            f'<div class="funnel-lbl">3. Valid Leads</div>'
            f'<div class="funnel-sub">{lead_stats["junk_count"]} Junk · {lead_stats["duplicate_count"]} Duplicate removed</div></div>',
            unsafe_allow_html=True,
        )
    with f_col4:
        st.markdown(
            f'<div class="funnel-step"><div class="funnel-num" style="color:#DC2626;">{lead_stats["hot_count"]}</div>'
            f'<div class="funnel-lbl">4. Hot Intent Leads</div>'
            f'<div class="funnel-sub">{lead_stats["warm_count"]} Warm · {lead_stats["cold_count"]} Cold</div></div>',
            unsafe_allow_html=True,
        )

    st.write("")
    ov_left, ov_right = st.columns([2.2, 1])

    with ov_left:
        daily_chart_df = daily_df.copy()
        daily_chart_df["Date Label"] = daily_chart_df["Date"].dt.strftime("%b %d")

        base = alt.Chart(daily_chart_df).encode(
            x=alt.X("Date Label:N", sort=None, title=None, axis=alt.Axis(labelAngle=0))
        )
        spend_bars = base.mark_bar(
            color="#CBD5E1", cornerRadiusTopLeft=4, cornerRadiusTopRight=4, size=24
        ).encode(
            y=alt.Y("Total Spend (₹):Q", title="Daily Spend (₹)"),
            tooltip=[
                alt.Tooltip("Date Label:N", title="Date"),
                alt.Tooltip("Total Spend (₹):Q", format=",.0f", title="Spend (₹)"),
                alt.Tooltip("Valid Leads:Q", title="Valid Leads"),
                alt.Tooltip("Platform Leads:Q", title="Platform Leads"),
                alt.Tooltip("Cost Per Valid Lead (₹):Q", format=",.2f", title="CPVL (₹)"),
            ],
        )
        leads_line = base.mark_line(
            color="#1E3A8A",
            strokeWidth=2.5,
            point=alt.OverlayMarkDef(color="#1E3A8A", size=65, filled=True),
        ).encode(
            y=alt.Y("Valid Leads:Q", title="Valid CRM Leads", scale=alt.Scale(domain=[0, 35])),
        )
        goal_rule = alt.Chart(pd.DataFrame({"y": [TARGET_VALID_LEADS_PER_DAY]})).mark_rule(
            color="#DC2626", strokeDash=[5, 4], strokeWidth=1.5
        ).encode(y="y:Q")

        combo = (
            alt.layer(spend_bars, leads_line + goal_rule)
            .resolve_scale(y="independent")
            .properties(
                height=320,
                title=alt.TitleParams(
                    text="Daily Spend (₹) vs. Valid CRM Leads",
                    subtitle="Bars = Spend (₹) · Line = Valid CRM Leads · Dashed Red = 25/day Goal",
                    anchor="start",
                ),
            )
            .configure_view(strokeWidth=0)
            .configure_axis(gridColor="#F1F5F9", domainColor="#E2E8F0")
        )
        st.altair_chart(combo, use_container_width=True)

    with ov_right:
        w1 = daily_df[daily_df["Date"] <= pd.Timestamp("2026-11-22")]
        w2 = daily_df[daily_df["Date"] > pd.Timestamp("2026-11-22")]
        w1_avg = float(w1["Valid Leads"].mean()) if not w1.empty else 0.0
        w2_avg = float(w2["Valid Leads"].mean()) if not w2.empty else 0.0
        w1_cpvl = float(w1["Total Spend (₹)"].sum() / max(int(w1["Valid Leads"].sum()), 1))
        w2_cpvl = float(w2["Total Spend (₹)"].sum() / max(int(w2["Valid Leads"].sum()), 1))

        st.markdown(
            f"""
            <div class="panel-card">
                <div class="stat-label">WEEK 1 VS. WEEK 2 DROP-OFF</div>
                <div class="kv-grid" style="margin-top:0.5rem;">
                    <div>
                        <div class="kv-k">Week 1 (Nov 16–22)</div>
                        <div class="kv-v" style="color:#059669;">{w1_avg:.2f} leads/day</div>
                        <div class="funnel-sub">{int(w1['Valid Leads'].sum())} valid · ₹{w1_cpvl:,.0f} CPVL</div>
                    </div>
                    <div>
                        <div class="kv-k">Week 2 (Nov 23–29)</div>
                        <div class="kv-v" style="color:#DC2626;">{w2_avg:.2f} leads/day</div>
                        <div class="funnel-sub">{int(w2['Valid Leads'].sum())} valid · ₹{w2_cpvl:,.0f} CPVL</div>
                    </div>
                    <div class="kv-item-full">
                        <div class="kv-k">Why Week 2 Dropped</div>
                        <div class="kv-v" style="font-size:0.8rem; color:#475569;">
                            MBA Target CPA cut (₹600 → ₹400 on Nov 23) + Meta creative fatigue (Freq 1.38 → 3.77).
                        </div>
                    </div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with st.expander("Daily Performance Table (16–29 Nov 2026)", expanded=True):
        daily_display = daily_df.copy()
        daily_display["Date"] = daily_display["Date"].dt.strftime("%Y-%m-%d")
        st.dataframe(
            daily_display[
                [
                    "Date",
                    "Total Daily Budget (₹)",
                    "Total Spend (₹)",
                    "Budget Utilisation (%)",
                    "Clicks",
                    "Platform Leads",
                    "Total CRM Enquiries",
                    "Valid Leads",
                    "Junk Leads",
                    "Duplicate Leads",
                    "Cost Per Valid Lead (₹)",
                    "Meets Daily Lead Goal (>= 25)",
                    "Meets CPL Goal (<= ₹800)",
                ]
            ],
            width="stretch",
            hide_index=True,
            column_config={
                "Total Daily Budget (₹)": st.column_config.NumberColumn(format="₹%d"),
                "Total Spend (₹)": st.column_config.NumberColumn(format="₹%d"),
                "Budget Utilisation (%)": st.column_config.ProgressColumn(
                    format="%.1f%%", min_value=0, max_value=140
                ),
                "Cost Per Valid Lead (₹)": st.column_config.NumberColumn(format="₹%.2f"),
            },
        )

# ===========================================================================
# PAGE 2: REVIEW & APPROVE (Card-Based HITL Queue)
# ===========================================================================
elif active_page == "Review & Approve":
    approved_camp_count = (
        int((change_df["Approval Status"] == "Approved").sum()) if not change_df.empty else 0
    )
    rejected_camp_count = (
        int((change_df["Approval Status"] == "Rejected").sum()) if not change_df.empty else 0
    )

    s1, s2, s3, s4 = st.columns(4)
    with s1:
        st.markdown(
            _stat_card(
                "Pending Review",
                f"{total_pending_reviews}",
                f"{pending_camp_count} campaigns · {review_stats['pending_review']} leads",
                "amber",
                "◔",
            ),
            unsafe_allow_html=True,
        )
    with s2:
        st.markdown(
            _stat_card(
                "Approved / Confirmed",
                f"{approved_camp_count + review_stats['confirmed']}",
                f"{approved_camp_count} campaigns · {review_stats['confirmed']} leads",
                "green",
                "✓",
            ),
            unsafe_allow_html=True,
        )
    with s3:
        st.markdown(
            _stat_card(
                "Corrected / Rejected",
                f"{rejected_camp_count + review_stats['corrected']}",
                f"{rejected_camp_count} rejected · {review_stats['corrected']} corrected",
                "red",
                "✎",
            ),
            unsafe_allow_html=True,
        )
    with s4:
        st.markdown(
            _stat_card(
                "CRM Ground Truth",
                f"{review_stats['total_human_verified']}",
                "Human-verified CRM leads saved",
                "blue",
                "★",
            ),
            unsafe_allow_html=True,
        )

    st.write("")
    q_tab_camp, q_tab_leads, q_tab_hist = st.tabs(
        [
            f"Campaign Approvals ({len(bid_df)})",
            f"CRM Lead Review Queue ({len(crm_df)})",
            f"Feedback History ({len(feedback_history)})",
        ]
    )

    # --- Subtab 1: Campaign Approval Cards ---
    with q_tab_camp:
        rc_col1, rc_col2 = st.columns([3, 1.4], vertical_alignment="bottom")
        approver_name = rc_col1.text_input(
            "Reviewer Name", value="Marketing Lead", key="camp_reviewer_input"
        )
        if rc_col2.button(
            "Sync Decisions to Excel & Google Sheets",
            width="stretch",
            key="sync_decisions_btn",
        ):
            _execute_agent_with_progress()

        chg_lookup = {}
        if not change_df.empty:
            for _, cr in change_df.iterrows():
                chg_lookup[(str(cr["Campaign"]), str(cr["Proposed Change"]))] = cr

        for idx, rec in bid_df.iterrows():
            camp_name = str(rec["Campaign Name"])
            prop_change = str(rec["Proposed Bid/Target Change"])
            chg_row = chg_lookup.get((camp_name, prop_change))
            chg_id = str(chg_row["Change ID"]) if chg_row is not None else f"REC-{idx+1}"
            exec_status = (
                str(chg_row["Execution Status"])
                if chg_row is not None
                else "Not logged yet — click Run AI Agent"
            )
            reviewer_txt = str(chg_row["Reviewer"]) if chg_row is not None else "Unassigned"
            status_val = str(rec["Approval Status"])

            left_col, right_col = st.columns([1.35, 1])
            with left_col:
                st.markdown(
                    f"""
                    <div class="review-card">
                        <div class="review-card-hdr">
                            <div>
                                <div class="review-title">{escape(camp_name)}</div>
                                <div class="review-meta-line">{escape(chg_id)} · {escape(str(rec['Current Bidding Strategy']))} · Reviewer: {escape(reviewer_txt)}</div>
                            </div>
                            {_status_pill(status_val)}
                        </div>
                        <div class="kv-grid">
                            <div>
                                <div class="kv-k">Recommended Action</div>
                                <div class="kv-v">{escape(str(rec['Recommended Action']))}</div>
                            </div>
                            <div>
                                <div class="kv-k">Execution Gate</div>
                                <div class="kv-v">{escape(exec_status)}</div>
                            </div>
                            <div class="kv-item-full">
                                <div class="kv-k">Proposed Change</div>
                                <div class="kv-v">{escape(prop_change)}</div>
                            </div>
                            <div class="kv-item-full">
                                <div class="kv-k">Supporting Metrics</div>
                                <div class="kv-v" style="font-size:0.79rem; color:#475569;">{escape(str(rec['Supporting Metrics']))}</div>
                            </div>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
            with right_col:
                st.markdown(
                    f"""
                    <div class="ai-insights-box">
                        <div class="ai-insights-hdr">AI Insights &amp; Agency Policy Check</div>
                        <div class="ai-insights-item">{escape(str(rec['Reasoning']))}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
                if chg_row is not None and str(chg_row["Approval Required"]) == "Yes":
                    b1, b2 = st.columns(2)
                    if b1.button(
                        "✓ Approve",
                        key=f"app_{chg_id}",
                        type="primary",
                        width="stretch",
                        disabled=(status_val == "Approved"),
                    ):
                        change_mgr.approve(chg_id, reviewer=approver_name or "Marketing Lead")
                        st.rerun()
                    if b2.button(
                        "✕ Reject",
                        key=f"rej_{chg_id}",
                        width="stretch",
                        disabled=(status_val == "Rejected"),
                    ):
                        change_mgr.reject(chg_id, reviewer=approver_name or "Marketing Lead")
                        st.rerun()
                else:
                    st.caption("Auto-approved under <=5% bid/target agency rule.")
            st.write("")

    # --- Subtab 2: CRM Lead Review Cards ---
    with q_tab_leads:
        st.caption(
            "Confirming or correcting leads saves decisions separately from original predictions and updates `human_verified_crm_ground_truth.csv`."
        )
        default_scope_idx = 0 if review_stats["pending_review"] > 0 else 1
        lf1, lf2, lf3 = st.columns([1.6, 1.4, 1.2])
        queue_scope = lf1.radio(
            "Lead Queue Filter",
            ["Pending / Flagged", "Valid Cold (No Message)", "Completed Reviews", "All CRM Leads"],
            index=default_scope_idx,
            horizontal=True,
        )
        lead_search = lf2.text_input(
            "Search Lead ID / Name / Message",
            placeholder="e.g. L0001, fee, Pune",
            key="lead_rev_search",
        )
        lead_reviewer = lf3.text_input(
            "Lead Reviewer", value="Marketing Reviewer", key="lead_rev_name"
        )

        if queue_scope == "Pending / Flagged":
            q_df = crm_df[crm_df["Review Status"] == "Pending Review"].copy()
        elif queue_scope == "Valid Cold (No Message)":
            q_df = crm_df[(crm_df["Label"] == "Valid") & (crm_df["Interest"] == "Cold")].copy()
        elif queue_scope == "Completed Reviews":
            q_df = crm_df[crm_df["Review Status"].isin(["Confirmed", "Corrected"])].copy()
        else:
            q_df = crm_df.copy()

        if lead_search.strip():
            qs = lead_search.strip().lower()
            q_df = q_df[
                q_df["Lead ID"].str.lower().str.contains(qs)
                | q_df["Name"].fillna("").str.lower().str.contains(qs)
                | q_df["Message"].fillna("").str.lower().str.contains(qs)
            ]

        if q_df.empty:
            st.info("No leads match this filter. Try switching to `All CRM Leads`.")
        else:
            sel_id = st.selectbox(
                f"Inspect Lead ({len(q_df)} matching)",
                options=q_df["Lead ID"].tolist(),
                format_func=lambda lid: (
                    f"{lid} — {q_df.loc[q_df['Lead ID']==lid, 'Name'].iloc[0]} "
                    f"[{q_df.loc[q_df['Lead ID']==lid, 'Label'].iloc[0]} / "
                    f"{q_df.loc[q_df['Lead ID']==lid, 'Interest'].iloc[0] or 'None'}]"
                ),
            )
            lead_row = q_df[q_df["Lead ID"] == sel_id].iloc[0]
            date_str = (
                lead_row["Date"].strftime("%Y-%m-%d")
                if hasattr(lead_row["Date"], "strftime")
                else str(lead_row["Date"])
            )
            ai_sugg = (
                str(lead_row["AI Suggested Interest"])
                if pd.notna(lead_row["AI Suggested Interest"])
                and str(lead_row["AI Suggested Interest"]).strip()
                else "None (Deterministic)"
            )

            lc_left, lc_right = st.columns([1.25, 1])
            with lc_left:
                st.markdown(
                    f"""
                    <div class="review-card">
                        <div class="review-card-hdr">
                            <div>
                                <div class="review-title">{escape(str(lead_row['Lead ID']))} · {escape(str(lead_row['Name']))}</div>
                                <div class="review-meta-line">{escape(date_str)} {escape(str(lead_row['Time']))} · {escape(str(lead_row['Source']))} · {escape(str(lead_row['City']))}</div>
                            </div>
                            {_status_pill(str(lead_row['Review Status']))}
                        </div>
                        <div class="kv-grid">
                            <div>
                                <div class="kv-k">Course Interested</div>
                                <div class="kv-v">{escape(str(lead_row['Course Interested']))}</div>
                            </div>
                            <div>
                                <div class="kv-k">Cleaned Phone</div>
                                <div class="kv-v">{escape(str(lead_row['Cleaned Phone']))}</div>
                            </div>
                            <div class="kv-item-full">
                                <div class="kv-k">Enquiry Message</div>
                                <div class="kv-v">{escape(str(lead_row['Message'] or '<No message provided>'))}</div>
                            </div>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
            with lc_right:
                st.markdown(
                    f"""
                    <div class="ai-insights-box">
                        <div class="ai-insights-hdr">AI Insights &amp; Original Prediction (Preserved)</div>
                        <div class="ai-insights-item">• <strong>Predicted Label:</strong> {escape(str(lead_row['Predicted Label']))}</div>
                        <div class="ai-insights-item">• <strong>Predicted Interest:</strong> {escape(str(lead_row['Predicted Interest'] or 'None'))}</div>
                        <div class="ai-insights-item">• <strong>AI Suggested Interest:</strong> {escape(ai_sugg)}</div>
                        <div class="ai-insights-item">• <strong>Reason:</strong> {escape(str(lead_row['Classification Reason']))}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                o1, o2 = st.columns(2)
                chosen_lbl = o1.selectbox(
                    "Final Label",
                    options=list(VALID_LABELS),
                    index=list(VALID_LABELS).index(str(lead_row["Label"])),
                    key=f"lbl_{sel_id}",
                )
                if chosen_lbl == "Valid":
                    curr_int = (
                        str(lead_row["Interest"])
                        if pd.notna(lead_row["Interest"]) and str(lead_row["Interest"]) in VALID_INTERESTS
                        else "Cold"
                    )
                    chosen_int: str | None = o2.selectbox(
                        "Final Interest",
                        options=list(VALID_INTERESTS),
                        index=list(VALID_INTERESTS).index(curr_int),
                        key=f"int_{sel_id}",
                    )
                else:
                    o2.selectbox(
                        "Final Interest",
                        options=["None (Junk / Duplicate)"],
                        disabled=True,
                        key=f"int_dis_{sel_id}",
                    )
                    chosen_int = None

                notes_val = st.text_input(
                    "Review Notes",
                    value=str(lead_row.get("Review Notes") or ""),
                    placeholder="Reason for confirmation or correction...",
                    key=f"notes_{sel_id}",
                )
                export_gt = st.checkbox(
                    "Export to human_verified_crm_ground_truth.csv",
                    value=True,
                    key=f"gt_{sel_id}",
                )

                btn1, btn2 = st.columns(2)
                if btn1.button(
                    "✓ Confirm Prediction",
                    type="primary",
                    width="stretch",
                    key=f"conf_{sel_id}",
                ):
                    pred_i = (
                        None
                        if pd.isna(lead_row["Predicted Interest"])
                        else str(lead_row["Predicted Interest"])
                    )
                    review_mgr.submit_review(
                        lead_row=lead_row,
                        human_label=str(lead_row["Predicted Label"]),
                        human_interest=pred_i,
                        reviewer=lead_reviewer or "Marketing Reviewer",
                        review_notes=notes_val or "Confirmed by human reviewer",
                        export_to_ground_truth=export_gt,
                    )
                    st.cache_data.clear()
                    st.rerun()
                if btn2.button(
                    "✎ Save Override",
                    width="stretch",
                    key=f"ovr_{sel_id}",
                ):
                    review_mgr.submit_review(
                        lead_row=lead_row,
                        human_label=chosen_lbl,
                        human_interest=chosen_int,
                        reviewer=lead_reviewer or "Marketing Reviewer",
                        review_notes=notes_val,
                        export_to_ground_truth=export_gt,
                    )
                    st.cache_data.clear()
                    st.rerun()

    # --- Subtab 3: Feedback History ---
    with q_tab_hist:
        if not feedback_history:
            st.info("No human lead review actions recorded yet.")
        else:
            st.dataframe(
                pd.DataFrame(feedback_history),
                width="stretch",
                hide_index=True,
            )

# ===========================================================================
# PAGE 3: CAMPAIGN PERFORMANCE
# ===========================================================================
elif active_page == "Campaign Performance":
    # 4 Quick Verdict Cards
    vc_cols = st.columns(4)
    sorted_camps = camp_df.sort_values("Cost Per Valid Lead (₹)").reset_index(drop=True)
    for idx, crow in sorted_camps.iterrows():
        cpvl = float(crow["Cost Per Valid Lead (₹)"])
        is_ok = cpvl <= TARGET_MAX_COST_PER_VALID_LEAD
        card_cls = "camp-mini-card camp-mini-ok" if is_ok else "camp-mini-card camp-mini-bad"
        verdict = "Within ₹800" if is_ok else "Above ₹800"
        with vc_cols[idx]:
            st.markdown(
                f"""
                <div class="{card_cls}">
                    <div style="display:flex; justify-content:space-between; align-items:center; gap:0.4rem;">
                        <strong style="font-size:0.86rem; color:#0F172A;">{escape(str(crow['Campaign']))}</strong>
                        {_status_pill(verdict)}
                    </div>
                    <div style="margin-top:0.55rem; font-size:1.3rem; font-weight:700; color:#0F172A;">
                        ₹{cpvl:,.2f} <span style="font-size:0.74rem; font-weight:500; color:#64748B;">/ valid lead</span>
                    </div>
                    <div style="margin-top:0.3rem; font-size:0.78rem; color:#475569;">
                        {int(crow['Valid CRM Leads'])} Valid ({int(crow['Platform Leads'])} platform) · ₹{crow['Total Spend (₹)']:,.0f} spend
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    st.write("")
    c1, c2 = st.columns(2)
    with c1:
        melted = camp_df.melt(
            id_vars=["Campaign"],
            value_vars=["Platform Leads", "Valid CRM Leads"],
            var_name="Metric",
            value_name="Leads",
        )
        lead_comp = (
            alt.Chart(melted)
            .mark_bar(cornerRadiusTopLeft=3, cornerRadiusTopRight=3)
            .encode(
                x=alt.X("Campaign:N", title=None, axis=alt.Axis(labelAngle=-12)),
                y=alt.Y("Leads:Q", title="Lead Count"),
                xOffset="Metric:N",
                color=alt.Color(
                    "Metric:N",
                    scale=alt.Scale(
                        domain=["Platform Leads", "Valid CRM Leads"],
                        range=["#94A3B8", "#1E3A8A"],
                    ),
                    legend=alt.Legend(orient="top", title=None),
                ),
                tooltip=["Campaign", "Metric", "Leads"],
            )
            .properties(
                height=300,
                title=alt.TitleParams(
                    text="Platform-Reported Leads vs. Valid CRM Leads",
                    subtitle="Highlights Google PMax's 274 platform vs. 37 valid CRM gap",
                    anchor="start",
                ),
            )
            .configure_view(strokeWidth=0)
            .configure_axis(gridColor="#F1F5F9")
        )
        st.altair_chart(lead_comp, use_container_width=True)

    with c2:
        cpvl_bars = (
            alt.Chart(camp_df)
            .mark_bar(cornerRadiusTopRight=4, cornerRadiusBottomRight=4)
            .encode(
                y=alt.Y("Campaign:N", sort="-x", title=None),
                x=alt.X("Cost Per Valid Lead (₹):Q", title="Cost Per Valid Lead (₹)"),
                color=alt.condition(
                    alt.datum["Cost Per Valid Lead (₹)"] <= TARGET_MAX_COST_PER_VALID_LEAD,
                    alt.value("#059669"),
                    alt.value("#DC2626"),
                ),
                tooltip=[
                    "Campaign",
                    alt.Tooltip("Total Spend (₹):Q", format=",.0f"),
                    "Valid CRM Leads",
                    alt.Tooltip("Cost Per Valid Lead (₹):Q", format=",.2f"),
                    "Daily Budget Utilisation (%)",
                ],
            )
        )
        limit_rule = (
            alt.Chart(pd.DataFrame({"limit": [TARGET_MAX_COST_PER_VALID_LEAD]}))
            .mark_rule(color="#0F172A", strokeDash=[4, 4], strokeWidth=1.5)
            .encode(x="limit:Q")
        )
        cpvl_chart = (
            alt.layer(cpvl_bars, limit_rule)
            .properties(
                height=300,
                title=alt.TitleParams(
                    text="Cost Per Valid Lead vs. ₹800 Ceiling",
                    subtitle="Green = Within ₹800 Goal · Red = Exceeds ₹800 Goal",
                    anchor="start",
                ),
            )
            .configure_view(strokeWidth=0)
            .configure_axis(gridColor="#F1F5F9")
        )
        st.altair_chart(cpvl_chart, use_container_width=True)

    st.markdown("**Campaign-Wise Metrics Table**")
    st.dataframe(
        camp_df[
            [
                "Campaign",
                "Platform",
                "Bid Strategy",
                "Total Spend (₹)",
                "Daily Budget Utilisation (%)",
                "Impressions",
                "Clicks",
                "CTR (%)",
                "Platform Leads",
                "Total CRM Enquiries",
                "Valid CRM Leads",
                "Valid Lead Rate (%)",
                "Valid CRM Conv. Rate (%)",
                "Cost Per Valid Lead (₹)",
                "Meets CPL Goal (<= ₹800)",
            ]
        ],
        width="stretch",
        hide_index=True,
        column_config={
            "Total Spend (₹)": st.column_config.NumberColumn(format="₹%d"),
            "Daily Budget Utilisation (%)": st.column_config.ProgressColumn(
                format="%.1f%%", min_value=0, max_value=120
            ),
            "Valid Lead Rate (%)": st.column_config.ProgressColumn(
                format="%.1f%%", min_value=0, max_value=100
            ),
            "Cost Per Valid Lead (₹)": st.column_config.NumberColumn(format="₹%.2f"),
        },
    )

# ===========================================================================
# PAGE 4: LEAD INTELLIGENCE & ACCURACY
# ===========================================================================
elif active_page == "Lead Intelligence":
    d1, d2, d3 = st.columns(3)
    with d1:
        lbl_df = pd.DataFrame(
            {
                "Label": ["Valid", "Junk", "Duplicate"],
                "Count": [
                    lead_stats["valid_count"],
                    lead_stats["junk_count"],
                    lead_stats["duplicate_count"],
                ],
            }
        )
        donut_lbl = (
            alt.Chart(lbl_df)
            .mark_arc(innerRadius=52, outerRadius=90)
            .encode(
                theta=alt.Theta("Count:Q", stack=True),
                color=alt.Color(
                    "Label:N",
                    scale=alt.Scale(
                        domain=["Valid", "Junk", "Duplicate"],
                        range=["#059669", "#DC2626", "#D97706"],
                    ),
                    legend=alt.Legend(orient="bottom", title=None),
                ),
                tooltip=["Label", "Count"],
            )
            .properties(width=260, height=250, title="Final Lead Quality Mix (436 Total)")
        )
        st.altair_chart(donut_lbl, use_container_width=True)
        st.caption(
            f"Valid: {lead_stats['valid_count']} · Junk: {lead_stats['junk_count']} · Duplicate: {lead_stats['duplicate_count']}"
        )

    with d2:
        int_df = pd.DataFrame(
            {
                "Interest": ["Hot", "Warm", "Cold"],
                "Count": [
                    lead_stats["hot_count"],
                    lead_stats["warm_count"],
                    lead_stats["cold_count"],
                ],
            }
        )
        int_bars = (
            alt.Chart(int_df)
            .mark_bar(cornerRadiusTopRight=5, cornerRadiusBottomRight=5, size=32)
            .encode(
                y=alt.Y("Interest:N", sort=["Hot", "Warm", "Cold"], title=None),
                x=alt.X(
                    "Count:Q",
                    title="Valid Leads",
                    scale=alt.Scale(domain=[0, max(int(int_df["Count"].max()) + 25, 50)]),
                ),
                color=alt.Color(
                    "Interest:N",
                    scale=alt.Scale(
                        domain=["Hot", "Warm", "Cold"],
                        range=["#DC2626", "#D97706", "#64748B"],
                    ),
                    legend=None,
                ),
                tooltip=["Interest", "Count"],
            )
        )
        int_labels = (
            alt.Chart(int_df)
            .mark_text(align="left", baseline="middle", dx=6, fontWeight="bold", color="#0F172A")
            .encode(
                y=alt.Y("Interest:N", sort=["Hot", "Warm", "Cold"]),
                x=alt.X("Count:Q"),
                text=alt.Text("Count:Q"),
            )
        )
        int_chart = (
            alt.layer(int_bars, int_labels)
            .properties(height=250, title=f"Valid Lead Intent ({lead_stats['valid_count']} Valid)")
            .configure_view(strokeWidth=0)
            .configure_axis(gridColor="#F1F5F9")
        )
        st.altair_chart(int_chart, use_container_width=True)
        valid_tot = max(lead_stats["valid_count"], 1)
        st.caption(
            f"Hot: {lead_stats['hot_count']} ({lead_stats['hot_count']/valid_tot*100:.1f}%) · "
            f"Warm: {lead_stats['warm_count']} ({lead_stats['warm_count']/valid_tot*100:.1f}%) · "
            f"Cold: {lead_stats['cold_count']} ({lead_stats['cold_count']/valid_tot*100:.1f}%)"
        )

    with d3:
        course_df = (
            crm_df[crm_df["Label"] == "Valid"]
            .groupby("Course Interested")
            .size()
            .reset_index(name="Valid Leads")
            .sort_values("Valid Leads", ascending=False)
        )
        course_bars = (
            alt.Chart(course_df)
            .mark_bar(color="#1E3A8A", cornerRadiusTopRight=4, cornerRadiusBottomRight=4, size=32)
            .encode(
                y=alt.Y("Course Interested:N", sort="-x", title=None),
                x=alt.X(
                    "Valid Leads:Q",
                    title="Valid Leads",
                    scale=alt.Scale(domain=[0, max(int(course_df["Valid Leads"].max()) + 30, 50)]),
                ),
                tooltip=["Course Interested", "Valid Leads"],
            )
        )
        course_labels = (
            alt.Chart(course_df)
            .mark_text(align="left", baseline="middle", dx=6, fontWeight="bold", color="#0F172A")
            .encode(
                y=alt.Y("Course Interested:N", sort="-x"),
                x=alt.X("Valid Leads:Q"),
                text=alt.Text("Valid Leads:Q"),
            )
        )
        course_chart = (
            alt.layer(course_bars, course_labels)
            .properties(height=250, title="Valid Leads by Course")
            .configure_view(strokeWidth=0)
            .configure_axis(gridColor="#F1F5F9")
        )
        st.altair_chart(course_chart, use_container_width=True)

    ev1, ev2 = st.columns(2)
    with ev1:
        blm = bench_accuracy["label_metrics"]
        bim = bench_accuracy["interest_metrics"]
        st.markdown(
            f"""
            <div class="panel-card">
                <div class="stat-label">1. FIXED BENCHMARK ({escape(bench_accuracy['eval_dataset'])})</div>
                <div style="font-size:0.86rem; color:#1E293B; line-height:1.65; margin-top:0.35rem;">
                    <strong>Label (n={blm['total_evaluated']}):</strong>
                    Accuracy <strong>{blm['accuracy']*100:.2f}%</strong> ·
                    Precision {blm['macro_precision']*100:.2f}% ·
                    Recall {blm['macro_recall']*100:.2f}% ·
                    F1 <strong>{blm['macro_f1']*100:.2f}%</strong><br>
                    <strong>Interest (Valid n={bim['total_evaluated']}):</strong>
                    Accuracy <strong>{bim['accuracy']*100:.2f}%</strong> ·
                    Precision {bim['macro_precision']*100:.2f}% ·
                    Recall {bim['macro_recall']*100:.2f}% ·
                    F1 <strong>{bim['macro_f1']*100:.2f}%</strong>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with ev2:
        hlm = human_accuracy["label_metrics"]
        him = human_accuracy["interest_metrics"]
        if hlm["total_evaluated"] == 0:
            human_html = (
                "No human-verified CRM records yet. Confirm or correct leads in "
                "<strong>Review &amp; Approve</strong> to populate ground truth."
            )
        else:
            human_html = (
                f"<strong>Label (n={hlm['total_evaluated']}):</strong> "
                f"Accuracy <strong>{hlm['accuracy']*100:.2f}%</strong> · "
                f"Precision {hlm['macro_precision']*100:.2f}% · "
                f"Recall {hlm['macro_recall']*100:.2f}% · "
                f"F1 <strong>{hlm['macro_f1']*100:.2f}%</strong><br>"
                f"<strong>Interest (Valid n={him['total_evaluated']}):</strong> "
                f"Accuracy <strong>{him['accuracy']*100:.2f}%</strong> · "
                f"Precision {him['macro_precision']*100:.2f}% · "
                f"Recall {him['macro_recall']*100:.2f}% · "
                f"F1 <strong>{him['macro_f1']*100:.2f}%</strong>"
            )
        st.markdown(
            f"""
            <div class="panel-card">
                <div class="stat-label">2. HUMAN-VERIFIED CRM GROUND TRUTH ({escape(human_accuracy['eval_dataset'])})</div>
                <div style="font-size:0.86rem; color:#1E293B; line-height:1.65; margin-top:0.35rem;">
                    {human_html}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with st.expander("Accuracy Evaluation History (Rule/Prompt Versions — Gemini Is Not Retrained)", expanded=False):
        if not accuracy_history:
            st.info("No accuracy snapshots recorded yet. Run AI Agent to log snapshots.")
        else:
            hist_rows = []
            for snap in accuracy_history:
                lm = snap.get("label_metrics", {})
                im = snap.get("interest_metrics", {})
                hist_rows.append(
                    {
                        "Timestamp": snap.get("timestamp", ""),
                        "Dataset Type": snap.get("dataset_type", "benchmark"),
                        "Dataset": snap.get("eval_dataset", ""),
                        "Version": snap.get("agent_version", ""),
                        "AI Mode": snap.get("ai_mode", ""),
                        "Samples": lm.get("total_evaluated", 0),
                        "Label Accuracy (%)": round(lm.get("accuracy", 0.0) * 100, 2),
                        "Label Macro F1 (%)": round(lm.get("macro_f1", 0.0) * 100, 2),
                        "Interest Accuracy (%)": round(im.get("accuracy", 0.0) * 100, 2),
                        "Interest Macro F1 (%)": round(im.get("macro_f1", 0.0) * 100, 2),
                    }
                )
            hist_df = pd.DataFrame(hist_rows)
            if len(hist_df) > 1:
                hist_df["Run #"] = range(1, len(hist_df) + 1)
                acc_chart = (
                    alt.Chart(hist_df)
                    .mark_line(point=True, strokeWidth=2)
                    .encode(
                        x=alt.X("Run #:O", title="Evaluation Run"),
                        y=alt.Y("Label Accuracy (%):Q", scale=alt.Scale(domain=[0, 100])),
                        color=alt.Color("Dataset Type:N"),
                        tooltip=["Timestamp", "Dataset Type", "Version", "Label Accuracy (%)", "Interest Accuracy (%)"],
                    )
                    .properties(height=220, title="Label Accuracy Over Evaluation Runs")
                )
                st.altair_chart(acc_chart, use_container_width=True)
            st.dataframe(hist_df, width="stretch", hide_index=True)

    st.markdown("**CRM Lead Explorer (Original Predictions Preserved Separately from Final/Human Values)**")
    f1, f2, f3, f4 = st.columns([1.1, 1.3, 1.1, 1.3])
    selected_labels = f1.multiselect(
        "Final Label", ["Valid", "Junk", "Duplicate"], default=["Valid", "Junk", "Duplicate"]
    )
    selected_sources = f2.multiselect(
        "Campaign Source",
        sorted(crm_df["Source"].unique().tolist()),
        default=sorted(crm_df["Source"].unique().tolist()),
    )
    selected_rev_status = f3.multiselect(
        "Review Status",
        ["Pending Review", "Confirmed", "Corrected", "Auto-Classified"],
        default=["Pending Review", "Confirmed", "Corrected", "Auto-Classified"],
    )
    search_q = f4.text_input("Search Lead ID / Name / Phone / Message", placeholder="e.g. Pune or instalment")

    filtered_crm = crm_df[
        crm_df["Label"].isin(selected_labels)
        & crm_df["Source"].isin(selected_sources)
        & crm_df["Review Status"].isin(selected_rev_status)
    ].copy()
    if search_q.strip():
        q = search_q.strip().lower()
        mask = (
            filtered_crm["Lead ID"].fillna("").str.lower().str.contains(q)
            | filtered_crm["Name"].fillna("").str.lower().str.contains(q)
            | filtered_crm["Cleaned Phone"].fillna("").str.lower().str.contains(q)
            | filtered_crm["Message"].fillna("").str.lower().str.contains(q)
        )
        filtered_crm = filtered_crm[mask]

    filtered_crm["Date"] = filtered_crm["Date"].dt.strftime("%Y-%m-%d")
    st.caption(f"Showing {len(filtered_crm)} of {len(crm_df)} CRM enquiries")
    st.dataframe(
        filtered_crm[
            [
                "Lead ID",
                "Date",
                "Source",
                "Name",
                "Cleaned Phone",
                "Course Interested",
                "Message",
                "Predicted Label",
                "Predicted Interest",
                "Label",
                "Interest",
                "Review Status",
                "Review Notes",
            ]
        ],
        width="stretch",
        hide_index=True,
    )

# ===========================================================================
# PAGE 5: ALERTS & CHANGE LOG
# ===========================================================================
elif active_page == "Alerts & Change Log":
    t_alerts, t_chg = st.tabs(
        [
            f"Daily Alerts ({len(alerts_df)})",
            f"Change Log Ledger ({len(change_df)})",
        ]
    )
    with t_alerts:
        if alerts_df.empty:
            st.info("No alerts recorded yet. Click '▶ Run AI Agent' to evaluate completed days.")
        else:
            zero_cnt = int((alerts_df["Alert Type"] == "Zero Platform Leads With Clicks").sum())
            cpvl_cnt = int(alerts_df["Alert Type"].str.contains("High Cost Per Valid Lead", na=False).sum())
            over_cnt = int(alerts_df["Alert Type"].str.contains("Overspend", na=False).sum())

            a_m1, a_m2, a_m3, a_m4 = st.columns(4)
            with a_m1:
                st.markdown(_stat_card("Total Alerts", f"{len(alerts_df)}", "Duplicate-safe history", "red", "!"), unsafe_allow_html=True)
            with a_m2:
                st.markdown(_stat_card("Zero Platform Leads", f"{zero_cnt}", "Nov 26 Google tracking gap", "amber", "⚠"), unsafe_allow_html=True)
            with a_m3:
                st.markdown(_stat_card("High CPVL (> ₹1,200)", f"{cpvl_cnt}", "Google Performance Max", "red", "₹"), unsafe_allow_html=True)
            with a_m4:
                st.markdown(_stat_card("Budget Overspend", f"{over_cnt}", "Nov 20 PMax (140.3%)", "amber", "↑"), unsafe_allow_html=True)

            st.write("")
            af1, af2 = st.columns(2)
            sel_camp = af1.multiselect(
                "Campaign",
                sorted(alerts_df["Campaign"].unique().tolist()),
                default=sorted(alerts_df["Campaign"].unique().tolist()),
            )
            sel_type = af2.multiselect(
                "Alert Type",
                sorted(alerts_df["Alert Type"].unique().tolist()),
                default=sorted(alerts_df["Alert Type"].unique().tolist()),
            )
            view_alerts = alerts_df[
                alerts_df["Campaign"].isin(sel_camp) & alerts_df["Alert Type"].isin(sel_type)
            ]

            for _, al in view_alerts.head(6).iterrows():
                st.markdown(
                    f"""
                    <div class="alert-card">
                        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:0.5rem;">
                            <strong style="color:#0F172A; font-size:0.92rem;">{escape(str(al['Date']))} · {escape(str(al['Campaign']))} — {escape(str(al['Alert Type']))}</strong>
                            {_status_pill(str(al['Severity']))}
                        </div>
                        <div style="font-size:0.78rem; color:#475569; margin-top:0.25rem;"><strong>Metrics:</strong> {escape(str(al['Supporting Metrics']))}</div>
                        <div style="font-size:0.83rem; color:#1E293B; margin-top:0.3rem;">{escape(str(al['Explanation']))}</div>
                        <div style="font-size:0.8rem; color:#1E3A8A; margin-top:0.25rem;"><strong>Next Step:</strong> {escape(str(al['Recommended Action']))}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

            with st.expander(f"Full Alerts Table ({len(view_alerts)} rows)", expanded=False):
                st.dataframe(
                    view_alerts[
                        [
                            "Date",
                            "Campaign",
                            "Alert Type",
                            "Severity",
                            "Supporting Metrics",
                            "Explanation",
                            "Recommended Action",
                            "Status",
                        ]
                    ],
                    width="stretch",
                    hide_index=True,
                )

    with t_chg:
        if change_df.empty:
            st.info("Change Log is empty. Click '▶ Run AI Agent' to populate recommendations.")
        else:
            st.dataframe(change_df, width="stretch", hide_index=True)

# ===========================================================================
# PAGE 6: CLIENT UPDATE
# ===========================================================================
elif active_page == "Client Update":
    wa_col1, wa_col2 = st.columns([1.4, 1])
    with wa_col1:
        line_count = len([ln for ln in wa_text.splitlines() if ln.strip()])
        st.markdown(
            f"""
            <div class="wa-shell">
                <div class="stat-label" style="color:#15803D; margin-bottom:0.65rem;">
                    WHATSAPP CLIENT MESSAGE PREVIEW · {line_count} / 6 LINES
                </div>
                <div class="wa-bubble">{escape(wa_text)}</div>
                <div class="wa-footer">Delivered by UdaanOps Agent · Ready to copy &amp; send ✓✓</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with wa_col2:
        st.markdown("**Copyable Plain Text**")
        st.code(wa_text, language=None)
