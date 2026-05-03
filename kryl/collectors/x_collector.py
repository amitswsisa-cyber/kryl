from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from typing import Any

import requests

from kryl.config import AppConfig, CategoryConfig
from kryl.models import RawItem


class XCollector:
    def __init__(self, config: AppConfig) -> None:
        self.config = config

    def collect(self) -> list[RawItem]:
        token = os.getenv("APIFY_TOKEN")
        actor_id = os.getenv("APIFY_X_ACTOR_ID")
        if not token or not actor_id or not self.config.categories:
            return []

        window_hours = self.config.settings.time_window_hours
        cutoff = datetime.now(timezone.utc) - timedelta(hours=window_hours)
        items: list[RawItem] = []

        for category in self.config.categories:
            search_terms = _build_search_terms(category)
            if not search_terms:
                continue
            min_favs = category.min_engagement_x or self.config.settings.default_min_engagement_x
            payload: dict[str, Any] = {
                "searchTerms": search_terms,
                "maxItems": self.config.settings.max_posts_per_category_x,
                "queryType": "Top",
                "lang": "en",
                "min_faves": min_favs,
            }
            raw = _run_apify_actor(actor_id, token, payload, platform="x", category=category.name, dev_mode=self.config.settings.dev_mode)
            for item in raw:
                if item.published_at >= cutoff:
                    items.append(item)

        expert_handles = [expert.x_handle for expert in self.config.sources.expert_watchlist if expert.x_handle]
        handles = [*expert_handles, *self.config.sources.x_handles]
        if handles:
            handles_query = " OR ".join(f"from:{h.lstrip('@')}" for h in handles[:20])
            expert_payload: dict[str, Any] = {
                "searchTerms": [handles_query],
                "maxItems": 35,
                "queryType": "Latest",
                "lang": "en",
                "min_faves": 20,
            }
            raw = _run_apify_actor(actor_id, token, expert_payload, platform="x", category="Expert Sources", dev_mode=self.config.settings.dev_mode)
            for item in raw:
                if item.published_at >= cutoff:
                    items.append(item)

        return items


def _build_search_terms(category: CategoryConfig) -> list[str]:
    terms: list[str] = []
    for keyword in category.keywords:
        keyword = keyword.strip()
        if not keyword:
            continue
        if " " in keyword and not (keyword.startswith('"') and keyword.endswith('"')):
            terms.append(f'"{keyword}"')
        else:
            terms.append(keyword)
    for tag in category.hashtags:
        tag = tag.strip().lstrip("#")
        if tag:
            terms.append(f"#{tag}")
    return terms


def _run_apify_actor(
    actor_id: str,
    token: str,
    payload: dict[str, Any],
    platform: str,
    category: str | None = None,
    dev_mode: bool = False,
) -> list[RawItem]:
    from kryl.cache import read_cache, write_cache
    
    cache_key = f"{platform}_{category}_{payload.get('maxItems', 0)}"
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
                params={"token": token, "waitForFinish": 180},
                json=payload,
                timeout=200,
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
        title = row.get("text") or row.get("title") or row.get("url") or ""
        url = row.get("url") or row.get("tweetUrl") or row.get("postUrl") or ""
        if not title or not url:
            continue
        likes = int(row.get("likes") or row.get("likeCount") or row.get("favoriteCount") or 0)
        retweets = int(row.get("retweetCount") or row.get("retweets") or 0)
        replies = int(row.get("replyCount") or row.get("replies") or 0)
        engagement = likes + retweets + replies
        views = int(row.get("viewCount") or row.get("views") or row.get("impressions") or 0)
        author = row.get("author") or row.get("userName") or row.get("screen_name")
        if isinstance(author, dict):
            author = author.get("userName") or author.get("name")
        published = _parse_datetime(row.get("createdAt") or row.get("created_at") or row.get("date"))
        authority = _author_authority(author, platform, category)
        items.append(
            RawItem(
                title=title[:240],
                url=url,
                content=title,
                platform=platform,
                published_at=published,
                author=author,
                engagement=engagement,
                engagement_breakdown={"likes": likes, "reposts": retweets, "replies": replies, "views": views},
                category=category,
                source_type="expert" if category == "Expert Sources" else "social",
                author_authority=authority,
            )
        )
    return items


def _author_authority(author: Any, platform: str, category: str | None) -> float:
    if category == "Expert Sources":
        return 0.86
    if platform == "x":
        return 0.48
    if platform == "linkedin":
        return 0.58
    return 0.5


def _parse_datetime(value: Any) -> datetime:
    if not value:
        return datetime.now(timezone.utc)
    if isinstance(value, (int, float)):
        seconds = value / 1000 if value > 1e11 else value
        return datetime.fromtimestamp(seconds, tz=timezone.utc)
    try:
        text = str(value).replace("Z", "+00:00")
        parsed = datetime.fromisoformat(text)
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    except ValueError:
        pass
    try:
        from email.utils import parsedate_to_datetime

        parsed = parsedate_to_datetime(str(value))
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return datetime.now(timezone.utc)
