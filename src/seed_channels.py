from __future__ import annotations

import logging

import pandas as pd
from tqdm import tqdm

from src.config import (
    CATEGORIES,
    CATEGORY_QUERIES,
    MAX_QUERY_PAGES,
    SEED_CHANNELS_PATH,
    TARGET_CHANNELS_PER_CATEGORY,
)
from src.youtube_client import YouTubeAPIError, YouTubeClient


LOGGER = logging.getLogger(__name__)


def collect_seed_channels(client: YouTubeClient) -> pd.DataFrame:
    rows: list[dict] = []
    global_seen_channels: set[str] = set()

    for category in tqdm(CATEGORIES, desc="Discovering channels by category"):
        category_count = 0
        queries = CATEGORY_QUERIES.get(category, [f"{category} creator"])
        LOGGER.info("Category discovery started: %s", category)

        for query in queries:
            if category_count >= TARGET_CHANNELS_PER_CATEGORY:
                break

            page_token: str | None = None
            for _ in range(MAX_QUERY_PAGES):
                if category_count >= TARGET_CHANNELS_PER_CATEGORY:
                    break
                try:
                    payload = client.search_channels(query=query, page_token=page_token, max_results=50)
                except YouTubeAPIError as exc:
                    LOGGER.warning(
                        "Seed channel search failed | category=%s | query=%s | error=%s",
                        category,
                        query,
                        exc,
                    )
                    break

                for item in payload.get("items", []):
                    snippet = item.get("snippet", {})
                    channel_id = snippet.get("channelId")
                    channel_title = snippet.get("channelTitle", "")

                    if not channel_id or channel_id in global_seen_channels:
                        continue

                    global_seen_channels.add(channel_id)
                    category_count += 1
                    rows.append(
                        {
                            "category": category,
                            "channel_id": channel_id,
                            "channel_title": channel_title,
                            "source_query": query,
                        }
                    )

                    if category_count >= TARGET_CHANNELS_PER_CATEGORY:
                        break

                page_token = payload.get("nextPageToken")
                if not page_token:
                    break

        LOGGER.info(
            "Category discovery done: %s | channels_found=%s | target=%s",
            category,
            category_count,
            TARGET_CHANNELS_PER_CATEGORY,
        )

    df = pd.DataFrame(rows).drop_duplicates(subset=["channel_id"]).reset_index(drop=True)
    SEED_CHANNELS_PATH.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(SEED_CHANNELS_PATH, index=False, encoding="utf-8")
    LOGGER.info("Saved seed channels: %s rows -> %s", len(df), SEED_CHANNELS_PATH)
    return df
