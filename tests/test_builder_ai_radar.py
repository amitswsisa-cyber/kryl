from datetime import datetime, timedelta, timezone

from kryl.analyzer import Analyzer
from kryl.config import AppConfig, CategoryConfig, ExpertSourceConfig, SettingsConfig, SourceConfig
from kryl.models import RawItem
from kryl.renderer import BriefRenderer


def _config() -> AppConfig:
    return AppConfig(
        settings=SettingsConfig(target_brief_items=2, appendix_items_per_section=3, posts_per_platform=5),
        categories=[
            CategoryConfig(
                name="Agentic Coding",
                keywords=["Claude Code", "Codex CLI", "MCP server", "coding agent"],
                hashtags=["ClaudeCode"],
            )
        ],
        sources=SourceConfig(
            expert_watchlist=[ExpertSourceConfig(name="Andrej Karpathy", x_handle="karpathy", authority=0.95)],
            github_queries=["Claude Code AI agent"],
            hackernews_queries=["Claude Code"],
        ),
    )


def _item(title: str, *, author: str | None = None, engagement: int = 120, platform: str = "x") -> RawItem:
    return RawItem(
        title=title,
        url=f"https://example.com/{abs(hash(title))}",
        content=title,
        platform=platform,
        published_at=datetime.now(timezone.utc) - timedelta(hours=2),
        author=author,
        category="Agentic Coding",
        engagement=engagement,
        source_type="expert" if author == "karpathy" else "social",
    )


def test_expert_watchlist_boosts_builder_radar_signal():
    analyzer = Analyzer(_config())
    expert = _item("Claude Code coding agent workflow with MCP server demo", author="karpathy", engagement=40)
    generic = _item("Claude Code coding agent workflow with MCP server demo but generic", engagement=600)

    signals, _, _ = analyzer.analyze([expert, generic], recent_titles=[])

    assert signals
    assert signals[0].author == "karpathy"
    assert signals[0].source_type == "expert"
    assert signals[0].author_authority >= 0.9


def test_top_items_are_capped_and_overflow_goes_to_appendix():
    analyzer = Analyzer(_config())
    items = [_item(f"Claude Code coding agent workflow MCP server demo {index}", engagement=400 - index) for index in range(5)]

    signals, _, _ = analyzer.analyze(items, recent_titles=[])

    assert len(signals) == 2
    assert analyzer.latest_appendix
    assert sum(len(items) for items in analyzer.latest_appendix.values()) > 0


def test_renderer_outputs_builder_radar_and_appendix():
    config = _config()
    analyzer = Analyzer(config)
    signals, hype_traps, hype_topics = analyzer.analyze(
        [_item("Claude Code coding agent workflow MCP server demo", author="karpathy", engagement=200)],
        recent_titles=[],
    )

    html = BriefRenderer(config).render(signals, hype_traps, hype_topics, analyzer.latest_appendix)

    assert "AI Advantage Brief" in html
    assert "Signals Worth Acting On" in html or "Moves Worth Stealing" in html or "Expert Signals" in html
    if analyzer.latest_appendix:
        assert "Appendix" in html
    assert "Coding-agent workflow" in html
