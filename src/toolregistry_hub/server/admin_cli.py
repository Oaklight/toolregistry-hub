"""Standalone admin panel for the Hub, with the kanban tab.

``toolregistry-hub admin`` serves the core admin panel from its own process
so a long-lived panel does not share the MCP server's lifetime.  The board
store is resolved with the same function the MCP tool uses, so both
processes open one SQLite file.

Usage::

    toolregistry-hub admin --port 8081 --token-file ~/.config/.../admin-token
"""

from __future__ import annotations

import argparse
import contextlib
import inspect
import ipaddress
import os
import signal
import sys
import threading
from pathlib import Path
from typing import Any

from .._vendor.structlog import get_logger
from .registry import build_hub_registry

logger = get_logger()

#: Default bind address.  The panel serves a writable board, so it listens on
#: loopback unless the operator asks otherwise.
DEFAULT_HOST = "127.0.0.1"

#: Default port, matching the core admin panel.
DEFAULT_PORT = 8081


def _build_parser() -> argparse.ArgumentParser:
    """Build the ``admin`` subcommand parser."""
    parser = argparse.ArgumentParser(
        prog="toolregistry-hub admin",
        description=(
            "Serve the ToolRegistry admin panel and the kanban tab from a "
            "standalone process."
        ),
    )
    parser.add_argument("--host", default=DEFAULT_HOST, help="Bind address")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="Bind port")
    parser.add_argument("--token", default=None, help="Panel bearer token")
    parser.add_argument(
        "--token-file",
        default=None,
        help="Read the panel bearer token from the first non-empty line",
    )
    parser.add_argument(
        "--config",
        default=None,
        help=(
            "Tool config file. Created from the packaged preset when missing; "
            "runtime source changes and the Keys page persist to it. Omit to "
            "use the read-only preset (changes stay in memory)."
        ),
    )
    parser.add_argument(
        "--db", default=None, help="Board SQLite path (shared with the MCP tool)"
    )
    parser.add_argument(
        "--keys-db",
        default=None,
        help=(
            "API key SQLite path served by the Gateway extension.  Defaults "
            "to $XDG_STATE_HOME/toolregistry-hub/keys.db.  Point the MCP and "
            "OpenAPI commands at the same file to enforce the keys created here."
        ),
    )
    parser.add_argument(
        "--no-banner", action="store_true", help="Do not print the Hub banner"
    )
    return parser


def _read_token(args: argparse.Namespace) -> str | None:
    """Resolve the panel token from the flags.

    Args:
        args: The parsed arguments.

    Returns:
        The token, or ``None`` when neither flag was given.

    Raises:
        SystemExit: If both flags are given, or the token file is empty.
    """
    if args.token and args.token_file:
        print(
            "toolregistry-hub: error: pass --token or --token-file, not both",
            file=sys.stderr,
        )
        raise SystemExit(2)
    if args.token:
        return args.token
    if not args.token_file:
        return None
    path = Path(args.token_file).expanduser()
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                return line.strip()
    except OSError as exc:
        print(
            f"toolregistry-hub: error: cannot read token file: {exc}", file=sys.stderr
        )
        raise SystemExit(2) from exc
    print(f"toolregistry-hub: error: token file is empty: {path}", file=sys.stderr)
    raise SystemExit(2)


def _is_loopback(host: str) -> bool:
    """Return whether *host* names the loopback interface."""
    if host in {"localhost", "::1"}:
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def _ensure_config_file(value: str | None) -> None:
    """Create an explicit config path from the packaged preset when missing.

    Args:
        value: The ``--config`` value, or ``None``.  Nothing is created for
            ``None``: the packaged preset stays read-only and runtime changes
            remain in memory.

    Raises:
        OSError: If the file cannot be written.
    """
    if not value:
        return
    path = Path(value).expanduser()
    if path.exists():
        return
    from toolregistry.config import save_config

    from .registry import load_default_preset

    path.parent.mkdir(parents=True, exist_ok=True)
    save_config(load_default_preset(), path)
    print(f"Created tool config: {path}", flush=True)


