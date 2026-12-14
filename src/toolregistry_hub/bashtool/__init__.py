"""``toolregistry_hub.bashtool`` — mount point for the standalone ``bashtool`` package.

The implementation lives in the ``Oaklight/bashtool`` git submodule at
``_core/`` (a src-layout checkout: ``_core/src/bashtool/``). This shim points
the package ``__path__`` at the real sources so ``toolregistry_hub.bashtool.*``
resolves without copying files.
"""

import os as _os

_here = _os.path.dirname(__file__)
_pkg_dir = _os.path.join(_here, "_core", "src", "bashtool")

__path__ = [_pkg_dir]

from .bashtool import (  # noqa: F401,E402
    DANGER_PATTERNS,
    MAX_OUTPUT_BYTES,
    BashTool,
    CommandTimeoutError,
    __version__,
    truncate,
    validate_command,
)

__all__ = [
    "DANGER_PATTERNS",
    "MAX_OUTPUT_BYTES",
    "BashTool",
    "CommandTimeoutError",
    "__version__",
    "truncate",
    "validate_command",
]
