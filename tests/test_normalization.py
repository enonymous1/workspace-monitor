"""Repo normalization guards: serving, packaging, workflows,
docs, README truth, and the standard screenshot set."""

from __future__ import annotations

import json
import socket
import struct
from pathlib import Path

import pytest

from workspace_monitor.__main__ import find_available_port

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_next_available_port_skips_taken_port():
    with socket.socket() as held:
        held.bind(("127.0.0.1", 0))
        held.listen(1)
        taken = held.getsockname()[1]
        assert find_available_port(taken) > taken


def test_next_available_port_fails_loud_when_range_exhausted(monkeypatch):
    class BlockedSocket:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def setsockopt(self, *args):
            pass

        def bind(self, address):
            raise OSError("taken")

    monkeypatch.setattr(socket, "socket", lambda *a, **k: BlockedSocket())
    with pytest.raises(RuntimeError, match="No free port"):
        find_available_port(5000, attempts=3)


def test_package_data_carries_js_and_favicon():
    pyproject = (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    # sort.js/theme.js and favicon.svg must ship in an installed
    # package, not just in the repo checkout.
    assert '"static/*.js"' in pyproject
    assert '"static/*.svg"' in pyproject
    assert '"static/*.css"' in pyproject


def test_dependabot_grouped_monthly():
    dependabot = (REPO_ROOT / ".github" / "dependabot.yml").read_text(encoding="utf-8")
    assert dependabot.count('interval: "monthly"') == 2
    assert 'package-ecosystem: "github-actions"' in dependabot
    assert 'package-ecosystem: "pip"' in dependabot
    assert dependabot.count("groups:") == 2


def test_workflows_doc_covers_every_uses():
    doc = (REPO_ROOT / "docs" / "workflows.md").read_text(encoding="utf-8")
    for workflow in sorted((REPO_ROOT / ".github" / "workflows").glob("*.yml")):
        assert workflow.name in doc
        for line in workflow.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if stripped.startswith("uses:") or stripped.startswith("- uses:"):
                ref = stripped.split("uses:", 1)[1].strip()
                assert ref in doc, f"{workflow.name}: {ref} missing from docs/workflows.md"
    assert "Dependabot" in doc


def test_contributing_and_readme_are_current():
    contributing = (REPO_ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
    assert "ruff check" in contributing
    assert "python -m pytest -q" in contributing
    assert "docs/workflows.md" in contributing

    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    assert "actions/workflows/ci.yml/badge.svg" in readme
    assert "actions/workflows/pages.yml/badge.svg" in readme
    assert "https://enonymous1.github.io/workspace-monitor/" in readme
    assert "Light / Dark / Auto" in readme
    assert "Slate, Ocean, Forest, Ember, Plum" in readme
    # Stale claims from before the schedule editor / modal /
    # sortable-table work must not come back.
    assert "there is no create, edit, or delete yet" not in readme
    assert "Schedule is read-only" not in readme
    assert "(70 tests)" not in readme
    assert "routes, auth, and data are unchanged" not in readme


def png_size(path):
    data = path.read_bytes()[:24]
    assert data[:8] == b"\x89PNG\r\n\x1a\n", f"{path} is not a PNG"
    width, height = struct.unpack(">II", data[16:24])
    return width, height


def test_standard_screenshot_set_and_manifest():
    shots_dir = REPO_ROOT / "screenshots"
    manifest = json.loads((shots_dir / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["commit"]
    assert manifest["captured_at"]
    expected = {
        "desktop-dark.png": (1440, 900),
        "desktop-light.png": (1440, 900),
        "mobile-dark.png": (390, 844),
        "mobile-light.png": (390, 844),
    }
    assert {shot["file"] for shot in manifest["shots"]} == set(expected)
    for shot in manifest["shots"]:
        path = shots_dir / shot["file"]
        assert path.exists(), shot["file"]
        assert png_size(path) == expected[shot["file"]]
        assert (shot["width"], shot["height"]) == expected[shot["file"]]

    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    for name in expected:
        assert f"screenshots/{name}" in readme
    # The per-page gallery still exists and is referenced.
    for asset in sorted((REPO_ROOT / "docs" / "assets").glob("*.png")):
        assert f"docs/assets/{asset.name}" in readme
