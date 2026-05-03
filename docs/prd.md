# PRD.md — kryl

> Phase 1 document covering **what** the product must do and **why** it should exist. This document does **not** define implementation architecture in detail.

## 1. Problem Statement

Professionals who rely on online information are overwhelmed by repetitive commentary, recycled summaries, and platform-specific hype. Existing newsletters and feeds often surface what is loud, not what is actually new, verified, and decision-relevant. *it should what are the most trending out on linkedin? What is the most trending out on X? And to help me to be updated on things, basically be my intelligence agent that help me to understand what's new in every social media platform , and don't get suck  into the thumbnail trap. That's the main thing of the app*.-- this is the the main essence of the. 

kryl is intended to help a single operator receive a daily, highly filtered intelligence brief that identifies meaningful change across multiple categories rather than dumping generic summaries. The product should work across X, LinkedIn, blogs, and niche sites, because useful signals emerge differently on each platform and should not be trapped inside one ecosystem.

The core problem is not “how to summarize content.” The real problem is how to detect what changed, suppress repeated hype, and deliver only high-confidence items with clear business meaning.

## 2. Solution Overview + Key Milestones

kryl is an automated intelligence engine that collects public information from multiple sources, compares today’s findings against a rolling recent baseline, classifies items into signal or noise, and produces a daily email brief.

The product must prioritize **accuracy of signal detection** over volume. If only a few items meet the standard, the brief should stay short rather than fill space with weak content.

The initial product is an internal-use MVP for one primary user, but it should be framed so briefings can later be shared with additional recipients.

### Key product principles

- Multi-category by default, not locked to one niche.
- Cross-source by default, not dependent on one platform.
- Verification-first, with source-backed items only.
- Quality floor enforced, even when the requested maximum item count is higher.
- Hype suppression as a first-class feature, not an afterthought.
- Executive-style briefing in Phase 1; creator-mode content is out of scope for now.

### Key milestones

1. Define configurable categories, source targets, recipient settings, and item limits.
2. Collect daily source material from X, LinkedIn, blogs, and targeted websites.
3. Maintain rolling recent memory so new findings can be compared against prior days.
4. Identify net-new developments, reversals, corroborated updates, and platform-specific hype.
5. Generate and deliver a scannable daily brief with source links.
6. Support optional sharing of the same brief with additional recipients later without changing the core product concept.

## 3. User Stories

### P0 — Must-have

#### User story 1: Daily intelligence brief
As the primary user, I want to receive one concise daily brief so I can understand what materially changed without reading dozens of feeds.

**Acceptance criteria**
- A daily brief is produced on each scheduled run unless the run fails.
- The brief contains only items that passed signal filtering.
- Each signal item includes a short hook, an explanation of what changed, a recommended action angle, and at least one source link.
- The brief can contain fewer items than the configured maximum when quality is low.

#### User story 2: Multi-category monitoring
As the primary user, I want the product to monitor multiple categories at once so I am not forced into a single niche-specific workflow.

**Acceptance criteria**
- The user can define multiple categories in configuration.
- Items in the brief are selected based on relevance to at least one configured category.
- The product does not assume one fixed industry or one fixed niche.

#### User story 3: Signal vs. hype separation
As the primary user, I want the system to explicitly separate meaningful developments from hype so I do not waste time on repetitive noise.

**Acceptance criteria**
- The brief contains a dedicated Signals section.
- The brief may contain a dedicated Hype Trap section when high-confidence hype examples exist.
- Repetitive, low-novelty discussion is not promoted as a signal item.
- Platform-specific hype can be flagged differently across X, LinkedIn, and blogs.

#### User story 4: Delta-aware reporting
As the primary user, I want the system to compare new findings against recent history so the brief reflects what is different today rather than what is merely popular.

**Acceptance criteria**
- The product maintains rolling recent memory for comparison.
- A reported item must be explainable as net-new, meaningfully escalated, reversed, or newly corroborated.
- Items already seen recently without meaningful change are suppressed or downgraded.

