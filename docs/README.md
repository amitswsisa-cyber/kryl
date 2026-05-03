# KRYL

Local daily intelligence brief engine. It collects configured web/RSS, X, and LinkedIn sources, suppresses recently seen items with a 7-day SQLite memory, separates signals from hype traps, renders an HTML brief, and can send it through Resend.

## Quick Start

```powershell
& '.venv\Scripts\python.exe' run.py --dry-run
```

Open `latest_brief.html` to review the rendered brief.

## Configure

1. Copy `.env.example` to `.env`.
2. Fill the keys you want to enable:
   - `GEMINI_API_KEY` for live Gemini analysis.
   - `RESEND_API_KEY` for email delivery.
   - `APIFY_TOKEN`, `APIFY_X_ACTOR_ID`, and `APIFY_LINKEDIN_ACTOR_ID` for social collection.
   - `FIRECRAWL_API_KEY` for richer page scraping.
3. Edit `config.yaml` with categories, recipients, RSS feeds, web pages, X handles, and LinkedIn URLs.

## Run

```powershell
& '.venv\Scripts\python.exe' run.py --dry-run
& '.venv\Scripts\python.exe' run.py
```

Dry run skips email. A normal run requires `RESEND_API_KEY` and at least one recipient in `config.yaml`.

## Test

```powershell
& '.venv\Scripts\python.exe' -m pytest
```

## Optional Windows Schedule

Create a daily scheduled task after `.env` and `config.yaml` are ready:

```powershell
$action = New-ScheduledTaskAction -Execute 'D:\Antigravity projects\KRYL\.venv\Scripts\python.exe' -Argument 'D:\Antigravity projects\KRYL\run.py' -WorkingDirectory 'D:\Antigravity projects\KRYL'
$trigger = New-ScheduledTaskTrigger -Daily -At 8am
Register-ScheduledTask -TaskName 'KRYL Daily Brief' -Action $action -Trigger $trigger
```

