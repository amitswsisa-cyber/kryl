from __future__ import annotations

from collections import Counter

from .models import RawItem

HYPE_TERMS = {
    "terrifying",
    "out of control",
    "insane",
    "game changer",
    "revolutionary",
    "mind blowing",
    "you won't believe",
    "kills",
    "dead",
}

EVIDENCE_TERMS = {
    "benchmark",
    "study",
    "paper",
    "released",
    "changelog",
    "measured",
    "dataset",
    "case study",
    "%",
}


def score_hype(item: RawItem, corroboration_count: int = 1) -> float:
    text = f"{item.title} {item.content}".lower()
    hype_hits = sum(1 for term in HYPE_TERMS if term in text)
    evidence_hits = sum(1 for term in EVIDENCE_TERMS if term in text)
    score = 0.25 + (0.16 * hype_hits) - (0.08 * evidence_hits)
    if corroboration_count <= 1:
        score += 0.18
    if item.platform in {"x", "linkedin"} and item.engagement > 500:
        score += 0.08
    return max(0.0, min(1.0, score))


def corroboration_counts(items: list[RawItem]) -> dict[str, int]:
    tokens: list[str] = []
    for item in items:
        words = [word.strip(".,:;!?()[]").lower() for word in item.title.split()]
        tokens.extend(word for word in words if len(word) > 4)
    counts = Counter(tokens)
    result: dict[str, int] = {}
    for item in items:
        words = [word.strip(".,:;!?()[]").lower() for word in item.title.split()]
        result[item.url] = max([counts.get(word, 1) for word in words if len(word) > 4] or [1])
    return result

