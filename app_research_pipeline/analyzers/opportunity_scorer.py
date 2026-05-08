"""Score and rank iOS app opportunities using the LLM + heuristics."""
import json
from datetime import datetime
from typing import Optional

from ..storage.models import Competitor, Opportunity, PainPoint
from ..utils.llm_client import LLMClient
from ..utils.logger import get_logger

logger = get_logger(__name__)

_SCORE_SYSTEM = """You are a serial iOS indie developer and product strategist.
Given a pain point, its supporting evidence, and competitor analysis, evaluate the
opportunity for building a profitable iOS app.

Score each dimension from 0 to 10:
- market_size: How many people have this problem globally? (0=niche, 10=everyone)
- monetization: How easily can you charge for this? (subscription, IAP, paid)
- feasibility: How hard to build as a 1-2 person team in 3-6 months? (0=very hard, 10=easy)
- competition_gap: How much better can you be vs existing apps? (0=no gap, 10=huge gap)
- ios_advantage: Does iOS/Apple Silicon/HealthKit/ARKit/etc. give a unique edge? (0=none, 10=strong)

Then provide:
- overall_score: Weighted average (weights: market_size×0.25, monetization×0.25, competition_gap×0.25, feasibility×0.15, ios_advantage×0.10)
- title: Catchy app name/concept (5 words max)
- proposed_solution: What the app does (2-3 sentences)
- target_audience: Who will use it (specific persona)
- recommended_model: One of freemium|subscription|paid|ads|marketplace
- price_suggestion: e.g. "$2.99/mo or $19.99/yr" or "$4.99 one-time"
- revenue_potential: e.g. "$5K–$50K/yr at 0.1% App Store conversion"
- mvp_features: Top 5 features for v1.0
- risks: Top 3 risks or challenges
- differentiators: Top 3 things that make this app better than competitors

Return a single JSON object with all fields above."""


class OpportunityScorer:
    def __init__(self, llm: LLMClient, score_threshold: float = 5.5):
        self.llm = llm
        self.threshold = score_threshold

    async def score(
        self,
        pain_points: list[PainPoint],
        competitors: list[Competitor],
    ) -> list[Opportunity]:
        if not pain_points:
            return []

        # Build competitor lookup by category
        cat_competitors: dict[str, list[Competitor]] = {}
        for comp in competitors:
            cat_competitors.setdefault(comp.category, []).append(comp)

        opps: list[Opportunity] = []
        for pp in pain_points:
            # Pick up to 3 relevant competitors
            relevant_comps = (
                cat_competitors.get(pp.category, [])
                + cat_competitors.get("General", [])
            )[:3]
            opp = await self._score_one(pp, relevant_comps)
            if opp and opp.overall_score >= self.threshold:
                opps.append(opp)

        # Sort descending by score
        opps.sort(key=lambda o: o.overall_score, reverse=True)
        logger.info(
            "OpportunityScorer: %d opportunities above threshold %.1f",
            len(opps),
            self.threshold,
        )
        return opps

    async def _score_one(
        self,
        pp: PainPoint,
        comps: list[Competitor],
    ) -> Optional[Opportunity]:
        comp_text = ""
        comp_ids: list[int] = []
        for c in comps:
            comp_text += (
                f"\n- {c.app_name} ({c.average_rating:.1f}★, "
                f"{c.rating_count:,} ratings, ${c.price:.2f}): "
                f"gaps={c.opportunity_gap[:200]}"
            )
            if c.id:
                comp_ids.append(c.id)

        prompt = (
            f"Pain Point:\n{pp.description}\n\n"
            f"Category: {pp.category} / {pp.sub_category}\n"
            f"Urgency: {pp.urgency:.1f}/5\n"
            f"Frequency (mentions): {pp.frequency}\n"
            f"Evidence: {pp.raw_text_summary}\n"
            f"Sample quotes:\n"
            + "\n".join(f'  - "{q}"' for q in pp.sample_quotes[:3])
            + f"\n\nExisting Competitors:{comp_text or ' (none found)'}\n\n"
            "Score this as an iOS app opportunity."
        )

        try:
            data = await self.llm.complete_json(_SCORE_SYSTEM, prompt)
        except Exception as exc:
            logger.warning("OpportunityScorer LLM failed for %r: %s", pp.description[:60], exc)
            return None

        if not data or not isinstance(data, dict):
            return None

        scores = {
            "market_size": float(data.get("market_size", 5)),
            "monetization": float(data.get("monetization", 5)),
            "feasibility": float(data.get("feasibility", 5)),
            "competition_gap": float(data.get("competition_gap", 5)),
            "ios_advantage": float(data.get("ios_advantage", 5)),
        }
        overall = (
            scores["market_size"] * 0.25
            + scores["monetization"] * 0.25
            + scores["competition_gap"] * 0.25
            + scores["feasibility"] * 0.15
            + scores["ios_advantage"] * 0.10
        )

        return Opportunity(
            title=data.get("title", pp.sub_category or pp.category),
            problem_statement=pp.description,
            proposed_solution=data.get("proposed_solution", ""),
            target_audience=data.get("target_audience", ""),
            category=pp.category,
            score_market_size=scores["market_size"],
            score_monetization=scores["monetization"],
            score_feasibility=scores["feasibility"],
            score_competition_gap=scores["competition_gap"],
            score_ios_advantage=scores["ios_advantage"],
            overall_score=round(overall, 2),
            recommended_model=data.get("recommended_model", "freemium"),
            price_suggestion=data.get("price_suggestion", ""),
            revenue_potential=data.get("revenue_potential", ""),
            pain_point_ids=[pp.id] if pp.id else [],
            competitor_ids=comp_ids,
            supporting_quotes=pp.sample_quotes[:5],
            mvp_features=data.get("mvp_features", [])[:5],
            risks=data.get("risks", [])[:3],
            differentiators=data.get("differentiators", [])[:3],
            created_at=datetime.utcnow(),
        )
