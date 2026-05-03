# KRYL Architecture

This document gives a high-level map of the current KRYL system after the Builder AI Radar upgrade. It is meant for developers and AI agents who need to understand the product shape before making changes.

## 1. System Overview

KRYL is a single-user intelligence engine that produces a daily **Builder AI Radar** brief. It monitors social, expert, community, and builder-verification sources to find useful AI tools, features, coding-agent workflows, and hype patterns before they become obvious.

The current product optimizes for:

- Practical AI-builder usefulness
- Expert/source authority
- Novelty versus recent memory
- Engagement velocity
- Cross-source corroboration
- Hype and repetition suppression

The main output is a **Top 10 Builder AI Radar** plus optional appendix sections for extra expert notes, tools/repos, lower-confidence signals, and hype overflow.

## 2. Data Flow

```mermaid
graph TD
    subgraph Collection
        X[X Collector - Apify] --> Raw[Raw Items]
        LI[LinkedIn Collector - Apify] --> Raw
        RD[Reddit Collector] --> Raw
        HN[Hacker News Collector] --> Raw
        GH[GitHub Collector] --> Raw
    end

    subgraph Pipeline
        Raw --> PF[PreFilter]
        PF --> DD[Deduplicator]
        DD --> MEM{Seen in SQLite memory?}
        MEM -->|Yes| Skip[Skip repeated item]
        MEM -->|No| CLS[Gemini Classifier]
        CLS --> AN[Analyzer / Radar Scoring]
        AN --> TOP[Top 10 Radar Items]
        AN --> HYPE[Hype Radar Topics]
        AN --> APP[Appendix Sections]
    end

    subgraph Memory
        MEM -.-> DB[(SQLite Memory)]
        TOP -.-> DB
        HYPE -.-> DB
    end

    subgraph Output
        TOP --> R[Brief Renderer - Jinja2]
        HYPE --> R
        APP --> R
        R --> HTML[latest_brief.html]
        HTML --> EMAIL[Emailer - Resend]
    end
```

## 3. Directory Map

```text
kryl/
  pipeline.py                  # Orchestrates collection, filtering, classification, analysis, render, email
  config.py                    # Pydantic config models, including expert_watchlist and radar source fields
  models.py                    # RawItem, SignalItem, HypeTopic, BriefOutput
  analyzer.py                  # Radar scoring, section assignment, Hype Radar grouping, appendix shaping
  classification.py            # Gemini classifier for relevance, hype, novelty, demo detection, operator actions
  memory.py                    # SQLite rolling memory for raw and brief items
  prefilter.py                 # Language/spam prefilter
  deduplication.py             # Near-duplicate suppression before classification
  hype_detector.py             # Heuristic hype fallback and corroboration counts
  renderer.py                  # Groups SignalItems and renders the HTML brief
  emailer.py                   # Sends the HTML brief
  collectors/
    x_collector.py             # X/Twitter via Apify, including expert-watchlist handle queries
    linkedin_collector.py      # LinkedIn via Apify, including optional expert LinkedIn URLs
    reddit_collector.py        # Reddit community signal collection
    hn_collector.py            # Hacker News builder-verification collection
    github_collector.py        # GitHub repo/search collection for tools and adoption signals
    web_collector.py           # Older optional web/RSS collector; not central to current radar path
  templates/
    brief.html                 # Builder AI Radar email template
```

## 4. Pipeline Stages

1. **Collection**
   - Active configured platforms collect raw source items.
   - X and LinkedIn use Apify actors.
   - Reddit, HN, and GitHub provide community/builder verification.
   - Expert watchlist handles are treated as a core signal layer, not just generic search terms.

2. **PreFilter**
   - Removes obviously weak, spammy, unsupported, or language-mismatched items before expensive analysis.

3. **Deduplication**
   - Suppresses exact/near duplicate source items before classification.

4. **Memory Check**
   - SQLite memory suppresses recently seen items so the brief remains delta-aware.

5. **LLM Classification**
   - Gemini classifies each item for relevance, hype, novelty, concrete-demo evidence, trend status, reader takeaway, and operator action.
   - Fallback heuristics keep the pipeline resilient when Gemini is unavailable.

6. **Radar Analysis**
   - Analyzer combines LLM output with engagement velocity, source quality, expert authority, corroboration, novelty, builder usefulness, and hype penalty.
   - Items are assigned sections, Top 10 placement, Hype Radar placement, or appendix placement.

7. **Rendering and Delivery**
   - Jinja2 renders `latest_brief.html`.
   - Emailer sends the brief unless the pipeline runs in dry-run mode.

