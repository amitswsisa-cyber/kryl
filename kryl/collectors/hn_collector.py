from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import requests

from kryl.config import AppConfig
from kryl.models import RawItem

HN_SEARCH_URL = "https://hn.algolia.com/api/v1/search"


class HNCollector:
    def __init__(self, config: AppConfig) -> None:
        self.config = config

    def collect(self) -> list[RawItem]:
        if not self.config.sources.hn_enabled:
            return []

        window_hours = self.config.settings.time_window_hours
        cutoff = datetime.now(timezone.utc) - timedelta(hours=window_hours)
        items: list[RawItem] = []
        seen_urls: set[str] = set()

        queries = _build_queries(self.config)
        for query in queries:
            try:
                raw = _search_hn(query, window_hours)
            except Exception as e:
                print(f"[HN] Search failed for '{query}': {e}")
                continue
            for row in raw:
                item = _parse_row(row, query)
                if item and item.url not in seen_urls and item.published_at >= cutoff:
                    seen_urls.add(item.url)
                    items.append(item)

        print(f"[HN] Collected {len(items)} items")
        return items


def _build_queries(config: AppConfig) -> list[str]:
    queries: set[str] = set()
    queries.update(query.strip() for query in config.sources.hackernews_queries if query.strip())
    # Use keywords from all categories as HN search terms
    for category in config.categories:
        for kw in category.keywords[:6]:
            kw = kw.strip()
            if kw and len(kw) > 4:
                queries.add(kw)
    # Always include high-value catch-all terms
    queries.update(["Claude Code", "Codex CLI", "AI agents", "MCP server", "n8n", "Cursor AI"])
    return sorted(queries)[:15]


def _search_hn(query: str, window_hours: int) -> list[dict[str, Any]]:
    # numericFilters=created_at_i>TIMESTAMP restricts to the time window
    since_ts = int((datetime.now(timezone.utc) - timedelta(hours=window_hours)).timestamp())
    resp = requests.get(
        HN_SEARCH_URL,
        params={
            "query": query,
            "tags": "story",
            "hitsPerPage": 20,
            "numericFilters": f"created_at_i>{since_ts}",
        },
        timeout=15,
        headers={"User-Agent": "KRYL-AI-Brief/1.0"},
    )
    resp.raise_for_status()
    return resp.json().get("hits", [])


def _parse_row(row: dict[str, Any], query: str) -> RawItem | None:
    title = (row.get("title") or "").strip()
    object_id = row.get("objectID") or ""
    url = row.get("url") or f"https://news.ycombinator.com/item?id={object_id}"
    if not title or not url:
        return None

    points = int(row.get("points") or 0)
    comments = int(row.get("num_comments") or 0)
    engagement = points + comments

    created_at = row.get("created_at")
    try:
        published = datetime.fromisoformat(str(created_at).replace("Z", "+00:00")) if created_at else datetime.now(timezone.utc)
        if not published.tzinfo:
            published = published.replace(tzinfo=timezone.utc)
    except ValueError:
        published = datetime.now(timezone.utc)

    author = row.get("author")

    return RawItem(
        title=title[:240],
        url=url,
        content=title,
        platform="hn",
        published_at=published,
        author=author,
        engagement=engagement,
        engagement_breakdown={"points": points, "comments": comments},
        category=_category_for_query(query),
        source_type="builder_forum",
        author_authority=0.66,
    )


def _category_for_query(query: str) -> str:
    q = query.lower()
    if any(t in q for t in ("claude code", "codex", "cursor", "mcp", "subagent", "agent")):
        return "Agentic Coding"
    if any(t in q for t in ("n8n", "make", "automation", "workflow", "trigger")):
        return "AI Automation"
    return "AI & Machine Learning"
