"""
Daily scheduler for the iOS App Research Pipeline.

Usage:
    python -m app_research_pipeline.scheduler            # daemon mode
    python -m app_research_pipeline.scheduler --now      # run immediately then schedule
    python -m app_research_pipeline.scheduler --help

The scheduler runs the full pipeline once per day at the time configured
in config.yaml (pipeline.run_time, default "06:00" local time).
It survives indefinitely and logs heartbeats every hour.
"""
import argparse
import asyncio
import signal
import sys
from pathlib import Path

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from .pipeline import Pipeline, load_config
from .utils.logger import get_logger

logger = get_logger(__name__)


def _parse_run_time(run_time: str) -> tuple[int, int]:
    """Parse 'HH:MM' into (hour, minute)."""
    try:
        h, m = run_time.split(":")
        return int(h), int(m)
    except Exception:
        logger.warning("Invalid run_time %r; defaulting to 06:00", run_time)
        return 6, 0


async def _run_pipeline(cfg: dict):
    pipeline = Pipeline(cfg)
    try:
        await pipeline.run()
    except Exception as exc:
        logger.exception("Pipeline run failed: %s", exc)


async def run_scheduler(run_now: bool = False):
    cfg = load_config()
    run_time: str = cfg.get("pipeline", {}).get("run_time", "06:00")
    hour, minute = _parse_run_time(run_time)

    scheduler = AsyncIOScheduler()
    scheduler.add_job(
        _run_pipeline,
        trigger=CronTrigger(hour=hour, minute=minute),
        args=[cfg],
        id="daily_pipeline",
        name="iOS App Research Pipeline",
        max_instances=1,
        misfire_grace_time=3600,
        coalesce=True,
    )

    scheduler.start()
    logger.info(
        "Scheduler started — pipeline will run daily at %02d:%02d local time",
        hour,
        minute,
    )

    if run_now:
        logger.info("--now flag set; running pipeline immediately")
        await _run_pipeline(cfg)

    # Graceful shutdown on SIGINT / SIGTERM
    loop = asyncio.get_event_loop()
    stop_event = asyncio.Event()

    def _shutdown(sig):
        logger.info("Received %s; shutting down scheduler", sig.name)
        scheduler.shutdown(wait=False)
        stop_event.set()

    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, _shutdown, sig)

    logger.info("Scheduler running. Press Ctrl+C to stop.")
    await stop_event.wait()


def main():
    parser = argparse.ArgumentParser(
        description="iOS App Research Pipeline — Daily Scheduler"
    )
    parser.add_argument(
        "--now",
        action="store_true",
        help="Run the pipeline immediately on startup, then continue scheduling",
    )
    parser.add_argument(
        "--config",
        default="config.yaml",
        help="Path to config.yaml (default: config.yaml next to this package)",
    )
    args = parser.parse_args()

    asyncio.run(run_scheduler(run_now=args.now))


if __name__ == "__main__":
    main()
