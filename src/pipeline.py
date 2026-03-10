from __future__ import annotations

import logging
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

from src.collect_channels import collect_channel_metrics
from src.collect_videos import collect_video_metrics
from src.config import (
    CHANNEL_METRICS_PATH,
    CREATOR_FEATURES_PATH,
    LOGS_DIR,
    SEED_CHANNELS_PATH,
    SUMMARY_PATH,
    VIDEO_FEATURES_PATH,
    VIDEO_METRICS_PATH,
    ensure_directories,
    load_settings,
    missing_key_help_message,
)
from src.seed_channels import collect_seed_channels
from src.utils import parse_iso8601_duration_to_seconds, save_json, setup_logging, to_float, to_int, utc_now_iso
from src.youtube_client import YouTubeAPIError, YouTubeClient


LOGGER = logging.getLogger(__name__)


def _minmax(series: pd.Series) -> pd.Series:
    series = series.fillna(0).astype(float)
    min_v = series.min()
    max_v = series.max()
    if max_v == min_v:
        return pd.Series([0.5] * len(series), index=series.index)
    return (series - min_v) / (max_v - min_v)


def _assign_creator_tier(subscriber_count: int) -> str:
    if subscriber_count < 10_000:
        return "nano"
    if subscriber_count < 100_000:
        return "micro"
    if subscriber_count < 1_000_000:
        return "mid"
    return "macro"


def _validate_non_empty_csv(path: Path, label: str) -> pd.DataFrame:
    if not path.exists():
        raise SystemExit(f"Expected output not found: {path}")
    df = pd.read_csv(path)
    if df.empty:
        raise SystemExit(f"{label} is empty: {path}. Pipeline stopped.")
    return df


def _log_duplicate_warning(df: pd.DataFrame, id_column: str, label: str) -> None:
    if id_column not in df.columns:
        LOGGER.warning("Duplicate check skipped: %s is missing column %s", label, id_column)
        return
    duplicate_count = int(df[id_column].duplicated().sum())
    if duplicate_count > 0:
        LOGGER.warning("%s has duplicate %s rows: %s", label, id_column, duplicate_count)


def _log_missing_engagement_warnings(video_df: pd.DataFrame) -> None:
    if video_df.empty:
        LOGGER.warning("video_metrics has no rows; engagement checks skipped.")
        return
    missing_views = int((video_df["view_count"] <= 0).sum()) if "view_count" in video_df.columns else 0
    missing_likes = int((video_df["like_count"] <= 0).sum()) if "like_count" in video_df.columns else 0
    missing_comments = int((video_df["comment_count"] <= 0).sum()) if "comment_count" in video_df.columns else 0

    if missing_views > 0 or missing_likes > 0 or missing_comments > 0:
        LOGGER.warning(
            "Potentially missing engagement metrics | views<=0: %s | likes<=0: %s | comments<=0: %s",
            missing_views,
            missing_likes,
            missing_comments,
        )


def build_video_features(video_df: pd.DataFrame) -> pd.DataFrame:
    if video_df.empty:
        result = pd.DataFrame(
            columns=[
                "channel_id",
                "channel_title",
                "video_id",
                "video_title",
                "published_at",
                "view_count",
                "like_count",
                "comment_count",
                "duration",
                "duration_seconds",
                "tags_count",
                "category_id",
                "engagement_proxy_video",
                "days_since_published",
            ]
        )
        result.to_csv(VIDEO_FEATURES_PATH, index=False, encoding="utf-8")
        return result

    df = video_df.copy()
    df["view_count"] = df["view_count"].apply(to_int)
    df["like_count"] = df["like_count"].apply(to_int)
    df["comment_count"] = df["comment_count"].apply(to_int)
    df["tags_count"] = df["tags_count"].apply(to_int)
    df["duration_seconds"] = df["duration"].apply(parse_iso8601_duration_to_seconds)
    df["published_at_dt"] = pd.to_datetime(df["published_at"], errors="coerce", utc=True)

    df["engagement_proxy_video"] = (
        (df["like_count"] + df["comment_count"]) / df["view_count"].replace(0, pd.NA)
    ).fillna(0.0)
    now_utc = datetime.now(timezone.utc)
    df["days_since_published"] = (now_utc - df["published_at_dt"]).dt.days.fillna(0).astype(int)

    output = df[
        [
            "channel_id",
            "channel_title",
            "video_id",
            "video_title",
            "published_at",
            "view_count",
            "like_count",
            "comment_count",
            "duration",
            "duration_seconds",
            "tags_count",
            "category_id",
            "engagement_proxy_video",
            "days_since_published",
        ]
    ].drop_duplicates(subset=["video_id"])

    output.to_csv(VIDEO_FEATURES_PATH, index=False, encoding="utf-8")
    LOGGER.info("Saved video features: %s rows -> %s", len(output), VIDEO_FEATURES_PATH)
    return output


