from __future__ import annotations

import re
from collections import Counter, defaultdict

from .config import AppConfig, CategoryConfig
from .hype_detector import corroboration_counts, score_hype
from .models import HypeTopic, RawItem, SignalItem, SourceLink


def _source_authority(item: RawItem, config: AppConfig) -> float:
    if item.author_authority:
        return max(0.0, min(1.0, item.author_authority))
    author = (item.author or "").lower().lstrip("@")
    for expert in config.sources.expert_watchlist:
        if expert.x_handle and author == expert.x_handle.lower().lstrip("@"):
            return max(0.0, min(1.0, expert.authority))
    return score_source_quality(item)



class Analyzer:
    """Quality-filtered ranking for the daily brief."""

    def __init__(self, config: AppConfig) -> None:
        self.config = config
        self.latest_appendix: dict[str, list[SignalItem]] = {}

    def analyze(
        self, items: list[RawItem], recent_titles: list[str], classifications: dict | None = None
    ) -> tuple[list[SignalItem], list[SignalItem], list[HypeTopic]]:
        if not items:
            self.latest_appendix = {}
            return [], [], []
        classifications = classifications or {}

        recent_lower = {title.lower() for title in recent_titles}
        counts = corroboration_counts(items)
        categories_by_name = {category.name: category for category in self.config.categories}

        grouped: dict[tuple[str, str], list[SignalItem]] = defaultdict(list)
        cross_platform_topics = _cross_platform_topics(items)

        for item in items:
            if item.title.lower() in recent_lower:
                continue

            category_name = item.category or "Uncategorized"
            category = categories_by_name.get(category_name)
            cls_data = classifications.get(item.url)
            if cls_data:
                relevance_score = cls_data.relevance_score
                relevance_reason = cls_data.relevance_reason
                hype_score = cls_data.hype_score
                novelty_score = getattr(cls_data, "novelty_score", 0.5)
                has_concrete_demo = getattr(cls_data, "has_concrete_demo", False)
                action_angle = cls_data.action_angle
                reader_takeaway = getattr(cls_data, "reader_takeaway", action_angle)
                operator_action = getattr(cls_data, "operator_action", action_angle)
                trend_status = getattr(cls_data, "trend_status", "recurring")
                hype_warning = getattr(cls_data, "hype_warning", "")
                why_read = getattr(cls_data, "why_read", reader_takeaway)
                if not cls_data.is_relevant:
                    continue
            else:
                relevance_score, relevance_reason = score_relevance(item, category)
                if category is None and self.config.categories:
                    relevance_score, relevance_reason, category_name = _best_category_match(item, self.config.categories)
                hype_score = score_hype(item, counts.get(item.url, 1))
                novelty_score = 0.5
                has_concrete_demo = False
                action_angle = _action_angle_blurb(item)
                reader_takeaway = _reader_takeaway_blurb(item)
                operator_action = action_angle
                trend_status = _trend_status(item)
                hype_warning = _hype_warning_blurb(item, hype_score)
                why_read = _why_read_blurb(item)

            if relevance_score < _relevance_floor(item.platform):
                continue

            source_quality = score_source_quality(item)
            velocity_score = _confidence_from_velocity(item.engagement_velocity, item.platform)
            operator_value = score_operator_value(item)
            topic_key = _topic_key_for_raw(item)
            is_cross_platform = cross_platform_topics.get(topic_key, 0) >= 2
            author_authority = _source_authority(item, self.config)
            corroboration_score = _corroboration_score(counts.get(item.url, 1), cross_platform_topics.get(topic_key, 1))
            effective_source_quality = max(source_quality, author_authority)
            confidence = _combined_confidence(
                relevance_score=relevance_score,
                velocity_score=velocity_score,
                source_quality=effective_source_quality,
                operator_value=operator_value,
                hype_score=hype_score,
            )
            radar_score = _radar_score(
                relevance_score=relevance_score,
                novelty_score=novelty_score,
                velocity_score=velocity_score,
                source_authority=effective_source_quality,
                corroboration_score=corroboration_score,
                builder_usefulness=operator_value,
                hype_score=hype_score,
            )
            confidence = max(confidence, min(1.0, radar_score))

            # Expert author boost
            known_handles = {h.lower().lstrip("@") for h in self.config.sources.x_handles}
            known_handles.update(
                expert.x_handle.lower().lstrip("@")
                for expert in self.config.sources.expert_watchlist
                if expert.x_handle
            )
            if item.author and item.author.lower().lstrip("@") in known_handles:
                confidence = min(1.0, confidence + 0.18)
                radar_score = min(1.0, radar_score + 0.20)

            # Novelty boost: genuinely new content scores higher; recycled mainstream content penalised
            confidence = min(1.0, confidence + (novelty_score - 0.5) * 0.12)

            # Concrete demo boost: working code / real workflow = strong signal
            if has_concrete_demo:
                confidence = min(1.0, confidence + 0.10)

            if is_cross_platform:
                confidence = min(1.0, confidence + 0.08)
                radar_score = min(1.0, radar_score + 0.06)

            # Enforce confidence floor
            min_conf = max(self.config.settings.min_confidence, 0.60)
            keep_as_hype_trap = hype_score >= 0.65 and relevance_score >= 0.5
            if confidence < min_conf and not keep_as_hype_trap:
                continue

            signal = SignalItem(
                title=item.title,
                summary=_clip(item.content, 280),
                what_changed=_what_changed_blurb(item, relevance_reason),
                action_angle=action_angle,
                platform=item.platform,
                category=category_name,
                confidence=confidence,
                hype_score=hype_score,
                sources=[SourceLink(title=item.title[:120], url=item.url)],
                reader_takeaway=reader_takeaway,
                operator_action=operator_action,
                trend_status=trend_status,
                hype_warning=hype_warning if hype_score > 0.55 else "",
                why_read=why_read,
                engagement=item.engagement,
                engagement_velocity=item.engagement_velocity,
                author=item.author,
                quality_label=quality_label_for(confidence, hype_score),
                relevance_score=relevance_score,
                source_quality=source_quality,
                inclusion_reason=_inclusion_reason(item, relevance_reason, confidence, source_quality, hype_score),
                section=_section_for(item, confidence, hype_score, source_quality, reader_takeaway, action_angle),
                tags=_tags_for(item, category_name),
                engagement_breakdown=item.engagement_breakdown,
                engagement_label=format_engagement(item),
                source_type=item.source_type,
                author_authority=author_authority,
                velocity_score=velocity_score,
                novelty_score=novelty_score,
                pattern_id=topic_key,
                capability_label=_capability_label(item),
                builder_action=_builder_action(item, hype_score, operator_value),
                trend_stage=_trend_stage(item, trend_status, cross_platform_topics.get(topic_key, 1)),
                corroboration_score=corroboration_score,
                radar_score=radar_score,
                has_concrete_demo=has_concrete_demo,
                cross_platform=is_cross_platform,
            )
            grouped[(signal.category, signal.platform)].append(signal)

        signals: list[SignalItem] = []
        hype_traps: list[SignalItem] = []
        per_platform = self.config.settings.posts_per_platform
        hype_threshold = 0.65

        for (_category, _platform), bucket in grouped.items():
            bucket.sort(key=lambda s: (s.radar_score, s.confidence, s.engagement_velocity), reverse=True)
            top = bucket[:per_platform]
            for signal in top:
                if signal.hype_score >= hype_threshold:
                    hype_traps.append(signal)
                else:
                    signals.append(signal)

        signals, self.latest_appendix = _shape_radar_sections(
            signals,
            hype_traps,
            self.config.settings.target_brief_items,
            self.config.settings.appendix_items_per_section,
        )
        hype_traps.sort(key=lambda s: (s.radar_score, s.confidence, s.engagement_velocity), reverse=True)
        hype_topics = build_hype_topics(
            hype_traps,
            max_topics=self.config.settings.hype_radar_topics,
            examples_per_topic=self.config.settings.hype_radar_examples_per_topic,
            days_active=min(14, max(1, self.config.settings.hype_radar_days)),
        )
        return signals, hype_traps, hype_topics


