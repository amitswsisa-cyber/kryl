# KRYL_EXPERT_DISCOVERY_PRD.md — Phase 2

> Phase 2 PRD covering the upgrade from keyword-search engine to insider-headhunter + deeper action analysis. Sits alongside [prd.md](prd.md) (Phase 1).
> **Audience:** dual — CEO/operator AND ordinary curious reader. Default reader persona: **curious reader**.
> **Status:** spec finalized 2026-05-01. Implementation pending.

---

## 1. Problem Statement

KRYL Phase 1 reliably delivers a daily brief from keyword matches across X, LinkedIn, RSS, with hype suppression and a 7-day rolling memory. Two gaps remain that block the product from being something a CEO would actually rely on, and from being something an ordinary curious reader would forward to a friend:

1. **Search-engine, not headhunter.** Keyword matching surfaces *loud* content. The 1% of voices in any category — the people who are consistently right and respected — get drowned out by viral keyword noise. A CEO reading the brief doesn't get "Karpathy quietly shipped X"; they get "the keyword 'AI agents' was used 4,000 times today."
2. **One-size-fits-all action angles.** The current `action_angle` field is 15 words generated in a single batched LLM call. It serves neither the CEO who needs a Monday-morning move, nor the ordinary curious reader who wants to know "is this trending or hype, and why should I care?"
3. **Missing the 'AI Hack' Edge.** Readers want more than just news; they want to know *how to update their AI stack* and which new tools actually matter. The brief needs to solve the problem of "how do I stay current without spending 5 hours a day on X?"

The product vision from Phase 1 (`prd.md` §1) — *"be my intelligence agent that helps me understand what's new in every social media platform, and don't get sucked into the thumbnail trap"* — is only half-delivered without these upgrades.

## 2. Two reader personas, one brief

KRYL must serve both without forking the product:

| Persona | Wants | Doesn't want |
|---|---|---|
| **CEO / operator** | Insider signal, the Monday-morning move, what changed in $/% terms | Doomscroll, hype, recycled commentary |
| **Curious reader** | What's trending, what's hype to ignore, what's interesting to *me* | Jargon, executive framing, "go re-run your unit-economics model" |

**The user's confirmed default is curious reader** — cards lead with plain-language `reader_takeaway`; operator framing is generated and shown smaller. Flippable in `config.yaml` via `reader_persona: operator | reader | both`.

## 3. Solution Overview

Three product threads, delivered as one brief:

### Thread 1 — Expert Discovery & Trend Scouting (the headhunter)
Per-category watchlist of credible voices, scored on a 30-day rolling track record. Watchlist posts get an authority boost in the confidence formula and rank in a dedicated "🎯 Insider Signals" section. We also use search tools (Bright Data/Tavily) to scout for the *trendiest* posts that haven't hit the keywords yet.

### Thread 2 — Four-section brief
Each item lands in exactly one section, in this top-to-bottom order:

- **🎯 Insider Signals** — watchlist voices.
- **🔥 Trending Now** — keyword-driven, high-velocity, deduped against Insider.
- **⚠️ Hype Trap** — existing logic, kept separate so readers learn to distrust it.
- **🎨 For You** — per-category `interests` keywords (lower confidence floor, higher diversity).

### Thread 3 — Deeper Action Angles
Two-pass classification. Pass 1 cheap filter; Pass 2 generates structured fields per surviving item:
- `what_changed` — concrete delta with numbers.
- `operator_action` — Monday-morning move (CEO persona).
- `reader_takeaway` — plain-language "why this is interesting" (curious reader; **default emphasis**).
- `trend_status` — `breaking | building | peaking | fading | recurring`.
- `hype_warning` — populated only when hype_score > 0.55.
- `who_else_is_watching` — watchlist voices engaging within 72h.

## 4. User Stories

### P0 — Must-have

**US-1: Insider voices ranked above keyword noise.**
As either persona, I want posts from KRYL's per-category watchlist to appear at the top of the brief, so a quiet post from the right person ranks above a viral keyword match. Acceptance: Insider Signals section renders above Trending Now; an insider post with engagement velocity below the keyword threshold still surfaces.

