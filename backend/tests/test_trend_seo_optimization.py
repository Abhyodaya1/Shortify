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
