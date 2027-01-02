"""Test central registry functionality."""

import dataclasses
import os
import re
import sys
import tempfile
import unittest
from unittest.mock import patch

# Add the src directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from toolregistry.tools.tool import ToolMetadata, ToolTag

from toolregistry_hub.server import registry as registry_module
from toolregistry_hub.server.registry import build_registry, get_registry

#: Whether the installed core has the execution-hint fields.
_HAS_HINTS = any(f.name == "read_only_hint" for f in dataclasses.fields(ToolMetadata))


class TestBuildRegistry(unittest.TestCase):
    """Test cases for build_registry function."""

    def test_build_registry_succeeds_without_env_vars(self):
        """Test that build_registry succeeds even without any environment variables."""
        env_vars_to_clear = [
            "BRAVE_API_KEY",
            "TAVILY_API_KEY",
            "SEARXNG_URL",
            "BRIGHTDATA_API_KEY",
            "SCRAPELESS_API_KEY",
        ]
        with patch.dict(os.environ, {}, clear=True):
            for var in env_vars_to_clear:
                os.environ.pop(var, None)

            reg = build_registry()
            self.assertIsNotNone(reg)
            self.assertGreater(len(reg._tools), 0)

    def test_build_registry_has_core_tools(self):
        """Test that build_registry registers core tools."""
        reg = build_registry()
        tool_names = list(reg._tools.keys())

        calc_tools = [t for t in tool_names if t.startswith("calc")]
        self.assertGreater(len(calc_tools), 0, "Calculator tools should be registered")

        dt_tools = [t for t in tool_names if t.startswith("datetime")]
        self.assertGreater(len(dt_tools), 0, "DateTime tools should be registered")

    def test_polyseek_tools_disabled_without_env(self):
        """Test that websearch tools are auto-disabled when env vars are missing."""
        env_vars_to_clear = [
            "BRAVE_API_KEY",
            "TAVILY_API_KEY",
            "SEARXNG_URL",
            "BRIGHTDATA_API_KEY",
            "SCRAPELESS_API_KEY",
        ]
        with patch.dict(os.environ, {}, clear=True):
            for var in env_vars_to_clear:
                os.environ.pop(var, None)

            reg = build_registry()

            brave_tools = [t for t in reg._tools if reg._tools[t].namespace == "brave"]
            for tool_name in brave_tools:
                self.assertFalse(
                    reg.is_enabled(tool_name),
                    f"Tool {tool_name} should be disabled without BRAVE_API_KEY",
                )

            searxng_tools = [
                t for t in reg._tools if reg._tools[t].namespace == "searxng"
            ]
            for tool_name in searxng_tools:
                self.assertFalse(
                    reg.is_enabled(tool_name),
                    f"Tool {tool_name} should be disabled without SEARXNG_URL",
                )

    def test_unified_websearch_enabled_with_env(self):
        """Test that unified websearch is enabled when at least one engine has keys."""
        with patch.dict(os.environ, {"BRAVE_API_KEY": "test-key-for-brave"}):
            reg = build_registry()

            ws_tools = [t for t in reg._tools if reg._tools[t].namespace == "web"]
            self.assertGreater(len(ws_tools), 0)
            for tool_name in ws_tools:
                self.assertTrue(
                    reg.is_enabled(tool_name),
                    f"Tool {tool_name} should be enabled with BRAVE_API_KEY set",
                )

    def test_individual_search_providers_not_registered(self):
        """Individual search providers are no longer registered as separate tools."""
        with patch.dict(os.environ, {"BRAVE_API_KEY": "test-key"}):
            reg = build_registry()

            for ns in (
                "brave",
                "tavily",
                "searxng",
                "brightdata",
                "scrapeless",
                "serper",
            ):
                tools = [t for t in reg._tools if reg._tools[t].namespace == ns]
                self.assertEqual(
                    len(tools),
                    0,
                    f"Individual provider namespace {ns} should not be registered",
                )

    def test_core_tools_always_enabled(self):
        """Test that core tools (without env requirements) are always enabled."""
        reg = build_registry()

        calc_tools = [t for t in reg._tools if reg._tools[t].namespace == "calculator"]
        for tool_name in calc_tools:
            self.assertTrue(
                reg.is_enabled(tool_name),
                f"Core tool {tool_name} should always be enabled",
            )


