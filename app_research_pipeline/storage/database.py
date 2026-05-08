"""SQLite persistence layer using aiosqlite."""
import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Optional

import aiosqlite

from .models import (
    Competitor,
    DailyReport,
    Opportunity,
    PainPoint,
    RawItem,
    Source,
)
from ..utils.logger import get_logger

logger = get_logger(__name__)

_DDL = """
CREATE TABLE IF NOT EXISTS raw_items (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    source      TEXT    NOT NULL,
    source_id   TEXT    NOT NULL,
    url         TEXT,
    title       TEXT,
    body        TEXT,
    author      TEXT,
    score       INTEGER DEFAULT 0,
    created_at  TEXT,
    metadata    TEXT,
    collected_at TEXT,
    UNIQUE(source, source_id)
);

CREATE TABLE IF NOT EXISTS pain_points (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    description     TEXT,
    category        TEXT,
    sub_category    TEXT,
    urgency         REAL,
    frequency       INTEGER,
    sample_quotes   TEXT,
    source_ids      TEXT,
    sources         TEXT,
    raw_text_summary TEXT,
    extracted_at    TEXT
);

CREATE TABLE IF NOT EXISTS competitors (
    id                      INTEGER PRIMARY KEY AUTOINCREMENT,
    app_name                TEXT,
    app_id                  TEXT UNIQUE,
    store_url               TEXT,
    category                TEXT,
    average_rating          REAL,
    rating_count            INTEGER,
    price                   REAL,
    has_iap                 INTEGER,
    description             TEXT,
    strengths               TEXT,
    weaknesses              TEXT,
    opportunity_gap         TEXT,
    monthly_revenue_estimate TEXT,
    fetched_at              TEXT
);

CREATE TABLE IF NOT EXISTS opportunities (
    id                      INTEGER PRIMARY KEY AUTOINCREMENT,
    title                   TEXT,
    problem_statement       TEXT,
    proposed_solution       TEXT,
    target_audience         TEXT,
    category                TEXT,
    score_market_size       REAL,
    score_monetization      REAL,
    score_feasibility       REAL,
    score_competition_gap   REAL,
    score_ios_advantage     REAL,
    overall_score           REAL,
    recommended_model       TEXT,
    price_suggestion        TEXT,
    revenue_potential       TEXT,
    pain_point_ids          TEXT,
    competitor_ids          TEXT,
    supporting_quotes       TEXT,
    mvp_features            TEXT,
    risks                   TEXT,
    differentiators         TEXT,
    created_at              TEXT
);

CREATE TABLE IF NOT EXISTS daily_reports (
    id                      INTEGER PRIMARY KEY AUTOINCREMENT,
    run_date                TEXT UNIQUE,
    total_items_collected   INTEGER,
    total_pain_points       INTEGER,
    total_opportunities     INTEGER,
    trending_categories     TEXT,
    key_insights            TEXT,
    markdown_path           TEXT,
    html_path               TEXT,
    created_at              TEXT
);

CREATE INDEX IF NOT EXISTS idx_raw_source ON raw_items(source);
CREATE INDEX IF NOT EXISTS idx_raw_collected ON raw_items(collected_at);
CREATE INDEX IF NOT EXISTS idx_opp_score ON opportunities(overall_score DESC);
CREATE INDEX IF NOT EXISTS idx_pp_category ON pain_points(category);
"""


