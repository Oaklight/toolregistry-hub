"""Regression tests for the release and Docker workflows.

The Docker image must not race PyPI CDN propagation during a release: the
release jobs pass the built ``dist`` artifact to the reusable Docker workflow,
which installs the exact wheel through ``LOCAL_WHEEL``.  The manual workflow
still installs from PyPI and verifies the exact version through pip.
"""

from __future__ import annotations

from pathlib import Path

WORKFLOWS = Path(__file__).resolve().parent.parent / ".github" / "workflows"


def _workflow(name: str) -> str:
    return (WORKFLOWS / name).read_text(encoding="utf-8")


def test_release_docker_job_uses_the_built_wheel_artifact() -> None:
    text = _workflow("release.yml")
    assert "uses: ./.github/workflows/docker.yml" in text
    assert "use_local_wheel: true" in text
    assert "ref: v${{ inputs.version }}" in text


def test_test_release_docker_job_uses_the_built_wheel_artifact() -> None:
    text = _workflow("test-release.yml")
    assert "uses: ./.github/workflows/docker.yml" in text
    assert "use_local_wheel: true" in text
    assert "ref: ${{ github.sha }}" in text


def test_docker_workflow_can_install_the_caller_artifact() -> None:
    text = _workflow("docker.yml")
    assert "use_local_wheel:" in text
    assert "actions: read" in text
    assert "actions/download-artifact@v4" in text
    assert "name: dist" in text
    assert "if: ${{ inputs.use_local_wheel }}" in text
    assert "LOCAL_WHEEL=${WHEEL}" in text
    assert 'toolregistry_hub-"${VERSION}"-*.whl' in text


def test_docker_workflow_waits_with_pip_for_the_exact_version() -> None:
    text = _workflow("docker.yml")
    assert "python3 -m pip download --no-deps" in text
    assert '"toolregistry-hub==$VERSION"' in text
    assert 'grep -q "toolregistry_hub-' not in text