def score_relevance(item: RawItem, category: CategoryConfig | None) -> tuple[float, str]:
    if category is None:
        return (0.0, "no category metadata")

    raw_text = f"{item.title} {item.content}"
    text = _normalize(raw_text)
    token_set = set(text.split())
    raw_lower = raw_text.lower()
    score = 0.0
    reasons: list[str] = []

    category_tokens = _informative_tokens(category.name)
    if len(category_tokens) >= 2:
        overlap = sum(1 for token in category_tokens if token in token_set)
        if overlap >= 2:
            score += 0.35
            reasons.append(f"matches category '{category.name}'")

    for keyword in category.keywords:
        term_score = _score_term_match(keyword, text, token_set, raw_lower)
        if term_score:
            score += term_score
            reasons.append(f"matches keyword '{keyword}'")

    for hashtag in category.hashtags:
        tag = hashtag.strip().lstrip("#")
        if not tag:
            continue
        tag_lower = tag.lower()
        if f"#{tag_lower}" in raw_lower:
            score += 0.34
            reasons.append(f"uses #{tag}")
        elif tag_lower in token_set:
            score += 0.18
            reasons.append(f"mentions {tag}")

    return min(score, 1.0), "; ".join(reasons[:2]) or "weak category match"


def _best_category_match(item: RawItem, categories: list[CategoryConfig]) -> tuple[float, str, str]:
    best_score = 0.0
    best_reason = "weak category match"
    best_name = item.category or "Uncategorized"
    for category in categories:
        score, reason = score_relevance(item, category)
        if score > best_score:
            best_score = score
            best_reason = reason
            best_name = category.name
    return best_score, best_reason, best_name


