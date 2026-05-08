"""Integration tests for the FastAPI application."""
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).parent.parent / "backend"))

# Patch DB to use in-memory SQLite for tests
import os
os.environ["TESTING"] = "1"

from database import Base, engine, init_db
from main import app

# Reset DB before each test module
Base.metadata.drop_all(bind=engine)
init_db()

client = TestClient(app)


# ── Problem endpoints ─────────────────────────────────────────────────────────

def test_list_problems_empty():
    resp = client.get("/api/problems/")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


def test_create_custom_problem():
    resp = client.post("/api/problems/custom", json={
        "title": "Test Two Sum",
        "description": "Given an array, find two numbers that add to target.",
        "difficulty": "Easy",
        "tags": ["Array", "Hash Map"],
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["title"] == "Test Two Sum"
    assert data["id"] is not None
    assert data["difficulty"] == "Easy"
    assert "Array" in data["tags"]


def test_get_problem():
    # Create then fetch
    create = client.post("/api/problems/custom", json={
        "title": "Binary Search",
        "description": "Search sorted array",
    })
    pid = create.json()["id"]
    resp = client.get(f"/api/problems/{pid}")
    assert resp.status_code == 200
    assert resp.json()["id"] == pid


def test_get_nonexistent_problem():
    resp = client.get("/api/problems/99999")
    assert resp.status_code == 404


def test_delete_problem():
    create = client.post("/api/problems/custom", json={
        "title": "To Delete",
        "description": "Will be deleted",
    })
    pid = create.json()["id"]
    resp = client.delete(f"/api/problems/{pid}")
    assert resp.status_code == 200
    # Should be gone
    resp2 = client.get(f"/api/problems/{pid}")
    assert resp2.status_code == 404


# ── Notes endpoints ───────────────────────────────────────────────────────────

def test_notes_empty_initially():
    create = client.post("/api/problems/custom", json={"title": "X", "description": "Y"})
    pid = create.json()["id"]
    resp = client.get(f"/api/notes/{pid}")
    assert resp.status_code == 200
    assert resp.json()["content"] == ""


def test_save_and_retrieve_notes():
    create = client.post("/api/problems/custom", json={"title": "X", "description": "Y"})
    pid = create.json()["id"]

    client.post(f"/api/notes/{pid}", json={"content": "My key insight"})
    resp = client.get(f"/api/notes/{pid}")
    assert resp.json()["content"] == "My key insight"


def test_update_notes():
    create = client.post("/api/problems/custom", json={"title": "X", "description": "Y"})
    pid = create.json()["id"]
    client.post(f"/api/notes/{pid}", json={"content": "First version"})
    client.post(f"/api/notes/{pid}", json={"content": "Updated version"})
    resp = client.get(f"/api/notes/{pid}")
    assert resp.json()["content"] == "Updated version"


# ── Review endpoints ──────────────────────────────────────────────────────────

def test_review_due_initially():
    # Fresh problems should be in review queue (next_review = today)
    client.post("/api/problems/custom", json={"title": "Review test", "description": "Test"})
    resp = client.get("/api/review/due")
    assert resp.status_code == 200
    assert len(resp.json()) >= 1


def test_submit_review_quality5():
    create = client.post("/api/problems/custom", json={"title": "R", "description": "D"})
    pid = create.json()["id"]

    resp = client.post("/api/review/submit", json={"problem_id": pid, "quality": 5})
    assert resp.status_code == 200
    data = resp.json()
    assert data["interval_days"] == 1
    assert data["ease_factor"] > 2.5
    assert data["repetitions"] == 1


def test_submit_review_quality1_resets():
    create = client.post("/api/problems/custom", json={"title": "R2", "description": "D2"})
    pid = create.json()["id"]
    # Submit quality 5 twice to build up state
    client.post("/api/review/submit", json={"problem_id": pid, "quality": 5})
    client.post("/api/review/submit", json={"problem_id": pid, "quality": 5})
    # Now fail
    resp = client.post("/api/review/submit", json={"problem_id": pid, "quality": 1})
    assert resp.json()["repetitions"] == 0
    assert resp.json()["interval_days"] == 1


def test_review_stats():
    resp = client.get("/api/review/stats")
    assert resp.status_code == 200
    data = resp.json()
    assert "total_cards" in data
    assert "due_today" in data


def test_log_and_get_errors():
    create = client.post("/api/problems/custom", json={"title": "Err", "description": "D"})
    pid = create.json()["id"]

    client.post("/api/review/errors", json={
        "problem_id": pid,
        "error_type": "logic",
        "description": "Forgot to handle empty array",
    })
    resp = client.get(f"/api/review/errors/{pid}")
    assert resp.status_code == 200
    errors = resp.json()
    assert len(errors) == 1
    assert errors[0]["error_type"] == "logic"


# ── Patterns endpoint ─────────────────────────────────────────────────────────

def test_get_all_patterns():
    resp = client.get("/api/patterns/")
    assert resp.status_code == 200
    patterns = resp.json()
    assert len(patterns) >= 10
    keys = {p["key"] for p in patterns}
    assert "two_pointers" in keys
    assert "dynamic_programming" in keys


def test_get_pattern_by_key():
    resp = client.get("/api/patterns/two_pointers")
    assert resp.status_code == 200
    p = resp.json()
    assert p["name"] == "Two Pointers"
    assert "template" in p


def test_get_pattern_not_found():
    resp = client.get("/api/patterns/nonexistent_pattern")
    assert resp.status_code == 404