class TestBuildRegistryWithToolsConfig(unittest.TestCase):
    """Test cases for build_registry with a JSONC/YAML config file."""

    def test_config_driven_tool_list(self):
        """Test that build_registry uses tools from config file (server format)."""
        config_content = """\
tools:
  - type: python
    class: toolregistry_hub.calculator.Calculator
    namespace: calculator
  - type: python
    class: toolregistry_hub.datetime_utils.DateTime
    namespace: datetime
"""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            f.write(config_content)
            config_path = f.name

        try:
            reg = build_registry(tools_config_path=config_path)
            namespaces = {
                tool.namespace for tool in reg._tools.values() if tool.namespace
            }
            self.assertIn("calculator", namespaces)
            self.assertIn("datetime", namespaces)
            self.assertNotIn("web", namespaces)
            self.assertNotIn("brave", namespaces)
        finally:
            os.unlink(config_path)

    def test_config_without_tools_uses_defaults(self):
        """Test that build_registry uses defaults when tools field is absent."""
        config_content = "mode: denylist\ndisabled: []\n"
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            f.write(config_content)
            config_path = f.name

        try:
            reg = build_registry(tools_config_path=config_path)
            namespaces = {
                tool.namespace for tool in reg._tools.values() if tool.namespace
            }
            self.assertIn("calculator", namespaces)
            self.assertIn("datetime", namespaces)
            self.assertIn("web", namespaces)
        finally:
            os.unlink(config_path)

    def test_config_with_invalid_class_skips_tool(self):
        """Test that invalid class paths are skipped gracefully."""
        config_content = """\
tools:
  - type: python
    class: toolregistry_hub.calculator.Calculator
    namespace: calculator
  - type: python
    class: nonexistent.module.FakeClass
    namespace: fake
"""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            f.write(config_content)
            config_path = f.name

        try:
            reg = build_registry(tools_config_path=config_path)
            namespaces = {
                tool.namespace for tool in reg._tools.values() if tool.namespace
            }
            self.assertIn("calculator", namespaces)
            self.assertNotIn("fake", namespaces)
        finally:
            os.unlink(config_path)


