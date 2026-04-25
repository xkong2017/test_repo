"""Flask REST API for browsing activities and managing subscriptions."""

import logging
from functools import wraps

from flask import Flask, jsonify, request

from kids_activities import database as db
from kids_activities.config import CATEGORIES, config
from kids_activities.notifier import send_confirmation

logger = logging.getLogger(__name__)


def create_app() -> Flask:
    app = Flask(__name__, template_folder="../templates")
    app.secret_key = config.api_secret_key

    try:
        from flask_cors import CORS
        CORS(app)
    except ImportError:
        pass

    db.init_db()

    # ── Activities ────────────────────────────────────────────────────────────

    @app.get("/api/activities")
    def list_activities():
        """Browse activities with optional filters.

        Query params: category, age, location, search, limit (default 50), offset (default 0)
        """
        category = request.args.get("category")
        age = request.args.get("age", type=int)
        location = request.args.get("location")
        search = request.args.get("search")
        limit = min(request.args.get("limit", 50, type=int), 200)
        offset = request.args.get("offset", 0, type=int)

        if category and category not in CATEGORIES:
            return jsonify({"error": f"Unknown category. Valid: {CATEGORIES}"}), 400

        activities = db.get_activities(
            category=category,
            age=age,
            location=location,
            search=search,
            limit=limit,
            offset=offset,
        )
        return jsonify({"activities": activities, "count": len(activities)})

    @app.get("/api/categories")
    def list_categories():
        """Return all categories that have at least one activity."""
        active = db.get_categories()
        all_cats = [
            {"name": c, "has_activities": c in active}
            for c in CATEGORIES
        ]
        return jsonify({"categories": all_cats})

    # ── Subscriptions ─────────────────────────────────────────────────────────

    @app.post("/api/subscribe")
    def subscribe():
        """Create a new subscription.

        Body (JSON):
          name              string  optional
          email             string  required if notification_type is 'email' or 'both'
          phone             string  required if notification_type is 'sms' or 'both'
          notification_type string  'email' | 'sms' | 'both'  (default 'email')
          categories        list    subset of CATEGORIES; empty = all
        """
        data = request.get_json(silent=True) or {}

        name = data.get("name", "").strip()
        email = (data.get("email") or "").strip().lower() or None
        phone = (data.get("phone") or "").strip() or None
        ntype = data.get("notification_type", "email")
        categories = data.get("categories", [])

        if ntype not in ("email", "sms", "both"):
            return jsonify({"error": "notification_type must be 'email', 'sms', or 'both'"}), 400
        if ntype in ("email", "both") and not email:
            return jsonify({"error": "email is required for email/both notification_type"}), 400
        if ntype in ("sms", "both") and not phone:
            return jsonify({"error": "phone is required for sms/both notification_type"}), 400

        unknown = [c for c in categories if c not in CATEGORIES]
        if unknown:
            return jsonify({"error": f"Unknown categories: {unknown}. Valid: {CATEGORIES}"}), 400

        try:
            subscriber = db.create_subscriber(name, email, phone, ntype, categories)
        except Exception as exc:
            if "UNIQUE constraint" in str(exc):
                return jsonify({"error": "Email or phone already subscribed"}), 409
            logger.error("subscribe error: %s", exc)
            return jsonify({"error": "Internal error"}), 500

        send_confirmation(subscriber)

        return jsonify({
            "message": "Subscription created. Please confirm via the link sent to you.",
            "id": subscriber["id"],
        }), 201

    @app.get("/api/confirm/<token>")
    def confirm(token: str):
        """Confirm a subscription via the token from the confirmation email/SMS."""
        ok = db.confirm_subscriber(token)
        if ok:
            return jsonify({"message": "Subscription confirmed. You'll receive weekly digests."})
        return jsonify({"error": "Invalid or already-confirmed token"}), 404

    @app.get("/api/unsubscribe/<token>")
    @app.post("/api/unsubscribe/<token>")
    def unsubscribe(token: str):
        """Unsubscribe using the token from any digest email/SMS."""
        ok = db.unsubscribe(token)
        if ok:
            return jsonify({"message": "You've been unsubscribed. Sorry to see you go!"})
        return jsonify({"error": "Token not found"}), 404

    # ── Health ────────────────────────────────────────────────────────────────

    @app.get("/api/health")
    def health():
        return jsonify({"status": "ok"})

    return app
