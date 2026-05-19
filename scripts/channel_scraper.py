"""Fetch channel stats and recent video metadata, save to data/."""

import sys
from datetime import datetime, timedelta, timezone

from utils import (
    DATA_DIR,
    channel_id_from_env,
    load_json,
    save_json,
    utcnow,
    youtube_client,
)


def fetch_channel_stats(yt, channel_id: str) -> dict:
    resp = yt.channels().list(
        part="snippet,statistics,brandingSettings",
        id=channel_id,
    ).execute()
    item = resp["items"][0]
    stats = item["statistics"]
    return {
        "channel_id": channel_id,
        "title": item["snippet"]["title"],
        "description": item["snippet"]["description"],
        "published_at": item["snippet"]["publishedAt"],
        "subscriber_count": int(stats.get("subscriberCount", 0)),
        "video_count": int(stats.get("videoCount", 0)),
        "view_count": int(stats.get("viewCount", 0)),
        "scraped_at": utcnow(),
    }


def fetch_recent_videos(yt, channel_id: str, max_results: int = 50) -> list[dict]:
    cutoff = (datetime.now(timezone.utc) - timedelta(days=90)).isoformat()
    search_resp = yt.search().list(
        part="id,snippet",
        channelId=channel_id,
        type="video",
        order="date",
        publishedAfter=cutoff,
        maxResults=max_results,
    ).execute()

    video_ids = [item["id"]["videoId"] for item in search_resp.get("items", [])]
    if not video_ids:
        return []

    details_resp = yt.videos().list(
        part="snippet,statistics,contentDetails",
        id=",".join(video_ids),
    ).execute()

    videos = []
    for item in details_resp.get("items", []):
        stats = item["statistics"]
        videos.append({
            "video_id": item["id"],
            "title": item["snippet"]["title"],
            "description": item["snippet"]["description"][:500],
            "tags": item["snippet"].get("tags", []),
            "published_at": item["snippet"]["publishedAt"],
            "duration": item["contentDetails"]["duration"],
            "view_count": int(stats.get("viewCount", 0)),
            "like_count": int(stats.get("likeCount", 0)),
            "comment_count": int(stats.get("commentCount", 0)),
            "thumbnail": item["snippet"]["thumbnails"].get("maxres", {}).get("url", ""),
        })
    return videos


def compute_deltas(current: dict, previous: dict) -> dict:
    keys = ("subscriber_count", "video_count", "view_count")
    return {k: current[k] - previous.get(k, current[k]) for k in keys}


def main():
    yt = youtube_client()
    channel_id = channel_id_from_env()

    stats = fetch_channel_stats(yt, channel_id)
    videos = fetch_recent_videos(yt, channel_id)

    stats_path = DATA_DIR / "channel_stats.json"
    previous = load_json(stats_path)
    stats["deltas"] = compute_deltas(stats, previous)

    save_json(stats_path, stats)
    save_json(DATA_DIR / "recent_videos.json", videos)

    print(f"Saved stats for {stats['title']}: "
          f"{stats['subscriber_count']:,} subs, {len(videos)} recent videos")


if __name__ == "__main__":
    sys.exit(main())
