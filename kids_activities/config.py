import os
from dataclasses import dataclass, field
from dotenv import load_dotenv

load_dotenv()


@dataclass
class Config:
    db_path: str = field(default_factory=lambda: os.getenv("DB_PATH", "kids_activities.db"))

    anthropic_api_key: str = field(default_factory=lambda: os.getenv("ANTHROPIC_API_KEY", ""))

    smtp_host: str = field(default_factory=lambda: os.getenv("SMTP_HOST", "smtp.gmail.com"))
    smtp_port: int = field(default_factory=lambda: int(os.getenv("SMTP_PORT", "587")))
    smtp_user: str = field(default_factory=lambda: os.getenv("SMTP_USER", ""))
    smtp_password: str = field(default_factory=lambda: os.getenv("SMTP_PASSWORD", ""))
    from_email: str = field(default_factory=lambda: os.getenv("FROM_EMAIL", "noreply@kidsrtp.com"))

    twilio_account_sid: str = field(default_factory=lambda: os.getenv("TWILIO_ACCOUNT_SID", ""))
    twilio_auth_token: str = field(default_factory=lambda: os.getenv("TWILIO_AUTH_TOKEN", ""))
    twilio_from_number: str = field(default_factory=lambda: os.getenv("TWILIO_FROM_NUMBER", ""))

    yelp_api_key: str = field(default_factory=lambda: os.getenv("YELP_API_KEY", ""))

    # RTP center coordinates
    latitude: float = 35.8990
    longitude: float = -78.8659
    location_label: str = "Research Triangle Park, NC"
    search_radius_meters: int = 25000  # ~15 miles

    api_port: int = field(default_factory=lambda: int(os.getenv("API_PORT", "5000")))
    api_secret_key: str = field(default_factory=lambda: os.getenv("API_SECRET_KEY", "dev-secret-change-me"))
    base_url: str = field(default_factory=lambda: os.getenv("BASE_URL", "http://localhost:5000"))


config = Config()

CATEGORIES = [
    "Sports & Athletics",
    "Arts & Crafts",
    "STEM & Technology",
    "Outdoor & Nature",
    "Music & Performance",
    "Academic Enrichment",
    "Social & Community",
    "Special Programs",
]

CATEGORY_DESCRIPTIONS = {
    "Sports & Athletics": "Team sports, individual sports, martial arts, swimming, gymnastics, cheerleading",
    "Arts & Crafts": "Drawing, painting, pottery, sculpture, crafts, visual arts",
    "STEM & Technology": "Coding, robotics, science, math, engineering, computer science",
    "Outdoor & Nature": "Hiking, nature exploration, gardening, environmental education, outdoor adventure",
    "Music & Performance": "Music lessons, band, choir, theater, dance, performance arts",
    "Academic Enrichment": "Tutoring, test prep, reading, writing, language learning, homework help",
    "Social & Community": "Scouts, clubs, volunteer programs, leadership, community service",
    "Special Programs": "Activities for children with special needs, therapy programs, adaptive activities",
}
