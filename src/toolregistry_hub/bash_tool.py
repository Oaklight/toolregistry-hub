"""Shell command execution tool with built-in safety validation.

This module wraps the released ``bashtool`` package and attaches the Hub
``@tool_metadata`` declaration.  Install the optional extra::

    pip install toolregistry-hub[bashtool]

Usage::

    from toolregistry_hub import BashTool

    result = BashTool.execute("ls -la")
"""

from typing import Any, TypedDict

from bashtool import BashTool as _CoreBashTool
from bashtool import validate_command as _validate_command
from toolregistry import ToolTag

from ._metadata import tool_metadata


class BashResult(TypedDict, total=False):
    """Result of ``BashTool.execute``."""

    stdout: str
    stderr: str
    exit_code: int
    timed_out: bool


# ``bashtool.BashTool.execute`` is a hybrid descriptor: the class attribute
# returns a wrapper on each access, so decorating ``BashTool.execute`` directly
# would not persist on the class.  Keep the core descriptor and attach the Hub
# declaration to each wrapper it returns, preserving both class-level
# ``BashTool.execute("...")`` and instance-level calls used by registration.
_CORE_EXECUTE = _CoreBashTool.__dict__["execute"]

_DECLARATION = tool_metadata(
    defer=True,
    tags={ToolTag.DESTRUCTIVE, ToolTag.PRIVILEGED},
    read_only_hint=False,
    destructive_hint=True,
    idempotent_hint=False,
    open_world_hint=True,
    locality="local",
    search_hint=(
        "shell bash terminal command line pipeline script python heredoc "
        "process execute background job"
    ),
    title="Execute Shell Command",
    extra={
        "output_schema": {
            "type": "object",
            "properties": {
                "stdout": {"type": "string"},
                "stderr": {"type": "string"},
                "exit_code": {"type": "integer"},
                "timed_out": {"type": "boolean"},
            },
            "additionalProperties": True,
        }
    },
)


class _ExecuteDescriptor:
    """Class- and instance-level ``execute`` carrying the Hub declaration."""

    def __get__(self, instance: Any, owner: type) -> Any:
        core_execute = _CORE_EXECUTE.__get__(instance, owner)

        def execute(
            command: str,
            timeout: int = 120,
            cwd: str | None = None,
        ) -> BashResult:
            return core_execute(command, timeout=timeout, cwd=cwd)

        execute.__annotations__["return"] = BashResult
        return _DECLARATION(execute)


_CORE_VALIDATE = _CoreBashTool.__dict__["validate_command"]


class _ValidateDescriptor:
    """Keep class-level ``BashTool.validate_command`` without a Hub tool.

    The released bashtool exposes ``validate_command`` as a hybrid class
    method.  Hub lists ``bash-execute`` only in its preset, so instance
    inspection must not see another callable tool method.  Class-level calls
    still reach the core validator.
    """

    def __get__(self, instance: Any, owner: type) -> Any:
        if instance is not None:
            return None
        return _CORE_VALIDATE.__get__(None, owner)


class BashTool(_CoreBashTool):
    """``bashtool.BashTool`` with the Hub tool metadata declaration."""

    execute = _ExecuteDescriptor()  # type: ignore[assignment]
    validate_command = _ValidateDescriptor()  # type: ignore[assignment]


__all__ = ["BashTool", "_validate_command"]