class TestToolMetadataAndDiscovery(unittest.TestCase):
    """Test cases for tool metadata, discovery, and think-augment features."""

    def test_tool_metadata_tags_applied(self):
        """Test that ToolTag metadata is applied to registered tools."""
        reg = build_registry(enable_discovery=False)

        calc_tools = [t for t in reg._tools.values() if t.namespace == "calculator"]
        for tool in calc_tools:
            self.assertIn(ToolTag.READ_ONLY, tool.metadata.tags)

        bash_tools = [t for t in reg._tools.values() if t.namespace == "bash"]
        for tool in bash_tools:
            self.assertIn(ToolTag.DESTRUCTIVE, tool.metadata.tags)
            self.assertIn(ToolTag.PRIVILEGED, tool.metadata.tags)

        fileops_tools = {
            t.name: t for t in reg._tools.values() if t.namespace == "file_ops"
        }
        read = fileops_tools["file_ops-read"]
        self.assertIn(ToolTag.FILE_SYSTEM, read.metadata.tags)
        self.assertIn(ToolTag.READ_ONLY, read.metadata.tags)
        self.assertNotIn(ToolTag.DESTRUCTIVE, read.metadata.tags)
        for name in ("file_ops-edit", "file_ops-write"):
            tool = fileops_tools[name]
            self.assertIn(ToolTag.FILE_SYSTEM, tool.metadata.tags)
            self.assertIn(ToolTag.DESTRUCTIVE, tool.metadata.tags)
        for name in (
            "file_ops-apply_patch",
            "file_ops-write_chunk",
            "file_ops-copy",
            "file_ops-move",
            "file_ops-delete",
        ):
            tool = fileops_tools[name]
            self.assertIn(ToolTag.FILE_SYSTEM, tool.metadata.tags)
            self.assertIn(ToolTag.DESTRUCTIVE, tool.metadata.tags)
            self.assertNotIn(ToolTag.READ_ONLY, tool.metadata.tags)
        for name in ("file_ops-stat", "file_ops-read_chunk"):
            tool = fileops_tools[name]
            self.assertIn(ToolTag.FILE_SYSTEM, tool.metadata.tags)
            self.assertIn(ToolTag.READ_ONLY, tool.metadata.tags)
            self.assertNotIn(ToolTag.DESTRUCTIVE, tool.metadata.tags)

    def test_read_only_tools_never_carry_destructive_tag(self):
        """A tool declared read-only must not also carry the DESTRUCTIVE tag."""
        reg = build_registry(enable_discovery=False)
        offenders = [
            tool.name
            for tool in reg._tools.values()
            if tool.metadata.read_only_hint is True
            and ToolTag.DESTRUCTIVE in tool.metadata.tags
        ]
        self.assertEqual(offenders, [])

    def test_namespace_preset_keeps_method_tags(self):
        """Namespace-level tags must not replace method-level declarations."""
        preset = registry_module.load_default_preset()
        self.assertEqual(
            {source.namespace: source.tags for source in preset.tools if source.tags},
            {},
        )

        reg = build_registry(enable_discovery=False)
        expected = {
            "file_ops-read": {ToolTag.READ_ONLY, ToolTag.FILE_SYSTEM},
            "file_ops-edit": {ToolTag.DESTRUCTIVE, ToolTag.FILE_SYSTEM},
            "file_ops-write": {ToolTag.DESTRUCTIVE, ToolTag.FILE_SYSTEM},
            "file_ops-apply_patch": {ToolTag.DESTRUCTIVE, ToolTag.FILE_SYSTEM},
            "file_ops-stat": {ToolTag.READ_ONLY, ToolTag.FILE_SYSTEM},
            "file_ops-read_chunk": {ToolTag.READ_ONLY, ToolTag.FILE_SYSTEM},
            "file_ops-write_chunk": {ToolTag.DESTRUCTIVE, ToolTag.FILE_SYSTEM},
            "file_ops-copy": {ToolTag.DESTRUCTIVE, ToolTag.FILE_SYSTEM},
            "file_ops-move": {ToolTag.DESTRUCTIVE, ToolTag.FILE_SYSTEM},
            "file_ops-delete": {ToolTag.DESTRUCTIVE, ToolTag.FILE_SYSTEM},
            "bash-execute": {ToolTag.DESTRUCTIVE, ToolTag.PRIVILEGED},
            "cron-list": {ToolTag.READ_ONLY},
            "cron-create": {ToolTag.PRIVILEGED},
            "board-list_entries": {ToolTag.READ_ONLY},
            "board-delete_entry": {ToolTag.DESTRUCTIVE},
            "web-list_engines": {ToolTag.READ_ONLY},
            "academics-list_engines": {ToolTag.READ_ONLY},
        }
        for name, tags in expected.items():
            self.assertEqual(reg._tools[name].metadata.tags, tags, name)

    def test_remote_profile_serves_board_and_drops_local_shell(self):
        from toolregistry_server import PROFILE_DISABLE_REASON

        with patch.dict(os.environ, {"BRAVE_API_KEY": "test-key"}, clear=True):
            reg = build_registry(enable_discovery=False, profile="remote")

        for name in (
            "board-list_projects",
            "board-list_entries",
            "board-view",
            "board-get_entry",
            "board-create_entry",
            "web-search",
        ):
            self.assertTrue(reg.is_enabled(name), name)
        for name in (
            "board-delete_entry",
            "board-archive_project",
            "bash-execute",
            "file_ops-read",
            "cron-create",
        ):
            self.assertFalse(reg.is_enabled(name), name)
            self.assertEqual(reg.get_disable_reason(name), PROFILE_DISABLE_REASON, name)

    def test_local_profile_disables_network_tools(self):
        from toolregistry_server import PROFILE_DISABLE_REASON

        with patch.dict(os.environ, {"BRAVE_API_KEY": "test-key"}, clear=True):
            reg = build_registry(enable_discovery=False, profile="local")

        for name in (
            "web-search",
            "web-fetch_content",
            "academics-search",
            "weather-get_current",
        ):
            self.assertFalse(reg.is_enabled(name), name)
            self.assertEqual(reg.get_disable_reason(name), PROFILE_DISABLE_REASON, name)
        for name in ("bash-execute", "file_ops-read", "board-list_entries"):
            self.assertTrue(reg.is_enabled(name), name)

    def test_deferred_tools_marked(self):
        """A namespace whose declarations set defer is deferred as a whole."""
        reg = build_registry(enable_discovery=False)

        deferred_namespaces = {
            "calculator",
            "reader",
            "fs",
            "bash",
            "cron",
            "board",
            "unit_converter",
            "weather",
        }
        for tool in reg._tools.values():
            if tool.namespace in deferred_namespaces:
                self.assertTrue(
                    tool.metadata.defer,
                    f"Tool in namespace {tool.namespace} should be deferred",
                )
        for name in (
            "file_ops-stat",
            "file_ops-read_chunk",
            "file_ops-write_chunk",
            "file_ops-copy",
            "file_ops-move",
            "file_ops-delete",
        ):
            self.assertTrue(reg._tools[name].metadata.defer, name)
        for name in (
            "file_ops-read",
            "file_ops-edit",
            "file_ops-write",
            "file_ops-apply_patch",
        ):
            self.assertFalse(reg._tools[name].metadata.defer, name)

    def test_primary_tools_not_deferred(self):
        """Test that primary tools (always visible to LLM) are not deferred."""
        reg = build_registry(enable_discovery=False)

        primary_tools = {
            "datetime-now",
            "think-think",
            "web-fetch_content",
            "web-search",
        }
        for name in primary_tools:
            if name in reg._tools:
                self.assertFalse(
                    reg._tools[name].metadata.defer,
                    f"Primary tool {name} should not be deferred",
                )

    def test_secondary_tools_deferred(self):
        """Test that secondary tools (calculator, weather) are deferred."""
        reg = build_registry(enable_discovery=False)

        deferred_namespaces = {"calculator", "weather"}
        for tool in reg._tools.values():
            if tool.namespace in deferred_namespaces:
                self.assertTrue(
                    tool.metadata.defer,
                    f"Secondary tool in namespace {tool.namespace} should be deferred",
                )

    def test_discovery_enabled(self):
        """Test that enable_discovery=True registers discover_tools and call_deferred."""
        reg = build_registry(enable_discovery=True)
        self.assertIn("discover_tools", reg._tools)
        self.assertIn("call_deferred", reg._tools)

    def test_discovery_disabled(self):
        """Test that enable_discovery=False does not register discover_tools or call_deferred."""
        reg = build_registry(enable_discovery=False)
        self.assertNotIn("discover_tools", reg._tools)
        self.assertNotIn("call_deferred", reg._tools)

    def test_discovery_stays_disabled_after_a_deferred_tool_is_registered(self):
        """A late deferred tool must not auto-start discovery.

        Core 0.20 defaults discovery mode to ``auto`` and starts it from a
        change callback when the first deferred tool appears.  A reload
        registers such tools, so the flag must pin the mode off at build.
        """
        from toolregistry import Tool
        from toolregistry.tools.tool import ToolMetadata

        reg = build_registry(enable_discovery=False)

        def late_tool() -> str:
            """A tool registered after the build."""
            return "ok"

        reg.register(Tool.from_function(late_tool, metadata=ToolMetadata(defer=True)))
        self.assertNotIn("discover_tools", reg._tools)
        self.assertNotIn("call_deferred", reg._tools)

    def test_think_augment_enabled(self):
        """Test that enable_think=True activates think-augmented calling."""
        reg = build_registry(enable_discovery=False, enable_think=True)
        self.assertTrue(reg._think_augment)

    def test_think_augment_disabled(self):
        """Test that enable_think=False deactivates think-augmented calling."""
        reg = build_registry(enable_discovery=False, enable_think=False)
        self.assertFalse(reg._think_augment)


