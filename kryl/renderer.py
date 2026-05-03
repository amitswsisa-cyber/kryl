from __future__ import annotations

from collections import defaultdict
from datetime import datetime
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from .config import AppConfig
from .models import HypeTopic, SignalItem


PLATFORM_LABELS = {
    "x": "X",
    "linkedin": "LinkedIn",
    "reddit": "Reddit",
    "hn": "Hacker News",
    "hackernews": "Hacker News",
    "github": "GitHub",
}

PLATFORM_CONTEXT = {
    "x": "emerging",
    "linkedin": "sellable",
    "reddit": "practitioners",
    "hn": "builders",
    "hackernews": "builders",
    "github": "builders",
}

SECTION_LABELS = {
    "top": "Signals Worth Acting On",
    "moves": "Moves Worth Stealing",
    "capability": "Capability Watch",
    "expert": "Expert Signals",
    "watchlist": "On the Radar",
}
SECTION_ORDER = ["top", "moves", "capability", "expert", "watchlist"]


class BriefRenderer:
    def __init__(self, config: AppConfig) -> None:
        self.config = config
        self.env = Environment(
            loader=FileSystemLoader(Path(__file__).parent / "templates"),
            autoescape=select_autoescape(["html", "xml"]),
        )

    def render(
        self,
        signals: list[SignalItem],
        hype_traps: list[SignalItem],
        hype_topics: list[HypeTopic] | None = None,
        appendix: dict[str, list[SignalItem]] | None = None,
    ) -> str:
        template = self.env.get_template("brief.html")
        signal_sections = _group_by_section(signals)
        dt = datetime.now()
        dateline = dt.strftime("%A, %B ") + str(dt.day)
        return template.render(
            generated_at=dt.strftime("%Y-%m-%d %H:%M"),
            dateline=dateline,
            time_window_hours=self.config.settings.time_window_hours,
            preferred_time_window_hours=self.config.settings.preferred_time_window_hours,
            signal_sections=signal_sections,
            hype_topics=hype_topics or [],
            appendix=appendix or {},
            platform_labels=PLATFORM_LABELS,
            platform_context=PLATFORM_CONTEXT,
            total_signals=len(signals),
            total_hype=len(hype_traps),
        )

    def write(self, html: str, path: str = "latest_brief.html") -> str:
        output_path = Path(path)
        output_path.write_text(html, encoding="utf-8")
        return str(output_path)


def _group_by_section(items: list[SignalItem]) -> list[dict]:
    by_section: dict[str, list[SignalItem]] = defaultdict(list)
    for item in items:
        by_section[item.section].append(item)

    blocks = []
    for section in SECTION_ORDER:
        posts = by_section.get(section, [])
        if not posts:
            continue
        posts.sort(key=lambda s: (s.radar_score, s.confidence, s.engagement_velocity), reverse=True)
        blocks.append({"key": section, "label": SECTION_LABELS[section], "posts": posts})
    return blocks
