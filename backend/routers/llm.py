import json
from typing import Optional

from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from services.ollama_client import stream_chat, chat, list_models, is_ollama_running

router = APIRouter()

# ── Prompt templates ──────────────────────────────────────────────────────────

_EXPLAIN_PROMPT = """Analyze this coding problem clearly:

1. Restate it in plain English (2-3 sentences)
2. Identify key observations and constraints
3. Walk through one example input/output step by step
4. What questions should you ask yourself before coding?

Problem:
{description}"""

_PATTERN_PROMPT = """Identify the algorithmic pattern(s) for this problem.

Problem:
{description}

Provide:
1. **Primary Pattern** — name and why it applies (2-3 sentences)
2. **Secondary Patterns** — any supporting patterns
3. **Key Insight** — the single most important realization
4. **Approach Sketch** — 4-6 step pseudocode outline
5. **Common Mistakes** — 2-3 pitfalls to avoid
6. **Complexity** — time and space

Be specific about WHY the pattern fits this problem."""

_HINT_PROMPT = """The student is stuck on this problem. Give ONE helpful hint without solving it.

Problem:
{description}

Student's code:
```{language}
{code}
```

Student's question: {question}

Give a single guiding question or observation. Do NOT give the solution."""

_REVIEW_PROMPT = """Review this solution critically:

Problem:
{description}

Solution:
```{language}
{code}
```

Provide:
1. **Correctness** — does it handle all cases?
2. **Time Complexity** — O(?) with explanation
3. **Space Complexity** — O(?) with explanation
4. **Edge Cases** — any missed?
5. **Improvements** — one concrete optimization
6. **Verdict** — Optimal / Acceptable / Needs Work"""

_VISUALIZE_PROMPT = """Generate a step-by-step visualization for this coding problem.

Problem:
{description}

Pattern: {pattern}

Create a JSON array of steps showing how the algorithm works on a sample input.
Use this format based on the data structure:

For arrays: [{{"step": 1, "desc": "...", "array": [1,2,3], "pointers": {{"left": 0, "right": 2}}, "highlight": [0,2]}}]
For trees: [{{"step": 1, "desc": "...", "root": {{"val": 1, "left": {{"val": 2}}, "right": null}}, "highlight_vals": [1]}}]
For graphs: [{{"step": 1, "desc": "...", "nodes": [0,1,2], "edges": [[0,1],[1,2]], "visited": [0], "queue": [1]}}]

Return ONLY valid JSON, no other text."""

_ERROR_PROMPT = """Help the student learn from their mistake:

Problem: {description}
Error type: {error_type}
What went wrong: {error_description}

Explain:
1. Why this error occurs (conceptually)
2. A rule/pattern to remember to avoid it
3. A minimal test case that would catch it next time"""


def _build_messages(user_content: str, history: list[dict] = None) -> list[dict]:
    msgs = []
    if history:
        msgs.extend(history[-10:])  # cap context
    msgs.append({"role": "user", "content": user_content})
    return msgs


class StreamRequest(BaseModel):
    action: str  # explain | pattern | hint | review | visualize | error | chat
    problem_description: str = ""
    code: str = ""
    language: str = "python"
    question: str = ""
    error_type: str = ""
    error_description: str = ""
    pattern: str = ""
    history: list[dict] = []
    model: str = "llama3.2"


@router.post("/stream")
async def stream(req: StreamRequest):
    action = req.action

    if action == "explain":
        content = _EXPLAIN_PROMPT.format(description=req.problem_description)
    elif action == "pattern":
        content = _PATTERN_PROMPT.format(description=req.problem_description)
    elif action == "hint":
        content = _HINT_PROMPT.format(
            description=req.problem_description,
            language=req.language,
            code=req.code or "(no code yet)",
            question=req.question or "I'm not sure where to start",
        )
    elif action == "review":
        content = _REVIEW_PROMPT.format(
            description=req.problem_description,
            language=req.language,
            code=req.code or "(no code yet)",
        )
    elif action == "visualize":
        content = _VISUALIZE_PROMPT.format(
            description=req.problem_description,
            pattern=req.pattern or "unknown",
        )
    elif action == "error":
        content = _ERROR_PROMPT.format(
            description=req.problem_description,
            error_type=req.error_type,
            error_description=req.error_description,
        )
    else:  # "chat"
        content = req.question or req.problem_description

    messages = _build_messages(content, req.history if action == "chat" else None)

    async def event_generator():
        try:
            async for token in stream_chat(messages, model=req.model):
                data = json.dumps({"token": token})
                yield f"data: {data}\n\n"
        except Exception as e:
            err = json.dumps({"token": f"\n\n**Error:** {e}"})
            yield f"data: {err}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/models")
async def get_models():
    running = await is_ollama_running()
    if not running:
        return {"running": False, "models": []}
    models = await list_models()
    return {"running": True, "models": models}
