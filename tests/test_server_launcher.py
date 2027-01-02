"""Launcher tests for the server-owned source manager and gateway.

Server 0.14.0 is the floor, so the runtime source manager, the gateway and
the registry config policy are always present.  These tests run in the default
matrix and against the server floor; the Hub keeps no watcher, no source diff
and no provider-specific registry hook of its own.
"""

from __future__ import annotations

import importlib.util
import json
import time
from collections.abc import Callable

import pytest
from toolregistry_server.source_manager import (  # noqa: E402
    ConfigWatcher as ServerConfigWatcher,
)
from toolregistry_server.source_manager import SourceManager  # noqa: E402

from toolregistry_hub.server.app import create_app  # noqa: E402

TOOLS = [
    {
        "class": "toolregistry_hub.calculator.Calculator",
        "namespace": "calculator",
    },
    {
        "class": "toolregistry_hub.datetime_utils.DateTime",
        "namespace": "datetime",
    },
]


@pytest.fixture()
def config_path(tmp_path):
    path = tmp_path / "tools.jsonc"
    path.write_text(json.dumps({"tools": TOOLS}))
    return path


def _wait_for(predicate: Callable[[], bool], timeout: float = 20.0) -> None:
    """Poll *predicate* until it is true, or fail the test."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(0.1)
    pytest.fail("condition was not met before the timeout")


class TestSourceManagerOwnsRegistration:
    def test_prepare_registry_uses_the_server_manager(self, config_path) -> None:
        app = create_app(enable_discovery=False)
        registry = app.prepare_registry(config_path=str(config_path))

        assert isinstance(app.source_manager, SourceManager)
        assert app.source_manager.config_path == str(config_path)
        records = app.source_manager.to_dicts()
        assert len(records) == 2
        names = {name for record in records for name in record["names"]}
        assert "calculator-evaluate" in names
        assert "datetime-now" in names

        # Each method's ``@tool_metadata`` declaration reaches the tool the
        # manager registered; the core applies it in ``Tool.from_function``.
        assert registry.get_tool("calculator-evaluate").metadata.defer is True
        assert registry.get_tool("datetime-now").metadata.title
        schema = registry.get_tool("datetime-convert_timezone").metadata.extra.get(
            "output_schema"
        )
        assert schema and schema["type"] == "object"

    def test_mutations_go_through_the_manager(self, config_path) -> None:
        from toolregistry.config import PythonSource

        app = create_app(enable_discovery=False)
        app.prepare_registry(config_path=str(config_path))
        manager = app.source_manager

        result = manager.add(
            PythonSource(
                class_path="toolregistry_hub.think_tool.ThinkTool",
                namespace="think",
            )
        )
        assert result.persisted is True
        assert manager.registry.get_tool("think-think") is not None

        source_id = result.entry.to_dict()["id"]
        manager.remove(source_id)
        assert manager.registry.get_tool("think-think") is None

    def test_server_unconfigured_hook_is_installed(self, config_path) -> None:
        from toolregistry_server import unconfigured_tool_hook

        app = create_app(enable_discovery=False)
        app.prepare_registry(config_path=str(config_path))

        hooks = app.source_manager.registry._post_register_hooks
        assert unconfigured_tool_hook in hooks


class TestGatewayAdmin:
    """Server 0.13+ hosts the admin panel as a gateway frontend."""

    def test_admin_flags_enable_the_gateway_frontend(self, config_path) -> None:
        app = create_app(enable_discovery=False)
        gateway = app.create_gateway(
            config_path=str(config_path),
            host="127.0.0.1",
            admin_enabled=True,
            admin_token="operator-secret",
        )
        frontends = {record["name"]: record for record in gateway.list_frontends()}
        assert frontends["admin"]["enabled"] is True
        assert frontends["admin"]["path"] == "/admin"

    def test_admin_frontend_requires_an_operator_token(self, config_path) -> None:
        app = create_app(enable_discovery=False)
        with pytest.raises(ValueError, match="operator token"):
            app.create_gateway(
                config_path=str(config_path),
                admin_enabled=True,
            )


class TestServerWatcher:
    def test_the_server_watcher_runs(self, config_path) -> None:
        app = create_app(enable_discovery=False)
        app.create_gateway(
            config_path=str(config_path),
            config_reload=True,
        )
        try:
            watcher = app.config_watcher
            assert isinstance(watcher, ServerConfigWatcher)
            assert watcher.manager is app.source_manager
        finally:
            app.stop_config_watcher()

    def test_a_config_edit_reaches_the_live_registry(self, config_path) -> None:
        """--config-reload is the server watcher: an edit must reach the
        registry the gateway serves, with no restart."""
        app = create_app(enable_discovery=False)
        app.create_gateway(
            config_path=str(config_path),
            config_reload=True,
        )
        try:
            registry = app.source_manager.registry
            assert registry.get_tool("calculator-evaluate") is not None
            assert registry.get_tool("think-think") is None

            config_path.write_text(
                json.dumps(
                    {
                        "tools": TOOLS
                        + [
                            {
                                "class": "toolregistry_hub.think_tool.ThinkTool",
                                "namespace": "think",
                            }
                        ]
                    }
                )
            )

            _wait_for(lambda: registry.get_tool("think-think") is not None)
            assert registry.is_enabled("think-think")
        finally:
            app.stop_config_watcher()

    def test_the_hub_ships_no_watcher_or_diff(self) -> None:
        """--config-reload delegates to the server; the Hub keeps no copy."""
        assert importlib.util.find_spec("toolregistry_hub.server.hot_reload") is None


class TestProfile:
    def test_profile_filters_startup_tools(self, tmp_path) -> None:
        """The manager does not filter startup sources; the launcher must."""
        from toolregistry_server import PROFILE_DISABLE_REASON

        path = tmp_path / "tools.jsonc"
        path.write_text(
            json.dumps(
                {
                    "tools": [
                        {
                            "class": "toolregistry_hub.file_ops.FileOps",
                            "namespace": "file_ops",
                        },
                        {
                            "class": "toolregistry_hub.calculator.Calculator",
                            "namespace": "calculator",
                        },
                    ]
                }
            )
        )
        app = create_app(enable_discovery=False)
        registry = app.prepare_registry(
            config_path=str(path),
            profile="remote",
        )

        assert registry.get_disable_reason("file_ops-read") == PROFILE_DISABLE_REASON
        assert registry.is_enabled("calculator-evaluate")
        # Later diffs are filtered by the manager itself.
        assert app.source_manager.profile == "remote"


class TestServerConfigKey:
    """The server dispatch names the config ``config_path``."""

    def test_prepare_registry_accepts_config_path(self, config_path) -> None:
        app = create_app(enable_discovery=False)
        registry = app.prepare_registry(config_path=str(config_path))

        assert registry.get_tool("calculator-evaluate") is not None
        assert app.source_manager.config_path == str(config_path)

    def test_constructor_flags_apply_when_kwargs_omit_them(self, config_path) -> None:
        app = create_app(enable_discovery=False, enable_think=False)
        registry = app.prepare_registry(config_path=str(config_path))

        assert registry.get_tool("calculator-evaluate") is not None
        assert registry._think_augment is False
        assert "discover_tools" not in registry.list_tools(include_disabled=True)

    def test_config_fields_apply_when_flags_omit_them(self, tmp_path) -> None:
        path = tmp_path / "tools.jsonc"
        path.write_text(
            json.dumps(
                {
                    "think_augment": True,
                    "tool_discovery": False,
                    "tools": TOOLS,
                }
            )
        )
        app = create_app()
        registry = app.prepare_registry(config_path=str(path))

        assert registry._think_augment is True
        assert registry.tool_discovery_mode == "off"
        assert "discover_tools" not in registry.list_tools(include_disabled=True)

    def test_the_injected_preset_stays_memory_only(self) -> None:
        from toolregistry_hub.server.registry import default_preset_path

        app = create_app(enable_discovery=False)
        registry = app.prepare_registry(config_path=str(default_preset_path()))

        assert registry.get_tool("calculator-evaluate") is not None
        # The launcher injects the packaged preset as --config; it must not
        # become a writable user config inside the installed package.
        assert app.source_manager.config_path is None


class TestPresetRegistryPolicy:
    """The preset carries the Hub registry policy as config fields."""

    def test_preset_sets_think_and_discovery(self) -> None:
        from toolregistry_hub.server.registry import load_default_preset

        preset = load_default_preset()
        assert preset.think_augment is True
        assert preset.tool_discovery is True

    def test_plain_server_app_matches_the_hub_registry(self) -> None:
        """Route B: pure server + preset yields the Hub registry policy."""
        from toolregistry_server.app import App

        from toolregistry_hub.server.registry import (
            build_hub_registry,
            default_preset_path,
        )

        server_registry = App().prepare_registry(config_path=str(default_preset_path()))
        hub_registry, _ = build_hub_registry()

        server_names = server_registry.list_tools(include_disabled=True)
        hub_names = hub_registry.list_tools(include_disabled=True)
        assert set(server_names) == set(hub_names)
        for name in sorted(server_names):
            assert server_registry.is_enabled(name) == hub_registry.is_enabled(name), (
                name
            )
            assert server_registry.get_disable_reason(
                name
            ) == hub_registry.get_disable_reason(name), name
        assert server_registry._think_augment is True
        assert hub_registry._think_augment is True
        assert server_registry.tool_discovery_mode == "on"
        assert hub_registry.tool_discovery_mode == "on"
        assert server_registry.get_schemas() == hub_registry.get_schemas()

    def test_preset_discovery_can_be_disabled_by_flag(self) -> None:
        from toolregistry_hub.server.registry import build_registry

        registry = build_registry(enable_discovery=False)

        assert registry.tool_discovery_mode == "off"
        assert "discover_tools" not in registry.list_tools(include_disabled=True)
