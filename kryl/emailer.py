from __future__ import annotations

import os
from datetime import UTC, datetime, tzinfo
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import requests

from .config import EmailConfig


class Emailer:
    def __init__(self, config: EmailConfig) -> None:
        self.config = config
        self.api_key = os.getenv("RESEND_API_KEY")

    def build_subject(self, now: datetime | None = None, timezone: str = "Asia/Jerusalem") -> str:
        tz = _safe_zoneinfo(timezone)
        current = now or datetime.now(tz)
        if current.tzinfo is None:
            current = current.replace(tzinfo=tz)
        timestamp = current.strftime("%Y-%m-%d %H:%M")
        return self.config.subject_template.format(timestamp=timestamp)

    def send(self, subject: str | None, html: str) -> None:
        if not self.api_key:
            raise RuntimeError("RESEND_API_KEY is not configured")
        if not self.config.recipients:
            raise RuntimeError("No email recipients configured")

        response = requests.post(
            "https://api.resend.com/emails",
            headers={"Authorization": f"Bearer {self.api_key}"},
            json={
                "from": self.config.from_address,
                "to": self.config.recipients,
                "subject": subject or self.build_subject(),
                "html": html,
            },
            timeout=30,
        )
        response.raise_for_status()


def _safe_zoneinfo(timezone: str) -> tzinfo:
    try:
        return ZoneInfo(timezone)
    except ZoneInfoNotFoundError:
        return UTC
