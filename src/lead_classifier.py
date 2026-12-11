"""Deterministic lead classification engine for Nova Institute CRM enquiries."""

from __future__ import annotations

import re
from typing import Any

import pandas as pd

from src.config import (
    SPAM_OR_UNRELATED_MESSAGES,
    TEST_OR_GIBBERISH_NAMES,
    UNRELATED_MESSAGE_KEYWORDS,
    VALID_COURSES,
)
from src.data_cleaner import clean_phone, is_valid_indian_mobile

_GIBBERISH_TOKENS = {"test", "asdf", "qwerty", "hjkl", "xyz", "dummy", "fake"}

_HOT_PATTERNS = [
    ("how to apply", re.compile(r"\bhow to apply\b", re.IGNORECASE)),
    ("admission process", re.compile(r"\badmission process\b", re.IGNORECASE)),
    ("apply", re.compile(r"\bapply\b|\bapplying\b", re.IGNORECASE)),
    ("pay", re.compile(r"\bpay(?:ing|ment)?\b", re.IGNORECASE)),
    ("instalment/EMI", re.compile(r"\binstal+ments?\b|\bemi\b", re.IGNORECASE)),
    ("call request", re.compile(r"\bcall\b|\bcall\s+me\b|\bcallback\b", re.IGNORECASE)),
    (
        "campus visit",
        re.compile(r"\bcampus\s+visit\b|\bvisit\s+(?:the\s+)?campus\b", re.IGNORECASE),
    ),
]

_WARM_PATTERNS = [
    ("fees", re.compile(r"\bfees?\b|\bfee structure\b", re.IGNORECASE)),
    ("placements", re.compile(r"\bplacements?\b", re.IGNORECASE)),
    (
        "eligibility",
        re.compile(
            r"\beligib(?:le|ility)\b|\bmah-?cet\b|\bcat\s+score\b|\bscore\s+required\b",
            re.IGNORECASE,
        ),
    ),
    ("scholarships", re.compile(r"\bscholarships?\b", re.IGNORECASE)),
    ("hostel", re.compile(r"\bhostels?\b", re.IGNORECASE)),
    ("batches", re.compile(r"\bbatch(?:es)?\b|\bweekend\b", re.IGNORECASE)),
    (
        "specialisations",
        re.compile(r"\bspeciali[sz]ations?\b", re.IGNORECASE),
    ),
]


def is_test_or_gibberish_name(name: Any) -> tuple[bool, str | None]:
    """Return True if the lead name is missing, a test entry, or gibberish."""
    if pd.isna(name) or not str(name).strip():
        return True, "Missing name"

    normalized = re.sub(r"\s+", " ", str(name).strip().lower())
    if normalized in TEST_OR_GIBBERISH_NAMES:
        return True, f"Test or gibberish name ({str(name).strip()})"

    if not any(ch.isalpha() for ch in normalized):
        return True, f"Non-alphabetic name ({str(name).strip()})"

    compact = re.sub(r"[^a-z]", "", normalized)
    if len(compact) >= 3 and len(set(compact)) == 1:
        return True, f"Repeated-character gibberish name ({str(name).strip()})"

    tokens = re.findall(r"[a-z]+", normalized)
    if any(tok in _GIBBERISH_TOKENS for tok in tokens):
        return True, f"Test/gibberish token in name ({str(name).strip()})"

    return False, None


def is_unrelated_enquiry(course: Any, message: Any) -> tuple[bool, str | None]:
    """Return True if the enquiry is unrelated to MBA, PGDM, or Executive MBA."""
    course_str = "" if pd.isna(course) else str(course).strip()
    if course_str.lower() not in VALID_COURSES:
        return True, f"Unrelated course ({course_str or 'Missing'})"

    msg_str = "" if pd.isna(message) else str(message).strip()
    msg_lower = re.sub(r"\s+", " ", msg_str.lower())
    if msg_lower in SPAM_OR_UNRELATED_MESSAGES:
        return True, f"Test/gibberish message ({msg_str})"

    for kw in UNRELATED_MESSAGE_KEYWORDS:
        if kw in msg_lower:
            return True, f"Unrelated enquiry topic ({kw})"

    return False, None


