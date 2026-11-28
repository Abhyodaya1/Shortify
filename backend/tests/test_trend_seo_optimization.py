"""Tests for Stage 1-4 Trend-Aware & Virality-Optimized YouTube SEO."""

import json
from unittest.mock import patch, MagicMock
from backend.app.services.trend_signal_service import TrendSignalService


def test_extract_seed_queries():
    seeds = TrendSignalService.extract_seed_queries(
        video_title="GTA 6 Gameplay Leak | 100% Completion",
        central_idea="Secret Safe Code Trick",
        transcript="You can read the code through the plastic case in GTA 6.",
    )
    assert len(seeds) >= 2
    assert "GTA 6 Gameplay Leak" in seeds[0]
    assert any("Secret Safe Code" in s for s in seeds)


def test_parse_suggest_response_json_and_jsonp():
    raw_json = json.dumps(["gta 6", ["gta 6 trailer 2", "gta 6 release date", "gta 6 gameplay"]])
    parsed = TrendSignalService.parse_suggest_response(raw_json)
    assert parsed == ["gta 6 trailer 2", "gta 6 release date", "gta 6 gameplay"]

    raw_jsonp = 'window.google.ac.h(["gta 6",[["gta 6 leaks",0],["gta 6 map",0]]])'
    parsed_jsonp = TrendSignalService.parse_suggest_response(raw_jsonp)
    assert parsed_jsonp == ["gta 6 leaks", "gta 6 map"]


def test_fetch_youtube_autocomplete_caches_and_handles_offline():
    TrendSignalService.clear_cache()
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.text = json.dumps(["python", ["python generators", "python tips 2026"]])

    with patch("httpx.Client.get", return_value=mock_resp) as m_get:
        first = TrendSignalService.fetch_youtube_autocomplete("python")
        second = TrendSignalService.fetch_youtube_autocomplete("python")
        assert first == ["python generators", "python tips 2026"]
        assert second == first
        assert m_get.call_count == 1  # Served from TTL cache

    TrendSignalService.clear_cache()
    with patch("httpx.Client.get", side_effect=RuntimeError("Offline")):
        offline = TrendSignalService.fetch_youtube_autocomplete("python")
        assert offline == []


def test_build_tiered_tags_respects_500_char_limit_and_strips_fluff():
    from backend.app.services.youtube_intelligence_service import YouTubeIntelligenceService

    tags = YouTubeIntelligenceService.build_tiered_tags(
        primary_entity="GTA 6",
        base_tags=["ViralShorts", "Trending", "Explore", "GTA 6 Gameplay", "Open World"],
        entities=["Lucia", "Jason", "Vice City"],
        trending_queries=["gta 6 trailer 2", "gta 6 release date 2026", "gta 6 map leaks"],
    )
    assert len(tags) <= 15
    assert sum(len(t) for t in tags) <= 500
    low_tags = {t.lower() for t in tags}
    assert "viralshorts" not in low_tags
    assert "trending" not in low_tags
    assert "explore" not in low_tags
    assert "gta 6 trailer 2" in low_tags
    assert "gta 6 release date 2026" in low_tags


def test_audit_seo_package_query_test_and_score():
    from backend.app.services.youtube_intelligence_service import YouTubeIntelligenceService

    audit = YouTubeIntelligenceService.audit_seo_package(
        title="GTA 6 Secret Safe Code Trick",
        description=(
            "GTA 6 secret safe code trick lets you read the lock in seconds.\n"
            "Here is how players are beating the mission without alerting guards.\n\n"
            "Did you spot this detail? #Shorts #GTA6"
        ),
        tags=["gta 6 secret safe", "gta 6 mission trick", "GTA 6", "Shorts", "YouTubeShorts"],
        trending_queries=["gta 6 secret safe", "gta 6 gameplay"],
    )
    assert audit["query_test_passed"] is True
    assert audit["seo_score"] >= 70
    assert "gta 6 secret safe" in audit["trending_matches"]
    assert audit["tag_char_count"] <= 500


def test_package_content_injects_virality_and_trends():
    from backend.app.services.timeline_compositor import ContentPackagerService

    with patch(
        "backend.app.services.trend_signal_service.TrendSignalService.get_trending_queries",
        return_value={
            "seed_queries": ["Color Grading"],
            "trending_queries": ["color grading davinci resolve 2026", "never crush shadows"],
            "source": "youtube_autocomplete",
        },
    ):
        pkg = ContentPackagerService.package_content(
            clip_id="test_trend_pkg_01",
            transcript="Never crush your shadows when color grading video or you lose dynamic range.",
            central_idea="Color Grading",
            opening_hook="Never crush your shadows completely",
            video_title="Pro Color Grading Guide",
            virality_score=94.0,
            viral_reasoning="Strong contrarian warning in first 3 seconds",
            hook_formula="Negative Warning",
        )
    assert pkg["trend_source"] == "youtube_autocomplete"
    assert "color grading davinci resolve 2026" in pkg["trending_queries"]
    assert any("color grading davinci resolve 2026" in t.lower() for t in pkg["tags"])
    assert pkg["seo_audit"]["seo_score"] > 0
