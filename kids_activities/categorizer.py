"""Uses Claude (claude-sonnet-4-6) with prompt caching to categorize
and enrich raw activity dicts scraped from various sources.
"""

import json
import logging
from typing import Any

import anthropic

from kids_activities.config import CATEGORIES, CATEGORY_DESCRIPTIONS, config

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = f"""You are an expert at categorizing kids activities near Research Triangle Park, NC.

## Categories
{json.dumps(CATEGORY_DESCRIPTIONS, indent=2)}

## Task
Given an activity's title, description, address, and any other available info, return a single JSON object with these fields:

- "category"    : (string) one of the category names listed above — choose the best fit
- "subcategory" : (string) a specific subcategory, e.g. "Soccer", "Ballet", "Python Programming", "Pottery"
- "age_min"     : (integer or null) minimum recommended age in years; null if not specified
- "age_max"     : (integer or null) maximum recommended age in years; null if not specified; use 17 for teen programs
- "price"       : (string) best price description, e.g. "Free", "$15/session", "$200/month"; keep the original if provided
- "schedule"    : (string) when it happens, e.g. "Weekdays 3–5 pm", "Saturdays 10 am–12 pm"; keep original if provided
- "summary"     : (string) 1–2 sentence parent-friendly description of the activity

Respond with ONLY valid JSON — no markdown fences, no commentary."""


class Categorizer:
    def __init__(self):
        self.client = anthropic.Anthropic(api_key=config.anthropic_api_key)

    def categorize(self, activities: list[dict]) -> list[dict]:
        """Return activities enriched with category, subcategory, age range, etc."""
        enriched = []
        for i, activity in enumerate(activities, 1):
            logger.info(
                "Categorizing %d/%d: %s", i, len(activities), activity.get("title", "?")
            )
            try:
                extra = self._categorize_one(activity)
                enriched.append({**activity, **extra})
            except Exception as exc:
                logger.warning("Categorization failed for '%s': %s", activity.get("title"), exc)
                enriched.append({**activity, "category": "Special Programs"})
        return enriched

    def _categorize_one(self, activity: dict) -> dict[str, Any]:
        user_content = (
            f"Title: {activity.get('title', '')}\n"
            f"Description: {activity.get('description', '')}\n"
            f"Address: {activity.get('address', '')}\n"
            f"Price: {activity.get('price', '')}\n"
            f"Schedule: {activity.get('schedule', '')}\n"
        )

        response = self.client.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=512,
            system=[
                {
                    "type": "text",
                    "text": _SYSTEM_PROMPT,
                    # Cache the large system prompt — reused for every activity in the batch
                    "cache_control": {"type": "ephemeral"},
                }
            ],
            messages=[{"role": "user", "content": user_content}],
        )

        text = response.content[0].text.strip()
        data = json.loads(text)

        # Ensure category is one of the known values
        if data.get("category") not in CATEGORIES:
            data["category"] = _best_match(data.get("category", ""), CATEGORIES)

        return {
            "category": data.get("category", "Special Programs"),
            "subcategory": data.get("subcategory", ""),
            "age_min": _to_int(data.get("age_min")),
            "age_max": _to_int(data.get("age_max")),
            "price": data.get("price") or activity.get("price", ""),
            "schedule": data.get("schedule") or activity.get("schedule", ""),
            "description": data.get("summary") or activity.get("description", ""),
        }


def _to_int(val: Any) -> int | None:
    try:
        return int(val) if val is not None else None
    except (TypeError, ValueError):
        return None


def _best_match(raw: str, options: list[str]) -> str:
    """Return the closest category by simple keyword overlap, defaulting to last option."""
    raw_lower = raw.lower()
    for opt in options:
        if any(word in raw_lower for word in opt.lower().split()):
            return opt
    return options[-1]
