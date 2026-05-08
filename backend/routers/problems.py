import json
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from pydantic import BaseModel
from sqlalchemy.orm import Session

from database import get_db, Problem, ReviewCard
from services.leetcode_api import get_problem_by_number
from services.pdf_parser import extract_text

router = APIRouter()


class CustomProblemRequest(BaseModel):
    title: str
    description: str
    difficulty: Optional[str] = "Unknown"
    tags: list[str] = []


class LeetCodeRequest(BaseModel):
    number: int


def _serialize(p: Problem) -> dict:
    return {
        "id": p.id,
        "source": p.source,
        "external_id": p.external_id,
        "title": p.title,
        "description": p.description,
        "difficulty": p.difficulty,
        "tags": json.loads(p.tags or "[]"),
        "code_templates": json.loads(p.code_templates or "{}"),
        "pattern": p.pattern,
        "pattern_key": p.pattern_key,
        "hints": json.loads(p.hints or "[]"),
        "created_at": p.created_at.isoformat(),
    }


def _create_review_card(db: Session, problem_id: int):
    from datetime import date
    card = ReviewCard(problem_id=problem_id)
    db.add(card)


@router.get("/")
def list_problems(db: Session = Depends(get_db)):
    problems = db.query(Problem).order_by(Problem.created_at.desc()).all()
    return [_serialize(p) for p in problems]


@router.get("/{problem_id}")
def get_problem(problem_id: int, db: Session = Depends(get_db)):
    p = db.get(Problem, problem_id)
    if not p:
        raise HTTPException(404, "Problem not found")
    return _serialize(p)


@router.post("/leetcode")
async def load_leetcode(req: LeetCodeRequest, db: Session = Depends(get_db)):
    # Check if already loaded
    existing = db.query(Problem).filter(Problem.external_id == str(req.number)).first()
    if existing:
        return _serialize(existing)

    try:
        data = await get_problem_by_number(req.number)
    except Exception as e:
        raise HTTPException(502, f"LeetCode API error: {e}")

    if not data:
        raise HTTPException(404, f"Problem #{req.number} not found on LeetCode")

    # Build code templates from snippets
    templates = {}
    for snippet in data.get("codeSnippets") or []:
        if snippet["langSlug"] in ("python3", "python"):
            templates["python"] = snippet["code"]
        elif snippet["langSlug"] == "javascript":
            templates["javascript"] = snippet["code"]
        elif snippet["langSlug"] == "java":
            templates["java"] = snippet["code"]
        elif snippet["langSlug"] in ("cpp", "c++"):
            templates["cpp"] = snippet["code"]

    problem = Problem(
        source="leetcode",
        external_id=str(req.number),
        title=data.get("title", f"LeetCode #{req.number}"),
        description=data.get("content") or data.get("title", ""),
        difficulty=data.get("difficulty"),
        tags=json.dumps([t["name"] for t in (data.get("topicTags") or [])]),
        code_templates=json.dumps(templates),
        hints=json.dumps(data.get("hints") or []),
    )
    db.add(problem)
    db.flush()
    _create_review_card(db, problem.id)
    db.commit()
    db.refresh(problem)
    return _serialize(problem)


@router.post("/pdf")
async def load_pdf(
    file: UploadFile = File(...),
    title: str = Form(default="Uploaded Problem"),
    db: Session = Depends(get_db),
):
    raw = await file.read()
    try:
        text = extract_text(raw)
    except Exception as e:
        raise HTTPException(400, f"PDF parsing error: {e}")

    problem = Problem(
        source="pdf",
        title=title,
        description=f"<pre style='white-space:pre-wrap'>{text}</pre>",
    )
    db.add(problem)
    db.flush()
    _create_review_card(db, problem.id)
    db.commit()
    db.refresh(problem)
    return _serialize(problem)


@router.post("/custom")
def load_custom(req: CustomProblemRequest, db: Session = Depends(get_db)):
    problem = Problem(
        source="custom",
        title=req.title,
        description=req.description,
        difficulty=req.difficulty,
        tags=json.dumps(req.tags),
    )
    db.add(problem)
    db.flush()
    _create_review_card(db, problem.id)
    db.commit()
    db.refresh(problem)
    return _serialize(problem)


@router.delete("/{problem_id}")
def delete_problem(problem_id: int, db: Session = Depends(get_db)):
    p = db.get(Problem, problem_id)
    if not p:
        raise HTTPException(404, "Problem not found")
    db.delete(p)
    db.commit()
    return {"ok": True}
