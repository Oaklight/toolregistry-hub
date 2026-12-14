"""``toolregistry_hub.polyseek`` — mount point for the standalone ``polyseek`` package.

The implementation lives in the ``Oaklight/polyseek`` git submodule at
``_core/`` (a src-layout checkout: ``_core/src/polyseek/``). This shim points
the package ``__path__`` at the real sources, so ``toolregistry_hub.polyseek.*``
resolves there without copying files or installing anything.
"""

import os as _os

_here = _os.path.dirname(__file__)
_pkg_dir = _os.path.join(_here, "_core", "src", "polyseek")

__path__ = [_pkg_dir]

from .base import SearchBackendError  # noqa: F401,E402
from .engines import (  # noqa: F401,E402
    BraveSearch,
    BrightDataSearch,
    GitHubSearch,
    MarginaliaSearch,
    MwmblSearch,
    RedditSearch,
    ScrapelessSearch,
    SearXNGSearch,
    SerperSearch,
    TavilySearch,
)
from .search_result import SearchResult  # noqa: F401,E402
from .unified import WebSearch  # noqa: F401,E402

__version__ = "0.4.0"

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
    "__version__",
]