class TestClientSafeNames(unittest.TestCase):
    """Tool names must survive provider name constraints (#186)."""

    # OpenAI/Anthropic function names and the MCP "Tool Names" recommendation.
    CLIENT_SAFE = re.compile(r"^[A-Za-z0-9_.-]{1,64}$")

    def test_every_registered_name_is_client_safe_and_unique(self):
        with patch.dict(os.environ, {}, clear=True):
            reg = build_registry()
        names = reg.list_tools(include_disabled=True)
        self.assertEqual(names, list(dict.fromkeys(names)))
        unsafe = [n for n in names if not self.CLIENT_SAFE.match(n)]
        self.assertEqual(unsafe, [])

    def test_no_namespace_contains_a_slash(self):
        for source in registry_module.load_default_preset().tools:
            self.assertNotIn("/", source.namespace or "")

    def test_renamed_tools_keep_their_meaning(self):
        with patch.dict(os.environ, {}, clear=True):
            reg = build_registry()
        names = set(reg.list_tools(include_disabled=True))
        self.assertLessEqual(
            {
                "web-search",
                "web-list_engines",
                "web-fetch_content",
                "fs-glob",
                "fs-grep",
                "fs-tree",
                "fs-info",
            },
            names,
        )

    def test_shipped_config_namespaces_are_flat(self):
        config = (
            os.path.join(os.path.dirname(__file__), "..", "src", "toolregistry_hub")
            + "/data/tools.yaml"
        )
        with open(config, encoding="utf-8") as handle:
            text = handle.read()
        self.assertNotIn("namespace: web/", text)
        self.assertNotIn("namespace: fs/", text)


