from __future__ import annotations

import logging

import pandas as pd
from tqdm import tqdm

from src.config import CHANNEL_METRICS_PATH
from src.utils import chunked, to_int
from src.youtube_client import YouTubeAPIError, YouTubeClient


LOGGER = logging.getLogger(__name__)


def collect_channel_metrics(seed_channels_df: pd.DataFrame, client: YouTubeClient) -> pd.DataFrame:
    unique_channel_ids = (
        seed_channels_df["channel_id"].dropna().astype(str).drop_duplicates().tolist()
        if "channel_id" in seed_channels_df.columns
        else []
    )
    rows: list[dict] = []

    for channel_id_chunk in tqdm(list(chunked(unique_channel_ids, 50)), desc="Collecting channel metrics"):
        try:
            payload = client.get_channels(channel_id_chunk)
        except YouTubeAPIError as exc:
            LOGGER.warning("Channel metrics request failed for chunk of %s IDs: %s", len(channel_id_chunk), exc)
            continue

        for item in payload.get("items", []):
            snippet = item.get("snippet", {})
            stats = item.get("statistics", {})
            rows.append(
                {
                    "channel_id": item.get("id", ""),
                    "channel_title": snippet.get("title", ""),
                    "description": snippet.get("description", ""),
                    "custom_url": snippet.get("customUrl", ""),
                    "published_at": snippet.get("publishedAt", ""),
                    "country": snippet.get("country", ""),
                    "subscriber_count": to_int(stats.get("subscriberCount"), default=0),
                    "video_count": to_int(stats.get("videoCount"), default=0),
                    "view_count": to_int(stats.get("viewCount"), default=0),
                }
            )

    df = pd.DataFrame(rows).drop_duplicates(subset=["channel_id"]).reset_index(drop=True)
    CHANNEL_METRICS_PATH.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(CHANNEL_METRICS_PATH, index=False, encoding="utf-8")
    LOGGER.info("Saved channel metrics: %s rows -> %s", len(df), CHANNEL_METRICS_PATH)
    return df
