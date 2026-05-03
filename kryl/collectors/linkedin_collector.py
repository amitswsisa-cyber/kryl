from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from typing import Any

import requests

from kryl.config import AppConfig, CategoryConfig
from kryl.models import RawItem

from .x_collector import _parse_datetime


class LinkedInCollector:
    def __init__(self, config: AppConfig) -> None:
        self.config = config

    def collect(self) -> list[RawItem]:
        token = os.getenv("APIFY_TOKEN")
        actor_id = os.getenv("APIFY_LINKEDIN_ACTOR_ID")
        if not token or not actor_id or not self.config.categories:
            return []

        window_hours = self.config.settings.time_window_hours
        cutoff = datetime.now(timezone.utc) - timedelta(hours=window_hours)
        items: list[RawItem] = []

        for category in self.config.categories:
            queries = _build_search_queries(category)
            if not queries:
                continue
            payload: dict[str, Any] = {
                "searchQueries": queries,
                "maxPosts": self.config.settings.max_posts_per_category_linkedin,
                "sortBy": "relevance",
            }
            raw = _run_linkedin_actor(actor_id, token, payload, category.name, dev_mode=self.config.settings.dev_mode)
            min_eng = category.min_engagement_linkedin or self.config.settings.default_min_engagement_linkedin
            for item in raw:
                if item.engagement < min_eng:
                    continue
                if item.published_at < cutoff:
                    continue
                items.append(item)

        expert_urls = [expert.linkedin_url for expert in self.config.sources.expert_watchlist if expert.linkedin_url]
        for url in [*expert_urls, *self.config.sources.linkedin_urls]:
            payload = {"profileUrls": [url], "maxPosts": 3, "sortBy": "date"}
            raw = _run_linkedin_actor(actor_id, token, payload, "Expert Sources", dev_mode=self.config.settings.dev_mode)
            for item in raw:
                if item.published_at >= cutoff:
                    items.append(item)
        return items


def _build_search_queries(category: CategoryConfig) -> list[str]:
    queries: list[str] = []
    for keyword in category.keywords:
        keyword = keyword.strip()
        if keyword:
            queries.append(keyword)
    for tag in category.hashtags:
        tag = tag.strip().lstrip("#")
        if tag:
            queries.append(f"#{tag}")
    return queries


def _run_linkedin_actor(
    actor_id: str,
    token: str,
    payload: dict[str, Any],
    category: str,
    dev_mode: bool = False,
) -> list[RawItem]:
    from kryl.cache import read_cache, write_cache
    
    cache_key = f"linkedin_{category}_{payload.get('maxPosts', 0)}"
    data_json = None
    
    if dev_mode:
        cached_data = read_cache(cache_key)
        if cached_data is not None:
            print(f"CACHE HIT: Using cached data for {cache_key}")
            data_json = cached_data

    if data_json is None:
        if dev_mode:
            print(f"CACHE MISS: Skipping Apify fetch for {cache_key} because dev_mode is enabled.")
            return []
        try:
            run = requests.post(
                f"https://api.apify.com/v2/acts/{actor_id.replace('/', '~')}/runs",
                params={"token": token, "waitForFinish": 240},
                json=payload,
                timeout=260,
            )
            run.raise_for_status()
            dataset_id = run.json()["data"]["defaultDatasetId"]
            data = requests.get(
                f"https://api.apify.com/v2/datasets/{dataset_id}/items",
                params={"token": token},
                timeout=60,
            )
            data.raise_for_status()
            data_json = data.json()
            if dev_mode:
                write_cache(cache_key, data_json)
        except (requests.RequestException, KeyError) as e:
            print(f"Apify Error: {e}")
            return []

    items: list[RawItem] = []
    for row in data_json:
        text = row.get("content") or row.get("text") or row.get("postText") or ""
        url = row.get("linkedinUrl") or row.get("url") or row.get("postUrl") or ""
        if not text or not url:
            continue
        eng = row.get("engagement") or {}
        likes = 0
        comments = 0
        shares = 0
        if isinstance(eng, dict):
            likes = int(eng.get("likes", 0) or eng.get("reactions", 0) or 0)
            comments = int(eng.get("comments", 0) or 0)
            shares = int(eng.get("shares", 0) or eng.get("reposts", 0) or 0)
            engagement = likes + comments + shares
        else:
            likes = int(row.get("numLikes") or row.get("likes") or row.get("reactions") or 0)
            comments = int(row.get("numComments") or row.get("comments") or 0)
            shares = int(row.get("numShares") or row.get("shares") or row.get("reposts") or 0)
            engagement = likes + comments + shares

        author_field = row.get("author")
        author = None
        if isinstance(author_field, dict):
            author = author_field.get("name") or author_field.get("publicIdentifier")
        elif isinstance(author_field, str):
            author = author_field

        posted = row.get("postedAt")
        if isinstance(posted, dict):
            published = _parse_datetime(posted.get("date") or posted.get("timestamp"))
        else:
            published = _parse_datetime(posted)

        title = (text[:240]).replace("\n", " ")
        items.append(
            RawItem(
                title=title,
                url=url,
                content=text,
                platform="linkedin",
                published_at=published,
                author=author,
                engagement=engagement,
                engagement_breakdown={"reactions": likes, "comments": comments, "reposts": shares},
                category=category,
                source_type="expert" if category == "Expert Sources" else "social",
                author_authority=0.86 if category == "Expert Sources" else 0.58,
            )
        )
    return items
