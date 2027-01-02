"""Boundary tests for the Hub fetch tool backed by ``polyfetch``.

The fetch implementation lives in the released ``polyfetch`` package.  These
tests cover the Hub contract: the ``web-fetch_content`` tool name, signature,
result shape, error types and metadata declarations, plus the delegation to
``polyfetch.Fetch.fetch``.
"""

from __future__ import annotations

import ipaddress
import json
import socket
from typing import get_args
from unittest.mock import MagicMock

import polyfetch
import pytest
from polyfetch import Fetch as PolyfetchFetch
from polyfetch import FetchError, FetchPolicyError, FetchResult
from polyfetch.fetch import _MIN_CONTENT_LENGTH
from toolregistry import ToolTag
from toolregistry.transport.netpolicy import clear_address_cache

from toolregistry_hub.fetch import (
    TIMEOUT_DEFAULT,
    Fetch,
)
from toolregistry_hub.fetch import (
    FetchError as HubFetchError,
)
from toolregistry_hub.fetch import (
    FetchPolicyError as HubFetchPolicyError,
)
from toolregistry_hub.fetch import (
    FetchResult as HubFetchResult,
)
from toolregistry_hub.server.registry import build_registry


@pytest.fixture(autouse=True)
def _deterministic_fetch_dns(monkeypatch):
    """Resolve hostnames in this module to a fixed public address."""
    monkeypatch.delenv("FETCH_ALLOW_PRIVATE_HOSTS", raising=False)
    clear_address_cache()
    real_getaddrinfo = socket.getaddrinfo

    def fake_getaddrinfo(host, port, *args, **kwargs):
        try:
            ipaddress.ip_address(str(host))
        except ValueError:
            return [
                (
                    socket.AF_INET,
                    socket.SOCK_STREAM,
                    6,
                    "",
                    ("93.184.216.34", 0),
                )
            ]
        return real_getaddrinfo(host, port, *args, **kwargs)

    monkeypatch.setattr(
        "polyfetch._vendor.netpolicy.socket.getaddrinfo", fake_getaddrinfo
    )
    yield
    clear_address_cache()


def _fetch_result(content: str) -> FetchResult:
    return {
        "content": content,
        "url": "https://example.com",
        "strategy": "test",
        "quality": "high",
        "content_type": "text/html",
        "cached": False,
        "elapsed_ms": 0,
        "metadata": {},
    }


class FakeResponse:
    """Minimal response double matching the vendored httpclient surface."""

    def __init__(
        self,
        text: str = "",
        *,
        status_code: int = 200,
        headers: dict[str, str] | None = None,
        url: str = "https://example.com",
    ) -> None:
        self.text = text
        self.status_code = status_code
        self.headers = headers or {}
        self.url = url

    def raise_for_status(self) -> None:
        from polyfetch._vendor.httpclient import HTTPError

        if self.status_code >= 400:
            raise HTTPError(self.status_code, self.text, self.url)


def test_fetch_types_are_polyfetch_objects() -> None:
    assert issubclass(Fetch, PolyfetchFetch)
    assert HubFetchError is FetchError is polyfetch.FetchError
    assert HubFetchPolicyError is FetchPolicyError is polyfetch.FetchPolicyError
    assert HubFetchResult is FetchResult is polyfetch.FetchResult
    assert TIMEOUT_DEFAULT == polyfetch.TIMEOUT_DEFAULT == 30.0


def test_fetch_content_delegates_to_polyfetch(monkeypatch) -> None:
    mock_fetch = MagicMock(return_value=_fetch_result("hello"))
    monkeypatch.setattr(PolyfetchFetch, "fetch", mock_fetch)
    fetcher = Fetch()

    result = fetcher.fetch_content(
        "https://example.com",
        timeout=5.0,
        proxy="http://proxy.example:3128",
        strategy="soup",
    )

    assert result == _fetch_result("hello")
    mock_fetch.assert_called_once_with(
        fetcher,
        "https://example.com",
        timeout=5.0,
        proxy="http://proxy.example:3128",
        strategy="soup",
    )