class TestDefaultPreset(unittest.TestCase):
    """``data/tools.yaml`` is the only source of the default tool set."""

    def test_the_default_registry_serves_exactly_the_preset(self):
        """Register no tool the preset does not declare, and drop none it has."""
        from toolregistry import ToolRegistry
        from toolregistry_server.registry_builder import register_python_source

        default = build_registry(enable_discovery=False)

        declared = ToolRegistry()
        # Core's default "auto" mode adds discover_tools/call_deferred as soon
        # as a deferred tool registers; pin it off so only preset tools are
        # compared.
        declared.set_tool_discovery_mode("off")
        for source in registry_module.load_default_preset().tools:
            register_python_source(declared, source)

        self.assertEqual(set(declared._tools), set(default._tools))

    def test_the_preset_is_memory_only(self):
        """A runtime source change must not rewrite the packaged file."""
        config = registry_module.load_default_preset()
        self.assertEqual(config.source, "")
        self.assertTrue(config.tools)


class TestGetRegistry(unittest.TestCase):
    """Test cases for get_registry singleton function."""

    def setUp(self):
        """Reset the singleton before each test."""
        registry_module._registry = None

    def tearDown(self):
        """Reset the singleton after each test."""
        registry_module._registry = None

    def test_get_registry_returns_registry(self):
        """Test that get_registry returns a ToolRegistry instance."""
        reg = get_registry()
        self.assertIsNotNone(reg)

    def test_get_registry_returns_singleton(self):
        """Test that get_registry returns the same instance on multiple calls."""
        reg1 = get_registry()
        reg2 = get_registry()
        self.assertIs(reg1, reg2)


