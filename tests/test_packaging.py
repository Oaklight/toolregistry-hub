"""Packaging invariants the published wheel must satisfy.

These guard the bare ``pip install toolregistry-hub`` path, which the unit
suite cannot exercise because the development environment already has the
core library installed.  ``tomllib`` is used where it exists; Python 3.10,
which the package still supports, has no TOML parser, so the arrays are
extracted as text there.
"""

import json
import re
import subprocess
import sys
from pathlib import Path

try:  # Python 3.11+; the package still supports 3.10.
    import tomllib
except ModuleNotFoundError:  # pragma: no cover - exercised on 3.10
    tomllib = None

ROOT = Path(__file__).resolve().parent.parent


def _runtime_dependencies() -> str:
    """Return the body of the ``[project]`` ``dependencies`` array."""
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    match = re.search(
        r"^dependencies = \[(.*?)^\]", pyproject, re.MULTILINE | re.DOTALL
    )
    assert match is not None, "pyproject.toml has no [project] dependencies array"
    return match.group(1)


def _extra_requirements(extra: str) -> list[str]:
    """Return the requirement strings in one ``optional-dependencies`` extra.

    A TOML parser is preferred.  Python 3.10 ships without ``tomllib``, so
    the array is extracted as text there; an extra is a flat list of
    strings, which that extraction covers.
    """
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    if tomllib is not None:
        data = tomllib.loads(pyproject)
        return list(data["project"]["optional-dependencies"][extra])
    match = re.search(
        rf"^{re.escape(extra)} = \[(.*?)^\]",
        pyproject,
        re.MULTILINE | re.DOTALL,
    )
    assert match is not None, f"pyproject.toml has no {extra} extra"
    return re.findall(r'"([^"]+)"', match.group(1))


def test_core_library_is_a_runtime_dependency() -> None:
    """Every tool imports ``toolregistry``, so the bare install must pull it."""
    body = _runtime_dependencies()
    assert re.search(r'"toolregistry\b', body), (
        "toolregistry must be in [project].dependencies, not only in an "
        f"extra; bare installs then fail on 'import toolregistry_hub': {body!r}"
    )


def test_server_openapi_extra_installs_the_gateway_backend() -> None:
    """``server_openapi`` must pull the server's gateway extra.

    The Hub's ``openapi`` command is served through the gateway, so the
    extra names ``toolregistry-server[gateway]`` (which carries FastAPI and
    uvicorn) instead of duplicating the backend packages.
    """
    requirements = _extra_requirements("server_openapi")
    assert any(
        requirement.startswith("toolregistry-server[gateway]")
        for requirement in requirements
    ), requirements


def _package_data(package: str) -> list[str]:
    """Return the ``[tool.setuptools.package-data]`` patterns for *package*."""
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    if tomllib is not None:
        data = tomllib.loads(pyproject)
        return list(data["tool"]["setuptools"]["package-data"].get(package, []))
    pattern = rf'^"{re.escape(package)}" = \[(.*?)\]'
    match = re.search(pattern, pyproject, re.MULTILINE)
    assert match is not None, f"pyproject.toml has no package-data for {package}"
    return re.findall(r'"([^"]+)"', match.group(1))


def test_board_assets_ship_with_the_wheel() -> None:
    """The admin extension's JS and CSS must be in the wheel.

    Without the patterns the source tree still has the files, so unit tests
    pass and only ``enable_admin`` fails at startup, on a user's machine.
    """
    patterns = _package_data("toolregistry_hub.board")
    assert "assets/*.js" in patterns, patterns
    assert "assets/*.css" in patterns, patterns


def test_board_entry_module_exists() -> None:
    """The declared manifest entry must resolve inside the package."""
    entry = ROOT / "src" / "toolregistry_hub" / "board" / "assets" / "main.js"
    assert entry.is_file()
    assert "export async function register" in entry.read_text(encoding="utf-8")


