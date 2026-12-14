"""Tests for MwmblSearch."""

from unittest.mock import MagicMock, patch

import pytest

from toolregistry_hub._vendor.httpclient import HTTPError, HttpTimeoutError
from toolregistry_hub.websearch.base import SearchBackendError
from toolregistry_hub.websearch.search_result import SearchResult
from toolregistry_hub.websearch.websearch_mwmbl import MwmblSearch


def _mwmbl_item(url="https://example.com", title_vals=None, extract_vals=None):
    if title_vals is None:
        title_vals = [
            {"value": "Hello ", "is_bold": False},
            {"value": "World", "is_bold": True},
        ]
    if extract_vals is None:
        extract_vals = [{"value": "Some content here", "is_bold": False}]
    return {"url": url, "title": title_vals, "extract": extract_vals}


class TestMwmblSearchInit:
    def test_is_configured(self):
        assert MwmblSearch()._is_configured() is True

    def test_build_headers(self):
        h = MwmblSearch()._build_headers()
        assert h["Accept"] == "application/json"

    def test_custom_base_url(self):
        s = MwmblSearch("https://custom.example.com")
        assert s.search_url == "https://custom.example.com/api/v1/search/"


class TestMwmblParseResults:
    def test_parse_success(self):
        s = MwmblSearch()
        raw = [_mwmbl_item(), _mwmbl_item(url="https://other.com")]
        results = s._parse_results(raw)
        assert len(results) == 2
        assert results[0].title == "Hello World"
        assert results[0].content == "Some content here"
        assert results[0].url == "https://example.com"

    def test_parse_empty(self):
        assert MwmblSearch()._parse_results([]) == []

    def test_parse_non_list(self):
        assert MwmblSearch()._parse_results({}) == []

    def test_parse_missing_fields(self):
        s = MwmblSearch()
        results = s._parse_results([{"url": "https://x.com"}])
        assert results[0].title == "No title"
        assert results[0].content == "No content available"


class TestMwmblSearch:
    @patch("toolregistry_hub.websearch.websearch_mwmbl.Client")
    def test_success(self, mock_client):
        mock_resp = MagicMock()
        mock_resp.json.return_value = [_mwmbl_item()]
        mock_resp.raise_for_status = MagicMock()
        inst = MagicMock()
        inst.__enter__.return_value = inst
        inst.__exit__.return_value = None
        inst.get.return_value = mock_resp
        mock_client.return_value = inst

        results = MwmblSearch().search("hello", max_results=5)
        assert len(results) == 1
        assert isinstance(results[0], SearchResult)
        inst.get.assert_called_once()
        # check param s=query
        assert inst.get.call_args[1]["params"] == {"s": "hello"}

    @patch("toolregistry_hub.websearch.websearch_mwmbl.Client")
    def test_empty_query(self, mock_client):
        assert MwmblSearch().search("") == []
        assert MwmblSearch().search("   ") == []

    @patch("toolregistry_hub.websearch.websearch_mwmbl.Client")
    def test_empty_response(self, mock_client):
        mock_resp = MagicMock()
        mock_resp.json.return_value = []
        mock_resp.raise_for_status = MagicMock()
        inst = MagicMock()
        inst.__enter__.return_value = inst
        inst.__exit__.return_value = None
        inst.get.return_value = mock_resp
        mock_client.return_value = inst
        assert MwmblSearch().search("hello") == []

    @patch("toolregistry_hub.websearch.websearch_mwmbl.Client")
    def test_503_error(self, mock_client):
        inst = MagicMock()
        inst.__enter__.return_value = inst
        inst.__exit__.return_value = None
        inst.get.side_effect = HTTPError(
            503, "Service Unavailable", "https://api.mwmbl.org/api/v1/search/"
        )
        mock_client.return_value = inst
        with pytest.raises(SearchBackendError, match="503"):
            MwmblSearch().search("hello")

    @patch("toolregistry_hub.websearch.websearch_mwmbl.Client")
    def test_timeout(self, mock_client):
        inst = MagicMock()
        inst.__enter__.return_value = inst
        inst.__exit__.return_value = None
        inst.get.side_effect = HttpTimeoutError("Timeout")
        mock_client.return_value = inst
        with pytest.raises(SearchBackendError, match="timed out"):
            MwmblSearch().search("hello")

    @patch("toolregistry_hub.websearch.websearch_mwmbl.Client")
    def test_http_error_generic(self, mock_client):
        inst = MagicMock()
        inst.__enter__.return_value = inst
        inst.__exit__.return_value = None
        inst.get.side_effect = HTTPError(
            500, "oops", "https://api.mwmbl.org/api/v1/search/"
        )
        mock_client.return_value = inst
        with pytest.raises(SearchBackendError, match="500"):
            MwmblSearch().search("hello")
