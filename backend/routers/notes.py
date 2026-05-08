from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from database import get_db, Note, Problem

router = APIRouter()


class NoteBody(BaseModel):
    content: str


@router.get("/{problem_id}")
def get_notes(problem_id: int, db: Session = Depends(get_db)):
    note = db.query(Note).filter(Note.problem_id == problem_id).first()
    if not note:
        return {"content": "", "updated_at": None}
    return {"content": note.content, "updated_at": note.updated_at.isoformat()}


@router.post("/{problem_id}")
def upsert_note(problem_id: int, body: NoteBody, db: Session = Depends(get_db)):
    if not db.get(Problem, problem_id):
        raise HTTPException(404, "Problem not found")

    note = db.query(Note).filter(Note.problem_id == problem_id).first()
    if note:
        note.content = body.content
        note.updated_at = datetime.utcnow()
    else:
        note = Note(problem_id=problem_id, content=body.content)
        db.add(note)

    db.commit()
    db.refresh(note)
    return {"content": note.content, "updated_at": note.updated_at.isoformat()}
