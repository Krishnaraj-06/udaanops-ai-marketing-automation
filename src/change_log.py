"""Change Log and Human Approval workflow (simulated execution only)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from src.config import CHANGE_LOG_PATH

CHANGE_LOG_COLUMNS = [
    "Change ID",
    "Timestamp",
    "Campaign",
    "Proposed Change",
    "Supporting Evidence",
    "Reasoning",
    "Approval Required",
    "Approval Status",
    "Reviewer",
    "Execution Status",
]


class ChangeLogManager:
    """Persists proposed campaign recommendations and enforces human approval gates."""

    def __init__(self, log_path: Path = CHANGE_LOG_PATH) -> None:
        self.log_path = Path(log_path)

    def load(self) -> list[dict[str, Any]]:
        """Load Change Log records from disk."""
        if not self.log_path.exists():
            return []
        content = self.log_path.read_text(encoding="utf-8").strip()
        if not content:
            return []
        data = json.loads(content)
        return data if isinstance(data, list) else []

    def save(self, entries: list[dict[str, Any]]) -> None:
        """Persist Change Log records to disk."""
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self.log_path.write_text(
            json.dumps(entries, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    def record_recommendations(
        self, bid_suggestions_df: pd.DataFrame
    ) -> dict[str, Any]:
        """Record new recommendations in Change Log without duplicating existing ones."""
        entries = self.load()
        existing_keys = {
            (e["Campaign"], e["Proposed Change"]) for e in entries
        }

        next_num = len(entries) + 1
        now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")
        added: list[dict[str, Any]] = []
        skipped_existing = 0

        for _, row in bid_suggestions_df.iterrows():
            campaign = str(row["Campaign Name"])
            proposed_change = str(row["Proposed Bid/Target Change"])
            key = (campaign, proposed_change)
            if key in existing_keys:
                skipped_existing += 1
                continue

            approval_required = str(row["Approval Required"])
            if approval_required == "No":
                approval_status = "Approved"
                reviewer = "Agency Policy (<=5% Auto-Approval)"
                exec_status = "Simulated - Auto-Approved (<=5% Rule)"
            else:
                approval_status = "Pending"
                reviewer = "Unassigned"
                exec_status = "Blocked - Awaiting Human Approval"

            entry = {
                "Change ID": f"CHG-{next_num:03d}",
                "Timestamp": now_iso,
                "Campaign": campaign,
                "Proposed Change": proposed_change,
                "Supporting Evidence": str(row["Supporting Metrics"]),
                "Reasoning": str(row["Reasoning"]),
                "Approval Required": approval_required,
                "Approval Status": approval_status,
                "Reviewer": reviewer,
                "Execution Status": exec_status,
            }
            entries.append(entry)
            added.append(entry)
            existing_keys.add(key)
            next_num += 1

        self.save(entries)
        return {
            "added_count": len(added),
            "skipped_existing": skipped_existing,
            "total_count": len(entries),
            "added_entries": added,
            "all_entries": entries,
        }

    def approve(self, change_id: str, reviewer: str = "Human Reviewer") -> dict[str, Any]:
        """Approve a Change Log entry and mark it as simulated-ready."""
        entries = self.load()
        for entry in entries:
            if entry["Change ID"] == change_id:
                entry["Approval Status"] = "Approved"
                entry["Reviewer"] = reviewer
                entry["Execution Status"] = "Simulated - Human Approved (Not Pushed to Ad Platform)"
                self.save(entries)
                return entry
        raise KeyError(f"Change ID not found: {change_id}")

    def reject(
        self,
        change_id: str,
        reviewer: str = "Human Reviewer",
        reason: str | None = None,
    ) -> dict[str, Any]:
        """Reject a Change Log entry and ensure it is never applied."""
        entries = self.load()
        for entry in entries:
            if entry["Change ID"] == change_id:
                entry["Approval Status"] = "Rejected"
                entry["Reviewer"] = reviewer
                entry["Execution Status"] = (
                    f"Rejected - Not Applied ({reason})"
                    if reason
                    else "Rejected - Not Applied"
                )
                self.save(entries)
                return entry
        raise KeyError(f"Change ID not found: {change_id}")

    def can_simulate_execution(self, change_id: str) -> bool:
        """Verify that a recommendation cannot execute unless approved."""
        for entry in self.load():
            if entry["Change ID"] == change_id:
                if entry["Approval Required"] == "Yes":
                    return entry["Approval Status"] == "Approved"
                return entry["Approval Status"] == "Approved"
        raise KeyError(f"Change ID not found: {change_id}")

    def to_dataframe(self, status_filter: str | None = None) -> pd.DataFrame:
        """Return Change Log entries as a structured DataFrame."""
        entries = self.load()
        if status_filter is not None:
            entries = [e for e in entries if e["Approval Status"] == status_filter]
        if not entries:
            return pd.DataFrame(columns=CHANGE_LOG_COLUMNS)
        return pd.DataFrame(entries)[CHANGE_LOG_COLUMNS]


def sync_bid_suggestions_with_change_log(
    bid_suggestions_df: pd.DataFrame, change_log_df: pd.DataFrame
) -> pd.DataFrame:
    """Synchronize Bid Suggestions approval status with human decisions in Change Log."""
    if bid_suggestions_df.empty or change_log_df.empty:
        return bid_suggestions_df.copy()

    status_map: dict[tuple[str, str], tuple[str, str]] = {}
    for _, row in change_log_df.iterrows():
        key = (str(row["Campaign"]), str(row["Proposed Change"]))
        status_map[key] = (
            str(row["Approval Required"]),
            str(row["Approval Status"]),
        )

    synced = bid_suggestions_df.copy()
    new_statuses: list[str] = []
    for _, row in synced.iterrows():
        key = (str(row["Campaign Name"]), str(row["Proposed Bid/Target Change"]))
        if key in status_map:
            req, chg_status = status_map[key]
            if req == "No" and chg_status == "Approved":
                new_statuses.append("Auto-Approved")
            else:
                new_statuses.append(chg_status)
        else:
            new_statuses.append(str(row["Approval Status"]))
    synced["Approval Status"] = new_statuses
    return synced
