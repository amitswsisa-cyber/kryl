# KRYL Intelligence Engine — Tech Stack Research Report

> **Research date:** May 1, 2026 | **Sources:** Bright Data Search, Google SERP, Apify Store, Google AI pricing page, Resend pricing page, community comparisons

---

## Executive Summary

This report maps every layer of the KRYL tech stack to a specific tool with verified 2026 pricing. The recommended stack runs **~$15–35/month** for a single-operator MVP processing 5 categories daily across X, LinkedIn, Reddit, and blogs.

**Recommended Stack at a Glance:**

| Layer | Tool | Monthly Cost (MVP) |
|---|---|---|
| X/Twitter collection | Apify — `kaitoeasyapi` or `xquik/x-tweet-scraper` | $2–8 |
| LinkedIn collection | Apify — `apimaestro/linkedin-posts-search-scraper` | $2–5 |
| Reddit collection | Apify — Reddit Scraper | $1–3 |
| Blog/web scraping | Crawl4AI (self-hosted, free) or Firecrawl (cloud, ~$16/mo) | $0–16 |
| LLM analysis | Gemini 2.5 Flash (paid tier) | $3–8 |
| Rolling memory | SQLite (local file) | $0 |
| Email delivery | Resend (Free → Pro) | $0–20 |
| Scheduling | `node-cron` or Windows Task Scheduler | $0 |
| **Total** | | **~$8–60** |

---

## Layer 1: X/Twitter Data Collection

### Recommendation: **Apify Actors (pay-per-result)**

The official X API is economically disqualified at $200/mo Basic for 10K tweets. Apify's pay-per-result actors deliver 5–20x cheaper unit economics.

### Actor Comparison (verified April 2026)