@unittest.skipUnless(
    _HAS_HINTS,
    "installed toolregistry predates execution hints",
)
class TestToolAnnotations(unittest.TestCase):
    """Hints and titles for the tools the hub itself builds.

    Built with ``enable_discovery=False``, so this covers the hub's own tool
    set. The core's ``discover_tools`` / ``call_deferred`` proxies are not
    annotated: ``discover_tools`` is a pure lookup and could claim read-only,
    while ``call_deferred`` cannot make a claim because its effect is
    whatever the target tool does. Both are a #280 follow-up.
    """

    @classmethod
    def setUpClass(cls):
        cls.registry = build_registry(enable_discovery=False, enable_think=False)

    def _tool(self, name):
        return self.registry._tools[name]

    def test_every_tool_declares_read_only_hint(self):
        """A missing readOnlyHint makes hosts prompt for read-only tools.

        Scope: every tool this registry builds (discovery disabled).
        """
        missing = [
            tool.name
            for tool in self.registry._tools.values()
            if "read_only_hint" not in tool.execution_hints
        ]
        self.assertEqual(missing, [])

    def test_read_only_tools(self):
        for name in (
            "datetime-now",
            "weather-get_current",
            "web-search",
            "academics-search",
            "reader-read",
            "fs-grep",
            "think-think",
            "calculator-evaluate",
        ):
            hints = self._tool(name).execution_hints
            self.assertIs(hints["read_only_hint"], True, name)
            self.assertIs(hints["destructive_hint"], False, name)

    def test_write_and_destructive_tools(self):
        bash = self._tool("bash-execute").execution_hints
        self.assertIs(bash["read_only_hint"], False)
        self.assertIs(bash["destructive_hint"], True)

        write = self._tool("file_ops-write").execution_hints
        self.assertIs(write["read_only_hint"], False)
        self.assertIs(write["destructive_hint"], True)
        self.assertIs(write["idempotent_hint"], False)

        edit = self._tool("file_ops-edit").execution_hints
        self.assertIs(edit["read_only_hint"], False)
        self.assertIs(edit["destructive_hint"], True)

        for name in (
            "file_ops-apply_patch",
            "file_ops-write_chunk",
            "file_ops-copy",
            "file_ops-move",
            "file_ops-delete",
        ):
            hints = self._tool(name).execution_hints
            self.assertIs(hints["read_only_hint"], False, name)
            self.assertIs(hints["destructive_hint"], True, name)
            self.assertIs(hints["idempotent_hint"], False, name)
            self.assertIs(hints["open_world_hint"], False, name)

        for name in ("file_ops-stat", "file_ops-read_chunk"):
            hints = self._tool(name).execution_hints
            self.assertIs(hints["read_only_hint"], True, name)
            self.assertIs(hints["destructive_hint"], False, name)
            self.assertIs(hints["idempotent_hint"], True, name)
            self.assertIs(hints["open_world_hint"], False, name)

        # Reading a file is not destructive, even though the namespace is.
        read = self._tool("file_ops-read").execution_hints
        self.assertIs(read["read_only_hint"], True)
        self.assertIs(read["destructive_hint"], False)

        cron_list = self._tool("cron-list").execution_hints
        self.assertIs(cron_list["read_only_hint"], True)
        cron_delete = self._tool("cron-delete").execution_hints
        self.assertIs(cron_delete["destructive_hint"], True)

    def test_open_world_hint(self):
        for name in ("web-search", "weather-get_current", "bash-execute"):
            self.assertIs(
                self._tool(name).execution_hints["open_world_hint"], True, name
            )
        for name in (
            "datetime-now",
            "file_ops-read",
            "cron-list",
            # Enumerating configured engines is a local read.
            "web-list_engines",
            "academics-list_engines",
        ):
            self.assertIs(
                self._tool(name).execution_hints["open_world_hint"], False, name
            )

    def test_bash_execute_locality_and_search_hint(self):
        meta = self._tool("bash-execute").metadata
        self.assertEqual(meta.locality, "local")
        self.assertEqual(
            meta.search_hint,
            "shell bash terminal command line pipeline script python heredoc "
            "process execute background job",
        )

    def test_titles(self):
        self.assertEqual(
            self._tool("datetime-now").metadata.title, "Current Date and Time"
        )
        self.assertEqual(
            self._tool("bash-execute").metadata.title, "Execute Shell Command"
        )
        self.assertEqual(self._tool("web-search").metadata.title, "Web Search")


if __name__ == "__main__":
    unittest.main()
