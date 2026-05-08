"""
iOS App Research Pipeline — main orchestrator.

Run once:   python -m app_research_pipeline.pipeline
Run daemon: python -m app_research_pipeline.scheduler
"""
import asyncio
import time
from datetime import datetime
from pathlib import Path

import yaml

from .analyzers import (
    CompetitorResearcher,
    MarketAnalyzer,
    OpportunityScorer,
    PainPointExtractor,
)
from .collectors import (
    AppStoreCollector,
    HackerNewsCollector,
    ProductHuntCollector,
    RedditCollector,
    TrendsCollector,
)
from .reports import ReportGenerator
from .storage import Database
from .storage.models import RawItem
from .utils import LLMClient, get_logger

logger = get_logger(__name__)


def load_config(path: str = "config.yaml") -> dict:
    cfg_path = Path(path)
    if not cfg_path.is_absolute():
        cfg_path = Path(__file__).parent / path
    with open(cfg_path) as f:
        return yaml.safe_load(f)


class Pipeline:
    def __init__(self, config: dict):
        self.cfg = config
        self.llm = LLMClient(config["llm"])
        self.db = Database(config["pipeline"]["db_path"])
        self.report_gen = ReportGenerator(
            config["pipeline"]["output_dir"],
            llm_model=config["llm"]["model"],
        )
        self.analysis_cfg = config.get("analysis", {})

    async def run(self):
        run_date = datetime.utcnow().strftime("%Y-%m-%d")
        logger.info("=" * 60)
        logger.info("Pipeline starting — run date: %s", run_date)
        t0 = time.monotonic()

        # 1. Initialize DB
        await self.db.init()

        # 2. Collect data from all sources
        raw_items = await self._collect_all()
        if not raw_items:
            logger.warning("No items collected; aborting run")
            return

        # 3. Persist raw items
        inserted = await self.db.upsert_raw_items(raw_items)
        logger.info("DB: %d new raw items inserted", inserted)

        # Respect max-items-per-run cap
        max_items = self.cfg["pipeline"].get("max_raw_items_per_run", 5000)
        items_to_analyze = raw_items[:max_items]

        # 4. Extract pain points
        extractor = PainPointExtractor(
            self.llm,
            batch_size=self.analysis_cfg.get("batch_size", 20),
        )
        pain_points = await extractor.extract(items_to_analyze)
        if not pain_points:
            logger.warning("No pain points extracted; aborting run")
            return

        # Filter by min mentions
        min_mentions = self.analysis_cfg.get("min_pain_point_mentions", 2)
        pain_points = [pp for pp in pain_points if pp.frequency >= min_mentions]
        logger.info("%d pain points after frequency filter", len(pain_points))

        pp_ids = await self.db.insert_pain_points(pain_points)
        for pp, pid in zip(pain_points, pp_ids):
            pp.id = pid

        # 5. Research competitors
        researcher = CompetitorResearcher(
            self.llm,
            country=self.cfg["sources"]["appstore"].get("country", "us"),
        )
        competitors = await researcher.research(pain_points[:30])  # top 30 pain points
        comp_ids = await self.db.upsert_competitors(competitors)
        for c, cid in zip(competitors, comp_ids):
            c.id = cid

        # 6. Score opportunities
        scorer = OpportunityScorer(
            self.llm,
            score_threshold=self.analysis_cfg.get(
                "opportunity_score_threshold", 5.5
            ),
        )
        opportunities = await scorer.score(pain_points, competitors)

        max_opps = self.analysis_cfg.get("max_opportunities_in_report", 25)
        opportunities = opportunities[:max_opps]
        opp_ids = await self.db.insert_opportunities(opportunities)
        for o, oid in zip(opportunities, opp_ids):
            o.id = oid

        # 7. Market analysis
        analyzer = MarketAnalyzer(self.llm)
        market = await analyzer.analyze(pain_points, opportunities, competitors)

        # 8. Generate report
        report = self.report_gen.generate(
            run_date=run_date,
            opportunities=opportunities,
            competitors=competitors,
            raw_items=raw_items,
            pain_points_count=len(pain_points),
            market_analysis=market,
        )
        self.report_gen.print_summary(report)

        elapsed = time.monotonic() - t0
        logger.info(
            "Pipeline complete in %.1f min | opportunities: %d | report: %s",
            elapsed / 60,
            len(opportunities),
            report.markdown_path,
        )

    async def _collect_all(self) -> list[RawItem]:
        sources_cfg = self.cfg.get("sources", {})
        skip_on_error = self.cfg["pipeline"].get("skip_sources_on_error", True)
        collectors = []

        if sources_cfg.get("reddit", {}).get("enabled", True):
            collectors.append(("Reddit", RedditCollector(sources_cfg["reddit"])))
        if sources_cfg.get("hackernews", {}).get("enabled", True):
            collectors.append(("HackerNews", HackerNewsCollector(sources_cfg["hackernews"])))
        if sources_cfg.get("appstore", {}).get("enabled", True):
            collectors.append(("AppStore", AppStoreCollector(sources_cfg["appstore"])))
        if sources_cfg.get("producthunt", {}).get("enabled", True):
            collectors.append(("ProductHunt", ProductHuntCollector(sources_cfg["producthunt"])))
        if sources_cfg.get("trends", {}).get("enabled", True):
            collectors.append(("Trends", TrendsCollector(sources_cfg["trends"])))

        async def _safe_collect(name: str, collector):
            try:
                logger.info("Collecting from %s...", name)
                items = await collector.collect()
                logger.info("%s: %d items", name, len(items))
                return items
            except Exception as exc:
                logger.error("%s collector failed: %s", name, exc)
                if not skip_on_error:
                    raise
                return []

        results = await asyncio.gather(
            *[_safe_collect(name, col) for name, col in collectors]
        )
        all_items: list[RawItem] = []
        for batch in results:
            all_items.extend(batch)

        logger.info("Total raw items collected: %d", len(all_items))
        return all_items


async def main():
    cfg = load_config()
    pipeline = Pipeline(cfg)
    await pipeline.run()


if __name__ == "__main__":
    asyncio.run(main())
