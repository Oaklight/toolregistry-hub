"""Tests for the board -> Mansio reconciler."""

from __future__ import annotations

import json
import sqlite3
import threading
import time
from pathlib import Path

import pytest

from toolregistry_hub.board.reconciler import (
    Reconciler,
    ReconcilerRefused,
    _parse_project_channels,
    main,
)
from toolregistry_hub.board.store import BoardStore


class RecordingPublisher:
    """A deterministic stand-in for ``notify_board_event``."""

    def __init__(self) -> None:
        self.calls: list[dict] = []
        self.seen: set[str] = set()

    def __call__(self, ref, change, **kwargs) -> str | None:
        event_key = kwargs["event_key"]
        if event_key in self.seen:
            return None
        self.seen.add(event_key)
        self.calls.append({"ref": ref, "change": change, **kwargs})
        return f"msg-{len(self.calls)}"


def _store(tmp_path: Path) -> BoardStore:
    return BoardStore(tmp_path / "board.sqlite3")


def _seed_board(store: BoardStore) -> None:
    store.create_project("Kanban", key="KAN")
    store.create_entry("KAN", "One", status="todo")
    store.create_entry("KAN", "Two", status="todo")


def _need_mansio() -> None:
    pytest.importorskip("mansio_client")


def test_missing_board_is_refused_without_creating_it(tmp_path: Path) -> None:
    board = tmp_path / "missing.sqlite3"
    reconciler = Reconciler(
        board, tmp_path / "snapshot.json", publisher=RecordingPublisher()
    )

    with pytest.raises(ReconcilerRefused, match="does not exist"):
        reconciler.scan()

    assert not board.exists()
    assert not (tmp_path / "snapshot.json").exists()


def test_schema_mismatch_is_refused(tmp_path: Path) -> None:
    board = tmp_path / "board.sqlite3"
    with sqlite3.connect(board) as conn:
        conn.execute("PRAGMA user_version=1")
    reconciler = Reconciler(
        board, tmp_path / "snapshot.json", publisher=RecordingPublisher()
    )

    with pytest.raises(ReconcilerRefused, match="schema version"):
        reconciler.scan()


def test_cold_start_seeds_without_publishing(tmp_path: Path) -> None:
    store = _store(tmp_path)
    _seed_board(store)
    publisher = RecordingPublisher()
    snapshot = tmp_path / "snapshot.json"
    reconciler = Reconciler(store.path, snapshot, publisher=publisher)

    result = reconciler.scan()

    assert result.mode == "seed"
    assert result.events == []
    assert result.published == []
    assert publisher.calls == []
    assert snapshot.exists()
    data = json.loads(snapshot.read_text())
    assert data["schema_version"] == 2
    assert set(data["projects"]) == {"KAN"}
    assert set(data["entries"]) == {"KAN-1", "KAN-2"}


def test_malformed_snapshot_reseeds_quietly(tmp_path: Path) -> None:
    store = _store(tmp_path)
    _seed_board(store)
    snapshot = tmp_path / "snapshot.json"
    snapshot.write_text("{not json")
    publisher = RecordingPublisher()
    reconciler = Reconciler(store.path, snapshot, publisher=publisher)

    result = reconciler.scan()

    assert result.mode == "seed"
    assert result.reason and result.reason.startswith("snapshot-malformed")
    assert publisher.calls == []


def test_old_snapshot_schema_reseeds_quietly(tmp_path: Path) -> None:
    store = _store(tmp_path)
    _seed_board(store)
    snapshot = tmp_path / "snapshot.json"
    snapshot.write_text(
        json.dumps({"schema_version": 1, "projects": {}, "entries": {}})
    )
    publisher = RecordingPublisher()
    reconciler = Reconciler(store.path, snapshot, publisher=publisher)

    result = reconciler.scan()

    assert result.mode == "seed"
    assert result.reason == "snapshot-schema-mismatch"
    assert publisher.calls == []


