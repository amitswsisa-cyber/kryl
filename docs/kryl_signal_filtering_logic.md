# KRYL Signal Filtering Logic — Research Report

> **Research date:** May 1, 2026 | **Purpose:** Define how KRYL filters scraped data into genuine intelligence signals vs. noise

---

## The Core Problem

Your PRD nails it: *"The core problem is not how to summarize content. The real problem is how to detect what changed, suppress repeated hype, and deliver only high-confidence items with clear business meaning."*

This report defines a **5-stage processing pipeline** that transforms raw scraped social media posts into a high-confidence daily intelligence brief. Each stage has a clear job, specific techniques, and cost implications.

```
Raw Scraped Data (thousands of posts)
    │
    ▼
┌─────────────────────────────┐
│  Stage 1: PRE-FILTER        │  ← Cheap, no LLM
│  Language, boilerplate,     │
│  engagement floor, length   │
└─────────────┬───────────────┘
              │  (~60-70% eliminated)
              ▼
┌─────────────────────────────┐
│  Stage 2: DEDUPLICATION     │  ← Embeddings or hashing
│  Near-duplicate detection,  │
│  semantic clustering        │
└─────────────┬───────────────┘
              │  (~30-50% more eliminated)
              ▼
┌─────────────────────────────┐
│  Stage 3: LLM CLASSIFICATION│  ← Two-tier: cheap then deep
│  Signal vs noise, hype      │
│  detection, confidence score│
└─────────────┬───────────────┘
              │  (~70-80% classified as noise)
              ▼
┌─────────────────────────────┐
│  Stage 4: DELTA DETECTION   │  ← Rolling memory comparison
│  What changed vs yesterday? │
│  Net-new, escalation,       │
│  reversal, corroboration    │
└─────────────┬───────────────┘
              │  (~50% of signals suppressed as "already known")
              ▼
┌─────────────────────────────┐
│  Stage 5: BRIEF ASSEMBLY    │  ← Quality floor enforcement
│  Top N items, source        │
│  diversity, final writing   │
└─────────────────────────────┘
              │
              ▼
        Daily Intelligence Brief
        (5-15 high-confidence items)
```

---

## Stage 1: Pre-Filter (Before Any LLM)

**Goal:** Eliminate obviously irrelevant content before spending any money on LLM calls.

### 1.1 Language Detection

Filter to your target languages (English + Hebrew in your case). Use a lightweight library — no LLM needed.

```python
# Python: langdetect or lingua-py
from lingua import Language, LanguageDetectorBuilder

detector = LanguageDetectorBuilder.from_languages(
    Language.ENGLISH, Language.HEBREW
).build()

def is_target_language(text: str) -> bool:
    lang = detector.detect_language_of(text)
    return lang in (Language.ENGLISH, Language.HEBREW)
```

**Cost:** $0 | **Elimination rate:** 5-15% of scraped content

### 1.2 Engagement Floor

Set per-platform minimum engagement thresholds to filter out low-signal noise. These are starting points — tune over time:

| Platform | Minimum Threshold | Rationale |
|---|---|---|
| X/Twitter | ≥3 likes OR ≥1 retweet OR ≥1 reply | Filters zero-engagement bots and self-promotion |
| LinkedIn | ≥5 reactions OR ≥2 comments | LinkedIn inflates likes; comments are higher signal |
| Reddit | ≥5 upvotes (net) | Reddit's voting system is a built-in relevance filter |
| Blogs | No engagement filter | All blog posts pass; quality assessed later by LLM |

> [!TIP]
> Track these thresholds in your config. Start generous and tighten as you see what slips through.

### 1.3 Content Length Filter

Extremely short posts (under ~30 characters) are usually reactions, not signals. Extremely long posts may be spam or copypasta.

```python
MIN_CONTENT_LENGTH = 30   # chars
MAX_CONTENT_LENGTH = 5000 # chars — truncate, don't drop

def passes_length_filter(text: str) -> bool:
    return len(text.strip()) >= MIN_CONTENT_LENGTH
```

### 1.4 Boilerplate & Template Stripping

Social media is full of template posts ("🚀 Day 47 of my startup journey..."). Strip common boilerplate patterns:

