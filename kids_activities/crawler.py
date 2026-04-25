"""Crawlers for kids activities near RTP, NC.

Sources:
  1. SeedDataCrawler  — curated list of real RTP-area venues, always available.
  2. YelpCrawler      — Yelp Fusion API (requires YELP_API_KEY).

Add more crawlers by subclassing BaseCrawler and registering in crawl_all().
"""

import json
import logging
from abc import ABC, abstractmethod

import requests

from kids_activities.config import config

logger = logging.getLogger(__name__)


class BaseCrawler(ABC):
    @abstractmethod
    def crawl(self) -> list[dict]:
        """Return a list of raw activity dicts."""


# ── Seed Data ─────────────────────────────────────────────────────────────────

_SEED_ACTIVITIES: list[dict] = [
    {
        "title": "Marbles Kids Museum",
        "description": (
            "Interactive museum with exhibits designed for children ages 0-12. "
            "Features water play, building zones, a giant-screen IMAX theater, and special programming."
        ),
        "address": "201 E Hargett St, Raleigh, NC 27601",
        "location": "Raleigh",
        "url": "https://www.marbleskidsmuseum.org",
        "phone": "(919) 834-4040",
        "price": "$9/child, members free",
        "schedule": "Tuesday–Sunday 9 am–5 pm",
        "source": "seed",
    },
    {
        "title": "Triangle Rock Club – Cary",
        "description": (
            "Indoor rock climbing gym with programs for kids including Birthday Parties, "
            "Intro to Climbing classes, and Youth Climbing Team for ages 7–17."
        ),
        "address": "1010 NE Maynard Rd, Cary, NC 27513",
        "location": "Cary",
        "url": "https://www.trianglerockclub.com",
        "phone": "(919) 463-7625",
        "price": "$18 day pass; youth programs vary",
        "schedule": "Daily 7 am–10 pm",
        "source": "seed",
    },
    {
        "title": "Cary Ballet Conservatory",
        "description": (
            "Professional ballet training for students ages 3 and up. "
            "Offers creative movement, pre-ballet, and classical ballet programs."
        ),
        "address": "202 Colonnade Dr, Cary, NC 27511",
        "location": "Cary",
        "url": "https://www.caryballet.com",
        "phone": "(919) 467-7797",
        "price": "$75–$120/month",
        "schedule": "Weekdays and Saturdays",
        "source": "seed",
    },
    {
        "title": "Morrisville Aquatics & Recreation Center – Swim Lessons",
        "description": (
            "Public aquatics facility offering swim lessons for all ages, recreational swim, "
            "and a competitive swim team program."
        ),
        "address": "1200 Morrisville Parkway, Morrisville, NC 27560",
        "location": "Morrisville",
        "url": "https://www.townofmorrisville.org/parks",
        "phone": "(919) 463-6040",
        "price": "$5–$8/visit; swim lessons from $50/session",
        "schedule": "Daily, various hours",
        "source": "seed",
    },
    {
        "title": "CoderDojo Triangle",
        "description": (
            "Free coding club for kids ages 7–17. Volunteer-led sessions where kids learn "
            "programming, game development, and web design using Scratch, Python, and more."
        ),
        "address": "Durham, NC (rotating locations)",
        "location": "Durham",
        "url": "https://www.meetup.com/CoderDojo-Triangle",
        "phone": "",
        "price": "Free",
        "schedule": "Monthly meetups on weekends",
        "source": "seed",
    },
    {
        "title": "NC Museum of Natural Sciences",
        "description": (
            "World-class natural history museum with hands-on exhibits for kids. "
            "Features live animals, dinosaur fossils, a butterfly garden, and the Nature Research Center."
        ),
        "address": "11 W Jones St, Raleigh, NC 27601",
        "location": "Raleigh",
        "url": "https://naturalsciences.org",
        "phone": "(919) 707-9800",
        "price": "Free general admission; paid special exhibits",
        "schedule": "Monday–Saturday 9 am–5 pm, Sunday 12–5 pm",
        "source": "seed",
    },
    {
        "title": "Triangle Youth Soccer Association",
        "description": (
            "Recreational and competitive soccer for boys and girls ages 4–18 "
            "across Wake, Durham, and Orange counties."
        ),
        "address": "Various fields across RTP area",
        "location": "RTP Area",
        "url": "https://www.triangleyouthsoccer.com",
        "phone": "",
        "price": "$75–$150/season",
        "schedule": "Spring and Fall seasons, weekends",
        "source": "seed",
    },
    {
        "title": "Cary Tennis Park – Junior Programs",
        "description": (
            "USTA-certified junior programs including Quick Start Tennis for ages 4–8, "
            "junior clinics, and team tennis for older kids."
        ),
        "address": "2055 Kildaire Farm Rd, Cary, NC 27518",
        "location": "Cary",
        "url": "https://www.carytennispark.com",
        "phone": "(919) 462-2061",
        "price": "$60–$150/month",
        "schedule": "Weekdays and weekends",
        "source": "seed",
    },
    {
        "title": "Kidzu Children's Museum",
        "description": (
            "Chapel Hill's children's museum with rotating exhibits focused on science, "
            "technology, art, and culture for children ages 0–8."
        ),
        "address": "201 S Estes Dr, Chapel Hill, NC 27514",
        "location": "Chapel Hill",
        "url": "https://www.kidzuchildrensmuseum.org",
        "phone": "(919) 933-1455",
        "price": "$8/child, under 1 free",
        "schedule": "Tuesday–Saturday 9 am–5 pm, Sunday 12–5 pm",
        "source": "seed",
    },
    {
        "title": "Pullen Park",
        "description": (
            "Historic Raleigh park with a carousel, paddle boats, train rides, "
            "aquatic center, tennis courts, and playgrounds. Year-round family fun."
        ),
        "address": "408 Ashe Ave, Raleigh, NC 27606",
        "location": "Raleigh",
        "url": "https://raleighnc.gov/parks/pullen-park",
        "phone": "(919) 831-6468",
        "price": "Free entry; rides $1–$3",
        "schedule": "Daily, seasonal hours",
        "source": "seed",
    },
    {
        "title": "Code Ninjas – Cary",
        "description": (
            "Kids ages 7–14 learn to code by building video games using JavaScript, Scratch, "
            "and Unity. Centers use a belt-based progression system."
        ),
        "address": "1121 Parkside Main St, Cary, NC 27519",
        "location": "Cary",
        "url": "https://www.codeninjas.com/cary-nc",
        "phone": "(919) 322-9330",
        "price": "$200–$300/month",
        "schedule": "After school weekdays and weekends",
        "source": "seed",
    },
    {
        "title": "Umstead State Park – Junior Rangers",
        "description": (
            "Free nature programs for children at William B. Umstead State Park. "
            "Activities include guided hikes, wildlife observation, and environmental education."
        ),
        "address": "8801 Glenwood Ave, Raleigh, NC 27617",
        "location": "Raleigh",
        "url": "https://www.ncparks.gov/william-b-umstead-state-park",
        "phone": "(919) 571-4170",
        "price": "Free",
        "schedule": "Weekends, seasonal programs",
        "source": "seed",
    },
    {
        "title": "Cary Arts Center – Youth Classes",
        "description": (
            "Town of Cary arts programs covering painting, drawing, photography, ceramics, "
            "and performing arts for youth ages 5–17."
        ),
        "address": "101 Dry Ave, Cary, NC 27511",
        "location": "Cary",
        "url": "https://www.townofcary.org/arts-culture-events/cary-arts-center",
        "phone": "(919) 469-4069",
        "price": "$40–$120/class",
        "schedule": "Weekdays after school and weekends",
        "source": "seed",
    },
    {
        "title": "My Gym Children's Fitness Center – Cary",
        "description": (
            "Structured gymnastics, dance, and fitness classes for children 6 weeks to 13 years. "
            "Also offers open play and birthday party hosting."
        ),
        "address": "1105 NE Maynard Rd, Cary, NC 27513",
        "location": "Cary",
        "url": "https://www.mygym.com/cary",
        "phone": "(919) 481-4969",
        "price": "$60–$120/month membership",
        "schedule": "Daily classes at various times",
        "source": "seed",
    },
    {
        "title": "NC State University – 4-H STEM Camps",
        "description": (
            "Summer and after-school STEM camps at NC State covering engineering, agriculture, "
            "computer science, and biotechnology for grades 1–12."
        ),
        "address": "Raleigh, NC 27695",
        "location": "Raleigh",
        "url": "https://sites.google.com/ncsu.edu/ncsu4-h/camps",
        "phone": "",
        "price": "$150–$400/camp",
        "schedule": "Summer intensive sessions; some after-school",
        "source": "seed",
    },
    {
        "title": "Durham Children's Ballet Theatre",
        "description": (
            "Pre-professional ballet training with annual performance opportunities. "
            "Offers classes for all levels from beginner to advanced, ages 3 and up."
        ),
        "address": "5427 Page Rd, Durham, NC 27703",
        "location": "Durham",
        "url": "https://www.durhamchildrensballet.org",
        "phone": "(919) 544-2040",
        "price": "$80–$160/month",
        "schedule": "Weekdays after school and Saturdays",
        "source": "seed",
    },
    {
        "title": "Triangle Karate Academy",
        "description": (
            "Traditional Taekwondo and Karate training for kids starting at age 4. "
            "Focus on discipline, confidence, self-defense, and physical fitness."
        ),
        "address": "4460 Lake Boone Trail, Raleigh, NC 27607",
        "location": "Raleigh",
        "url": "https://www.trianglekarate.com",
        "phone": "(919) 781-8989",
        "price": "$100–$150/month",
        "schedule": "Weekdays and Saturdays",
        "source": "seed",
    },
    {
        "title": "Triangle Aquatic Center – Swim Lessons",
        "description": (
            "Year-round swim lessons for all skill levels: infant water adjustment, "
            "beginner, intermediate, advanced, and competitive swim team."
        ),
        "address": "275 Convention Dr, Cary, NC 27511",
        "location": "Cary",
        "url": "https://www.triangleaquatics.org",
        "phone": "(919) 677-8850",
        "price": "$100–$150/session",
        "schedule": "Weekdays and weekends",
        "source": "seed",
    },
    {
        "title": "Triangle Youth Baseball",
        "description": (
            "Recreational and competitive baseball leagues for kids ages 4–18 "
            "with fields in Cary, Morrisville, and Durham."
        ),
        "address": "Various parks – Cary, Morrisville, Durham",
        "location": "RTP Area",
        "url": "https://www.triangleyouthbaseball.com",
        "phone": "",
        "price": "$100–$200/season",
        "schedule": "Spring and Fall seasons, weekends",
        "source": "seed",
    },
    {
        "title": "Jordan Lake State Recreation Area",
        "description": (
            "Nature-based family activities at Jordan Lake including boating, fishing, "
            "hiking trails, swimming beaches, and birding. Great for all ages."
        ),
        "address": "280 State Park Dr, Apex, NC 27523",
        "location": "Apex",
        "url": "https://www.ncparks.gov/jordan-lake-state-recreation-area",
        "phone": "(919) 362-0586",
        "price": "$7/vehicle",
        "schedule": "Daily, seasonal hours",
        "source": "seed",
    },
]