def _calculate_recent_momentum(channel_videos: pd.DataFrame) -> float:
    if channel_videos.empty:
        return 0.0
    sorted_videos = channel_videos.sort_values("published_at_dt", ascending=False)
    recent = sorted_videos.head(5)["view_count"].mean()
    baseline = sorted_videos.iloc[5:]["view_count"].mean()
    if pd.isna(recent):
        return 0.0
    if pd.isna(baseline) or baseline <= 0:
        baseline = sorted_videos["view_count"].mean()
    if pd.isna(baseline) or baseline <= 0:
        return 0.0
    return float(recent / baseline)


def _calculate_consistency(channel_videos: pd.DataFrame) -> float:
    if channel_videos.empty:
        return 0.0
    mean_views = channel_videos["view_count"].mean()
    if mean_views <= 0:
        return 0.0
    std_views = channel_videos["view_count"].std(ddof=0)
    coeff_variation = (std_views / mean_views) if mean_views > 0 else 0
    # Higher is better: low variation yields score closer to 1.
    return float(1 / (1 + coeff_variation))


def build_creator_features(
    seed_df: pd.DataFrame, channel_df: pd.DataFrame, video_features_df: pd.DataFrame
) -> pd.DataFrame:
    if channel_df.empty:
        result = pd.DataFrame()
        result.to_csv(CREATOR_FEATURES_PATH, index=False, encoding="utf-8")
        return result

    channel_out = channel_df.copy()
    channel_out["subscriber_count"] = channel_out["subscriber_count"].apply(to_int)
    channel_out["video_count"] = channel_out["video_count"].apply(to_int)
    channel_out["view_count"] = channel_out["view_count"].apply(to_int)

    seed_mapping = (
        seed_df[["channel_id", "category"]]
        .dropna()
        .drop_duplicates(subset=["channel_id"])
        .rename(columns={"category": "seed_category"})
    )
    channel_out = channel_out.merge(seed_mapping, on="channel_id", how="left")

    vf = video_features_df.copy()
    if vf.empty:
        channel_out["avg_views"] = 0.0
        channel_out["avg_likes"] = 0.0
        channel_out["avg_comments"] = 0.0
        channel_out["engagement_proxy"] = 0.0
        channel_out["posting_frequency_90d"] = 0.0
        channel_out["recent_momentum_score"] = 0.0
        channel_out["consistency_score"] = 0.0
    else:
        vf["published_at_dt"] = pd.to_datetime(vf["published_at"], errors="coerce", utc=True)
        cutoff = datetime.now(timezone.utc) - timedelta(days=90)

        grouped = vf.groupby("channel_id", dropna=False).agg(
            avg_views=("view_count", "mean"),
            avg_likes=("like_count", "mean"),
            avg_comments=("comment_count", "mean"),
        )
        grouped["engagement_proxy"] = (
            (grouped["avg_likes"] + grouped["avg_comments"]) / grouped["avg_views"].replace(0, pd.NA)
        ).fillna(0.0)

        recent_posts = (
            vf[vf["published_at_dt"] >= cutoff].groupby("channel_id")["video_id"].count().rename("recent_posts_90d")
        )
        grouped = grouped.join(recent_posts, how="left").fillna({"recent_posts_90d": 0})
        grouped["posting_frequency_90d"] = grouped["recent_posts_90d"] / 90.0

        momentum_scores = vf.groupby("channel_id", dropna=False).apply(_calculate_recent_momentum)
        momentum_scores.name = "recent_momentum_score"
        consistency_scores = vf.groupby("channel_id", dropna=False).apply(_calculate_consistency)
        consistency_scores.name = "consistency_score"

        grouped = grouped.join(momentum_scores, how="left").join(consistency_scores, how="left")
        grouped = grouped.reset_index()

        channel_out = channel_out.merge(grouped, on="channel_id", how="left")
        for col in [
            "avg_views",
            "avg_likes",
            "avg_comments",
            "engagement_proxy",
            "posting_frequency_90d",
            "recent_momentum_score",
            "consistency_score",
        ]:
            channel_out[col] = channel_out[col].apply(to_float)

    channel_out["creator_tier"] = channel_out["subscriber_count"].apply(_assign_creator_tier)

    # Transparent scoring design:
    # - awareness_score emphasizes reach (subs, average views, total channel views).
    # - engagement_score emphasizes interaction quality and comments depth.
    # - creator_fit_score blends awareness + engagement + consistency for shortlist ranking.
    channel_out["awareness_score"] = (
        0.45 * _minmax(channel_out["subscriber_count"])
        + 0.35 * _minmax(channel_out["avg_views"])
        + 0.20 * _minmax(channel_out["view_count"])
    )
    channel_out["engagement_score"] = (
        0.60 * _minmax(channel_out["engagement_proxy"])
        + 0.25 * _minmax(channel_out["avg_comments"])
        + 0.15 * _minmax(channel_out["avg_likes"])
    )
    channel_out["creator_fit_score"] = (
        0.40 * channel_out["awareness_score"]
        + 0.40 * channel_out["engagement_score"]
        + 0.20 * _minmax(channel_out["consistency_score"])
    )

    output_columns = [
        "channel_id",
        "channel_title",
        "seed_category",
        "description",
        "custom_url",
        "published_at",
        "country",
        "subscriber_count",
        "video_count",
        "view_count",
        "avg_views",
        "avg_likes",
        "avg_comments",
        "engagement_proxy",
        "posting_frequency_90d",
        "recent_momentum_score",
        "consistency_score",
        "creator_tier",
        "awareness_score",
        "engagement_score",
        "creator_fit_score",
    ]
    output = channel_out[output_columns].drop_duplicates(subset=["channel_id"])
    output.to_csv(CREATOR_FEATURES_PATH, index=False, encoding="utf-8")
    LOGGER.info("Saved creator features: %s rows -> %s", len(output), CREATOR_FEATURES_PATH)
    return output


