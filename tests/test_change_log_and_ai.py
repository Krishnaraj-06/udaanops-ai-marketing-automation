"""Tests for Change Log human approval workflow and Gemini AI engine fallback."""

from types import SimpleNamespace

import pandas as pd

from src.ai_engine import GeminiAIEngine
from src.change_log import ChangeLogManager


def test_change_log_human_approval_and_idempotency(tmp_path):
    log_path = tmp_path / "change_log.json"
    mgr = ChangeLogManager(log_path=log_path)

    recs = pd.DataFrame(
        [
            {
                "Campaign Name": "Google Search – Brand",
                "Proposed Bid/Target Change": "Daily Budget +₹500",
                "Supporting Metrics": "CPVL ₹204.21",
                "Reasoning": "Losing 35% budget share.",
                "Approval Required": "Yes",
            },
            {
                "Campaign Name": "Google Search – MBA Admissions",
                "Proposed Bid/Target Change": "Target CPA +5.0%",
                "Supporting Metrics": "CPVL ₹655.07",
                "Reasoning": "Stepwise recovery within 5% rule.",
                "Approval Required": "No",
            },
        ]
    )

    first = mgr.record_recommendations(recs)
    assert first["added_count"] == 2
    assert first["total_count"] == 2

    # Human-required change starts Pending and cannot be simulated
    assert mgr.can_simulate_execution("CHG-001") is False
    # <=5% change is Auto-Approved
    assert mgr.can_simulate_execution("CHG-002") is True

    # Approve CHG-001
    approved = mgr.approve("CHG-001", reviewer="Priya Nair")
    assert approved["Approval Status"] == "Approved"
    assert approved["Reviewer"] == "Priya Nair"
    assert mgr.can_simulate_execution("CHG-001") is True

    # Re-recording same recommendations must not duplicate or overwrite human approval
    second = mgr.record_recommendations(recs)
    assert second["added_count"] == 0
    assert second["skipped_existing"] == 2
    df = mgr.to_dataframe()
    assert len(df) == 2
    assert df.loc[df["Change ID"] == "CHG-001", "Approval Status"].iloc[0] == "Approved"

    # Reject flow
    rejected = mgr.reject("CHG-001", reviewer="Priya Nair", reason="Budget freeze")
    assert rejected["Approval Status"] == "Rejected"
    assert mgr.can_simulate_execution("CHG-001") is False


def test_gemini_ai_engine_fallback_without_key(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)

    engine = GeminiAIEngine(api_key="")
    assert engine.is_configured() is False

    msg, mode = engine.generate_whatsapp_message({"spend": 1000}, "Line 1\nLine 2")
    assert mode == "deterministic_fallback"
    assert msg == "Line 1\nLine 2"

    rec_map, rec_mode = engine.explain_campaign_recommendations(
        [{"Campaign": "Test"}],
        [
            {
                "Campaign Name": "Test",
                "Recommended Action": "Monitor",
                "Proposed Bid/Target Change": "0%",
                "Approval Required": "No",
                "Reasoning": "Fallback reasoning.",
            }
        ],
    )
    assert rec_mode == "deterministic_fallback"
    assert rec_map["Test"] == "Fallback reasoning."


def test_gemini_api_failure_triggers_deterministic_fallback():
    class FailingInteractions:
        def create(self, **kwargs):
            raise RuntimeError("429 Quota exceeded")

    failing_client = SimpleNamespace(interactions=FailingInteractions())
    engine = GeminiAIEngine(api_key="dummy-key", client=failing_client)

    msg, mode = engine.generate_whatsapp_message(
        {"spend": 164922}, "Fallback line 1\nFallback line 2"
    )
    assert mode == "deterministic_fallback"
    assert msg == "Fallback line 1\nFallback line 2"
    assert "429 Quota exceeded" in (engine.last_error or "")

    ambig = engine.interpret_ambiguous_enquiries(
        [{"lead_id": "L001", "message": "Just checking"}]
    )
    assert ambig["mode"] == "deterministic_fallback"
    assert ambig["interpretations"]["L001"]["interest"] == "Cold"


def test_gemini_mock_success_and_whatsapp_line_guard():
    class MockInteractions:
        def __init__(self, text: str) -> None:
            self._text = text

        def create(self, **kwargs):
            return SimpleNamespace(output_text=self._text)

    # Valid <= 6 lines succeeds with mode='gemini'
    good_client = SimpleNamespace(interactions=MockInteractions("Line 1\nLine 2\nLine 3"))
    engine = GeminiAIEngine(api_key="dummy-key", client=good_client)
    msg, mode = engine.generate_whatsapp_message({"spend": 100}, "Fallback")
    assert mode == "gemini"
    assert len(msg.splitlines()) == 3

    # >6 lines violates constraint and falls back cleanly
    too_long_client = SimpleNamespace(
        interactions=MockInteractions("\n".join(f"Line {i}" for i in range(1, 9)))
    )
    engine2 = GeminiAIEngine(api_key="dummy-key", client=too_long_client)
    msg2, mode2 = engine2.generate_whatsapp_message({"spend": 100}, "Safe 1-line fallback")
    assert mode2 == "deterministic_fallback"
    assert msg2 == "Safe 1-line fallback"


def test_gemini_secondary_model_fallback_and_verify_connection():
    calls = []

    class PrimaryFailsInteractions:
        def create(self, **kwargs):
            calls.append(kwargs["model"])
            if kwargs["model"] == "gemini-4-hydrogen":
                raise RuntimeError("Model unavailable on tier")
            return SimpleNamespace(output_text="OK")

    client = SimpleNamespace(interactions=PrimaryFailsInteractions())
    engine = GeminiAIEngine(api_key="dummy-key", model="gemini-4-hydrogen", client=client)
    res = engine.verify_connection()
    assert res["live_verified"] is True
    assert calls == ["gemini-4-hydrogen", "gemini-3.5-flash-lite"]
    assert res["model"] == "gemini-3.5-flash-lite"
