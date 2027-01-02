"""Backward-compatibility tests for the academics namespace.

The academic search implementation lives in ``polyseek``.  The Hub keeps the
``toolregistry_hub.academics`` import paths, the ``academics-search`` and
``academics-list_engines`` tool names, and the tool metadata declarations as a
thin wrapper.
"""

from __future__ import annotations

import polyseek
from toolregistry import ToolTag

from toolregistry_hub.academics import (
    AcademicSearch,
    AcademicSearchBackendError,
    ArxivSearch,
    OpenAlexSearch,
    PaperResult,
)
from toolregistry_hub.academics import academic_search as academic_search_module
from toolregistry_hub.server.registry import build_registry


def test_academics_exports_are_polyseek_objects() -> None:
    assert AcademicSearch is polyseek.AcademicSearch
    assert AcademicSearchBackendError is polyseek.AcademicSearchBackendError
    assert ArxivSearch is polyseek.ArxivSearch
    assert OpenAlexSearch is polyseek.OpenAlexSearch
    assert PaperResult is polyseek.PaperResult
    assert academic_search_module.AcademicSearch is polyseek.AcademicSearch


def test_academic_search_behavior_is_preserved() -> None:
    search = AcademicSearch()
    assert search.search("") == []
    engines = search.list_engines()
    assert "openalex" in engines
    assert "arxiv" in engines
    assert engines["arxiv"] is True


def test_academic_tools_keep_names_and_metadata() -> None:
    registry = build_registry(enable_discovery=False)
    search = registry._tools["academics-search"]
    list_engines = registry._tools["academics-list_engines"]

    assert search.namespace == "academics"
    assert search.metadata.tags == {ToolTag.NETWORK, ToolTag.READ_ONLY}
    assert search.metadata.title == "Academic Search"
    assert search.metadata.read_only_hint is True
    assert search.metadata.idempotent_hint is False
    assert search.metadata.open_world_hint is True

    assert list_engines.namespace == "academics"
    assert list_engines.metadata.tags == {ToolTag.READ_ONLY}
    assert list_engines.metadata.defer is True
    assert list_engines.metadata.read_only_hint is True
    assert list_engines.metadata.idempotent_hint is True
    assert list_engines.metadata.open_world_hint is False
