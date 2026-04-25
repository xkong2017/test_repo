import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone

from kids_activities.config import config


@contextmanager
def _db():
    conn = sqlite3.connect(config.db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db():
    with _db() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS activities (
                id          TEXT PRIMARY KEY,
                title       TEXT NOT NULL,
                description TEXT,
                category    TEXT NOT NULL,
                subcategory TEXT,
                age_min     INTEGER,
                age_max     INTEGER,
                location    TEXT,
                address     TEXT,
                url         TEXT,
                phone       TEXT,
                price       TEXT,
                schedule    TEXT,
                source      TEXT,
                raw_data    TEXT,
                created_at  TEXT NOT NULL,
                updated_at  TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS subscribers (
                id                TEXT PRIMARY KEY,
                name              TEXT,
                email             TEXT UNIQUE,
                phone             TEXT UNIQUE,
                notification_type TEXT NOT NULL DEFAULT 'email',
                token             TEXT NOT NULL UNIQUE,
                confirmed         INTEGER NOT NULL DEFAULT 0,
                active            INTEGER NOT NULL DEFAULT 1,
                last_digest_at    TEXT,
                created_at        TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS subscriber_preferences (
                subscriber_id TEXT NOT NULL,
                category      TEXT NOT NULL,
                PRIMARY KEY (subscriber_id, category),
                FOREIGN KEY (subscriber_id) REFERENCES subscribers(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS digest_log (
                id             TEXT PRIMARY KEY,
                subscriber_id  TEXT NOT NULL,
                activity_count INTEGER,
                sent_at        TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_activities_category ON activities(category);
            CREATE INDEX IF NOT EXISTS idx_activities_created  ON activities(created_at);
            CREATE INDEX IF NOT EXISTS idx_activities_url      ON activities(url);
        """)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


# ── Activities ────────────────────────────────────────────────────────────────

def activity_exists(url: str, title: str, source: str) -> bool:
    with _db() as conn:
        if url:
            row = conn.execute("SELECT id FROM activities WHERE url = ?", (url,)).fetchone()
            if row:
                return True
        row = conn.execute(
            "SELECT id FROM activities WHERE title = ? AND source = ?", (title, source)
        ).fetchone()
        return row is not None


def save_activity(activity: dict) -> str:
    now = _now()
    activity_id = str(uuid.uuid4())
    with _db() as conn:
        conn.execute(
            """INSERT INTO activities
               (id, title, description, category, subcategory, age_min, age_max,
                location, address, url, phone, price, schedule, source, raw_data,
                created_at, updated_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                activity_id,
                activity.get("title", ""),
                activity.get("description", ""),
                activity.get("category", "Special Programs"),
                activity.get("subcategory", ""),
                activity.get("age_min"),
                activity.get("age_max"),
                activity.get("location", ""),
                activity.get("address", ""),
                activity.get("url", ""),
                activity.get("phone", ""),
                activity.get("price", ""),
                activity.get("schedule", ""),
                activity.get("source", ""),
                activity.get("raw_data", ""),
                now,
                now,
            ),
        )
    return activity_id


def get_activities(
    category: str | None = None,
    age: int | None = None,
    location: str | None = None,
    search: str | None = None,
    since: str | None = None,
    limit: int = 100,
    offset: int = 0,
) -> list[dict]:
    clauses = []
    params: list = []

    if category:
        clauses.append("category = ?")
        params.append(category)
    if age is not None:
        clauses.append("(age_min IS NULL OR age_min <= ?) AND (age_max IS NULL OR age_max >= ?)")
        params += [age, age]
    if location:
        clauses.append("location LIKE ?")
        params.append(f"%{location}%")
    if search:
        clauses.append("(title LIKE ? OR description LIKE ?)")
        params += [f"%{search}%", f"%{search}%"]
    if since:
        clauses.append("created_at >= ?")
        params.append(since)

    where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    sql = f"SELECT * FROM activities {where} ORDER BY created_at DESC LIMIT ? OFFSET ?"
    params += [limit, offset]

    with _db() as conn:
        rows = conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]


def get_categories() -> list[str]:
    with _db() as conn:
        rows = conn.execute(
            "SELECT DISTINCT category FROM activities ORDER BY category"
        ).fetchall()
        return [r["category"] for r in rows]


# ── Subscribers ───────────────────────────────────────────────────────────────

def create_subscriber(
    name: str,
    email: str | None,
    phone: str | None,
    notification_type: str,
    categories: list[str],
) -> dict:
    sub_id = str(uuid.uuid4())
    token = str(uuid.uuid4())
    now = _now()

    with _db() as conn:
        conn.execute(
            """INSERT INTO subscribers
               (id, name, email, phone, notification_type, token, created_at)
               VALUES (?,?,?,?,?,?,?)""",
            (sub_id, name, email, phone, notification_type, token, now),
        )
        for cat in categories:
            conn.execute(
                "INSERT INTO subscriber_preferences (subscriber_id, category) VALUES (?,?)",
                (sub_id, cat),
            )

    return {"id": sub_id, "token": token, "email": email, "phone": phone}


def confirm_subscriber(token: str) -> bool:
    with _db() as conn:
        cur = conn.execute(
            "UPDATE subscribers SET confirmed = 1 WHERE token = ? AND confirmed = 0", (token,)
        )
        return cur.rowcount > 0


def unsubscribe(token: str) -> bool:
    with _db() as conn:
        cur = conn.execute(
            "UPDATE subscribers SET active = 0 WHERE token = ?", (token,)
        )
        return cur.rowcount > 0


def get_active_subscribers() -> list[dict]:
    with _db() as conn:
        rows = conn.execute(
            "SELECT * FROM subscribers WHERE active = 1 AND confirmed = 1"
        ).fetchall()
        result = []
        for row in rows:
            sub = dict(row)
            pref_rows = conn.execute(
                "SELECT category FROM subscriber_preferences WHERE subscriber_id = ?",
                (sub["id"],),
            ).fetchall()
            sub["categories"] = [r["category"] for r in pref_rows]
            result.append(sub)
        return result


def update_last_digest(subscriber_id: str, activity_count: int):
    now = _now()
    with _db() as conn:
        conn.execute(
            "UPDATE subscribers SET last_digest_at = ? WHERE id = ?",
            (now, subscriber_id),
        )
        conn.execute(
            "INSERT INTO digest_log (id, subscriber_id, activity_count, sent_at) VALUES (?,?,?,?)",
            (str(uuid.uuid4()), subscriber_id, activity_count, now),
        )
