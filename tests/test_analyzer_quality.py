from datetime import datetime, timedelta, timezone

from kryl.analyzer import Analyzer, score_relevance, score_source_quality
from kryl.config import AppConfig, CategoryConfig, SettingsConfig
from kryl.models import RawItem


def _config(min_confidence: float = 0.55) -> AppConfig:
    return AppConfig(
        settings=SettingsConfig(min_confidence=min_confidence, posts_per_platform=5),
        categories=[
            CategoryConfig(
                name="SaaS & Product Strategy",
                keywords=["B2B SaaS", "SaaS pricing", "PLG", "retention"],
                hashtags=["SaaS"],
            )
        ],
    )


def _item(title: str, *, platform: str = "x", engagement: int = 1000) -> RawItem:
    return RawItem(
        title=title,
        url=f"https://example.com/{abs(hash(title))}",
        content=title,
        platform=platform,
        published_at=datetime.now(timezone.utc) - timedelta(hours=1),
        category="SaaS & Product Strategy",
        engagement=engagement,
    )


def _ai_config() -> AppConfig:
    return AppConfig(
        settings=SettingsConfig(posts_per_platform=5, target_brief_items=20),
        categories=[
            CategoryConfig(
                name="AI Hacks & Tooling",
                keywords=["AI agents", "Claude Code", "AI coding workflow"],
                hashtags=["AITools"],
            )
        ],
    )


def test_relevant_multi_word_match_is_included():
    analyzer = Analyzer(_config())
    item = _item("B2B SaaS pricing benchmarks are changing for product-led growth")

    signals, hype_traps, hype_topics = analyzer.analyze([item], recent_titles=[])

    assert len(signals) == 1
    assert not hype_traps
    assert not hype_topics
    assert signals[0].quality_label in {"HIGH SIGNAL", "WATCH"}
    assert signals[0].relevance_score >= 0.5


def test_broad_single_word_accidental_match_is_rejected():
    analyzer = Analyzer(_config())
    item = _item("Supreme Court rules on document retention policy")

    signals, hype_traps, hype_topics = analyzer.analyze([item], recent_titles=[])

    assert signals == []
    assert hype_traps == []
    assert hype_topics == []


def test_high_hype_item_receives_hype_risk_label():
    analyzer = Analyzer(_config())
    item = _item("Terrifying B2B SaaS game changer is going viral")

    signals, hype_traps, hype_topics = analyzer.analyze([item], recent_titles=[])

    assert signals == []
    assert len(hype_traps) == 1
    assert hype_traps[0].quality_label == "HYPE RADAR"
    assert len(hype_topics) == 1


def test_web_source_quality_is_higher_than_social_source_quality():
    web = _item("B2B SaaS pricing benchmark released", platform="web", engagement=0)
    social = _item("B2B SaaS pricing benchmark released", platform="x")

    assert score_source_quality(web) > score_source_quality(social)


def test_combined_confidence_respects_min_confidence():
    analyzer = Analyzer(_config(min_confidence=0.9))
    item = _item("B2B SaaS pricing benchmarks are changing for product-led growth")

    signals, hype_traps, hype_topics = analyzer.analyze([item], recent_titles=[])

    assert signals == []
    assert hype_traps == []
    assert hype_topics == []


def test_score_relevance_prefers_phrase_over_single_word():
    category = _config().categories[0]
    phrase_score, _ = score_relevance(_item("B2B SaaS pricing benchmark"), category)
    single_score, _ = score_relevance(_item("Generic retention policy update"), category)

    assert phrase_score > single_score


def test_engagement_breakdown_renders_as_social_proof_label():
    analyzer = Analyzer(_ai_config())
    item = RawItem(
        title="Claude Code AI coding workflow benchmark released",
        url="https://example.com/claude-code-workflow",
        content="Concrete Claude Code workflow for agentic refactors with benchmark results.",
        platform="x",
        published_at=datetime.now(timezone.utc) - timedelta(hours=1),
        category="AI Hacks & Tooling",
        engagement=13240,
        engagement_breakdown={"likes": 12000, "reposts": 900, "replies": 340},
    )

    signals, hype_traps, hype_topics = analyzer.analyze([item], recent_titles=[])

    assert len(signals) == 1
    assert not hype_traps
    assert not hype_topics
    assert signals[0].engagement_label == "12K likes · 900 reposts · 340 replies"
    assert "Claude" in signals[0].tags
    assert signals[0].section in {"top", "moves"}


def test_hype_radar_groups_examples_under_topic():
    analyzer = Analyzer(_ai_config())
    items = [
        RawItem(
            title=f"Terrifying AI agents replacing junior developers game changer {index}",
            url=f"https://example.com/hype-{index}",
            content="AI agents replacing junior developers is insane and everyone must panic.",
            platform="linkedin" if index % 2 else "x",
            published_at=datetime.now(timezone.utc) - timedelta(hours=2),
            category="AI Hacks & Tooling",
            engagement=1000 + index,
            engagement_breakdown={"reactions": 900 + index, "comments": 100},
        )
        for index in range(3)
    ]

    signals, hype_traps, hype_topics = analyzer.analyze(items, recent_titles=[])

    assert signals == []
    assert len(hype_traps) == 3
    assert len(hype_topics) == 1
    assert hype_topics[0].status in {"Overhyped", "Still Pulling Attention", "Turning Into Signal"}
    assert len(hype_topics[0].representative_posts) == 3
    assert "Creator angle" not in hype_topics[0].creator_angle
