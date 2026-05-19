"""Analyse competitor channels and their top-performing content."""

import sys
from datetime import datetime, timedelta, timezone

from utils import (
    DATA_DIR,
    competitor_ids_from_env,
    load_json,
    save_json,
    utcnow,
    youtube_client,
)


def fetch_competitor_snapshot(yt, channel_id: str) -> dict:
    resp = yt.channels().list(
        part="snippet,statistics",
        id=channel_id,
    ).execute()
    if not resp.get("items"):
        return {}
    item = resp["items"][0]
    stats = item["statistics"]
    return {
        "channel_id": channel_id,
        "title": item["snippet"]["title"],
        "subscriber_count": int(stats.get("subscriberCount", 0)),
        "video_count": int(stats.get("videoCount", 0)),
        "view_count": int(stats.get("viewCount", 0)),
    }


def fetch_top_videos(yt, channel_id: str, days: int = 30, max_results: int = 10) -> list[dict]:
    published_after = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    search_resp = yt.search().list(
        part="id,snippet",
        channelId=channel_id,
        type="video",
        order="viewCount",
        publishedAfter=published_after,
        maxResults=max_results,
    ).execute()

    video_ids = [item["id"]["videoId"] for item in search_resp.get("items", [])]
    if not video_ids:
        return []

    details = yt.videos().list(
        part="snippet,statistics",
        id=",".join(video_ids),
    ).execute()

    videos = []
    for item in details.get("items", []):
        stats = item["statistics"]
        videos.append({
            "video_id": item["id"],
            "title": item["snippet"]["title"],
            "tags": item["snippet"].get("tags", []),
            "published_at": item["snippet"]["publishedAt"],
            "view_count": int(stats.get("viewCount", 0)),
            "like_count": int(stats.get("likeCount", 0)),
            "comment_count": int(stats.get("commentCount", 0)),
        })
    return sorted(videos, key=lambda v: v["view_count"], reverse=True)


def upload_frequency(yt, channel_id: str, days: int = 30) -> float:
    published_after = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    resp = yt.search().list(
        part="id",
        channelId=channel_id,
        type="video",
        publishedAfter=published_after,
        maxResults=50,
    ).execute()
    count = len(resp.get("items", []))
    return round(count / (days / 7), 1)


def gap_analysis(my_videos: list[dict], competitor_videos: list[dict]) -> list[str]:
    my_tags = {t.lower() for v in my_videos for t in v.get("tags", [])}
    gaps = []
    for v in competitor_videos:
        for tag in v.get("tags", []):
            if tag.lower() not in my_tags and len(tag) > 4:
                gaps.append(tag)
    seen = set()
    unique_gaps = []
    for g in gaps:
        if g not in seen:
            seen.add(g)
            unique_gaps.append(g)
    return unique_gaps[:20]


def main():
    yt = youtube_client()
    competitor_ids = competitor_ids_from_env()
    if not competitor_ids:
        print("No COMPETITOR_CHANNEL_IDS set; skipping")
        return 0

    my_videos = load_json(DATA_DIR / "recent_videos.json")
    my_videos = my_videos if isinstance(my_videos, list) else []

    competitors = []
    for cid in competitor_ids:
        print(f"  Analysing competitor: {cid}")
        snapshot = fetch_competitor_snapshot(yt, cid)
        if not snapshot:
            continue
        top_videos = fetch_top_videos(yt, cid)
        freq = upload_frequency(yt, cid)
        gaps = gap_analysis(my_videos, top_videos)
        competitors.append({
            **snapshot,
            "uploads_per_week": freq,
            "top_videos_30d": top_videos,
            "keyword_gaps": gaps,
        })

    output = {
        "generated_at": utcnow(),
        "competitors": competitors,
    }
    save_json(DATA_DIR / "competitors.json", output)
    print(f"Analysed {len(competitors)} competitors")


if __name__ == "__main__":
    sys.exit(main())