class SeedDataCrawler(BaseCrawler):
    """Returns a curated set of real RTP-area kids activities. Always available."""

    def crawl(self) -> list[dict]:
        logger.info("SeedDataCrawler: returning %d seed activities", len(_SEED_ACTIVITIES))
        return [dict(a) for a in _SEED_ACTIVITIES]


# ── Yelp Fusion ───────────────────────────────────────────────────────────────

_YELP_SEARCH_TERMS = [
    "kids activities",
    "children's classes",
    "youth sports",
    "after school programs",
    "kids camps",
]

_YELP_CATEGORIES = (
    "kids_activities,childcare,childclns,gymnastics,martialarts,"
    "swimlessons,tutoring,dance_studios,musicvideo,arts"
)


class YelpCrawler(BaseCrawler):
    """Searches Yelp Fusion API for kids activities near RTP."""

    BASE_URL = "https://api.yelp.com/v3/businesses/search"

    def __init__(self, api_key: str):
        self.api_key = api_key

    def crawl(self) -> list[dict]:
        seen: set[str] = set()
        results: list[dict] = []

        for term in _YELP_SEARCH_TERMS:
            for biz in self._search(term):
                biz_id = biz.get("id", "")
                if biz_id not in seen:
                    seen.add(biz_id)
                    results.append(self._normalize(biz))

        logger.info("YelpCrawler: fetched %d unique businesses", len(results))
        return results

    def _search(self, term: str) -> list[dict]:
        headers = {"Authorization": f"Bearer {self.api_key}"}
        params = {
            "term": term,
            "latitude": config.latitude,
            "longitude": config.longitude,
            "radius": config.search_radius_meters,
            "limit": 50,
            "categories": _YELP_CATEGORIES,
        }
        try:
            resp = requests.get(self.BASE_URL, headers=headers, params=params, timeout=15)
            resp.raise_for_status()
            return resp.json().get("businesses", [])
        except Exception as exc:
            logger.warning("Yelp search failed for '%s': %s", term, exc)
            return []

    @staticmethod
    def _normalize(biz: dict) -> dict:
        loc = biz.get("location", {})
        parts = [loc.get("address1", ""), loc.get("city", ""), loc.get("state", ""), loc.get("zip_code", "")]
        address = ", ".join(p for p in parts if p)
        cats = [c["title"] for c in biz.get("categories", [])]
        rating = biz.get("rating")
        review_count = biz.get("review_count", 0)
        desc_parts = [", ".join(cats)]
        if rating:
            desc_parts.append(f"Yelp rating {rating}/5 ({review_count} reviews)")
        return {
            "title": biz.get("name", ""),
            "description": ". ".join(desc_parts),
            "address": address,
            "location": loc.get("city", ""),
            "url": biz.get("url", ""),
            "phone": biz.get("display_phone", ""),
            "price": biz.get("price", ""),
            "schedule": "",
            "source": "yelp",
            "raw_data": json.dumps({"yelp_id": biz.get("id"), "categories": cats}),
        }


# ── Public entry point ────────────────────────────────────────────────────────

def crawl_all() -> list[dict]:
    """Run all configured crawlers and return deduplicated raw activity dicts."""
    crawlers: list[BaseCrawler] = [SeedDataCrawler()]

    if config.yelp_api_key:
        crawlers.append(YelpCrawler(config.yelp_api_key))
        logger.info("YelpCrawler enabled")
    else:
        logger.info("YELP_API_KEY not set — skipping Yelp crawler")

    raw: list[dict] = []
    for crawler in crawlers:
        try:
            raw.extend(crawler.crawl())
        except Exception as exc:
            logger.error("%s failed: %s", type(crawler).__name__, exc)

    # Deduplicate by URL, then by (title, source)
    seen_urls: set[str] = set()
    seen_keys: set[tuple] = set()
    unique: list[dict] = []
    for item in raw:
        url = item.get("url", "").split("?")[0].rstrip("/")
        key = (item.get("title", "").lower().strip(), item.get("source", ""))
        if url and url in seen_urls:
            continue
        if key in seen_keys:
            continue
        if url:
            seen_urls.add(url)
        seen_keys.add(key)
        unique.append(item)

    logger.info("crawl_all: %d unique activities across all sources", len(unique))
    return unique
