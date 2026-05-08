"""App Store collector using public iTunes Search & RSS APIs."""
import asyncio
from datetime import datetime
from typing import Optional

import httpx

from ..storage.models import RawItem, Source
from ..utils.logger import get_logger
from ..utils.rate_limiter import RateLimiter

logger = get_logger(__name__)

_ITUNES_SEARCH = "https://itunes.apple.com/search"
_ITUNES_LOOKUP = "https://itunes.apple.com/lookup"
_TOP_CHARTS = "https://rss.applemarketingtools.com/api/v2/{country}/apps/{chart}/{limit}/apps.json"
_REVIEWS_RSS = "https://itunes.apple.com/rss/customerreviews/page={page}/id={app_id}/sortby=mostrecent/json"


class AppStoreCollector:
    def __init__(self, cfg: dict):
        self.country: str = cfg.get("country", "us")
        self.categories: list[dict] = cfg.get("categories", [])
        self.top_apps_per_cat: int = cfg.get("top_apps_per_category", 50)
        self.reviews_per_app: int = cfg.get("reviews_per_app", 50)
        self.max_rating_to_review: float = cfg.get("max_rating_to_review", 3.5)
        self._limiter = RateLimiter(calls_per_minute=40)

    async def collect(self) -> list[RawItem]:
        items: list[RawItem] = []
        async with httpx.AsyncClient(timeout=30, follow_redirects=True) as client:
            app_ids = await self._get_top_app_ids(client)
            logger.info("AppStore: gathered %d app IDs", len(app_ids))

            # Fetch reviews in batches
            sem = asyncio.Semaphore(5)

            async def _safe_reviews(app_id: str, app_name: str, category: str):
                async with sem:
                    return await self._fetch_reviews(
                        client, app_id, app_name, category
                    )

            tasks = [
                _safe_reviews(aid, name, cat)
                for aid, name, cat in app_ids
            ]
            batches = await asyncio.gather(*tasks, return_exceptions=True)
            for b in batches:
                if isinstance(b, list):
                    items.extend(b)

        logger.info("AppStore collected %d review items", len(items))
        return items

    async def _get_top_app_ids(
        self, client: httpx.AsyncClient
    ) -> list[tuple[str, str, str]]:
        """Return [(app_id, app_name, category_name), ...]."""
        ids: list[tuple[str, str, str]] = []
        seen: set[str] = set()

        for cat in self.categories:
            cat_id = cat.get("id")
            cat_name = cat.get("name", str(cat_id))
            for chart in ("top-free", "top-paid"):
                url = _TOP_CHARTS.format(
                    country=self.country,
                    chart=chart,
                    limit=min(self.top_apps_per_cat, 200),
                )
                params = {"genreId": cat_id}
                try:
                    await self._limiter.acquire()
                    resp = await client.get(url, params=params)
                    resp.raise_for_status()
                    data = resp.json()
                    results = (
                        data.get("feed", {}).get("results", [])
                    )
                    for app in results:
                        app_id = app.get("id")
                        app_name = app.get("name", "")
                        if app_id and app_id not in seen:
                            seen.add(app_id)
                            ids.append((app_id, app_name, cat_name))
                except Exception as exc:
                    logger.debug(
                        "Top chart %s/%s failed: %s", cat_name, chart, exc
                    )
                await asyncio.sleep(0.5)
        return ids

    async def _fetch_reviews(
        self,
        client: httpx.AsyncClient,
        app_id: str,
        app_name: str,
        category: str,
    ) -> list[RawItem]:
        items: list[RawItem] = []
        pages = max(1, self.reviews_per_app // 10)  # ~10 reviews per page

        for page in range(1, pages + 1):
            url = _REVIEWS_RSS.format(page=page, app_id=app_id)
            try:
                await self._limiter.acquire()
                resp = await client.get(url)
                resp.raise_for_status()
                data = resp.json()
                feed = data.get("feed", {})
                entries = feed.get("entry", [])
                if not entries:
                    break
                for entry in entries:
                    if isinstance(entry, dict):
                        item = self._entry_to_item(
                            entry, app_id, app_name, category
                        )
                        if item:
                            items.append(item)
                if len(items) >= self.reviews_per_app:
                    break
                await asyncio.sleep(0.3)
            except Exception as exc:
                logger.debug(
                    "AppStore reviews %s page %d failed: %s", app_id, page, exc
                )
                break

        return items

    @staticmethod
    def _entry_to_item(
        entry: dict, app_id: str, app_name: str, category: str
    ) -> Optional[RawItem]:
        # iTunes review JSON uses {"label": "..."} for text fields
        def _label(key):
            val = entry.get(key, {})
            if isinstance(val, dict):
                return val.get("label", "")
            return str(val) if val else ""

        title = _label("title")
        body = _label("content")
        rating_str = _label("im:rating")
        author = entry.get("author", {}).get("name", {}).get("label", "")
        review_id = _label("id")
        updated = _label("updated")

        try:
            rating = float(rating_str)
        except (ValueError, TypeError):
            rating = 3.0

        try:
            created = datetime.fromisoformat(updated.replace("Z", "+00:00")).replace(
                tzinfo=None
            )
        except Exception:
            created = datetime.utcnow()

        if not body:
            return None

        return RawItem(
            source=Source.APPSTORE,
            source_id=f"{app_id}_{review_id}",
            url=f"https://apps.apple.com/app/id{app_id}",
            title=f"[{rating}★] {app_name}: {title}",
            body=body[:4000],
            author=author,
            score=int(rating),
            created_at=created,
            metadata={
                "app_id": app_id,
                "app_name": app_name,
                "category": category,
                "rating": rating,
            },
        )

    async def search_apps(
        self, client: httpx.AsyncClient, query: str, limit: int = 20
    ) -> list[dict]:
        """Search App Store by keyword — used by CompetitorResearcher."""
        params = {
            "term": query,
            "country": self.country,
            "entity": "software",
            "limit": min(limit, 200),
        }
        try:
            await self._limiter.acquire()
            resp = await client.get(_ITUNES_SEARCH, params=params)
            resp.raise_for_status()
            return resp.json().get("results", [])
        except Exception as exc:
            logger.warning("AppStore search %r failed: %s", query, exc)
            return []
