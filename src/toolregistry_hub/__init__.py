"""ToolRegistry Hub module providing commonly used tools.

This module serves as a central hub for various utility tools including:
- Calculator: Basic arithmetic operations
- FileOps: File manipulation functions
- ThinkTool: write out thoughts for reasoning and brainstorming
- UnitConverter: Unit conversion functions

Example:
    ```python
    from toolregistry_hub import Calculator, FileOps, ThinkTool
    calc = Calculator()
    result = calc.add(1, 2)
    ops = FileOps()
    ops.replace_lines('file.txt', 5, 'new content')
    think = ThinkTool.think("Analyzing the problem...")
    ```
"""

from __future__ import annotations

import importlib
from typing import TYPE_CHECKING, Any

from .board import BoardStore, BoardTools
from .calculator import BaseCalculator, Calculator
from .cron_tool import CronTool
from .datetime_utils import DateTime
from .file_reader import FileReader
from .file_search import FileSearch
from .path_info import PathInfo
from .think_tool import ThinkTool
from .unit_converter import UnitConverter

if TYPE_CHECKING:
    from bashtool import BashTool
    from filewright import FileOps
    from polyfetch import Fetch, FetchError
    from polyseek import (
        AcademicSearch,
        AcademicSearchBackendError,
        ArxivSearch,
        BraveSearch,
        OpenAlexSearch,
        PaperResult,
        SearchResult,
        SearXNGSearch,
        SerperSearch,
        TavilySearch,
    )

#: Exports that live in the optional ``bashtool`` / ``filewright`` /
#: ``polyseek`` / ``fetch`` extras.
_OPTIONAL_EXPORTS: dict[str, tuple[str, str, str]] = {
    "BashTool": (".bash_tool", "BashTool", "bashtool"),
    "FileOps": (".file_ops", "FileOps", "filewright"),
    "Fetch": (".fetch", "Fetch", "fetch"),
    "FetchError": (".fetch", "FetchError", "fetch"),
    "AcademicSearch": (".academics", "AcademicSearch", "polyseek"),
    "AcademicSearchBackendError": (
        ".academics",
        "AcademicSearchBackendError",
        "polyseek",
    ),
    "ArxivSearch": (".academics", "ArxivSearch", "polyseek"),
    "OpenAlexSearch": (".academics", "OpenAlexSearch", "polyseek"),
    "PaperResult": (".academics", "PaperResult", "polyseek"),
    "BraveSearch": ("polyseek", "BraveSearch", "polyseek"),
    "SearchResult": ("polyseek", "SearchResult", "polyseek"),
    "SearXNGSearch": ("polyseek", "SearXNGSearch", "polyseek"),
    "SerperSearch": ("polyseek", "SerperSearch", "polyseek"),
    "TavilySearch": ("polyseek", "TavilySearch", "polyseek"),
}

__all__ = [
    "BashTool",
    "BaseCalculator",
    "Calculator",
    "DateTime",
    "FileOps",
    "FileReader",
    "FileSearch",
    "PathInfo",
    "ThinkTool",
    "UnitConverter",
    # WebSearch related tools
    "Fetch",
    "FetchError",
    # ------- Academic search tools -------
    "AcademicSearch",
    "AcademicSearchBackendError",
    "ArxivSearch",
    "OpenAlexSearch",
    "PaperResult",
    # ------- WebSearch tools -------
    "SearchResult",
    "BraveSearch",
    "SearXNGSearch",
    "SerperSearch",
    "TavilySearch",
    "BoardStore",
    "BoardTools",
    "CronTool",
]

__version__ = "0.13.0.dev2"  # version convention
version = __version__  # I made mistake. But here kept for backward compatibility


def __getattr__(name: str) -> Any:
    """Import an optional tool export on first access.

    The bare ``toolregistry-hub`` install does not include ``bashtool``,
    ``filewright``, ``polyseek`` or ``polyfetch``; keeping these imports lazy
    keeps ``import toolregistry_hub`` working without the optional extras.
    The academic search exports are re-exported from ``polyseek`` as well.
    """
    target = _OPTIONAL_EXPORTS.get(name)
    if target is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    module_name, attr_name, extra = target
    try:
        if module_name.startswith("."):
            module = importlib.import_module(module_name, __name__)
        else:
            module = importlib.import_module(module_name)
    except ImportError as exc:
        raise ImportError(
            f"{name} requires the optional {extra!r} extra; install "
            f"toolregistry-hub[{extra}] or toolregistry-hub[server]"
        ) from exc
    value = getattr(module, attr_name)
    globals()[name] = value
    return value
