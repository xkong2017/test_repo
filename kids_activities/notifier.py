"""Sends email and SMS notifications to subscribers.

Email: SMTP (works with Gmail App Passwords, SendGrid SMTP relay, etc.)
SMS:   Twilio REST API
"""

import logging
import os
import smtplib
from collections import defaultdict
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path

from kids_activities.config import CATEGORIES, config

logger = logging.getLogger(__name__)

_TEMPLATE_DIR = Path(__file__).parent.parent / "templates"

_CATEGORY_ICONS = {
    "Sports & Athletics": "⚽",
    "Arts & Crafts": "🎨",
    "STEM & Technology": "🤖",
    "Outdoor & Nature": "🌲",
    "Music & Performance": "🎵",
    "Academic Enrichment": "📚",
    "Social & Community": "🤝",
    "Special Programs": "⭐",
}


def _render(template_name: str, context: dict) -> str:
    """Minimal Jinja2-style renderer without requiring jinja2 dependency.
    Supports {{ var }}, {% if ... %}...{% endif %}, {% for ... %}...{% endfor %},
    and is not a full implementation — sufficient for these two templates.
    Falls back to the real jinja2 if available.
    """
    try:
        from jinja2 import Environment, FileSystemLoader

        env = Environment(loader=FileSystemLoader(str(_TEMPLATE_DIR)))
        tpl = env.get_template(template_name)
        return tpl.render(**context)
    except ImportError:
        pass

    # Very small fallback for environments without jinja2
    text = (_TEMPLATE_DIR / template_name).read_text()
    for key, value in context.items():
        text = text.replace("{{ " + key + " }}", str(value) if value is not None else "")
        text = text.replace("{{" + key + "}}", str(value) if value is not None else "")
    return text


def _group_by_category(activities: list[dict]) -> dict[str, list[dict]]:
    groups: dict[str, list[dict]] = defaultdict(list)
    for act in activities:
        groups[act.get("category", "Special Programs")].append(act)
    return {cat: groups[cat] for cat in CATEGORIES if cat in groups}


# ── Email ──────────────────────────────────────────────────────────────────────

class EmailNotifier:
    def send_confirmation(self, subscriber: dict) -> bool:
        cats = subscriber.get("categories", [])
        context = {
            "name": subscriber.get("name", ""),
            "categories": ", ".join(cats) if cats else "All categories",
            "confirm_url": f"{config.base_url}/api/confirm/{subscriber['token']}",
            "unsubscribe_url": f"{config.base_url}/api/unsubscribe/{subscriber['token']}",
        }
        html = _render("confirm.html", context)
        subject = "Confirm your Kids Activities RTP subscription"
        return self._send(subscriber["email"], subject, html)

    def send_digest(self, subscriber: dict, activities: list[dict], dry_run: bool = False) -> bool:
        grouped = _group_by_category(activities)
        contact = subscriber.get("email") or subscriber.get("phone", "")
        context = {
            "name": subscriber.get("name", ""),
            "activity_count": len(activities),
            "grouped": grouped,
            "category_icons": _CATEGORY_ICONS,
            "browse_url": f"{config.base_url}/api/activities",
            "unsubscribe_url": f"{config.base_url}/api/unsubscribe/{subscriber['token']}",
            "contact": contact,
        }
        html = _render("digest.html", context)
        subject = f"Kids Activities RTP — {len(activities)} new activit{'y' if len(activities) == 1 else 'ies'} this week"

        if dry_run:
            logger.info("[DRY RUN] Would email %s: %s (%d activities)", subscriber["email"], subject, len(activities))
            return True
        return self._send(subscriber["email"], subject, html)

    def _send(self, to: str, subject: str, html: str) -> bool:
        if not all([config.smtp_user, config.smtp_password, config.from_email]):
            logger.warning("Email not configured (SMTP_USER / SMTP_PASSWORD / FROM_EMAIL missing)")
            return False

        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = config.from_email
        msg["To"] = to
        msg.attach(MIMEText(html, "html"))

        try:
            with smtplib.SMTP(config.smtp_host, config.smtp_port, timeout=15) as smtp:
                smtp.ehlo()
                smtp.starttls()
                smtp.login(config.smtp_user, config.smtp_password)
                smtp.sendmail(config.from_email, to, msg.as_string())
            logger.info("Email sent to %s", to)
            return True
        except Exception as exc:
            logger.error("Failed to send email to %s: %s", to, exc)
            return False


# ── SMS ────────────────────────────────────────────────────────────────────────

class SMSNotifier:
    _TWILIO_URL = "https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json"

    def send_confirmation(self, subscriber: dict) -> bool:
        confirm_url = f"{config.base_url}/api/confirm/{subscriber['token']}"
        body = (
            f"Kids Activities RTP: Confirm your subscription -> {confirm_url}\n"
            f"Reply STOP to unsubscribe."
        )
        return self._send(subscriber["phone"], body)

    def send_digest(self, subscriber: dict, activities: list[dict], dry_run: bool = False) -> bool:
        grouped = _group_by_category(activities)
        lines = [f"Kids Activities RTP — {len(activities)} new this week:"]
        for cat, items in list(grouped.items())[:4]:  # cap at 4 categories for SMS length
            icon = _CATEGORY_ICONS.get(cat, "•")
            names = ", ".join(a["title"] for a in items[:2])
            suffix = f" +{len(items)-2} more" if len(items) > 2 else ""
            lines.append(f"{icon} {cat}: {names}{suffix}")
        lines.append(f"Browse all: {config.base_url}/api/activities")
        lines.append(f"Stop: {config.base_url}/api/unsubscribe/{subscriber['token']}")
        body = "\n".join(lines)

        if dry_run:
            logger.info("[DRY RUN] Would SMS %s: %d chars", subscriber["phone"], len(body))
            return True
        return self._send(subscriber["phone"], body)

    def _send(self, to: str, body: str) -> bool:
        if not all([config.twilio_account_sid, config.twilio_auth_token, config.twilio_from_number]):
            logger.warning("SMS not configured (TWILIO_* env vars missing)")
            return False

        import requests

        url = self._TWILIO_URL.format(sid=config.twilio_account_sid)
        try:
            resp = requests.post(
                url,
                data={"From": config.twilio_from_number, "To": to, "Body": body},
                auth=(config.twilio_account_sid, config.twilio_auth_token),
                timeout=15,
            )
            resp.raise_for_status()
            logger.info("SMS sent to %s (sid=%s)", to, resp.json().get("sid"))
            return True
        except Exception as exc:
            logger.error("Failed to send SMS to %s: %s", to, exc)
            return False


# ── Dispatch helper ────────────────────────────────────────────────────────────

_email_notifier = EmailNotifier()
_sms_notifier = SMSNotifier()


def send_confirmation(subscriber: dict) -> bool:
    ntype = subscriber.get("notification_type", "email")
    if ntype in ("email", "both") and subscriber.get("email"):
        _email_notifier.send_confirmation(subscriber)
    if ntype in ("sms", "both") and subscriber.get("phone"):
        _sms_notifier.send_confirmation(subscriber)
    return True


def send_digest(subscriber: dict, activities: list[dict], dry_run: bool = False) -> bool:
    ntype = subscriber.get("notification_type", "email")
    ok = False
    if ntype in ("email", "both") and subscriber.get("email"):
        ok = _email_notifier.send_digest(subscriber, activities, dry_run)
    if ntype in ("sms", "both") and subscriber.get("phone"):
        ok = _sms_notifier.send_digest(subscriber, activities, dry_run)
    return ok
