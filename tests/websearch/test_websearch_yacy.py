"""Tests for YacySearch."""

import base64
from unittest.mock import MagicMock, patch

import pytest

from toolregistry_hub._vendor.httpclient import HTTPError, HttpTimeoutError
from toolregistry_hub.websearch.base import SearchBackendError
from toolregistry_hub.websearch.search_result import SearchResult
from toolregistry_hub.websearch.websearch_yacy import YacySearch


def _yacy_response(items):
    return {"channels": [{"items": items}]}


def _item(link="https://example.com", title="Title", description="Desc"):
    return {"link": link, "title": title, "description": description}


class TestYacySearchInit:
    def test_default_url(self):
        with patch.dict("os.environ", {}, clear=True):
            s = YacySearch()
            assert s.base_url == "https://yacy.searchlab.eu"

    def test_custom_url(self):
        s = YacySearch("https://custom.example.com/")
        assert s.base_url == "https://custom.example.com"

    def test_env_comma_list(self):
        with patch.dict("os.environ", {"YACY_BASE_URL": "https://a.com,https://b.com"}):
            s = YacySearch()
            assert s.base_url == "https://a.com"

    def test_is_configured(self):
        assert YacySearch()._is_configured() is True

    def test_build_headers_no_auth(self):
        with patch.dict("os.environ", {}, clear=True):
            h = YacySearch()._build_headers()
            assert h["Accept"] == "application/json"
            assert "Authorization" not in h

    def test_build_headers_with_auth(self):
        with patch.dict("os.environ", {"YACY_USER": "user", "YACY_PASS": "pass"}):
            h = YacySearch()._build_headers()
            expected = base64.b64encode(b"user:pass").decode()
            assert h["Authorization"] == f"Basic {expected}"


class TestYacyParseResults:
    def test_parse_success(self):
        s = YacySearch()
        raw = _yacy_response([_item(), _item(link="https://other.com")])
        results = s._parse_results(raw)
        assert len(results) == 2
        assert results[0].url == "https://example.com"
        assert results[0].title == "Title"

    def test_html_strip(self):
        s = YacySearch()
        raw = _yacy_response([_item(description="<b>hello</b> <a href='#'>world</a>")])
        results = s._parse_results(raw)
        assert results[0].content == "hello world"

    def test_parse_empty_channels(self):
        assert YacySearch()._parse_results({"channels": []}) == []

    def test_parse_no_channels_key(self):
        assert YacySearch()._parse_results({}) == []

    def test_parse_non_dict(self):
        assert YacySearch()._parse_results([]) == []
        assert YacySearch()._parse_results(None) == []

    def test_parse_missing_fields(self):
        s = YacySearch()
        raw = _yacy_response([{"link": "https://x.com"}])
        results = s._parse_results(raw)
        assert results[0].title == "No title"
        assert results[0].content == "No content available"


