# UdaanOps — Final Submission Checklist

**Project:** Nova Institute of Management, Pune (16–29 Nov 2026)  
**Scope:** Digital Udaan AI Automation & Performance Marketing Internship Assessment

---

## 1. Completed and Verified (Local Execution & Tests)
- [x] **Dataset Inspection & Audit:** Inspected both input files and generated [preliminary_data_analysis.md](file:///C:/Users/rjind/OneDrive/Desktop/UdaanOps/reports/preliminary_data_analysis.md).
- [x] **Lead Classification Engine:** All 436 CRM leads deterministically classified (`304 Valid`: 93 Hot, 136 Warm, 75 Cold; `99 Junk`; `33 Duplicate`) in [lead_classifier.py](file:///C:/Users/rjind/OneDrive/Desktop/UdaanOps/src/lead_classifier.py).
- [x] **Campaign & Daily Analytics:** Computed spend, impressions, clicks, CTR, platform leads vs CRM enquiries, CPVL, conversion rates, and budget utilisation in [campaign_analyzer.py](file:///C:/Users/rjind/OneDrive/Desktop/UdaanOps/src/campaign_analyzer.py).
- [x] **Formula-Driven Performance Workbook:** Generated [Nova_Institute_Performance_Report.xlsx](file:///C:/Users/rjind/OneDrive/Desktop/UdaanOps/reports/Nova_Institute_Performance_Report.xlsx) with 8 tabs (`Summary`, `CRM Leads`, `Campaign Data`, `Daily Performance`, `Bid Suggestions`, `Alerts`, `Change Log`, `Client Update & Accuracy`), live `SUMIF`/`COUNTIFS`/`IFERROR` formulas, conditional formatting, and the Daily Spend vs. Valid Leads combo chart.
- [x] **One-Command AI Agent Orchestrator:** `python main.py --run-agent` executes the complete 9-step workflow idempotently ([orchestrator.py](file:///C:/Users/rjind/OneDrive/Desktop/UdaanOps/src/orchestrator.py)).
- [x] **Bid Suggestions & Agency Rules:** Enforces `<= 5%` auto-approval, `> 5%`/budget/pause human approval, and no AI creative edits ([bid_suggester.py](file:///C:/Users/rjind/OneDrive/Desktop/UdaanOps/src/bid_suggester.py)).
- [x] **Post-Day Alert Engine & Duplicate Prevention:** Detected 13 alerts (3 Nov 26 Google Ads 0-platform-lead alerts, 9 PMax CPVL > ₹1,200 alerts, 1 Nov 20 140.3% overspend alert) and verified 0 duplicates on re-runs ([alert_engine.py](file:///C:/Users/rjind/OneDrive/Desktop/UdaanOps/src/alert_engine.py)).
- [x] **Change Log & Human Approval Workflow:** Verified `Pending`/`Approved`/`Rejected` state transitions and simulated execution block ([change_log.py](file:///C:/Users/rjind/OneDrive/Desktop/UdaanOps/src/change_log.py)).
- [x] **WhatsApp Client Update (<= 6 lines):** Verified 5-line client summary in [whatsapp_client_update.txt](file:///C:/Users/rjind/OneDrive/Desktop/UdaanOps/reports/whatsapp_client_update.txt).
- [x] **Accuracy Monitor:** Evaluated against 40 manually verified ground-truth leads ([verified_lead_eval_set.csv](file:///C:/Users/rjind/OneDrive/Desktop/UdaanOps/data/verified_lead_eval_set.csv)): Label Accuracy `97.50%`, Interest Accuracy `73.68%`.
- [x] **One-Page Review & Demo Script:** Completed [campaign_performance_review.md](file:///C:/Users/rjind/OneDrive/Desktop/UdaanOps/reports/campaign_performance_review.md) and [demo_script.md](file:///C:/Users/rjind/OneDrive/Desktop/UdaanOps/reports/demo_script.md).
- [x] **Streamlit Dashboard:** Built [app.py](file:///C:/Users/rjind/OneDrive/Desktop/UdaanOps/app.py) reading directly from project outputs.
- [x] **Security & Repo Hygiene:** `.env` and `*.json` keys excluded in `.gitignore`; zero hardcoded credentials.
- [x] **Live Google Sheets Cloud Sync:** Verified live upload & formula/chart preservation on Google Sheets (`https://docs.google.com/spreadsheets/d/1rNhZ47FPH06pkoUjAPPgwIYBewnb7frZReSRefDkKWI/edit`) with all 8 tabs, live `SUMIF`/`COUNTIFS`/`IFERROR` calculations, conditional formatting, and the `Daily Performance` chart.
- [x] **Live Gemini API Inference:** Verified live Gemini execution (`mode=gemini`, `google-genai` SDK + `GEMINI_API_KEY`) generating campaign recommendation explanations and the 5-line client WhatsApp update cleanly alongside deterministic guardrails.

## 2. External Manual Steps Before Form Submission
- [ ] **Set Sheet Sharing:** Confirm your Google Sheet (`https://docs.google.com/spreadsheets/d/1rNhZ47FPH06pkoUjAPPgwIYBewnb7frZReSRefDkKWI/edit`) is set to **Anyone with the link can view**, and rotate/delete the chat-shared service account key (`617841cbda1d74aa9678693f0433e01e9bbffa18`) in Google Cloud Console after submission.
- [ ] **Record <= 3-Min Demo Video:** Follow `reports/demo_script.md` and share with **Anyone with the link can view**.
- [ ] **Submit Assignment Form:** Attach Google Sheet link, GitHub/Agent link, One-Page Review (`reports/campaign_performance_review.md`), Demo Video link, and CV.
