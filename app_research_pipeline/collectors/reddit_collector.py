"""Reddit collector — uses public JSON API with optional PRAW upgrade."""
import asyncio
from datetime import datetime, timezone
from typing import Optional

import httpx

from ..storage.models import RawItem, Source
from ..utils.logger import get_logger
from ..utils.rate_limiter import RateLimiter

logger = get_logger(__name__)

_HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; ios_research_bot/1.0; +research)",
    "Accept": "application/json",
}
_BASE = "https://www.reddit.com"


class RedditCollector:
    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.subreddits: list[str] = cfg.get("subreddits", [])
        self.search_terms: list[str] = cfg.get("search_terms", [])
        self.posts_per_sub: int = cfg.get("posts_per_subreddit", 100)
        self.include_comments: bool = cfg.get("include_comments", True)
        self.comments_per_post: int = cfg.get("comments_per_post", 20)
        self._limiter = RateLimiter(calls_per_minute=30)  # be polite

    async def collect(self) -> list[RawItem]:
        items: list[RawItem] = []
        async with httpx.AsyncClient(
            headers=_HEADERS, timeout=30, follow_redirects=True
        ) as client:
            # 1. Hot/new posts per subreddit
            for sub in self.subreddits:
                for sort in ("hot", "new"):
                    batch = await self._fetch_listing(client, sub, sort)
                    items.extend(batch)
                    await asyncio.sleep(1)

            # 2. Search for pain-point keywords across all subreddits
            for term in self.search_terms:
                for sub in self.subreddits:
                    batch = await self._search(client, sub, term)
                    items.extend(batch)
                    await asyncio.sleep(0.5)

        # Deduplicate by source_id
        seen: set[str] = set()
        unique: list[RawItem] = []
        for item in items:
            if item.source_id not in seen:
                seen.add(item.source_id)
                unique.append(item)

        logger.info("Reddit collected %d unique items", len(unique))
        return unique

    async def _fetch_listing(
        self, client: httpx.AsyncClient, sub: str, sort: str
    ) -> list[RawItem]:
        url = f"{_BASE}/r/{sub}/{sort}.json"
        params = {"limit": min(self.posts_per_sub, 100)}
        try:
            await self._limiter.acquire()
            resp = await client.get(url, params=params)
            resp.raise_for_status()
            data = resp.json()
            return self._parse_listing(data, sub)
        except Exception as exc:
            logger.warning("Reddit listing %s/%s failed: %s", sub, sort, exc)
            return []

    async def _search(
        self, client: httpx.AsyncClient, sub: str, query: str
    ) -> list[RawItem]:
        url = f"{_BASE}/r/{sub}/search.json"
        params = {
            "q": query,
            "restrict_sr": "1",
            "sort": "relevance",
            "limit": 50,
            "t": "month",
        }
        try:
            await self._limiter.acquire()
            resp = await client.get(url, params=params)
            resp.raise_for_status()
            data = resp.json()
            return self._parse_listing(data, sub)
        except Exception as exc:
            logger.debug("Reddit search %s/%r failed: %s", sub, query, exc)
            return []

    def _parse_listing(self, data: dict, sub: str) -> list[RawItem]:
        items: list[RawItem] = []
        children = (
            data.get("data", {}).get("children", [])
            if isinstance(data, dict)
            else []
        )
        for child in children:
            p = child.get("data", {})
            if not p or p.get("is_video") or p.get("stickied"):
                continue
            body = (p.get("selftext") or "").strip()
            title = (p.get("title") or "").strip()
            if not title:
                continue
            created = p.get("created_utc")
            items.append(
                RawItem(
                    source=Source.REDDIT,
                    source_id=p.get("id", ""),
                    url=f"https://www.reddit.com{p.get('permalink', '')}",
                    title=title,
                    body=body[:4000],
                    author=p.get("author", ""),
                    score=p.get("score", 0),
                    created_at=datetime.fromtimestamp(
                        created, tz=timezone.utc
                    ).replace(tzinfo=None)
                    if created
                    else datetime.utcnow(),
                    metadata={
                        "subreddit": sub,
                        "num_comments": p.get("num_comments", 0),
                        "upvote_ratio": p.get("upvote_ratio", 0),
                        "flair": p.get("link_flair_text", ""),
                    },
                )
            )
        return items
