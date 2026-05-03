from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass(frozen=True)
class SourceLink:
    title: str
    url: str


@dataclass(frozen=True)
class RawItem:
    title: str
    url: str
    content: str
    platform: str
    published_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    author: str | None = None
    category: str | None = None
    engagement: int = 0
    engagement_breakdown: dict[str, int] = field(default_factory=dict)
    source_type: str = "social"
    author_authority: float = 0.0
    pattern_id: str = ""
    capability_label: str = ""

    @property
    def hours_since_posted(self) -> float:
        now = datetime.now(timezone.utc)
        published = self.published_at if self.published_at.tzinfo else self.published_at.replace(tzinfo=timezone.utc)
        delta = (now - published).total_seconds() / 3600
        return max(delta, 0.5)

    @property
    def engagement_velocity(self) -> float:
        return self.engagement / self.hours_since_posted


@dataclass(frozen=True)
class SignalItem:
    title: str
    summary: str
    what_changed: str
    action_angle: str
    platform: str
    category: str
    confidence: float
    hype_score: float
    sources: list[SourceLink]
    reader_takeaway: str = ""
    operator_action: str = ""
    trend_status: str = "recurring"
    hype_warning: str = ""
    why_read: str = ""
    engagement: int = 0
    engagement_velocity: float = 0.0
    author: str | None = None
    quality_label: str = "WATCH"
    relevance_score: float = 0.0
    source_quality: float = 0.0
    inclusion_reason: str = ""
    section: str = "top"
    tags: list[str] = field(default_factory=list)
    engagement_breakdown: dict[str, int] = field(default_factory=dict)
    engagement_label: str = ""
    source_type: str = "social"
    author_authority: float = 0.0
    velocity_score: float = 0.0
    novelty_score: float = 0.0
    pattern_id: str = ""
    capability_label: str = ""
    builder_action: str = "Read"
    trend_stage: str = "recurring"
    corroboration_score: float = 0.0
    radar_score: float = 0.0
    has_concrete_demo: bool = False
    cross_platform: bool = False


@dataclass(frozen=True)
class HypeTopic:
    title: str
    status: str
    days_active: int
    why_hype: str
    creator_angle: str
    representative_posts: list[SignalItem]


@dataclass(frozen=True)
class BriefOutput:
    signals: list[SignalItem]
    hype_traps: list[SignalItem]
    html: str
    html_path: str
    hype_topics: list[HypeTopic] = field(default_factory=list)
    appendix: dict[str, list[SignalItem]] = field(default_factory=dict)