- Remove URL-only posts
- Strip "RT:" prefixed tweets (raw retweets without commentary)
- Remove posts that are 100% hashtags or mentions
- Strip LinkedIn "I'm happy to announce..." templates (configurable)

**Total Stage 1 elimination: ~60-70% of raw scraped data**

---

## Stage 2: Semantic Deduplication

**Goal:** Collapse near-duplicate posts into clusters and keep only the best representative from each.

### Why This Matters for KRYL

Social media conversations are massively repetitive. The same announcement gets re-posted, quote-tweeted, commented on, and paraphrased hundreds of times. Without dedup, your LLM will waste tokens analyzing 50 versions of the same news.

### 2.1 Two-Tier Dedup Strategy

#### Tier A: Content Fingerprinting (Fast, Cheap)

Use **MinHash** signatures to detect near-exact duplicates (copy-paste, minor edits).

```python
from datasketch import MinHash, MinHashLSH

def create_minhash(text: str, num_perm=128) -> MinHash:
    m = MinHash(num_perm=num_perm)
    # Create 3-word shingles
    words = text.lower().split()
    for i in range(len(words) - 2):
        shingle = ' '.join(words[i:i+3])
        m.update(shingle.encode('utf8'))
    return m

# LSH index for fast lookup
lsh = MinHashLSH(threshold=0.7, num_perm=128)

# For each new post:
# 1. Create MinHash
# 2. Query LSH for existing near-duplicates
# 3. If match found → mark as duplicate
# 4. If no match → insert into LSH index
```

**Threshold guide:**
- `> 0.9` = Near-exact copy (same content, minor formatting)
- `0.7 - 0.9` = Paraphrase or rewrite of same news
- `< 0.7` = Different enough to treat as separate

#### Tier B: Semantic Clustering (Deeper, for thematic grouping)

After removing exact duplicates, use **embedding-based clustering** to group posts that discuss the *same topic* even with completely different wording.

**Option 1: Gemini Embedding** (your stack already uses Gemini)
- `gemini-embedding-001`: $0.15/1M tokens
- For ~1,000 posts/day × ~100 tokens each = 100K tokens = **$0.015/day**

**Option 2: Local Sentence Transformers** (zero API cost)
- `all-MiniLM-L6-v2`: Free, runs locally, 384-dim embeddings
- Fast enough for MVP volumes

```python
# Cluster approach:
# 1. Embed all surviving posts
# 2. Compute pairwise cosine similarity
# 3. Group posts with similarity > 0.85 into clusters
# 4. From each cluster, keep the "representative" post

def select_representative(cluster: list[Post]) -> Post:
    """Pick the best post from a cluster of similar posts."""
    # Scoring: engagement + source authority + recency
    return max(cluster, key=lambda p: (
        p.engagement_score * 0.4 +
        p.source_authority * 0.4 +
        p.recency_score * 0.2
    ))
```

### 2.2 Source Authority Scoring

Not all sources are equal. To determine who is a "known industry voice" *without* relying on LLM memory (which can hallucinate or be outdated), KRYL uses a deterministic approach combining a user-defined whitelist and platform metadata:

1. **User Whitelist (`sources_config.json`)**: You define specific handles, URLs, or domains that you trust for each category.
2. **Platform Metadata**: KRYL checks metrics like follower counts, verified status, or subreddit karma scraped alongside the post.

| Tier | Authority Score | Definition / Examples |
|---|---|---|
| **Tier 1** (Primary) | 1.0 | Explicitly whitelisted official accounts, or handles with >100K followers/verified status |
| **Tier 2** (Expert) | 0.7 | Explicitly whitelisted industry voices, or accounts with >10K followers and high engagement history |
| **Tier 3** (Community) | 0.4 | Regular Reddit/X users with relevant engagement history |
| **Tier 4** (Unknown) | 0.2 | New accounts, no engagement history, anonymous |

> [!IMPORTANT]
> Authority scoring is for ranking within clusters, not for hard filtering. A Tier 4 account can still surface a genuine signal — it just won't be the cluster representative unless no better source exists.

**Total Stage 2 elimination: ~30-50% of remaining content**

---

## Stage 3: LLM Signal Classification

**Goal:** Use Gemini to classify each surviving post as Signal, Noise, or Hype Trap — with a structured confidence score.

### 3.1 Two-Tier LLM Approach