def score_source_quality(item: RawItem) -> float:
    return {
        "linkedin": 0.58,
        "x": 0.48,
        "hn": 0.62,
        "hackernews": 0.62,
        "reddit": 0.52,
        "github": 0.62,
    }.get(item.platform, 0.5)


def score_operator_value(item: RawItem) -> float:
    text = _normalize(f"{item.title} {item.content}")
    strong_terms = {
        "released",
        "launch",
        "launched",
        "benchmark",
        "pricing",
        "api",
        "agent",
        "agents",
        "workflow",
        "workflows",
        "open",
        "source",
        "model",
        "models",
        "tool",
        "tools",
        "demo",
        "changelog",
        "available",
        "free",
        "paid",
    }
    hits = sum(1 for term in strong_terms if term in text.split())
    score = 0.35 + min(0.45, hits * 0.08)
    if "%" in item.title or "%" in item.content or any(char.isdigit() for char in item.title):
        score += 0.12
    return max(0.0, min(1.0, score))


def quality_label_for(confidence: float, hype_score: float) -> str:
    if hype_score >= 0.65:
        return "HYPE RADAR"
    if confidence >= 0.72:
        return "HIGH SIGNAL"
    return "WATCH"


def _confidence_from_velocity(velocity: float, platform: str) -> float:
    pivot = {"x": 50.0, "linkedin": 10.0}.get(platform, 5.0)
    if velocity <= 0:
        return 0.0
    score = velocity / (velocity + pivot)
    return max(0.0, min(1.0, score))


def _combined_confidence(
    relevance_score: float,
    velocity_score: float,
    source_quality: float,
    operator_value: float,
    hype_score: float,
) -> float:
    hype_penalty = max(0.0, hype_score - 0.55) * 0.32
    score = (
        (0.42 * relevance_score)
        + (0.23 * velocity_score)
        + (0.20 * source_quality)
        + (0.15 * operator_value)
        - hype_penalty
    )
    return max(0.0, min(1.0, score))


def _corroboration_score(topic_count: int, platform_count: int) -> float:
    topic_component = min(0.45, max(0, topic_count - 1) * 0.12)
    platform_component = min(0.45, max(0, platform_count - 1) * 0.22)
    return min(1.0, 0.28 + topic_component + platform_component)


