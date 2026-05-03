from __future__ import annotations

from typing import Protocol

from kryl.models import RawItem


class Collector(Protocol):
    def collect(self) -> list[RawItem]:
        ...

