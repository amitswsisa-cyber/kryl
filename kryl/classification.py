from __future__ import annotations

import json
import os
import random
import time
from collections.abc import Callable
from typing import Any

from pydantic import BaseModel

from kryl.config import SettingsConfig
from kryl.models import RawItem


VALID_TREND_STATUSES = {"breaking", "building", "peaking", "fading", "recurring"}


class LLMClassification(BaseModel):
    is_relevant: bool
    relevance_score: float
    hype_score: float
    novelty_score: float = 0.5
    has_concrete_demo: bool = False
    action_angle: str = ""
    reader_takeaway: str = ""
    operator_action: str = ""
    trend_status: str = "recurring"
    hype_warning: str = ""
    why_read: str = ""
    relevance_reason: str
    fallback_used: bool = False


class Classifier:
    def __init__(
        self,
        settings: SettingsConfig | None = None,
        client: Any | None = None,
        sleep: Callable[[float], None] = time.sleep,
        jitter: Callable[[], float] = random.random,
    ) -> None:
        self.settings = settings or SettingsConfig()
        self.model = self.settings.gemini_model
        self.batch_size = max(1, self.settings.classifier_batch_size)
        self.max_retries = max(1, self.settings.classifier_max_retries)
        self.batch_pause_seconds = max(0.0, self.settings.classifier_batch_pause_seconds)
        self.sleep = sleep
        self.jitter = jitter
        self.client = client if client is not None else self._create_client()

    def classify(self, items: list[RawItem]) -> dict[str, LLMClassification]:
        """Return one classification per input item, even when Gemini is flaky."""
        if not items:
            return {}
        if not self.client:
            return {item.url: self._fallback(item, "Gemini client unavailable.") for item in items}

        results: dict[str, LLMClassification] = {}
        print(f"[Classifier] Evaluating {len(items)} unique items with Gemini ({self.model})...")

        for i in range(0, len(items), self.batch_size):
            batch = items[i : i + self.batch_size]
            results.update(self._classify_batch_resilient(batch))
            if self.batch_pause_seconds:
                self.sleep(self.batch_pause_seconds)

        return results

    def _create_client(self) -> Any | None:
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            return None
        try:
            from google import genai
        except ImportError:
            print("[Classifier] google-genai is not installed; using heuristic fallback.")
            return None
        return genai.Client(api_key=api_key)

    def _classify_batch_resilient(self, batch: list[RawItem]) -> dict[str, LLMClassification]:
        last_error = "Unknown Gemini failure."
        for attempt in range(self.max_retries):
            try:
                return self._request_batch(batch)
            except Exception as exc:
                last_error = str(exc)
                retryable = _is_retryable_error(exc)
                if not retryable and attempt >= 1:
                    break
                wait_time = self._backoff_seconds(attempt)
                print(
                    f"[Classifier] Batch of {len(batch)} failed: {last_error}. "
                    f"Retrying in {wait_time:.1f}s ({attempt + 1}/{self.max_retries})..."
                )
                self.sleep(wait_time)

        if len(batch) > 1:
            midpoint = len(batch) // 2
            print(f"[Classifier] Shrinking failed batch of {len(batch)} into smaller retries.")
            left = self._classify_batch_resilient(batch[:midpoint])
            right = self._classify_batch_resilient(batch[midpoint:])
            return {**left, **right}

        item = batch[0]
        return {item.url: self._fallback(item, f"API Failure: {last_error}")}

    def _request_batch(self, batch: list[RawItem]) -> dict[str, LLMClassification]:
        response = self.client.models.generate_content(
            model=self.model,
            contents=self._build_prompt(batch),
            config={
                "response_mime_type": "application/json",
                "temperature": 0.1,
            },
        )
        parsed = json.loads(response.text)
        if not isinstance(parsed, list):
            raise ValueError("Gemini returned JSON, but not an array.")
        if len(parsed) != len(batch):
            raise ValueError(f"Gemini returned {len(parsed)} results for {len(batch)} inputs.")

        results: dict[str, LLMClassification] = {}
        for item, raw in zip(batch, parsed, strict=True):
            if not isinstance(raw, dict):
                raise ValueError("Gemini returned a non-object classification.")
            results[item.url] = self._normalize_result(raw)
        return results

    def _normalize_result(self, raw: dict[str, Any]) -> LLMClassification:
        trend_status = str(raw.get("trend_status") or "recurring").lower().strip()
        if trend_status not in VALID_TREND_STATUSES:
            trend_status = "recurring"
        hype_score = _clamp_float(raw.get("hype_score"), 0.5)
        novelty_score = _clamp_float(raw.get("novelty_score"), 0.5)
        has_concrete_demo = bool(raw.get("has_concrete_demo", False))
        reader_takeaway = _clean_text(raw.get("reader_takeaway") or raw.get("action_angle"))
        operator_action = _clean_text(raw.get("operator_action") or raw.get("action_angle"))
        why_read = _clean_text(raw.get("why_read"))
        relevance_reason = _clean_text(raw.get("relevance_reason"))
        if not reader_takeaway:
            reader_takeaway = "Skim this for a concrete AI-tool update or workflow signal."
        if not operator_action:
            operator_action = "Review whether this changes your AI tooling roadmap."
        if not why_read:
            why_read = reader_takeaway
        if not relevance_reason:
            relevance_reason = "Gemini marked it as relevant to AI operators."

        return LLMClassification(
            is_relevant=bool(raw.get("is_relevant", True)),
            relevance_score=_clamp_float(raw.get("relevance_score"), 0.5),
            hype_score=hype_score,
            novelty_score=novelty_score,
            has_concrete_demo=has_concrete_demo,
            action_angle=operator_action or reader_takeaway,
            reader_takeaway=reader_takeaway,
            operator_action=operator_action,
            trend_status=trend_status,
            hype_warning=_clean_text(raw.get("hype_warning")) if hype_score > 0.55 else "",
            why_read=why_read,
            relevance_reason=relevance_reason,
        )

    def _fallback(self, item: RawItem, reason: str) -> LLMClassification:
        text = f"{item.title} {item.content}".lower()
        concrete_terms = (
            "launch",
            "released",
            "benchmark",
            "pricing",
            "open source",
            "agent",
            "workflow",
            "tool",
            "api",
            "model",
            "changelog",
        )
        relevance = 0.62 if any(term in text for term in concrete_terms) else 0.5
        hype = 0.68 if any(term in text for term in ("game changer", "insane", "terrifying")) else 0.5
        return LLMClassification(
            is_relevant=True,
            relevance_score=relevance,
            hype_score=hype,
            action_angle="Open the source before acting on this signal.",
            reader_takeaway="Review manually; Gemini did not return a complete classification.",
            operator_action="Open the source before acting on this signal.",
            trend_status="recurring",
            hype_warning="Classification fallback used; treat the framing cautiously." if hype > 0.55 else "",
            why_read="Fallback item kept so the batch stays complete.",
            relevance_reason=reason,
            novelty_score=0.5,
            has_concrete_demo=any(term in text for term in ("demo", "github", "repo", "code", "benchmark")),
            fallback_used=True,
        )

    def _build_prompt(self, items: list[RawItem]) -> str:
        prompt = (
            "You are KRYL, a strict AI advantage analyst for ambitious builders, operators, and creators "
            "who use Claude Code, Codex, Cursor, Gemini, n8n, MCP, and AI agents daily.\n"
            "Judge every post by: does it help someone DO something more powerful with AI today?\n\n"
            "PRIORITIZE:\n"
            "- New tool capabilities, demos with working code, agent workflows you can reproduce\n"
            "- Model releases/benchmarks with concrete implications (Claude 4, GPT-5, DeepSeek, Qwen)\n"
            "- Agentic coding: Claude Code, Codex CLI, Cursor, MCP servers, subagents, evals\n"
            "- AI automation: n8n, Make, Trigger.dev, Browserbase, multi-agent patterns\n"
            "- Early signals: a 300-like post from a credible builder often matters more than a 10k-like take\n"
            "- Posts showing 'I built X with agents' or 'Claude Code replaced my Y workflow'\n\n"
            "DEMOTE:\n"
            "- Recycled takes on topics already covered by mainstream tech press\n"
            "- Generic AI motivation posts with no new angle or working example\n"
            "- Unsupported predictions, outrage bait, engagement farming\n"
            "- Posts about AI in general without a specific tool, workflow, or benchmark\n\n"
            "For operator_action: suggest a SPECIFIC experiment the reader can try THIS WEEK "
            "(e.g. 'Try this Claude Code hook pattern in your repo today' or "
            "'Set up this n8n agent workflow — template is in the thread'). "
            "Never write vague advice like 'review your roadmap'.\n\n"
            "For each item return one JSON object in the exact same order with:\n"
            "is_relevant boolean; relevance_score 0.0-1.0; hype_score 0.0-1.0; "
            "novelty_score 0.0-1.0 (1.0=genuinely new tool/behavior/demo never seen before, "
            "0.0=mainstream recycled take already covered everywhere); "
            "has_concrete_demo boolean (true only if post shows working code, real workflow, or reproducible result); "
            "reader_takeaway max 22 words; operator_action max 25 words (specific experiment, not vague advice); "
            "trend_status one of breaking/building/peaking/fading/recurring; "
            "hype_warning max 18 words or empty string; why_read max 18 words; "
            "relevance_reason max 18 words.\n"
            "Return only a JSON array. No markdown.\n\n"
            "ITEMS TO ANALYZE:\n"
        )
        for idx, item in enumerate(items):
            content = (item.content or item.title or "")[:1200]
            prompt += (
                f"--- ITEM {idx} ---\n"
                f"Category: {item.category or 'Uncategorized'}\n"
                f"Platform: {item.platform}\n"
                f"Author: {item.author or 'unknown'}\n"
                f"Engagement: {item.engagement} ({item.engagement_breakdown})\n"
                f"Title: {item.title}\n"
                f"Content: {content}\n\n"
            )
        return prompt

    def _backoff_seconds(self, attempt: int) -> float:
        return min(60.0, (2.0**attempt) + self.jitter())


def _is_retryable_error(exc: Exception) -> bool:
    text = str(exc).lower()
    return any(token in text for token in ("429", "resource_exhausted", "rate", "quota", "json", "returned"))


def _clamp_float(value: Any, default: float) -> float:
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        parsed = default
    return max(0.0, min(1.0, parsed))


def _clean_text(value: Any) -> str:
    return " ".join(str(value or "").split())
