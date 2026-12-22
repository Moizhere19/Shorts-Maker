# AutoReel AI — master specification

Goal: a private, low-cost, CPU-only media production and publishing system for original text-over-footage short videos, initially 3/day. Build and improve against acceptance criteria rather than repeatedly renaming prototypes. Preserve upstream master and existing production services.

## Feature inventory and acceptance criteria
- Content intelligence: niche/theme research, authorized competitor/trend sources, original quote generation via configurable model (optional offline bank), emotional/theme labels, quality and repetition screening, calendar, performance feedback. Never invent live trend data or claim originality merely from a hash. Every quote and its provenance are recorded.
- Footage: licensed local assets and Pexels API; semantic/mood selection, vertical framing, resolution validation, asset history, bounded cache, source/license ledger. No scraping or downloading unlicensed clips.
- Music: explicitly approved tracks with publishing rights, mood matching, loudness, fades, rotation, optional beat timing. Commercial platform music must not be assumed portable.
- Editing: 10 styles (midnight, luxury, minimal, nostalgia, heartbreak, ambition, serenity, monochrome, neon, deep thoughts); dynamic typography, safe zones, contrast, animations, grading, optional watermark, suitable loop/beat edits. 1080x1920 H.264/AAC, CPU-limited, output durations configurable.
- QA: validate media streams, dimensions, duration, readability bounds, audio levels, corruption, duplicate content and rights; flag subjective aesthetics for human review; reject/retry failures safely.
- Publishing: independent official platform adapters, secure credential storage, platform-specific metadata, approval mode by default, opt-in autopilot, scheduled posts, idempotent upload tracking, reconciliation of ambiguous failures, account-level limits and emergency stop. Do not automate engagement, bypass platform approvals, or upload without authorization.
- Performance: ingest authorized analytics, report actual views/engagement/retention where supported, compare style/theme/length, use controlled experiments rather than promising virality. Missing metrics must be explicit.
- Dashboard: authenticated private responsive web UI for calendar, queue, preview/download, approval/rejection, source ledger, account settings, analytics, service health, pause/resume.
- Infrastructure: persistent SQLite job and asset state, single worker, restart recovery, capped retries, storage limits, private bind, isolated deployment, backups, safe logs, environment-based secrets, no automatic paid API use, preserve n8n and Stylish Collection services.
- Tests: unit tests, synthetic end-to-end render and ffprobe checks, failure/duplicate/restart tests, manual aesthetic review with licensed footage, ARM server smoke test, platform API sandbox/authorized account tests. Never mark unexecuted tests passed.

## Dependency gates
Local generation can run without paid services; automatic stock search needs PEXELS_API_KEY, fresh model generation needs a configured endpoint/model/key or local model, music needs approved files, public uploads/analytics need platform OAuth and applicable approvals. ChatGPT Plus is not an API credit pool. No credentials belong in this public fork. Research, music selection, trends and monetization claims must be validated, not inferred. Default to no publishing.
## Implementation policy
Plan -> implement -> test -> inspect failure modes -> improve -> retest. Prefer small maintainable modules, not unnecessary scope or heavyweight frameworks. Feature status is based on evidence, not version labels. Do not merge to master or deploy onto production without verification. GPL upstream attribution/license must be retained for derivative code.

## Verification update

The integrated renderer, queue and review service now run on ARM64. The first three daily drafts passed technical QA. The 20-reel pilot was a separate experiment. Keep human review required. Highest remaining priorities are continuous phone-level validation, sustainable editorial supply, authenticated platform delivery and measurement. See FEATURE_TRACKER.md.
