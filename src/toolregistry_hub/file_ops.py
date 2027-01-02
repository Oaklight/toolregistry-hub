"""File operations tools backed by the optional ``filewright`` package.

The implementation lives in the released ``filewright`` package.  Install the
optional extra::

    pip install toolregistry-hub[filewright]

This module attaches the ``@tool_metadata`` declarations the Hub registry
requires, mirroring how ``bash_tool`` and ``polyseek_tool`` attach them to
their upstream packages.  All ten ``filewright.FileOps`` methods are exposed
under the ``file_ops`` namespace; the existing ``file_ops-read``,
``file_ops-edit`` and ``file_ops-write`` names and signatures are unchanged.
"""

from filewright import FileOps
from filewright.file_ops import EditResult, ReadResult, WriteResult
from toolregistry import ToolTag

from ._metadata import tool_metadata

tool_metadata(
    tags={ToolTag.READ_ONLY, ToolTag.FILE_SYSTEM},
    read_only_hint=True,
    destructive_hint=False,
    idempotent_hint=True,
    open_world_hint=False,
    title="Read File",
    extra={
        "output_schema": {
            "type": "object",
            "properties": {
                "digest": {"type": "string"},
                "is_symlink": {"type": "boolean"},
                "real_path": {"type": "string"},
                "content": {"type": "string"},
                "total_lines": {"type": "integer"},
                "next_offset": {"type": ["integer", "null"]},
            },
            "additionalProperties": True,
        }
    },
)(FileOps.read)

tool_metadata(
    tags={ToolTag.DESTRUCTIVE, ToolTag.FILE_SYSTEM},
    read_only_hint=False,
    destructive_hint=True,
    idempotent_hint=False,
    open_world_hint=False,
    title="Edit File",
    extra={
        "output_schema": {
            "type": "object",
            "properties": {
                "diff": {"type": "string"},
                "digest": {"type": "string"},
            },
            "additionalProperties": True,
        }
    },
)(FileOps.edit)

tool_metadata(
    tags={ToolTag.DESTRUCTIVE, ToolTag.FILE_SYSTEM},
    read_only_hint=False,
    destructive_hint=True,
    idempotent_hint=False,
    open_world_hint=False,
    title="Write File",
    extra={
        "output_schema": {
            "type": "object",
            "properties": {"digest": {"type": "string"}},
            "additionalProperties": True,
        }
    },
)(FileOps.write)

tool_metadata(
    tags={ToolTag.DESTRUCTIVE, ToolTag.FILE_SYSTEM},
    read_only_hint=False,
    destructive_hint=True,
    idempotent_hint=False,
    open_world_hint=False,
    title="Apply Patch",
)(FileOps.apply_patch)

tool_metadata(
    tags={ToolTag.READ_ONLY, ToolTag.FILE_SYSTEM},
    read_only_hint=True,
    destructive_hint=False,
    idempotent_hint=True,
    open_world_hint=False,
    defer=True,
)(FileOps.stat)

tool_metadata(
    tags={ToolTag.READ_ONLY, ToolTag.FILE_SYSTEM},
    read_only_hint=True,
    destructive_hint=False,
    idempotent_hint=True,
    open_world_hint=False,
    defer=True,
)(FileOps.read_chunk)

for _write_method in (
    FileOps.write_chunk,
    FileOps.copy,
    FileOps.move,
    FileOps.delete,
):
    tool_metadata(
        tags={ToolTag.DESTRUCTIVE, ToolTag.FILE_SYSTEM},
        read_only_hint=False,
        destructive_hint=True,
        idempotent_hint=False,
        open_world_hint=False,
        defer=True,
    )(_write_method)

__all__ = ["EditResult", "FileOps", "ReadResult", "WriteResult"]
