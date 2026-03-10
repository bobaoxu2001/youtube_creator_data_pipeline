from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Any

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from src.config import REQUEST_SLEEP_SECONDS


LOGGER = logging.getLogger(__name__)
YOUTUBE_API_BASE = "https://www.googleapis.com/youtube/v3"


@dataclass
class QuotaTracker:
    estimated_units: int = 0
    request_count: int = 0
    failed_requests: int = 0


class YouTubeAPIError(Exception):
    pass


class YouTubeClient:
    def __init__(self, api_key: str, timeout_seconds: int = 30) -> None:
        self.api_key = api_key
        self.timeout_seconds = timeout_seconds
        self.session = self._build_session()
        self.quota = QuotaTracker()

    @staticmethod
    def _build_session() -> requests.Session:
        session = requests.Session()
        retry = Retry(
            total=3,
            connect=3,
            read=3,
            backoff_factor=0.6,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["GET"],
            raise_on_status=False,
        )
        adapter = HTTPAdapter(max_retries=retry)
        session.mount("https://", adapter)
        session.mount("http://", adapter)
        return session

    def _estimate_units(self, endpoint: str) -> int:
        # YouTube Data API v3 quota reference:
        # search.list ~= 100, channels.list ~= 1, videos.list ~= 1.
        if endpoint == "search":
            return 100
        if endpoint in {"channels", "videos"}:
            return 1
        return 1

    def _request(self, endpoint: str, params: dict[str, Any]) -> dict[str, Any]:
        url = f"{YOUTUBE_API_BASE}/{endpoint}"
        full_params = {**params, "key": self.api_key}
        units = self._estimate_units(endpoint)
        self.quota.request_count += 1
        self.quota.estimated_units += units

        try:
            response = self.session.get(url, params=full_params, timeout=self.timeout_seconds)
        except requests.RequestException as exc:
            self.quota.failed_requests += 1
            raise YouTubeAPIError(f"Network error while calling {endpoint}: {exc}") from exc

        if response.status_code >= 400:
            self.quota.failed_requests += 1
            detail = ""
            try:
                detail = response.json().get("error", {}).get("message", "")
            except ValueError:
                detail = response.text[:200]
            raise YouTubeAPIError(
                f"YouTube API error ({response.status_code}) on {endpoint}: {detail or 'no details'}"
            )

        time.sleep(REQUEST_SLEEP_SECONDS)
        LOGGER.info(
            "YouTube request ok | endpoint=%s | est_quota_total=%s | requests=%s",
            endpoint,
            self.quota.estimated_units,
            self.quota.request_count,
        )
        return response.json()

    def validate_api_key(self) -> None:
        # Low-cost validation (1 unit) using known Google Developers channel.
        params = {"part": "id", "id": "UC_x5XG1OV2P6uZZ5FSM9Ttw", "maxResults": 1}
        try:
            payload = self._request("channels", params)
        except YouTubeAPIError as exc:
            raise YouTubeAPIError(
                "Failed to validate YOUTUBE_API_KEY. Check your key, .env file, and API access."
            ) from exc

        if not payload.get("items"):
            raise YouTubeAPIError(
                "YOUTUBE_API_KEY validation returned no data. Ensure YouTube Data API v3 is enabled."
            )

    def search_channels(
        self, query: str, max_results: int = 50, page_token: str | None = None
    ) -> dict[str, Any]:
        params: dict[str, Any] = {
            "part": "snippet",
            "q": query,
            "type": "channel",
            "maxResults": max_results,
        }
        if page_token:
            params["pageToken"] = page_token
        return self._request("search", params)

    def get_channels(self, channel_ids: list[str]) -> dict[str, Any]:
        params = {
            "part": "snippet,statistics",
            "id": ",".join(channel_ids),
            "maxResults": 50,
        }
        return self._request("channels", params)

    def search_videos_for_channel(
        self,
        channel_id: str,
        max_results: int = 20,
        page_token: str | None = None,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {
            "part": "snippet",
            "channelId": channel_id,
            "type": "video",
            "order": "date",
            "maxResults": max_results,
        }
        if page_token:
            params["pageToken"] = page_token
        return self._request("search", params)

    def get_videos(self, video_ids: list[str]) -> dict[str, Any]:
        params = {
            "part": "snippet,contentDetails,statistics",
            "id": ",".join(video_ids),
            "maxResults": 50,
        }
        return self._request("videos", params)