class Database:
    def __init__(self, db_path: str):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

    async def init(self):
        async with aiosqlite.connect(self.db_path) as db:
            await db.executescript(_DDL)
            await db.commit()
        logger.info("Database ready at %s", self.db_path)

    # ------------------------------------------------------------------ #
    # Raw items
    # ------------------------------------------------------------------ #
    async def upsert_raw_items(self, items: list[RawItem]) -> int:
        inserted = 0
        async with aiosqlite.connect(self.db_path) as db:
            for item in items:
                try:
                    await db.execute(
                        """INSERT OR IGNORE INTO raw_items
                           (source, source_id, url, title, body, author,
                            score, created_at, metadata, collected_at)
                           VALUES (?,?,?,?,?,?,?,?,?,?)""",
                        (
                            item.source.value,
                            item.source_id,
                            item.url,
                            item.title,
                            item.body,
                            item.author,
                            item.score,
                            item.created_at.isoformat() if item.created_at else None,
                            json.dumps(item.metadata),
                            item.collected_at.isoformat(),
                        ),
                    )
                    inserted += db.total_changes
                except Exception as exc:
                    logger.debug("upsert_raw skip: %s", exc)
            await db.commit()
        return inserted

    async def get_unanalyzed_items(
        self, limit: int = 5000
    ) -> list[RawItem]:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                "SELECT * FROM raw_items ORDER BY collected_at DESC LIMIT ?",
                (limit,),
            ) as cur:
                rows = await cur.fetchall()
        return [_row_to_raw(r) for r in rows]

    async def get_todays_items(self) -> list[RawItem]:
        today = datetime.utcnow().strftime("%Y-%m-%d")
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                "SELECT * FROM raw_items WHERE collected_at LIKE ?",
                (f"{today}%",),
            ) as cur:
                rows = await cur.fetchall()
        return [_row_to_raw(r) for r in rows]

    # ------------------------------------------------------------------ #
    # Pain points
    # ------------------------------------------------------------------ #
    async def insert_pain_points(self, points: list[PainPoint]) -> list[int]:
        ids = []
        async with aiosqlite.connect(self.db_path) as db:
            for pp in points:
                cur = await db.execute(
                    """INSERT INTO pain_points
                       (description, category, sub_category, urgency,
                        frequency, sample_quotes, source_ids, sources,
                        raw_text_summary, extracted_at)
                       VALUES (?,?,?,?,?,?,?,?,?,?)""",
                    (
                        pp.description,
                        pp.category,
                        pp.sub_category,
                        pp.urgency,
                        pp.frequency,
                        json.dumps(pp.sample_quotes),
                        json.dumps(pp.source_ids),
                        json.dumps(pp.sources),
                        pp.raw_text_summary,
                        pp.extracted_at.isoformat(),
                    ),
                )
                ids.append(cur.lastrowid)
            await db.commit()
        return ids

    async def get_todays_pain_points(self) -> list[PainPoint]:
        today = datetime.utcnow().strftime("%Y-%m-%d")
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                "SELECT * FROM pain_points WHERE extracted_at LIKE ?",
                (f"{today}%",),
            ) as cur:
                rows = await cur.fetchall()
        return [_row_to_pain_point(r) for r in rows]

    # ------------------------------------------------------------------ #
    # Competitors
    # ------------------------------------------------------------------ #
    async def upsert_competitors(self, comps: list[Competitor]) -> list[int]:
        ids = []
        async with aiosqlite.connect(self.db_path) as db:
            for c in comps:
                cur = await db.execute(
                    """INSERT INTO competitors
                       (app_name, app_id, store_url, category, average_rating,
                        rating_count, price, has_iap, description, strengths,
                        weaknesses, opportunity_gap, monthly_revenue_estimate, fetched_at)
                       VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                       ON CONFLICT(app_id) DO UPDATE SET
                           average_rating=excluded.average_rating,
                           weaknesses=excluded.weaknesses,
                           opportunity_gap=excluded.opportunity_gap,
                           fetched_at=excluded.fetched_at""",
                    (
                        c.app_name,
                        c.app_id,
                        c.store_url,
                        c.category,
                        c.average_rating,
                        c.rating_count,
                        c.price,
                        int(c.has_iap),
                        c.description,
                        json.dumps(c.strengths),
                        json.dumps(c.weaknesses),
                        c.opportunity_gap,
                        c.monthly_revenue_estimate,
                        c.fetched_at.isoformat(),
                    ),
                )
                # Fetch the rowid
                async with db.execute(
                    "SELECT id FROM competitors WHERE app_id=?", (c.app_id,)
                ) as sel:
                    row = await sel.fetchone()
                    ids.append(row[0] if row else cur.lastrowid)
            await db.commit()
        return ids

    # ------------------------------------------------------------------ #
    # Opportunities
    # ------------------------------------------------------------------ #
    async def insert_opportunities(self, opps: list[Opportunity]) -> list[int]:
        ids = []
        async with aiosqlite.connect(self.db_path) as db:
            for o in opps:
                cur = await db.execute(
                    """INSERT INTO opportunities
                       (title, problem_statement, proposed_solution,
                        target_audience, category,
                        score_market_size, score_monetization,
                        score_feasibility, score_competition_gap,
                        score_ios_advantage, overall_score,
                        recommended_model, price_suggestion,
                        revenue_potential, pain_point_ids, competitor_ids,
                        supporting_quotes, mvp_features, risks,
                        differentiators, created_at)
                       VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (
                        o.title,
                        o.problem_statement,
                        o.proposed_solution,
                        o.target_audience,
                        o.category,
                        o.score_market_size,
                        o.score_monetization,
                        o.score_feasibility,
                        o.score_competition_gap,
                        o.score_ios_advantage,
                        o.overall_score,
                        o.recommended_model,
                        o.price_suggestion,
                        o.revenue_potential,
                        json.dumps(o.pain_point_ids),
                        json.dumps(o.competitor_ids),
                        json.dumps(o.supporting_quotes),
                        json.dumps(o.mvp_features),
                        json.dumps(o.risks),
                        json.dumps(o.differentiators),
                        o.created_at.isoformat(),
                    ),
                )
                ids.append(cur.lastrowid)
            await db.commit()
        return ids

    async def get_top_opportunities(
        self, date: str, limit: int = 25
    ) -> list[Opportunity]:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                """SELECT * FROM opportunities
                   WHERE created_at LIKE ?
                   ORDER BY overall_score DESC LIMIT ?""",
                (f"{date}%", limit),
            ) as cur:
                rows = await cur.fetchall()
        return [_row_to_opportunity(r) for r in rows]


# ------------------------------------------------------------------ #
# Row mappers
# ------------------------------------------------------------------ #

def _row_to_raw(r) -> RawItem:
    return RawItem(
        id=r["id"],
        source=Source(r["source"]),
        source_id=r["source_id"],
        url=r["url"] or "",
        title=r["title"] or "",
        body=r["body"] or "",
        author=r["author"] or "",
        score=r["score"] or 0,
        created_at=datetime.fromisoformat(r["created_at"]) if r["created_at"] else datetime.utcnow(),
        metadata=json.loads(r["metadata"] or "{}"),
        collected_at=datetime.fromisoformat(r["collected_at"]),
    )


def _row_to_pain_point(r) -> PainPoint:
    return PainPoint(
        id=r["id"],
        description=r["description"],
        category=r["category"],
        sub_category=r["sub_category"],
        urgency=r["urgency"],
        frequency=r["frequency"],
        sample_quotes=json.loads(r["sample_quotes"] or "[]"),
        source_ids=json.loads(r["source_ids"] or "[]"),
        sources=json.loads(r["sources"] or "[]"),
        raw_text_summary=r["raw_text_summary"],
        extracted_at=datetime.fromisoformat(r["extracted_at"]),
    )


def _row_to_opportunity(r) -> Opportunity:
    return Opportunity(
        id=r["id"],
        title=r["title"],
        problem_statement=r["problem_statement"],
        proposed_solution=r["proposed_solution"],
        target_audience=r["target_audience"],
        category=r["category"],
        score_market_size=r["score_market_size"],
        score_monetization=r["score_monetization"],
        score_feasibility=r["score_feasibility"],
        score_competition_gap=r["score_competition_gap"],
        score_ios_advantage=r["score_ios_advantage"],
        overall_score=r["overall_score"],
        recommended_model=r["recommended_model"],
        price_suggestion=r["price_suggestion"],
        revenue_potential=r["revenue_potential"],
        pain_point_ids=json.loads(r["pain_point_ids"] or "[]"),
        competitor_ids=json.loads(r["competitor_ids"] or "[]"),
        supporting_quotes=json.loads(r["supporting_quotes"] or "[]"),
        mvp_features=json.loads(r["mvp_features"] or "[]"),
        risks=json.loads(r["risks"] or "[]"),
        differentiators=json.loads(r["differentiators"] or "[]"),
        created_at=datetime.fromisoformat(r["created_at"]),
    )
