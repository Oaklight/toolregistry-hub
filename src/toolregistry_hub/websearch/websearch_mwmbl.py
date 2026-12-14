"""Mwmbl search provider."""

from typing import Any, cast

from .._vendor.httpclient import Client, HTTPError, HttpTimeoutError, Response
from .._vendor.structlog import get_logger
from .base import TIMEOUT_DEFAULT, BaseSearch, SearchBackendError
from .search_result import SearchResult

logger = get_logger()

BASE_URL = "https://api.mwmbl.org"


class MwmblSearch(BaseSearch):
    """Mwmbl search client."""

    def __init__(self, base_url: str | None = None) -> None:
        self.base_url = (base_url or BASE_URL).rstrip("/")
        self.search_url = f"{self.base_url}/api/v1/search/"

    def _is_configured(self) -> bool:
        return True

    def _build_headers(self, api_key: str | None = None) -> dict:  # noqa: ARG002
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
        **kwargs: Any,
    ) -> list[SearchResult]:
        if not query.strip():
            logger.warning("Empty query provided")
            return []

        if max_results > 50:
            logger.warning("max_results exceeds the maximum limit of 50")
            max_results = 50

        results = self._search_impl(query=query, timeout=timeout, **kwargs)
        return results[:max_results] if results else []

    def _search_impl(self, query: str, **kwargs: Any) -> list[SearchResult]:
        if not query.strip():
            logger.warning("Empty query provided")
            return []

        timeout = kwargs.get("timeout", TIMEOUT_DEFAULT)
        params: dict[str, Any] = {"s": query}

        try:
            with Client(timeout=timeout) as client:
                response = cast(
                    Response,
                    client.get(
                        self.search_url,
                        headers=self._build_headers(),
                        params=params,
                    ),
                )
                response.raise_for_status()
                data = response.json()
                results = self._parse_results(data)
                logger.info(
                    f"Mwmbl search for '{query}' returned {len(results)} results"
                )
                return results

        except HttpTimeoutError as e:
            raise SearchBackendError(f"Mwmbl API timed out after {timeout}s") from e
        except HTTPError as e:
            raise SearchBackendError(
                f"Mwmbl API returned HTTP {e.status_code}: {str(e.body)[:200]}"
            ) from e
        except SearchBackendError:
            raise
        except Exception as e:
            raise SearchBackendError(f"Mwmbl API request failed: {e}") from e

    def _parse_results(self, raw_results: Any) -> list[SearchResult]:
        results: list[SearchResult] = []
        if not isinstance(raw_results, list):
            return results

        for item in raw_results:
            if not isinstance(item, dict):
                continue
            url: str = item.get("url", "")

            # title / extract are lists of {value, is_bold}
            title_parts = item.get("title", [])
            if isinstance(title_parts, list):
                title: str = "".join(
                    t.get("value", "") for t in title_parts if isinstance(t, dict)
                )
            elif isinstance(title_parts, str):
                title = title_parts
            else:
                title = ""

            extract_parts = item.get("extract", [])
            if isinstance(extract_parts, list):
                content: str = "".join(
                    t.get("value", "") for t in extract_parts if isinstance(t, dict)
                )
            elif isinstance(extract_parts, str):
                content = extract_parts
            else:
                content = ""

            title = title or "No title"
            content = content or "No content available"

            results.append(SearchResult(title=title, url=url, content=content))

        return results
