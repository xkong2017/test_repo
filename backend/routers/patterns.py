from fastapi import APIRouter, HTTPException
from data.patterns import PATTERNS

router = APIRouter()


@router.get("/")
def get_all_patterns():
    return [
        {
            "key": key,
            "name": v["name"],
            "emoji": v.get("emoji", ""),
            "category": v["category"],
            "description": v["description"],
            "complexity": v.get("complexity", {}),
            "examples": v.get("examples", []),
        }
        for key, v in PATTERNS.items()
    ]


@router.get("/{key}")
def get_pattern(key: str):
    pattern = PATTERNS.get(key)
    if not pattern:
        raise HTTPException(404, f"Pattern '{key}' not found")
    return {"key": key, **pattern}
