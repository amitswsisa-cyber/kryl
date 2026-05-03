from __future__ import annotations

import email.utils
import os
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

import requests

from kryl.config import AppConfig
from kryl.models import RawItem


class WebCollector:
    def __init__(self, config: AppConfig) -> None:
        self.config = config

    def collect(self) -> list[RawItem]:
        items: list[RawItem] = []
        for feed_url in self.config.all_rss_feeds:
            items.extend(self._collect_rss(feed_url))
        for page_url in self.config.sources.web_pages:
            item = self._collect_page(page_url)
            if item:
                items.append(item)
        return items

    def _collect_rss(self, feed_url: str) -> list[RawItem]:
        try:
            response = requests.get(feed_url, timeout=20, headers={"User-Agent": "KRYL/0.1"})
            response.raise_for_status()
            root = ET.fromstring(response.content)
        except (requests.RequestException, ET.ParseError):
            return []

        parsed: list[RawItem] = []
        for entry in root.findall(".//item") or root.findall(".//{http://www.w3.org/2005/Atom}entry"):
            title = self._text(entry, "title")
            link = self._text(entry, "link")
            if not link:
                atom_link = entry.find("{http://www.w3.org/2005/Atom}link")
                link = atom_link.attrib.get("href", "") if atom_link is not None else ""
            content = self._text(entry, "description") or self._text(entry, "summary") or title
            published = self._parse_date(self._text(entry, "pubDate") or self._text(entry, "updated"))
            if title and link:
                parsed.append(
                    RawItem(
                        title=title,
                        url=link,
                        content=content,
                        platform="web",
                        published_at=published,
                        category=self._match_category(f"{title} {content}"),
                    )
                )
        return parsed[:20]

    def _collect_page(self, page_url: str) -> RawItem | None:
        firecrawl_key = os.getenv("FIRECRAWL_API_KEY")
        if firecrawl_key:
            item = self._collect_firecrawl(page_url, firecrawl_key)
            if item:
                return item
        try:
            response = requests.get(page_url, timeout=20, headers={"User-Agent": "KRYL/0.1"})
            response.raise_for_status()
        except requests.RequestException:
            return None
        title = page_url
        return RawItem(title=title, url=page_url, content=response.text[:4000], platform="web", category=self._match_category(response.text))

    def _collect_firecrawl(self, page_url: str, api_key: str) -> RawItem | None:
        try:
            response = requests.post(
                "https://api.firecrawl.dev/v1/scrape",
                headers={"Authorization": f"Bearer {api_key}"},
                json={"url": page_url, "formats": ["markdown"]},
                timeout=45,
            )
            response.raise_for_status()
        except requests.RequestException:
            return None
        data = response.json().get("data", {})
        content = data.get("markdown") or data.get("content") or ""
        title = data.get("metadata", {}).get("title") or page_url
        return RawItem(title=title, url=page_url, content=content, platform="web", category=self._match_category(content))

    def _match_category(self, text: str) -> str | None:
        lowered = text.lower()
        for category in self.config.categories:
            terms = [category.name, *category.keywords, *category.hashtags]
            if any(term.lower() in lowered for term in terms):
                return category.name
        return self.config.categories[0].name if self.config.categories else None

    @staticmethod
    def _text(entry: ET.Element, tag: str) -> str:
        node = entry.find(tag)
        if node is None:
            node = entry.find(f"{{http://www.w3.org/2005/Atom}}{tag}")
        return "".join(node.itertext()).strip() if node is not None else ""

    @staticmethod
    def _parse_date(value: str) -> datetime:
        if not value:
            return datetime.now(timezone.utc)
        try:
            parsed = email.utils.parsedate_to_datetime(value)
            return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
        except (TypeError, ValueError):
            return datetime.now(timezone.utc)
