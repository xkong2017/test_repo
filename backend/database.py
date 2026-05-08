from sqlalchemy import (
    create_engine, Column, Integer, String, Float,
    Text, DateTime, Date, ForeignKey
)
from sqlalchemy.orm import declarative_base, sessionmaker, relationship
from datetime import datetime, date
import os

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "coding_app.db")
DATABASE_URL = f"sqlite:///{DB_PATH}"

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class Problem(Base):
    __tablename__ = "problems"

    id = Column(Integer, primary_key=True, index=True)
    source = Column(String, default="custom")       # leetcode | pdf | custom
    external_id = Column(String, nullable=True)     # LeetCode number
    title = Column(String, nullable=False)
    description = Column(Text, nullable=False)
    difficulty = Column(String, nullable=True)
    tags = Column(Text, default="[]")               # JSON list of strings
    code_templates = Column(Text, default="{}")     # JSON: {python: "...", ...}
    pattern = Column(String, nullable=True)
    pattern_key = Column(String, nullable=True)
    pattern_analysis = Column(Text, nullable=True)  # JSON from LLM
    hints = Column(Text, default="[]")              # JSON list
    created_at = Column(DateTime, default=datetime.utcnow)

    notes = relationship("Note", back_populates="problem", cascade="all, delete-orphan")
    review_card = relationship("ReviewCard", back_populates="problem", uselist=False, cascade="all, delete-orphan")
    error_logs = relationship("ErrorLog", back_populates="problem", cascade="all, delete-orphan")


class Note(Base):
    __tablename__ = "notes"

    id = Column(Integer, primary_key=True, index=True)
    problem_id = Column(Integer, ForeignKey("problems.id"), nullable=False)
    content = Column(Text, default="")
    updated_at = Column(DateTime, default=datetime.utcnow)

    problem = relationship("Problem", back_populates="notes")


class ReviewCard(Base):
    __tablename__ = "review_cards"

    id = Column(Integer, primary_key=True, index=True)
    problem_id = Column(Integer, ForeignKey("problems.id"), unique=True, nullable=False)
    ease_factor = Column(Float, default=2.5)
    interval = Column(Integer, default=1)
    repetitions = Column(Integer, default=0)
    next_review = Column(Date, default=date.today)
    last_reviewed = Column(Date, nullable=True)
    total_reviews = Column(Integer, default=0)

    problem = relationship("Problem", back_populates="review_card")


class ErrorLog(Base):
    __tablename__ = "error_logs"

    id = Column(Integer, primary_key=True, index=True)
    problem_id = Column(Integer, ForeignKey("problems.id"), nullable=False)
    error_type = Column(String, nullable=False)
    description = Column(Text, nullable=False)
    code_snapshot = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    problem = relationship("Problem", back_populates="error_logs")


def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    Base.metadata.create_all(bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
