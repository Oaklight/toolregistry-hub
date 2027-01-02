"""Board -> Mansio reconciler.

The hub has no change feed, so this process periodically reads a throwaway or
live board database through :class:`BoardStore`, diffs it against a persisted
snapshot, and publishes one pointer notification per surviving change through
``mansio_client.board``. It never writes the board: the only board calls are
``list_projects``, ``list_entries`` and ``list_retired_projects``.

Deployment constraints (from ``design/BOARD_BRIDGE.md``):

- Run as the same OS user as the hub daemon. ``BoardStore`` opens the SQLite
  file read-write, enables WAL and hardens the database and sidecars.
- Pin the hub package version. A different schema would otherwise rewrite
  ``PRAGMA user_version`` on first read.
- The board path must already exist. Constructing ``BoardStore`` on a missing
  path creates an empty board, so this process refuses before that point.
- A full scan cannot see a change that was reverted between two scans, an
  entry created and deleted between scans, or a force-delete followed by a
  same-key recreate. The final visible state is authoritative.
- The process needs a hub environment because importing ``toolregistry_hub``
  imports the full tool collection.

The optional ``mansio-client`` dependency is imported lazily. ``--board-db``
defaults to :func:`toolregistry_hub.board.paths.resolve_db_path`, and the
Mansio connection comes from ``MANSIO_URL``, ``MANSIO_USER_ID`` and
``MANSIO_TOKEN``.

Usage::

    python -m toolregistry_hub.board.reconciler --once
    python -m toolregistry_hub.board.reconciler --interval 30 \
        --project-channel KAN=kan-tasks
"""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .paths import resolve_db_path
from .store import SCHEMA_VERSION, BoardStorageError, BoardStore

try:  # pragma: no cover - exercised only when the optional dependency is absent
    from mansio_client.board import (
        entry_event_key,
        notify_board_event,
        project_event_key,
    )
except ModuleNotFoundError:  # pragma: no cover - import stays optional
    entry_event_key = None
    notify_board_event = None
    project_event_key = None

SNAPSHOT_SCHEMA = 2
DEFAULT_CHANNEL = "tasks"
_MANSIO_HINT = (
    "mansio-client is not installed; install the mansio workspace client "
    "(packages/mansio-client) in the reconciler environment"
)


class ReconcilerError(RuntimeError):
    """Base class for a reconciler failure."""


class ReconcilerRefused(ReconcilerError):
    """The board path or schema is unsafe; no scan should start."""


class SnapshotError(ReconcilerError):
    """The snapshot could not be persisted."""


@dataclass(frozen=True, slots=True)
class BoardEvent:
    """One classified board change, before dedupe/publish."""

    ref: str
    change: str
    event_key: str
    rev: str | None = None
    to: str | None = None
    hint: dict[str, str] | None = None


@dataclass(slots=True)
class ScanResult:
    """Outcome of one reconciler scan."""

    mode: str
    reason: str | None
    events: list[BoardEvent]
    published: list[dict[str, Any]]
    projects: int
    entries: int

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable summary."""
        return {
            "mode": self.mode,
            "reason": self.reason,
            "events": [
                {
                    "ref": event.ref,
                    "change": event.change,
                    "event_key": event.event_key,
                    "rev": event.rev,
                    "to": event.to,
                    "hint": event.hint,
                }
                for event in self.events
            ],
            "published": self.published,
            "projects": self.projects,
            "entries": self.entries,
        }


class SnapshotStore:
    """Atomic JSON snapshot of projects, entries and retired project keys."""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)

    def load(self) -> tuple[dict[str, Any] | None, str | None]:
        """Return ``(snapshot, reseed_reason)``.

        A missing or malformed snapshot is not fatal: the caller reseeds and
        publishes nothing, exactly like a cold start.
        """
        if not self.path.exists():
            return None, "snapshot-missing"
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            return None, f"snapshot-malformed: {exc}"
        if not isinstance(data, dict) or data.get("schema_version") != SNAPSHOT_SCHEMA:
            return None, "snapshot-schema-mismatch"
        if not isinstance(data.get("projects"), dict) or not isinstance(
            data.get("entries"), dict
        ):
            return None, "snapshot-shape-invalid"
        data.setdefault("retired", {})
        if not isinstance(data["retired"], dict):
            return None, "snapshot-shape-invalid"
        return data, None

    def save(
        self,
        projects: Mapping[str, Mapping[str, Any]],
        entries: Mapping[str, Mapping[str, Any]],
        retired: Mapping[str, str],
    ) -> None:
        """Persist a snapshot atomically, replacing the previous revision."""
        payload = {
            "schema_version": SNAPSHOT_SCHEMA,
            "scanned_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "projects": dict(projects),
            "entries": dict(entries),
            "retired": dict(retired),
        }
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temporary = self.path.with_name(f".{self.path.name}.tmp")
            temporary.write_text(
                json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8"
            )
            os.replace(temporary, self.path)
            os.chmod(self.path, 0o600)
        except OSError as exc:
            raise SnapshotError(f"cannot write snapshot {self.path}: {exc}") from exc


def validate_board_path(path: Path) -> Path:
    """Return the resolved board path, refusing a missing or non-file path.

    ``BoardStore`` creates an empty database when its path is missing. That is
    useful for the first hub write, but catastrophic for a reconciler pointed
    at the wrong location, so the check happens before constructing it.
    """
    resolved = Path(path).expanduser().resolve()
    if not resolved.exists():
        raise ReconcilerRefused(
            f"board database does not exist: {resolved}; refusing to create an empty board"
        )
    if not resolved.is_file():
        raise ReconcilerRefused(f"board database is not a file: {resolved}")
    return resolved


def verify_schema_version(path: Path) -> None:
    """Refuse a database whose ``PRAGMA user_version`` is not this hub's schema."""
    uri = f"{path.as_uri()}?mode=ro"
    try:
        with sqlite3.connect(uri, uri=True) as conn:
            row = conn.execute("PRAGMA user_version").fetchone()
    except sqlite3.Error as exc:
        raise ReconcilerRefused(f"cannot read board schema from {path}: {exc}") from exc
    version = int(row[0]) if row else 0
    if version != SCHEMA_VERSION:
        raise ReconcilerRefused(
            f"board schema version {version} does not match toolregistry-hub "
            f"schema {SCHEMA_VERSION}; pin the hub package"
        )


