from typing import Optional

import httpx

LEETCODE_PROBLEMS_API = "https://leetcode.com/api/problems/algorithms/"
LEETCODE_GRAPHQL = "https://leetcode.com/graphql"

_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Referer": "https://leetcode.com",
    "Content-Type": "application/json",
}

_QUESTION_QUERY = """
query getQuestionDetail($titleSlug: String!) {
  question(titleSlug: $titleSlug) {
    questionId
    title
    titleSlug
    content
    difficulty
    topicTags { name }
    exampleTestcases
    codeSnippets { lang langSlug code }
    hints
  }
}
"""


async def _get_slug_for_number(number: int) -> Optional[str]:
    async with httpx.AsyncClient(headers=_HEADERS, timeout=30) as client:
        resp = await client.get(LEETCODE_PROBLEMS_API)
        resp.raise_for_status()
        for item in resp.json().get("stat_status_pairs", []):
            if item["stat"]["frontend_question_id"] == number:
                return item["stat"]["question__title_slug"]
    return None


async def get_problem_by_number(number: int) -> Optional[dict]:
    slug = await _get_slug_for_number(number)
    if not slug:
        return None
    return await get_problem_by_slug(slug)


async def get_problem_by_slug(slug: str) -> Optional[dict]:
    async with httpx.AsyncClient(headers=_HEADERS, timeout=30) as client:
        resp = await client.post(
            LEETCODE_GRAPHQL,
            json={"query": _QUESTION_QUERY, "variables": {"titleSlug": slug}},
        )
        resp.raise_for_status()
        return resp.json().get("data", {}).get("question")
