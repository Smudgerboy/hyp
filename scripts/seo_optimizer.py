"""Analyse recent videos for SEO patterns and emit recommendations."""

import re
import sys
from collections import Counter

from utils import DATA_DIR, load_json, save_json, utcnow


POWER_WORDS = [
    "how to", "why", "secret", "truth", "proven", "best", "worst",
    "mistakes", "tips", "complete guide", "step by step", "instant",
    "fast", "easy", "free", "ultimate", "revealed", "shocking",
]

STOP_WORDS = {
    "a", "an", "the", "and", "or", "but", "in", "on", "at", "to",
    "for", "of", "with", "is", "it", "this", "that", "my", "your",
    "i", "you", "we", "they", "be", "are", "was", "were", "has",
    "have", "had", "do", "did", "will", "can", "could", "would",
}

IDEAL_TITLE_LEN = (50, 60)
IDEAL_DESC_LEN = (200, 500)
IDEAL_TAG_COUNT = (8, 15)


def score_title(title: str) -> dict:
    length = len(title)
    lower = title.lower()
    has_number = bool(re.search(r"\d", title))
    power_hits = [w for w in POWER_WORDS if w in lower]
    issues = []
    if length < IDEAL_TITLE_LEN[0]:
        issues.append(f"Title too short ({length} chars; aim for 50–60)")
    if length > IDEAL_TITLE_LEN[1]:
        issues.append(f"Title too long ({length} chars; aim for 50–60)")
    if not has_number:
        issues.append("Adding a number boosts CTR (e.g. '5 Ways…')")
    return {"length": length, "has_number": has_number,
            "power_words": power_hits, "issues": issues}


def score_description(desc: str) -> dict:
    length = len(desc)
    has_links = "http" in desc.lower()
    has_timestamps = bool(re.search(r"\d+:\d{2}", desc))
    issues = []
    if length < IDEAL_DESC_LEN[0]:
        issues.append(f"Description too short ({length} chars; aim for 200+)")
    if not has_timestamps:
        issues.append("Add timestamps to improve watch time and navigation")
    if not has_links:
        issues.append("Include at least one CTA link in the description")
    return {"length": length, "has_links": has_links,
            "has_timestamps": has_timestamps, "issues": issues}


def score_tags(tags: list[str]) -> dict:
    count = len(tags)
    issues = []
    if count < IDEAL_TAG_COUNT[0]:
        issues.append(f"Too few tags ({count}; aim for 8–15)")
    if count > IDEAL_TAG_COUNT[1]:
        issues.append(f"Too many tags ({count}; YouTube ignores extras)")
    return {"count": count, "issues": issues}


def top_keywords(videos: list[dict], top_n: int = 20) -> list[tuple[str, int]]:
    words: Counter = Counter()
    for v in videos:
        tokens = re.findall(r"[a-z]+", v["title"].lower())
        words.update(t for t in tokens if t not in STOP_WORDS and len(t) > 3)
        words.update(t.lower() for t in v.get("tags", []))
    return words.most_common(top_n)


def best_and_worst(videos: list[dict]) -> tuple[list[dict], list[dict]]:
    sorted_vids = sorted(videos, key=lambda v: v["view_count"], reverse=True)
    return sorted_vids[:5], sorted_vids[-5:]


def main():
    videos = load_json(DATA_DIR / "recent_videos.json")
    if not videos:
        print("No video data found; run channel_scraper.py first")
        return 1

    results = []
    for v in videos:
        results.append({
            "video_id": v["video_id"],
            "title": v["title"],
            "view_count": v["view_count"],
            "title_score": score_title(v["title"]),
            "desc_score": score_description(v["description"]),
            "tag_score": score_tags(v.get("tags", [])),
        })

    best, worst = best_and_worst(videos)
    keywords = top_keywords(videos)

    output = {
        "generated_at": utcnow(),
        "video_analyses": results,
        "top_keywords": keywords,
        "best_performers": [{"title": v["title"], "views": v["view_count"]} for v in best],
        "worst_performers": [{"title": v["title"], "views": v["view_count"]} for v in worst],
    }
    save_json(DATA_DIR / "seo_analysis.json", output)
    print(f"SEO analysis complete: {len(results)} videos analysed")


if __name__ == "__main__":
    sys.exit(main())
