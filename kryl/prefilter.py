from __future__ import annotations

import re

from kryl.models import RawItem

try:
    from lingua import Language, LanguageDetectorBuilder
except ImportError:
    Language = None
    LanguageDetectorBuilder = None


class PreFilter:
    def __init__(self) -> None:
        # Build language detector for English and Hebrew
        if Language and LanguageDetectorBuilder:
            self.detector = LanguageDetectorBuilder.from_languages(
                Language.ENGLISH, Language.HEBREW
            ).build()
        else:
            self.detector = None
        self.min_length = 30
        
        # Spam/boilerplate patterns (especially for X bot spam)
        self.spam_patterns = [
            re.compile(r"following @\w+ for \w+ weeks, I made", re.IGNORECASE),
            re.compile(r"tried following stock blogger @\w+", re.IGNORECASE),
            re.compile(r"Want to catch daily rising stocks", re.IGNORECASE),
            re.compile(r"Tried following @\w+, and in \w+ weeks", re.IGNORECASE),
            re.compile(r"started following @\w+ a while back", re.IGNORECASE),
            re.compile(r"@\w+ continues to deliver\. Following for", re.IGNORECASE),
            re.compile(r"analysis is sharp and the gains are solid", re.IGNORECASE),
            re.compile(r"stock recommendations are very (strong|professional)", re.IGNORECASE),
        ]

    def filter(self, items: list[RawItem]) -> list[RawItem]:
        filtered = []
        for item in items:
            if self._is_valid(item):
                filtered.append(item)
        return filtered

    def _is_valid(self, item: RawItem) -> bool:
        text = item.content or item.title or ""
        
        # 1. Length check
        if len(text.strip()) < self.min_length:
            return False
            
        # 2. Spam pattern matching
        for pattern in self.spam_patterns:
            if pattern.search(text):
                return False
                
        # 3. Language check
        if self.detector:
            lang = self.detector.detect_language_of(text)
            if lang not in (Language.ENGLISH, Language.HEBREW):
                return False
            
        return True
