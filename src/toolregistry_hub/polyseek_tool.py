"""WebSearch tool declarations, attached in Hub.

The implementation lives in the released ``polyseek`` package.  Install the
optional extra::

    pip install toolregistry-hub[polyseek]

This module attaches the ``@tool_metadata`` declarations the Hub registry
requires, mirroring how ``bash_tool`` attaches them to ``BashTool``.
"""

from polyseek import WebSearch
from toolregistry import ToolTag

from ._metadata import tool_metadata

tool_metadata(
    defer=True,
    tags={ToolTag.NETWORK, ToolTag.READ_ONLY},
    read_only_hint=True,
    idempotent_hint=True,
    open_world_hint=False,
)(WebSearch.list_engines)

tool_metadata(
    tags={ToolTag.NETWORK, ToolTag.READ_ONLY},
    read_only_hint=True,
    idempotent_hint=False,
    open_world_hint=True,
    title="Web Search",
)(WebSearch.search)

__all__ = ["WebSearch"]
