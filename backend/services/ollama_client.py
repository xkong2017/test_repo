import json
from typing import AsyncGenerator

import httpx

OLLAMA_BASE = "http://localhost:11434"
DEFAULT_MODEL = "llama3.2"

SYSTEM_PROMPT = """You are CodeLearn AI, an expert coding tutor specializing in data structures and algorithms (DSA).

Teaching principles:
- Guide students toward solutions rather than handing them over immediately
- Use the Socratic method — ask probing questions to spark thinking
- Explain the "why" behind every pattern and approach
- Connect new problems to known patterns the student has already seen
- Be encouraging and precise; never condescending

When you analyze a problem always address:
1. Core algorithmic pattern and why it applies
2. Key constraints and edge cases to watch for
3. Optimal time/space complexity

Use markdown for all responses. Wrap all code in fenced code blocks with the language tag."""


async def stream_chat(
    messages: list[dict],
    model: str = DEFAULT_MODEL,
) -> AsyncGenerator[str, None]:
    payload = {
        "model": model,
        "messages": [{"role": "system", "content": SYSTEM_PROMPT}] + messages,
        "stream": True,
    }
    async with httpx.AsyncClient(timeout=120) as client:
        async with client.stream("POST", f"{OLLAMA_BASE}/api/chat", json=payload) as resp:
            resp.raise_for_status()
            async for line in resp.aiter_lines():
                if line:
                    data = json.loads(line)
                    if not data.get("done"):
                        content = data.get("message", {}).get("content", "")
                        if content:
                            yield content


async def chat(messages: list[dict], model: str = DEFAULT_MODEL) -> str:
    payload = {
        "model": model,
        "messages": [{"role": "system", "content": SYSTEM_PROMPT}] + messages,
        "stream": False,
    }
    async with httpx.AsyncClient(timeout=120) as client:
        resp = await client.post(f"{OLLAMA_BASE}/api/chat", json=payload)
        resp.raise_for_status()
        return resp.json().get("message", {}).get("content", "")


async def list_models() -> list[str]:
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            resp = await client.get(f"{OLLAMA_BASE}/api/tags")
            return [m["name"] for m in resp.json().get("models", [])]
    except Exception:
        return []


async def is_ollama_running() -> bool:
    try:
        async with httpx.AsyncClient(timeout=3) as client:
            await client.get(f"{OLLAMA_BASE}/api/tags")
            return True
    except Exception:
        return False
