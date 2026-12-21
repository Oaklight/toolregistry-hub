"""ToolRegistry Hub module providing commonly used tools.

This module serves as a central hub for various utility tools including:
- Calculator: Basic arithmetic operations
- FileOps: File manipulation functions
- ThinkTool: write out thoughts for reasoning and brainstorming
- UnitConverter: Unit conversion functions

Example:
    ```python
    from toolregistry.hub import Calculator, FileOps, ThinkTool
    calc = Calculator()
    result = calc.add(1, 2)
    ops = FileOps()
    ops.replace_lines('file.txt', 5, 'new content')
    think = ThinkTool.think("Analyzing the problem...")
    ```
"""

from .academics import (
    AcademicSearch,
    AcademicSearchBackendError,
    ArxivSearch,
    OpenAlexSearch,
    PaperResult,
)
from .bash_tool import BashTool
from .board import BoardStore, BoardTools
from .calculator import BaseCalculator, Calculator
from .cron_tool import CronTool
from .datetime_utils import DateTime
from .fetch import Fetch, FetchError
from .file_ops import FileOps
from .file_reader import FileReader
from .file_search import FileSearch
from .path_info import PathInfo
from .polyseek import (
    BraveSearch,
    SearchResult,
    SearXNGSearch,
    SerperSearch,
    TavilySearch,
)
from .think_tool import ThinkTool
from .unit_converter import UnitConverter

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
