from __future__ import annotations

from dataclasses import dataclass, field

from .llm_client import GeminiClient
from .prompts import DISCOVERY_PROMPT


@dataclass(frozen=True)
class DiscoveryResult:
    voices: list[str] = field(default_factory=list)
    hashtags: list[str] = field(default_factory=list)
    blogs: list[str] = field(default_factory=list)


class ExpertDiscovery:
    def __init__(self, llm: GeminiClient | None = None) -> None:
        self.llm = llm or GeminiClient()

    def seed_category(self, category: str) -> DiscoveryResult:
        if not self.llm.available:
            return DiscoveryResult(hashtags=[category.replace(" ", "")])
        response = self.llm.generate_json(DISCOVERY_PROMPT, {"category": category})
        return DiscoveryResult(
            voices=list(response.get("voices", [])),
            hashtags=list(response.get("hashtags", [])),
            blogs=list(response.get("blogs", [])),
        )