def test_fetch_content_defaults_match_legacy_signature(monkeypatch) -> None:
    mock_fetch = MagicMock(return_value=_fetch_result("hello"))
    monkeypatch.setattr(PolyfetchFetch, "fetch", mock_fetch)
    fetcher = Fetch()

    fetcher.fetch_content("https://example.com")

    mock_fetch.assert_called_once_with(
        fetcher,
        "https://example.com",
        timeout=TIMEOUT_DEFAULT,
        proxy=None,
        strategy="auto",
    )


def test_fetch_content_uses_markdown_format(monkeypatch) -> None:
    response = FakeResponse(
        "<html><body><article><p>"
        + "This is a meaningful article about technology. " * 10
        + "</p></article></body></html>",
        headers={"content-type": "text/html"},
    )
    mock_get = MagicMock(return_value=response)
    monkeypatch.setattr("polyfetch.fetch._http_get", mock_get)

    result = Fetch(cache_ttl=0).fetch_content("https://example.com")

    assert len(result["content"]) > _MIN_CONTENT_LENGTH
    assert result["strategy"] in {"readability", "soup", "local_fallback"}
    assert result["content_type"] == "text/html"


def test_fetch_content_raises_fetch_error_on_unrecoverable_failure(
    monkeypatch,
) -> None:
    monkeypatch.setattr(
        "polyfetch.fetch._extract",
        MagicMock(side_effect=FetchError("unable to fetch")),
    )

    with pytest.raises(FetchError):
        Fetch().fetch_content("https://example.com")


def test_fetch_content_wraps_unexpected_exceptions_as_fetch_error(
    monkeypatch,
) -> None:
    monkeypatch.setattr(
        "polyfetch.fetch._extract",
        MagicMock(side_effect=RuntimeError("boom")),
    )

    with pytest.raises(FetchError, match="boom"):
        Fetch().fetch_content("https://example.com")


class TestFetchOutboundPolicy:
    """``fetch_content`` refuses non-public destinations before any I/O."""

    @pytest.mark.parametrize(
        "url",
        [
            "http://127.0.0.1/",
            "http://10.0.0.5/",
            "http://169.254.169.254/latest/meta-data/",
            "http://[::1]/",
        ],
    )
    def test_blocked_target_makes_no_request(self, monkeypatch, url) -> None:
        mock_post = MagicMock()
        mock_get = MagicMock()
        monkeypatch.setattr("polyfetch.fetch._http_post", mock_post)
        monkeypatch.setattr("polyfetch.fetch._http_get", mock_get)

        with pytest.raises(FetchPolicyError):
            Fetch().fetch_content(url)
        assert not mock_get.called
        assert not mock_post.called

    def test_private_proxy_is_refused_before_io(self, monkeypatch) -> None:
        mock_get = MagicMock()
        monkeypatch.setattr("polyfetch.fetch._http_get", mock_get)

        with pytest.raises(FetchPolicyError):
            Fetch().fetch_content("https://example.com/", proxy="http://127.0.0.1:3128")
        assert not mock_get.called

    def test_blocked_url_is_not_served_from_cache(self) -> None:
        fetcher = Fetch()
        fetcher._cache.put(
            "auto:markdown:http://127.0.0.1/",
            _fetch_result("cached"),
        )
        with pytest.raises(FetchPolicyError):
            fetcher.fetch_content("http://127.0.0.1/")

    def test_opt_in_still_refuses_non_http_scheme(self) -> None:
        with pytest.raises(FetchPolicyError):
            Fetch(allow_private_hosts=True).fetch_content("file:///etc/passwd")

    def test_opt_in_allows_private_target(self, monkeypatch) -> None:
        response = FakeResponse("local body", headers={"content-type": "text/plain"})
        mock_get = MagicMock(return_value=response)
        monkeypatch.setattr("polyfetch.fetch._http_get", mock_get)

        result = Fetch(allow_private_hosts=True).fetch_content(
            "http://127.0.0.1:8000/page"
        )

        assert result["content"] == "local body"
        assert mock_get.called

    def test_env_var_enables_private_hosts(self, monkeypatch) -> None:
        monkeypatch.setenv("FETCH_ALLOW_PRIVATE_HOSTS", "true")
        assert Fetch()._allow_private_hosts is True

    def test_unrecognised_env_var_stays_closed(self, monkeypatch) -> None:
        monkeypatch.setenv("FETCH_ALLOW_PRIVATE_HOSTS", "maybe")
        assert Fetch()._allow_private_hosts is False

    def test_explicit_false_overrides_env(self, monkeypatch) -> None:
        monkeypatch.setenv("FETCH_ALLOW_PRIVATE_HOSTS", "true")
        assert Fetch(allow_private_hosts=False)._allow_private_hosts is False


