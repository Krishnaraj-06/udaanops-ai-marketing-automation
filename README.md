# UdaanOps — AI-Powered Marketing Intelligence & Automation

UdaanOps is an end-to-end marketing analytics, lead qualification, anomaly detection, and human-in-the-loop campaign optimization platform built for the **Digital Udaan AI Automation & Performance Marketing Internship Assessment**.

---

## Problem Statement

**Client:** Nova Institute of Management, Pune (MBA, PGDM, Executive MBA admissions)  
**Campaign Period:** 16–29 November 2026 (14 days across 4 campaigns on Google Ads & Meta Ads)  
**Business Objectives:**
- Generate at least **25 valid leads per day**
- Maintain **Cost Per Valid Lead <= ₹800**

Raw ad platforms reported **585 leads**, while the college CRM captured **436 enquiries** containing invalid/dummy phone numbers, test/gibberish entries, unrelated queries, and cross-channel duplicates. UdaanOps reconciles platform data with CRM truth, enforces deterministic agency guardrails, and provides a one-command automation pipeline plus an interactive dashboard.

---

## Architecture & Data Flow

```mermaid
flowchart TD
    XLSX["Nova Institute Campaign Data.xlsx<br/>(56 campaign rows + 436 CRM leads)"] --> Clean["data_loader.py & data_cleaner.py<br/>(Schema validation, phone normalization)"]
    Clean --> Lead["lead_classifier.py<br/>(Junk -> Duplicate -> Valid + Hot/Warm/Cold)"]
    Lead --> Acc["accuracy_monitor.py<br/>(vs verified_lead_eval_set.csv)"]
    Lead --> Camp["campaign_analyzer.py<br/>(Spend, CTR, Valid Leads, CPVL)"]
    Camp --> Orch["orchestrator.py (Phase 2 Agent)"]
    Orch --> Bid["bid_suggester.py + ai_engine.py<br/>(<=5% auto, >5% HITL approval)"]
    Orch --> Alert["alert_engine.py<br/>(Post-day duplicate-safe alerts)"]
    Orch --> WA["whatsapp_updater.py<br/>(<=6-line client update)"]
    Bid --> Rep["report_generator.py & sheets_integration.py<br/>(8-tab Excel + Google Sheets sync)"]
    Rep --> UI["Streamlit Dashboard (app.py)"]
```

---

## Technology Stack

- **Language & Data:** Python 3.12, Pandas, OpenPyXL
- **AI Integration:** Google Gemini API (`google-genai`, `gemini-4-hydrogen` with `gemini-3.5-flash-lite` model fallback and full deterministic fallback)
- **Cloud Reporting:** Google Drive / Sheets API (`google-auth`, `google-api-python-client`, `gspread`)
- **Dashboard:** Streamlit, Altair
- **Testing:** Pytest

---

## Features

- **Deterministic Lead Classification (`src/lead_classifier.py`):** Labels all 436 CRM leads in strict order (`Junk` -> `Duplicate` -> `Valid`) and assigns `Hot` / `Warm` / `Cold` interest only to `Valid` leads.
- **Formula-Driven Workbook (`src/report_generator.py`):** Generates an 8-tab workbook (`Summary`, `CRM Leads`, `Campaign Data`, `Daily Performance`, `Bid Suggestions`, `Alerts`, `Change Log`, `Client Update & Accuracy`) with `SUMIF`, `COUNTIFS`, `IFERROR`, conditional formatting, and a **Daily Ad Spend vs. Valid CRM Leads** combo chart.
- **Agency-Bounded Bid Suggestions (`src/bid_suggester.py`):** Enforces `<= 5%` bid/target auto-approval, requires human approval for `> 5%` changes, budget changes, or pauses, and blocks AI creative edits.
- **Post-Day Duplicate-Safe Alerts (`src/alert_engine.py`):** Detects `Clicks > 0 & Platform Leads == 0` (distinguishing platform leads from CRM enquiries), `CPVL > ₹1,200`, and `Spend > 120%` of daily budget after each day ends.
- **Change Log & Human Approval (`src/change_log.py`):** Logs all recommendations with `Pending` / `Approved` / `Rejected` states; simulated execution only.
- **Client WhatsApp Update & Accuracy Monitor (`src/whatsapp_updater.py`, `src/accuracy_monitor.py`):** Produces a <= 6-line executive summary and tracks Accuracy, Precision, Recall, and F1 against a manually verified 40-lead evaluation set.
- **Streamlit Dashboard (`app.py`):** Minimal executive UI covering Overview, Campaign Performance, Lead Intelligence, AI Recommendations, Alerts & Change Log approvals, and WhatsApp Client Update.

---

## Installation

```bash
git clone https://github.com/Krishnaraj-06/udaanops-ai-marketing-automation.git
cd udaanops-ai-marketing-automation
pip install -r requirements.txt
```

---

## Environment Configuration

Copy `.env.example` to `.env` (never commit `.env` or JSON key files):

