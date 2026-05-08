"""Research existing iOS apps competing in a pain-point space."""
import asyncio
from datetime import datetime
from typing import Optional

import httpx

from ..storage.models import Competitor, PainPoint
from ..utils.llm_client import LLMClient
from ..utils.logger import get_logger
from ..utils.rate_limiter import RateLimiter

logger = get_logger(__name__)

_ITUNES_SEARCH = "https://itunes.apple.com/search"
_REVIEWS_RSS = (
    "https://itunes.apple.com/rss/customerreviews/page=1/id={app_id}/sortby=mostrecent/json"
)

_ANALYSIS_SYSTEM = """You are an iOS app competitive analyst. Given an app's metadata
and low-star reviews, identify:
1. What the app does well (strengths)
2. Specific weaknesses users complain about (from 1-3 star reviews)
3. The biggest gap / unaddressed problem
4. Rough monthly revenue estimate based on rating count and price

Return a single JSON object:
{
  "strengths": ["strength1", "strength2"],
  "weaknesses": ["weakness1", "weakness2", "weakness3"],
  "opportunity_gap": "What a better app could do that this one doesn't",
  "monthly_revenue_estimate": "$X–$Y (methodology: ...)"
}"""


class CompetitorResearcher:
    def __init__(self, llm: LLMClient, country: str = "us"):
        self.llm = llm
        self.country = country
        self._limiter = RateLimiter(calls_per_minute=40)

    async def research(
        self, pain_points: list[PainPoint]
    ) -> list[Competitor]:
        """For each pain point, find and analyze top competing apps."""
        competitors: dict[str, Competitor] = {}  # keyed by app_id

        async with httpx.AsyncClient(timeout=30, follow_redirects=True) as client:
            sem = asyncio.Semaphore(4)

            async def _process_pp(pp: PainPoint):
                async with sem:
                    apps = await self._search_apps(
                        client, pp.description, pp.category
                    )
                    for app in apps[:5]:  # top 5 per pain point
                        app_id = str(app.get("trackId", ""))
                        if not app_id or app_id in competitors:
                            continue
                        comp = await self._analyze_app(client, app, pp.category)
                        if comp:
                            competitors[app_id] = comp

            await asyncio.gather(*[_process_pp(pp) for pp in pain_points])

        result = list(competitors.values())
        logger.info("CompetitorResearcher analyzed %d apps", len(result))
        return result

    async def _search_apps(
        self,
        client: httpx.AsyncClient,
        query: str,
        category: str,
    ) -> list[dict]:
        # Build a focused search query
        search_q = f"{category} {query[:60]}"
        params = {
            "term": search_q,
            "country": self.country,
            "entity": "software",
            "limit": 10,
        }
        try:
            await self._limiter.acquire()
            resp = await client.get(_ITUNES_SEARCH, params=params)
            resp.raise_for_status()
            results = resp.json().get("results", [])
            # Sort by rating count (popularity proxy)
            results.sort(key=lambda x: x.get("userRatingCount", 0), reverse=True)
            return results
        except Exception as exc:
            logger.debug("Competitor search %r failed: %s", query, exc)
            return []

    async def _analyze_app(
        self,
        client: httpx.AsyncClient,
        app: dict,
        category: str,
    ) -> Optional[Competitor]:
        app_id = str(app.get("trackId", ""))
        app_name = app.get("trackName", "")
        if not app_id or not app_name:
            return None

        # Fetch reviews
        reviews = await self._fetch_reviews(client, app_id)
        low_star_reviews = [
            r for r in reviews if r.get("rating", 5) <= 3
        ]

        review_text = "\n".join(
            f"{r['rating']}★: {r['body'][:300]}"
            for r in low_star_reviews[:15]
        )

        metadata_text = (
            f"App: {app_name}\n"
            f"Category: {app.get('primaryGenreName', category)}\n"
            f"Rating: {app.get('averageUserRating', 0):.1f} "
            f"({app.get('userRatingCount', 0):,} ratings)\n"
            f"Price: ${app.get('price', 0):.2f}\n"
            f"Description: {(app.get('description') or '')[:500]}\n\n"
            f"Low-star reviews:\n{review_text or '(no reviews fetched)'}"
        )

        try:
            analysis = await self.llm.complete_json(
                _ANALYSIS_SYSTEM,
                f"Analyze this iOS app and its reviews:\n\n{metadata_text}",
            )
        except Exception as exc:
            logger.debug("LLM analysis for %s failed: %s", app_name, exc)
            analysis = {}

        if analysis is None:
            analysis = {}

        price = float(app.get("price", 0) or 0)
        has_iap = bool(
            app.get("formattedPrice") in ("Free", None)
            and app.get("description", "").lower().find("subscription") >= 0
        )

        return Competitor(
            app_name=app_name,
            app_id=app_id,
            store_url=app.get("trackViewUrl", ""),
            category=app.get("primaryGenreName", category),
            average_rating=float(app.get("averageUserRating", 0) or 0),
            rating_count=int(app.get("userRatingCount", 0) or 0),
            price=price,
            has_iap=has_iap,
            description=(app.get("description") or "")[:1000],
            strengths=analysis.get("strengths", []),
            weaknesses=analysis.get("weaknesses", []),
            opportunity_gap=analysis.get("opportunity_gap", ""),
            monthly_revenue_estimate=analysis.get("monthly_revenue_estimate", "Unknown"),
            fetched_at=datetime.utcnow(),
        )

    async def _fetch_reviews(
        self, client: httpx.AsyncClient, app_id: str
    ) -> list[dict]:
        url = _REVIEWS_RSS.format(app_id=app_id)
        reviews = []
        try:
            await self._limiter.acquire()
            resp = await client.get(url)
            resp.raise_for_status()
            feed = resp.json().get("feed", {})
            entries = feed.get("entry", [])
            for entry in entries:
                if not isinstance(entry, dict):
                    continue

                def _label(key):
                    v = entry.get(key, {})
                    return v.get("label", "") if isinstance(v, dict) else str(v)

                rating_str = _label("im:rating")
                body = _label("content")
                try:
                    rating = int(float(rating_str))
                except (ValueError, TypeError):
                    rating = 3
                if body:
                    reviews.append({"rating": rating, "body": body[:500]})
        except Exception as exc:
            logger.debug("Reviews for %s failed: %s", app_id, exc)
        return reviews
