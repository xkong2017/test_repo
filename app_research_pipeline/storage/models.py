from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional


class Source(str, Enum):
    REDDIT = "reddit"
    HACKERNEWS = "hackernews"
    APPSTORE = "appstore"
    PRODUCTHUNT = "producthunt"
    TRENDS = "trends"


@dataclass
class RawItem:
    source: Source
    source_id: str              # unique ID within the source
    url: str
    title: str
    body: str
    author: str
    score: int                  # upvotes / rating / views
    created_at: datetime
    metadata: dict = field(default_factory=dict)   # source-specific extras
    collected_at: datetime = field(default_factory=datetime.utcnow)
    id: Optional[int] = None


@dataclass
class PainPoint:
    description: str            # clear problem statement
    category: str               # e.g. "Productivity", "Health"
    sub_category: str           # more specific, e.g. "Time tracking"
    urgency: float              # 1–5 frustration level
    frequency: int              # number of times mentioned
    sample_quotes: list[str]    # verbatim excerpts
    source_ids: list[int]       # raw_item.id references
    sources: list[str]          # which platforms
    raw_text_summary: str       # brief summary for LLM context
    extracted_at: datetime = field(default_factory=datetime.utcnow)
    id: Optional[int] = None


@dataclass
class Competitor:
    app_name: str
    app_id: str                 # iTunes app ID
    store_url: str
    category: str
    average_rating: float
    rating_count: int
    price: float                # 0 = free
    has_iap: bool
    description: str
    strengths: list[str]
    weaknesses: list[str]       # extracted from 1–3 star reviews
    opportunity_gap: str        # what this app is missing
    monthly_revenue_estimate: str  # e.g. "$5K–$50K"
    fetched_at: datetime = field(default_factory=datetime.utcnow)
    id: Optional[int] = None


@dataclass
class Opportunity:
    title: str                  # short name, e.g. "Offline Recipe Manager"
    problem_statement: str
    proposed_solution: str
    target_audience: str
    category: str

    # Scores 0–10
    score_market_size: float
    score_monetization: float
    score_feasibility: float
    score_competition_gap: float
    score_ios_advantage: float
    overall_score: float

    # Business model
    recommended_model: str      # freemium / subscription / paid / ads
    price_suggestion: str       # e.g. "$2.99/mo or $14.99/yr"
    revenue_potential: str      # e.g. "$10K–$100K/yr at 0.1% conversion"

    # Evidence
    pain_point_ids: list[int]
    competitor_ids: list[int]
    supporting_quotes: list[str]

    # Actionable next steps
    mvp_features: list[str]
    risks: list[str]
    differentiators: list[str]

    created_at: datetime = field(default_factory=datetime.utcnow)
    id: Optional[int] = None


@dataclass
class DailyReport:
    run_date: str               # YYYY-MM-DD
    total_items_collected: int
    total_pain_points: int
    total_opportunities: int
    top_opportunities: list[Opportunity]
    top_competitors_analyzed: list[Competitor]
    trending_categories: list[str]
    key_insights: list[str]
    markdown_path: str
    html_path: str
    created_at: datetime = field(default_factory=datetime.utcnow)
    id: Optional[int] = None
