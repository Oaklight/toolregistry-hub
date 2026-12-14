"""WebSearch shim — re-exports from standalone ``websearch`` package when installed.

Install with ``pip install toolregistry-hub[websearch]`` to pull
``Oaklight/websearch``. Without it, the bundled fallback is used.
"""

from __future__ import annotations

try:
    # Prefer the standalone package if available (installed via [websearch] extra).
    from websearch import (  # type: ignore[import-not-found]
        BraveSearch,
        BrightDataSearch,
        GitHubSearch,
        MarginaliaSearch,
        MwmblSearch,
        RedditSearch,
        ScrapelessSearch,
        SearchBackendError,
        SearchResult,
        SearXNGSearch,
        SerperSearch,
        TavilySearch,
        WebSearch,
        YacySearch,
    )
except ImportError:
    from .base import SearchBackendError
    from .search_result import SearchResult
    from .websearch_brave import BraveSearch
    from .websearch_brightdata import BrightDataSearch
    from .websearch_github import GitHubSearch
    from .websearch_marginalia import MarginaliaSearch
    from .websearch_mwmbl import MwmblSearch
    from .websearch_reddit import RedditSearch
    from .websearch_scrapeless import ScrapelessSearch
    from .websearch_searxng import SearXNGSearch
    from .websearch_serper import SerperSearch
    from .websearch_tavily import TavilySearch
    from .websearch_unified import WebSearch
    from .websearch_yacy import YacySearch

__all__ = [
    "BraveSearch",
    "BrightDataSearch",
    "GitHubSearch",
    "MarginaliaSearch",
    "MwmblSearch",
    "RedditSearch",
    "ScrapelessSearch",
    "SearchBackendError",
    "SearchResult",
    "SearXNGSearch",
    "SerperSearch",
    "TavilySearch",
    "WebSearch",
    "YacySearch",
]