**US-2: Self-improving watchlist.**
As the operator, I want the watchlist to demote voices whose recent posts repeatedly score as hype or low-relevance, so the watchlist stays sharp without manual curation. Acceptance: `voice_track_record` table is populated; `--recalc-authority` flag re-scores voices and flips status when authority drops below 0.4.

**US-3: Curious-reader-mode brief.**
As an ordinary reader (default persona), I want every card to lead with a plain-language takeaway so I can read the brief without executive framing. Acceptance: with `reader_persona: reader` in config, `reader_takeaway` is the prominent callout on every card; `operator_action` renders smaller.

**US-4: Trending vs Hype clearly separated.**
As any reader, I want a clear "🔥 Trending Now" section AND a "⚠️ Hype Trap" section so I can see what's loud AND what's loud-but-empty. Acceptance: both sections render; same-day items never double-appear; Hype Trap items each include a 1-line `hype_warning` in plain language.

**US-5: For-You personalization.**
As any reader, I want a "🎨 For You" section that surfaces items matching my personal `interests` keywords, even when they don't pass the strict signal threshold. Acceptance: items match at least one configured `interests` keyword; section caps at 3 items; confidence floor is 0.45 (not 0.55).

### P1 — Should-have

**US-6: Trend status badge.** Each card shows `breaking | building | peaking | fading | recurring` so readers know whether they're early or late.

**US-7: Persona switch in config.** Setting `reader_persona: operator` flips card emphasis to the operator framing without rebuilding the brief logic.

## 5. Functional Requirements

- New SQLite tables: `expert_voices`, `voice_track_record` in the existing `kryl_memory.sqlite`.
- `python run.py --discover` seeds the watchlist for all categories (or one with `--category="..."`); idempotent.
- `python run.py --recalc-authority` recomputes scores; safe to run weekly via Windows Task Scheduler.
- Existing collectors gain a `by_author=handle` mode that bypasses keyword/engagement filters.
- New `EXPERT_DISCOVERY_PROMPT`, `AUTHORITY_SCORE_PROMPT`, `DEEP_ANALYSIS_PROMPT` in `kryl/prompts.py`.
- Brief template renders four sections in fixed order; each item appears in exactly one.
- `reader_persona: reader|operator|both` in `config.yaml` controls per-card emphasis without changing data.

## 6. Non-Functional Requirements

- **LLM cost ceiling:** added Pass 2 deep analysis must stay under $2/month at default brief size (~10–15 items/day).
- **Apify cost ceiling:** watchlist seeding is a quarterly one-off (~$5–15); daily watchlist collection scales linearly with watchlist size (cap at 10 voices × 2 platforms × 5 categories = 100 author fetches/day; cost ≈ $1–3/month).
- **Backwards compatible:** existing dry-run path keeps working; missing `expert_voices` data falls back to keyword-only mode (no errors).
- **Single-operator MVP:** no web UI; SQLite + CLI is the management surface.

## 7. Data Model Additions

```sql
expert_voices(
  id INTEGER PRIMARY KEY,
  category TEXT NOT NULL,
  platform TEXT NOT NULL,            -- 'x' | 'linkedin'
  handle TEXT NOT NULL,
  display_name TEXT,
  authority_score REAL,              -- 0.0–1.0 rolling reputation
  follower_count INTEGER,
  added_at TIMESTAMP,
  last_evaluated_at TIMESTAMP,
  status TEXT                        -- 'candidate' | 'watchlist' | 'demoted'
);

voice_track_record(
  id INTEGER PRIMARY KEY,
  voice_id INTEGER REFERENCES expert_voices(id),
  post_url TEXT,
  post_date TIMESTAMP,
  llm_relevance REAL,
  hype_score REAL,
  confidence REAL,
  was_corroborated INTEGER,          -- did another watchlist voice echo it within 72h?
  was_signal INTEGER                 -- did it ship in a brief?
);
```

## 8. Confidence Formula Update

```
Confidence = (0.40 * LLM_Relevance)
           + (0.22 * Velocity)
           + (0.20 * SourceQuality)
           + (0.18 * VoiceAuthority)   # NEW; 0.0 for non-watchlist posts
           - HypePenalty
```