| Actor | Price | Rating | Best For |
|---|---|---|---|
| [xquik/x-tweet-scraper](https://apify.com/xquik/x-tweet-scraper) | **$0.15/1K tweets** | — | Cheapest option; 40+ search filters, batch lookup |
| [kaitoeasyapi](https://apify.com/kaitoeasyapi/twitter-x-data-tweet-scraper-pay-per-result-cheapest) | **$0.25/1K tweets** | 4.44 | High-volume keyword/handle pulls; proven reliability |
| [apidojo/tweet-scraper V2](https://apify.com/apidojo/tweet-scraper) | **$0.40/1K tweets** | 3.99 | Advanced search operators (`from:`, `since:`, `until:`, `lang:`, `min_faves:`); 30–80 tweets/sec |
| [apidojo/twitter-scraper-lite](https://apify.com/apidojo/twitter-scraper-lite) | Event-based | 4.30 | Search + URLs + profiles + lists + conversations in one Actor |

### KRYL-Specific Recommendation

Start with **`kaitoeasyapi`** for daily keyword monitoring — it's the sweet spot between price ($0.25/1K) and reliability (4.44 rating). Use `apidojo/tweet-scraper V2` when you need advanced search operators like `since:/until:` for date-windowed pulls.

**Cost estimate:** 5 categories × ~2,000 tweets/day = 10K tweets/day × 30 days = **300K tweets/mo ≈ $75**. But KRYL doesn't need raw volume — it needs *filtered* signal. With smart queries (specific handles, keyword combos), expect **5–20K tweets/mo = $1.25–5**.

### Key Operational Notes

- Always set `maxItems` to avoid runaway costs
- Pay-per-result actors include proxy costs in unit price
- Budget 1–2 days of breakage per quarter when X changes frontend
- No login cookies needed for tweet/profile/search; follower lists require cookies (avoid)

---

## Layer 2: LinkedIn Data Collection

### Recommendation: **Apify — LinkedIn Posts Search Scraper (no cookies)**

LinkedIn is the most aggressively defended platform. Cookie-free actors are essential to avoid account bans.

### Best Actor for KRYL's Use Case

| Actor | Price | Cookies? | Output |
|---|---|---|---|
| [apimaestro/linkedin-posts-search-scraper-no-cookies](https://apify.com/apimaestro/linkedin-posts-search-scraper-no-cookies) | **$5/1K posts** | ❌ No | Post text + engagement metrics (where exposed) |
| [harvestapi/linkedin-profile-search](https://apify.com/harvestapi/linkedin-profile-search) | $0.10/search page | ❌ No | Profile list from search URL (for "top voices" tracking) |

### KRYL-Specific Recommendation

Use **`linkedin-posts-search-scraper`** for keyword/hashtag monitoring of LinkedIn content. At $5/1K posts, budget ~500–1,000 posts/mo for 5 categories = **$2.50–5/mo**.

> [!WARNING]
> LinkedIn engagement counts are "as-rendered" and can lag. Don't treat them as audit-grade metrics — they're directional signals only.

---

## Layer 3: Reddit Data Collection

### Recommendation: **Apify Reddit Scrapers**

Reddit is identified in your competitor research as the "known blind spot" that mainstream monitoring tools underweight. KRYL should treat this as a differentiation opportunity.

### Available Options

| Actor | Type | Best For |
|---|---|---|
| [apify/reddit-scraper](https://apify.com/apify/reddit-scraper) | Official Apify actor | Subreddit posts + comments by keyword |
| Community Reddit actors | Various pricing | Niche subreddit monitoring |
| Reddit's own API | Free tier available | Structured data but rate-limited |

### KRYL-Specific Recommendation

Reddit's official API still has a free tier for read access. For MVP, consider **Reddit API first** (free, structured JSON) and fall back to Apify Reddit actors if rate limits are hit. Budget: **$0–3/mo**.

---

## Layer 4: Blog & Web Scraping

### Recommendation: **Crawl4AI (self-hosted) for MVP; Firecrawl Cloud as upgrade path**

For scraping blogs, niche sites, and competitor pages, you have three strong options:

| Tool | Type | Cost | Best For |
|---|---|---|---|
| **Crawl4AI** | Open-source library (Python) | Free (Apache 2.0) | Full control, RAG/AI pipelines, self-hosted only |
| **Crawlee** | Open-source library (JS/Python) | Free (MIT) | Complex crawlers with queue management; deploys to Apify |
| **Firecrawl** | Managed API + self-hosted | Cloud from ~$16/mo; self-hosted free | Zero-config LLM-ready output (Markdown/JSON) |

### KRYL-Specific Recommendation

**Start with Crawl4AI** — it's Python-native (matches KRYL's likely stack), free, and designed for LLM pipelines. It outputs clean markdown that can be fed directly to Gemini for analysis.

For simple blog RSS monitoring, also consider **raw RSS parsing** (via `feedparser` in Python) as a zero-cost layer before invoking a scraper.

> [!TIP]
> Stack approach: RSS feeds → Crawl4AI for non-RSS sites → Firecrawl cloud for sites with aggressive anti-bot defenses.

---

## Layer 5: LLM Analysis (Signal Classification + Brief Generation)

### Recommendation: **Gemini 2.5 Flash (Paid Tier)**

Your PRD specifies Gemini as the analysis engine. Here's the current pricing landscape:

### Gemini Model Comparison (Paid Tier, Standard)

| Model | Input (/1M tokens) | Output (/1M tokens) | Context Window | Best For |
|---|---|---|---|---|
| **Gemini 2.5 Flash** ⭐ | $0.30 | $2.50 | 1M tokens | **Primary workhorse** — hybrid reasoning, thinking budgets |
| Gemini 2.5 Flash-Lite | $0.10 | $0.40 | — | Pre-filtering, dedup, cheap classification |
| Gemini 3 Flash Preview | $0.50 | $3.00 | — | Latest intelligence + search grounding |
| Gemini 2.5 Pro | $1.25 | $10.00 | 1M tokens | Complex analysis, coding (overkill for classification) |
| Gemini 3.1 Pro Preview | $2.00 | $12.00 | — | Frontier performance (overkill for MVP) |

### KRYL-Specific Recommendation

**Two-tier LLM approach:**

1. **Gemini 2.5 Flash-Lite** ($0.10/$0.40) — First pass: deduplication, language filtering, relevance scoring. Cheap enough to run on all raw scraped data.
2. **Gemini 2.5 Flash** ($0.30/$2.50) — Second pass: deep signal analysis, hype detection, narrative memory comparison, brief writing.

**Cost estimate:** ~50K input tokens + ~10K output tokens per daily run = **~$0.04/day = ~$1.20/mo** on Flash. Even with generous usage, LLM costs should stay under **$3–8/mo**.

### Cost Optimization Tools

| Feature | Savings | How |
|---|---|---|
| **Batch API** | 50% off | Queue non-urgent analysis |
| **Flex inference** | 50% off | Same as Batch, flexible scheduling |
| **Context caching** | 90% off input | Cache system prompts + category definitions |
| **Free tier** | 100% | Development/testing (rate-limited) |

> [!IMPORTANT]
> Gemini 2.0 Flash is **deprecated** and shuts down June 1, 2026. Make sure to target 2.5 Flash or newer.

---

## Layer 6: Email Delivery

### Recommendation: **Resend**

### Pricing Tiers (verified May 2026)

| Plan | Price | Emails/mo | Daily Limit | Domains |
|---|---|---|---|---|
| **Free** | $0 | 3,000 | 100/day | 1 |
| **Pro** | $20/mo | 50,000 | No limit | 10 |
| **Scale** | $90/mo | 100,000 | No limit | 1,000 |

### KRYL-Specific Recommendation

**Free tier is sufficient for MVP** — 1 daily brief = 30 emails/month, well within 3,000/mo and 100/day limits. Upgrade to Pro ($20/mo) when you add recipients or increase frequency.

**Key features for KRYL:**
- RESTful API + official SDKs (Python, Node)
- Open/click tracking (useful for measuring brief engagement)
- Webhook events for delivery monitoring
- React Email integration for styled HTML briefs
- DKIM, SPF, DMARC authentication out of the box

---

## Layer 7: Rolling Memory Store

### Recommendation: **SQLite (local file)**

### Why SQLite for MVP

| Factor | SQLite | PostgreSQL |
|---|---|---|
| Setup | Zero-config, single file | Server management required |
| Performance (single-user) | Faster (no network hop) | Overkill for 1 user |
| Portability | Copy the `.db` file | Requires `pg_dump`/restore |
| Rolling window queries | ✅ Window functions, CTEs, JSON | ✅ More powerful but unnecessary |
| Development speed | ✅ Inspect/reset by deleting a file | Needs client tools |

### Schema Approach

```
signals         — Stored signal items (topic, source, timestamp, confidence, hash)
memory_window   — Rolling 7-day comparison baseline
run_log         — Daily run metadata and status
categories      — User-configured monitoring categories
```

SQLite supports window functions and JSON1 extension — more than enough for KRYL's delta detection and suppression logic.

> [!TIP]
> Migration path: When/if KRYL goes multi-user, migrate to PostgreSQL or Turso (edge SQLite). The schema translates directly.

---

## Layer 8: Scheduling & Orchestration

### Recommendation: **`node-cron` (if Node.js) or Python `schedule` / `APScheduler`**

For a local MVP running on your machine or a VPS:

| Option | Best For |
|---|---|
| `node-cron` (Node.js) | If KRYL is JS-based; runs inside the process |
| `APScheduler` (Python) | If KRYL is Python-based; persistent job store |
| Windows Task Scheduler | Zero-dependency; triggers a script on schedule |
| `cron` (Linux VPS) | Standard UNIX scheduling for VPS deployment |
| GitHub Actions (scheduled) | Free CI/CD-based scheduling if you want cloud-free |

---

## Estimated Monthly Costs (MVP)

### Conservative Estimate (5 categories, daily run, 1 recipient)

| Layer | Tool | Low | High |
|---|---|---|---|
| X/Twitter | kaitoeasyapi/xquik | $1.25 | $5.00 |
| LinkedIn | Posts Search Scraper | $2.50 | $5.00 |
| Reddit | Reddit API (free) / Apify | $0 | $3.00 |
| Blogs/Web | Crawl4AI (self-hosted) | $0 | $0 |
| LLM (Gemini) | 2.5 Flash-Lite + Flash | $1.20 | $8.00 |
| Memory | SQLite | $0 | $0 |
| Email | Resend (Free tier) | $0 | $0 |
| Scheduling | node-cron / cron | $0 | $0 |
| **TOTAL** | | **$4.95** | **$21.00** |

If you add Resend Pro ($20/mo) for multi-recipient or Firecrawl Cloud ($16/mo) for anti-bot sites, the ceiling moves to **~$57/mo**.

---

## Decision Matrix: Key Tradeoffs

| Decision | Option A | Option B | Recommendation |
|---|---|---|---|
| X scraper | kaitoeasyapi ($0.25/1K) | xquik ($0.15/1K) | Start with kaitoeasyapi (proven); test xquik for savings |
| LLM model | Gemini 2.5 Flash ($0.30/$2.50) | Gemini 3 Flash ($0.50/$3.00) | 2.5 Flash — stable, cheaper, 1M context window |
| Blog scraping | Crawl4AI (free, self-hosted) | Firecrawl (cloud, $16/mo) | Crawl4AI for MVP; upgrade to Firecrawl if anti-bot needed |
| Storage | SQLite (embedded) | PostgreSQL (server) | SQLite — zero overhead, perfect for single-operator |
| Email | Resend Free (3K/mo) | Resend Pro ($20/mo) | Free tier — 30 emails/mo is well within limits |

---

## Open Questions for User

1. **Language preference** — Python or Node.js? This determines Crawl4AI vs Crawlee and APScheduler vs node-cron.
2. **Hosting target** — Running locally on your Windows machine, or deploying to a VPS? Affects scheduling approach.
3. **Reddit priority** — Should Reddit be a Day 1 source, or deferred to Phase 1.1?
4. **Apify account** — Do you already have an Apify account, or need to set one up?
5. **Gemini API key** — Already have a paid tier key, or using free tier for now?
