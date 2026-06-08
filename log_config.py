"""
Logging configuration for the trading bot.

Two handlers are set up:
  - StreamHandler  → INFO and above to stdout (concise, human-readable)
  - RotatingFileHandler → DEBUG and above to logs/trading_bot.log

Call `setup_logging()` once at application start.
"""

from __future__ import annotations

import logging
import logging.handlers
import os
import sys


LOG_DIR = os.path.join(os.path.dirname(__file__), "logs")
LOG_FILE = os.path.join(LOG_DIR, "trading_bot.log")

# Max 5 MB per file, keep 3 backups
MAX_BYTES = 5 * 1024 * 1024
BACKUP_COUNT = 3


def setup_logging(verbose: bool = False) -> None:
    """
    Configure root logger for the trading_bot namespace.

    Parameters
    ----------
    verbose : If True, also emit DEBUG lines to the console.
    """
    os.makedirs(LOG_DIR, exist_ok=True)

    root_logger = logging.getLogger("trading_bot")
    root_logger.setLevel(logging.DEBUG)          # capture everything; handlers filter

    # ------------------------------------------------------------------
    # Formatter
    # ------------------------------------------------------------------
    file_fmt = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S",
    )
    console_fmt = logging.Formatter(
        fmt="%(levelname)-8s %(message)s",
    )

    # ------------------------------------------------------------------
    # File handler – DEBUG+
    # ------------------------------------------------------------------
    fh = logging.handlers.RotatingFileHandler(
        LOG_FILE, maxBytes=MAX_BYTES, backupCount=BACKUP_COUNT, encoding="utf-8"
    )
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(file_fmt)

    # ------------------------------------------------------------------
    # Console handler – INFO+ (DEBUG+ if --verbose)
    # ------------------------------------------------------------------
    ch = logging.StreamHandler(sys.stdout)
    ch.setLevel(logging.DEBUG if verbose else logging.INFO)
    ch.setFormatter(console_fmt)

    root_logger.addHandler(fh)
    root_logger.addHandler(ch)

    root_logger.debug("Logging initialised. log_file=%s verbose=%s", LOG_FILE, verbose)