def read_board(
    store: BoardStore,
) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]], dict[str, str]]:
    """Read the structured snapshot the reconciler diffs.

    Only the read-only store methods are used. The returned values are
    plain JSON-friendly mappings so they can be persisted directly.
    """
    projects = {
        item["key"]: {
            "name": item["name"],
            "archived_at": item["archived_at"],
            "created_at": item["created_at"],
        }
        for item in store.list_projects(include_archived=True)
    }
    entries = {
        item["id"]: {
            "project": item["project"],
            "status": item["status"],
            "assignee": item["assignee"],
            "updated_at": item["updated_at"],
            "deleted_at": item["deleted_at"],
        }
        for item in store.list_entries(include_deleted=True)
    }
    retired = {
        item["key"]: item["retired_at"] for item in store.list_retired_projects()
    }
    return projects, entries, retired


def _require_event_key_helpers():
    """Return the shared Mansio event-key builders or fail clearly."""
    if entry_event_key is None or project_event_key is None:
        raise ReconcilerError(_MANSIO_HINT)
    return entry_event_key, project_event_key


def _entry_event(
    entry_id: str,
    current: Mapping[str, Any],
    change: str,
    *,
    hint: dict[str, str] | None = None,
    to: str | None = None,
) -> BoardEvent:
    entry_key, _ = _require_event_key_helpers()
    ref = f"board:{current['project']}/{entry_id}"
    revision = current["updated_at"]
    return BoardEvent(
        ref=ref,
        change=change,
        event_key=entry_key(ref, revision),
        rev=revision,
        to=to,
        hint=hint,
    )


def _project_event(
    project: str,
    change: str,
    *,
    new_name: str | None = None,
    retired_at: str | None = None,
    created_at: str | None = None,
    hint: dict[str, str] | None = None,
) -> BoardEvent:
    _, project_key = _require_event_key_helpers()
    return BoardEvent(
        ref=f"board:{project}",
        change=change,
        event_key=project_key(
            project,
            change,
            new_name=new_name,
            retired_at=retired_at,
            created_at=created_at,
        ),
        hint=hint,
    )


def _project_changes(
    previous: Mapping[str, Mapping[str, Any]],
    current: Mapping[str, Mapping[str, Any]],
    retired: Mapping[str, str],
    *,
    stderr: Any,
) -> list[BoardEvent]:
    events: list[BoardEvent] = []
    for project in sorted(current):
        cur = current[project]
        old = previous.get(project)
        if old is None or old.get("created_at") != cur.get("created_at"):
            events.append(
                _project_event(project, "project_created", created_at=cur["created_at"])
            )
            continue
        if old.get("archived_at") is None and cur.get("archived_at") is not None:
            events.append(_project_event(project, "project_archived"))
        if old.get("name") != cur.get("name"):
            events.append(
                _project_event(
                    project,
                    "project_renamed",
                    new_name=cur["name"],
                    hint={"from": str(old.get("name") or ""), "to": cur["name"]},
                )
            )
    for project in sorted(previous):
        if project in current:
            continue
        retired_at = retired.get(project)
        if not retired_at:
            print(
                f"board-reconciler: project {project} disappeared without a "
                "retired_projects revision; skipping project_deleted",
                file=stderr,
            )
            continue
        events.append(_project_event(project, "project_deleted", retired_at=retired_at))
    return events


