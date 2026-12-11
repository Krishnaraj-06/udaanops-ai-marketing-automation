# UdaanOps — Implementation Report (Phases 1–3 & Human-in-the-Loop Extension)

**Client:** Nova Institute of Management, Pune (16–29 November 2026)  
**Assessment:** Digital Udaan AI Automation & Performance Marketing Internship  

---

## 1. Architecture Overview

| Layer | Module(s) | Responsibility |
|---|---|---|
| **Config & Rules** | [config.py](file:///C:/Users/rjind/OneDrive/Desktop/UdaanOps/src/config.py) | Business goals (`>= 25` valid leads/day, `<= ₹800` CPVL), agency limits (`<= 5%` auto-approval), file paths. |
| **Data Ingestion & Cleaning** | [data_loader.py](file:///C:/Users/rjind/OneDrive/Desktop/UdaanOps/src/data_loader.py), [data_cleaner.py](file:///C:/Users/rjind/OneDrive/Desktop/UdaanOps/src/data_cleaner.py) | Schema validation, `+91`/space/hyphen phone normalization, chronological ordering. |
| **Deterministic Classification** | [lead_classifier.py](file:///C:/Users/rjind/OneDrive/Desktop/UdaanOps/src/lead_classifier.py) | Enforces `Junk` -> `Duplicate` -> `Valid` and `Hot`/`Warm`/`Cold` interest rules. |
| **HITL Lead Review & Ground Truth** | [lead_review.py](file:///C:/Users/rjind/OneDrive/Desktop/UdaanOps/src/lead_review.py) | Preserves original `Predicted Label`/`Predicted Interest`, persists human confirmations/overrides in `reports/lead_reviews.json`, maintains `feedback_history`, and exports human-verified leads to `data/human_verified_crm_ground_truth.csv`. |
| **Campaign Analytics** | [campaign_analyzer.py](file:///C:/Users/rjind/OneDrive/Desktop/UdaanOps/src/campaign_analyzer.py) | Calculates spend, CTR, platform vs. valid CRM leads, conversion rates, CPVL, and budget utilisation. |
| **AI Engine & Prompts** | [ai_engine.py](file:///C:/Users/rjind/OneDrive/Desktop/UdaanOps/src/ai_engine.py), `prompts/*.txt` | `google-genai` (`gemini-4-hydrogen` with `gemini-3.5-flash-lite` fallback) for ambiguous message interpretation, recommendation explanations, and `<= 6`-line WhatsApp summaries; falls back deterministically if API/key unavailable. |
| **Governance & Alerts** | [bid_suggester.py](file:///C:/Users/rjind/OneDrive/Desktop/UdaanOps/src/bid_suggester.py), [alert_engine.py](file:///C:/Users/rjind/OneDrive/Desktop/UdaanOps/src/alert_engine.py), [change_log.py](file:///C:/Users/rjind/OneDrive/Desktop/UdaanOps/src/change_log.py) | Per-campaign bid suggestions, `<= 5%` auto-approval vs. human approval gates, post-day duplicate-safe alerts, Change Log persistence, and approval status synchronization back to Bid Suggestions. |
| **Dual Accuracy Monitor** | [accuracy_monitor.py](file:///C:/Users/rjind/OneDrive/Desktop/UdaanOps/src/accuracy_monitor.py) | Evaluates fixed benchmark ([verified_lead_eval_set.csv](file:///C:/Users/rjind/OneDrive/Desktop/UdaanOps/data/verified_lead_eval_set.csv)) and production human-verified CRM ground truth (`human_verified_crm_ground_truth.csv`) separately; tracks snapshots in `reports/accuracy_history.json` without claiming Gemini retraining. |
| **Reporting & Cloud Sync** | [report_generator.py](file:///C:/Users/rjind/OneDrive/Desktop/UdaanOps/src/report_generator.py), [sheets_integration.py](file:///C:/Users/rjind/OneDrive/Desktop/UdaanOps/src/sheets_integration.py) | Builds formula-driven `.xlsx` (4 Phase 1 tabs + 4 Phase 2/HITL tabs + chart + conditional formatting) and uploads/updates Google Sheets natively via Drive API / `gspread`. |
| **Orchestration & UI** | [orchestrator.py](file:///C:/Users/rjind/OneDrive/Desktop/UdaanOps/src/orchestrator.py), [main.py](file:///C:/Users/rjind/OneDrive/Desktop/UdaanOps/main.py), [app.py](file:///C:/Users/rjind/OneDrive/Desktop/UdaanOps/app.py) | One-command pipeline (`--run-agent`), CLI approval flags (`--approve`/`--reject`), and 6-tab Streamlit HITL dashboard. |

---

## 2. Human-in-the-Loop (HITL) Guarantees Verified
1. **Non-Destructive Prediction Preservation:** Original classifier outputs remain untouched in `Predicted Label` and `Predicted Interest`; human decisions are stored in `reports/lead_reviews.json` and reflected in `Label`, `Interest`, `Human Label`, `Human Interest`, `Review Status`, `Reviewer`, `Review Notes`, and `Reviewed At`.
2. **Duplicate Prevention:** Lead reviews are keyed by `Lead ID` (repeated identical reviews do not duplicate `reviews` or `feedback_history`), alerts are keyed by `(Campaign, Date, Alert Type)`, and Change Log entries are keyed by `(Campaign, Proposed Change)`.
3. **Persistence Across Pipeline Runs:** `orchestrator.run_agent()` overlays `reports/lead_reviews.json` and `reports/change_log.json` on every execution, so human corrections and approvals survive subsequent runs and propagate to campaign CPVL, Excel, and Google Sheets.
4. **Strict Separation of Evaluation Datasets:**
   - **Fixed Benchmark (`data/verified_lead_eval_set.csv`, 40 records):** Label Accuracy = **97.50%** (Macro F1 = **98.19%**); Valid Interest Accuracy = **73.68%** (Macro F1 = **69.62%**).
   - **Human-Verified CRM Ground Truth (`data/human_verified_crm_ground_truth.csv`):** Populated **only** from human `Confirmed`/`Corrected` reviews (never unreviewed predictions) and evaluated separately.

---

## 3. Verified Live Integrations & Test Results
- **Live Gemini API (`google-genai`, `gemini-4-hydrogen`):** Verified (`mode=gemini`) generating campaign explanations and 5–6 line WhatsApp updates.
- **Live Google Sheets Sync:** Verified on `https://docs.google.com/spreadsheets/d/1rNhZ47FPH06pkoUjAPPgwIYBewnb7frZReSRefDkKWI/edit` with all 8 tabs (`Summary`, `CRM Leads`, `Campaign Data`, `Daily Performance`, `Bid Suggestions`, `Alerts`, `Change Log`, `Client Update & Accuracy`), live formulas, conditional formatting, and the Daily Spend vs. Valid Leads chart.
- **Automated Test Suite (`pytest -v`):** **32 passed** covering Phase 1 cleaning/classification/analytics/reporting, Phase 2 agency rules/alerts/Change Log/Gemini fallback, and Phase 3 HITL persistence/dual ground-truth evaluation/approval sync.

---

## 4. Remaining Limitations
- **Simulated Ad Mutations:** Change Log approvals remain simulated; no live Google Ads or Meta Ads mutations are pushed.
- **Gemini Model Static Weights:** Accuracy history tracks deterministic/prompt iteration metrics over time; human feedback does not retrain Gemini weights.
- **Production CRM Human Reviews:** `data/human_verified_crm_ground_truth.csv` starts with 0 records until a reviewer confirms or corrects CRM leads in the Streamlit **Human Review Queue** tab (verified via automated end-to-end HITL tests).
