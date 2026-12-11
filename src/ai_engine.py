"""Gemini AI Engine with strict deterministic guardrails and automatic fallback."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

from src.config import DEFAULT_GEMINI_MODEL, PROMPTS_DIR, WHATSAPP_MAX_LINES
from src.lead_classifier import classify_interest


def load_prompt(prompt_filename: str, prompts_dir: Path = PROMPTS_DIR) -> str:
    """Load a prompt template from the prompts directory."""
    path = prompts_dir / prompt_filename
    if not path.exists():
        raise FileNotFoundError(f"Prompt template not found: {path}")
    return path.read_text(encoding="utf-8").strip()


DEFAULT_FALLBACK_MODELS = ("gemini-3.5-flash-lite", "gemini-4-hydrogen")


def _extract_interaction_text(interaction: Any) -> str | None:
    """Extract text safely from a google-genai Interactions API response."""
    text = getattr(interaction, "output_text", None)
    if text:
        return str(text).strip()
    steps = getattr(interaction, "steps", None) or []
    for step in reversed(steps):
        contents = getattr(step, "content", None) or []
        parts = [getattr(c, "text", None) for c in contents if getattr(c, "text", None)]
        if parts:
            return "\n".join(str(p) for p in parts).strip()
    return None
    """Load a prompt template from the prompts directory."""
    path = prompts_dir / prompt_filename
    if not path.exists():
        raise FileNotFoundError(f"Prompt template not found: {path}")
    return path.read_text(encoding="utf-8").strip()


def _extract_json_block(text: str) -> dict[str, Any]:
    """Extract and parse a JSON object from model output."""
    cleaned = text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, re.DOTALL)
    if fence_match:
        cleaned = fence_match.group(1)
    else:
        brace_match = re.search(r"\{.*\}", cleaned, re.DOTALL)
        if brace_match:
            cleaned = brace_match.group(0)
    parsed = json.loads(cleaned)
    if not isinstance(parsed, dict):
        raise ValueError("Expected JSON object from Gemini output")
    return parsed


class GeminiAIEngine:
    """Wrapper around Google Gemini API (`google-genai`) with deterministic fallback.

    Deterministic Python logic always enforces classification rules, budget math,
    bid change thresholds, approval rules, and alert triggers.
    """

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        prompts_dir: Path = PROMPTS_DIR,
        client: Any = None,
    ) -> None:
        self.api_key = (
            api_key
            if api_key is not None
            else (
                os.getenv("GEMINI_API_KEY", "").strip()
                or os.getenv("GOOGLE_API_KEY", "").strip()
            )
        )
        self.model = model or os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip()
        self.prompts_dir = prompts_dir
        self._injected_client = client
        self.sdk_installed = self._check_sdk_installed()
        self.last_mode = "not_run"
        self.last_error: str | None = None

    @staticmethod
    def _check_sdk_installed() -> bool:
        try:
            from google import genai  # type: ignore  # noqa: F401

            return True
        except ImportError:
            return False

    def is_configured(self) -> bool:
        """Return True if either a mock/injected client or SDK + API key is ready."""
        if self._injected_client is not None:
            return True
        return bool(self.api_key and self.sdk_installed)

    def get_status(self) -> dict[str, Any]:
        """Return truthful integration status without fabricating live connectivity."""
        return {
            "sdk_installed": self.sdk_installed,
            "api_key_configured": bool(self.api_key),
            "model": self.model,
            "configured": self.is_configured(),
            "last_mode": self.last_mode,
            "last_error": self.last_error,
        }

    def _get_client(self) -> Any:
        if self._injected_client is not None:
            return self._injected_client
        if not self.api_key:
            raise RuntimeError("GEMINI_API_KEY is not configured")
        from google import genai  # type: ignore

        try:
            from google.genai import types  # type: ignore

            return genai.Client(
                api_key=self.api_key,
                http_options=types.HttpOptions(timeout=20000),
            )
        except Exception:
            return genai.Client(api_key=self.api_key)

    def _generate_text(self, system_instruction: str, user_input: str) -> str:
        """Invoke Gemini via `google-genai` Interactions API (or models fallback).

        Tries the configured model first and falls back to secondary supported models
        (e.g. `gemini-3.5-flash-lite`) if the primary model returns a model/tier error.
        """
        client = self._get_client()
        candidate_models = [self.model] + [
            m for m in DEFAULT_FALLBACK_MODELS if m != self.model
        ]
        last_exc: Exception | None = None

        for model_name in candidate_models:
            try:
                if hasattr(client, "interactions"):
                    interaction = client.interactions.create(
                        model=model_name,
                        system_instruction=system_instruction,
                        input=user_input,
                        store=False,
                    )
                    text = _extract_interaction_text(interaction)
                    if text:
                        self.model = model_name
                        return text
                    raise RuntimeError("Gemini interaction returned empty output_text")

                if hasattr(client, "models"):
                    try:
                        from google.genai import types  # type: ignore

                        config = types.GenerateContentConfig(
                            system_instruction=system_instruction
                        )
                        response = client.models.generate_content(
                            model=model_name,
                            contents=user_input,
                            config=config,
                        )
                    except ImportError:
                        response = client.models.generate_content(
                            model=model_name,
                            contents=f"{system_instruction}\n\n{user_input}",
                        )
                    text = getattr(response, "text", None)
                    if text:
                        self.model = model_name
                        return str(text).strip()
                    raise RuntimeError("Gemini generate_content returned empty text")

                raise RuntimeError("Unsupported Gemini client interface")
            except Exception as exc:
                last_exc = exc
                continue

        if last_exc is not None:
            raise last_exc
        raise RuntimeError("No Gemini candidate models succeeded")

    def verify_connection(self) -> dict[str, Any]:
        """Run a minimal live verification ping when configured; never fabricates success."""
        if not self.is_configured():
            self.last_mode = "deterministic_fallback"
            self.last_error = (
                "Gemini API unavailable (missing API key or google-genai package)."
            )
            return {"live_verified": False, **self.get_status()}
        try:
            reply = self._generate_text(
                "Reply with a single word: OK", "Ping verification"
            )
            self.last_mode = "gemini"
            self.last_error = None
            return {
                "live_verified": True,
                "reply_preview": reply[:50],
                **self.get_status(),
            }
        except Exception as exc:
            self.last_mode = "deterministic_fallback"
            self.last_error = str(exc)
            return {"live_verified": False, **self.get_status()}

    def interpret_ambiguous_enquiries(
        self, enquiries: list[dict[str, str]]
    ) -> dict[str, Any]:
        """Interpret ambiguous Valid enquiry messages without altering Junk/Duplicate labels."""
        if not enquiries:
            return {"mode": "deterministic_fallback", "interpretations": {}}

        if self.is_configured():
            try:
                system_prompt = load_prompt(
                    "ambiguous_lead_prompt.txt", self.prompts_dir
                )
                payload = json.dumps(enquiries, ensure_ascii=False, indent=2)
                raw = self._generate_text(system_prompt, payload)
                parsed = _extract_json_block(raw)
                sanitized: dict[str, dict[str, str]] = {}
                for item in enquiries:
                    lead_id = item["lead_id"]
                    entry = parsed.get(lead_id)
                    if isinstance(entry, dict) and entry.get("interest") in {
                        "Hot",
                        "Warm",
                        "Cold",
                    }:
                        sanitized[lead_id] = {
                            "interest": entry["interest"],
                            "interpretation": str(entry.get("interpretation", "")).strip(),
                        }
                if sanitized:
                    self.last_mode = "gemini"
                    self.last_error = None
                    return {"mode": "gemini", "interpretations": sanitized}
            except Exception as exc:
                self.last_mode = "deterministic_fallback"
                self.last_error = str(exc)

        # Deterministic fallback
        self.last_mode = "deterministic_fallback"
        if not self.last_error and not self.is_configured():
            self.last_error = (
                "Gemini API unavailable (missing API key or google-genai package); "
                "used deterministic classifier."
            )
        fallback = {}
        for item in enquiries:
            interest, reason = classify_interest(item.get("message", ""))
            fallback[item["lead_id"]] = {
                "interest": interest,
                "interpretation": reason,
            }
        return {"mode": "deterministic_fallback", "interpretations": fallback}

    def explain_campaign_recommendations(
        self,
        campaign_records: list[dict[str, Any]],
        rule_recommendations: list[dict[str, Any]],
    ) -> tuple[dict[str, str], str]:
        """Enhance rule-bounded campaign recommendations with Gemini explanations or fallback."""
        fallback_map = {
            rec["Campaign Name"]: rec["Reasoning"] for rec in rule_recommendations
        }
        if not self.is_configured():
            self.last_mode = "deterministic_fallback"
            self.last_error = (
                "Gemini API unavailable (missing API key or google-genai package); "
                "used deterministic rule reasoning."
            )
            return fallback_map, "deterministic_fallback"

        try:
            system_prompt = load_prompt(
                "campaign_analysis_prompt.txt", self.prompts_dir
            )
            payload = json.dumps(
                {
                    "campaign_metrics": campaign_records,
                    "rule_bounded_recommendations": [
                        {
                            "campaign": r["Campaign Name"],
                            "recommended_action": r["Recommended Action"],
                            "proposed_change": r["Proposed Bid/Target Change"],
                            "approval_required": r["Approval Required"],
                        }
                        for r in rule_recommendations
                    ],
                },
                ensure_ascii=False,
                indent=2,
            )
            raw = self._generate_text(system_prompt, payload)
            parsed = _extract_json_block(raw)
            merged: dict[str, str] = {}
            for camp, default_reason in fallback_map.items():
                entry = parsed.get(camp)
                if isinstance(entry, dict) and str(entry.get("reasoning", "")).strip():
                    merged[camp] = str(entry["reasoning"]).strip()
                else:
                    merged[camp] = default_reason
            self.last_mode = "gemini"
            self.last_error = None
            return merged, "gemini"
        except Exception as exc:
            self.last_mode = "deterministic_fallback"
            self.last_error = str(exc)
            return fallback_map, "deterministic_fallback"

    def generate_whatsapp_message(
        self, summary_payload: dict[str, Any], fallback_message: str
    ) -> tuple[str, str]:
        """Generate a <=6-line WhatsApp update using Gemini or deterministic fallback."""
        if not self.is_configured():
            self.last_mode = "deterministic_fallback"
            self.last_error = (
                "Gemini API unavailable (missing API key or google-genai package); "
                "used deterministic WhatsApp template."
            )
            return fallback_message, "deterministic_fallback"

        try:
            system_prompt = load_prompt("whatsapp_update_prompt.txt", self.prompts_dir)
            raw = self._generate_text(
                system_prompt,
                json.dumps(summary_payload, ensure_ascii=False, indent=2),
            )
            lines = [ln.strip() for ln in raw.splitlines() if ln.strip()]
            if not lines or len(lines) > WHATSAPP_MAX_LINES:
                raise ValueError(
                    f"Gemini WhatsApp output violated 1..{WHATSAPP_MAX_LINES} line limit (got {len(lines)})"
                )
            self.last_mode = "gemini"
            self.last_error = None
            return "\n".join(lines), "gemini"
        except Exception as exc:
            self.last_mode = "deterministic_fallback"
            self.last_error = str(exc)
            return fallback_message, "deterministic_fallback"
