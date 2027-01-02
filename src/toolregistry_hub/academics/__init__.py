"""Academic search exports, backed by the ``polyseek`` package.

The engines (OpenAlex and arXiv) and the unified dispatcher live in
``polyseek.academics``.  The package preserves the historical
``toolregistry_hub.academics`` import paths as thin re-exports.
"""

from .academic_search import AcademicSearch
from .arxiv_search import ArxivSearch
from .base import AcademicSearchBackendError
from .openalex_search import OpenAlexSearch
from .paper_result import PaperResult

__all__ = [
    "AcademicSearch",
    "AcademicSearchBackendError",
    "ArxivSearch",
    "OpenAlexSearch",
    "PaperResult",
]
