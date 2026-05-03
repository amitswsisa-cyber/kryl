# KRYL — Final Implementation Plan (Research-Informed)

> **Goal**: Automated daily intelligence engine — collects from X, LinkedIn, blogs/web — compares against 7-day rolling memory — separates signal from hype — delivers HTML email brief.

## Architecture

```mermaid
graph TD
    subgraph User Onboarding
        SETUP[Topic Picker<br/>Categories + Interests]
        DISCO[Expert Discovery<br/>LLM Seed + Platform Validation]
    end

    subgraph Collection Layer
        X_COL[X Collector<br/>Apify Actor]
        LI_COL[LinkedIn Collector<br/>Apify Actor]
        WEB_COL[Web/Blog Collector<br/>Firecrawl + RSS]
    end

    subgraph Processing Pipeline
        DEDUP[Deduplication<br/>Content Hashing]
        DELTA[Delta Detection<br/>vs 7-day Memory]
        LLM[Gemini Analysis<br/>Signal Classification]
        HYPE[Hype Detector<br/>Multi-source Corroboration]
        RANK[Quality Floor<br/>Confidence Scoring]
    end

    subgraph Memory
        DB[(SQLite<br/>Rolling 7-day)]
    end

    subgraph Output
        RENDER[Brief Renderer<br/>Jinja2 HTML]
        EMAIL[Email Delivery<br/>Resend]
    end

    SETUP --> DISCO --> X_COL & LI_COL & WEB_COL
    X_COL & LI_COL & WEB_COL --> DEDUP
    DEDUP --> DB
    DB --> DELTA --> LLM --> HYPE --> RANK
    RANK --> RENDER --> EMAIL
```

---

## Research-Driven Decisions

### Technology Stack (Confirmed)

| Component | Choice | Why (from research) |
|---|---|---|
| **X data** | **Apify Actor** (primary) + X API pay-per-use (optional) | Research confirms: community treats third-party scrapers as default. Apify wins on dev experience + cost. X API pay-per-use at ~$0.005/read is viable as fallback for structured data |
| **LinkedIn data** | **Apify Actor** | LinkedIn's closed ecosystem makes official API impractical (requires partnership program). Apify has LinkedIn scraper Actors |
| **Web/Blog data** | **Firecrawl** + `feedparser` for RSS | Research confirms Firecrawl is "set-and-forget" for converting pages to LLM-ready markdown |
| **LLM** | **Google Gemini 2.0 Flash** | User confirmed — cheaper than OpenAI |
| **Email** | **Resend** | User confirmed — 3K free emails/mo |
| **Memory** | **SQLite** | Local MVP, simple, no server needed |
| **Deployment** | **Local Windows** + scheduled task | User confirmed — early stage |

### Expert Discovery Architecture (New — from Search 3+4)

Research revealed that LLM context alone is **not sufficient** for expert discovery. The plan uses a **two-layer approach**:

**Layer 1 — LLM Seed (Gemini)**: When user picks a category, Gemini generates a starter list of ~10 known voices + hashtags + blogs. Fast but imperfect — may miss emerging voices, may hallucinate handles.

**Layer 2 — Platform Validation + Engagement Ranking**:
- **X**: Use Apify to search by topic keywords → rank accounts by engagement (replies, reposts) in last 7 days → surface top voices automatically
- **LinkedIn**: Use Apify LinkedIn scraper → search hashtag feeds → rank by engagement ratios (not raw counts) → flag "Top Voice" badge holders
- **Blogs/Web**: Use Firecrawl to scan known industry aggregators → extract author names → cross-reference across platforms

**Key insight from research**: LinkedIn expert discovery barely exists on Reddit — it's a closed ecosystem. Our approach: scrape LinkedIn hashtag feeds via Apify, weight by engagement *ratios* (comments/followers, not raw counts), and cross-validate with X presence.

### Hype Detection Framework (New — from Search 5)

Research provided a concrete framework. KRYL will use:

**Hype Signals** (items flagged as potential noise):
- Marketing-driven claims vs reproducible evidence
- Single-source validation only
- Fear-mongering framing ("terrifying", "out of control")
- Sudden engagement spikes without substance
- Comparison to hypothetical scenarios, not actual baselines

