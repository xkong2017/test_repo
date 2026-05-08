"""Product Hunt collector — GraphQL API (with token) or RSS fallback."""
import asyncio
from datetime import datetime, timedelta, timezone

import httpx

from ..storage.models import RawItem, Source
from ..utils.logger import get_logger
from ..utils.rate_limiter import RateLimiter

logger = get_logger(__name__)

_GQL_URL = "https://api.producthunt.com/v2/api/graphql"
_RSS_URL = "https://www.producthunt.com/feed"

_GQL_QUERY = """
query($after: String, $postedAfter: DateTime) {
  posts(order: VOTES, after: $after, postedAfter: $postedAfter) {
    edges {
      node {
        id
        name
        tagline
        description
        votesCount
        createdAt
        url
        website
        topics { edges { node { name } } }
        comments(first: 10) {
          edges { node { body } }
        }
      }
    }
    pageInfo { hasNextPage endCursor }
  }
}
"""


class ProductHuntCollector:
    def __init__(self, cfg: dict):
        self.api_token: str = cfg.get("api_token", "")
        self.days_back: int = cfg.get("days_back", 7)
        self.min_upvotes: int = cfg.get("min_upvotes", 50)
        self.topics: list[str] = cfg.get("topics", [])
        self._limiter = RateLimiter(calls_per_minute=20)

    async def collect(self) -> list[RawItem]:
        if self.api_token:
            return await self._collect_graphql()
        return await self._collect_rss()

    # ------------------------------------------------------------------ #
    # GraphQL path (requires API token)
    # ------------------------------------------------------------------ #
    async def _collect_graphql(self) -> list[RawItem]:
        since = (
            datetime.utcnow() - timedelta(days=self.days_back)
        ).strftime("%Y-%m-%dT00:00:00Z")
        headers = {
            "Authorization": f"Bearer {self.api_token}",
            "Content-Type": "application/json",
        }
        items: list[RawItem] = []
        cursor: str | None = None

        async with httpx.AsyncClient(timeout=30) as client:
            while True:
                await self._limiter.acquire()
                variables = {"postedAfter": since}
                if cursor:
                    variables["after"] = cursor
                try:
                    resp = await client.post(
                        _GQL_URL,
                        json={"query": _GQL_QUERY, "variables": variables},
                        headers=headers,
                    )
                    resp.raise_for_status()
                    data = resp.json().get("data", {}).get("posts", {})
                    edges = data.get("edges", [])
                    for edge in edges:
                        node = edge.get("node", {})
                        if node.get("votesCount", 0) < self.min_upvotes:
                            continue
                        item = self._node_to_item(node)
                        if item:
                            items.append(item)
                    page = data.get("pageInfo", {})
                    if not page.get("hasNextPage"):
                        break
                    cursor = page.get("endCursor")
                except Exception as exc:
                    logger.warning("ProductHunt GraphQL failed: %s", exc)
                    break

        logger.info("ProductHunt (GraphQL) collected %d items", len(items))
        return items

    # ------------------------------------------------------------------ #
    # RSS fallback (no auth needed)
    # ------------------------------------------------------------------ #
    async def _collect_rss(self) -> list[RawItem]:
        try:
            from bs4 import BeautifulSoup
        except ImportError:
            logger.warning("beautifulsoup4 not installed; skipping ProductHunt RSS")
            return []

        async with httpx.AsyncClient(timeout=20) as client:
            try:
                await self._limiter.acquire()
                resp = await client.get(_RSS_URL)
                resp.raise_for_status()
                soup = BeautifulSoup(resp.text, "xml")
                items: list[RawItem] = []
                for entry in soup.find_all("item")[:50]:
                    title = (entry.find("title") or {}).get_text(strip=True)
                    desc = (entry.find("description") or {}).get_text(strip=True)
                    link = (entry.find("link") or {}).get_text(strip=True)
                    pub = (entry.find("pubDate") or {}).get_text(strip=True)
                    if not title:
                        continue
                    try:
                        from email.utils import parsedate_to_datetime
                        created = parsedate_to_datetime(pub).replace(tzinfo=None)
                    except Exception:
                        created = datetime.utcnow()
                    source_id = link.split("/")[-1] or title[:40]
                    items.append(
                        RawItem(
                            source=Source.PRODUCTHUNT,
                            source_id=source_id,
                            url=link,
                            title=title,
                            body=desc[:4000],
                            author="",
                            score=0,
                            created_at=created,
                            metadata={"via": "rss"},
                        )
                    )
                logger.info("ProductHunt (RSS) collected %d items", len(items))
                return items
            except Exception as exc:
                logger.warning("ProductHunt RSS failed: %s", exc)
                return []

    @staticmethod
    def _node_to_item(node: dict) -> RawItem | None:
        name = node.get("name", "")
        tagline = node.get("tagline", "")
        desc = node.get("description", "") or ""
        comments = " | ".join(
            e["node"]["body"]
            for e in node.get("comments", {}).get("edges", [])
            if e.get("node", {}).get("body")
        )
        body = f"{tagline}\n\n{desc}\n\nComments: {comments}"
        created_raw = node.get("createdAt", "")
        try:
            created = datetime.fromisoformat(
                created_raw.replace("Z", "+00:00")
            ).replace(tzinfo=None)
        except Exception:
            created = datetime.utcnow()
        topics = [
            e["node"]["name"]
            for e in node.get("topics", {}).get("edges", [])
        ]
        return RawItem(
            source=Source.PRODUCTHUNT,
            source_id=str(node.get("id", "")),
            url=node.get("url", ""),
            title=name,
            body=body[:4000],
            author="",
            score=node.get("votesCount", 0),
            created_at=created,
            metadata={"topics": topics, "website": node.get("website", "")},
        )
