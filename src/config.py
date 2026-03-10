from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent.parent
DATA_RAW_DIR = BASE_DIR / "data" / "raw"
DATA_PROCESSED_DIR = BASE_DIR / "data" / "processed"
LOGS_DIR = BASE_DIR / "logs"

SEED_CHANNELS_PATH = DATA_RAW_DIR / "seed_channels.csv"
CHANNEL_METRICS_PATH = DATA_RAW_DIR / "channel_metrics.csv"
VIDEO_METRICS_PATH = DATA_RAW_DIR / "video_metrics.csv"
CREATOR_FEATURES_PATH = DATA_PROCESSED_DIR / "creator_features.csv"
VIDEO_FEATURES_PATH = DATA_PROCESSED_DIR / "video_features.csv"
SUMMARY_PATH = LOGS_DIR / "pipeline_summary.json"

CATEGORIES = ["beauty", "fitness", "food", "travel", "lifestyle"]

# Conservative defaults; easy to tune down if quota gets tight.
TARGET_CHANNELS_PER_CATEGORY = 40
MAX_QUERY_PAGES = 4
MAX_RECENT_VIDEOS_PER_CHANNEL = 20
REQUEST_SLEEP_SECONDS = 0.1


CATEGORY_QUERIES: dict[str, list[str]] = {
    "beauty": [
        "beauty creator",
        "beauty tutorials",
        "makeup channel",
    ],
    "fitness": [
        "fitness coach",
        "workout channel",
        "home fitness creator",
    ],
    "food": [
        "food creator",
        "recipe channel",
        "cooking tutorials",
    ],
    "travel": [
        "travel vlogger",
        "travel guide channel",
        "budget travel creator",
    ],
    "lifestyle": [
        "lifestyle creator",
        "daily vlog channel",
        "lifestyle tips",
    ],
}


@dataclass(frozen=True)
class Settings:
    youtube_api_key: str


def missing_key_help_message() -> str:
    return (
        "Missing YOUTUBE_API_KEY.\n"
        "Create a .env file in the project root and add your key.\n"
        "Example:\n"
        "  cp .env.example .env\n"
        "  # then edit .env and set: YOUTUBE_API_KEY=your_real_key"
    )


def ensure_directories() -> None:
    DATA_RAW_DIR.mkdir(parents=True, exist_ok=True)
    DATA_PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    LOGS_DIR.mkdir(parents=True, exist_ok=True)


def load_settings() -> Settings:
    load_dotenv(BASE_DIR / ".env")
    api_key = os.getenv("YOUTUBE_API_KEY", "").strip()
    return Settings(youtube_api_key=api_key)
