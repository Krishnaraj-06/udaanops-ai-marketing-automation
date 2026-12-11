# UdaanOps — 3-Minute Demo Recording Script

**Target Duration:** ~2:50 (strictly <= 3:00)  
**Setup Before Recording:** Open terminal in `UdaanOps/`, have `reports/Nova_Institute_Performance_Report.xlsx` (or imported Google Sheet) open in background, and optionally run `streamlit run app.py` in a browser tab.

---

### [0:00 – 0:25] Introduce UdaanOps & The Problem
> "Hi, this is my demo of **UdaanOps**, an automated marketing intelligence and optimization workflow built for **Nova Institute of Management, Pune**.  
> From November 16 to 29, 2026, Nova Institute ran four campaigns across Google Ads and Meta Ads with two strict targets: at least **25 valid leads per day**, and a **cost per valid lead of ₹800 or less**.  
> The challenge is that ad platforms reported **585 leads**, but the raw CRM contains **436 enquiries** full of dummy numbers, test submissions, off-topic queries, and cross-channel duplicates."

### [0:25 – 0:55] Show the Performance Report & Campaign Metrics
> *(Switch to `Nova_Institute_Performance_Report.xlsx` — `Summary` & `Daily Performance` tabs)*  
> "First, here is our formula-driven workbook built with `SUMIF`, `COUNTIFS`, and `IFERROR` formulas plus conditional formatting and a Daily Spend versus Valid Leads chart.  
> Across 436 CRM leads, our deterministic classifier labeled **304 Valid** (93 Hot, 136 Warm, 75 Cold), **99 Junk**, and **33 Duplicate**.  
> Total spend was **₹164,922** — averaging **21.71 valid leads/day** (below the 25/day goal) at **₹542.51 cost per valid lead**.  
> Notice the gap: **Google Search – Brand** delivered **102 valid leads at ₹204.21**, whereas **Google Performance Max** delivered only **37 valid leads at ₹1,543.68** with a 57.9% junk rate."

### [0:55 – 1:30] Run the AI Automation Agent
> *(Switch to terminal and run: `python main.py --run-agent`)*  
> "Now I'll run the complete Phase 2 automation workflow with a single command: `python main.py --run-agent`.  
> In one pass, the orchestrator loads and cleans the workbook, classifies all 436 leads, computes campaign analytics, evaluates agency-bounded bid suggestions, runs post-day anomaly alerts with duplicate prevention, records everything in the Change Log, checks classification accuracy against a verified 40-lead ground truth set, and generates a 5-line WhatsApp update for the client.  
> Notice that because no live Gemini API key is set in this environment, the AI engine runs in transparent deterministic fallback mode without fabricating API results."

### [1:30 – 2:00] Demonstrate Bid Suggestions, Alerts & Change Log
> *(Show `Bid Suggestions`, `Alerts`, and `Change Log` tabs or terminal/JSON outputs)*  
> "Let's look at the governance outputs:  
> - In **Alerts**, the agent flagged **13 unique alerts** — including the **November 26 Google Ads outage** where all 3 Google campaigns logged 0 platform leads despite 387 clicks, while CRM still received 20 enquiries; plus 9 days where Performance Max exceeded ₹1,200 CPVL and November 20's **140.3% budget overspend**. Re-running the agent skips all 13 duplicates.  
> - In **Change Log**, agency rules are strictly enforced: **Google Search – MBA Admissions**'s `+5%` Target CPA change is auto-approved (`CHG-003`), while budget changes on Brand and PMax and the human creative refresh on Meta remain `Blocked - Awaiting Human Approval` until approved via CLI or UI."

### [2:00 – 2:30] One AI Recommendation I Disagree With — And Why
> "Here is one agent decision I **disagree with**: on **Google Search – MBA Admissions**, the agent recommended a `+5%` Target CPA increase from **₹400 to ₹420** simply to stay inside the 5% auto-approval guardrail.  
> Looking at the weekly split, in **Week 1** when Target CPA was **₹600**, this campaign generated **51 valid leads at ₹641.45 CPVL** — helping the entire portfolio hit **25.43 valid leads/day**. When Target CPA was cut to ₹400 on November 23, Impression Share Lost to Rank spiked from **45% to 81.6%** and valid leads collapsed to **18 in Week 2**.  
> A tiny ₹20 bump to ₹420 leaves the campaign starved of volume. I would submit a human-approved change to **restore Target CPA back to ₹600** immediately."

### [2:30 – 3:00] Show Final Dashboard / Output & Conclude
> *(Show the Streamlit dashboard `streamlit run app.py` and the 5-line WhatsApp update)*  
> "Finally, the **UdaanOps** Streamlit dashboard surfaces all executive KPIs, lead intelligence, alerts, interactive Change Log approvals, and the 5-line client WhatsApp update directly from the generated pipeline outputs.  
> All **25 unit and integration tests** pass. Thank you for watching!"