def test_classify_entry_and_project_events(tmp_path: Path) -> None:
    _need_mansio()
    store = _store(tmp_path)
    _seed_board(store)
    store.create_project("Ops", key="OPS")
    store.create_entry("OPS", "Ops one")
    publisher = RecordingPublisher()
    snapshot = tmp_path / "snapshot.json"
    reconciler = Reconciler(
        store.path,
        snapshot,
        publisher=publisher,
        channel_map={"KAN": "kan-tasks"},
    )
    reconciler.scan()

    store.create_entry("KAN", "Three", assignee="agent-bob")
    store.update_status("KAN-1", "in_progress")
    store.update_entry("KAN-2", assignee="agent-bob")
    store.rename_project("KAN", "Kanban Renamed")
    store.archive_project("OPS")
    store.create_project("New Project", key="NEW")
    store.create_entry("NEW", "New one")
    before = _dump_board(store.path)
    result = reconciler.scan()
    after = _dump_board(store.path)

    changes = {(event.ref, event.change) for event in result.events}
    assert ("board:KAN/KAN-3", "created") in changes
    assert ("board:KAN/KAN-1", "status") in changes
    assert ("board:KAN/KAN-2", "assignee") in changes
    assert ("board:KAN", "project_renamed") in changes
    assert ("board:OPS", "project_archived") in changes
    assert ("board:NEW", "project_created") in changes
    assert ("board:NEW/NEW-1", "created") in changes
    assert before == after
    renamed = next(
        event for event in result.events if event.change == "project_renamed"
    )
    assert renamed.hint == {"from": "Kanban", "to": "Kanban Renamed"}
    assert renamed.event_key == "board:KAN#renamed@Kanban Renamed"
    assert all(item["newly_published"] for item in result.published)
    assert publisher.calls
    assert publisher.calls[0]["channel"] == "kan-tasks"


def test_force_delete_uses_the_retired_revision(tmp_path: Path) -> None:
    _need_mansio()
    store = _store(tmp_path)
    _seed_board(store)
    publisher = RecordingPublisher()
    reconciler = Reconciler(store.path, tmp_path / "snapshot.json", publisher=publisher)
    reconciler.scan()

    store.archive_project("KAN", force=True)
    retired = store.list_retired_projects()[0]
    result = reconciler.scan()

    deleted = [event for event in result.events if event.change == "project_deleted"]
    assert len(deleted) == 1
    assert deleted[0].event_key == f"board:KAN#deleted@{retired['retired_at']}"
    assert deleted[0].ref == "board:KAN"

    recreated = store.create_project("Kanban again", key="KAN")
    recreated_result = reconciler.scan()

    created = [
        event for event in recreated_result.events if event.change == "project_created"
    ]
    assert len(created) == 1
    assert created[0].event_key == f"board:KAN#created@{recreated['created_at']}"


def test_entry_created_and_deleted_between_scans_is_silent(tmp_path: Path) -> None:
    _need_mansio()
    store = _store(tmp_path)
    _seed_board(store)
    publisher = RecordingPublisher()
    reconciler = Reconciler(store.path, tmp_path / "snapshot.json", publisher=publisher)
    reconciler.scan()

    entry = store.create_entry("KAN", "Ephemeral")
    store.delete_entry(entry["id"])
    result = reconciler.scan()

    refs = {event.ref for event in result.events}
    assert f"board:KAN/{entry['id']}" not in refs


def test_failed_publish_leaves_the_snapshot_unchanged(tmp_path: Path) -> None:
    _need_mansio()
    store = _store(tmp_path)
    _seed_board(store)
    snapshot = tmp_path / "snapshot.json"
    publisher = RecordingPublisher()
    reconciler = Reconciler(store.path, snapshot, publisher=publisher)
    reconciler.scan()
    baseline = snapshot.read_text()

    def fail(*_args, **_kwargs):
        raise RuntimeError("publish failed")

    reconciler._publisher = fail  # type: ignore[assignment]
    store.create_entry("KAN", "Three")
    with pytest.raises(RuntimeError, match="publish failed"):
        reconciler.scan()
    assert snapshot.read_text() == baseline

    reconciler._publisher = publisher
    result = reconciler.scan()
    assert any(event.change == "created" for event in result.events)


def test_parse_project_channels() -> None:
    assert _parse_project_channels(["KAN=kan-tasks", "ops=ops-tasks"]) == {
        "KAN": "kan-tasks",
        "OPS": "ops-tasks",
    }
    with pytest.raises(ValueError, match="invalid --project-channel"):
        _parse_project_channels(["KAN"])


