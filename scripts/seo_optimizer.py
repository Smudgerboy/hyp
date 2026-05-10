"""
Weekly YouTube channel SEO audit for Karl Smith Hypnosis.

Fetches the 50 most recent videos, scores each for SEO completeness,
then asks Claude to produce prioritised recommendations. Results are
written to data/audit_YYYY-MM-DD.json and reports/audit_YYYY-MM-DD.md.
"""

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import anthropic
from googleapiclient.discovery import build

CHANNEL_HANDLE = "KarlSmithHypnosis"
MAX_RESULTS = 50

# SEO scoring weights (must sum to 100)
WEIGHTS = {
    "title_length": 15,       # 50-70 chars is ideal
    "description_length": 20, # 150+ chars
    "tags_count": 15,          # 5+ tags
    "custom_thumbnail": 10,    # heuristic: non-default thumbnail present
    "chapters": 10,            # timestamps in description
    "pinned_comment": 5,       # not measurable via Data API; placeholder
    "end_screen": 5,           # not measurable via Data API; placeholder
    "captions": 20,            # caption track present
}


def get_channel_id(youtube, handle: str) -> str:
    resp = youtube.search().list(
        part="snippet", q=handle, type="channel", maxResults=1
    ).execute()
    items = resp.get("items", [])
    if not items:
        raise RuntimeError(f"Channel not found for handle: {handle}")
    return items[0]["snippet"]["channelId"]


def fetch_videos(youtube, channel_id: str, max_results: int) -> list[dict]:
    videos = []
    page_token = None

    while len(videos) < max_results:
        resp = youtube.search().list(
            part="id",
            channelId=channel_id,
            type="video",
            order="date",
            maxResults=min(50, max_results - len(videos)),
            pageToken=page_token,
        ).execute()

        video_ids = [item["id"]["videoId"] for item in resp.get("items", [])]
        if not video_ids:
            break

        details = youtube.videos().list(
            part="snippet,contentDetails,statistics,status",
            id=",".join(video_ids),
        ).execute()

        videos.extend(details.get("items", []))
        page_token = resp.get("nextPageToken")
        if not page_token:
            break

    return videos


def has_captions(youtube, video_id: str) -> bool:
    try:
        resp = youtube.captions().list(part="snippet", videoId=video_id).execute()
        return bool(resp.get("items"))
    except Exception:
        return False


def score_video(video: dict, caption_present: bool) -> dict:
    snippet = video.get("snippet", {})
    title = snippet.get("title", "")
    description = snippet.get("description", "")
    tags = snippet.get("tags", [])
    thumbnail_url = (snippet.get("thumbnails", {}).get("maxres") or
                     snippet.get("thumbnails", {}).get("standard"))

    scores = {}

    title_len = len(title)
    if 50 <= title_len <= 70:
        scores["title_length"] = WEIGHTS["title_length"]
    elif 40 <= title_len < 50 or 70 < title_len <= 80:
        scores["title_length"] = WEIGHTS["title_length"] * 0.6
    else:
        scores["title_length"] = 0

    desc_len = len(description)
    if desc_len >= 500:
        scores["description_length"] = WEIGHTS["description_length"]
    elif desc_len >= 150:
        scores["description_length"] = WEIGHTS["description_length"] * 0.6
    else:
        scores["description_length"] = 0

    tag_count = len(tags)
    if tag_count >= 10:
        scores["tags_count"] = WEIGHTS["tags_count"]
    elif tag_count >= 5:
        scores["tags_count"] = WEIGHTS["tags_count"] * 0.6
    else:
        scores["tags_count"] = 0

    scores["custom_thumbnail"] = WEIGHTS["custom_thumbnail"] if thumbnail_url else 0

    has_chapters = any(
        line.strip()[:2].replace(":", "").isdigit()
        for line in description.splitlines()
    )
    scores["chapters"] = WEIGHTS["chapters"] if has_chapters else 0

    # These require Studio API access; default to zero
    scores["pinned_comment"] = 0
    scores["end_screen"] = 0

    scores["captions"] = WEIGHTS["captions"] if caption_present else 0

    total = sum(scores.values())
    return {"breakdown": scores, "total": round(total, 1)}