def _radar_score(
    relevance_score: float,
    novelty_score: float,
    velocity_score: float,
    source_authority: float,
    corroboration_score: float,
    builder_usefulness: float,
    hype_score: float,
) -> float:
    hype_penalty = max(0.0, hype_score - 0.52) * 0.34
    repetition_penalty = max(0.0, 0.45 - novelty_score) * 0.20
    score = (
        (0.25 * relevance_score)
        + (0.16 * novelty_score)
        + (0.14 * velocity_score)
        + (0.16 * source_authority)
        + (0.13 * corroboration_score)
        + (0.16 * builder_usefulness)
        - hype_penalty
        - repetition_penalty
    )
    return max(0.0, min(1.0, score))


def _relevance_floor(platform: str) -> float:
    return 0.38


def _section_sort_key(signal: SignalItem) -> tuple[int, float, float]:
    order = {"top": 0, "moves": 1, "capability": 2, "expert": 3, "watchlist": 4, "hype_radar": 5}
    return (order.get(signal.section, 9), -signal.radar_score, -signal.confidence)


def _what_changed_blurb(item: RawItem, relevance_reason: str) -> str:
    if item.engagement > 0:
        rate = item.engagement_velocity
        return f"{item.engagement:,} engagements at ~{rate:.0f}/hour on {item.platform}; {relevance_reason}."
    return f"Surfaced from {item.platform}; {relevance_reason}."


def _action_angle_blurb(item: RawItem) -> str:
    if item.platform in {"x", "linkedin"}:
        return "Open the post and skim replies; the conversation often matters more than the post itself."
    return "Open the source and check whether it changes your roadmap, messaging, or watchlist."


def _reader_takeaway_blurb(item: RawItem) -> str:
    return "Read this if it shows a practical AI workflow, tool change, or adoption signal."


def _why_read_blurb(item: RawItem) -> str:
    if item.engagement > 0:
        return f"Momentum is visible: {item.engagement:,} engagements at ~{item.engagement_velocity:.0f}/hr."
    return "Potential AI leverage signal from X or LinkedIn."


def _capability_label(item: RawItem) -> str:
    text = _normalize(f"{item.title} {item.content}")
    if any(term in text.split() for term in ("claude", "codex", "cursor", "gemini")) and "agent" in text:
        return "Coding-agent workflow"
    if any(term in text.split() for term in ("released", "launch", "available", "api", "changelog")):
        return "New tool capability"
    if item.platform in {"github", "hn", "hackernews"}:
        return "Builder adoption signal"
    if "workflow" in text or "automation" in text:
        return "Workflow to test"
    return "AI builder signal"


def _builder_action(item: RawItem, hype_score: float, operator_value: float) -> str:
    if hype_score >= 0.72:
        return "Ignore for now"
    if item.platform == "github":
        return "Try"
    if operator_value >= 0.74 and any(term in _normalize(item.title) for term in ("workflow", "agent", "mcp", "codex", "claude")):
        return "Build"
    if item.source_type == "expert":
        return "Read"
    return "Watch"


def _trend_stage(item: RawItem, trend_status: str, platform_count: int) -> str:
    if platform_count >= 2:
        return "emerging"
    if trend_status in {"breaking", "building"}:
        return trend_status
    return trend_status


def _trend_status(item: RawItem) -> str:
    hours = item.hours_since_posted
    if hours <= 12 and item.engagement_velocity >= 25:
        return "breaking"
    if item.engagement_velocity >= 10:
        return "building"
    return "recurring"


def _hype_warning_blurb(item: RawItem, hype_score: float) -> str:
    if hype_score <= 0.55:
        return ""
    if hype_score >= 0.7:
        return "High hype language; verify the claim before repeating it."
    return "Some hype signals; look for concrete proof in the source."


def _clip(text: str, length: int) -> str:
    compact = " ".join(text.split())
    return compact if len(compact) <= length else compact[: length - 3] + "..."