class TestFetchCache:
    """URL caching remains enabled with the legacy default settings."""

    def test_cache_enabled_by_default(self) -> None:
        assert Fetch()._cache is not None

    def test_cache_disabled_with_zero_ttl(self) -> None:
        assert Fetch(cache_ttl=0)._cache is None

    def test_second_call_uses_cache(self, monkeypatch) -> None:
        mock_extract = MagicMock(
            side_effect=[_fetch_result("first"), _fetch_result("second")]
        )
        monkeypatch.setattr("polyfetch.fetch._extract", mock_extract)
        fetcher = Fetch()

        first = fetcher.fetch_content("https://example.com")
        second = fetcher.fetch_content("https://example.com")

        assert first["cached"] is False
        assert second["cached"] is True
        assert second["content"] == "first"
        assert mock_extract.call_count == 1

    def test_fetch_error_not_cached(self, monkeypatch) -> None:
        mock_extract = MagicMock(
            side_effect=[FetchError("fail"), _fetch_result("success")]
        )
        monkeypatch.setattr("polyfetch.fetch._extract", mock_extract)
        fetcher = Fetch()

        with pytest.raises(FetchError):
            fetcher.fetch_content("https://fail.com")
        result = fetcher.fetch_content("https://fail.com")
        assert result["content"] == "success"


class TestFetchConfiguration:
    """Constructor options keep their legacy behavior and validation."""

    def test_jina_keys_are_parsed(self) -> None:
        fetcher = Fetch(api_keys="key1,key2,key3")
        assert fetcher.api_key_parser is not None
        assert len(fetcher.api_key_parser.api_keys) == 3

    def test_without_keys_parser_is_none(self, monkeypatch) -> None:
        monkeypatch.delenv("JINA_API_KEY", raising=False)
        assert Fetch().api_key_parser is None

    def test_cdp_endpoint_argument_and_env(self, monkeypatch) -> None:
        assert Fetch().cdp_endpoint is None
        monkeypatch.setenv("CDP_ENDPOINT", "ws://localhost:9222")
        assert Fetch().cdp_endpoint == "ws://localhost:9222"
        assert Fetch(cdp_endpoint="ws://other:9222").cdp_endpoint == "ws://other:9222"

    def test_veilrender_configuration(self, monkeypatch) -> None:
        monkeypatch.setenv("VEILRENDER_ENDPOINT", "http://localhost:3000")
        monkeypatch.setenv("VEILRENDER_TOKEN", "token")
        fetcher = Fetch()
        assert fetcher.veilrender_endpoint == "http://localhost:3000"
        assert fetcher.veilrender_token == "token"

    def test_max_response_size_resolution(self, monkeypatch) -> None:
        monkeypatch.setenv("FETCH_MAX_RESPONSE_SIZE", "12345")
        assert Fetch().max_response_size == 12345
        assert Fetch(max_response_size=2048).max_response_size == 2048

    @pytest.mark.parametrize("value", [0, -1, True, "2048"])
    def test_invalid_max_response_size_is_refused(self, value) -> None:
        with pytest.raises(ValueError, match="positive integer"):
            Fetch(max_response_size=value)  # type: ignore[arg-type]

    @pytest.mark.parametrize("raw", ["abc", "0", "-5", "1.5"])
    def test_invalid_environment_value_is_refused(self, monkeypatch, raw) -> None:
        monkeypatch.setenv("FETCH_MAX_RESPONSE_SIZE", raw)
        with pytest.raises(ValueError, match="FETCH_MAX_RESPONSE_SIZE"):
            Fetch()