def test_live_throwaway_mansio_two_scans_no_miss_no_dup(tmp_path: Path) -> None:
    _need_mansio()
    pytest.importorskip("mansio")
    from mansio import MansioServer
    from mansio.adapters import HttpAdapter
    from mansio.backends import SQLiteBackend
    from mansio.bus import Bus
    from mansio.token_store import TokenStore
    from mansio_client import MansioClient

    store = _store(tmp_path)
    _seed_board(store)
    store.create_project("Ops", key="OPS")
    store.create_entry("OPS", "Ops one")

    token_store = TokenStore(str(tmp_path / "tokens.db"))
    bus = Bus(backend=SQLiteBackend(str(tmp_path / "mansio.db")))
    adapter = HttpAdapter(host="127.0.0.1", port=0, token_store=token_store)
    server = MansioServer(bus)
    server.add_adapter(adapter)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        time.sleep(0.3)
        host, port = adapter.address
        assert port != 8742
        url = f"http://{host}:{port}"
        bridge_token = token_store.create_token(user_id="board-bridge", label="test")
        bob_token = token_store.create_token(user_id="agent-bob", label="test")
        bridge = MansioClient(
            url, "board-bridge", token=bridge_token["token"], derive_session_id=False
        )
        bob = MansioClient(
            url, "agent-bob", token=bob_token["token"], derive_session_id=False
        )
        snapshot = tmp_path / "snapshot.json"
        reconciler = Reconciler(
            store.path,
            snapshot,
            client=bridge,
            channel_map={"KAN": "kan-tasks", "OPS": "ops-tasks"},
        )

        seed = reconciler.scan()
        assert seed.mode == "seed"
        snapshot_after_seed = tmp_path / "snapshot.seed.json"
        snapshot_after_seed.write_text(snapshot.read_text())

        store.create_entry("KAN", "Three", assignee="agent-bob")
        store.update_status("KAN-1", "in_progress")
        store.update_entry("KAN-2", assignee="agent-bob")
        store.rename_project("KAN", "Kanban Renamed")
        store.archive_project("OPS")
        scanned = reconciler.scan()
        assert all(item["newly_published"] for item in scanned.published)

        channel_messages = bridge.channel_read(
            "kan-tasks", limit=100, include_own=True
        ) + bridge.channel_read("ops-tasks", limit=100, include_own=True)
        channel_events = {
            (message.metadata or {}).get("board_event") for message in channel_messages
        }
        expected = {event.event_key for event in scanned.events}
        assert expected <= channel_events

        dm_channel = "dm:agent-bob:board-bridge"
        dm_messages = bob.channel_read(dm_channel, limit=100, include_own=True)
        dm_events = {
            (message.metadata or {}).get("board_event") for message in dm_messages
        }
        assert any(event.change == "assignee" for event in scanned.events)
        assert any(event.change == "created" for event in scanned.events)
        assert dm_events

        channel_count = len(channel_messages)
        snapshot.write_text(snapshot_after_seed.read_text())
        replay = reconciler.scan()
        assert replay.published
        assert not any(item["newly_published"] for item in replay.published)
        replayed_messages = bridge.channel_read(
            "kan-tasks", limit=100, include_own=True
        ) + bridge.channel_read("ops-tasks", limit=100, include_own=True)
        assert len(replayed_messages) == channel_count

        steady = reconciler.scan()
        assert steady.events == []
        assert steady.published == []
    finally:
        server.shutdown()
        thread.join(5)


def test_main_refuses_missing_board_before_reading_env(
    tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.delenv("MANSIO_URL", raising=False)
    monkeypatch.delenv("MANSIO_USER_ID", raising=False)
    monkeypatch.delenv("MANSIO_TOKEN", raising=False)
    board = tmp_path / "missing.sqlite3"

    code = main(["--board-db", str(board), "--once"])

    assert code == 2
    assert not board.exists()


def _dump_board(path: Path) -> dict[str, list[tuple]]:
    with sqlite3.connect(path) as conn:
        return {
            table: conn.execute(f"SELECT * FROM {table} ORDER BY 1").fetchall()
            for table in ("projects", "retired_projects", "entries")
        }