**Real Signal Indicators** (items promoted as genuine):
- Multi-source corroboration (3+ independent sources)
- Quantified improvements over prior art
- Temporal consistency (matches author's prior positions)
- Cross-platform validation (seen on both X AND blogs/LinkedIn)

**Contamination Signals** (flagged for caution):
- AI-generated content recycling (model outputs feeding back)
- Self-referential claims
- Watermark anomalies across platforms

### Competitive Differentiation (from Search 1)

Research revealed the market has split into:
1. **Enterprise monitoring** (Brandwatch, Sprout Social) — too expensive, too broad
2. **Newsletter digests** (TLDR AI, The Rundown) — passive, no customization, no delta detection
3. **Aggregators** (Feedly AI, Particle) — good at discovery, bad at filtering

**KRYL's gap**: None of these do **delta-aware, hype-suppressing, multi-category, cross-platform intelligence** with a quality floor. The "two-tier stack" pattern (aggregator + digest) is what users build manually — KRYL automates it.

**Key research insight**: The sweet spot is **8-15 sources** per brief. Under 8 = blind spots. Over 15 = too long to read. KRYL should default to ~10 sources per category.

---

## User Onboarding UX (New)

The user needs an easy way to configure what they care about. Design:

### Step 1: Category Selection
Present a curated menu of categories the user can toggle:

```
┌─────────────────────────────────────────────┐
│  What do you want to track?                 │
│                                             │
│  ☑ AI & Machine Learning                    │
│  ☑ SaaS & Product Strategy                  │
│  ☐ Crypto & DeFi                            │
│  ☐ Cybersecurity                            │
│  ☐ No-Code / Automation                     │
│  ☐ Marketing & Growth                       │
│  ☐ Developer Tools                          │
│  ☑ Custom: _______________                  │
│                                             │
│  [Continue →]                               │
└─────────────────────────────────────────────┘
```

### Step 2: Auto-Discovery
For each selected category, KRYL automatically:
1. Asks Gemini for seed voices + hashtags + blogs
2. Validates X handles via Apify search
3. Discovers top-engagement accounts in that niche (last 7 days)
4. Presents results for user confirmation

### Step 3: Refinement
User can add/remove specific accounts, blogs, or keywords. Config saved to `config.yaml`.

---

## Proposed File Structure

```
KRYL/
├── prd.md
├── config.yaml                     # User categories, sources, settings
├── .env.example
├── .env                            # Secrets (gitignored)
├── .gitignore
├── pyproject.toml
├── run.py                          # CLI: python run.py [--dry-run] [--setup]
├── kryl/
│   ├── __init__.py
│   ├── config.py                   # Pydantic config models
│   ├── models.py                   # RawItem, SignalItem, BriefOutput
│   ├── memory.py                   # SQLite rolling 7-day store
│   ├── analyzer.py                 # Gemini signal classification
│   ├── prompts.py                  # All LLM prompt templates
│   ├── llm_client.py               # Gemini API wrapper
│   ├── hype_detector.py            # Hype detection framework
│   ├── renderer.py                 # HTML brief renderer
│   ├── emailer.py                  # Resend email delivery
│   ├── pipeline.py                 # Main orchestrator
│   ├── discovery.py                # Expert/voice auto-discovery
│   ├── collectors/
│   │   ├── __init__.py             # Base collector protocol
│   │   ├── x_collector.py          # X via Apify
│   │   ├── linkedin_collector.py   # LinkedIn via Apify
│   │   └── web_collector.py        # Blogs via Firecrawl + RSS
│   └── templates/
│       └── brief.html              # Jinja2 email template
├── research/                       # Research reports (reference)
│   ├── toolscompititores.md
│   ├── toolstackreport.md
│   └── Research_Findings_Searches_4_5.md
└── tests/
    └── ...
```

**New files vs original plan**: `hype_detector.py` (dedicated hype framework), `discovery.py` (expert auto-discovery).

---

## Build Order

| Phase | What | Files | Est. Time |
|-------|------|-------|-----------|
| **1** | Scaffold + Config + Models | `pyproject.toml`, `.env.example`, `config.yaml`, `config.py`, `models.py` | 30 min |
| **2** | Memory Store | `memory.py` | 20 min |
| **3** | Gemini LLM Client | `llm_client.py` | 15 min |
| **4** | Prompts + Hype Detector | `prompts.py`, `hype_detector.py` | 30 min |
| **5** | Web Collector (easiest, test data flow) | `web_collector.py` | 20 min |
| **6** | Analyzer (the brain) | `analyzer.py` | 40 min |
| **7** | Brief Renderer + Template | `renderer.py`, `brief.html` | 30 min |
| **8** | Emailer | `emailer.py` | 10 min |
| **9** | Pipeline + CLI | `pipeline.py`, `run.py` | 20 min |
| **10** | X + LinkedIn Collectors | `x_collector.py`, `linkedin_collector.py` | 30 min |
| **11** | Expert Discovery | `discovery.py` | 30 min |
| **12** | Testing + Polish | End-to-end validation | 30 min |

---

## Verification Plan

1. **`python run.py --dry-run`** — full pipeline, skip email, print to console
2. **`python run.py`** — full run, send real email
3. **Run on 2 consecutive days** — verify delta detection (Day 2 ≠ Day 1)
4. **Review signal quality** — are hype traps correctly identified?
5. **Check source links** — all clickable, all real

---

## Open Questions (Remaining)

1. **Your initial categories** — what topics do you want to monitor from Day 1?
2. **Your email address** — where should the daily brief be sent?
3. **Schedule** — what time of day (and timezone) for the brief?
4. **Gemini API key** — do you already have one, or need to set up?
5. **Apify account** — do you have one, or need to create?
