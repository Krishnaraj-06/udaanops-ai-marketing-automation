"""Accuracy & classification evaluation module against a manually verified dataset."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from src.config import (
    ACCURACY_HISTORY_PATH,
    AGENT_VERSION,
    GOLD_EVAL_DATASET_PATH,
    HUMAN_VERIFIED_GROUND_TRUTH_PATH,
)
from src.data_cleaner import clean_crm_leads
from src.lead_classifier import classify_leads


def _compute_classification_metrics(
    y_true: list[str], y_pred: list[str], classes: list[str]
) -> dict[str, Any]:
    """Compute Accuracy, per-class Precision/Recall/F1, and Macro F1."""
    total = len(y_true)
    correct = sum(1 for t, p in zip(y_true, y_pred) if t == p)
    accuracy = round((correct / total) if total else 0.0, 4)

    per_class: dict[str, dict[str, Any]] = {}
    precisions: list[float] = []
    recalls: list[float] = []
    f1s: list[float] = []

    for cls in classes:
        tp = sum(1 for t, p in zip(y_true, y_pred) if t == cls and p == cls)
        fp = sum(1 for t, p in zip(y_true, y_pred) if t != cls and p == cls)
        fn = sum(1 for t, p in zip(y_true, y_pred) if t == cls and p != cls)
        support = tp + fn

        precision = (tp / (tp + fp)) if (tp + fp) > 0 else 0.0
        recall = (tp / (tp + fn)) if (tp + fn) > 0 else 0.0
        f1 = (
            (2 * precision * recall / (precision + recall))
            if (precision + recall) > 0
            else 0.0
        )

        per_class[cls] = {
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "f1_score": round(f1, 4),
            "support": support,
        }
        if support > 0:
            precisions.append(precision)
            recalls.append(recall)
            f1s.append(f1)

    macro_precision = round(sum(precisions) / len(precisions), 4) if precisions else 0.0
    macro_recall = round(sum(recalls) / len(recalls), 4) if recalls else 0.0
    macro_f1 = round(sum(f1s) / len(f1s), 4) if f1s else 0.0

    return {
        "total_evaluated": total,
        "correct": correct,
        "accuracy": accuracy,
        "macro_precision": macro_precision,
        "macro_recall": macro_recall,
        "macro_f1": macro_f1,
        "per_class": per_class,
    }


def evaluate_classification_accuracy(
    eval_csv_path: Path = GOLD_EVAL_DATASET_PATH,
    history_path: Path | None = ACCURACY_HISTORY_PATH,
    agent_version: str = AGENT_VERSION,
    ai_mode: str = "deterministic_fallback",
) -> dict[str, Any]:
    """Evaluate the lead classifier against manually verified ground truth labels.

    Never uses the agent's own predictions as ground truth.
    """
    path = Path(eval_csv_path)
    if not path.exists():
        raise FileNotFoundError(f"Verified evaluation dataset not found: {path}")

    gold_df = pd.read_csv(
        path,
        dtype={"Lead ID": str, "Phone": str, "Time": str},
    )
    gold_df["Expected Label"] = gold_df["Expected Label"].fillna("").str.strip()
    gold_df["Expected Interest"] = gold_df["Expected Interest"].fillna("").str.strip()

    input_cols = [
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
    ]
    cleaned = clean_crm_leads(gold_df[input_cols])
    predicted = classify_leads(cleaned)

    merged = gold_df[["Lead ID", "Expected Label", "Expected Interest", "Notes"]].merge(
        predicted[["Lead ID", "Label", "Interest", "Message", "Classification Reason"]],
        on="Lead ID",
        how="left",
    )
    merged["Predicted Label"] = merged["Label"].fillna("")
    merged["Predicted Interest"] = merged["Interest"].fillna("")

    label_metrics = _compute_classification_metrics(
        y_true=merged["Expected Label"].tolist(),
        y_pred=merged["Predicted Label"].tolist(),
        classes=["Valid", "Junk", "Duplicate"],
    )

    # Evaluate Interest strictly on leads that are truly Valid and predicted Valid
    valid_subset = merged[
        (merged["Expected Label"] == "Valid") & (merged["Predicted Label"] == "Valid")
    ]
    interest_metrics = _compute_classification_metrics(
        y_true=valid_subset["Expected Interest"].tolist(),
        y_pred=valid_subset["Predicted Interest"].tolist(),
        classes=["Hot", "Warm", "Cold"],
    )

    mismatches = merged[
        (merged["Expected Label"] != merged["Predicted Label"])
        | (merged["Expected Interest"] != merged["Predicted Interest"])
    ][
        [
            "Lead ID",
            "Expected Label",
            "Predicted Label",
            "Expected Interest",
            "Predicted Interest",
            "Message",
            "Notes",
        ]
    ].to_dict(
        orient="records"
    )

    snapshot = {
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "agent_version": agent_version,
        "ai_mode": ai_mode,
        "dataset_type": "benchmark",
        "eval_dataset": path.name,
        "note": "Tracks deterministic/prompt rule iteration accuracy; Gemini model is not retrained.",
        "label_metrics": label_metrics,
        "interest_metrics": interest_metrics,
        "mismatch_count": len(mismatches),
    }

    if history_path is not None:
        _append_accuracy_snapshot(snapshot, Path(history_path))

    return {
        **snapshot,
        "mismatches": mismatches,
    }


def _append_accuracy_snapshot(snapshot: dict[str, Any], history_path: Path) -> None:
    history_path.parent.mkdir(parents=True, exist_ok=True)
    history: list[dict[str, Any]] = []
    if history_path.exists() and history_path.read_text(encoding="utf-8").strip():
        loaded = json.loads(history_path.read_text(encoding="utf-8"))
        if isinstance(loaded, list):
            history = loaded
    history.append(snapshot)
    history_path.write_text(
        json.dumps(history, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def load_accuracy_history(
    history_path: Path = ACCURACY_HISTORY_PATH,
) -> list[dict[str, Any]]:
    """Load persisted accuracy evaluation snapshots."""
    hp = Path(history_path)
    if not hp.exists():
        return []
    text = hp.read_text(encoding="utf-8").strip()
    if not text:
        return []
    data = json.loads(text)
    return data if isinstance(data, list) else []


def evaluate_human_verified_ground_truth(
    ground_truth_csv_path: Path = HUMAN_VERIFIED_GROUND_TRUTH_PATH,
    classified_crm_df: pd.DataFrame | None = None,
    history_path: Path | None = ACCURACY_HISTORY_PATH,
    agent_version: str = AGENT_VERSION,
    ai_mode: str = "deterministic_fallback",
) -> dict[str, Any]:
    """Evaluate original predictions against human-verified CRM ground truth.

    Evaluated strictly separately from `verified_lead_eval_set.csv`.
    Never treats unreviewed predictions as ground truth.
    """
    path = Path(ground_truth_csv_path)
    empty_metrics = {
        "total_evaluated": 0,
        "correct": 0,
        "accuracy": 0.0,
        "macro_precision": 0.0,
        "macro_recall": 0.0,
        "macro_f1": 0.0,
        "per_class": {},
    }

    if not path.exists():
        return {
            "status": "no_verified_records",
            "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "agent_version": agent_version,
            "ai_mode": ai_mode,
            "dataset_type": "human_verified_crm",
            "eval_dataset": path.name,
            "note": "No human-verified CRM ground-truth records exported yet.",
            "label_metrics": empty_metrics,
            "interest_metrics": empty_metrics,
            "mismatch_count": 0,
            "mismatches": [],
        }

    gold_df = pd.read_csv(
        path,
        dtype={"Lead ID": str, "Phone": str, "Time": str},
    )
    if gold_df.empty:
        return {
            "status": "no_verified_records",
            "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "agent_version": agent_version,
            "ai_mode": ai_mode,
            "dataset_type": "human_verified_crm",
            "eval_dataset": path.name,
            "note": "No human-verified CRM ground-truth records exported yet.",
            "label_metrics": empty_metrics,
            "interest_metrics": empty_metrics,
            "mismatch_count": 0,
            "mismatches": [],
        }

    gold_df["Expected Label"] = gold_df["Expected Label"].fillna("").str.strip()
    gold_df["Expected Interest"] = gold_df["Expected Interest"].fillna("").str.strip()

    if classified_crm_df is not None:
        pred_label_col = (
            "Predicted Label" if "Predicted Label" in classified_crm_df.columns else "Label"
        )
        pred_int_col = (
            "Predicted Interest"
            if "Predicted Interest" in classified_crm_df.columns
            else "Interest"
        )
        pred_source = classified_crm_df[
            ["Lead ID", pred_label_col, pred_int_col, "Message"]
        ].rename(
            columns={
                pred_label_col: "Predicted Label",
                pred_int_col: "Predicted Interest",
            }
        )
    else:
        input_cols = [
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
        ]
        pred_df = classify_leads(clean_crm_leads(gold_df[input_cols]))
        pred_source = pred_df[["Lead ID", "Label", "Interest", "Message"]].rename(
            columns={"Label": "Predicted Label", "Interest": "Predicted Interest"}
        )

    merged = gold_df[["Lead ID", "Expected Label", "Expected Interest", "Review Notes"]].merge(
        pred_source, on="Lead ID", how="left"
    )
    merged["Predicted Label"] = merged["Predicted Label"].fillna("")
    merged["Predicted Interest"] = merged["Predicted Interest"].fillna("")

    label_metrics = _compute_classification_metrics(
        y_true=merged["Expected Label"].tolist(),
        y_pred=merged["Predicted Label"].tolist(),
        classes=["Valid", "Junk", "Duplicate"],
    )

    valid_subset = merged[
        (merged["Expected Label"] == "Valid") & (merged["Predicted Label"] == "Valid")
    ]
    interest_metrics = _compute_classification_metrics(
        y_true=valid_subset["Expected Interest"].tolist(),
        y_pred=valid_subset["Predicted Interest"].tolist(),
        classes=["Hot", "Warm", "Cold"],
    )

    mismatches = merged[
        (merged["Expected Label"] != merged["Predicted Label"])
        | (merged["Expected Interest"] != merged["Predicted Interest"])
    ][
        [
            "Lead ID",
            "Expected Label",
            "Predicted Label",
            "Expected Interest",
            "Predicted Interest",
            "Message",
            "Review Notes",
        ]
    ].to_dict(
        orient="records"
    )

    snapshot = {
        "status": "evaluated",
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "agent_version": agent_version,
        "ai_mode": ai_mode,
        "dataset_type": "human_verified_crm",
        "eval_dataset": path.name,
        "note": "Evaluates original agent predictions against human-verified CRM records; Gemini model is not retrained.",
        "label_metrics": label_metrics,
        "interest_metrics": interest_metrics,
        "mismatch_count": len(mismatches),
    }

    if history_path is not None:
        _append_accuracy_snapshot(snapshot, Path(history_path))

    return {
        **snapshot,
        "mismatches": mismatches,
    }
