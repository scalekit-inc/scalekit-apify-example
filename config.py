"""
config.py — centralised environment variable loading
=====================================================
All env vars are read here once. Required vars raise a clear error if missing.
Optional vars fall back to sensible defaults.

Import this module at the top of any file that needs config:
    from config import cfg
"""

import os
from dotenv import load_dotenv

load_dotenv()


def _require(key: str) -> str:
    """Return the value of a required env var, or raise a clear error."""
    value = os.environ.get(key)
    if not value:
        raise EnvironmentError(
            f"Missing required environment variable: {key}\n"
            f"See .env.example for reference."
        )
    return value


def _optional(key: str, default: str) -> str:
    """Return the value of an optional env var, falling back to default."""
    return os.environ.get(key) or default


class Config:
    # --- Scalekit (required) ---
    SCALEKIT_ENVIRONMENT_URL = _require("SCALEKIT_ENVIRONMENT_URL")
    SCALEKIT_CLIENT_ID      = _require("SCALEKIT_CLIENT_ID")
    SCALEKIT_CLIENT_SECRET  = _require("SCALEKIT_CLIENT_SECRET")
    SCALEKIT_CONNECTION_NAME = _require("SCALEKIT_CONNECTION_NAME")
    SCALEKIT_USER_IDENTIFIER = _require("SCALEKIT_USER_IDENTIFIER")

    # --- Apify (required) ---
    APIFY_TOKEN             = _require("APIFY_TOKEN")

    # --- Apify actor (optional — override if you want a different Maps actor) ---
    APIFY_GOOGLE_MAPS_ACTOR = _optional("APIFY_GOOGLE_MAPS_ACTOR", "nwua9Gu5YrADL7ZDj")

    # --- Search config (optional) ---
    SEARCH_QUERY    = _optional("SEARCH_QUERY",    "restaurant")
    SEARCH_LOCATION = _optional("SEARCH_LOCATION", "San Francisco, USA")
    MAX_RESULTS     = int(_optional("MAX_RESULTS",  "10"))
    MAX_REVIEWS     = int(_optional("MAX_REVIEWS",  "10"))

    # --- LLM (required — whichever provider you use) ---
    # At least one of these must be set depending on the model in agent.py
    OPENAI_API_KEY    = os.environ.get("OPENAI_API_KEY")
    ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY")


cfg = Config()