def _inclusion_reason(
    item: RawItem,
    relevance_reason: str,
    confidence: float,
    source_quality: float,
    hype_score: float,
) -> str:
    if hype_score >= 0.65:
        return f"Hype Radar item kept for creator/context visibility; {relevance_reason}."
    return (
        f"{relevance_reason}; {item.engagement:,} engagements at "
        f"~{item.engagement_velocity:.0f}/hr; source quality {source_quality:.2f}."
    )


def _section_for(
    item: RawItem,
    confidence: float,
    hype_score: float,
    source_quality: float,
    reader_takeaway: str,
    action_angle: str,
) -> str:
    if hype_score >= 0.65:
        return "hype_radar"
    text = _normalize(f"{item.title} {item.content} {reader_takeaway} {action_angle}")
    move_terms = {
        "workflow",
        "workflows",
        "prompt",
        "prompts",
        "automation",
        "automate",
        "agent",
        "agents",
        "codex",
        "cursor",
        "antigravity",
        "claude",
        "mcp",
        "tool",
        "tools",
        "setup",
    }
    if sum(1 for term in move_terms if term in text.split()) >= 2:
        return "moves"
    capability_terms = {"released", "launch", "available", "api", "model", "changelog", "benchmark", "github"}
    if any(term in text.split() for term in capability_terms):
        return "capability"
    if item.source_type == "expert":
        return "expert"
    if source_quality >= 0.58 and item.engagement_velocity < 20:
        return "watchlist"
    if confidence >= 0.72 or item.engagement_velocity >= 25:
        return "top"
    return "watchlist"


