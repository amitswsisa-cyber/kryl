from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import BaseModel, Field


class CategoryConfig(BaseModel):
    name: str
    keywords: list[str] = Field(default_factory=list)
    hashtags: list[str] = Field(default_factory=list)
    blogs: list[str] = Field(default_factory=list)
    interests: list[str] = Field(default_factory=list)
    min_engagement_x: int | None = None
    min_engagement_linkedin: int | None = None


class ExpertSourceConfig(BaseModel):
    name: str
    x_handle: str | None = None
    linkedin_url: str | None = None
    authority: float = 0.82


class SourceConfig(BaseModel):
    expert_watchlist: list[ExpertSourceConfig] = Field(default_factory=list)
    x_handles: list[str] = Field(default_factory=list)
    linkedin_urls: list[str] = Field(default_factory=list)
    rss_feeds: list[str] = Field(default_factory=list)
    web_pages: list[str] = Field(default_factory=list)
    github_queries: list[str] = Field(default_factory=list)
    hackernews_queries: list[str] = Field(default_factory=list)
    reddit_subreddits: list[str] = Field(default_factory=list)
    youtube_channels: list[str] = Field(default_factory=list)
    official_docs: list[str] = Field(default_factory=list)
    product_hunt_queries: list[str] = Field(default_factory=list)
    hn_enabled: bool = False


class SettingsConfig(BaseModel):
    memory_db_path: str = "kryl_memory.sqlite"
    rolling_days: int = 7
    max_signal_items: int = 10
    min_confidence: float = 0.55
    timezone: str = "Asia/Jerusalem"
    time_window_hours: int = 48
    preferred_time_window_hours: int = 24
    active_platforms: list[str] = Field(default_factory=lambda: ["x", "linkedin"])
    posts_per_platform: int = 5
    target_brief_items: int = 10
    appendix_items_per_section: int = 6
    hype_radar_days: int = 14
    hype_radar_topics: int = 3
    hype_radar_examples_per_topic: int = 4
    default_min_engagement_x: int = 100
    default_min_engagement_linkedin: int = 25
    max_posts_per_category_x: int = 30
    max_posts_per_category_linkedin: int = 20
    gemini_model: str = "gemini-2.5-flash"
    classifier_batch_size: int = 10
    classifier_max_retries: int = 4
    classifier_batch_pause_seconds: float = 1.0
    dev_mode: bool = False


class EmailConfig(BaseModel):
    from_address: str = "KRYL <briefs@example.com>"
    recipients: list[str] = Field(default_factory=list)
    subject_template: str = "KRYL AI Brief - {timestamp}"


class AppConfig(BaseModel):
    settings: SettingsConfig = Field(default_factory=SettingsConfig)
    email: EmailConfig = Field(default_factory=EmailConfig)
    categories: list[CategoryConfig] = Field(default_factory=list)
    sources: SourceConfig = Field(default_factory=SourceConfig)

    @property
    def all_rss_feeds(self) -> list[str]:
        feeds = list(self.sources.rss_feeds)
        for category in self.categories:
            feeds.extend(category.blogs)
        return sorted(set(feeds))


def load_config(path: Path) -> AppConfig:
    with path.open("r", encoding="utf-8") as handle:
        payload = yaml.safe_load(handle) or {}
    return AppConfig.model_validate(payload)


def create_default_config_interactively(path: Path) -> None:
    categories = input("Categories to track, comma separated: ").strip()
    recipient = input("Brief recipient email: ").strip()
    category_names = [item.strip() for item in categories.split(",") if item.strip()]
    payload = {
        "settings": SettingsConfig().model_dump(),
        "email": {"from_address": "KRYL <briefs@example.com>", "recipients": [recipient] if recipient else []},
        "categories": [{"name": name, "keywords": [name], "hashtags": [], "blogs": []} for name in category_names],
        "sources": SourceConfig().model_dump(),
    }
    with path.open("w", encoding="utf-8") as handle:
        yaml.safe_dump(payload, handle, sort_keys=False)
