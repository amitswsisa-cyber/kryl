from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import requests

from kryl.config import AppConfig
from kryl.models import RawItem


class GitHubCollector:
    def __init__(self, config: AppConfig) -> None:
        self.config = config

    def collect(self) -> list[RawItem]:
        queries = self.config.sources.github_queries
        if not queries:
            return []

        cutoff = datetime.now(timezone.utc) - timedelta(hours=self.config.settings.time_window_hours)
        items: list[RawItem] = []
        for query in queries:
            enriched_query = f"{query} pushed:>={cutoff.date().isoformat()}"
            try:
                response = requests.get(
                    "https://api.github.com/search/repositories",
                    params={"q": enriched_query, "sort": "updated", "order": "desc", "per_page": 10},
                    headers={"Accept": "application/vnd.github+json"},
                    timeout=30,
                )
                response.raise_for_status()
            except requests.RequestException as exc:
                print(f"GitHub Error: {exc}")
                continue

            for row in response.json().get("items", []):
                item = _row_to_item(row, query)
                if item.published_at >= cutoff:
                    items.append(item)
        return items


def _row_to_item(row: dict[str, Any], query: str) -> RawItem:
    stars = int(row.get("stargazers_count") or 0)
    forks = int(row.get("forks_count") or 0)
    watchers = int(row.get("watchers_count") or 0)
    updated_at = _parse_datetime(row.get("updated_at"))
    name = row.get("full_name") or row.get("name") or "GitHub repository"
    description = row.get("description") or ""
    return RawItem(
        title=f"{name}: {description}"[:240],
        url=row.get("html_url") or "",
        content=f"{name}. {description}. Query: {query}",
        platform="github",
        published_at=updated_at,
        author=(row.get("owner") or {}).get("login"),
        category="AI Hacks & Tooling",
        engagement=stars + forks,
        engagement_breakdown={"stars": stars, "forks": forks, "watchers": watchers},
        source_type="repo",
        author_authority=0.68,
    )


def _parse_datetime(value: Any) -> datetime:
    if not value:
        return datetime.now(timezone.utc)
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    except ValueError:
        return datetime.now(timezone.utc)
