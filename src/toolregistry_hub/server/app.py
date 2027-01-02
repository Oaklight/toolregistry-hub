"""Hub server application wrapper around :class:`toolregistry_server.App`.

The Hub no longer owns registry policy.  The packaged preset
(``data/tools.yaml``) sets ``think_augment`` and ``tool_discovery``, and
``toolregistry_server`` applies them together with the generic
``unconfigured_tool_hook``.  This module only supplies the Hub identity, keeps
the packaged preset memory-only, and maps the Hub launcher flags
(``--tool-discovery`` / ``--think-augment``) onto those config fields for the
current process.  Everything else — serving the gateway, the config watcher,
runtime source changes — is the server's.

Example::

    from toolregistry_hub.server.app import create_app
    app = create_app()
    app.serve_gateway(host="0.0.0.0", port=8000)
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING

from toolregistry_server import ServerIdentity, apply_registry_config
from toolregistry_server.app import App

from .. import __version__
from .banner import BANNER_ART
from .registry import _with_registry_overrides, default_preset_path

if TYPE_CHECKING:
    from toolregistry import ToolRegistry

HUB_IDENTITY = ServerIdentity(
    name="ToolRegistry Hub",
    version=__version__,
    description="Pre-configured tool server with various utilities",
    banner_art=BANNER_ART,
)


class HubServerApp(App):
    """Server application with the Hub identity and launcher flag overrides.

    Args:
        identity: Server identity to use instead of the Hub default.
        enable_discovery: Override ``ToolConfig.tool_discovery`` for this
            process.  ``None`` keeps the value from the config file.
        enable_think: Override ``ToolConfig.think_augment`` for this process.
            ``None`` keeps the value from the config file.
    """

    def __init__(
        self,
        identity: ServerIdentity | None = None,
        *,
        enable_discovery: bool | None = None,
        enable_think: bool | None = None,
    ) -> None:
        super().__init__(identity=identity or HUB_IDENTITY)
        self.enable_discovery = enable_discovery
        self.enable_think = enable_think

    def prepare_registry(self, **kwargs) -> ToolRegistry:
        """Build the registry through the server, then apply Hub overrides.

        The server loads ``config_path``, builds the registry, applies the
        config's ``think_augment`` / ``tool_discovery`` settings and installs
        ``unconfigured_tool_hook``.  A path that names the packaged preset is
        made memory-only after the load, and non-``None`` constructor flags
        override the config fields on the returned registry.

        Keyword Args:
            config_path: Path to the tool config, as the server dispatch
                names it.
            profile: Deployment profile for tag-based filtering.
            config_reload: Watch the config file and apply edits to the live
                registry.  Read by the server, not here.
            write_config: Persist runtime source changes back to the config
                file.
            Other keyword arguments are consumed by the server ``App``.
        """
        registry = super().prepare_registry(**kwargs)
        manager = self.source_manager
        if manager is None:
            return registry

        config = manager.config
        config_path = kwargs.get("config_path")
        if (
            config_path
            and Path(config_path).resolve() == default_preset_path().resolve()
        ):
            # The packaged preset is read-only: keep runtime source changes in
            # memory instead of rewriting a file inside the installed package.
            config = replace(config, source="")
            manager.config = config
            manager.config_path = None

        if self.enable_discovery is not None or self.enable_think is not None:
            apply_registry_config(
                registry,
                _with_registry_overrides(
                    config,
                    enable_discovery=self.enable_discovery,
                    enable_think=self.enable_think,
                ),
            )
        return registry


def create_app(
    *,
    identity: ServerIdentity | None = None,
    enable_discovery: bool | None = None,
    enable_think: bool | None = None,
) -> HubServerApp:
    """Return a Hub server application.

    Args:
        identity: Server identity to use instead of the Hub default.
        enable_discovery: Override ``ToolConfig.tool_discovery`` for this
            process.  ``None`` keeps the value from the config file.
        enable_think: Override ``ToolConfig.think_augment`` for this process.
            ``None`` keeps the value from the config file.

    Returns:
        A configured :class:`HubServerApp`.
    """
    return HubServerApp(
        identity=identity,
        enable_discovery=enable_discovery,
        enable_think=enable_think,
    )
