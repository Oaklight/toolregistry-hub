"""Hub API key store location.

The hub keeps one key file shared by the MCP server and the standalone admin
panel, so a key entered in the panel reaches the tools without a restart of
either process at the next startup.  ``TOOLREGISTRY_KEYS_FILE`` overrides the
location for both.
"""

from __future__ import annotations

import os
from pathlib import Path

from toolregistry.api_keys import KeyStore

ENV_STORE_PATH = "TOOLREGISTRY_KEYS_FILE"


def default_key_store_path() -> Path:
    """Return the hub's key store path.

    Returns:
        ``$TOOLREGISTRY_KEYS_FILE`` when set, otherwise
        ``$XDG_CONFIG_HOME/toolregistry-hub/api-keys.json``.
    """
    override = os.environ.get(ENV_STORE_PATH)
    if override:
        return Path(override).expanduser()
    config_home = os.environ.get("XDG_CONFIG_HOME")
    base = Path(config_home).expanduser() if config_home else Path.home() / ".config"
    return base / "toolregistry-hub" / "api-keys.json"


def load_api_keys() -> KeyStore:
    """Return the shared key store.

    Returns:
        A :class:`~toolregistry.api_keys.KeyStore` at the hub's path.
    """
    return KeyStore(default_key_store_path())