class TestFetchToolSurface:
    """The Hub exposes only ``web-fetch_content`` with the legacy metadata."""

    def test_only_fetch_content_is_exposed(self, monkeypatch) -> None:
        monkeypatch.setattr(PolyfetchFetch, "fetch", MagicMock())
        fetcher = Fetch()

        assert callable(fetcher.fetch_content)
        assert fetcher.fetch is None
        assert fetcher.list_formats is None

    def test_narrowed_strategy_keeps_metadata(self, monkeypatch) -> None:
        monkeypatch.setattr(
            Fetch,
            "_available_strategies",
            lambda self: ("auto", "markdown", "readability", "soup", "jina", "cdp"),
        )
        fetcher = Fetch()
        narrowed = fetcher.fetch_content
        annotation = narrowed.__func__.__annotations__["strategy"]  # type: ignore[union-attr]
        assert "cdp" in get_args(annotation)
        meta = getattr(narrowed.__func__, "__tool_metadata__", None)
        assert meta is not None
        assert meta["tags"] == {ToolTag.NETWORK, ToolTag.READ_ONLY}
        assert meta["idempotent_hint"] is True
        assert meta["locality"] == "remote"

    def test_registry_tool_name_signature_and_metadata(self) -> None:
        registry = build_registry(enable_discovery=False)
        web_tools = {t.name for t in registry._tools.values() if t.namespace == "web"}
        assert "web-fetch_content" in web_tools
        assert "web-fetch" not in web_tools
        assert "web-list_formats" not in web_tools

        tool = registry._tools["web-fetch_content"]
        assert tool.metadata.tags == {ToolTag.NETWORK, ToolTag.READ_ONLY}
        assert tool.metadata.title == "Fetch URL Content"
        assert tool.metadata.read_only_hint is True
        assert tool.metadata.destructive_hint is False
        assert tool.metadata.idempotent_hint is True
        assert tool.metadata.open_world_hint is True
        assert tool.metadata.locality == "remote"
        assert tool.metadata.defer is False

        schema = tool.metadata.extra["output_schema"]
        assert schema["type"] == "object"
        assert set(schema["properties"]) == {
            "content",
            "url",
            "strategy",
            "quality",
            "content_type",
            "cached",
            "elapsed_ms",
            "metadata",
        }
        assert schema["additionalProperties"] is True

        params = registry.get_tool("web-fetch_content").get_schema()["function"][
            "parameters"
        ]["properties"]
        assert set(params) == {
            "url",
            "timeout",
            "proxy",
            "strategy",
            "offset",
            "limit",
            "max_bytes",
        }
        assert params["timeout"]["default"] == TIMEOUT_DEFAULT
        assert "cdp" not in params["strategy"]["enum"]

    def test_local_profile_disables_fetch_tool(self) -> None:
        from toolregistry_server import PROFILE_DISABLE_REASON

        registry = build_registry(enable_discovery=False, profile="local")
        assert registry.is_enabled("web-fetch_content") is False
        assert (
            registry.get_disable_reason("web-fetch_content") == PROFILE_DISABLE_REASON
        )


class _FetchKwargProbe:
    """Records the constructor kwargs a ``tools.jsonc`` entry forwards."""

    last_kwargs: dict = {}

    def __init__(self, **kwargs):
        type(self).last_kwargs = dict(kwargs)

    def probe(self) -> str:
        """Return a marker so the source registers at least one tool."""
        return "ok"


class TestConfigKwargsPassthrough:
    """``tools.jsonc`` kwargs reach the source class constructor (#247)."""

    def test_kwargs_reach_the_constructor(self, tmp_path):
        _FetchKwargProbe.last_kwargs = {}
        path = tmp_path / "tools.jsonc"
        path.write_text(
            json.dumps(
                {
                    "tools": [
                        {
                            "type": "python",
                            "class": f"{__name__}._FetchKwargProbe",
                            "namespace": "probe",
                            "kwargs": {"max_response_size": 32768},
                        }
                    ]
                }
            )
        )

        build_registry(tools_config_path=str(path), enable_discovery=False)

        assert _FetchKwargProbe.last_kwargs == {"max_response_size": 32768}