def _resolve_keys_db(value: str | None) -> Path:
    """Return the service API key database path.

    Args:
        value: The ``--keys-db`` value, or ``None``.

    Returns:
        The given path, or ``$XDG_STATE_HOME/toolregistry-hub/keys.db``
        (``~/.local/state/...`` when the variable is unset).  The parent
        directory is created so a new database can be opened.
    """
    if value:
        path = Path(value).expanduser()
    else:
        state_home = os.environ.get("XDG_STATE_HOME")
        base = (
            Path(state_home).expanduser()
            if state_home
            else Path.home() / ".local" / "state"
        )
        path = base / "toolregistry-hub" / "keys.db"
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def run_admin(
    argv: list[str] | None = None,
    *,
    stop_event: threading.Event | None = None,
) -> int:
    """Run the standalone admin panel until a signal arrives.

    Args:
        argv: Arguments after the ``admin`` command.  Defaults to
            ``sys.argv[2:]``.
        stop_event: Event that ends the wait loop.  Tests pre-set it instead
            of sending a signal.

    Returns:
        The process exit code.

    Raises:
        SystemExit: If the arguments or the token configuration are invalid.
    """
    args = _build_parser().parse_args(argv)
    token = _read_token(args)
    if token is None and not _is_loopback(args.host):
        print(
            "toolregistry-hub: error: a bearer token is required when the "
            f"panel listens on {args.host!r}",
            file=sys.stderr,
        )
        raise SystemExit(2)

    from toolregistry_server.auth import load_tokens
    from toolregistry_server.ext.gateway import GatewayAdminExtension
    from toolregistry_server.gateway.admin import SourceManagerHook
    from toolregistry_server.keystore import ApiKeyStore

    from ..board.admin import BoardAdminExtension
    from ..board.paths import resolve_db_path

    _ensure_config_file(args.config)
    registry, manager = build_hub_registry(
        tools_config_path=args.config,
        enable_discovery=False,
        enable_think=False,
    )
    registry.enable_logging()
    db_path = resolve_db_path(args.db)
    extension = BoardAdminExtension(db=db_path, expose_path=_is_loopback(args.host))
    keys_db = _resolve_keys_db(args.keys_db)
    # API_BEARER_TOKEN is the gateway's static credential source.  The panel
    # shares this process so it can show those tokens read-only next to the
    # keys it manages in the database.  A released toolregistry-server may
    # predate that keyword, so pass it only when the installed extension
    # accepts it; the panel still works against the older release.
    operator_tokens = load_tokens(None)
    # Call through Any: ty checks the installed release's signature, which
    # may not list the newer keyword even though the runtime guard above
    # decides whether it is safe to pass.
    extension_factory: Any = GatewayAdminExtension
    extension_args: dict[str, Any] = {"key_store": ApiKeyStore(keys_db)}
    if "operator_tokens" in inspect.signature(extension_factory).parameters:
        extension_args["operator_tokens"] = operator_tokens
    key_extension = extension_factory(**extension_args)
    info = registry.enable_admin(
        host=args.host,
        port=args.port,
        auth_token=token,
        extensions=[extension, key_extension],
        source_hook=SourceManagerHook(manager),
    )
    logger.info(f"Admin panel at {info.url}")
    logger.info(f"Board database: {db_path}")
    if args.config:
        logger.info(f"Tool config (writable): {manager.config_path or args.config}")
    logger.info(f"Service API keys: {keys_db} (Gateway tab)")
    if operator_tokens:
        logger.info(f"Static gateway tokens: {len(operator_tokens)} (API_BEARER_TOKEN)")
    print(f"Admin panel: {info.url}", flush=True)
    print(f"Board database: {db_path}", flush=True)
    if args.config:
        print(f"Tool config: {manager.config_path or args.config}", flush=True)
    print(f"Service API keys: {keys_db}", flush=True)
    if operator_tokens:
        print(
            f"Static gateway tokens: {len(operator_tokens)} (API_BEARER_TOKEN)",
            flush=True,
        )
    if token:
        print("Bearer token: configured", flush=True)

    event = stop_event or threading.Event()

    def _stop(*_: object) -> None:
        event.set()

    previous = {}
    for sig in (signal.SIGINT, signal.SIGTERM):
        # Signal handlers can only be installed from the main thread; the
        # tests call this from a worker, where the wait loop is driven by the
        # injected event instead.
        with contextlib.suppress(ValueError):
            previous[sig] = signal.signal(sig, _stop)
    try:
        event.wait()
    finally:
        registry.disable_admin()
        for sig, handler in previous.items():
            with contextlib.suppress(ValueError):
                signal.signal(sig, handler)
    return 0


__all__ = ["DEFAULT_HOST", "DEFAULT_PORT", "run_admin"]