def _entry_changes(
    previous: Mapping[str, Mapping[str, Any]],
    current: Mapping[str, Mapping[str, Any]],
) -> list[BoardEvent]:
    events: list[BoardEvent] = []
    for entry_id in sorted(current):
        cur = current[entry_id]
        old = previous.get(entry_id)
        if old is None:
            if cur.get("deleted_at") is None:
                events.append(
                    _entry_event(
                        entry_id,
                        cur,
                        "created",
                        to=cur.get("assignee") or None,
                    )
                )
            continue
        if old.get("deleted_at") is None and cur.get("deleted_at") is not None:
            events.append(_entry_event(entry_id, cur, "deleted"))
            continue
        if cur.get("deleted_at") is not None:
            continue
        if old.get("updated_at") == cur.get("updated_at"):
            continue
        if old.get("status") != cur.get("status"):
            events.append(
                _entry_event(
                    entry_id,
                    cur,
                    "status",
                    hint={
                        "from": str(old.get("status") or ""),
                        "to": str(cur.get("status") or ""),
                    },
                )
            )
        elif old.get("assignee") != cur.get("assignee"):
            events.append(
                _entry_event(
                    entry_id,
                    cur,
                    "assignee",
                    hint={
                        "from": str(old.get("assignee") or ""),
                        "to": str(cur.get("assignee") or ""),
                    },
                    to=cur.get("assignee") or None,
                )
            )
        else:
            events.append(_entry_event(entry_id, cur, "edit"))
    return events


def classify(
    previous: Mapping[str, Any],
    current: tuple[
        Mapping[str, Mapping[str, Any]],
        Mapping[str, Mapping[str, Any]],
        Mapping[str, str],
    ],
    *,
    stderr: Any = sys.stderr,
) -> list[BoardEvent]:
    """Diff two snapshots into deterministic project and entry events."""
    current_projects, current_entries, retired = current
    return _project_changes(
        previous["projects"],
        current_projects,
        retired,
        stderr=stderr,
    ) + _entry_changes(previous["entries"], current_entries)


class Reconciler:
    """Read, classify, publish and persist one board snapshot at a time."""

    def __init__(
        self,
        board_path: str | Path,
        snapshot_path: str | Path,
        *,
        client: object | None = None,
        publisher: Callable[..., str | None] | None = None,
        channel: str | None = None,
        channel_map: Mapping[str, str] | None = None,
        dedupe_limit: int = 100,
        stderr: Any = sys.stderr,
    ) -> None:
        if (client is None) == (publisher is None):
            raise ValueError("provide exactly one of client or publisher")
        if dedupe_limit < 1:
            raise ValueError("dedupe_limit must be at least 1")
        self.board_path = Path(board_path)
        self.snapshots = SnapshotStore(Path(snapshot_path))
        self._client = client
        self._publisher = publisher
        self.channel = channel
        self.channel_map = dict(channel_map or {})
        self.dedupe_limit = dedupe_limit
        self.stderr = stderr

    def _publish(self, event: BoardEvent, *, dedupe_limit: int) -> str | None:
        project = event.ref.split(":", 1)[1].split("/", 1)[0].upper()
        channel = self.channel or self.channel_map.get(project)
        if self._publisher is not None:
            return self._publisher(
                event.ref,
                event.change,
                event_key=event.event_key,
                rev=event.rev,
                channel=channel,
                channel_map=self.channel_map,
                to=event.to,
                hint=event.hint,
                dedupe_limit=dedupe_limit,
            )
        if notify_board_event is None:
            raise ReconcilerError(_MANSIO_HINT)
        return notify_board_event(
            self._client,
            event.ref,
            event.change,
            event_key=event.event_key,
            rev=event.rev,
            channel=channel,
            channel_map=self.channel_map,
            to=event.to,
            hint=event.hint,
            dedupe_limit=dedupe_limit,
        )

    def scan(self) -> ScanResult:
        """Run one full scan, leaving the snapshot unchanged on publish failure."""
        board_path = validate_board_path(self.board_path)
        verify_schema_version(board_path)
        store = BoardStore(board_path)
        projects, entries, retired = read_board(store)
        previous, reason = self.snapshots.load()
        if previous is None:
            self.snapshots.save(projects, entries, retired)
            if reason:
                print(f"board-reconciler: seeded snapshot: {reason}", file=self.stderr)
            return ScanResult(
                mode="seed",
                reason=reason,
                events=[],
                published=[],
                projects=len(projects),
                entries=len(entries),
            )

        events = classify(previous, (projects, entries, retired), stderr=self.stderr)
        dedupe_limit = max(self.dedupe_limit, len(events) + 10)
        published: list[dict[str, Any]] = []
        for event in events:
            message_id = self._publish(event, dedupe_limit=dedupe_limit)
            published.append(
                {
                    "event_key": event.event_key,
                    "change": event.change,
                    "ref": event.ref,
                    "message_id": message_id,
                    "newly_published": message_id is not None,
                }
            )
        self.snapshots.save(projects, entries, retired)
        return ScanResult(
            mode="scan",
            reason=None,
            events=events,
            published=published,
            projects=len(projects),
            entries=len(entries),
        )