def run_pipeline() -> None:
    start_time = utc_now_iso()
    ensure_directories()
    setup_logging(LOGS_DIR / "pipeline.log")
    LOGGER.info("Pipeline started | start_time=%s", start_time)

    settings = load_settings()
    if not settings.youtube_api_key:
        raise SystemExit(missing_key_help_message())

    client = YouTubeClient(api_key=settings.youtube_api_key)
    try:
        client.validate_api_key()
    except YouTubeAPIError as exc:
        raise SystemExit(
            "API key validation failed.\n"
            "Confirm .env contains YOUTUBE_API_KEY and YouTube Data API v3 is enabled.\n"
            f"Details: {exc}"
        ) from exc

    seed_df = collect_seed_channels(client)
    if seed_df.empty:
        raise SystemExit("No seed channels collected. Check quota/key and try fewer categories/pages in config.")

    channel_df = collect_channel_metrics(seed_df, client)
    video_df = collect_video_metrics(channel_df, client)
    video_features_df = build_video_features(video_df)
    creator_features_df = build_creator_features(seed_df, channel_df, video_features_df)

    # Final validation checks before declaring success.
    seed_csv = _validate_non_empty_csv(SEED_CHANNELS_PATH, "seed_channels.csv")
    channel_csv = _validate_non_empty_csv(CHANNEL_METRICS_PATH, "channel_metrics.csv")
    video_csv = _validate_non_empty_csv(VIDEO_METRICS_PATH, "video_metrics.csv")
    _validate_non_empty_csv(VIDEO_FEATURES_PATH, "video_features.csv")
    creator_csv = _validate_non_empty_csv(CREATOR_FEATURES_PATH, "creator_features.csv")

    _log_duplicate_warning(channel_csv, "channel_id", "channel_metrics.csv")
    _log_duplicate_warning(video_csv, "video_id", "video_metrics.csv")
    _log_duplicate_warning(creator_csv, "channel_id", "creator_features.csv")
    _log_missing_engagement_warnings(video_csv)

    total_channels = int(len(channel_csv))
    total_videos = int(len(video_csv))
    creators_final = int(len(creator_csv))
    end_time = utc_now_iso()

    summary = {
        "start_time": start_time,
        "end_time": end_time,
        "total_channels": total_channels,
        "total_videos": total_videos,
        "creators_final": creators_final,
        "row_counts": {
            "seed_channels": int(len(seed_csv)),
            "channel_metrics": total_channels,
            "video_metrics": total_videos,
            "video_features": int(len(video_features_df)),
            "creator_features": creators_final,
        },
        "quota_estimate": {
            "estimated_units": client.quota.estimated_units,
            "request_count": client.quota.request_count,
            "failed_requests": client.quota.failed_requests,
        },
        "outputs": {
            "seed_channels_csv": str(SEED_CHANNELS_PATH),
            "channel_metrics_csv": str(CHANNEL_METRICS_PATH),
            "video_metrics_csv": str(VIDEO_METRICS_PATH),
            "video_features_csv": str(VIDEO_FEATURES_PATH),
            "creator_features_csv": str(CREATOR_FEATURES_PATH),
        },
    }
    save_json(SUMMARY_PATH, summary)
    LOGGER.info("Pipeline completed | summary=%s", summary)

    print("Pipeline complete.")
    print(f"Channels collected: {total_channels}")
    print(f"Videos collected: {total_videos}")
    print(f"Creators in final dataset: {creators_final}")
    print(f"Quota used (approx): {summary['quota_estimate']['estimated_units']} units")
    print(f"Summary log: {SUMMARY_PATH}")


if __name__ == "__main__":
    try:
        run_pipeline()
    except KeyboardInterrupt:
        LOGGER.error("Pipeline interrupted by user")
        sys.exit(1)