```ini
INPUT_EXCEL_PATH=Nova Institute Campaign Data.xlsx
OUTPUT_REPORT_PATH=reports/Nova_Institute_Performance_Report.xlsx

# Optional: Live Gemini API
GEMINI_API_KEY=
GEMINI_MODEL=gemini-4-hydrogen

# Optional: Live Google Sheets Sync
GOOGLE_SHEETS_CREDENTIALS_PATH=
GOOGLE_SERVICE_ACCOUNT_JSON=
GOOGLE_SHEET_ID=
GOOGLE_SHARE_EMAIL=
```

### Google Sheets Setup
1. Create a Google Cloud Project and enable **Google Sheets API** and **Google Drive API**.
2. Create a **Service Account**, download its JSON key outside the repository (or set `GOOGLE_SERVICE_ACCOUNT_JSON`), and set `GOOGLE_SHEETS_CREDENTIALS_PATH`.
3. Optionally share an existing Google Sheet with the Service Account email and set `GOOGLE_SHEET_ID` (or leave blank to create a new Sheet and auto-share via `GOOGLE_SHARE_EMAIL`).
4. Alternatively, import `reports/Nova_Institute_Performance_Report.xlsx` directly via **Google Sheets -> File -> Import -> Upload** to preserve every formula, conditional format, and chart.

---

## Execution Commands

```bash
# Phase 1: Data cleaning, lead classification, analytics, and 4-tab Excel report
python main.py

# Phase 2: Full one-command AI automation pipeline (8-tab report + alerts + Change Log + WhatsApp + accuracy)
python main.py --run-agent

# Human approval actions on Change Log
python main.py --approve CHG-001 --reviewer "Marketing Lead"
python main.py --reject CHG-004 --reviewer "Marketing Lead" --reason "Pending tracking audit"

# Launch interactive Streamlit dashboard
streamlit run app.py
```

---

## Testing Instructions

```bash
pytest -v
```

Covers phone validation, Junk/Duplicate/Valid/Interest rules, all 436 dataset records, campaign math, agency approval thresholds (`<= 5%` vs `> 5%` vs budget/pause/creative guardrails), post-day alert triggers & duplicate prevention, Change Log state transitions, Gemini API failure fallback, accuracy evaluation, and dashboard data loading.

---

## Submission Deliverables & Reports

- [reports/preliminary_data_analysis.md](reports/preliminary_data_analysis.md) — Phase 1 dataset schema, anomalies, and metrics audit.
- [reports/campaign_performance_review.md](reports/campaign_performance_review.md) — One-page critical review of AI recommendations and first 3 decisions.
- [reports/demo_script.md](reports/demo_script.md) — <= 3-minute demonstration recording script.
- [reports/submission_checklist.md](reports/submission_checklist.md) — Final verification checklist separating locally verified vs. credential-gated live integrations.
- [reports/Nova_Institute_Performance_Report.xlsx](reports/Nova_Institute_Performance_Report.xlsx) — Complete Google Sheets-compatible workbook.

---

## Screenshots

> Add screenshots after running `streamlit run app.py` and importing `reports/Nova_Institute_Performance_Report.xlsx` into Google Sheets:
> - Executive Overview & Daily Spend vs. Valid Leads chart (`app.py`)
> - Google Sheets `Summary` & `Daily Performance` tabs
> - `Change Log` & `Alerts` view

---

## Engineering Decisions

- **Deterministic Guardrails Over Raw LLM Autonomy**: `src/bid_suggester.py` enforces strict `<= 5%` auto-approval bounds and blocks autonomous creative edits, while `src/ai_engine.py` automatically falls back to deterministic rule outputs when `GEMINI_API_KEY` is absent or an API call fails.
- **Source-Reconciled Attribution**: Platform-reported leads (`Leads (platform)`) and deduplicated CRM enquiries (`Valid CRM Leads`) are kept strictly separate across `campaign_analyzer.py`, `alert_engine.py`, and Excel formulas.
- **Float64 Ratio Helper**: `_safe_series_ratio` in `src/campaign_analyzer.py` normalizes denominators and avoids pandas 3.x `NAType` rounding errors.

---

## Limitations & Future Improvements

- **Credential-Gated Cloud Integrations:** Live Gemini API calls and live Google Sheets uploads require `GEMINI_API_KEY` / `GOOGLE_SHEETS_CREDENTIALS_PATH` plus `google-genai`, `gspread`, and `google-api-python-client`. When absent, UdaanOps runs in deterministic fallback mode and generates the local `.xlsx` workbook without fabricating cloud success.
- **Simulated Ad Platform Mutations:** Change Log approvals do not push live bid/budget mutations to Google Ads or Meta Ads APIs.
- **Static Keyword Rules in Fallback Mode:** Without live Gemini inference, subtle Valid enquiry phrasings outside deterministic keywords default to `Cold` (reflected transparently in the `73.68%` baseline interest accuracy on the 40-lead verification set).
- **Future Improvements:** Add direct Google Ads / Meta Marketing API read-only connectors, background scheduled runs, and role-authenticated approval persistence in SQLite/PostgreSQL.
