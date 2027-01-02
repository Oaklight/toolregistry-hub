"""Fetch tool declaration backed by the optional ``polyfetch`` package.

The implementation lives in the released ``polyfetch`` package.  Install the
optional extra::

    pip install toolregistry-hub[fetch]

This module keeps the Hub's ``web-fetch_content`` tool name, signature,
output schema and metadata declarations, and re-exports the public fetch
types from ``polyfetch``.
"""

from __future__ import annotations

import types
from typing import Any, Literal

from polyfetch import (
    TIMEOUT_DEFAULT,
    FetchError,
    FetchPolicyError,
    FetchResult,
    FormatName,
    StrategyName,
)
from polyfetch import (
    Fetch as _PolyfetchFetch,
)
from toolregistry import ToolTag

from ._metadata import copy_declaration, tool_metadata


class _HiddenMethod:
    """Hide an inherited ``polyfetch.Fetch`` method from Hub discovery.

    ``polyfetch.Fetch`` exposes ``fetch`` and ``list_formats`` as tools in its
    own server.  The Hub preset has always exposed only ``fetch_content``, so
    those two inherited methods must not register as extra Hub tools.
    """

    def __init__(self, name: str) -> None:
        self._name = name

    def __get__(self, instance: Any, owner: type) -> Any:
        if instance is None:
            return getattr(_PolyfetchFetch, self._name)
        return None


class Fetch(_PolyfetchFetch):
    """``polyfetch.Fetch`` with the Hub tool-method surface and metadata."""

    fetch = _HiddenMethod("fetch")  # type: ignore[assignment]
    list_formats = _HiddenMethod("list_formats")  # type: ignore[assignment]

    def _narrow_strategy_annotation(self) -> None:
        """Narrow ``fetch_content``'s strategy Literal to this instance."""
        original = type(self).fetch_content
        new_func = types.FunctionType(
            original.__code__,
            original.__globals__,
            name=original.__name__,
            argdefs=original.__defaults__,
            closure=original.__closure__,
        )
        new_func.__doc__ = original.__doc__
        new_func.__qualname__ = original.__qualname__
        new_func.__kwdefaults__ = original.__kwdefaults__
        new_func.__annotations__ = dict(original.__annotations__)
        new_func.__annotations__["strategy"] = Literal.__getitem__(
            self._available_strategies()
        )
        copy_declaration(original, new_func)
        self.fetch_content = types.MethodType(new_func, self)  # type: ignore[method-assign]

    def fetch_content(
        self,
        url: str,
        timeout: float = TIMEOUT_DEFAULT,
        proxy: str | None = None,
        strategy: StrategyName = "auto",
    ) -> FetchResult:
        """Fetch and extract content from a given URL.

        The ``timeout`` is treated as a wall-clock budget for the whole
        operation, including internal retries and fallback strategies.
        Calls that exceed the budget abort early instead of running on
        for many multiples of the requested timeout.

        Args:
            url (str): The URL to fetch content from.
            timeout (float, optional): Total wall-clock timeout in seconds.
                Defaults to TIMEOUT_DEFAULT.
            proxy (str, optional): Proxy to use for the request. Defaults to None.
            strategy: Strategy to use. Leave as ``"auto"`` for normal use.
                Auto already tries the best available fallback chain. Only set
                a specific strategy when retrying after auto returned low-quality
                or unsuitable content.

                Retry hints:
                - ``"markdown"``: fast check for sites that support Markdown
                  content negotiation.
                - ``"readability"``: local article extraction for normal HTML.
                - ``"soup"``: local fallback when readability misses content.
                - ``"veilrender"`` / ``"cdp"``: JS-heavy pages or SPA shells.
                - ``"jina"``: external reader fallback when local/browser
                  rendering is poor.

                Available choices are narrowed at runtime; ``veilrender`` and
                ``cdp`` appear only when configured.

        Returns:
            Structured result with content, strategy, quality, cache status,
            elapsed time, and metadata.

        Raises:
            FetchError: If every extraction strategy fails or the deadline
                is exceeded before any content can be retrieved.
            FetchPolicyError: If the URL, the proxy or a redirect target is
                refused by the outbound address policy.
        """
        return _PolyfetchFetch.fetch(
            self,
            url,
            timeout=timeout,
            proxy=proxy,
            strategy=strategy,
        )


tool_metadata(
    tags={ToolTag.NETWORK, ToolTag.READ_ONLY},
    read_only_hint=True,
    destructive_hint=False,
    idempotent_hint=True,
    open_world_hint=True,
    locality="remote",
    title="Fetch URL Content",
    search_hint=(
        "url webpage web fetch extract content markdown text html "
        "readability reader scrape http"
    ),
    extra={
        "output_schema": {
            "type": "object",
            "properties": {
                "content": {"type": "string"},
                "url": {"type": "string"},
                "strategy": {"type": "string"},
                "quality": {"type": "string"},
                "content_type": {"type": "string"},
                "cached": {"type": "boolean"},
                "elapsed_ms": {"type": "integer"},
                "metadata": {"type": "object", "additionalProperties": True},
            },
            "additionalProperties": True,
        }
    },
)(Fetch.fetch_content)

__all__ = [
    "Fetch",
    "FetchError",
    "FetchPolicyError",
    "FetchResult",
    "FormatName",
    "StrategyName",
    "TIMEOUT_DEFAULT",
]
