"""Hacker News collector via Algolia Search API (no auth required)."""
import asyncio
from datetime import datetime, timezone

import httpx

from ..storage.models import RawItem, Source
from ..utils.logger import get_logger
from ..utils.rate_limiter import RateLimiter

logger = get_logger(__name__)

_ALGOLIA = "https://hn.algolia.com/api/v1"


class HackerNewsCollector:
    def __init__(self, cfg: dict):
        self.search_terms: list[str] = cfg.get("search_terms", [])
        self.story_types: list[str] = cfg.get(
            "story_types", ["ask_hn", "show_hn", "story"]
        )
        self.results_per_query: int = cfg.get("results_per_query", 100)
        self._limiter = RateLimiter(calls_per_minute=60)

    async def collect(self) -> list[RawItem]:
        items: list[RawItem] = []
        async with httpx.AsyncClient(timeout=20) as client:
            for term in self.search_terms:
                for stype in self.story_types:
                    batch = await self._search(client, term, stype)
                    items.extend(batch)
                    await asyncio.sleep(0.3)

            # Extra: explicitly fetch Ask HN threads about mobile/iOS
            ask_batch = await self._search(client, "iOS app idea", "ask_hn")
            items.extend(ask_batch)

        seen: set[str] = set()
        unique = []
        for item in items:
            if item.source_id not in seen:
                seen.add(item.source_id)
                unique.append(item)

        logger.info("HackerNews collected %d unique items", len(unique))
        return unique

    async def _search(
        self, client: httpx.AsyncClient, query: str, tags: str
    ) -> list[RawItem]:
        url = f"{_ALGOLIA}/search"
        params = {
            "query": query,
            "tags": tags,
            "hitsPerPage": min(self.results_per_query, 1000),
            "attributesToRetrieve": "objectID,title,story_text,comment_text,author,points,created_at,url,num_comments",
        }
        try:
            await self._limiter.acquire()
            resp = await client.get(url, params=params)
            resp.raise_for_status()
            hits = resp.json().get("hits", [])
            return [self._hit_to_item(h) for h in hits if h.get("title") or h.get("comment_text")]
        except Exception as exc:
            logger.warning("HN search %r failed: %s", query, exc)
            return []

    @staticmethod
    def _hit_to_item(h: dict) -> RawItem:
        body = h.get("story_text") or h.get("comment_text") or ""
        created_raw = h.get("created_at", "")
        try:
            created = datetime.fromisoformat(
                created_raw.replace("Z", "+00:00")
            ).replace(tzinfo=None)
        except Exception:
            created = datetime.utcnow()

        obj_id = str(h.get("objectID", ""))
        return RawItem(
            source=Source.HACKERNEWS,
            source_id=obj_id,
            url=f"https://news.ycombinator.com/item?id={obj_id}",
            title=h.get("title") or body[:120],
            body=body[:4000],
            author=h.get("author", ""),
            score=h.get("points") or 0,
            created_at=created,
            metadata={
                "num_comments": h.get("num_comments", 0),
                "external_url": h.get("url", ""),
            },
        )
