from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .models import RawItem, SignalItem


class MemoryStore:
    def __init__(self, path: str, rolling_days: int = 7) -> None:
        self.path = Path(path)
        self.rolling_days = rolling_days
        self.conn = sqlite3.connect(self.path)
        self.conn.row_factory = sqlite3.Row
        self._init_db()

    def _init_db(self) -> None:
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS raw_items (
                hash TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                url TEXT NOT NULL,
                content TEXT NOT NULL,
                platform TEXT NOT NULL,
                category TEXT,
                author TEXT,
                published_at TEXT NOT NULL,
                first_seen_at TEXT NOT NULL,
                engagement INTEGER NOT NULL DEFAULT 0
            )
            """
        )
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS brief_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                category TEXT NOT NULL,
                platform TEXT NOT NULL,
                confidence REAL NOT NULL,
                hype_score REAL NOT NULL,
                sources_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        self.conn.commit()

    @staticmethod
    def hash_item(item: RawItem) -> str:
        normalized = " ".join((item.title + " " + item.url).lower().split())
        return hashlib.sha256(normalized.encode("utf-8")).hexdigest()

    def prune(self) -> None:
        cutoff = datetime.now(timezone.utc) - timedelta(days=self.rolling_days)
        self.conn.execute("DELETE FROM raw_items WHERE first_seen_at < ?", (cutoff.isoformat(),))
        self.conn.commit()

    def has_seen(self, item: RawItem) -> bool:
        item_hash = self.hash_item(item)
        row = self.conn.execute("SELECT 1 FROM raw_items WHERE hash = ?", (item_hash,)).fetchone()
        return row is not None

    def add_raw_items(self, items: list[RawItem]) -> list[RawItem]:
        new_items: list[RawItem] = []
        now = datetime.now(timezone.utc).isoformat()
        for item in items:
            item_hash = self.hash_item(item)
            if self.has_seen(item):
                continue
            self.conn.execute(
                """
                INSERT INTO raw_items
                (hash, title, url, content, platform, category, author, published_at, first_seen_at, engagement)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    item_hash,
                    item.title,
                    item.url,
                    item.content,
                    item.platform,
                    item.category,
                    item.author,
                    item.published_at.isoformat(),
                    now,
                    item.engagement,
                ),
            )
            new_items.append(item)
        self.conn.commit()
        return new_items

    def recent_titles(self) -> list[str]:
        rows = self.conn.execute("SELECT title FROM raw_items ORDER BY first_seen_at DESC LIMIT 200").fetchall()
        return [row["title"] for row in rows]

    def add_brief_items(self, items: list[SignalItem]) -> None:
        now = datetime.now(timezone.utc).isoformat()
        for item in items:
            self.conn.execute(
                """
                INSERT INTO brief_items
                (title, category, platform, confidence, hype_score, sources_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    item.title,
                    item.category,
                    item.platform,
                    item.confidence,
                    item.hype_score,
                    json.dumps([source.__dict__ for source in item.sources]),
                    now,
                ),
            )
        self.conn.commit()