## 5. Scoring Model

The implementation target is:

```text
radar_score =
  relevance
  + novelty
  + velocity
  + source_authority
  + corroboration
  + builder_usefulness
  - hype_penalty
  - repetition_penalty
```

In code, these are normalized and weighted in `analyzer.py`.

Key scoring fields:

- `relevance_score`: Fit to configured AI-builder categories.
- `novelty_score`: Whether this is new versus recycled.
- `velocity_score`: Engagement per hour normalized by platform.
- `source_quality`: Baseline platform/source reliability.
- `author_authority`: Expert-watchlist or source-specific authority.
- `corroboration_score`: Topic repetition across items/platforms.
- `operator_value`: Practical usefulness for builders/operators.
- `hype_score`: Sensationalism, weak evidence, or recycled hype.
- `radar_score`: Final ranking score for Top 10 and appendix placement.

Important behavior:

- Expert posts get higher source authority, but they still need relevance and usefulness.
- GitHub/HN increase builder-verification confidence.
- LinkedIn is treated as stronger for adoption/sellable-market signals.
- X is treated as stronger for early demos and workflow discovery.
- Repeated loud topics move toward Hype Radar unless there is new evidence.
- Top 10 selection enforces source balance so GitHub/HN cannot crowd out X and LinkedIn when social signals pass the quality floor.

## 6. Output Sections

The renderer supports these main sections:

- **Top 10 Builder AI Radar**: highest-value daily signals.
- **AI Moves To Steal**: workflows, prompts, automations, coding-agent setups, tool combinations.
- **Capability Watch**: new model/tool/API/repo capabilities.
- **Expert Watchlist Signals**: notable expert-layer posts.
- **Watchlist Signals**: credible early items that are not top-ranked.
- **Hype Radar**: loud topics classified as overhyped, still pulling attention, or turning into signal.

Appendix sections:

- **Expert Watchlist Notes**
- **Tools/Repos To Watch**
- **Extra Signals**
- **Hype Radar Overflow**

Each selected post card shows the raw post excerpt plus a short summary of what changed or what the post is about, so the reader does not need to open every link just to understand the item.

## 7. Config Reference

Important `config.yaml` fields:

- `settings.active_platforms`: Enables collectors such as `x`, `linkedin`, `reddit`, `hn`, and `github`.
- `settings.target_brief_items`: Main brief cap; currently defaults to Top 10.
- `settings.appendix_items_per_section`: Max appendix items per appendix section.
- `settings.rolling_days`: SQLite memory window.
- `settings.min_confidence`: Quality floor before an item can appear.
- `sources.expert_watchlist`: Core expert/source authority layer.
- `sources.x_handles`: Additional X handles to monitor.
- `sources.linkedin_urls`: LinkedIn source URLs, including optional expert URLs.
- `sources.reddit_subreddits`: Reddit communities to monitor.
- `sources.hn_enabled`: Enables HN collection.
- `sources.hackernews_queries`: HN query overrides/additions.
- `sources.github_queries`: GitHub repo search queries.
- `sources.youtube_channels`, `sources.official_docs`, `sources.product_hunt_queries`: Planned/staged source fields.

## 8. How To Extend

### Add an Expert

1. Add an entry to `sources.expert_watchlist` with `name`, optional `x_handle`, optional `linkedin_url`, and `authority`.
2. If the expert has an X handle, the X collector includes them in the expert query.
3. If the expert has a LinkedIn URL and the actor supports profile URLs, the LinkedIn collector can collect recent posts.

### Add a Builder Verification Source

1. Add a collector under `kryl/collectors/`.
2. Return `RawItem` instances with `platform`, `source_type`, engagement breakdown, and a sensible `author_authority`.
3. Register the collector in `pipeline.py`.
4. Add config fields in `config.py` and defaults in `config.yaml`.
5. Add tests for empty-source behavior and ranking impact.

### Add a New Output Section

1. Update `_section_for` or `_shape_radar_sections` in `analyzer.py`.
2. Add a label/order in `renderer.py`.
3. Update `brief.html` only if the section needs new visual fields.
4. Add a focused renderer/analyzer test.

## 9. Current Limits

- The product is still optimized for one primary user.
- X and LinkedIn depend on Apify actor reliability and schema stability.
- GitHub/HN/Reddit are useful verification layers, but not complete trend coverage.
- YouTube, Product Hunt, official docs, and Google Trends are planned/staged rather than fully active.
- Topic clustering is lightweight and token-based today; deeper semantic clustering can be added later if needed.