This is the most important architectural decision for cost control:

```
Surviving posts (~100-300/day after stages 1-2)
    │
    ▼
┌─────────────────────────────────┐
│  PASS 1: Gemini 2.5 Flash-Lite  │  ← $0.10/$0.40 per 1M tokens
│  Quick triage: relevant? Y/N    │  ← Structured JSON, batch mode
│  Category match? Y/N            │
└─────────────┬───────────────────┘
              │  (~30-50 posts survive)
              ▼
┌─────────────────────────────────┐
│  PASS 2: Gemini 2.5 Flash       │  ← $0.30/$2.50 per 1M tokens
│  Deep analysis: signal type,    │  ← With rolling memory context
│  confidence, hype detection,    │
│  change explanation, action     │
└─────────────────────────────────┘
```

### 3.2 Pass 1 Prompt: Quick Triage (Flash-Lite)

```
You are a content relevance classifier for an intelligence monitoring system.

CATEGORIES BEING MONITORED:
{categories_json}

For each post, return ONLY this JSON:
{
  "relevant": true/false,
  "matched_category": "category_name" or null,
  "language_quality": "high" | "medium" | "low",
  "content_type": "announcement" | "opinion" | "discussion" | "promotion" | "meme" | "question"
}

Rules:
- "relevant" = true ONLY if the post contains substantive information about a monitored category
- Promotional content, self-promotion, and generic motivational posts → relevant: false
- Memes, jokes, and low-effort reactions → relevant: false
- Questions asking for help (not about industry changes) → relevant: false

POST:
{post_text}

SOURCE: {platform} | ENGAGEMENT: {engagement_metrics}
```

### 3.3 Pass 2 Prompt: Deep Signal Analysis (Flash)

This is KRYL's secret sauce. The prompt must accomplish several things at once:

```
You are an intelligence analyst producing a daily executive brief. Your job is to
identify what GENUINELY CHANGED in the last 24 hours — not what is merely popular.

MONITORED CATEGORIES:
{categories_json}

ROLLING MEMORY (what was already reported in the last 7 days):
{memory_summaries_json}

PLATFORM: {platform}
SOURCE AUTHORITY: {authority_tier}
ENGAGEMENT: {engagement_metrics}

POST CONTENT:
{post_text}

Analyze this post and return STRICTLY this JSON:

{
  "signal_type": "net_new" | "escalation" | "reversal" | "corroboration" | "noise" | "hype_trap",
  "confidence": 0.0-1.0,
  "category": "matched_category_name",
  "change_description": "One sentence: what specifically changed?",
  "why_it_matters": "One sentence: why should the reader care?",
  "action_angle": "One sentence: what could/should the reader do about this?",
  "hype_score": 0.0-1.0,
  "hype_indicators": ["list", "of", "detected", "hype", "patterns"],
  "source_links": ["url1", "url2"],
  "suppress_reason": null | "already_reported" | "low_confidence" | "pure_hype" | "no_change"
}

SIGNAL TYPE DEFINITIONS:
- "net_new": Information that has NOT appeared in any form in the rolling memory
- "escalation": A known topic that has meaningfully intensified or expanded in scope
- "reversal": A known position, policy, or trend that has reversed direction
- "corroboration": A claim from the rolling memory that now has additional independent verification
- "noise": Content that is repetitive, low-novelty, or contains no actionable information
- "hype_trap": Content that APPEARS significant but is actually recycled hype, engagement bait, or echo-chamber amplification

HYPE DETECTION RULES:
- Platform-specific hype patterns differ:
  • X/Twitter: Thread-bait openers ("You won't believe..."), ratio farming, engagement bait
  • LinkedIn: "I'm humbled to announce", generic leadership platitudes, humblebrag patterns
  • Reddit: Karma farming patterns, repeated ask-reddit style questions
  • Blogs: SEO-stuffed headlines with thin content, listicle rehashes
- Hype score > 0.7 → classify as hype_trap regardless of other signals
- If 3+ posts in the same cluster use identical buzzwords → boost hype_score by 0.2

CONFIDENCE SCORING RULES:
- Start at 0.5 (neutral)
- +0.2 if from Tier 1 source
- +0.1 if from Tier 2 source
- +0.1 if corroborated across 2+ platforms
- +0.1 if engagement significantly above baseline for this source
- -0.2 if single anonymous source with no corroboration
- -0.1 if uses sensationalist language patterns
- -0.2 if contradicts established facts without evidence
- Minimum 0.6 confidence required to appear in the brief
```

