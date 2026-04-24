import logging
import logging.handlers
import os
from pathlib import Path


def get_logger(name: str, config: dict | None = None) -> logging.Logger:
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger

    level = logging.INFO
    log_file = "./logs/pipeline.log"
    max_bytes = 10_485_760
    backup_count = 5

    if config:
        level = getattr(logging, config.get("level", "INFO").upper(), logging.INFO)
        log_file = config.get("file", log_file)
        max_bytes = config.get("max_bytes", max_bytes)
        backup_count = config.get("backup_count", backup_count)

    logger.setLevel(level)

    fmt = logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(name)-30s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # Console handler
    ch = logging.StreamHandler()
    ch.setLevel(level)
    ch.setFormatter(fmt)
    logger.addHandler(ch)

    # Rotating file handler
    Path(log_file).parent.mkdir(parents=True, exist_ok=True)
    fh = logging.handlers.RotatingFileHandler(
        log_file, maxBytes=max_bytes, backupCount=backup_count
    )
    fh.setLevel(level)
    fh.setFormatter(fmt)
    logger.addHandler(fh)

    return logger
