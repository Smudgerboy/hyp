# Karl Smith YT Intelligence — Setup Guide

## Prerequisites

- A Google account with access to [Google Cloud Console](https://console.cloud.google.com)
- Your YouTube channel ID
- (Optional) Competitor channel IDs

---

## Step 1: Get a YouTube Data API Key

1. Go to [Google Cloud Console](https://console.cloud.google.com) → **APIs & Services → Library**
2. Search for **YouTube Data API v3** and enable it
3. Go to **APIs & Services → Credentials → Create Credentials → API Key**
4. Copy the key (restrict it to YouTube Data API v3 for security)

---

## Step 2: Find Your Channel ID

1. Go to your YouTube channel in a browser
2. Click **Customise channel → Basic info**
3. Your Channel ID starts with `UC...`

Alternatively, visit `youtube.com/@YourHandle` and view page source, searching for `"channelId"`.

---

## Step 3: Find Competitor Channel IDs

Repeat the step above for each competitor. You can list multiple IDs separated by commas.

---

## Step 4: Add GitHub Secrets

In this repository go to **Settings → Secrets and variables → Actions → New repository secret** and add:

| Secret name | Value |
|-------------|-------|
| `YOUTUBE_API_KEY` | Your API key from Step 1 |
| `CHANNEL_ID` | Your channel ID (e.g. `UCxxxxxxxxxxxxxxxxxxxxxxxxx`) |
| `COMPETITOR_CHANNEL_IDS` | Comma-separated competitor IDs (e.g. `UCaaa,UCbbb`) |

---

## Step 5: Enable GitHub Actions Write Permissions

Go to **Settings → Actions → General → Workflow permissions** and select **Read and write permissions**.

---

## Workflow Schedule

| Workflow | Schedule | What it does |
|----------|----------|--------------|
| `daily-trends.yml` | Every day at 07:00 UTC | Scrapes channel stats + hunts trending niche videos |
| `competitor-spy.yml` | Tue & Thu at 08:00 UTC | Analyses competitor channels and keyword gaps |
| `weekly-audit.yml` | Monday at 06:00 UTC | Full SEO audit of your recent videos |
| `friday-report.yml` | Friday at 09:00 UTC | Compiles everything into a Markdown report in `reports/` |

All workflows can also be triggered manually via **Actions → [workflow name] → Run workflow**.

---

## Customising Niche Keywords

Edit `scripts/trend_hunter.py` and update the `NICHE_KEYWORDS` list to match your exact topics.

---

## Running Locally

```bash
pip install -r requirements.txt
cd scripts

export YOUTUBE_API_KEY="your-key"
export CHANNEL_ID="UCxxxxxxxxxxxxxxxxxxxxxxxxx"
export COMPETITOR_CHANNEL_IDS="UCaaa,UCbbb"

python channel_scraper.py
python seo_optimizer.py
python trend_hunter.py
python competitor_analyzer.py
python report_generator.py
```

Reports are saved to `reports/report_YYYY-MM-DD.md`.