def test_optional_tool_extras_are_defined() -> None:
    """bashtool, filewright, polyseek and fetch are optional extras."""
    assert any(
        requirement.startswith("bashtool>=0.4.0")
        for requirement in _extra_requirements("bashtool")
    )
    assert any(
        requirement.startswith("filewright>=0.13.0")
        for requirement in _extra_requirements("filewright")
    )
    assert any(
        requirement.startswith("polyfetch>=0.1.0")
        for requirement in _extra_requirements("fetch")
    )
    assert any(
        requirement.startswith("polyseek>=0.17.0")
        for requirement in _extra_requirements("polyseek")
    )
    assert any(
        requirement.startswith("polyseek>=0.17.0")
        for requirement in _extra_requirements("academics")
    )


def test_server_extras_include_the_optional_tool_packages() -> None:
    """The default server install still has every tool in the preset."""
    requirements = _extra_requirements("server_core")
    assert "toolregistry-hub[bashtool]" in requirements, requirements
    assert "toolregistry-hub[filewright]" in requirements, requirements
    assert "toolregistry-hub[polyseek]" in requirements, requirements
    assert "toolregistry-hub[academics]" in requirements, requirements
    assert "toolregistry-hub[fetch]" in requirements, requirements
    server = _extra_requirements("server")
    assert "toolregistry-hub[server_openapi]" in server
    assert "toolregistry-hub[server_mcp]" in server


def test_no_git_submodule_metadata_covers_the_wheel() -> None:
    """The package builds from a plain checkout, with no submodule entries."""
    assert not (ROOT / ".gitmodules").exists()
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert "bashtool/_core" not in pyproject
    assert "polyseek/_core" not in pyproject
    manifest = (ROOT / "MANIFEST.in").read_text(encoding="utf-8")
    assert "bashtool/_core" not in manifest
    assert "polyseek/_core" not in manifest
    assert "recursive-include" not in manifest


def test_bare_install_imports_without_optional_tool_extras() -> None:
    """``import toolregistry_hub`` must not need any optional tool package."""
    script = """
import importlib.abc
import sys

class BlockOptional(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path, target=None):
        if fullname.split(".")[0] in {
            "bashtool",
            "filewright",
            "polyseek",
            "polyfetch",
        }:
            raise ModuleNotFoundError(f"blocked optional package {fullname}")
        return None

sys.meta_path.insert(0, BlockOptional())
import toolregistry_hub

assert toolregistry_hub.Calculator.evaluate("1 + 1") == 2
try:
    toolregistry_hub.BashTool
except ImportError as exc:
    assert "bashtool" in str(exc), str(exc)
else:
    raise AssertionError("BashTool should require the bashtool extra")
try:
    toolregistry_hub.FileOps
except ImportError as exc:
    assert "filewright" in str(exc), str(exc)
else:
    raise AssertionError("FileOps should require the filewright extra")
try:
    toolregistry_hub.BraveSearch
except ImportError as exc:
    assert "polyseek" in str(exc), str(exc)
else:
    raise AssertionError("BraveSearch should require the polyseek extra")
try:
    toolregistry_hub.AcademicSearch
except ImportError as exc:
    assert "polyseek" in str(exc), str(exc)
else:
    raise AssertionError("AcademicSearch should require the polyseek extra")
try:
    toolregistry_hub.Fetch
except ImportError as exc:
    assert "fetch" in str(exc), str(exc)
else:
    raise AssertionError("Fetch should require the fetch extra")
try:
    toolregistry_hub.FetchError
except ImportError as exc:
    assert "fetch" in str(exc), str(exc)
else:
    raise AssertionError("FetchError should require the fetch extra")
"""
    result = subprocess.run(
        [sys.executable, "-c", script],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr


def test_vendor_directory_matches_the_lock() -> None:
    """Only modules locked as vendored remain in ``_vendor``."""
    vendor = ROOT / "src" / "toolregistry_hub" / "_vendor"
    lock = json.loads((vendor / "zerodep.lock.json").read_text(encoding="utf-8"))
    locked = set(lock["modules"])
    files = {path.stem for path in vendor.glob("*.py") if path.name != "__init__.py"}
    assert files == locked == {"httpclient", "scheduler", "structlog"}
    for module, entry in lock["modules"].items():
        assert set(entry["files"]) == {f"{module}.py"}
