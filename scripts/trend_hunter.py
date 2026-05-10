"""Find trending videos in the channel's niche and surface content opportunities."""

import sys
from datetime import datetime, timedelta, timezone

from utils import DATA_DIR, channel_id_from_env, load_json, save_json, utcnow, youtube_client


NICHE_KEYWORDS = [
    "hypnosis",
    "hypnotherapy",
    "self hypnosis",
    "nlp techniques",
    "mindset change",
    "subconscious mind",
    "anxiety relief hypnosis",
    "sleep hypnosis",
    "confidence hypnosis",
    "weight loss hypnosis",
]


def search_trending(yt, keyword: str, max_results: int = 10) -> list[dict]:
    published_after = (datetime.now(timezone.utc) - timedelta(days=7)).isoformat()
    resp = yt.search().list(
        part="id,snippet",
        q=keyword,
        type="video",
        order="viewCount",
        publishedAfter=published_after,
        relevanceLanguage="en",
        maxResults=max_results,
    ).execute()

    video_ids = [item["id"]["videoId"] for item in resp.get("items", [])]
    if not video_ids:
        return []

    details = yt.videos().list(
        part="snippet,statistics",
        id=",".join(video_ids),
    ).execute()

    results = []
    for item in details.get("items", []):
        stats = item["statistics"]
        results.append({
            "video_id": item["id"],
            "title": item["snippet"]["title"],
            "channel": item["snippet"]["channelTitle"],
            "published_at": item["snippet"]["publishedAt"],
            "view_count": int(stats.get("viewCount", 0)),
            "like_count": int(stats.get("likeCount", 0)),
            "keyword": keyword,
        })
    return results


def deduplicate(videos: list[dict]) -> list[dict]:
    seen = set()
    out = []
    for v in videos:
        if v["video_id"] not in seen:
            seen.add(v["video_id"])
            out.append(v)
    return out


def content_opportunities(trending: list[dict], my_videos: list[dict]) -> list[dict]:
    my_titles_lower = {v["title"].lower() for v in my_videos}
    opportunities = []
    for v in sorted(trending, key=lambda x: x["view_count"], reverse=True):
        already_covered = any(
            word in " ".join(my_titles_lower)
            for word in v["title"].lower().split()
            if len(word) > 5
        )
        if not already_covered:
            opportunities.append({
                "trending_title": v["title"],
                "keyword": v["keyword"],
                "views_in_7d": v["view_count"],
                "suggestion": f"Consider a video on: {v['title']}",
            })
    return opportunities[:10]


def main():
    yt = youtube_client()

    all_trending = []
    for keyword in NICHE_KEYWORDS:
        print(f"  Searching: {keyword}")
        all_trending.extend(search_trending(yt, keyword))

    all_trending = deduplicate(all_trending)
    all_trending.sort(key=lambda v: v["view_count"], reverse=True)

    my_videos = load_json(DATA_DIR / "recent_videos.json")
    opportunities = content_opportunities(all_trending, my_videos if isinstance(my_videos, list) else [])

    output = {
        "generated_at": utcnow(),
        "trending_videos": all_trending[:50],
        "content_opportunities": opportunities,
        "keywords_searched": NICHE_KEYWORDS,
    }
    save_json(DATA_DIR / "trends.json", output)
    print(f"Found {len(all_trending)} trending videos, {len(opportunities)} opportunities")


if __name__ == "__main__":
    sys.exit(main())
