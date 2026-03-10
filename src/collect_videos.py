from __future__ import annotations

import logging

import pandas as pd
from tqdm import tqdm

from src.config import MAX_RECENT_VIDEOS_PER_CHANNEL, VIDEO_METRICS_PATH
from src.utils import chunked, to_int
from src.youtube_client import YouTubeAPIError, YouTubeClient


LOGGER = logging.getLogger(__name__)


def collect_video_metrics(channel_metrics_df: pd.DataFrame, client: YouTubeClient) -> pd.DataFrame:
    channel_ids = (
        channel_metrics_df["channel_id"].dropna().astype(str).drop_duplicates().tolist()
        if "channel_id" in channel_metrics_df.columns
        else []
    )
    channel_title_lookup = (
        channel_metrics_df.set_index("channel_id")["channel_title"].to_dict()
        if {"channel_id", "channel_title"}.issubset(channel_metrics_df.columns)
        else {}
    )

    rows: list[dict] = []

    for channel_id in tqdm(channel_ids, desc="Collecting video metrics"):
        try:
            search_payload = client.search_videos_for_channel(
                channel_id=channel_id,
                max_results=MAX_RECENT_VIDEOS_PER_CHANNEL,
            )
        except YouTubeAPIError as exc:
            LOGGER.warning("Video search failed | channel_id=%s | error=%s", channel_id, exc)
            continue

        video_ids: list[str] = []
        for item in search_payload.get("items", []):
            vid = item.get("id", {}).get("videoId")
            if vid:
                video_ids.append(vid)

        unique_video_ids = list(dict.fromkeys(video_ids))
        if not unique_video_ids:
            continue

        for video_id_chunk in chunked(unique_video_ids, 50):
            try:
                details_payload = client.get_videos(video_id_chunk)
            except YouTubeAPIError as exc:
                LOGGER.warning(
                    "Video details failed | channel_id=%s | chunk_size=%s | error=%s",
                    channel_id,
                    len(video_id_chunk),
                    exc,
                )
                continue

            for item in details_payload.get("items", []):
                snippet = item.get("snippet", {})
                stats = item.get("statistics", {})
                content = item.get("contentDetails", {})
                rows.append(
                    {
                        "channel_id": snippet.get("channelId", channel_id),
                        "channel_title": channel_title_lookup.get(
                            snippet.get("channelId", channel_id),
                            snippet.get("channelTitle", ""),
                        ),
                        "video_id": item.get("id", ""),
                        "video_title": snippet.get("title", ""),
                        "published_at": snippet.get("publishedAt", ""),
                        "view_count": to_int(stats.get("viewCount"), default=0),
                        "like_count": to_int(stats.get("likeCount"), default=0),
                        "comment_count": to_int(stats.get("commentCount"), default=0),
                        "duration": content.get("duration", ""),
                        "tags_count": len(snippet.get("tags", []) or []),
                        "category_id": snippet.get("categoryId", ""),
                    }
                )

    df = pd.DataFrame(rows).drop_duplicates(subset=["video_id"]).reset_index(drop=True)
    VIDEO_METRICS_PATH.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(VIDEO_METRICS_PATH, index=False, encoding="utf-8")
    LOGGER.info("Saved video metrics: %s rows -> %s", len(df), VIDEO_METRICS_PATH)
    return df
