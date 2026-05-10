"""Shared utilities: YouTube API client, file I/O, formatting helpers."""

import json
import os
from datetime import datetime, timezone
from pathlib import Path

from googleapiclient.discovery import build

REPO_ROOT = Path(__file__).parent.parent
DATA_DIR = REPO_ROOT / "data"
REPORTS_DIR = REPO_ROOT / "reports"


def youtube_client():
    api_key = os.environ["YOUTUBE_API_KEY"]
    return build("youtube", "v3", developerKey=api_key)


def load_json(path: Path) -> dict | list:
    if path.exists():
        return json.loads(path.read_text())
    return {}


def save_json(path: Path, data: dict | list) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, default=str))


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def fmt_number(n: int) -> str:
    if n >= 1_000_000:
        return f"{n/1_000_000:.1f}M"
    if n >= 1_000:
        return f"{n/1_000:.1f}K"
    return str(n)


def channel_id_from_env() -> str:
    cid = os.environ.get("CHANNEL_ID", "")
    if not cid:
        raise ValueError("CHANNEL_ID environment variable not set")
    return cid


def competitor_ids_from_env() -> list[str]:
    raw = os.environ.get("COMPETITOR_CHANNEL_IDS", "")
    return [c.strip() for c in raw.split(",") if c.strip()]
