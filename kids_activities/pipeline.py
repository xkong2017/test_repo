"""Orchestrates the full kids-activities pipeline.

Stages:
  1. Crawl   — fetch raw activities from all sources
  2. Categorize — enrich with Claude AI (category, age range, price, summary)
  3. Store   — persist new (deduplicated) activities to SQLite
  4. Notify  — send weekly digests to confirmed subscribers
"""

import logging
from datetime import datetime, timedelta, timezone

from kids_activities import database as db
from kids_activities.categorizer import Categorizer
from kids_activities.config import config
from kids_activities.crawler import SeedDataCrawler, crawl_all
from kids_activities.notifier import send_digest

logger = logging.getLogger(__name__)


# ── Stage helpers ──────────────────────────────────────────────────────────────

def _crawl_and_store() -> int:
    """Crawl all sources, categorize new activities, persist to DB. Returns saved count."""
    raw = crawl_all()
    logger.info("Crawled %d raw activities", len(raw))

    new_raw = [
        a for a in raw
        if not db.activity_exists(a.get("url", ""), a.get("title", ""), a.get("source", ""))
    ]
    logger.info("%d new activities to categorize", len(new_raw))

    if not new_raw:
        return 0

    if config.anthropic_api_key:
        categorizer = Categorizer()
        enriched = categorizer.categorize(new_raw)
    else:
        logger.warning("ANTHROPIC_API_KEY not set — skipping AI categorization, using defaults")
        enriched = _assign_default_categories(new_raw)

    saved = 0
    for activity in enriched:
        try:
            db.save_activity(activity)
            saved += 1
        except Exception as exc:
            logger.error("Failed to save '%s': %s", activity.get("title"), exc)

    logger.info("Saved %d new activities", saved)
    return saved


def _assign_default_categories(activities: list[dict]) -> list[dict]:
    """Heuristic fallback when Claude API key is not available.

    Checks more specific / nature-first categories before broader ones to reduce
    false positives (e.g. 'swimming beach' triggering Sports instead of Outdoor).
    """
    # Order matters: checked top-to-bottom; first match wins.
    keyword_map = [
        ("Outdoor & Nature",    ["hiking", "hike", "nature", "jordan lake", "umstead", "birding", "fishing", "trail", "outdoor", "garden", "kayak", "canoe"]),
        ("STEM & Technology",   ["code", "coding", "robot", "stem", "science", "math", "engineer", "technology", "computer", "ninja"]),
        ("Music & Performance", ["music", "dance", "ballet", "theater", "choir", "band", "perform", "violin", "piano"]),
        ("Arts & Crafts",       ["art", "craft", "paint", "draw", "pottery", "sculpt", "ceramics", "photo"]),
        ("Academic Enrichment", ["tutor", "reading", "writing", "academic", "homework", "language", "prep"]),
        ("Social & Community",  ["scout", "club", "community", "volunteer", "leadership"]),
        ("Sports & Athletics",  ["soccer", "baseball", "basketball", "tennis", "swim", "gym", "karate", "martial", "cheer", "lacrosse", "golf", "climb", "aquatic", "league", "sport"]),
    ]
    enriched = []
    for act in activities:
        text = (act.get("title", "") + " " + act.get("description", "")).lower()
        assigned = "Special Programs"
        for cat, keywords in keyword_map:
            if any(kw in text for kw in keywords):
                assigned = cat
                break
        enriched.append({**act, "category": assigned})
    return enriched


# ── Public pipeline functions ──────────────────────────────────────────────────

def run_seed():
    """Load only the curated seed data (useful for first run without API keys)."""
    logger.info("Loading seed data...")
    raw = SeedDataCrawler().crawl()
    new_raw = [
        a for a in raw
        if not db.activity_exists(a.get("url", ""), a.get("title", ""), a.get("source", ""))
    ]

    if config.anthropic_api_key:
        categorizer = Categorizer()
        enriched = categorizer.categorize(new_raw)
    else:
        enriched = _assign_default_categories(new_raw)

    saved = 0
    for activity in enriched:
        try:
            db.save_activity(activity)
            saved += 1
        except Exception as exc:
            logger.error("Failed to save '%s': %s", activity.get("title"), exc)

    logger.info("Seed complete: %d activities saved (%d already existed)", saved, len(raw) - len(new_raw))


def run_crawl():
    """Crawl all sources and store new activities."""
    logger.info("=== Crawl stage started ===")
    saved = _crawl_and_store()
    logger.info("=== Crawl stage done: %d new activities ===", saved)
    return saved


def run_notify(dry_run: bool = False):
    """Send digest emails/SMS to all confirmed active subscribers."""
    logger.info("=== Notify stage started (dry_run=%s) ===", dry_run)
    subscribers = db.get_active_subscribers()
    logger.info("Found %d active subscribers", len(subscribers))

    sent_count = 0
    for sub in subscribers:
        try:
            _notify_subscriber(sub, dry_run)
            sent_count += 1
        except Exception as exc:
            logger.error("Failed to notify subscriber %s: %s", sub["id"], exc)

    logger.info("=== Notify stage done: %d notified ===", sent_count)
    return sent_count


def _notify_subscriber(sub: dict, dry_run: bool):
    last_digest = sub.get("last_digest_at")
    if last_digest:
        since = last_digest
    else:
        # First digest: include activities from the last 7 days
        cutoff = datetime.now(timezone.utc) - timedelta(days=7)
        since = cutoff.isoformat()

    categories = sub.get("categories", [])
    all_activities: list[dict] = []

    if categories:
        for cat in categories:
            all_activities.extend(db.get_activities(category=cat, since=since, limit=20))
        # Deduplicate by id
        seen: set[str] = set()
        unique: list[dict] = []
        for act in all_activities:
            if act["id"] not in seen:
                seen.add(act["id"])
                unique.append(act)
        all_activities = unique
    else:
        all_activities = db.get_activities(since=since, limit=50)

    if not all_activities:
        logger.info("No new activities for subscriber %s — skipping", sub["id"])
        return

    logger.info("Sending digest to %s: %d activities", sub.get("email") or sub.get("phone"), len(all_activities))
    ok = send_digest(sub, all_activities, dry_run=dry_run)

    if ok and not dry_run:
        db.update_last_digest(sub["id"], len(all_activities))


def run_pipeline(dry_run: bool = False):
    """Full pipeline: crawl → categorize → store → notify."""
    logger.info("=== Pipeline started ===")
    run_crawl()
    run_notify(dry_run=dry_run)
    logger.info("=== Pipeline complete ===")
