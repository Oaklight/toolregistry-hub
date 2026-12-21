"""Contract tests between the Board admin extension and the core shell.

The core package owns the admin extension contract (``ADMIN_EXTENSION_API``),
the shell markup, the ``toolregistry:lang`` event and the CSS custom
properties.  The Hub ships the kanban extension's JavaScript and CSS, so a
core release can change any of those seams without touching this repository.
These tests pin the seams the extension relies on, so a core change fails here
instead of silently leaving the board with a stale language or undefined
styles.

The three contracts checked are:

* the extension manifest the host advertises at ``GET /api/extensions``;
* the shell language event (the core replaced the ``#langSwitcher`` select
  with a toggle that dispatches ``toolregistry:lang``);
* the CSS custom properties the board reads from the core stylesheets.

On a core that predates the extension contract the module skips, as the board
admin tests already do.  The CSS check additionally skips only when the
installed core ships no stylesheet at all; a missing token in a stylesheet
that does exist is still a failure.
"""

from __future__ import annotations

import importlib.resources as resources
import re
from pathlib import Path

import pytest

pytest.importorskip("toolregistry_server.admin.extensions")

from toolregistry_server.admin import ADMIN_EXTENSION_API  # noqa: E402
from toolregistry_server.admin.extensions import prepare_extensions  # noqa: E402

from toolregistry_hub.board.admin import BoardAdminExtension  # noqa: E402

#: Extension names and nav group keys share the documented core rule
#: (``toolregistry_server.admin.extensions._NAME_RE``).
NAME_RE = re.compile(r"^[a-z][a-z0-9_-]*$")

#: URL prefix of every extension asset, relative to the panel root.
ASSET_PREFIX = "assets/ext"

#: Stylesheet names the core shell serves under ``css/`` in the admin package.
_CORE_CSS_NAMES = ("base.css", "components.css")

#: Token declarations and ``var()`` calls, parsed instead of hard-coded so a
#: new token is covered the moment it appears in either stylesheet.
_DECLARATION_RE = re.compile(r"(?<![-\w])(--[A-Za-z0-9_-]+)\s*:\s*([^;{}]+)")
_VAR_RE = re.compile(r"var\(\s*(--[A-Za-z0-9_-]+)")
_COMMENT_RE = re.compile(r"/\*.*?\*/", re.DOTALL)

#: The shell dispatches this on ``document``; a listener on any other node
#: would miss it, so the test requires the document-level form.
_LANG_EVENT_RE = re.compile(
    r"document\.addEventListener\(\s*['\"]toolregistry:lang['\"]"
)


@pytest.fixture()
def extension(tmp_path: Path) -> BoardAdminExtension:
    """Return a board extension backed by a temporary database."""
    return BoardAdminExtension(db=tmp_path / "board.sqlite3")


def _read_board_asset(name: str) -> str:
    """Return a shipped board extension asset."""
    resource = resources.files("toolregistry_hub.board")
    return resource.joinpath("assets", name).read_text(encoding="utf-8")


def _read_core_css() -> tuple[list[str], str] | None:
    """Return the core stylesheet names and their combined text.

    ``None`` means the installed core ships no stylesheet at all, so the CSS
    token contract did not exist when that core was released.

    Returns:
        The names found and the concatenated CSS text, or ``None``.
    """
    found: list[str] = []
    chunks: list[str] = []
    admin = resources.files("toolregistry_server.admin")
    for name in _CORE_CSS_NAMES:
        resource = admin.joinpath("css", name)
        if resource.is_file():
            found.append(f"css/{name}")
            chunks.append(resource.read_text(encoding="utf-8"))
    if not found:
        return None
    return found, "\n".join(chunks)


def _strip_comments(text: str) -> str:
    """Remove CSS comments so prose in them is not parsed as code."""
    return _COMMENT_RE.sub("", text)


def _declarations(text: str) -> dict[str, str]:
    """Return every ``--name: value`` custom-property declaration in *text*."""
    return {
        name: value.strip()
        for name, value in _DECLARATION_RE.findall(_strip_comments(text))
    }


def _var_usages(text: str) -> list[str]:
    """Return every token referenced by a ``var()`` call in *text*.

    Only the first argument is a token, so a fallback literal after the comma
    is ignored.  A nested ``var()`` inside a fallback is matched on its own
    pass.
    """
    return _VAR_RE.findall(_strip_comments(text))


