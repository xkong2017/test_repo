"""Google Trends collector via pytrends."""
import asyncio
from datetime import datetime
from typing import Optional

from ..storage.models import RawItem, Source
from ..utils.logger import get_logger

logger = get_logger(__name__)


class TrendsCollector:
    def __init__(self, cfg: dict):
        self.geo: str = cfg.get("geo", "US")
        self.timeframe: str = cfg.get("timeframe", "today 3-m")
        self.seed_keywords: list[str] = cfg.get("seed_keywords", [])
        self.related_limit: int = cfg.get("related_queries_limit", 20)

    async def collect(self) -> list[RawItem]:
        try:
            from pytrends.request import TrendReq
        except ImportError:
            logger.warning("pytrends not installed; skipping Google Trends")
            return []

        items: list[RawItem] = []
        loop = asyncio.get_event_loop()

        def _fetch():
            results = []
            pytrends = TrendReq(hl="en-US", tz=360, timeout=(10, 30))
            for kw in self.seed_keywords:
                try:
                    pytrends.build_payload(
                        [kw],
                        cat=0,
                        timeframe=self.timeframe,
                        geo=self.geo,
                    )
                    related = pytrends.related_queries()
                    top_df = related.get(kw, {}).get("top")
                    rising_df = related.get(kw, {}).get("rising")
                    snippets = []
                    if top_df is not None and not top_df.empty:
                        for _, row in top_df.head(self.related_limit).iterrows():
                            snippets.append(
                                f"[TOP] {row.get('query','')} (value={row.get('value','')})"
                            )
                    if rising_df is not None and not rising_df.empty:
                        for _, row in rising_df.head(self.related_limit).iterrows():
                            snippets.append(
                                f"[RISING] {row.get('query','')} (value={row.get('value','')})"
                            )
                    if snippets:
                        results.append(
                            RawItem(
                                source=Source.TRENDS,
                                source_id=f"trends_{kw.replace(' ','_')}_{datetime.utcnow().strftime('%Y%m%d')}",
                                url="https://trends.google.com",
                                title=f"Google Trends: {kw}",
                                body="\n".join(snippets),
                                author="google_trends",
                                score=0,
                                created_at=datetime.utcnow(),
                                metadata={"seed_keyword": kw, "geo": self.geo},
                            )
                        )
                    # Throttle between requests
                    import time; time.sleep(2)
                except Exception as exc:
                    logger.warning("Trends fetch for %r failed: %s", kw, exc)
            return results

        try:
            items = await loop.run_in_executor(None, _fetch)
        except Exception as exc:
            logger.warning("Trends collector error: %s", exc)

        logger.info("Trends collected %d items", len(items))
        return items
