import json
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session, joinedload

from database import get_db, ReviewCard, Problem, ErrorLog
from services.sm2 import calculate_next_review

router = APIRouter()


class ReviewSubmit(BaseModel):
    problem_id: int
    quality: int  # 1–5


class ErrorLogCreate(BaseModel):
    problem_id: int
    error_type: str
    description: str


@router.get("/due")
def get_due_cards(db: Session = Depends(get_db)):
    cards = (
        db.query(ReviewCard)
        .options(joinedload(ReviewCard.problem))
        .filter(ReviewCard.next_review <= date.today())
        .all()
    )
    return [
        {
            "problem_id": c.problem_id,
            "title": c.problem.title,
            "difficulty": c.problem.difficulty,
            "tags": json.loads(c.problem.tags or "[]"),
            "interval": c.interval,
            "repetitions": c.repetitions,
            "ease_factor": round(c.ease_factor, 2),
            "next_review": c.next_review.isoformat(),
            "last_reviewed": c.last_reviewed.isoformat() if c.last_reviewed else None,
        }
        for c in cards
    ]


@router.get("/stats")
def get_stats(db: Session = Depends(get_db)):
    total = db.query(ReviewCard).count()
    due = db.query(ReviewCard).filter(ReviewCard.next_review <= date.today()).count()
    total_problems = db.query(Problem).count()
    return {
        "total_cards": total,
        "due_today": due,
        "total_problems": total_problems,
    }


@router.post("/submit")
def submit_review(body: ReviewSubmit, db: Session = Depends(get_db)):
    card = db.query(ReviewCard).filter(ReviewCard.problem_id == body.problem_id).first()
    if not card:
        raise HTTPException(404, "Review card not found")

    new_ef, new_interval, new_reps, next_review = calculate_next_review(
        card.ease_factor, card.interval, card.repetitions, body.quality
    )

    card.ease_factor = new_ef
    card.interval = new_interval
    card.repetitions = new_reps
    card.next_review = next_review
    card.last_reviewed = date.today()
    card.total_reviews += 1
    db.commit()

    return {
        "next_review": next_review.isoformat(),
        "interval_days": new_interval,
        "ease_factor": round(new_ef, 2),
        "repetitions": new_reps,
    }


@router.post("/add/{problem_id}")
def add_to_review(problem_id: int, db: Session = Depends(get_db)):
    if not db.get(Problem, problem_id):
        raise HTTPException(404, "Problem not found")
    existing = db.query(ReviewCard).filter(ReviewCard.problem_id == problem_id).first()
    if existing:
        return {"status": "already_exists", "next_review": existing.next_review.isoformat()}
    card = ReviewCard(problem_id=problem_id)
    db.add(card)
    db.commit()
    return {"status": "added", "next_review": date.today().isoformat()}


@router.post("/errors")
def log_error(body: ErrorLogCreate, db: Session = Depends(get_db)):
    if not db.get(Problem, body.problem_id):
        raise HTTPException(404, "Problem not found")
    log = ErrorLog(
        problem_id=body.problem_id,
        error_type=body.error_type,
        description=body.description,
    )
    db.add(log)
    db.commit()
    return {"status": "logged"}


@router.get("/errors/{problem_id}")
def get_errors(problem_id: int, db: Session = Depends(get_db)):
    logs = (
        db.query(ErrorLog)
        .filter(ErrorLog.problem_id == problem_id)
        .order_by(ErrorLog.created_at.desc())
        .all()
    )
    return [
        {
            "id": l.id,
            "error_type": l.error_type,
            "description": l.description,
            "created_at": l.created_at.isoformat(),
        }
        for l in logs
    ]