def _resolves(
    token: str,
    local: dict[str, str],
    core: set[str],
    seen: frozenset[str],
) -> bool:
    """Return whether *token* resolves to a core token through local aliases.

    A local declaration may alias another token, so its ``var()`` references
    are followed recursively.  Revisiting a token means the aliases form a
    cycle, which cannot resolve.

    Args:
        token: The ``--name`` reference to resolve.
        local: Custom properties declared in the board stylesheet.
        core: Custom properties the installed core declares.
        seen: Tokens already followed on this branch.

    Returns:
        ``True`` when the reference reaches a core token or a literal value.
    """
    if token in seen:
        return False
    value = local.get(token)
    if value is None:
        return token in core
    return all(
        _resolves(reference, local, core, seen | {token})
        for reference in _VAR_RE.findall(value)
    )


def _core_nav_groups() -> set[str]:
    """Return the console group keys the core shell knows.

    The shell renders a group as ``group.<key>`` when a dictionary defines it,
    falls back to ``nav.<key>`` for the built-in vocabulary, and otherwise
    prints the key itself.  Both sources are read so a renamed built-in group
    is visible here.
    """
    groups: set[str] = set()
    admin = resources.files("toolregistry_server.admin")
    shell = admin.joinpath("admin.html")
    if shell.is_file():
        groups.update(
            re.findall(
                r'data-nav-group=["\']([^"\']+)["\']',
                shell.read_text(encoding="utf-8"),
            )
        )
    i18n = admin.joinpath("js", "core", "i18n.js")
    if i18n.is_file():
        groups.update(
            re.findall(
                r"['\"](?:group|nav)\.([a-z0-9_-]+)['\"]",
                i18n.read_text(encoding="utf-8"),
            )
        )
    return groups


def test_extension_targets_the_core_contract() -> None:
    """The extension pins the contract version the installed core provides."""
    assert BoardAdminExtension.requires_api == ADMIN_EXTENSION_API


def test_extension_manifest_matches_the_core_shell(
    extension: BoardAdminExtension,
) -> None:
    """The manifest the host advertises follows the core shell's rules."""
    # The same validation the host runs before it advertises
    # ``GET /api/extensions``.  A violation raises AdminExtensionError and
    # names the extension and the offending field.
    assert prepare_extensions([extension]) == (extension,)

    assert NAME_RE.match(extension.name)
    prefix = f"{ASSET_PREFIX}/{extension.name}/"

    assert extension.entry is not None
    assert extension.entry.startswith(prefix)
    assert extension.entry.endswith(".js")
    entry_file = Path(extension.assets).joinpath(*extension.entry.split("/")[3:])
    assert entry_file.is_file(), f"entry module is missing: {entry_file}"

    for style in extension.styles:
        assert style.startswith(prefix)
        assert style.endswith(".css")
        style_file = Path(extension.assets).joinpath(*style.split("/")[3:])
        assert style_file.is_file(), f"stylesheet is missing: {style_file}"

    assert extension.nav.get("group") == "manage"
    known = _core_nav_groups()
    if known:
        assert "manage" in known, (
            "'manage' is not one of the core shell groups "
            f"{sorted(known)}; the board tab would not join a known section"
        )


def test_board_js_listens_for_the_shell_language_event() -> None:
    """The module follows the shell's ``toolregistry:lang`` event.

    The core shell replaced the ``#langSwitcher`` select with a toggle that
    dispatches ``toolregistry:lang`` from ``document``.  A module that only
    binds the old select keeps rendering the language it started with.
    Supporting the legacy select as well is fine; the event is required.
    """
    main_js = _read_board_asset("main.js")

    assert _LANG_EVENT_RE.search(main_js), (
        "board main.js does not listen for the shell's 'toolregistry:lang' "
        "event on document; the core shell replaced the #langSwitcher select "
        "with a toggle that dispatches this event, so the panel would keep "
        "the language it started with"
    )


def test_board_css_uses_only_tokens_core_defines() -> None:
    """Every ``var()`` token resolves locally or in the core stylesheets.

    The board declares short aliases (``--muted`` and friends) that point at
    shell tokens.  An alias resolves when every ``var()`` reference in its
    value resolves, recursively; a reference with no local declaration must
    be declared by the installed core.  Fallback literals are ignored, but
    the token itself still has to resolve.
    """
    css_text = _strip_comments(_read_board_asset("board.css"))
    core_css = _read_core_css()
    if core_css is None:
        pytest.skip(
            "installed toolregistry_server.admin ships no css/base.css or "
            "css/components.css; the core CSS token contract postdates this core"
        )
    assert core_css is not None  # narrowed for type checkers

    core_files, core_text = core_css
    local = _declarations(css_text)
    core = set(_declarations(core_text))

    missing = sorted(
        {
            token
            for token in _var_usages(css_text)
            if not _resolves(token, local, core, frozenset())
        }
    )

    assert not missing, (
        "board.css uses var() tokens the installed core does not define in "
        f"{', '.join(core_files)}: {missing}. "
        "Add the token to core, or declare it in board.css."
    )