def _parse_project_channels(values: list[str] | None) -> dict[str, str]:
    channel_map: dict[str, str] = {}
    for value in values or []:
        project, separator, channel = value.partition("=")
        project = project.strip().upper()
        channel = channel.strip()
        if not separator or not project or not channel:
            raise ValueError(
                f"invalid --project-channel {value!r}; expected KEY=CHANNEL"
            )
        channel_map[project] = channel
    return channel_map


def _client_from_env() -> object:
    missing = [
        name
        for name in ("MANSIO_URL", "MANSIO_USER_ID", "MANSIO_TOKEN")
        if not os.environ.get(name)
    ]
    if missing:
        raise ReconcilerRefused(f"missing environment: {', '.join(missing)}")
    try:
        from mansio_client.client import MansioClient
    except ModuleNotFoundError as exc:
        raise ReconcilerRefused(_MANSIO_HINT) from exc
    return MansioClient(
        os.environ["MANSIO_URL"],
        os.environ["MANSIO_USER_ID"],
        token=os.environ["MANSIO_TOKEN"],
        derive_session_id=False,
    )


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Reconcile a toolregistry-hub board into Mansio notifications."
    )
    parser.add_argument("--board-db", default=None, help="board SQLite path")
    parser.add_argument("--snapshot", default=None, help="persisted JSON snapshot path")
    parser.add_argument(
        "--channel",
        default=None,
        help=f"override channel for every project (default: {DEFAULT_CHANNEL})",
    )
    parser.add_argument(
        "--project-channel",
        action="append",
        default=[],
        metavar="KEY=CHANNEL",
        help="map a project key to a channel; repeatable",
    )
    parser.add_argument(
        "--interval", type=float, default=30.0, help="seconds between scans"
    )
    parser.add_argument(
        "--dedupe-limit",
        type=int,
        default=100,
        help="minimum newest messages inspected for an existing event key",
    )
    parser.add_argument("--once", action="store_true", help="scan once and exit")
    return parser


def _configure(args: argparse.Namespace) -> Reconciler:
    """Validate CLI arguments and build a reconciler without scanning."""
    channel_map = _parse_project_channels(args.project_channel)
    board_path = resolve_db_path(args.board_db)
    snapshot_path = (
        Path(args.snapshot).expanduser()
        if args.snapshot
        else Path(f"{board_path}.snapshot.json")
    )
    if board_path.resolve() == snapshot_path.resolve():
        raise ReconcilerRefused("--snapshot must not be the board database")
    validate_board_path(board_path)
    verify_schema_version(board_path)
    client = _client_from_env()
    return Reconciler(
        board_path,
        snapshot_path,
        client=client,
        channel=args.channel,
        channel_map=channel_map,
        dedupe_limit=args.dedupe_limit,
    )


def _scan_once(reconciler: Reconciler, *, once: bool) -> int | None:
    """Run one scan; return an exit code when the loop should stop."""
    try:
        result = reconciler.scan()
    except ReconcilerRefused as exc:
        print(f"board-reconciler: {exc}", file=sys.stderr)
        return 2
    except BoardStorageError as exc:
        print(f"board-reconciler: scan skipped: {exc}", file=sys.stderr)
        return 1 if once else None
    except SnapshotError as exc:
        print(f"board-reconciler: {exc}", file=sys.stderr)
        return 1 if once else None
    except Exception as exc:
        print(f"board-reconciler: scan failed: {exc}", file=sys.stderr)
        return 1 if once else None
    except KeyboardInterrupt:
        return 0
    print(json.dumps(result.to_dict(), sort_keys=True), flush=True)
    return 0 if once else None


def main(argv: list[str] | None = None) -> int:
    """CLI entry point; returns a process exit code."""
    parser = _build_parser()
    args = parser.parse_args(argv)
    if args.interval <= 0:
        parser.error("--interval must be positive")
    try:
        reconciler = _configure(args)
    except (ReconcilerError, ValueError) as exc:
        print(f"board-reconciler: {exc}", file=sys.stderr)
        return 2

    while True:
        exit_code = _scan_once(reconciler, once=args.once)
        if exit_code is not None:
            return exit_code
        try:
            time.sleep(args.interval)
        except KeyboardInterrupt:
            return 0


if __name__ == "__main__":  # pragma: no cover - exercised as a subprocess
    raise SystemExit(main())
