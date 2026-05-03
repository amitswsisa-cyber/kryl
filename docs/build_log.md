# KRYL Build Log

This file is the running build log: what was implemented from `implementation_plan.md`, why those choices were made, and where another developer agent should look first when reviewing or extending the project. Append new entries chronologically as the project evolves.

## Goal Implemented

Built a local Python CLI MVP for KRYL:

- Collect source-backed items from configured RSS/web sources.
- Optionally collect X and LinkedIn data through Apify when credentials are present.
- Store raw items in SQLite rolling memory for 7-day duplicate suppression.
- Classify new items into Signals and Hype Traps.
- Render an HTML daily brief.
- Optionally send the brief through Resend.

The MVP is intentionally conservative: external API integrations are present but do not block `--dry-run`.

## Build Flow

1. Scaffolded project files:
   - `pyproject.toml`
   - `.gitignore`
   - `.env.example`
   - `config.yaml`
   - `README.md`
   - `run.py`

2. Added core package under `kryl/`:
   - `config.py`: Pydantic config models and setup helper.
   - `models.py`: dataclasses for raw items, source links, signal items, and brief output.
   - `memory.py`: SQLite store for raw item memory and brief history.
   - `llm_client.py`: Gemini JSON wrapper.
   - `prompts.py`: analysis and discovery prompt templates.
   - `hype_detector.py`: lightweight deterministic hype scoring.
   - `analyzer.py`: Gemini-first analysis with heuristic fallback.
   - `renderer.py`: Jinja2 HTML renderer.
   - `emailer.py`: Resend delivery.
   - `pipeline.py`: orchestration.
   - `discovery.py`: starter expert discovery wrapper.

3. Added collectors:
   - `collectors/web_collector.py`: RSS, simple web fetch, optional Firecrawl.
   - `collectors/x_collector.py`: Apify actor wrapper for X.
   - `collectors/linkedin_collector.py`: Apify actor wrapper for LinkedIn.

4. Added template:
   - `kryl/templates/brief.html`

5. Added focused tests:
   - `tests/test_hype_detector.py`
   - `tests/test_memory.py`

## Key Decisions

### Python CLI First

The implementation plan targets a local Windows MVP, so I built a Python CLI instead of a web app. This keeps the first version easy to run from a scheduled task and avoids frontend/backend complexity before the intelligence quality is proven.

### Dry Run Must Work Without Secrets

`python run.py --dry-run` should work before API keys are configured. This is why:

- X and LinkedIn collectors return empty lists if Apify credentials are missing.
- Gemini analysis falls back to deterministic heuristics if `GEMINI_API_KEY` is absent.
- Email sending is skipped in dry-run mode.

This makes the project reviewable immediately.

### SQLite Rolling Memory

`memory.py` stores raw items by SHA-256 hash of normalized title and URL. This is a simple first-pass dedupe strategy aligned with the plan. It is not semantic dedupe yet.

Review point: semantic clustering may be needed once noisy social sources are active.

### Gemini-First, Heuristic Fallback

`Analyzer` attempts Gemini JSON analysis when configured. If Gemini is unavailable or fails, it uses a local heuristic scoring path.

This keeps the pipeline resilient but means dry-run quality is not representative of final Gemini quality.

### Hype Detection Is Separate

`hype_detector.py` is separate from `analyzer.py` because the implementation plan calls out hype suppression as a first-class feature. Current scoring is intentionally simple:

- Marketing/fear terms raise hype score.
- Evidence terms lower hype score.
- Single-source items get extra caution.
- High-engagement social posts get mild extra caution.

Review point: this should become more evidence-aware after collecting real X/LinkedIn examples.

### Source-Backed Output

Every `SignalItem` requires `sources: list[SourceLink]`. The renderer always includes clickable source links. This directly supports the PRD requirement that claims be traceable.

### Apify Actor IDs Are Configured Through Env

Apify actors vary by provider and input schema, so actor IDs are not hardcoded. The current wrapper sends generic payloads:

- X: `{"handles": ..., "maxItems": 50}`
- LinkedIn: `{"urls": ..., "maxItems": 50}`

Review point: once the exact Apify actors are selected, update payload schemas in the collectors.

## Verification Performed

Python was not on `PATH`, but this interpreter exists:

```powershell
C:\Users\Amit\AppData\Local\Programs\Python\Python312\python.exe
```

Created local virtual environment:

```powershell
& 'C:\Users\Amit\AppData\Local\Programs\Python\Python312\python.exe' -m venv .venv
```

Installed project:

```powershell
& '.venv\Scripts\python.exe' -m pip install -e '.[dev]'
```

Ran tests:

```powershell
& '.venv\Scripts\python.exe' -m pytest
```

Result:

```text
2 passed
```

Ran dry run:

```powershell
& '.venv\Scripts\python.exe' run.py --dry-run
```

Result:

```text
KRYL brief: 10 signals, 1 hype traps
HTML: latest_brief.html
```

The verification SQLite database was removed afterward so the next real run starts with clean memory.

## Current Limitations