def _shape_radar_sections(
    signals: list[SignalItem],
    hype_traps: list[SignalItem],
    target_items: int,
    appendix_limit: int,
) -> tuple[list[SignalItem], dict[str, list[SignalItem]]]:
    ranked = sorted(signals, key=lambda s: (s.radar_score, s.confidence, s.engagement_velocity), reverse=True)
    main: list[SignalItem] = []
    seen_patterns: set[str] = set()
    social_platforms = ("x", "linkedin")
    for platform in social_platforms:
        candidate = next((signal for signal in ranked if signal.platform == platform), None)
        if candidate:
            main.append(candidate)
            if candidate.pattern_id:
                seen_patterns.add(candidate.pattern_id)

    for signal in ranked:
        if len(main) >= target_items:
            break
        if signal in main:
            continue
        if signal.pattern_id and signal.pattern_id in seen_patterns and len(main) >= max(3, target_items // 2):
            continue
        if _platform_count(main, signal.platform) >= _main_platform_cap(signal.platform, target_items):
            continue
        main.append(signal)
        if signal.pattern_id:
            seen_patterns.add(signal.pattern_id)

    main_urls = {item.sources[0].url for item in main if item.sources}
    overflow = [item for item in ranked if item.sources and item.sources[0].url not in main_urls]
    expert_notes = [item for item in overflow if item.source_type == "expert" or item.section == "expert"]
    tools = [item for item in overflow if item.platform in {"github", "hn", "hackernews"} or "Tools" in item.tags]
    extra = [item for item in overflow if item not in expert_notes and item not in tools]
    hype_overflow = sorted(hype_traps, key=lambda s: (s.radar_score, s.engagement), reverse=True)

    appendix = {
        "Expert Watchlist Notes": expert_notes[:appendix_limit],
        "Tools/Repos To Watch": tools[:appendix_limit],
        "Extra Signals": extra[:appendix_limit],
        "Noise Check Overflow": hype_overflow[:appendix_limit],
    }
    appendix = {name: items for name, items in appendix.items() if items}
    return sorted(main, key=_section_sort_key), appendix


def _platform_count(items: list[SignalItem], platform: str) -> int:
    return sum(1 for item in items if item.platform == platform)


def _main_platform_cap(platform: str, target_items: int) -> int:
    if platform in {"github", "hn", "hackernews"}:
        return max(2, target_items // 3)
    return max(3, target_items // 2)


def _shape_signal_sections(signals: list[SignalItem], target_items: int) -> list[SignalItem]:
    caps = {"top": 5, "moves": 10, "watchlist": 5}
    selected: list[SignalItem] = []
    remaining: list[SignalItem] = []
    by_section: dict[str, list[SignalItem]] = defaultdict(list)
    for signal in signals:
        by_section[signal.section].append(signal)
    for section in ("top", "moves", "watchlist"):
        bucket = sorted(by_section.get(section, []), key=lambda s: (s.confidence, s.engagement_velocity), reverse=True)
        selected.extend(bucket[: caps[section]])
        remaining.extend(bucket[caps[section] :])
    selected_urls = {item.sources[0].url for item in selected if item.sources}
    extras = [item for item in sorted(remaining, key=lambda s: (s.confidence, s.engagement_velocity), reverse=True) if item.sources and item.sources[0].url not in selected_urls]
    selected.extend(extras[: max(0, target_items - len(selected))])
    return sorted(selected[:target_items], key=_section_sort_key)


def build_hype_topics(hype_traps: list[SignalItem], max_topics: int, examples_per_topic: int, days_active: int) -> list[HypeTopic]:
    buckets: dict[str, list[SignalItem]] = defaultdict(list)
    for item in hype_traps:
        buckets[_topic_key(item)].append(item)
    sorted_buckets = sorted(
        buckets.values(),
        key=lambda posts: (len(posts), sum(p.engagement for p in posts), max(p.engagement_velocity for p in posts)),
        reverse=True,
    )
    topics: list[HypeTopic] = []
    for posts in sorted_buckets[:max_topics]:
        posts = sorted(posts, key=lambda p: (p.engagement, p.engagement_velocity), reverse=True)
        lead = posts[0]
        status = _hype_topic_status(posts, days_active)
        topics.append(
            HypeTopic(
                title=_hype_topic_title(lead),
                status=status,
                days_active=days_active,
                why_hype=lead.hype_warning or "The conversation is loud; look for concrete proof before repeating it.",
                creator_angle=_creator_angle_for(status, lead),
                representative_posts=posts[:examples_per_topic],
            )
        )
    return topics


def format_engagement(item: RawItem) -> str:
    values = {key: value for key, value in item.engagement_breakdown.items() if value}
    if item.platform == "x":
        parts = [
            _metric(values.get("likes"), "like"),
            _metric(values.get("reposts"), "repost"),
            _metric(values.get("replies"), "reply"),
        ]
    elif item.platform == "linkedin":
        parts = [
            _metric(values.get("reactions"), "reaction"),
            _metric(values.get("comments"), "comment"),
            _metric(values.get("reposts"), "repost"),
        ]
    elif item.platform == "github":
        parts = [
            _metric(values.get("stars"), "star"),
            _metric(values.get("forks"), "fork"),
        ]
    elif item.platform in {"hn", "hackernews"}:
        parts = [
            _metric(values.get("points"), "point"),
            _metric(values.get("comments"), "comment"),
        ]
    else:
        parts = [_metric(item.engagement, "engagement")]
    rendered = [part for part in parts if part]
    return " · ".join(rendered) if rendered else _metric(item.engagement, "engagement")


def _metric(value: int | None, singular: str) -> str:
    if not value:
        return ""
    if value == 1:
        label = singular
    elif singular == "reply":
        label = "replies"
    else:
        label = f"{singular}s"
    return f"{_compact_number(value)} {label}"


def _compact_number(value: int) -> str:
    if value >= 1_000_000:
        scaled = value / 1_000_000
        return f"{scaled:.1f}".rstrip("0").rstrip(".") + "M"
    if value >= 1_000:
        scaled = value / 1_000
        return f"{scaled:.1f}".rstrip("0").rstrip(".") + "K"
    return str(value)


def _tags_for(item: RawItem, category_name: str) -> list[str]:
    text = f"{item.title} {item.content}".lower()
    tag_map = {
        "Claude": ("claude",),
        "Codex": ("codex",),
        "ChatGPT": ("chatgpt", "gpt-"),
        "Gemini": ("gemini",),
        "Antigravity": ("antigravity",),
        "Cursor": ("cursor",),
        "Agents": ("agent", "agents"),
        "AI Coding": ("coding", "developer", "refactor", "repo"),
        "Workflow": ("workflow", "automation", "prompt"),
        "Research": ("paper", "research", "benchmark"),
    }
    tags = [label for label, terms in tag_map.items() if any(term in text for term in terms)]
    if not tags and category_name:
        tags.append(category_name.split("&")[0].strip())
    return tags[:4]


def _topic_key(item: SignalItem) -> str:
    tokens = [token for token in _normalize(item.title).split() if token not in _STOPWORDS and len(token) > 2]
    priority = [token for token in tokens if token in {"agent", "agents", "developer", "developers", "claude", "codex", "gemini", "chatgpt", "cursor", "workflow", "workflows"}]
    selected = priority[:3] or tokens[:4]
    return " ".join(selected) or item.title.lower()[:60]


def _hype_topic_title(item: SignalItem) -> str:
    title = item.title.strip()
    return title if len(title) <= 90 else title[:87].rstrip() + "..."


def _hype_topic_status(posts: list[SignalItem], days_active: int) -> str:
    avg_hype = sum(post.hype_score for post in posts) / max(1, len(posts))
    avg_conf = sum(post.confidence for post in posts) / max(1, len(posts))
    if avg_conf >= 0.68 and avg_hype < 0.78:
        return "Turning Into Signal"
    if days_active >= 7 or sum(post.engagement for post in posts) >= 2000:
        return "Still Pulling Attention"
    return "Overhyped"


def _creator_angle_for(status: str, item: SignalItem) -> str:
    if status == "Turning Into Signal":
        return "Post only with evidence: a workflow, benchmark, tool comparison, or personal result."
    if status == "Still Pulling Attention":
        return "Can still work if you add a concrete workflow, benchmark, or personal case study."
    return "Avoid repeating the claim; use it only to explain what most people are missing."


def _score_term_match(keyword: str, text: str, token_set: set[str], raw_lower: str) -> float:
    term = keyword.strip()
    if not term:
        return 0.0
    normalized = _normalize(term)
    tokens = _informative_tokens(term)
    if not tokens:
        return 0.0
    if len(tokens) >= 2:
        return 0.50 if normalized in text else 0.22 * sum(1 for token in tokens if token in token_set)
    token = tokens[0]
    if token not in token_set:
        return 0.0
    if _is_strong_single_term(term):
        return 0.40
    if f"#{token}" in raw_lower:
        return 0.34
    return 0.16


def _is_strong_single_term(term: str) -> bool:
    stripped = term.strip()
    return stripped.isupper() or stripped in {"Claude", "Gemini", "OpenAI", "Anthropic"}


def _informative_tokens(text: str) -> list[str]:
    return [token for token in _normalize(text).split() if len(token) > 1 and token not in _STOPWORDS]


def _normalize(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", text.lower()))


_STOPWORDS = {
    "and",
    "or",
    "the",
    "for",
    "with",
    "from",
    "this",
    "that",
    "strategy",
    "management",
}


def _topic_key_for_raw(item: RawItem) -> str:
    """Short token key used for cross-platform corroboration matching."""
    tokens = [t for t in _normalize(item.title).split() if t not in _STOPWORDS and len(t) > 3]
    priority = [t for t in tokens if t in {"agent", "agents", "claude", "codex", "gemini", "chatgpt",
                                            "cursor", "mcp", "workflow", "workflows", "n8n", "model",
                                            "benchmark", "deepseek", "openai", "anthropic"}]
    selected = priority[:2] or tokens[:3]
    return " ".join(selected)


def _cross_platform_topics(items: list[RawItem]) -> dict[str, int]:
    """Count how many distinct platforms each topic key appears on."""
    topic_platforms: dict[str, set[str]] = {}
    for item in items:
        key = _topic_key_for_raw(item)
        if not key:
            continue
        topic_platforms.setdefault(key, set()).add(item.platform)
    return {key: len(platforms) for key, platforms in topic_platforms.items()}