### 3.4 Hype Detection Matrix

The hype score is a first-class feature, not an afterthought. Here's the scoring matrix:

| Hype Indicator | Score Impact | Platform |
|---|---|---|
| Engagement-bait opener ("You won't believe...") | +0.3 | X, LinkedIn |
| Generic buzzword density > 40% of content | +0.2 | All |
| "I'm humbled/excited to announce" template | +0.2 | LinkedIn |
| Thread-bait with no substance in follow-ups | +0.3 | X |
| Identical talking points across 3+ posts | +0.2 | All |
| Recycled from >7 days ago with no new info | +0.3 | All |
| Promotional CTA embedded in "insight" post | +0.2 | LinkedIn, Blogs |
| Sensationalist claim with no source link | +0.3 | All |
| "Hot take" pattern (contrarian for engagement) | +0.1 | X, LinkedIn |
| Repost/reshare without adding commentary | +0.2 | All |

**Score interpretation:**
- `0.0 - 0.3`: Likely genuine signal
- `0.3 - 0.5`: Proceed with caution
- `0.5 - 0.7`: Likely hype, include only if corroborated
- `0.7 - 1.0`: **Hype trap** — suppress from Signals, optionally include in "Hype Traps" section of brief

---

## Stage 4: Delta Detection (Narrative Memory)

**Goal:** Compare today's signals against a rolling 7-day memory to surface only what is *genuinely new or changed*.

This is what separates KRYL from a generic AI summarizer. The academic research (Lange et al., "Narrative Shift Detection") validates this approach: use a rolling memory model to detect changes, then use the LLM only on the *filtered change candidates*.

### 4.1 Rolling Memory Schema (SQLite)

```sql
CREATE TABLE memory_items (
    id INTEGER PRIMARY KEY,
    topic_hash TEXT NOT NULL,          -- MinHash of the topic cluster
    topic_summary TEXT NOT NULL,       -- LLM-generated 1-sentence summary
    category TEXT NOT NULL,
    first_seen_date DATE NOT NULL,
    last_seen_date DATE NOT NULL,
    occurrence_count INTEGER DEFAULT 1,
    peak_engagement INTEGER DEFAULT 0,
    platforms_seen TEXT DEFAULT '[]',   -- JSON array: ["x", "linkedin", "reddit"]
    source_links TEXT DEFAULT '[]',    -- JSON array of URLs
    confidence_avg REAL DEFAULT 0.5,
    status TEXT DEFAULT 'active',      -- active | suppressed | escalated
    embedding BLOB,                     -- Vector embedding for similarity search
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE daily_signals (
    id INTEGER PRIMARY KEY,
    run_date DATE NOT NULL,
    memory_item_id INTEGER REFERENCES memory_items(id),
    signal_type TEXT NOT NULL,         -- net_new | escalation | reversal | corroboration
    change_description TEXT,
    confidence REAL,
    included_in_brief BOOLEAN DEFAULT FALSE,
    raw_post_data TEXT                 -- JSON of the original post
);

CREATE INDEX idx_memory_topic ON memory_items(topic_hash);
CREATE INDEX idx_memory_date ON memory_items(last_seen_date);
CREATE INDEX idx_memory_category ON memory_items(category);
```

### 4.2 Delta Detection Algorithm

