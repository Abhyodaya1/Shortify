"""Live YouTube Trend & Search Autocomplete Signal Service.
Fetches real-time YouTube Search autocomplete queries for a clip's entities and topic
with zero API quota cost, TTL caching, and graceful offline fallback.
"""

from __future__ import annotations
import re
import time
import json
import logging
from typing import List, Dict, Any, Optional, Tuple
import httpx

logger = logging.getLogger("trend_signal_service")

YOUTUBE_SUGGEST_URL = "https://suggestqueries.google.com/complete/search"

_STOP_WORDS = {
    "the", "and", "for", "with", "from", "this", "that", "there", "about", "would",
    "could", "should", "their", "where", "which", "being", "having", "these", "those",
    "because", "every", "really", "going", "doing", "full", "version", "video",
    "shorts", "clip", "official", "watch", "right", "now", "how", "what", "why",
    "when", "just", "like", "you", "your", "are", "was", "were", "have", "has",
}


class TrendSignalService:
    """Fetches and caches live YouTube Search autocomplete suggestions."""

    _cache: Dict[str, Tuple[float, List[str]]] = {}
    CACHE_TTL_SEC = 900.0  # 15 minutes
    REQUEST_TIMEOUT_SEC = 2.5

    @classmethod
    def clear_cache(cls) -> None:
        cls._cache.clear()

    @classmethod
    def extract_seed_queries(
        cls,
        video_title: str = "",
        central_idea: str = "",
        transcript: str = "",
        max_seeds: int = 3,
    ) -> List[str]:
        """Builds 1-3 concise search seed queries from video title, central idea, and transcript."""
        seeds: List[str] = []

        def _clean_phrase(raw: str) -> str:
            cleaned = re.sub(r"[\|\[\]\(\)\#\@]+", " ", raw or "")
            cleaned = re.sub(r"\s+", " ", cleaned).strip()
            return cleaned

        if video_title:
            vt = _clean_phrase(video_title)
            words = [w for w in vt.split() if len(w) > 1 or w.isdigit()]
            if words:
                seeds.append(" ".join(words[:4]))

        if central_idea:
            ci = _clean_phrase(central_idea)
            words = [w for w in ci.split() if len(w) > 1 or w.isdigit()]
            if words:
                candidate = " ".join(words[:4])
                if candidate.lower() not in {s.lower() for s in seeds}:
                    seeds.append(candidate)

        if len(seeds) < max_seeds and transcript:
            # Extract top capitalized/meaningful terms from transcript
            tokens = re.findall(r"\b[A-Za-z0-9'-]{3,}\b", transcript[:500])
            meaningful = []
            seen_tok = set()
            for tok in tokens:
                low = tok.lower()
                if low not in _STOP_WORDS and low not in seen_tok:
                    seen_tok.add(low)
                    meaningful.append(tok)
                if len(meaningful) >= 3:
                    break
            if meaningful:
                candidate = " ".join(meaningful)
                if candidate.lower() not in {s.lower() for s in seeds}:
                    seeds.append(candidate)

        return seeds[:max_seeds]

    @classmethod
    def parse_suggest_response(cls, raw_text: str) -> List[str]:
        """Parses YouTube suggestqueries response (JSON array from client=firefox or JSONP)."""
        if not raw_text:
            return []
        text = raw_text.strip()
        try:
            data = json.loads(text)
            if isinstance(data, list) and len(data) >= 2 and isinstance(data[1], list):
                results = []
                for item in data[1]:
                    if isinstance(item, str):
                        results.append(item.strip())
                    elif isinstance(item, list) and item and isinstance(item[0], str):
                        results.append(item[0].strip())
                return [r for r in results if r]
        except Exception:
            pass

        # Fallback JSONP extraction: window.google.ac.h([...])
        match = re.search(r"\((\[.*\])\)\s*;?\s*$", text, re.DOTALL)
        if match:
            try:
                data = json.loads(match.group(1))
                if isinstance(data, list) and len(data) >= 2 and isinstance(data[1], list):
                    return [
                        item[0].strip()
                        for item in data[1]
                        if isinstance(item, list) and item and isinstance(item[0], str)
                    ]
            except Exception:
                pass
        return []

    @classmethod
    def fetch_youtube_autocomplete(cls, query: str, max_results: int = 8) -> List[str]:
        """Fetches live YouTube search autocomplete suggestions for a single query.
        Uses a 15-minute in-memory TTL cache and fails gracefully offline.
        """
        q = re.sub(r"\s+", " ", (query or "").strip())
        if not q or len(q) < 2:
            return []

        cache_key = q.lower()
        now = time.monotonic()
        cached = cls._cache.get(cache_key)
        if cached and (now - cached[0]) < cls.CACHE_TTL_SEC:
            return cached[1][:max_results]

        suggestions: List[str] = []
        try:
            with httpx.Client(timeout=cls.REQUEST_TIMEOUT_SEC) as client:
                resp = client.get(
                    YOUTUBE_SUGGEST_URL,
                    params={"client": "firefox", "ds": "yt", "q": q, "hl": "en"},
                    headers={"User-Agent": "Mozilla/5.0"},
                )
                if resp.status_code == 200:
                    suggestions = cls.parse_suggest_response(resp.text)
        except Exception as e:
            logger.debug(f"YouTube autocomplete offline/skipped for '{q}': {e}")
            suggestions = []

        if suggestions:
            cls._cache[cache_key] = (now, suggestions)
        return suggestions[:max_results]

    @classmethod
    def get_trending_queries(
        cls,
        video_title: str = "",
        central_idea: str = "",
        transcript: str = "",
        max_queries: int = 10,
    ) -> Dict[str, Any]:
        """Resolves seed queries and aggregates deduplicated live YouTube trend suggestions."""
        seeds = cls.extract_seed_queries(video_title, central_idea, transcript)
        collected: List[str] = []
        seen = set()

        for seed in seeds:
            hits = cls.fetch_youtube_autocomplete(seed, max_results=6)
            for h in hits:
                clean_h = h.replace("#", "").strip()
                low = clean_h.lower()
                if clean_h and low not in seen:
                    seen.add(low)
                    collected.append(clean_h)
                if len(collected) >= max_queries:
                    break
            if len(collected) >= max_queries:
                break

        return {
            "seed_queries": seeds,
            "trending_queries": collected[:max_queries],
            "source": "youtube_autocomplete" if collected else "offline_fallback",
        }