class TestYacySearch:
    @patch("toolregistry_hub.websearch.websearch_yacy.Client")
    def test_success(self, mock_client):
        mock_resp = MagicMock()
        mock_resp.json.return_value = _yacy_response([_item()])
        mock_resp.raise_for_status = MagicMock()
        mock_empty = MagicMock()
        mock_empty.json.return_value = {"channels": [{"items": []}]}
        mock_empty.raise_for_status = MagicMock()
        inst = MagicMock()
        inst.__enter__.return_value = inst
        inst.__exit__.return_value = None
        inst.get.side_effect = [mock_resp, mock_empty]
        mock_client.return_value = inst

        results = YacySearch().search("hello", max_results=5)
        assert len(results) == 1
        assert isinstance(results[0], SearchResult)
        # check params
        call_kwargs = inst.get.call_args_list[0][1]
        assert call_kwargs["params"]["query"] == "hello"
        assert call_kwargs["params"]["startRecord"] == 0

    @patch("toolregistry_hub.websearch.websearch_yacy.Client")
    def test_pagination_offset(self, mock_client):
        # Provide side effect: first call returns 2, second returns 1
        def make_resp(items):
            m = MagicMock()
            m.json.return_value = _yacy_response(items)
            m.raise_for_status = MagicMock()
            return m

        inst = MagicMock()
        inst.__enter__.return_value = inst
        inst.__exit__.return_value = None
        inst.get.side_effect = [
            make_resp([_item(link="https://a.com"), _item(link="https://b.com")]),
            make_resp([_item(link="https://c.com")]),
            make_resp(
                _yacy_response([])["channels"][0]["items"]
                and _yacy_response([])
                or {"channels": [{"items": []}]}
            ),
        ]
        # Simpler: second call returns empty to stop loop, need max_results pagination
        # Actually test offset calculation directly via _search_impl
        mock_client.return_value = inst

        s = YacySearch()
        # Call _search_impl with pageno=2 to verify offset
        m2 = MagicMock()
        m2.json.return_value = _yacy_response([_item(link="https://page2.com")])
        m2.raise_for_status = MagicMock()
        inst2 = MagicMock()
        inst2.__enter__.return_value = inst2
        inst2.__exit__.return_value = None
        inst2.get.return_value = m2
        mock_client.return_value = inst2

        s._search_impl("hello", pageno=2, max_results=5, timeout=10)
        params = inst2.get.call_args[1]["params"]
        assert params["startRecord"] == 5  # (2-1)*5
        assert params["maximumRecords"] == 5
        assert params["contentdom"] == "text"
        assert params["resource"] == "global"

    @patch("toolregistry_hub.websearch.websearch_yacy.Client")
    def test_empty_query(self, mock_client):
        assert YacySearch().search("") == []
        assert YacySearch().search("   ") == []

    @patch("toolregistry_hub.websearch.websearch_yacy.Client")
    def test_empty_response(self, mock_client):
        mock_resp = MagicMock()
        mock_resp.json.return_value = {"channels": [{"items": []}]}
        mock_resp.raise_for_status = MagicMock()
        inst = MagicMock()
        inst.__enter__.return_value = inst
        inst.__exit__.return_value = None
        inst.get.return_value = mock_resp
        mock_client.return_value = inst
        assert YacySearch().search("hello") == []

    @patch("toolregistry_hub.websearch.websearch_yacy.Client")
    def test_timeout(self, mock_client):
        inst = MagicMock()
        inst.__enter__.return_value = inst
        inst.__exit__.return_value = None
        inst.get.side_effect = HttpTimeoutError("Timeout")
        mock_client.return_value = inst
        with pytest.raises(SearchBackendError, match="timed out"):
            YacySearch().search("hello")

    @patch("toolregistry_hub.websearch.websearch_yacy.Client")
    def test_http_error(self, mock_client):
        inst = MagicMock()
        inst.__enter__.return_value = inst
        inst.__exit__.return_value = None
        inst.get.side_effect = HTTPError(
            500, "oops", "https://yacy.searchlab.eu/yacysearch.json"
        )
        mock_client.return_value = inst
        with pytest.raises(SearchBackendError, match="500"):
            YacySearch().search("hello")

    @patch("toolregistry_hub.websearch.websearch_yacy.Client")
    def test_max_results_cap(self, mock_client):
        mock_resp = MagicMock()
        mock_resp.json.return_value = {"channels": [{"items": []}]}
        mock_resp.raise_for_status = MagicMock()
        inst = MagicMock()
        inst.__enter__.return_value = inst
        inst.__exit__.return_value = None
        inst.get.return_value = mock_resp
        mock_client.return_value = inst
        results = YacySearch().search("hello", max_results=100)
        assert results == []

    @patch("toolregistry_hub.websearch.websearch_yacy.Client")
    def test_short_page_does_not_stop_pagination(self, mock_client):
        """A short page that is non-empty must not stop the loop; offset must accumulate."""

        def make_resp(items):
            m = MagicMock()
            m.json.return_value = _yacy_response(items)
            m.raise_for_status = MagicMock()
            return m

        pages = [
            [_item(link="https://a.com"), _item(link="https://b.com")],
            [_item(link="https://c.com")],  # short page; must keep fetching
            [_item(link="https://d.com")],
        ]
        inst = MagicMock()
        inst.__enter__.return_value = inst
        inst.__exit__.return_value = None
        inst.get.side_effect = [make_resp(p) for p in pages]
        mock_client.return_value = inst

        results = YacySearch().search("hello", max_results=4)
        assert [r.url for r in results] == [
            "https://a.com",
            "https://b.com",
            "https://c.com",
            "https://d.com",
        ]
        offsets = [c.kwargs["params"]["startRecord"] for c in inst.get.call_args_list]
        # pages of 2,1,1 -> next offsets 0, 2, 3
        assert offsets == [0, 2, 3]

    @patch("toolregistry_hub.websearch.websearch_yacy.Client")
    def test_empty_page_stops_pagination(self, mock_client):
        """An empty page stops the loop even if max_results not yet reached."""

        def make_resp(items):
            m = MagicMock()
            m.json.return_value = _yacy_response(items)
            m.raise_for_status = MagicMock()
            return m

        inst = MagicMock()
        inst.__enter__.return_value = inst
        inst.__exit__.return_value = None
        inst.get.side_effect = [
            make_resp([_item(link="https://a.com")]),
            make_resp([]),
        ]
        mock_client.return_value = inst

        results = YacySearch().search("hello", max_results=10)
        assert [r.url for r in results] == ["https://a.com"]
        assert inst.get.call_count == 2