Watchlist posts inherit their voice's `authority_score`; non-watchlist posts get 0. This is what makes a quiet insider post rank above a viral keyword match.

## 9. Success Criteria

Phase 2 ships when ALL of these are true:

1. After `--discover` for "AI & Machine Learning," the SQLite has 10+ watchlist voices with non-zero authority scores.
2. A daily run with `reader_persona: reader` produces a brief where every card's prominent line is the plain-language `reader_takeaway`.
3. The "🎯 Insider Signals" section ranks above "🔥 Trending Now," and at least one insider post with low engagement appears on a representative day.
4. The "⚠️ Hype Trap" section populates with at least one item whose `hype_warning` line a curious reader nods at.
5. The "🎨 For You" section matches a user-configured `interests` keyword on a representative day.
6. After 3 daily runs + one `--recalc-authority`, voice authority scores have updated based on track record.
7. Total monthly cost increase from this phase stays under $5/month at default settings.

## 10. Risks & Mitigations

| Risk | Mitigation |
|---|---|
| Watchlist seeding hallucinates non-existent handles | Verify-reach step drops any handle that fails Apify fetch |
| Per-card deep analysis LLM cost runs away | Pass 2 only runs on top-N survivors of Pass 1 (N = `max_signal_items × 2`) |
| Curious-reader takeaway becomes generic / boring | `DEEP_ANALYSIS_PROMPT` includes negative examples, forbids hedging language, allows null when source lacks detail |
| Voice tier-1 in one category but tier-3 in another | Authority scores stored per `(voice, category)` — a voice in two categories has two independent scores |
| Trend status guesses wrong on long-tail items | `recurring` is the safe default when LLM is unsure; readers learn to weight it lower |
| Apify per-minute rate limits during watchlist seeding | Seeding runs spaced + retried; this is what surfaced as "API Failure / Review manually" in the 150-post test |

## 11. Out of Scope (defer to Phase 3+)

- Multi-recipient distribution (already P1 in Phase 1 PRD).
- Web UI for watchlist management.
- Hebrew-language voice ranking (existing prefilter handles Hebrew content; ranking prompt is English-first).
- Reddit watchlist (Reddit collection is itself a Phase 1.1 item).
- LLM fine-tuning a custom hype classifier — current Gemini Flash heuristics are adequate.

## 12. Open Questions

1. Should `--discover` run automatically when a new category is added to `config.yaml`, or stay manual?
2. Should the brief show credibility notes (e.g., "This watchlist was last refreshed N days ago") to set reader expectation?
3. Should `interests` keywords be per-category or top-level? Plan currently has them per-category — top-level may be simpler for the curious-reader use case.

## 13. Reference: Files Affected

| File | Change |
|---|---|
| `kryl/memory.py` | Add `expert_voices` + `voice_track_record` tables + helper methods |
| `kryl/discovery.py` | Rewrite as multi-step seeder with verify + score steps |
| `kryl/prompts.py` | Add `EXPERT_DISCOVERY_PROMPT`, `AUTHORITY_SCORE_PROMPT`, `DEEP_ANALYSIS_PROMPT` |
| `kryl/collectors/x_collector.py` | Add `by_author=handle` mode |
| `kryl/collectors/linkedin_collector.py` | Add `by_author=handle` mode |
| `kryl/models.py` | Extend `RawItem` (voice_id, voice_authority); extend `SignalItem` (operator_action, reader_takeaway, trend_status, hype_warning, who_else_is_watching, section) |
| `kryl/pipeline.py` | Add watchlist collection pre-pass; wire two-pass classification |
| `kryl/classification.py` | Split into Pass 1 (cheap filter) + Pass 2 (deep, persona-aware) |
| `kryl/analyzer.py` | Add `voice_authority_boost` term to confidence formula; assign `section` |
| `kryl/templates/brief.html` | Four-section layout; persona-aware card emphasis |
| `run.py` | Add `--discover` and `--recalc-authority` flags |
| `config.yaml` | New `expert_discovery:` block; new per-category `interests:` array; new top-level `reader_persona:` (default `reader`); Added **AI Hacks & Tooling** category. |