def classify_interest(message: Any) -> tuple[str, str]:
    """Classify a Valid lead's interest level as Hot, Warm, or Cold."""
    if pd.isna(message) or not str(message).strip():
        return "Cold", "Valid lead; no enquiry message provided"

    msg_str = str(message).strip()

    for label, pattern in _HOT_PATTERNS:
        if pattern.search(msg_str):
            return "Hot", f"Valid lead; ready for next step ({label})"

    for label, pattern in _WARM_PATTERNS:
        if pattern.search(msg_str):
            return "Warm", f"Valid lead; researching program details ({label})"

    return "Cold", "Valid lead; no clear next-step or research interest"


def classify_leads(crm_df: pd.DataFrame) -> pd.DataFrame:
    """Classify every CRM lead in exact order: Junk -> Duplicate -> Valid.

    Adds columns:
    - `Cleaned Phone`
    - `Label` ('Junk', 'Duplicate', or 'Valid')
    - `Interest` ('Hot', 'Warm', 'Cold' for Valid leads; None otherwise)
    - `Classification Reason`
    """
    result = crm_df.copy()
    if "Cleaned Phone" not in result.columns:
        result["Cleaned Phone"] = result["Phone"].apply(clean_phone)

    seen_valid_phones: dict[str, str] = {}
    labels: list[str] = []
    interests: list[str | None] = []
    reasons: list[str] = []

    for idx, row in result.iterrows():
        lead_id = str(row.get("Lead ID") or f"row_{idx}")
        cleaned_phone = str(row.get("Cleaned Phone") or "")

        # FIRST: JUNK
        junk_reasons: list[str] = []

        phone_ok, phone_reason = is_valid_indian_mobile(cleaned_phone)
        if not phone_ok and phone_reason:
            junk_reasons.append(phone_reason)

        name_bad, name_reason = is_test_or_gibberish_name(row.get("Name"))
        if name_bad and name_reason:
            junk_reasons.append(name_reason)

        unrelated, unrelated_reason = is_unrelated_enquiry(
            row.get("Course Interested"), row.get("Message")
        )
        if unrelated and unrelated_reason:
            junk_reasons.append(unrelated_reason)

        if junk_reasons:
            labels.append("Junk")
            interests.append(None)
            reasons.append("; ".join(junk_reasons))
            continue

        # SECOND: DUPLICATE (not Junk, cleaned phone already appeared earlier)
        if cleaned_phone in seen_valid_phones:
            first_id = seen_valid_phones[cleaned_phone]
            labels.append("Duplicate")
            interests.append(None)
            reasons.append(
                f"Duplicate cleaned phone ({cleaned_phone}) first seen in {first_id}"
            )
            continue

        # THIRD: VALID
        seen_valid_phones[cleaned_phone] = lead_id
        interest, interest_reason = classify_interest(row.get("Message"))
        labels.append("Valid")
        interests.append(interest)
        reasons.append(interest_reason)

    result["Label"] = labels
    result["Interest"] = interests
    result["Classification Reason"] = reasons
    return result


def summarize_classifications(classified_df: pd.DataFrame) -> dict[str, Any]:
    """Return classification distribution summary for reporting and verification."""
    total = len(classified_df)
    label_counts = classified_df["Label"].value_counts().to_dict()
    valid_df = classified_df[classified_df["Label"] == "Valid"]
    interest_counts = valid_df["Interest"].value_counts().to_dict()

    return {
        "total_leads": total,
        "valid_count": int(label_counts.get("Valid", 0)),
        "junk_count": int(label_counts.get("Junk", 0)),
        "duplicate_count": int(label_counts.get("Duplicate", 0)),
        "hot_count": int(interest_counts.get("Hot", 0)),
        "warm_count": int(interest_counts.get("Warm", 0)),
        "cold_count": int(interest_counts.get("Cold", 0)),
        "valid_rate_pct": round(
            (label_counts.get("Valid", 0) / total * 100) if total else 0.0, 2
        ),
    }
