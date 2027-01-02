"""Unit tests for the Hub launcher's argv translation.

The Hub no longer parses or dispatches its own command line: it rewrites the
Hub command into the equivalent ``toolregistry-server`` command, resolves the
tool preset, and removes the Hub-only flags.  These tests cover that rewrite
without starting a server.
"""

from __future__ import annotations

import os
import sys
import types

import pytest

from toolregistry_hub.server import cli
from toolregistry_hub.server.registry import default_preset_path

PRESET = str(default_preset_path().resolve())


@pytest.fixture(autouse=True)
def _isolated_discovery(monkeypatch, tmp_path):
    """Run each test in an empty directory with no ``TOOLS_CONFIG``."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("TOOLS_CONFIG", raising=False)
    monkeypatch.delenv(cli.COMMAND_ENV, raising=False)


def _patch_cli(monkeypatch) -> dict:
    """Replace the server CLI and the banner with recorders."""
    calls: dict = {}

    class FakeCLI:
        def __init__(self, app=None):
            calls["app"] = app

        def main(self, args=None):
            calls["args"] = list(args)
            return 0

    monkeypatch.setattr(cli, "CLI", FakeCLI)
    monkeypatch.setattr(
        cli, "_print_hub_banner", lambda: calls.__setitem__("banner", True)
    )
    return calls


class TestTranslate:
    def test_openapi_uses_the_gateway(self):
        assert cli._translate("openapi", ["--port", "9000"]) == [
            "gateway",
            "--openapi",
            "--no-mcp",
            "--no-sse",
            "--port",
            "9000",
        ]

    @pytest.mark.parametrize("transport", ["streamable-http", "http"])
    def test_http_mcp_transports_use_the_gateway(self, transport):
        assert cli._translate("mcp", ["--transport", transport, "--port", "9"]) == [
            "gateway",
            "--mcp",
            "--no-openapi",
            "--no-sse",
            "--port",
            "9",
        ]

    def test_sse_uses_the_gateway(self):
        assert cli._translate("mcp", ["--transport=sse"]) == [
            "gateway",
            "--sse",
            "--no-openapi",
            "--no-mcp",
        ]

    def test_stdio_is_the_direct_mcp_server(self):
        assert cli._translate("mcp", ["--transport", "stdio"]) == [
            "mcp",
            "--transport",
            "stdio",
        ]

    def test_no_transport_defaults_to_stdio(self):
        assert cli._translate("mcp", []) == ["mcp", "--transport", "stdio"]

    def test_stdio_strips_backend(self):
        assert cli._translate("mcp", ["--backend", "httpserver"]) == [
            "mcp",
            "--transport",
            "stdio",
        ]
        assert cli._translate("mcp", ["--backend=httpserver", "--port", "9"]) == [
            "mcp",
            "--transport",
            "stdio",
            "--port",
            "9",
        ]

    def test_backend_survives_on_the_gateway(self):
        assert cli._translate("openapi", ["--backend", "httpserver"]) == [
            "gateway",
            "--openapi",
            "--no-mcp",
            "--no-sse",
            "--backend",
            "httpserver",
        ]

    @pytest.mark.parametrize("command", ["gateway", "local-hub", "hub-shim", "keys"])
    def test_other_commands_pass_through(self, command):
        assert cli._translate(command, ["--flag", "value"]) == [
            command,
            "--flag",
            "value",
        ]

    def test_unknown_transport_is_passed_through(self):
        assert cli._translate("mcp", ["--transport", "carrier-pigeon"]) == [
            "mcp",
            "--transport",
            "carrier-pigeon",
        ]


class TestConfigInjection:
    def test_packaged_preset_is_injected(self):
        assert cli._inject_config(["gateway", "--openapi"])[-2:] == [
            "--config",
            PRESET,
        ]

    def test_explicit_config_is_kept(self):
        argv = ["gateway", "--config", "mine.yaml"]
        assert cli._inject_config(argv) == argv

    def test_equals_form_is_kept(self):
        argv = ["gateway", "--config=mine.yaml"]
        assert cli._inject_config(argv) == argv

    def test_tools_config_env_wins(self, monkeypatch, tmp_path):
        path = tmp_path / "from-env.yaml"
        path.write_text("tools: []\n")
        monkeypatch.setenv("TOOLS_CONFIG", str(path))

        assert cli._inject_config(["gateway"])[-1] == str(path.resolve())

    def test_working_directory_config_is_discovered(self, tmp_path):
        path = tmp_path / "tools.yaml"
        path.write_text("tools: []\n")

        assert cli._inject_config(["gateway"])[-1] == str(path.resolve())

    def test_keys_gets_no_config(self):
        assert cli._inject_config(["keys", "list"]) == ["keys", "list"]

    def test_local_hub_gets_config(self):
        assert cli._inject_config(["local-hub", "run"])[-2] == "--config"


class TestHubFlags:
    def test_all_flags_are_stripped_and_collected(self):
        options = cli.HubOptions()
        kept = cli._strip_hub_flags(
            [
                "--no-tool-discovery",
                "--no-think-augment",
                "openapi",
                "--port",
                "9",
            ],
            options,
        )

        assert kept == ["openapi", "--port", "9"]
        assert options.enable_discovery is False
        assert options.enable_think is False

    def test_equals_form_and_defaults(self):
        options = cli.HubOptions()
        kept = cli._strip_hub_flags(
            ["mcp", "--tool-discovery", "--think-augment"],
            options,
        )

        assert kept == ["mcp"]
        assert options.enable_discovery is True
        assert options.enable_think is True

    def test_unset_flags_defer_to_the_config(self):
        options = cli.HubOptions()

        assert options.enable_discovery is None
        assert options.enable_think is None

    def test_gateway_admin_flags_are_forwarded(self):
        """The gateway owns the admin panel; its flags pass through."""
        options = cli.HubOptions()
        kept = cli._strip_hub_flags(
            ["--admin", "--admin-token-file", "/tmp/token", "openapi"],
            options,
        )

        assert kept == ["--admin", "--admin-token-file", "/tmp/token", "openapi"]

    def test_no_banner_is_recorded_and_stripped(self):
        options = cli.HubOptions()
        assert cli._strip_hub_flags(["--no-banner", "openapi"], options) == ["openapi"]
        assert options.no_banner is True


class TestMain:
    @staticmethod
    def _fake_cli(monkeypatch):
        return _patch_cli(monkeypatch)

    def test_openapi_is_forwarded_as_the_gateway(self, monkeypatch):
        calls = self._fake_cli(monkeypatch)

        cli.main(["openapi", "--port", "9000"])

        assert calls["args"][0] == "--no-banner"
        assert calls["args"][1:5] == [
            "gateway",
            "--openapi",
            "--no-mcp",
            "--no-sse",
        ]
        assert calls["args"][-2:] == ["--config", PRESET]
        assert calls["banner"] is True
        assert os.environ[cli.COMMAND_ENV] == cli.COMMAND_ENV_VALUE

    def test_hub_flags_reach_the_app(self, monkeypatch):
        calls = self._fake_cli(monkeypatch)

        cli.main(
            [
                "--no-think-augment",
                "--no-tool-discovery",
                "mcp",
            ]
        )

        app = calls["app"]
        assert app.enable_think is False
        assert app.enable_discovery is False

    def test_unset_hub_flags_leave_config_in_control(self, monkeypatch):
        calls = self._fake_cli(monkeypatch)

        cli.main(["mcp"])

        app = calls["app"]
        assert app.enable_think is None
        assert app.enable_discovery is None
        assert calls["args"][1:] == [
            "mcp",
            "--transport",
            "stdio",
            "--config",
            PRESET,
        ]

    def test_gateway_admin_flags_reach_the_gateway(self, monkeypatch):
        calls = self._fake_cli(monkeypatch)

        cli.main(["openapi", "--admin", "--admin-token-file", "/tmp/token"])

        args = calls["args"]
        assert args[:5] == [
            "--no-banner",
            "gateway",
            "--openapi",
            "--no-mcp",
            "--no-sse",
        ]
        assert args[5:9] == ["--admin", "--admin-token-file", "/tmp/token", "--config"]

    def test_no_banner_suppresses_the_hub_banner(self, monkeypatch):
        calls = self._fake_cli(monkeypatch)

        cli.main(["--no-banner", "openapi"])

        assert "banner" not in calls
        assert calls["args"][0] == "--no-banner"

    def test_help_does_not_print_the_banner(self, monkeypatch):
        calls = self._fake_cli(monkeypatch)

        cli.main(["openapi", "--help"])

        assert "banner" not in calls
        assert calls["args"][1:6] == [
            "gateway",
            "--openapi",
            "--no-mcp",
            "--no-sse",
            "--help",
        ]

    def test_version_prints_and_does_not_start_the_server(self, monkeypatch, capsys):
        monkeypatch.setattr(
            cli, "_get_version_string", lambda: "toolregistry-hub 9.9.9"
        )
        started: list[bool] = []

        class FakeCLI:
            def __init__(self, app=None):
                started.append(True)

        monkeypatch.setattr(cli, "CLI", FakeCLI)

        assert cli.main(["--version"]) is None
        assert "toolregistry-hub 9.9.9" in capsys.readouterr().out
        assert started == []

    def test_top_level_help_lists_commands_and_hub_flags(self, capsys):
        cli.main(["--help"])

        out = capsys.readouterr().out
        for token in (
            "openapi",
            "mcp",
            "gateway",
            "local-hub",
            "hub-shim",
            "keys",
            "--no-banner",
        ):
            assert token in out
        assert "--admin-port" not in out

    def test_no_arguments_prints_help(self, capsys):
        cli.main([])

        assert "usage: toolregistry-hub" in capsys.readouterr().out

    def test_help_before_the_command_prints_hub_help(self, monkeypatch, capsys):
        calls = self._fake_cli(monkeypatch)

        cli.main(["--help", "openapi"])

        assert "usage: toolregistry-hub" in capsys.readouterr().out
        assert "args" not in calls


class TestDetachedHubWarning:
    """The launcher warns when a detached hub will bypass the Hub app."""

    @staticmethod
    def _fake_server(monkeypatch, *, reads_command_env: bool) -> None:
        """Install a stand-in for the server's ``local_hub`` module."""
        name = "toolregistry_server.gateway.local_hub"
        module = types.ModuleType(name)
        if reads_command_env:
            module.HUB_COMMAND_ENV = cli.COMMAND_ENV
        monkeypatch.setitem(sys.modules, name, module)

    @pytest.mark.parametrize(
        ("argv", "warns"),
        [
            (["local-hub", "ensure"], True),
            (["local-hub", "--name", "h", "ensure"], True),
            (["local-hub"], False),
            (["local-hub", "run"], False),
            (["local-hub", "stop"], False),
            (["local-hub", "status"], False),
            (["local-hub", "--name", "ensure"], False),
            (["local-hub", "--idle-timeout", "ensure"], False),
            (["local-hub", "--keys-db", "ensure"], False),
            (["local-hub", "--admin-token", "ensure"], False),
            (["local-hub", "--admin-token-file", "ensure"], False),
            (["local-hub", "--openapi-path", "ensure"], False),
            (["local-hub", "--mcp-path", "ensure"], False),
            (["local-hub", "--sse-path", "ensure"], False),
            (["local-hub", "--admin-path", "ensure"], False),
            (["local-hub", "--regex-budget", "ensure"], False),
            (["local-hub", "--tools-list-ttl-ms", "ensure"], False),
            (["local-hub", "--tools-list-cache-scope", "ensure"], False),
            (["local-hub", "--stream-max-body-size", "ensure"], False),
            (["local-hub", "--connectivity", "ensure"], False),
            (["local-hub", "--cf-token", "ensure"], False),
            (["local-hub", "--cf-token-file", "ensure"], False),
            (["local-hub", "--cf-hostname", "ensure"], False),
            (["local-hub", "--cf-timeout", "ensure"], False),
            (["local-hub", "--cf-proxy", "ensure"], False),
            (["local-hub", "--cloudflared-bin", "ensure"], False),
            (["local-hub", "--reverse-listen", "ensure"], False),
            (["local-hub", "--public-origin", "ensure"], False),
            (["local-hub", "--admin-token", "tok", "ensure"], True),
            (["local-hub", "--admin-token", "run", "ensure"], True),
            (["local-hub", "--admin-token=ensure"], False),
            (["local-hub", "--json", "ensure"], True),
            (["hub-shim"], True),
            (["hub-shim", "--no-spawn"], False),
            (["openapi"], False),
        ],
    )
    def test_warning_follows_the_spawn_path(self, monkeypatch, capsys, argv, warns):
        _patch_cli(monkeypatch)
        self._fake_server(monkeypatch, reads_command_env=False)

        cli.main(argv)

        assert (cli.DETACHED_HUB_WARNING in capsys.readouterr().err) is warns

    def test_no_warning_when_the_server_reads_the_variable(self, monkeypatch, capsys):
        _patch_cli(monkeypatch)
        self._fake_server(monkeypatch, reads_command_env=True)

        cli.main(["local-hub", "ensure"])

        assert capsys.readouterr().err == ""

    def test_the_warning_is_one_line_on_stderr(self, monkeypatch, capsys):
        _patch_cli(monkeypatch)
        self._fake_server(monkeypatch, reads_command_env=False)

        cli.main(["local-hub", "ensure"])

        lines = [line for line in capsys.readouterr().err.splitlines() if line]
        assert len(lines) == 1
        assert lines[0] == f"toolregistry-hub: warning: {cli.DETACHED_HUB_WARNING}"

    def test_value_options_match_the_server_parser(self):
        """A new server option must not be read as the local-hub action."""
        import argparse

        from toolregistry_server.cli import CLI as ServerCLI

        parser = ServerCLI().create_parser()
        local_hub = None
        for action in parser._actions:
            if isinstance(action, argparse._SubParsersAction):
                local_hub = action.choices["local-hub"]
                break
        assert local_hub is not None
        expected = {
            option
            for action in local_hub._actions
            if action.nargs != 0
            for option in action.option_strings
        }
        assert cli._local_hub_value_options() == expected
        for option in expected:
            assert cli._local_hub_action([option, "ensure"]) == "run"
            assert cli._local_hub_action([option, "value", "ensure"]) == "ensure"
