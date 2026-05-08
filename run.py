#!/usr/bin/env python3
"""CLI entry point for the Kids Activities RTP pipeline.

Usage:
  python run.py seed       # Load curated seed data into DB
  python run.py crawl      # Crawl all sources, categorize with Claude, store new activities
  python run.py notify     # Send weekly digests to confirmed subscribers
  python run.py pipeline   # crawl + notify (full run)
  python run.py api        # Start the Flask REST API server
  python run.py schedule   # Run on a weekly schedule (crawl Friday morning, notify Friday noon)

Flags:
  --dry-run   Simulate notifications without sending emails/SMS
  --debug     Enable DEBUG logging
"""

import argparse
import logging
import sys

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)-8s %(name)s  %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)


def main():
    parser = argparse.ArgumentParser(
        description="Kids Activities RTP – pipeline & API",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument(
        "command",
        choices=["seed", "crawl", "notify", "pipeline", "api", "schedule"],
    )
    parser.add_argument("--dry-run", action="store_true", help="Simulate notifications without sending")
    parser.add_argument("--debug", action="store_true", help="Enable debug logging")
    args = parser.parse_args()

    if args.debug:
        logging.getLogger().setLevel(logging.DEBUG)

    # Always initialise DB before anything else
    from kids_activities.database import init_db
    init_db()

    if args.command == "seed":
        from kids_activities.pipeline import run_seed
        run_seed()

    elif args.command == "crawl":
        from kids_activities.pipeline import run_crawl
        n = run_crawl()
        print(f"Done: {n} new activities saved.")

    elif args.command == "notify":
        from kids_activities.pipeline import run_notify
        n = run_notify(dry_run=args.dry_run)
        print(f"Done: {n} subscribers notified{'(dry run)' if args.dry_run else ''}.")

    elif args.command == "pipeline":
        from kids_activities.pipeline import run_pipeline
        run_pipeline(dry_run=args.dry_run)
        print("Pipeline complete.")

    elif args.command == "api":
        from kids_activities.api import create_app
        from kids_activities.config import config
        app = create_app()
        print(f"Starting API on http://0.0.0.0:{config.api_port}")
        app.run(host="0.0.0.0", port=config.api_port, debug=args.debug)

    elif args.command == "schedule":
        _run_scheduler(dry_run=args.dry_run)


def _run_scheduler(dry_run: bool = False):
    try:
        import schedule
        import time
    except ImportError:
        print("ERROR: 'schedule' package not installed. Run: pip install schedule", file=sys.stderr)
        sys.exit(1)

    from kids_activities.pipeline import run_crawl, run_notify

    def crawl_job():
        logging.info("Scheduled crawl starting...")
        run_crawl()

    def notify_job():
        logging.info("Scheduled notify starting...")
        run_notify(dry_run=dry_run)

    # Every Friday at 8 AM — crawl for new activities
    schedule.every().friday.at("08:00").do(crawl_job)
    # Every Friday at 10 AM — send digests after crawl has finished
    schedule.every().friday.at("10:00").do(notify_job)

    logging.info(
        "Scheduler running (crawl: Fri 08:00, notify: Fri 10:00)%s. Ctrl+C to stop.",
        " [DRY RUN]" if dry_run else "",
    )

    while True:
        schedule.run_pending()
        time.sleep(30)


if __name__ == "__main__":
    main()