```python
def detect_delta(new_signal: Signal, memory: list[MemoryItem]) -> DeltaResult:
    """
    Compare a new signal against rolling memory to determine change type.
    """
    # 1. Find most similar memory item by embedding similarity
    best_match = find_most_similar(new_signal.embedding, memory)
    similarity = cosine_similarity(new_signal.embedding, best_match.embedding)

    # 2. Classify the delta type
    if similarity < 0.5:
        # Nothing similar in memory → genuinely new
        return DeltaResult(type="net_new", confidence_boost=0.1)

    elif similarity >= 0.5 and similarity < 0.85:
        # Related but different — check if escalation or reversal
        sentiment_shift = compare_sentiment(new_signal, best_match)

        if sentiment_shift > 0.3:
            return DeltaResult(type="escalation", related_to=best_match.id)
        elif sentiment_shift < -0.3:
            return DeltaResult(type="reversal", related_to=best_match.id)
        else:
            # Same topic, similar sentiment, no meaningful change
            return DeltaResult(type="suppressed", reason="already_reported")

    elif similarity >= 0.85:
        # Very similar to existing memory — check for corroboration
        if new_signal.platform not in best_match.platforms_seen:
            # Same story appearing on a new platform = corroboration
            return DeltaResult(type="corroboration", related_to=best_match.id)
        else:
            # Same story, same platform = suppress
            return DeltaResult(type="suppressed", reason="duplicate_signal")
```

### 4.3 Topic Velocity & Persistence

Borrowed from the research on hype vs. signal detection — track how topics *behave over time*:

| Metric | What It Measures | Signal Interpretation |
|---|---|---|
| **Velocity** | How fast is this topic growing in mentions? | High velocity + persistence = real trend |
| **Persistence** | How many consecutive days has this topic appeared? | >3 days = worth tracking; 1 day spike = likely hype |
| **Cross-platform spread** | Is this topic on X AND LinkedIn AND Reddit? | Multi-platform = higher confidence |
| **Engagement depth** | Are people commenting (deep) or just liking (shallow)? | Deep engagement = genuine interest |
| **Source diversity** | Is this being discussed by many independent sources or amplified by a few? | Diverse sources = real; centralized = hype |

```python
def calculate_topic_velocity(memory_item: MemoryItem) -> float:
    """Higher velocity = faster growth in mentions."""
    days_active = (today - memory_item.first_seen_date).days or 1
    return memory_item.occurrence_count / days_active

def calculate_persistence_score(memory_item: MemoryItem) -> float:
    """Higher score = topic has lasted multiple days."""
    days_active = (today - memory_item.first_seen_date).days
    if days_active >= 5: return 1.0  # Strong persistence
    if days_active >= 3: return 0.7
    if days_active >= 2: return 0.4
    return 0.1  # Single-day spike — likely hype

def calculate_cross_platform_score(memory_item: MemoryItem) -> float:
    """Higher score = topic verified across platforms."""
    platforms = json.loads(memory_item.platforms_seen)
    return min(len(platforms) / 3.0, 1.0)  # Max out at 3 platforms
```

---

## Stage 5: Quality Floor & Brief Assembly

**Goal:** Enforce a strict quality floor. Better to send a 3-item brief than a 15-item brief padded with weak signals.

### 5.1 Quality Floor Rules

```python
QUALITY_RULES = {
    "min_confidence": 0.6,           # Below this → never include
    "min_source_authority": 0.2,     # Tier 4 minimum
    "max_items_per_category": 5,     # Prevent one category dominating
    "max_total_items": 15,           # Hard cap on brief length
    "min_total_items": 0,            # It's OK to send an empty brief (with a "quiet day" note)
    "require_source_link": True,     # Every item must have ≥1 clickable source
    "suppress_single_source": True,  # Single unverified source → downgrade to "Watch" section
}
```

### 5.2 Brief Structure

Based on the competitor research (TLDR AI format, 5-minute digest):

```markdown
# KRYL Daily Brief — {date}
## {category_name}

### 🟢 Signals (high confidence, verified)
For each signal:
- **Hook**: One-line attention grabber
- **What changed**: Specific change vs. recent baseline
- **Why it matters**: Business relevance
- **Action angle**: What the reader can do
- **Sources**: [Link 1], [Link 2]
- **Confidence**: ██████░░░░ 65%

### 🟡 Watch List (emerging, not yet confirmed)
- Items with 0.5-0.6 confidence or single-source

### 🔴 Hype Traps (popular but misleading)
- Items classified as hype_trap with explanation of WHY it's hype
```

### 5.3 Source Diversity Enforcement

Don't let the brief become a recap of one platform's echo chamber:

