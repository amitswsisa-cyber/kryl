from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import requests

from kryl.config import AppConfig
from kryl.models import RawItem

_SUBREDDIT_CATEGORY = {
    "ClaudeAI": "Agentic Coding",
    "ClaudeCode": "Agentic Coding",
    "ChatGPTCoding": "Agentic Coding",
    "LocalLLaMA": "AI & Machine Learning",
    "AI_Agents": "Agentic Coding",
    "n8n": "AI Automation",
    "automation": "AI Automation",
    "OpenAI": "AI & Machine Learning",
    "singularity": "AI & Machine Learning",
    "MachineLearning": "AI & Machine Learning",
    "SideProject": "AI Tools & Product Launches",
    "artificial": "AI & Machine Learning",
}

_MIN_SCORE = 10  # upvotes floor for Reddit posts


class RedditCollector:
    def __init__(self, config: AppConfig) -> None:
        self.config = config

    def collect(self) -> list[RawItem]:
        subreddits = self.config.sources.reddit_subreddits
        if not subreddits:
            return []

        window_hours = self.config.settings.time_window_hours
        cutoff = datetime.now(timezone.utc) - timedelta(hours=window_hours)
        items: list[RawItem] = []
        seen_urls: set[str] = set()

        for subreddit in subreddits:
            try:
                raw = _fetch_subreddit(subreddit, limit=25)
            except Exception as e:
                print(f"[Reddit] Fetch failed for r/{subreddit}: {e}")
                continue
            for row in raw:
                item = _parse_post(row, subreddit)
                if item and item.url not in seen_urls and item.published_at >= cutoff and item.engagement >= _MIN_SCORE:
                    seen_urls.add(item.url)
                    items.append(item)

        print(f"[Reddit] Collected {len(items)} items from {len(subreddits)} subreddits")
        return items


def _fetch_subreddit(subreddit: str, limit: int = 25) -> list[dict[str, Any]]:
    resp = requests.get(
        f"https://www.reddit.com/r/{subreddit}/hot.json",
        params={"limit": limit},
        headers={"User-Agent": "KRYL-AI-Brief/1.0 (contact: research tool)"},
        timeout=15,
    )
    resp.raise_for_status()
    data = resp.json()
    return [child["data"] for child in data.get("data", {}).get("children", []) if child.get("kind") == "t3"]


def _parse_post(post: dict[str, Any], subreddit: str) -> RawItem | None:
    title = (post.get("title") or "").strip()
    permalink = post.get("permalink") or ""
    url = f"https://www.reddit.com{permalink}" if permalink else post.get("url") or ""
    if not title or not url:
        return None

    score = int(post.get("score") or 0)
    comments = int(post.get("num_comments") or 0)
    engagement = score + comments

    created_utc = post.get("created_utc")
    if created_utc:
        published = datetime.fromtimestamp(float(created_utc), tz=timezone.utc)
    else:
        published = datetime.now(timezone.utc)

    author = post.get("author")
    selftext = (post.get("selftext") or "").strip()
    content = f"{title}. {selftext[:500]}" if selftext else title

    return RawItem(
        title=title[:240],
        url=url,
        content=content[:1000],
        platform="reddit",
        published_at=published,
        author=author,
        engagement=engagement,
        engagement_breakdown={"upvotes": score, "comments": comments},
        category=_SUBREDDIT_CATEGORY.get(subreddit, "AI & Machine Learning"),
        source_type="community",
        author_authority=0.56,
    )
