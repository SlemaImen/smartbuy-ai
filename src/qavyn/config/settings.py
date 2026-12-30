"""Global project settings."""

from pathlib import Path

# src/qavyn/config/settings.py -> the folder that holds src/, data/ and .env
PROJECT_ROOT = Path(__file__).resolve().parents[3]

DEFAULT_CURRENCY = "EUR"
MAX_RESULTS_PER_PLATFORM = 40
SUPPORTED_COUNTRIES = ["BE", "FR", "NL", "DE"]
SERPAPI_ENGINE = "google_shopping"
