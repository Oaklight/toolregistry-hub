"""Tests for MarginaliaSearch."""

from unittest.mock import MagicMock, patch

import pytest

from toolregistry_hub._vendor.httpclient import HTTPError, HttpTimeoutError
from toolregistry_hub.websearch.base import SearchBackendError
from toolregistry_hub.websearch.search_result import SearchResult
from toolregistry_hub.websearch.websearch_marginalia import MarginaliaSearch


def _marginalia_response(results=None):
    if results is None:
        results = [
            {
                "url": "https://example.com",
                "title": "Hello World",
                "description": "Some content",
            }
        ]
    return {"query": "hello", "license": "MIT", "results": results}


class TestMarginaliaInit:
    def test_is_configured(self):
        assert MarginaliaSearch()._is_configured() is True

    def test_build_headers(self):
        h = MarginaliaSearch()._build_headers()
        assert h["Accept"] == "application/json"

    def test_custom_base_url(self):
        s = MarginaliaSearch("https://custom.example.com")
        assert s.base_url == "https://custom.example.com"

    def test_env_base_url(self, monkeypatch):
        monkeypatch.setenv("MARGINALIA_BASE_URL", "https://env.example.com")
        s = MarginaliaSearch()
        assert s.base_url == "https://env.example.com"


class TestMarginaliaParseResults:
    def test_parse_success(self):
        s = MarginaliaSearch()
        raw = _marginalia_response(
            [
                {"url": "https://a.com", "title": "T1", "description": "D1"},
                {"url": "https://b.com", "title": "T2", "description": "D2"},
            ]
        )
        results = s._parse_results(raw)
        assert len(results) == 2
        assert results[0].title == "T1"
        assert results[0].content == "D1"

    def test_parse_empty(self):
        assert MarginaliaSearch()._parse_results({"results": []}) == []

    def test_parse_missing_results_key(self):
        assert MarginaliaSearch()._parse_results({}) == []

    def test_parse_missing_fields(self):
        s = MarginaliaSearch()
        results = s._parse_results({"results": [{"url": "https://x.com"}]})
        assert results[0].title == "No title"
        assert results[0].content == "No content available"


class TestMarginaliaSearch:
    @patch("toolregistry_hub.websearch.websearch_marginalia.Client")
    def test_success(self, mock_client):
        mock_resp = MagicMock()
        mock_resp.json.return_value = _marginalia_response()
        mock_resp.raise_for_status = MagicMock()
        inst = MagicMock()
        inst.__enter__.return_value = inst
        inst.__exit__.return_value = None
        inst.get.return_value = mock_resp
        mock_client.return_value = inst
        results = MarginaliaSearch().search("hello", max_results=5)
        assert len(results) == 1
        assert isinstance(results[0], SearchResult)
        called_url = inst.get.call_args[0][0]
        assert "hello" in called_url
        assert "count=5" in called_url

    @patch("toolregistry_hub.websearch.websearch_marginalia.Client")
    def test_url_encoding(self, mock_client):
        mock_resp = MagicMock()
        mock_resp.json.return_value = _marginalia_response()
        mock_resp.raise_for_status = MagicMock()
        inst = MagicMock()
        inst.__enter__.return_value = inst
        inst.__exit__.return_value = None
        inst.get.return_value = mock_resp
        mock_client.return_value = inst
        MarginaliaSearch().search("json api")
        called_url = inst.get.call_args[0][0]
        assert "json%20api" in called_url

    @patch("toolregistry_hub.websearch.websearch_marginalia.Client")
    def test_empty_query(self, mock_client):
        assert MarginaliaSearch().search("") == []
        assert MarginaliaSearch().search("   ") == []

    @patch("toolregistry_hub.websearch.websearch_marginalia.Client")
    def test_503_error(self, mock_client):
        inst = MagicMock()
        inst.__enter__.return_value = inst
        inst.__exit__.return_value = None
        inst.get.side_effect = HTTPError(
            503,
            "Service Unavailable",
            "https://api.marginalia.nu/public/search/hello?count=5",
        )
        mock_client.return_value = inst
        with pytest.raises(SearchBackendError, match="503"):
            MarginaliaSearch().search("hello")

    @patch("toolregistry_hub.websearch.websearch_marginalia.Client")
    def test_timeout(self, mock_client):
        inst = MagicMock()
        inst.__enter__.return_value = inst
        inst.__exit__.return_value = None
        inst.get.side_effect = HttpTimeoutError("Timeout")
        mock_client.return_value = inst
        with pytest.raises(SearchBackendError, match="timed out"):
            MarginaliaSearch().search("hello")

    @patch("toolregistry_hub.websearch.websearch_marginalia.Client")
    def test_http_error_generic(self, mock_client):
        inst = MagicMock()
        inst.__enter__.return_value = inst
        inst.__exit__.return_value = None
        inst.get.side_effect = HTTPError(
            500, "oops", "https://api.marginalia.nu/public/search/hello?count=5"
        )
        mock_client.return_value = inst
        with pytest.raises(SearchBackendError, match="500"):
            MarginaliaSearch().search("hello")
