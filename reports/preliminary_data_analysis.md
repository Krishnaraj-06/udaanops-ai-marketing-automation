# Preliminary Data Analysis Report — Nova Institute of Management, Pune

**Campaign Period:** 16 Nov 2026 – 29 Nov 2026 (14 days)  
**Source Workbook:** `Nova Institute Campaign Data.xlsx`  

---

## 1. Workbook Schema, Data Types & Missing Values

### 1.1 `Campaign Data` (56 rows × 15 columns)

| Column | Raw Dtype | Missing Values |
|---|---|---:|
| `Date` | `datetime64[ns]` | 0 |
| `Platform` | `object` | 0 |
| `Campaign` | `object` | 0 |
| `Bid Strategy` | `object` | 0 |
| `Target CPA (₹)` | `float64` | 42 |
| `Max CPC (₹)` | `float64` | 42 |
| `Daily Budget (₹)` | `int64` | 0 |
| `Impressions` | `int64` | 0 |
| `Clicks` | `int64` | 0 |
| `Cost (₹)` | `int64` | 0 |
| `Leads (platform)` | `int64` | 0 |
| `Search Impr. Share (%)` | `float64` | 28 |
| `Impr. Share Lost – Budget (%)` | `float64` | 28 |
| `Impr. Share Lost – Rank (%)` | `float64` | 28 |
| `Frequency` | `float64` | 42 |

- **Expected structural nulls:** `Target CPA (₹)` is populated only for `Google Search – MBA Admissions` (14 rows); `Max CPC (₹)` is populated only for `Google Search – Brand` (14 rows); Search Impression Share columns are populated only for the two Google Search campaigns (28 rows); `Frequency` is populated only for `Meta Lead Form` (14 rows).

### 1.2 `CRM Leads` (436 rows × 10 columns)

| Column | Raw Dtype | Missing Values |
|---|---|---:|
| `Lead ID` | `object` | 0 |
| `Date` | `datetime64[ns]` | 0 |
| `Time` | `object` | 0 |
| `Source` | `object` | 0 |
| `Name` | `object` | 0 |
| `Phone` | `object` | 0 |
| `Email` | `object` | 11 |
| `City` | `object` | 0 |
| `Course Interested` | `object` | 0 |
| `Message` | `object` | 119 |

- `Email` is missing in **11** records (all 11 correspond to test/gibberish lead entries).
- `Message` is missing in **119** records (**75** Valid records receive `Cold` interest; the remaining **44** are `Junk` or `Duplicate` and receive no interest level).

---

## 2. Data Quality, Invalid Records & Duplicates

Out of **436** CRM records:
- **Valid:** **304** (69.72%)
  - **Hot:** 93 (30.6% of Valid)
  - **Warm:** 136 (44.7% of Valid)
  - **Cold:** 75 (24.7% of Valid)
- **Junk:** **99** (22.71%)
  - Non-10-digit or invalid-prefix (`0`/`1`/`5`) phone format: **15** rows (e.g., `0000000000`, `1234567890`, `5551234567`, `98765`)
  - Dummy 10-digit numbers starting with 6–9 (`9999999999`, `8888888888`, `9876543210`): **12** rows
  - Test or gibberish names (`test`, `asdf`, `qwerty`, `hjkl`, `xyz`, `aaa`, `abc abc`, `Test Lead`, `TEST TEST`): **39** rows (17 also have `test`/`asdf` messages)
  - Unrelated `Course Interested == 'Other'` (11th commerce, 12th science coaching, BCom, part-time jobs, laptops, SEO services): **33** rows
- **Duplicate:** **33** (7.57%) across **31** unique cleaned phone numbers, spanning both same-source and cross-source repeat submissions.

---

## 3. Campaign Performance Summary

| Campaign | Platform | Daily Budget | Total Spend | Budget Util. | Impressions | Clicks | CTR | Platform Leads | CRM Enquiries | Valid CRM Leads | Cost / Valid Lead |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Google Search – Brand | Google Ads | ₹1,500 | ₹20,829 | 99.2% | 7,985 | 948 | 11.87% | 101 | 109 | 102 | ₹204.21 |
| Meta Lead Form | Meta Ads | ₹3,000 | ₹41,777 | 99.5% | 530,658 | 6,058 | 1.14% | 135 | 135 | 96 | ₹435.18 |
| Google Search – MBA Admissions | Google Ads | ₹5,000 | ₹45,200 | 64.6% | 46,017 | 1,457 | 3.17% | 75 | 78 | 69 | ₹655.07 |
| Google Performance Max | Google Ads | ₹4,000 | ₹57,116 | 102.0% | 326,289 | 3,779 | 1.16% | 274 | 114 | 37 | ₹1,543.68 |

### Portfolio Totals vs. Client Objectives
- **Total Spend:** ₹164,922 / ₹189,000 (87.26% utilisation)
- **Total Platform Leads:** 585 (₹281.92 per platform lead)
- **Total CRM Enquiries:** 436 | **Valid CRM Leads:** 304
- **Daily Valid Lead Target (>= 25/day):** Actual average is **21.71/day** — target met on **5 of 14 days** (**NOT MET** overall).
- **Cost Per Valid Lead Target (<= ₹800):** Actual portfolio CPVL is **₹542.51** — target met on **14 of 14 days** (**MET** at portfolio level, though Google Performance Max is ₹1,543.68).

---

## 4. Key Patterns & Data Inconsistencies

1. **Platform Leads vs. CRM Enquiries Discrepancy:** Platforms reported **585** leads vs. **436** CRM enquiries and **304** Valid CRM leads. `Meta Lead Form` matches 1:1 (135 platform = 135 CRM), whereas `Google Performance Max` reported **274** platform leads but generated only **114** CRM enquiries and **37** Valid leads (66 Junk, 11 Duplicate; CPVL = ₹1,543.68).
2. **Conversion Tracking Gap on 2026-11-26:** **3** Google Ads rows on `2026-11-26` recorded **0** platform leads despite normal clicks and spend, while CRM recorded 20 enquiries from those 3 campaigns on the same day.
3. **Target CPA Cut on `Google Search – MBA Admissions` (2026-11-23):** Target CPA changed from **₹600** (Nov 16–22) to **₹400** (Nov 23–29). Impr. Share Lost – Rank rose from ~45% to ~81–82%, daily spend fell from ~₹4,660 to ~₹1,784, and budget utilisation dropped to **64.57%** overall.
4. **Daily Budget Overspend (>120%):** **1** row exceeded 120% of daily budget (`Google Performance Max` on `2026-11-20` spent ₹5,612 on a ₹4,000 budget = **140.3%**).
5. **Meta Lead Form Creative/Audience Fatigue:** Frequency climbed steadily from **1.38** (Nov 16) to **3.77** (Nov 29), while daily clicks fell from 592 to 253 and leads fell from 14 to 5.