- RSS parsing uses the Python standard library, not `feedparser`.
- No semantic dedupe yet.
- No real platform validation/ranking loop yet for expert discovery.
- Apify collector payloads are placeholders until exact actor schemas are chosen.
- Gemini prompt output is expected as JSON but has only basic fallback handling.
- Current tests cover only memory dedupe and hype scoring, not full pipeline behavior.
- `config.yaml` contains placeholder recipient and starter categories.

## Suggested Next Steps

1. Fill `.env` with real keys.
2. Replace placeholder email recipient in `config.yaml`.
3. Choose exact Apify actors and adjust input/output mapping.
4. Add a fixture-based full pipeline test.
5. Add semantic dedupe or topic clustering before activating high-volume social sources.
6. Run on two consecutive days to validate delta suppression.
7. Review `latest_brief.html` manually and tune `min_confidence` plus hype terms.

## Files Most Worth Reviewing

- `kryl/pipeline.py`: overall orchestration.
- `kryl/analyzer.py`: signal/hype classification.
- `kryl/memory.py`: rolling memory and dedupe behavior.
- `kryl/collectors/web_collector.py`: currently the only live collector without API keys.
- `kryl/collectors/x_collector.py`: Apify integration surface.
- `kryl/collectors/linkedin_collector.py`: Apify integration surface.
- `kryl/templates/brief.html`: final email output.

---

## 2026-05-01 — Apify Agent Skill Added

Added a standalone Apify agent skill at [apify-skill/](apify-skill/) so Apify can be invoked as a Claude Code skill (and reused by Home/Gravity and product modules), separately from the existing `kryl/collectors/x_collector.py` and `kryl/collectors/linkedin_collector.py` integrations.

### What was added

- [apify-skill/skills/apify/SKILL.md](apify-skill/skills/apify/SKILL.md) — canonical skill definition.
- [apify-skill/skills/apify/agents/apify.yaml](apify-skill/skills/apify/agents/apify.yaml) — Claude agent interface (display name, default prompt, brand color).
- [apify-skill/skills/apify/scripts/apify.py](apify-skill/skills/apify/scripts/apify.py) — generic CLI that runs any Apify actor via the official `apify-client` SDK and writes results to JSON.
- [apify-skill/skills/apify/scripts/sync.sh](apify-skill/skills/apify/scripts/sync.sh) — deploys the skill into `.claude/skills/apify` when present.
- [apify-skill/skills/apify/example_configs/web-scraper.json](apify-skill/skills/apify/example_configs/web-scraper.json) — sample input.
- [apify-skill/CLAUDE.md](apify-skill/CLAUDE.md), [apify-skill/README.md](apify-skill/README.md), [apify-skill/INTEGRATION.md](apify-skill/INTEGRATION.md) — docs for the three deployment targets (Claude Code, Home/Gravity, Products).
- Updated [.env.example](.env.example) to clarify `APIFY_TOKEN` is the unified token for both the skill and the existing collectors.

### Dependency change

Installed `apify-client==2.5.0` (with transitive deps `apify-shared`, `impit`, `more-itertools`) into `.venv`. The existing collectors use raw `requests` against `api.apify.com/v2`, so they are unaffected. The new skill uses the official SDK because it handles polling, dataset pagination, and run lifecycle for free.

### Note on Node-based install

The user-supplied command `npx skills add apify/agent-skills` could not run — Node/npm is not on this machine. The skill was assembled manually following the same layout as the existing `last30days-skill/` so the structure stays consistent.

### Review points for next agent

- The new skill and the existing `kryl/collectors/*_collector.py` are two separate code paths to Apify. They are intentionally kept separate: the collectors are part of the KRYL pipeline (fixed payloads, fast-fail on missing creds), while the skill is a generic harness for ad-hoc/agent-driven runs.
- If we later standardize on the SDK, the collectors can be migrated to `apify-client` and `_run_apify_actor` removed. Not done yet to avoid touching a working pipeline.

## Hardcoded actor IDs — still needed?

**Short answer: yes, keep them in env. Do not hardcode.**

