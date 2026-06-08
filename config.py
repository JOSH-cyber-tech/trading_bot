"""
Configuration loader.

Credentials are read from environment variables (recommended) or
from a .env file in the project root via python-dotenv (optional).

Priority:
  1. Explicit CLI flags (--api-key / --api-secret)
  2. Environment variables BINANCE_API_KEY / BINANCE_API_SECRET
  3. .env file in current working directory
"""

from __future__ import annotations

import os

# Optional: support .env files without making dotenv a hard dependency
try:
    from dotenv import load_dotenv  # type: ignore

    load_dotenv()
except ImportError:
    pass


def get_credentials(
    api_key: str | None = None,
    api_secret: str | None = None,
) -> tuple[str, str]:
    """
    Return (api_key, api_secret), pulling from env if not supplied.

    Raises
    ------
    EnvironmentError if either credential is still missing.
    """
    key = api_key or os.getenv("BINANCE_API_KEY", "")
    secret = api_secret or os.getenv("BINANCE_API_SECRET", "")

    missing = []
    if not key:
        missing.append("BINANCE_API_KEY")
    if not secret:
        missing.append("BINANCE_API_SECRET")

    if missing:
        raise EnvironmentError(
            f"Missing credentials: {', '.join(missing)}. "
            "Set them as environment variables or pass --api-key / --api-secret."
        )

    return key, secret
