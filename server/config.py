"""Configuration management."""

import json
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
CONFIG_PATH = BASE_DIR / "config.json"
SESSIONS_DIR = BASE_DIR / "sessions"


def load_config() -> dict:
    """Load configuration from config.json."""
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def get_config() -> dict:
    """Get config, fallback to env vars for sensitive fields."""
    config = load_config()
    # Allow env var override for API key
    env_key = os.environ.get("OPENAI_API_KEY")
    if env_key:
        config["llm"]["api_key"] = env_key
    return config