The PRD/pipeline pins X and LinkedIn as required platforms (see [kryl/collectors/x_collector.py:19](kryl/collectors/x_collector.py#L19) and [kryl/collectors/linkedin_collector.py:17](kryl/collectors/linkedin_collector.py#L17)), and each platform has multiple competing Apify actors with different input/output schemas, pricing, and reliability. Reasons to keep `APIFY_X_ACTOR_ID` / `APIFY_LINKEDIN_ACTOR_ID` as env vars rather than hardcoding a default:

1. **Actors break and get deprecated.** Public Apify actors change owners or get archived; a hardcoded default would silently rot. Env-driven config lets you swap actors without a code change.
2. **Schema coupling is real.** The current `_run_apify_actor` payload is `{"handles": ..., "maxItems": 50}` for X and `{"urls": ..., "maxItems": 50}` for LinkedIn. These keys only happen to work for *some* actors — the moment you pick a specific one, you should also pin its exact input schema in the collector. That work is still pending (already flagged in the original handoff under "Apify Actor IDs Are Configured Through Env").
3. **Cost/quota differs per actor.** Different X scrapers price 10×–100× differently. Forcing the operator to choose makes the cost decision explicit.
4. **The new generic skill takes the actor ID as a CLI argument anyway**, so it is already not hardcoded there. Keeping the collectors symmetrical avoids two different conventions in the repo.

**When to revisit:** once you've actually picked the production actors and run them for a week, pin them in `config.yaml` (not in source) with the matching payload schema in the collector. At that point the env vars become overrides for testing alternate actors, not the primary configuration.

---

## 2026-05-01 — End-to-end live run + virality-first pivot

### What changed

This session moved KRYL from a handle-based curator pipeline to a **category-driven virality pipeline**. User picks a category → system surfaces the most viral posts in the last 48h on each platform. No seed handle list, no LLM judgment layer — pure search + engagement velocity.

The product framing pivot was deliberate: original PRD framed KRYL as *signal vs hype* curator. After discussion, decided that's a Phase-2 filter on top of a simpler "what's loud right now in {category}" core. Hype detector kept as a *label* on each post (badge in the email), not a gate.

### Files changed

- [kryl/config.py](kryl/config.py) — added `time_window_hours` (48), `posts_per_platform` (5), `default_min_engagement_x` (100), `default_min_engagement_linkedin` (25), `max_posts_per_category_x/linkedin`. Added `min_engagement_x/linkedin` per-category overrides on `CategoryConfig`.
- [kryl/models.py](kryl/models.py) — `RawItem` now exposes `hours_since_posted` and `engagement_velocity` properties. `SignalItem` carries `engagement`, `engagement_velocity`, `author`.
- [kryl/collectors/x_collector.py](kryl/collectors/x_collector.py) — completely rewritten. Now drives one Apify run *per category* using the actor's `searchTerms` field with a `min_faves` engagement floor. Filters by client-side cutoff at `time_window_hours`. Handle-based scraping path removed.
- [kryl/collectors/linkedin_collector.py](kryl/collectors/linkedin_collector.py) — switched actor from `harvestapi/linkedin-profile-posts` (URL-based) to `harvestapi/linkedin-post-search` (keyword-based). Drives from `category.keywords` + `hashtags` via the actor's `searchQueries` field. Parser rewritten for the search actor's nested schema (`engagement.{likes,comments,shares}`, `postedAt.date`, `author.name`, `linkedinUrl`).
- [kryl/analyzer.py](kryl/analyzer.py) — replaced LLM-first / heuristic-fallback ranking with engagement-velocity ranking. Groups posts by `(category, platform)` and takes top N per group. Hype detector still runs but only annotates (badge) — doesn't gate. Web posts get a baseline 0.5 confidence since RSS has no engagement data.
- [kryl/renderer.py](kryl/renderer.py) — output is now grouped: per category, three sections (X / LinkedIn / web), each with the top N posts sorted by velocity.
- [kryl/templates/brief.html](kryl/templates/brief.html) — new layout. Category headers, platform sub-headers, per-post engagement counts and velocity, "HYPE RISK" badge for posts where `hype_score >= 0.65`.
- [config.yaml](config.yaml) — added two real-world categories (`AI & Machine Learning`, `SaaS & Product Strategy`) with keywords and hashtags. Removed dependency on `sources.x_handles` / `sources.linkedin_urls` (kept fields for backward compat but they're no longer read by the new collectors).
- [.env](.env) — `APIFY_X_ACTOR_ID=kaitoeasyapi/twitter-x-data-tweet-scraper-pay-per-result-cheapest`, `APIFY_LINKEDIN_ACTOR_ID=harvestapi/linkedin-post-search`.
- [.env.example](.env.example) — restored to a credential-free template after live keys were accidentally pasted in (see "Security note" below).
- Deleted `apify-skill/` directory — the generic Apify-runner skill from earlier in this log was unused dead weight; it was never called by the KRYL pipeline.

### Apify actor selection — what we learned

Picked actors via `apify actors search` (CLI):

| Platform | Picked actor | Why |
|---|---|---|
| X | `kaitoeasyapi/twitter-x-data-tweet-scraper-pay-per-result-cheapest` | $0.25/1k tweets, currently *working* (see below) |
| LinkedIn | `harvestapi/linkedin-post-search` | 2,213 monthly users, supports keyword search (not just profile URLs) |

**Important: `apidojo/tweet-scraper` was the first pick (5,275 users, top of the search results) but is currently broken.** Every run succeeds at the platform level but returns dataset items containing only `{"noResults": true}`. Tested with multiple queries (`"Claude"`, `"AI agents"`, etc.) and minimal payloads; consistently empty. Likely an X anti-bot regression on their end. The `kaitoeasyapi` actor returned real tweets immediately on the same queries, so we switched.

This is exactly the failure mode that justifies keeping `APIFY_X_ACTOR_ID` env-driven — when the chosen actor breaks, you swap one env var instead of redeploying.

### Bugs found and fixed during the live run

1. **Field name mismatch (X actor):** original collector sent `{"handles": [...]}`. The schemas published by both `apidojo/tweet-scraper` and `kaitoeasyapi` use different names entirely (`twitterHandles` for the former, `searchTerms` + `min_faves` for the latter). The old code would silently produce empty datasets even on a working actor.
2. **Field name mismatch (LinkedIn actor):** original collector sent `{"urls": [...], "maxItems": ...}`. The new `harvestapi/linkedin-post-search` uses `{"searchQueries": [...], "maxPosts": ...}`. Caught by the actor returning a 400 with `"Field input.sortBy must be equal to one of the allowed values: \"relevance\", \"date\""` once we got past field naming.
3. **LinkedIn parser was reading wrong keys:** real schema is nested (`engagement.{likes,comments,shares}`, `postedAt.date`, `author.name`, `linkedinUrl`) while old parser expected flat keys (`numLikes`, `postedAt` as a string, etc.). All 320 returned posts were silently dropped on the first live run before the fix.
4. **`_parse_datetime` didn't handle millisecond timestamps:** LinkedIn returns Unix ms (`1777437070070`), not seconds. Added a `value > 1e11` heuristic.

The pattern across all four bugs: **the collectors swallow exceptions to `return []`, so schema mismatches look like "no data found" instead of failing loudly.** Worth revisiting — at least logging the actual response body on first run of each session would have caught all four bugs in seconds instead of dataset-by-dataset detective work.

### Email delivery — Resend setup notes

- Configured `from_address: "KRYL <onboarding@resend.dev>"` because no domain is verified in this Resend account yet (see `https://api.resend.com/domains` returns 0).
- `onboarding@resend.dev` is Resend's sandbox sender — works only when sending to the account owner's email. For sending to other recipients, a verified domain is required at https://resend.com/domains.
- Recipient is `amitswsisa@gmail.com` (the Resend account email). Confirmed `last_event: delivered` for all 4 sends in this session.

### Security note

User pasted live API keys into `.env.example` (committed file). Not a git leak yet (no `.git` in this directory), but the keys (Gemini, Apify, Firecrawl, Resend) were exposed in chat. Moved them to `.env` (gitignored) and restored `.env.example` to a blank template. **The user should still rotate all four keys** since chat sessions can be cached/logged. Flagged this in the chat at the time.

### Verification — final live run results

| Step | Result |
|---|---|
| `pytest -q` | ✅ 2/2 passing |
| `run.py --dry-run` (RSS only) | ✅ 5 signals (web/RSS) |
| `run.py` (full live, 1st attempt) | ⚠️ 5 signals — apidojo/tweet-scraper broken, LinkedIn schema mismatch |
| `run.py` (full live, 2nd attempt) | ✅ 15 signals — switched to kaitoeasyapi for X, LinkedIn parser still wrong |
| `run.py` (full live, 3rd attempt) | ✅ **25 signals** across X / LinkedIn / web for both categories — all delivered to inbox |

Highlight signals from the final brief (proves quality):
- AI/X: `@sama` GPT-5.5-Cyber rollout (13k engagements), `@claudeai` Claude Security beta (16k), `@sundarpichai` Gemini Docs (19k)
- AI/LinkedIn: Tomer Weingarten (SentinelOne CEO) on Anthropic+SentinelOne partnership, Priscilla Chan on AI for health research
- The SaaS category surfaced obvious noise too (e.g. an unrelated Nigerian Supreme Court tweet matching `retention`) — that's the expected limit of pure keyword search and the trigger for adding curation in Phase 2.

### Apify CLI installed

Per user request, ran the official PowerShell installer (`irm https://apify.com/install-cli.ps1 | iex` via `powershell.exe`). Installed at `C:\Users\Amit\.apify\bin\apify.exe`, version `apify-cli/1.5.0` (Bun-bundled, no Node dependency). Authenticated via `apify login -t $APIFY_TOKEN`; logged in as `cyan_cellphone` (FREE plan). The CLI was used in this session for `apify actors search` to find the actors above.

The CLI is *not* part of the runtime pipeline — only used for human exploration. Pipeline still calls Apify via raw `requests`.

### Where this leaves the pipeline

**Working today:**
- Per-category keyword search on X (kaitoeasyapi) and LinkedIn (harvestapi/linkedin-post-search)
- Engagement-velocity ranking, top 5 per platform per category
- 48h time window
- Dedupe via SQLite memory
- HTML brief rendered with category → platform sections, hype-risk badges
- Resend delivery to `amitswsisa@gmail.com`
- Tests passing

**Known limitations and review points for next session:**
- **Pure keyword search has a noise floor.** SaaS category surfaced unrelated tweets matching single words like "retention." Either (a) tighten keywords to multi-word phrases only, (b) add seed-handle hybrid (Strategy D from the design discussion), or (c) add LLM relevance filter on top.
- **No ad-hoc category support yet.** User wanted "create category on the fly" — would be a CLI flag like `run.py --category "topic"` that generates keywords via Gemini and runs once without persisting.
- **Per-category virality thresholds not calibrated.** Currently `default_min_engagement_x=100`, `default_min_engagement_linkedin=25`. After a week of real briefs, calibrate per category — niche topics need lower floors.
- **Collectors swallow errors silently.** Should at minimum log the response body on actor failure. Cost us 4 rounds of debugging this session.
- **The `apify-client` SDK installed earlier in this log is now unused** (collectors still use raw `requests`). Either remove from `pyproject.toml` deps or migrate the collectors. Not urgent.
- **LinkedIn keyword search returns lots of recruiter spam and "I joined company X" posts.** Real signal is in there but ratio could be improved with a content-type filter (`harvestapi/linkedin-post-search` supports `contentType` and `authorKeywords`).

---

## 2026-05-01 - Quality filter layer added

Implemented the KRYL Quality Filter Plan. The pipeline is still local CLI-first and collectors are unchanged, but `Analyzer` now filters candidate posts before final ranking instead of ranking by engagement velocity alone.

### What changed

- [kryl/analyzer.py](kryl/analyzer.py) now applies deterministic relevance scoring, source quality scoring, combined confidence, and quality labels before grouping/ranking.
- [kryl/models.py](kryl/models.py) adds display/scoring fields to `SignalItem`: `quality_label`, `relevance_score`, `source_quality`, and `inclusion_reason`.
- [kryl/templates/brief.html](kryl/templates/brief.html) now shows `HIGH SIGNAL`, `WATCH`, or `HYPE RISK` badges plus a short reason each item was included.
- [config.yaml](config.yaml) replaced broad SaaS keyword `retention` with tighter phrases: `net revenue retention` and `SaaS retention benchmark`.
- [tests/test_analyzer_quality.py](tests/test_analyzer_quality.py) adds coverage for relevance inclusion, broad single-word rejection, hype labeling, source quality, confidence floor, and phrase preference.

### Scoring behavior

The relevance filter favors exact multi-word phrase/category matches and configured hashtags. Single broad terms are intentionally weak unless they are strong configured product/model terms like `LLM`, `Claude`, `Gemini`, `OpenAI`, or all-caps acronyms such as `PLG`.

Final confidence now combines relevance score, engagement velocity score, source quality, and a hype penalty. `settings.min_confidence` remains the final inclusion floor. Hype-risk items can still appear, but they are split into `hype_traps` and visibly labeled in the brief.

### Verification

| Step | Result |
|---|---|
| `python -m pytest tests/test_analyzer_quality.py -q` | 6 passed |
| `python -m pytest -q` | 8 passed |
| `python run.py --dry-run` with existing memory | 0 signals, expected because current candidates were already deduped |
| `python run.py --dry-run --config <temp fresh-memory config>` | 5 filtered signals, `latest_brief.html` generated |

### Review points for next session

- The fresh-memory smoke run surfaced web/RSS items only. That proves the CLI/render path, but the social-source filter should be reviewed after the next live X/LinkedIn run with fresh candidates.
- The current filter is deterministic by design. A later Gemini relevance/rerank pass can be added once the baseline produces enough examples to tune against.
- `latest_brief.html` now includes quality reasons, but memory history still stores only the previous core fields. No DB migration was needed.

### Files most worth reviewing for the next agent

- [kryl/collectors/x_collector.py](kryl/collectors/x_collector.py) and [linkedin_collector.py](kryl/collectors/linkedin_collector.py) — the new category-driven Apify integration. Note actor-specific payload keys.
- [kryl/analyzer.py](kryl/analyzer.py) — virality-first ranking logic and the per-platform velocity pivots.
- [kryl/templates/brief.html](kryl/templates/brief.html) — new email layout, hype-risk badge.
- [config.yaml](config.yaml) — the two real categories with calibrated keywords/hashtags.

---

## 2026-05-01 — Phase 2A: High-Signal Intelligence Pipeline

Transformed the raw engagement-based scraper into a robust 5-stage intelligence pipeline designed for high-signal output and cost efficiency.

### What was added

- **API Safety Layer:** Implemented `kryl/cache.py` and `kryl_cache.json` to store raw Apify responses. The `--dev-mode` flag allows for infinite testing/tuning without consuming Apify or Gemini credits.
- **Stage 1 (Pre-Filter):** Integrated `lingua-py` and regex-based boilerplate detection to discard short posts, non-English/Hebrew content, and common bot/spam templates.
- **Stage 2 (Semantic Deduplication):** Created `kryl/deduplication.py` using `datasketch` (MinHash) and Gemini Embeddings (`gemini-embedding-2`). Clusters similar topics to ensure the brief covers *trends*, not just repetitive posts.
- **Stage 3 (LLM Classification):** Implemented `kryl/classification.py` using `gemini-2.0-flash`. The LLM now evaluates every *new* unique item for relevance, hype-risk, and extracts a "Why it matters" action angle.
- **Stage 4 (Delta Detection):** Integrated with `memory.py` to ensure only net-new signals since the last run are classified, significantly reducing API costs.
- **Assembly & Formatting:** Redesigned `brief.html` with visual confidence bars (██████░░░░) and dedicated blocks for actionable insights.

### Key Decisions

- **Sequential vs Concurrent:** Initially used sequential processing with sleeps to respect Free Tier RPM limits. After user upgrade to Paid Tier, switched back to high-speed concurrency.
- **Classification Order:** Moved the LLM classification step *after* the database memory check. This ensures we only spend Gemini tokens on posts the user hasn't already seen.
- **Action Angles over Summaries:** Replaced long content snippets with LLM-generated "Action Angles" to satisfy the PRD requirement for decision-relevant intelligence.

### Performance Results (Final Test)

- **Collection:** 166 items fetched (Cached).
- **Pre-Filter:** 153 items kept (13 spam posts dropped).
- **Deduplication:** 148 unique clusters identified.
- **Classification:** 11 High-Confidence signals extracted (Claude Security, GPT-5.5 rollout, OpenAI AWS partnership).
- **Total Runtime:** < 60 seconds (Paid Tier).

---

## 2026-05-01 — Focused MVP pass: richer classifier output, resilient Gemini batching, AI-tools/operator framing

Codex agent ran a focused-MVP pass that hardens the existing pipeline rather than expanding scope. Off-plan Phase 2 / Gemini-agent remnants (the half-wired watchlist / deep-analysis / authority code that kept reappearing in earlier iterations) were removed so the codebase reflects exactly the focused MVP plan.

### What changed

- **Richer classifier output.** [kryl/classification.py](../kryl/classification.py) `LLMClassification` now carries `reader_takeaway`, `operator_action`, `trend_status`, `hype_warning`, `why_read` in addition to the original `action_angle` / `relevance_score` / `hype_score`. The prompt was rewritten as a strict AI-tools intelligence brief that targets *concrete* tool changes (model releases, agent workflows, benchmarks, pricing/access changes, open-source launches, demos, tool comparisons, adoption shifts) and explicitly demotes engagement bait and vague thought leadership.
- **Resilient Gemini batching.** Same module: per-batch retries with exponential backoff + jitter (`_backoff_seconds`), retry classification (`_is_retryable_error`: 429 / resource_exhausted / rate / quota / json / returned), malformed/partial JSON validation (count must match input length, every element must be a dict), automatic batch shrinking (split batch in half on persistent failure), and a structured fallback per item (`_fallback`) so the brief never has gaps. `classifier_batch_size` / `classifier_max_retries` / `classifier_batch_pause_seconds` are configurable in [config.yaml](../config.yaml).
- **`SignalItem` extended.** [kryl/models.py](../kryl/models.py) `SignalItem` gained `reader_takeaway`, `operator_action`, `trend_status` (default `"recurring"`), `hype_warning`, `why_read` — all default-empty so existing callers keep compiling.
- **Ranking re-tuned for AI-tool/operator value.** [kryl/analyzer.py](../kryl/analyzer.py) ranking favors items the classifier marks with concrete operator framing over pure engagement velocity. Hype-risk items are still labelled and split out, not dropped.
- **Brief template upgraded.** [kryl/templates/brief.html](../kryl/templates/brief.html) now leads each signal card with the plain-language `reader_takeaway` (or falls back to `action_angle`), shows a `trend_status` badge inline with the engagement metrics, surfaces "Operator move:" and "Why read:" callouts, and keeps "Hype Traps" as a separate section that renders the `hype_warning` line where present. The "no signals" empty state nudges the user to tighten category phrases or lower `min_confidence`.
- **Timestamped email subjects.** [kryl/emailer.py](../kryl/emailer.py) gained `build_subject()` that formats `email.subject_template` (default `"KRYL AI Brief - {timestamp}"` in [config.yaml](../config.yaml)) using the configured timezone (Asia/Jerusalem). Each daily send is now uniquely named so Gmail doesn't thread the briefs into one collapsed conversation.
- **AI-tools/operator config additions.** [config.yaml](../config.yaml) gained a third category (`AI Hacks & Tooling`) and expanded the `AI & Machine Learning` keyword/hashtag/`interests` lists with operator-leaning terms (`AI tool launch`, `AI workflow`, `AI agent framework`, `AI pricing`, `model benchmark`, `#AIAgents`, `#AITools`). Per-category `interests` is now a first-class field on [kryl/config.py](../kryl/config.py) `CategoryConfig`. New top-level settings: `gemini_model: "gemini-2.5-flash"`, `classifier_batch_size`, `classifier_max_retries`, `classifier_batch_pause_seconds`.
- **Off-plan code removed.** Half-wired watchlist / deep-analysis / authority scaffolding from earlier iterations was deleted so [kryl/discovery.py](../kryl/discovery.py), [kryl/memory.py](../kryl/memory.py), and the pipeline don't carry dead branches. Phase 2 (Expert Discovery) is fully specified in [docs/KRYL_EXPERT_DISCOVERY_PRD.md](KRYL_EXPERT_DISCOVERY_PRD.md) and remains the next milestone — but no half-built tables or fields remain in the focused-MVP code.
- **`--dev-mode` is now safe on cache miss.** [kryl/collectors/x_collector.py](../kryl/collectors/x_collector.py) and [kryl/collectors/linkedin_collector.py](../kryl/collectors/linkedin_collector.py) check `settings.dev_mode` and short-circuit with `CACHE MISS: Skipping Apify fetch ... because dev_mode is enabled.` instead of falling through to a live Apify call. This closes the silent-spend hole where a cold cache + `--dev-mode` would still consume credits.
- **New tests.** [tests/test_classifier.py](../tests/test_classifier.py) covers retry behavior, malformed-JSON/partial-batch handling, batch shrinking, and fallback population. [tests/test_emailer.py](../tests/test_emailer.py) covers timestamped-subject uniqueness across consecutive sends. Existing [tests/test_hype_detector.py](../tests/test_hype_detector.py), [tests/test_memory.py](../tests/test_memory.py), and [tests/test_analyzer_quality.py](../tests/test_analyzer_quality.py) still pass.

### Verification

| Step | Result |
|---|---|
| `python -m pytest` | 13 passed |
| `python -m compileall kryl` | OK |
| `python run.py --dry-run --dev-mode` | Pipeline ran end-to-end and rendered `latest_brief.html` |

The dry run produced **0 signals** because the cached fixture posts had already been seen by `kryl_memory.sqlite` and were filtered out at the delta-detection stage. This is the expected behavior of the rolling memory — not a regression. To exercise the renderer/classifier on stale-but-valid fixtures, either reset the SQLite (`rm kryl_memory.sqlite`) or run with a fresh-memory config. **No live (non-dry) email send was performed** to avoid noise on `amitswsisa@gmail.com` while iteration is ongoing.

### Review points for next session

- **Phase 2 (Expert Discovery) reference spec.** The full PRD lives in [docs/KRYL_EXPERT_DISCOVERY_PRD.md](KRYL_EXPERT_DISCOVERY_PRD.md). The focused MVP intentionally does not implement the watchlist / authority / four-section brief — pick that back up as a separate, scoped pass once the current AI-tools framing has been validated against a few days of real briefs.
- **`reader_takeaway` vs `action_angle` migration.** The brief template prefers `reader_takeaway` and falls back to `action_angle`. The fallback can be removed once a few live runs confirm the classifier is reliably populating the new field.
- **Resetting memory before the first real demo run.** Because the dry run hit an already-warm SQLite, the next live brief will also see most fixture URLs as already-seen. Plan to delete `kryl_memory.sqlite` (or use a separate db path) before the first real "show this works" run.
- **`gemini_model` is now `gemini-2.5-flash`.** Confirm the API key has access to 2.5; the previous default was 2.0-flash (deprecated June 1, 2026 per the tech-stack report).

---

## 2026-05-03 — Multi-source radar, expert targeting, and signal-quality upgrades

### Motivation

After reviewing briefs and discussing with Codex's analysis, three structural gaps were identified:

1. **Timing problem:** `min_faves: 100` for X meant posts from Karpathy, Willison, etc. at hour 1 (80 likes) were silently dropped. The system was finding posts that already went viral, not posts about to.
2. **Source blind spots:** Only X and LinkedIn. Reddit practitioners and HN builders post real usage signals before influencers do — and those sources were completely missing.
3. **Signal quality:** The confidence formula had no concept of novelty (is this genuinely new?) or concrete demos (can I reproduce this today?). Cross-platform corroboration — the same topic appearing on Reddit + X + HN — was not a positive signal at all.

Platform framing insight from Codex: X = what's emerging, LinkedIn = what's becoming sellable, Reddit/HN = what's actually being used or challenged. These should be visible in the brief.

### What changed

**New collectors (no API keys needed):**
- [kryl/collectors/hn_collector.py](../kryl/collectors/hn_collector.py) — Hacker News via free Algolia API (`hn.algolia.com/api/v1/search`). Searches categories as queries, restricts to the configured time window. Collected 94 live items on first run.
- [kryl/collectors/reddit_collector.py](../kryl/collectors/reddit_collector.py) — Reddit public JSON API (`reddit.com/r/{sub}/hot.json`). Pulls from 9 configured subreddits: r/ClaudeAI, r/ClaudeCode, r/LocalLLaMA, r/AI_Agents, r/n8n, r/OpenAI, r/singularity, r/MachineLearning, r/SideProject. Collected 153 live items on first run. No API key required; uses `User-Agent` header only.

**Pipeline wiring** ([kryl/pipeline.py](../kryl/pipeline.py)):
- `HNCollector` and `RedditCollector` imported and added to `collector_by_platform` dict.
- Both activated by `active_platforms` config — adding/removing platforms requires only a config change.

**Config — 5 tighter categories** ([config.yaml](../config.yaml)):
Replaced the 3 broad categories with 5 specific buckets aligned to the research plan:
1. **Agentic Coding** — Claude Code, Codex CLI, Cursor, Devin, MCP server, subagents, agent evals, SWE-bench
2. **AI Automation** — n8n, Make.com, Trigger.dev, Browserbase, multi-agent systems, "replaced with agents"
3. **Model Releases & Research** — GPT-5, Claude 4, DeepSeek, Qwen, Kimi, Mistral, benchmarks, papers
4. **AI Tools & Launches** — v0.dev, bolt.new, Replit Agent, GitHub demos, Product Hunt launches
5. **SaaS & Product Strategy** — tightened to multi-word phrases only (was producing noise with single words)

**Expert handle targeting** ([config.yaml](../config.yaml), [kryl/collectors/x_collector.py](../kryl/collectors/x_collector.py)):
- `sources.x_handles` now has 15 expert accounts (Karpathy, Willison, LeCun, Chollet, swyx, Mollick, etc.)
- X collector runs a separate `from:handle1 OR from:handle2 OR ...` query with `min_faves: 20` and `queryType: Latest` — catches early posts before they reach the 100-like threshold
- Analyzer gives +0.12 confidence boost to any post from a known handle

**New scoring signals** ([kryl/analyzer.py](../kryl/analyzer.py)):
- **Novelty boost:** `+ (novelty_score - 0.5) * 0.12` — genuinely new content scores higher; recycled mainstream coverage is penalised
- **Concrete demo boost:** `+ 0.10 if has_concrete_demo` — posts showing working code, real workflows, or reproducible results score significantly higher
- **Cross-platform corroboration:** `+ 0.08 if cross_platform` — same topic key appearing on 2+ platforms is treated as an emerging trend signal (not noise)
- **New platform source quality:** HN = 0.62 (highest — developer adoption signal), Reddit = 0.52, LinkedIn = 0.58, X = 0.48

**New classifier fields** ([kryl/classification.py](../kryl/classification.py)):
- `novelty_score` 0.0–1.0: is this genuinely new, or already mainstream?
- `has_concrete_demo` boolean: does this post show working code / real workflow?
- Gemini prompt rewritten to prioritise: early-signal posts from builders, agentic coding patterns, working demos, concrete experiments. Now explicitly demotes recycled mainstream takes.
- `operator_action` prompt instruction changed: must suggest a **specific experiment** the reader can try this week, not vague roadmap advice.

**Models** ([kryl/models.py](../kryl/models.py)):
- `SignalItem` gains: `novelty_score`, `has_concrete_demo`, `cross_platform`

**Email template** ([kryl/templates/brief.html](../kryl/templates/brief.html)):
- Platform context pill on each card: X = "emerging" (amber), LinkedIn = "sellable" (blue), Reddit = "practitioners" (purple), HN = "builders" (green)
- "demo" badge (green) when `has_concrete_demo = true`
- "cross-platform" badge (blue) when same topic seen on 2+ platforms

**Renderer** ([kryl/renderer.py](../kryl/renderer.py)):
- Added `PLATFORM_CONTEXT` dict passed to template
- Added platform labels for `reddit` and `hn`

### Verification

| Step | Result |
|---|---|
| `python -m pytest -q` | ✅ 15 passed |
| HN collector live test | ✅ 94 items ("Claude Code still doesn't support AGENTS.md" — first result) |
| Reddit collector live test | ✅ 153 items from 9 subreddits (r/ClaudeAI, r/n8n, etc.) |
| Config parse | ✅ 5 categories, 4 active platforms, 15 expert handles, 9 subreddits |
| Template render with mock data | ✅ All badges and platform context elements present |

### Architecture note

The Codex analysis identified the core product insight: "collect signals → cluster patterns → test usefulness → summarize advantage → recommend experiments." The cross-platform corroboration now partially implements "cluster patterns" — the same topic on Reddit + X + HN within the same time window is surfaced as a confirmed trend rather than noise. The concrete demo scoring implements "test usefulness." The revised `operator_action` prompt implements "recommend experiments."

### Review points for next session

- **Reddit rate limiting:** Reddit's public JSON API has no auth but may throttle on consecutive subreddit fetches. If 429s appear, add a small sleep between subreddit requests or switch to a Reddit Apify actor.
- **HN engagement floor:** Currently no min score filter on HN items (any item from the time window passes). Consider adding `min_score: 5` for HN to reduce noise from very low-traction posts.
- **Category assignment for HN/Reddit:** Both collectors assign categories by simple keyword heuristic (`_category_for_query` / `_SUBREDDIT_CATEGORY`). Items from r/LocalLLaMA about Codex will be mis-categorised. A future pass could run Gemini category assignment as a pre-classification step.
- **Expert handles for Reddit/HN:** Currently expert boost only applies to X (handle-based). Reddit and HN don't have a reliable handle list. Could add a `reddit_users` config list for power users (e.g. known Claude Code contributors).
- **Cross-platform topic matching granularity:** Current `_topic_key_for_raw` uses 2–3 tokens. Very specific model names (e.g. "claude-opus-4.1") will match correctly; very generic topics (e.g. "AI agents") will over-match. Tune after a few live runs.
