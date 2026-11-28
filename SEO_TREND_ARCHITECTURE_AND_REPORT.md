# Trend-Aware & Virality-Optimized YouTube SEO — Architecture, Report & Changes

## 1. Executive Summary
Shortify's SEO & Content Packaging pipeline has been upgraded from static transcript-only metadata synthesis to a **live trend-aware, virality-grounded 4-stage SEO engine**:
1. **Stage 1 — Live YouTube Search Autocomplete (`TrendSignalService`):** Fetches real-time YouTube Search autocomplete queries (`suggestqueries.google.com/complete/search?client=firefox&ds=yt`) with zero Google API quota cost, 15-minute TTL caching, and graceful offline fallback.
2. **Stage 2 — Virality & Trend Packager (`ContentPackagerService` + Role 06 Prompts):** Injects live trending queries, current date, hook formula, and virality score/reasoning into Role 06 (`06_content_packager`) so the first 2 lines of the description pass the Query Test and mirror the clip's winning hook.
3. **Stage 3 — 4-Tier 500-Char Tag Builder & Deterministic SEO Audit (`YouTubeIntelligenceService`):** Enforces YouTube's 500-character and 15-tag limits across 4 priority tiers while stripping low-signal generic fluff (`ViralShorts`, `Trending`, `Explore`, `VideoTips`), and computes a 0–100 `seo_audit` score.
4. **Stage 4 — API & UI Integration (`shorts_mvp_api.py` & `ScheduleModal.tsx`):** Wires virality signals from clip discovery into `/clips/{clip_id}/metadata` and surfaces the live `SEO Score`, `Query Test` badge, `500-char Tag Budget Meter`, and 1-click `Live Trends (+click)` chips directly in the scheduling modal.

---

## 2. Exact Architecture

```
Clip Discovery Metadata
  (video_title, transcript, central_idea, opening_hook,
   virality_score, viral_reasoning, hook_formula, key_terms)
        │
        ▼
┌──────────────────────────────────────────────────────────┐
│ Stage 1: TrendSignalService.get_trending_queries()       │
│  1. Extract 1–3 concise seed queries (preserving digits) │
│  2. Check 15-min in-memory TTL cache                     │
│  3. Query YouTube Suggest API (2.5s timeout, 0 quota)    │
│  4. Deduplicate & fall back gracefully if offline        │
└──────────────────────────────────────────────────────────┘
        │  trending_queries[]
        ▼
┌──────────────────────────────────────────────────────────┐
│ Stage 2: ContentPackagerService.package_content()        │
│  • Dynamic content classification (music, gaming, etc.)  │
│  • Inject {{trending_queries}}, {{virality_score}},      │
│    {{viral_reasoning}}, {{hook_formula}}, {{current_date}}│
│  • Role 06 LLM (Groq) OR synthesize_metadata() fallback  │
│    → Line 1: #1 trending query snippet                   │
│    → Line 2: Curiosity loop tied to virality payoff      │
│    → Body: Clip-specific debate question + 3–5 hashtags  │
└──────────────────────────────────────────────────────────┘
        │
        ▼
┌──────────────────────────────────────────────────────────┐
│ Stage 3: YouTubeIntelligenceService                      │
│  • build_tiered_tags() — 15 tags max, <= 500 chars total │
│    Tier 1: Live YouTube Autocomplete trending queries    │
│    Tier 2: Niche base tags & "<Entity> Shorts"           │
│    Tier 3: Extracted transcript/title entities           │
│    Tier 4: Format anchors ("Shorts", "YouTubeShorts")    │
│    (Strips _LOW_SIGNAL_TAGS fluff automatically)         │
│  • audit_seo_package()                                   │
│    → seo_score (0–100), query_test_passed,               │
│      tag_char_count / 500, trending_matches, warnings    │
└──────────────────────────────────────────────────────────┘
        │
        ▼
┌──────────────────────────────────────────────────────────┐
│ Stage 4: API & Frontend UI                               │
│  • POST /api/v1/shorts/clips/{clip_id}/metadata          │
│  • ScheduleModal.tsx:                                    │
│    - Live SEO Score badge + Query Test PASS/REVIEW       │
│    - 500-char / 15-tag budget meter                      │
│    - Clickable "+ trend" chips to append trending tags   │
└──────────────────────────────────────────────────────────┘
```

---

## 3. Staged Changes Log

| Stage | Files Changed | Key Additions / Fixes |
|---|---|---|
| **Stage 1** | `backend/app/services/trend_signal_service.py` (new)<br>`backend/tests/test_trend_seo_optimization.py` (new) | Added `TrendSignalService` (`extract_seed_queries`, `parse_suggest_response`, `fetch_youtube_autocomplete`, `get_trending_queries`) with 15-min TTL cache and digit preservation (`GTA 6`, `2026`). |
| **Stage 2** | `shorts_ai_roles_prompt_pack/06_content_packager/system.md`<br>`shorts_ai_roles_prompt_pack/06_content_packager/user.md`<br>`backend/app/services/timeline_compositor.py` | Upgraded Role 06 prompts with above-the-fold Query Test + 4-tier tag rules; wired `virality_score`, `viral_reasoning`, `hook_formula`, `current_date`, and `trending_queries` into `ContentPackagerService.package_content` (cache key `v4_trend_seo`). |
| **Stage 3** | `backend/app/services/youtube_intelligence_service.py` | Added `build_tiered_tags()` (500-char budget, fluff stripping) and `audit_seo_package()`; upgraded `generate_seo_metadata()` and `synthesize_metadata()` to use live trends and return `seo_audit`. |
| **Stage 4** | `backend/app/api/shorts_mvp_api.py`<br>`frontend/components/ScheduleModal.tsx` | Wired `virality_score`, `viral_reasoning`, `hook_formula`, and `key_terms` into `/clips/{clip_id}/metadata`; added `SEO Score`, `Query Test`, `500-char Tag Meter`, and clickable `Live Trends` pills in `ScheduleModal.tsx`. |

---

## 4. Verification Report
* **Backend Unit & Integration Tests (`pytest`):**
  * `backend/tests/test_trend_seo_optimization.py` (6 tests): seed extraction, JSON/JSONP suggest parsing, TTL caching & offline fallback, 500-char 4-tier tag budget & fluff stripping, Query Test audit scoring, and `ContentPackagerService` trend/virality injection.
  * `backend/tests/test_seo_metadata.py` (7 tests): `/clips/{clip_id}/metadata` endpoint, distinct metadata per clip, scheduling payload sync, caching, repetitive lyric protection, and boilerplate auto-upgrade.
* **Frontend TypeScript Check (`tsc --noEmit`):** Verified clean compilation with `0` errors.
