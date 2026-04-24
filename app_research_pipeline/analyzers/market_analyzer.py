"""High-level market analysis: trending categories, key insights, executive summary."""
import json
from typing import Any

from ..storage.models import Opportunity, PainPoint, Competitor
from ..utils.llm_client import LLMClient
from ..utils.logger import get_logger

logger = get_logger(__name__)

_INSIGHTS_SYSTEM = """You are an iOS App Store market strategist.
Given today's research data, produce a concise strategic analysis.

Return a JSON object with:
{
  "trending_categories": ["category1", "category2", ...],   // top 5 hot categories
  "key_insights": [
    "Insight 1 with specific data point",
    "Insight 2 with specific data point",
    ...
  ],  // 5-7 actionable insights for an indie iOS developer
  "best_opportunity_summary": "2-paragraph narrative about the single best opportunity today",
  "market_macro_trends": ["trend1", "trend2", ...],   // 3 broad trends shaping app needs
  "avoid_these": ["oversaturated niche 1", "oversaturated niche 2"]   // 3 crowded spaces to avoid
}"""


class MarketAnalyzer:
    def __init__(self, llm: LLMClient):
        self.llm = llm

    async def analyze(
        self,
        pain_points: list[PainPoint],
        opportunities: list[Opportunity],
        competitors: list[Competitor],
    ) -> dict[str, Any]:
        if not opportunities:
            return {
                "trending_categories": [],
                "key_insights": ["Insufficient data collected today."],
                "best_opportunity_summary": "",
                "market_macro_trends": [],
                "avoid_these": [],
            }

        # Build a compact summary for the LLM
        opp_summary = []
        for o in opportunities[:15]:
            opp_summary.append(
                {
                    "title": o.title,
                    "category": o.category,
                    "score": o.overall_score,
                    "model": o.recommended_model,
                    "revenue": o.revenue_potential,
                    "market_size_score": o.score_market_size,
                    "competition_gap_score": o.score_competition_gap,
                }
            )

        pp_categories = {}
        for pp in pain_points:
            pp_categories[pp.category] = pp_categories.get(pp.category, 0) + pp.frequency

        comp_summary = [
            {
                "name": c.app_name,
                "category": c.category,
                "rating": c.average_rating,
                "ratings": c.rating_count,
                "gap": c.opportunity_gap[:150],
            }
            for c in sorted(competitors, key=lambda x: x.rating_count, reverse=True)[:10]
        ]

        prompt = (
            f"Today's research summary:\n\n"
            f"Top opportunities (scored):\n{json.dumps(opp_summary, indent=2)}\n\n"
            f"Pain point category frequencies: {json.dumps(pp_categories)}\n\n"
            f"Top competitor apps analyzed:\n{json.dumps(comp_summary, indent=2)}\n\n"
            "Produce strategic market insights for an iOS indie developer."
        )

        try:
            result = await self.llm.complete_json(_INSIGHTS_SYSTEM, prompt)
            if isinstance(result, dict):
                logger.info("Market analysis complete")
                return result
        except Exception as exc:
            logger.warning("Market analysis LLM failed: %s", exc)

        # Fallback: derive from data
        top_cats = sorted(
            pp_categories, key=lambda c: pp_categories[c], reverse=True
        )[:5]
        return {
            "trending_categories": top_cats,
            "key_insights": [
                f"Top category by pain point frequency: {top_cats[0] if top_cats else 'Unknown'}",
                f"{len(pain_points)} distinct pain points identified across {len(set(p.category for p in pain_points))} categories",
                f"Best scored opportunity: {opportunities[0].title} ({opportunities[0].overall_score:.1f}/10)" if opportunities else "N/A",
            ],
            "best_opportunity_summary": opportunities[0].proposed_solution if opportunities else "",
            "market_macro_trends": [],
            "avoid_these": [],
        }
