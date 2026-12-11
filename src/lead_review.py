"""Human-in-the-Loop (HITL) CRM Lead Review, Correction Store, and Ground Truth Export."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from src.config import HUMAN_VERIFIED_GROUND_TRUTH_PATH, LEAD_REVIEWS_PATH

VALID_LABELS = ("Valid", "Junk", "Duplicate")
VALID_INTERESTS = ("Hot", "Warm", "Cold")

GROUND_TRUTH_COLUMNS = [
    "Lead ID",
    "Date",
    "Time",
    "Source",
    "Name",
    "Phone",
    "Email",
    "City",
    "Course Interested",
    "Message",
    "Expected Label",
    "Expected Interest",
    "Reviewer",
    "Review Notes",
    "Reviewed At",
]


def _clean_optional_str(value: Any) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    text = str(value).strip()
    return "" if text.lower() == "nan" else text


class LeadReviewManager:
    """Manages human review decisions and corrections separately from original predictions."""

    def __init__(
        self,
        reviews_path: Path = LEAD_REVIEWS_PATH,
        ground_truth_path: Path = HUMAN_VERIFIED_GROUND_TRUTH_PATH,
    ) -> None:
        self.reviews_path = Path(reviews_path)
        self.ground_truth_path = Path(ground_truth_path)

    def _load_store(self) -> dict[str, Any]:
        if not self.reviews_path.exists():
            return {"reviews": {}, "feedback_history": []}
        content = self.reviews_path.read_text(encoding="utf-8").strip()
        if not content:
            return {"reviews": {}, "feedback_history": []}
        data = json.loads(content)
        if not isinstance(data, dict):
            return {"reviews": {}, "feedback_history": []}
        reviews = data.get("reviews", {})
        history = data.get("feedback_history", [])
        return {
            "reviews": reviews if isinstance(reviews, dict) else {},
            "feedback_history": history if isinstance(history, list) else [],
        }

    def _save_store(self, store: dict[str, Any]) -> None:
        self.reviews_path.parent.mkdir(parents=True, exist_ok=True)
        self.reviews_path.write_text(
            json.dumps(store, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    def load_reviews(self) -> dict[str, dict[str, Any]]:
        """Return mapping of Lead ID -> latest human review record."""
        return self._load_store()["reviews"]

    def load_feedback_history(self) -> list[dict[str, Any]]:
        """Return chronological append-only human feedback history."""
        return self._load_store()["feedback_history"]

    @staticmethod
    def is_ambiguous_or_flagged(
        row: pd.Series, ai_interpretations: dict[str, dict[str, str]] | None = None
    ) -> bool:
        """Identify leads that merit human inspection without altering classifier output."""
        lead_id = str(row.get("Lead ID", ""))
        label = _clean_optional_str(row.get("Predicted Label") or row.get("Label"))
        interest = _clean_optional_str(row.get("Predicted Interest") or row.get("Interest"))
        message = _clean_optional_str(row.get("Message"))
        reason = _clean_optional_str(row.get("Classification Reason"))

        # Ambiguous non-empty message that deterministic keywords left Cold
        if label == "Valid" and interest == "Cold" and message:
            return True

        # Borderline Junk where mobile/course looked valid but topic/name flagged
        if label == "Junk" and "Unrelated enquiry topic" in reason:
            return True

        # AI suggestion disagrees with deterministic interest
        if ai_interpretations and lead_id in ai_interpretations:
            ai_int = _clean_optional_str(ai_interpretations[lead_id].get("interest"))
            if ai_int and interest and ai_int != interest:
                return True

        return False

    def submit_review(
        self,
        lead_row: pd.Series | dict[str, Any],
        human_label: str,
        human_interest: str | None = None,
        reviewer: str = "Human Reviewer",
        review_notes: str = "",
        export_to_ground_truth: bool = True,
    ) -> dict[str, Any]:
        """Record a human confirmation or correction while preserving original predictions.

        Enforces:
        - `Junk` and `Duplicate` never retain an `Interest` value (`None`).
        - Original `Predicted Label` and `Predicted Interest` remain immutable.
        - Repeated submissions for the same Lead ID update in place (no duplicate records).
        """
        if human_label not in VALID_LABELS:
            raise ValueError(f"Invalid Label {human_label!r}; must be one of {VALID_LABELS}")

        normalized_interest: str | None
        if human_label in ("Junk", "Duplicate"):
            normalized_interest = None
        else:
            if human_interest not in VALID_INTERESTS:
                raise ValueError(
                    f"Valid leads require Interest in {VALID_INTERESTS}; got {human_interest!r}"
                )
            normalized_interest = human_interest

        row_dict = dict(lead_row)
        lead_id = _clean_optional_str(row_dict.get("Lead ID"))
        if not lead_id:
            raise ValueError("Lead ID is required to record a review.")

        pred_label = _clean_optional_str(
            row_dict.get("Predicted Label") or row_dict.get("Label")
        )
        pred_interest_raw = _clean_optional_str(
            row_dict.get("Predicted Interest")
            if "Predicted Interest" in row_dict
            else row_dict.get("Interest")
        )
        pred_interest = pred_interest_raw or None

        is_changed = (human_label != pred_label) or (normalized_interest != pred_interest)
        review_status = "Corrected" if is_changed else "Confirmed"
        now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")
        clean_reviewer = reviewer.strip() or "Human Reviewer"
        clean_notes = review_notes.strip()

        record = {
            "Lead ID": lead_id,
            "Date": (
                row_dict["Date"].strftime("%Y-%m-%d")
                if hasattr(row_dict.get("Date"), "strftime")
                else _clean_optional_str(row_dict.get("Date"))
            ),
            "Time": _clean_optional_str(row_dict.get("Time")),
            "Source": _clean_optional_str(row_dict.get("Source")),
            "Name": _clean_optional_str(row_dict.get("Name")),
            "Phone": _clean_optional_str(row_dict.get("Phone")),
            "Email": _clean_optional_str(row_dict.get("Email")),
            "City": _clean_optional_str(row_dict.get("City")),
            "Course Interested": _clean_optional_str(row_dict.get("Course Interested")),
            "Message": _clean_optional_str(row_dict.get("Message")),
            "Predicted Label": pred_label,
            "Predicted Interest": pred_interest,
            "AI Suggested Interest": _clean_optional_str(
                row_dict.get("AI Suggested Interest")
            )
            or None,
            "Human Label": human_label,
            "Human Interest": normalized_interest,
            "Review Status": review_status,
            "Reviewer": clean_reviewer,
            "Review Notes": clean_notes,
            "Reviewed At": now_iso,
        }

        store = self._load_store()
        existing = store["reviews"].get(lead_id)
        store["reviews"][lead_id] = record

        # Append to feedback_history only if decision actually changed from last recorded state
        is_duplicate_submission = (
            existing is not None
            and existing.get("Human Label") == record["Human Label"]
            and existing.get("Human Interest") == record["Human Interest"]
            and existing.get("Review Notes", "") == record["Review Notes"]
            and existing.get("Reviewer", "") == record["Reviewer"]
        )
        if not is_duplicate_submission:
            store["feedback_history"].append(
                {
                    "Lead ID": lead_id,
                    "Predicted Label": pred_label,
                    "Predicted Interest": pred_interest,
                    "Human Label": human_label,
                    "Human Interest": normalized_interest,
                    "Action": review_status,
                    "Reviewer": clean_reviewer,
                    "Review Notes": clean_notes,
                    "Timestamp": now_iso,
                }
            )

        self._save_store(store)

        if export_to_ground_truth:
            self.export_verified_ground_truth()

        return record

    def export_verified_ground_truth(self) -> Path:
        """Export ONLY human-verified (Confirmed/Corrected) CRM leads to CSV without duplicates.

        Never exports unreviewed model/rule predictions as ground truth.
        """
        reviews = self.load_reviews()
        verified_rows = [
            rec
            for rec in reviews.values()
            if rec.get("Review Status") in ("Confirmed", "Corrected")
        ]
        self.ground_truth_path.parent.mkdir(parents=True, exist_ok=True)
        if not verified_rows:
            pd.DataFrame(columns=GROUND_TRUTH_COLUMNS).to_csv(
                self.ground_truth_path, index=False
            )
            return self.ground_truth_path

        export_records = [
            {
                "Lead ID": rec["Lead ID"],
                "Date": rec.get("Date", ""),
                "Time": rec.get("Time", ""),
                "Source": rec.get("Source", ""),
                "Name": rec.get("Name", ""),
                "Phone": rec.get("Phone", ""),
                "Email": rec.get("Email", ""),
                "City": rec.get("City", ""),
                "Course Interested": rec.get("Course Interested", ""),
                "Message": rec.get("Message", ""),
                "Expected Label": rec["Human Label"],
                "Expected Interest": rec["Human Interest"] or "",
                "Reviewer": rec.get("Reviewer", ""),
                "Review Notes": rec.get("Review Notes", ""),
                "Reviewed At": rec.get("Reviewed At", ""),
            }
            for rec in sorted(verified_rows, key=lambda r: r["Lead ID"])
        ]
        df = pd.DataFrame(export_records, columns=GROUND_TRUTH_COLUMNS).drop_duplicates(
            subset=["Lead ID"], keep="last"
        )
        df.to_csv(self.ground_truth_path, index=False)
        return self.ground_truth_path

    def apply_reviews(
        self,
        classified_df: pd.DataFrame,
        ai_interpretations: dict[str, dict[str, str]] | None = None,
    ) -> pd.DataFrame:
        """Overlay saved human corrections while preserving original predictions.

        - `Predicted Label` & `Predicted Interest` always keep the original classifier outputs.
        - `Label` & `Interest` become the effective final values (human override if reviewed).
        """
        result = classified_df.copy()
        result["Predicted Label"] = result["Label"]
        result["Predicted Interest"] = result["Interest"]

        reviews = self.load_reviews()
        interp_map = ai_interpretations or {}

        ai_interests: list[str | None] = []
        ai_notes: list[str] = []
        review_statuses: list[str] = []
        human_labels: list[str | None] = []
        human_interests: list[str | None] = []
        reviewers: list[str] = []
        review_notes_list: list[str] = []
        reviewed_ats: list[str] = []
        final_labels: list[str] = []
        final_interests: list[str | None] = []

        for _, row in result.iterrows():
            lead_id = str(row["Lead ID"])
            pred_lbl = str(row["Predicted Label"])
            pred_int = None if pd.isna(row["Predicted Interest"]) else str(row["Predicted Interest"])

            ai_entry = interp_map.get(lead_id, {})
            ai_int = ai_entry.get("interest") if isinstance(ai_entry, dict) else None
            ai_note = str(ai_entry.get("interpretation", "")) if isinstance(ai_entry, dict) else ""
            ai_interests.append(ai_int)
            ai_notes.append(ai_note)

            rev = reviews.get(lead_id)
            if rev is not None:
                h_lbl = str(rev["Human Label"])
                h_int = rev.get("Human Interest") or None
                if h_lbl in ("Junk", "Duplicate"):
                    h_int = None
                review_statuses.append(str(rev.get("Review Status", "Confirmed")))
                human_labels.append(h_lbl)
                human_interests.append(h_int)
                reviewers.append(str(rev.get("Reviewer", "")))
                review_notes_list.append(str(rev.get("Review Notes", "")))
                reviewed_ats.append(str(rev.get("Reviewed At", "")))
                final_labels.append(h_lbl)
                final_interests.append(h_int)
            else:
                flagged = self.is_ambiguous_or_flagged(row, interp_map)
                review_statuses.append("Pending Review" if flagged else "Auto-Classified")
                human_labels.append(None)
                human_interests.append(None)
                reviewers.append("")
                review_notes_list.append("")
                reviewed_ats.append("")
                final_labels.append(pred_lbl)
                final_interests.append(pred_int)

        result["AI Suggested Interest"] = ai_interests
        result["AI Interpretation"] = ai_notes
        result["Review Status"] = review_statuses
        result["Human Label"] = human_labels
        result["Human Interest"] = human_interests
        result["Reviewer"] = reviewers
        result["Review Notes"] = review_notes_list
        result["Reviewed At"] = reviewed_ats
        result["Label"] = final_labels
        result["Interest"] = final_interests
        return result

    def summarize_reviews(self, reviewed_df: pd.DataFrame) -> dict[str, int]:
        """Return counts of Pending Review, Confirmed, Corrected, and Auto-Classified leads."""
        statuses = reviewed_df["Review Status"].value_counts().to_dict() if "Review Status" in reviewed_df.columns else {}
        return {
            "pending_review": int(statuses.get("Pending Review", 0)),
            "confirmed": int(statuses.get("Confirmed", 0)),
            "corrected": int(statuses.get("Corrected", 0)),
            "auto_classified": int(statuses.get("Auto-Classified", 0)),
            "total_human_verified": int(statuses.get("Confirmed", 0) + statuses.get("Corrected", 0)),
            "feedback_history_count": len(self.load_feedback_history()),
        }
