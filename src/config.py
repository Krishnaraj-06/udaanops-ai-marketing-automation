"""UdaanOps configuration and business constants for Phase 1 & Phase 2."""

from __future__ import annotations

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_INPUT_FILE = PROJECT_ROOT / "Nova Institute Campaign Data.xlsx"
DATA_DIR = PROJECT_ROOT / "data"
PROMPTS_DIR = PROJECT_ROOT / "prompts"
REPORTS_DIR = PROJECT_ROOT / "reports"
DEFAULT_OUTPUT_REPORT = REPORTS_DIR / "Nova_Institute_Performance_Report.xlsx"
DEFAULT_ANALYSIS_REPORT = REPORTS_DIR / "preliminary_data_analysis.md"

# Phase 2 & 3 state & report paths
ALERT_HISTORY_PATH = REPORTS_DIR / "alert_history.json"
CHANGE_LOG_PATH = REPORTS_DIR / "change_log.json"
ACCURACY_HISTORY_PATH = REPORTS_DIR / "accuracy_history.json"
WHATSAPP_UPDATE_PATH = REPORTS_DIR / "whatsapp_client_update.txt"
GOLD_EVAL_DATASET_PATH = DATA_DIR / "verified_lead_eval_set.csv"

# Human-in-the-Loop (HITL) review & ground truth paths
LEAD_REVIEWS_PATH = REPORTS_DIR / "lead_reviews.json"
HUMAN_VERIFIED_GROUND_TRUTH_PATH = DATA_DIR / "human_verified_crm_ground_truth.csv"
IMPLEMENTATION_REPORT_PATH = REPORTS_DIR / "IMPLEMENTATION_REPORT.md"

# Phase 2 agency rules & AI configuration
AUTO_APPROVAL_MAX_BID_CHANGE_PCT = 5.0
ALERT_CPVL_THRESHOLD = 1200.0
ALERT_BUDGET_UTIL_THRESHOLD_PCT = 120.0
WHATSAPP_MAX_LINES = 6
DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
AGENT_VERSION = "v2.0-phase2"

# Sheet names in source workbook
CAMPAIGN_SHEET_NAME = "Campaign Data"
CRM_SHEET_NAME = "CRM Leads"

# Client performance objectives (Nova Institute of Management, Pune)
TARGET_VALID_LEADS_PER_DAY = 25
TARGET_MAX_COST_PER_VALID_LEAD = 800.0
CAMPAIGN_START_DATE = "2026-11-16"
CAMPAIGN_END_DATE = "2026-11-29"
CAMPAIGN_DAYS = 14

# Expected campaign budgets (INR)
CAMPAIGN_DAILY_BUDGETS = {
    "Google Search – Brand": 1500,
    "Google Search – MBA Admissions": 5000,
    "Google Performance Max": 4000,
    "Meta Lead Form": 3000,
}

# Lead classification constants
VALID_COURSES = {"mba", "pgdm", "executive mba"}

DUMMY_PHONE_NUMBERS = {
    "9999999999",
    "8888888888",
    "7777777777",
    "6666666666",
    "9876543210",
    "1234567890",
    "0000000000",
    "0123456789",
    "6789012345",
    "7890123456",
    "8901234567",
    "5551234567",
    "9123456789",
    "9898989898",
}

TEST_OR_GIBBERISH_NAMES = {
    "test",
    "test lead",
    "test test",
    "asdf",
    "asdfg",
    "qwerty",
    "qwer",
    "hjkl",
    "xyz",
    "aaa",
    "aaaa",
    "abc",
    "abc abc",
    "dummy",
    "fake",
    "sample",
    "na",
    "n/a",
    "none",
    "null",
    "unknown",
    "demo",
}

SPAM_OR_UNRELATED_MESSAGES = {
    "test",
    "asdf",
    "qwerty",
    "hjkl",
    "xyz",
    "aaa",
    "abc",
}

UNRELATED_MESSAGE_KEYWORDS = (
    "second hand laptop",
    "laptop",
    "seo service",
    "part time job",
    "job vacancy",
    "hr number",
    "bcom",
    "b.com",
    "11th",
    "12th",
    "science coaching",
    "commerce",
)

# Interest classification keywords (checked in priority order: Hot -> Warm -> Cold)
HOT_KEYWORDS = (
    "how to apply",
    "admission process",
    "pay",
    "instalment",
    "installment",
    "emi",
    "call",
    "campus visit",
    "visit the campus",
    "visit campus",
    "apply now",
    "enroll",
    "enrol",
)

WARM_KEYWORDS = (
    "fee",
    "fees",
    "placement",
    "eligibility",
    "mah-cet",
    "cet",
    "cat score",
    "score required",
    "scholarship",
    "hostel",
    "batch",
    "batches",
    "specialisation",
    "specialization",
)
