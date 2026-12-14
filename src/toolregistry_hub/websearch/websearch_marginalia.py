"""Marginalia search provider (deprecated API, no key required).

Endpoint: GET https://api.marginalia.nu/public/search/{query}?count={count}
Query is URL-path-encoded. Response: {query, license, results:[{url,title,description,...}]}
"""

from __future__ import annotations

import os
import urllib.parse
from typing import cast

from .._vendor.httpclient import Client, HTTPError, HttpTimeoutError, Response
from .._vendor.structlog import get_logger
from .base import TIMEOUT_DEFAULT, BaseSearch, SearchBackendError
from .search_result import SearchResult

logger = get_logger()

DEFAULT_BASE_URL = "https://api.marginalia.nu"


class MarginaliaSearch(BaseSearch):
    """Marginalia search via the deprecated public API (no API key)."""

    def __init__(self, base_url: str | None = None):
        self.base_url = (
            base_url or os.getenv("MARGINALIA_BASE_URL") or DEFAULT_BASE_URL
        ).rstrip("/")

    def _is_configured(self) -> bool:
        return True

    def _build_headers(self, api_key: str | None = None) -> dict:
        return {
            "Accept": "application/json",
            "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        }

    def search(
        self,
        query: str,
        *,
        max_results: int = 5,
        timeout: float = TIMEOUT_DEFAULT,
        **kwargs,
    ) -> list[SearchResult]:
        if not query.strip():
            logger.warning("Empty query provided")
            return []
        count = max(1, min(max_results, 100))
        return self._search_impl(query=query, count=count, timeout=timeout, **kwargs)

    def _search_impl(self, query: str, **kwargs) -> list[SearchResult]:
        if not query.strip():
            logger.warning("Empty query provided")
            return []
        count = kwargs.get("count", 5)
        # clamp 1-100
        count = max(1, min(int(count), 100))
        timeout = kwargs.get("timeout", TIMEOUT_DEFAULT)
        encoded = urllib.parse.quote(query, safe="")
        url = f"{self.base_url}/public/search/{encoded}?count={count}"

        try:
            with Client(timeout=timeout) as client:
                response = cast(
                    Response, client.get(url, headers=self._build_headers())
                )
                response.raise_for_status()
                data = response.json()
                results = self._parse_results(data)
                logger.info(
                    f"Marginalia search for '{query}' returned {len(results)} results"
                )
                return results
        except HttpTimeoutError as e:
            raise SearchBackendError(
                f"Marginalia API timed out after {timeout}s"
            ) from e
        except HTTPError as e:
            if e.status_code == 503:
                raise SearchBackendError(
                    f"Marginalia API rate limited (503): {str(e.body)[:200]}"
                ) from e
            raise SearchBackendError(
                f"Marginalia API HTTP {e.status_code}: {str(e.body)[:200]}"
            ) from e
        except SearchBackendError:
            raise
        except Exception as e:
            raise SearchBackendError(f"Marginalia API request failed: {e}") from e

    def _parse_results(self, raw_results: dict) -> list[SearchResult]:
        results: list[SearchResult] = []
        for item in raw_results.get("results", []):
            results.append(
                SearchResult(
                    title=item.get("title", "No title") or "No title",
                    url=item.get("url", ""),
                    content=item.get("description", "No content available")
                    or "No content available",
                    score=float(item.get("score", 1.0))
                    if item.get("score") is not None
                    else 1.0,
                )
            )
        return results