```python
def enforce_source_diversity(signals: list[Signal], max_per_platform=0.6) -> list[Signal]:
    """No single platform should represent >60% of brief items."""
    platform_counts = Counter(s.platform for s in signals)
    total = len(signals)

    for platform, count in platform_counts.items():
        if count / total > max_per_platform:
            # Trim excess from this platform, keeping highest confidence
            platform_signals = sorted(
                [s for s in signals if s.platform == platform],
                key=lambda s: s.confidence,
                reverse=True
            )
            keep_count = int(total * max_per_platform)
            signals = [s for s in signals if s.platform != platform] + platform_signals[:keep_count]

    return signals
```

---

## Implementation Roadmap

| Stage | Complexity | Est. Dev Time | Dependencies |
|---|---|---|---|
| Stage 1: Pre-Filter | Low | 1-2 days | `lingua-py`, regex patterns |
| Stage 2: Dedup (MinHash) | Medium | 2-3 days | `datasketch` library |
| Stage 2: Dedup (Embeddings) | Medium | 2-3 days | Gemini Embedding API or `sentence-transformers` |
| Stage 3: LLM Classification | Medium-High | 3-5 days | Gemini API, prompt iteration |
| Stage 4: Delta Detection | High | 3-5 days | SQLite schema, embedding comparison |
| Stage 5: Brief Assembly | Medium | 2-3 days | HTML email template, Resend API |
| **Total** | | **13-21 days** | |

### Suggested Build Order

1. **Stage 3 first** — Get the LLM prompts right. This is the core value. Use hardcoded test data.
2. **Stage 1 second** — Easy wins: language, length, engagement filters.
3. **Stage 5 third** — Build the brief template so you can see outputs.
4. **Stage 4 fourth** — Rolling memory is the differentiator, but needs Stage 3 working first.
5. **Stage 2 last** — Dedup is an optimization. The LLM can handle some duplicates initially.

---

## Key Insights from the Research

### From the Academic Paper (Narrative Shift Detection, Lange et al.)

The most directly relevant finding:

> **Use a cheap statistical model (topic model / fingerprinting) to detect *where* changes happened, then use the LLM only on the filtered change candidates.** The LLM is excellent at *explaining* a change that exists (83.78% accuracy) but poor at *deciding* whether a change happened (57.35% accuracy — worse than a coin flip for content-vs-narrative shifts).

**KRYL implication:** Don't ask the LLM "is this a signal?" in isolation. First use Stage 2 (clustering) and Stage 4 (memory comparison) to identify *candidate changes*, then ask the LLM to *explain and classify* those candidates. This is cheaper AND more accurate.

### From Community Practice (Reddit Market Intelligence Agent)

Key pattern from the Substack case study:

> "The system sorts everything into categories, gives a 1-2 sentence summary, and *tells you what to do with it*. For frustrations, the AI suggests how to address it."

**KRYL implication:** The `action_angle` field in the signal output is critical for user engagement. A brief that only says "X happened" is less valuable than one that says "X happened, and you should Y."

### From the Signal-vs-Noise Framework

The most actionable heuristic from the research:

| Feature | Hype (Noise) | Genuine Change (Signal) |
|---|---|---|
| **Duration** | Short-lived spike | Sustained growth or evolution |
| **Engagement** | Shallow (likes only) | Deep (saves, replies, comments) |
| **Origin** | Centralized amplification | Emergent, decentralized, multi-source |
| **Language** | Static, repetitive buzzwords | Evolving, context-rich, new terminology |
| **Business correlation** | Zero downstream impact | Correlated with real-world actions |

---

## Final Decisions & Constraints

Based on our review, the following parameters are locked in for the MVP:

1. **Categories**: We will start with **3-5 categories** to balance signal diversity with scraping costs.
2. **Hype Traps**: The "Hype Traps" section **will be included** in the brief so you know what to ignore.
3. **Deduplication**: We will start aggressively with a **0.85 cosine similarity threshold** and tune from there.
4. **Confidence Display**: Confidence will be shown visually as a **colored progress bar** (e.g., ██████░░░░) rather than a raw percentage to build trust without undermining authority.
5. **Empty Brief Policy**: There must **always be something new**. If nothing passes the strict quality floor, KRYL will dynamically lower the threshold slightly to find the highest-velocity emerging topic or the most relevant "Watch List" item to report on.
6. **Execution Frequency**: The system will run on a **48-hour (every two days) cycle**. This provides a longer window to accumulate genuine signals, naturally filters out 24-hour flash-in-the-pan noise, and reduces API costs.