#### User story 5: Trustworthy verification
As the primary user, I want every item to be traceable to source material so I can trust the brief and verify claims myself.

**Acceptance criteria**
- Every reported item includes at least one clickable source.
- The system stores enough source context to support later review.
- The product does not output unsupported claims as verified signals.

#### User story 6: Shareable output later
As the primary user, I want the product to remain usable for me now but easy to share with others later so it can evolve into a broader intelligence product.

**Acceptance criteria**
- The output format is suitable for forwarding or sending to more than one recipient later.
- The Phase 1 product remains optimized for one primary operator.
- Future sharing does not require changing the core concept of the brief.

### P1 — Should-have

#### User story 7: Source-level weighting
As the primary user, I want certain source types to be weighted differently so the product can treat a verified blog update differently from an uncorroborated social post.

**Acceptance criteria**
- The product can apply differentiated confidence logic by source type.
- Social content and website content are not treated as automatically equal in confidence.

#### User story 8: Additional recipients
As the primary user, I want the option to send the same brief to other recipients later so I can share the product without rebuilding it.

**Acceptance criteria**
- Recipient configuration can be expanded beyond one address in a future-ready way.
- Adding more recipients is not required for Phase 1 launch.

## 4. Technical Requirements & Constraints

### Functional requirements

- The product must ingest public information from multiple source types, including X, LinkedIn, blogs, and targeted web pages.
- The ingestion layer must remain provider-agnostic so sources can be collected via different services where useful.
- The product must support a rolling comparison window of approximately 7 days.
- The product must generate one HTML email briefing per run.
- The product must support configurable maximum signal count while enforcing a quality floor.
- The product must operate locally or on a simple scheduled host/VPS.

### Data and verification requirements

- The product must keep structured memory of recent topics, sources, timestamps, and confidence-related metadata.
- The product must preserve enough source metadata to support traceability and suppression of repeated items.
- A signal item must be source-backed and explainable in terms of change relative to recent memory.
- When confidence is weak, the product should omit an item rather than force inclusion.

### Source requirements

- The system must be able to use social-media collection services for X and LinkedIn.
- The system must be able to use web crawling/scraping services for blogs, niche websites, and competitor pages.
- The system may optionally use an official X API where it improves structured retrieval, but the product must not depend on that as its sole ingestion path.

### Product constraints

- Phase 1 is a standalone MVP, not a no-code workflow.
- Phase 1 focuses on executive/intelligence-style output only.
- Phase 1 should optimize for signal quality and trust, not maximum breadth or cheapest possible collection.
- The product should remain simple enough for one operator to run and review.

## 5. Success Criteria

Phase 1 is successful when the following outcomes are true:

- The product consistently produces a daily brief from configured sources and categories.
- The brief is materially shorter and more useful than a raw news digest.
- Reported signal items are traceable to source links and can be manually verified.
- Recently repeated topics without meaningful change are suppressed.
- The product can cover multiple categories in one run without collapsing into generic summaries.
- The output helps the user identify both genuine developments and hype traps.
- The product is credible enough that the user would want to forward or share the brief with others.


## 6. Risks & Dependencies

### Key risks

- Source reliability may vary by platform, provider, rate limits, and anti-bot restrictions.
- Social platforms often contain high-volume repetition, which can create false positives unless novelty logic is strict.
- LinkedIn and X may require different confidence heuristics because hype behaves differently across platforms.
- Weak source corroboration may lead to over-reporting unless quality thresholds are conservative.
- Multi-category coverage can drift into vagueness unless topic relevance rules stay tight.

### External dependencies

- Social-data collection provider(s) for X and LinkedIn.
- Web crawling/scraping provider(s) for blogs and sites.
- LLM provider(s) for classification and writing.
- Email delivery provider for sending the final brief.
- Local or hosted scheduled execution environment.

### Dependency assumptions for Phase 1

- Public source access is sufficient for the first MVP.
- Source providers may be swapped over time without redefining the product itself.
- The user is willing to review early outputs and refine quality thresholds during MVP validation.