def build_audit_data(youtube, channel_id: str, videos: list[dict]) -> dict:
    video_records = []
    for v in videos:
        vid_id = v["id"]
        caption_present = has_captions(youtube, vid_id)
        score = score_video(v, caption_present)
        stats = v.get("statistics", {})
        snippet = v.get("snippet", {})
        video_records.append({
            "id": vid_id,
            "title": snippet.get("title", ""),
            "published_at": snippet.get("publishedAt", ""),
            "description_length": len(snippet.get("description", "")),
            "tags": snippet.get("tags", []),
            "views": int(stats.get("viewCount", 0)),
            "likes": int(stats.get("likeCount", 0)),
            "comments": int(stats.get("commentCount", 0)),
            "caption_present": caption_present,
            "seo_score": score,
        })

    video_records.sort(key=lambda x: x["seo_score"]["total"])

    return {
        "channel_id": channel_id,
        "audit_date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "videos_analysed": len(video_records),
        "average_seo_score": round(
            sum(v["seo_score"]["total"] for v in video_records) / max(len(video_records), 1), 1
        ),
        "bottom_10": video_records[:10],
        "top_10": video_records[-10:],
        "all_videos": video_records,
    }


def generate_report(audit: dict) -> str:
    client = anthropic.Anthropic()

    summary_videos = [
        {
            "title": v["title"],
            "seo_score": v["seo_score"]["total"],
            "views": v["views"],
            "issues": [
                k for k, val in v["seo_score"]["breakdown"].items() if val == 0
            ],
        }
        for v in audit["bottom_10"]
    ]

    prompt = f"""You are an SEO specialist for Karl Smith Hypnosis, a UK hypnotherapy training and therapy channel.

Audit date: {audit['audit_date']}
Videos analysed: {audit['videos_analysed']}
Average SEO score: {audit['average_seo_score']}/100

The 10 lowest-scoring videos (worst first):
{json.dumps(summary_videos, indent=2)}

Scoring rubric:
- title_length (15 pts): ideal 50-70 characters
- description_length (20 pts): 150+ chars good, 500+ ideal
- tags_count (15 pts): 5+ tags
- custom_thumbnail (10 pts): non-default thumbnail
- chapters (10 pts): timestamps in description
- captions (20 pts): closed-caption track present
- pinned_comment, end_screen (5 pts each): not yet measured

Write a concise Markdown report with these sections:
1. **Executive Summary** (3–4 sentences, plain English for a solo operator)
2. **Priority Actions** — numbered list of the top 5 highest-ROI fixes across the channel, most impactful first
3. **Video-by-Video Fixes** — for each of the 10 videos above, one bullet per missing SEO element with a concrete suggested fix
4. **Quick Wins This Week** — 3 actions the owner can do in under 30 minutes

Keep language direct and actionable. No fluff."""

    message = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=2048,
        messages=[{"role": "user", "content": prompt}],
    )

    return message.content[0].text


def main() -> None:
    api_key = os.environ.get("YOUTUBE_API_KEY")
    if not api_key:
        sys.exit("YOUTUBE_API_KEY environment variable is required")
    if not os.environ.get("ANTHROPIC_API_KEY"):
        sys.exit("ANTHROPIC_API_KEY environment variable is required")

    youtube = build("youtube", "v3", developerKey=api_key)

    print(f"Resolving channel ID for {CHANNEL_HANDLE}…")
    channel_id = get_channel_id(youtube, CHANNEL_HANDLE)
    print(f"Channel ID: {channel_id}")

    print(f"Fetching up to {MAX_RESULTS} videos…")
    videos = fetch_videos(youtube, channel_id, MAX_RESULTS)
    print(f"Fetched {len(videos)} videos")

    print("Scoring videos…")
    audit = build_audit_data(youtube, channel_id, videos)

    date_str = audit["audit_date"]
    data_dir = Path("data")
    reports_dir = Path("reports")
    data_dir.mkdir(exist_ok=True)
    reports_dir.mkdir(exist_ok=True)

    data_path = data_dir / f"audit_{date_str}.json"
    data_path.write_text(json.dumps(audit, indent=2))
    print(f"Saved audit data → {data_path}")

    print("Generating Claude report…")
    report_md = generate_report(audit)

    report_path = reports_dir / f"audit_{date_str}.md"
    report_path.write_text(f"# Weekly SEO Audit — {date_str}\n\n{report_md}\n")
    print(f"Saved report → {report_path}")

    print(f"\nDone. Average SEO score: {audit['average_seo_score']}/100")


if __name__ == "__main__":
    main()
