"""Extract and cluster pain points from raw items using the local LLM."""
import json
from datetime import datetime
from typing import Any

from ..storage.models import PainPoint, RawItem
from ..utils.llm_client import LLMClient
from ..utils.logger import get_logger

logger = get_logger(__name__)

_SYSTEM = """You are an expert iOS app market researcher. Your job is to extract
specific, actionable pain points and unmet needs from user-generated content that
could be solved by building an iOS app.

Focus on problems that are:
- Clearly expressed frustrations with existing solutions
- Repeated needs that no app handles well
- Time-consuming manual tasks that could be automated
- Workflow gaps that create friction
- Social/behavioral needs that current apps miss

Return ONLY a JSON array. Each element must have exactly these fields:
{
  "description": "Clear, specific problem statement (1-2 sentences)",
  "category": "Primary iOS app category (e.g. Productivity, Health & Fitness, Finance, Education, Lifestyle)",
  "sub_category": "More specific area (e.g. Time tracking, Sleep monitoring, Budget planning)",
  "urgency": <float 1.0-5.0>,
  "sample_quote": "Exact verbatim excerpt from the text that shows this pain",
  "target_audience": "Who has this problem",
  "existing_solutions_quality": "none|poor|adequate|good",
  "ios_specific": <true if iOS/iPhone/Apple features would especially help, false otherwise>
}

If the text contains no clear pain points, return an empty array []."""

_CLUSTER_SYSTEM = """You are an expert iOS market researcher. You will receive a list
of extracted pain points. Your task is to:
1. Group similar pain points together (same underlying problem)
2. For each cluster, write a clean, consolidated description
3. Sum up frequency and pick the highest urgency

Return a JSON array where each element is:
{
  "description": "Consolidated problem statement",
  "category": "Primary category",
  "sub_category": "Sub-category",
  "urgency": <highest urgency in cluster, float 1-5>,
  "frequency": <number of similar items merged>,
  "sample_quotes": ["quote1", "quote2", "quote3"],
  "sources": ["reddit", "hackernews", ...],
  "raw_text_summary": "2-sentence summary of the evidence"
}"""


class PainPointExtractor:
    def __init__(self, llm: LLMClient, batch_size: int = 20):
        self.llm = llm
        self.batch_size = batch_size

    async def extract(self, items: list[RawItem]) -> list[PainPoint]:
        if not items:
            return []

        logger.info("Extracting pain points from %d raw items", len(items))
        raw_pain_points: list[dict] = []
        item_map: dict[int, RawItem] = {}

        # Build batches
        batches = [
            items[i : i + self.batch_size]
            for i in range(0, len(items), self.batch_size)
        ]

        for batch_idx, batch in enumerate(batches):
            prompt = self._build_extraction_prompt(batch)
            try:
                result = await self.llm.complete_json(_SYSTEM, prompt)
                if isinstance(result, list):
                    # Attach source metadata
                    for pp_dict in result:
                        pp_dict["_item_ids"] = [
                            item.id for item in batch if item.id
                        ]
                        pp_dict["_sources"] = list(
                            {item.source.value for item in batch}
                        )
                    raw_pain_points.extend(result)
            except Exception as exc:
                logger.warning(
                    "Pain point extraction batch %d failed: %s", batch_idx, exc
                )

            logger.debug(
                "Batch %d/%d done, total extracted: %d",
                batch_idx + 1,
                len(batches),
                len(raw_pain_points),
            )

        if not raw_pain_points:
            logger.warning("No pain points extracted")
            return []

        logger.info(
            "Extracted %d raw pain points; clustering...", len(raw_pain_points)
        )
        clustered = await self._cluster(raw_pain_points)
        return clustered

    def _build_extraction_prompt(self, items: list[RawItem]) -> str:
        parts = []
        for item in items:
            text = f"[{item.source.value.upper()}] {item.title}\n{item.body[:800]}"
            parts.append(text.strip())
        joined = "\n\n---\n\n".join(parts)
        return (
            f"Analyze the following {len(items)} pieces of user-generated content "
            f"and extract iOS app pain points:\n\n{joined}"
        )

    async def _cluster(self, raw: list[dict]) -> list[PainPoint]:
        # Feed all extracted pain points back to LLM for clustering
        # Process in chunks if too many
        chunk_size = 50
        all_clusters: list[dict] = []

        for i in range(0, len(raw), chunk_size):
            chunk = raw[i : i + chunk_size]
            prompt = (
                "Cluster these extracted pain points into distinct problems. "
                "Merge duplicates, consolidate wording:\n\n"
                + json.dumps(chunk, ensure_ascii=False)
            )
            try:
                result = await self.llm.complete_json(_CLUSTER_SYSTEM, prompt)
                if isinstance(result, list):
                    all_clusters.extend(result)
            except Exception as exc:
                logger.warning("Clustering chunk %d failed: %s", i, exc)
                # Fall back: convert raw items directly
                for item in chunk:
                    all_clusters.append(
                        {
                            "description": item.get("description", ""),
                            "category": item.get("category", "General"),
                            "sub_category": item.get("sub_category", ""),
                            "urgency": item.get("urgency", 3.0),
                            "frequency": 1,
                            "sample_quotes": [item.get("sample_quote", "")],
                            "sources": item.get("_sources", []),
                            "raw_text_summary": item.get("description", ""),
                        }
                    )

        return [self._dict_to_pain_point(d) for d in all_clusters if d.get("description")]

    @staticmethod
    def _dict_to_pain_point(d: dict) -> PainPoint:
        return PainPoint(
            description=d.get("description", ""),
            category=d.get("category", "General"),
            sub_category=d.get("sub_category", ""),
            urgency=float(d.get("urgency", 3.0)),
            frequency=int(d.get("frequency", 1)),
            sample_quotes=d.get("sample_quotes", [])[:5],
            source_ids=[],
            sources=d.get("sources", []),
            raw_text_summary=d.get("raw_text_summary", ""),
            extracted_at=datetime.utcnow(),
        )
