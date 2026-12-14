"""YaCy search provider."""

from __future__ import annotations

import base64
import os
import re
from typing import Any, cast

from .._vendor.httpclient import Client, HTTPError, HttpTimeoutError, Response
from .._vendor.structlog import get_logger
from .base import TIMEOUT_DEFAULT, BaseSearch, SearchBackendError
from .search_result import SearchResult

logger = get_logger()

DEFAULT_BASE_URL = "https://yacy.searchlab.eu"


def _resolve_base_url(base_url: str | None = None) -> str:
    raw = base_url or os.getenv("YACY_BASE_URL") or DEFAULT_BASE_URL
    # If env contains comma-separated list, pick first
    raw = raw.split(",")[0].strip()
    return raw.rstrip("/")


class YacySearch(BaseSearch):
    """YaCy P2P search client."""

    def __init__(self, base_url: str | None = None) -> None:
        self.base_url = _resolve_base_url(base_url)

    def _is_configured(self) -> bool:
        return True

    def _build_headers(self, api_key: str | None = None) -> dict:  # noqa: ARG002
        headers: dict[str, str] = {
            "Accept": "application/json",
            "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        }
        user = os.getenv("YACY_USER")
        passwd = os.getenv("YACY_PASS")
        if user and passwd:
            token = base64.b64encode(f"{user}:{passwd}".encode()).decode()
            headers["Authorization"] = f"Basic {token}"
        return headers

    def search(
        self,
        query: str,
        *,
        max_results: int = 5,
        timeout: float = TIMEOUT_DEFAULT,
        **kwargs: Any,
    ) -> list[SearchResult]:
        if not query.strip():
            logger.warning("Empty query provided")
            return []

        if max_results > 50:
            logger.warning("max_results exceeds the maximum limit of 50")
            max_results = 50

        results: list[SearchResult] = []
        offset = 0
        while len(results) < max_results:
            remaining = max_results - len(results)
            kwargs["startRecord"] = offset
            kwargs["maximumRecords"] = remaining
            page_results = self._search_impl(query=query, timeout=timeout, **kwargs)
            if not page_results:
                break
            results.extend(page_results)
            offset = len(results)
            if len(page_results) < remaining:
                # Backend returned short page — no more results available
                break

        return results[:max_results] if results else []

    def _search_impl(self, query: str, **kwargs: Any) -> list[SearchResult]:
        if not query.strip():
            logger.warning("Empty query provided")
            return []

        count = int(
            kwargs.get(
                "count", kwargs.get("maximumRecords", kwargs.get("max_results", 5))
            )
        )
        offset = int(kwargs.get("startRecord", 0))
        # Backward compat: pageno+count still supported
        if "pageno" in kwargs and "startRecord" not in kwargs:
            pageno = int(kwargs["pageno"])
            offset = (pageno - 1) * count
        timeout = kwargs.get("timeout", TIMEOUT_DEFAULT)

        params: dict[str, Any] = {
            "query": query,
            "startRecord": offset,
            "maximumRecords": count,
            "contentdom": "text",
            "resource": "global",
        }

        url = f"{self.base_url}/yacysearch.json"

        try:
            with Client(timeout=timeout) as client:
                response = cast(
                    Response,
                    client.get(
                        url,
                        headers=self._build_headers(),
                        params=params,
                    ),
                )
                response.raise_for_status()
                data = response.json()
                results = self._parse_results(data)
                logger.info(
                    f"YaCy search for '{query}' returned {len(results)} results"
                )
                return results

        except HttpTimeoutError as e:
            raise SearchBackendError(f"YaCy API timed out after {timeout}s") from e
        except HTTPError as e:
            raise SearchBackendError(
                f"YaCy API returned HTTP {e.status_code}: {str(e.body)[:200]}"
            ) from e
        except SearchBackendError:
            raise
        except Exception as e:
            raise SearchBackendError(f"YaCy API request failed: {e}") from e

    def _parse_results(self, raw_results: Any) -> list[SearchResult]:
        results: list[SearchResult] = []
        if not isinstance(raw_results, dict):
            return results
        channels = raw_results.get("channels", [])
        if not channels:
            return results
        items = channels[0].get("items", []) if isinstance(channels[0], dict) else []
        for item in items:
            if not isinstance(item, dict):
                continue
            url = item.get("link", "")
            title = item.get("title", "No title") or "No title"
            desc = (
                item.get("description", "No content available")
                or "No content available"
            )
            content = re.sub(r"<[^>]+>", "", desc)
            content = content or "No content available"
            # YaCy doesn't provide relevance score; use default 1.0
            results.append(SearchResult(title=title, url=url, content=content))
        return results
