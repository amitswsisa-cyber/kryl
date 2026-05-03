from __future__ import annotations

from .analyzer import Analyzer
from .classification import Classifier
from .collectors.github_collector import GitHubCollector
from .collectors.hn_collector import HNCollector
from .collectors.linkedin_collector import LinkedInCollector
from .collectors.reddit_collector import RedditCollector
from .collectors.x_collector import XCollector
from .config import AppConfig
from .deduplication import Deduplicator
from .emailer import Emailer
from .memory import MemoryStore
from .models import BriefOutput, RawItem
from .prefilter import PreFilter
from .renderer import BriefRenderer


class Pipeline:
    def __init__(self, config: AppConfig) -> None:
        self.config = config
        self.memory = MemoryStore(config.settings.memory_db_path, config.settings.rolling_days)
        active = set(config.settings.active_platforms)
        collector_by_platform = {
            "x": XCollector(config),
            "linkedin": LinkedInCollector(config),
            "github": GitHubCollector(config),
            "reddit": RedditCollector(config),
            "hn": HNCollector(config),
            "hackernews": HNCollector(config),
        }
        self.collectors = [
            collector
            for platform, collector in collector_by_platform.items()
            if platform in active
        ]
        self.analyzer = Analyzer(config)
        self.renderer = BriefRenderer(config)
        self.emailer = Emailer(config.email)
        self.prefilter = PreFilter()
        self.deduplicator = Deduplicator()
        self.classifier = Classifier(config.settings)

    def run(self, dry_run: bool = False) -> BriefOutput:
        print("[Pipeline] Starting run...")
        self.memory.prune()

        print("[Pipeline] Collecting items...")
        raw_items = self._collect()

        print(f"[Pipeline] Filtering {len(raw_items)} items...")
        clean_items = self.prefilter.filter(raw_items)
        print(f"[Prefilter] Kept {len(clean_items)} of {len(raw_items)} items")

        print("[Pipeline] Deduplicating...")
        unique_items = self.deduplicator.deduplicate(clean_items)

        print("[Pipeline] Checking memory...")
        recent_titles = self.memory.recent_titles()
        new_items = self.memory.add_raw_items(unique_items)
        print(f"[Pipeline] {len(new_items)} new items to classify.")

        classifications = self.classifier.classify(new_items)

        print("[Pipeline] Analyzing signals...")
        signals, hype_traps, hype_topics = self.analyzer.analyze(new_items, recent_titles, classifications)
        self.memory.add_brief_items([*signals, *hype_traps])

        print("[Pipeline] Rendering brief...")
        html = self.renderer.render(signals, hype_traps, hype_topics, self.analyzer.latest_appendix)
        html_path = self.renderer.write(html)
        if not dry_run:
            print("[Pipeline] Sending email...")
            self.emailer.send(None, html)
        return BriefOutput(
            signals=signals,
            hype_traps=hype_traps,
            hype_topics=hype_topics,
            html=html,
            html_path=html_path,
            appendix=self.analyzer.latest_appendix,
        )

    def _collect(self) -> list[RawItem]:
        items: list[RawItem] = []
        seen_urls: set[str] = set()
        for collector in self.collectors:
            collector_name = collector.__class__.__name__
            before = len(items)
            for item in collector.collect():
                if item.url in seen_urls:
                    continue
                seen_urls.add(item.url)
                items.append(item)
            print(f"[Collector] {collector_name}: {len(items) - before} unique items")
        return items
