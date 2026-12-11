"""Capture README screenshots with a headless Chromium/Chrome.

Rebuilds the frozen demo (scripts/freeze.py into freeze-site/),
serves it on the next available port from a preferred one, and
captures:

- the standard four-shot set of the frozen home page into
  screenshots/ (desktop/mobile x dark/light) plus
  screenshots/manifest.json recording the commit the shots were
  taken at, so a stale screenshot is detectable;
- the per-page README gallery into docs/assets/ (1280x900,
  light, default Slate palette).

Dark shots use --force-dark-mode, which flips
prefers-color-scheme in headless Chrome; the theme picker stays
on Auto (half-circle icon), exactly as a dark-OS visitor sees
it. Light shots are the plain default. Every shot is the real
frozen demo on the fictional seed data — banner included, never
a mockup.

Uses a locally installed Chrome/Chromium binary directly — no
Playwright or other dependency. Extra browser flags can be
passed through CAPTURE_CHROME_ARGS (for example a proxy on a
restricted network). If no browser is found, prints a clear
message and exits non-zero without touching existing shots.
Shots are captured to a temp directory and only moved into
place once every capture succeeds.

Usage (single line, PowerShell-safe, project venv active):
    python tools/capture_screenshots.py
"""

from __future__ import annotations

import argparse
import functools
import http.server
import json
import os
import shlex
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
from datetime import datetime, timezone
from pathlib import Path

STANDARD_SHOTS = [
    ("desktop-dark", "index.html", 1440, 900, "dark"),
    ("desktop-light", "index.html", 1440, 900, "light"),
    ("mobile-dark", "index.html", 390, 844, "dark"),
    ("mobile-light", "index.html", 390, 844, "light"),
]
GALLERY_SHOTS = [
    ("login", "login.html"),
    ("home-dashboard", "index.html"),
    ("attendance-admin", "attendance.html"),
    ("schedule-calendar", "schedule.html"),
    ("mileage-view", "mileage.html"),
    ("directory", "directory.html"),
    ("distance-route", "distance.html"),
    ("users", "users.html"),
    ("collateral", "collateral.html"),
    ("hr", "hr.html"),
    ("voice", "voice.html"),
    ("classroom", "classroom.html"),
]
PREFERRED_PORT = 8773


def repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


def find_browser() -> str | None:
    for name in ["google-chrome", "chromium", "chromium-browser", "chrome"]:
        found = shutil.which(name)
        if found:
            return found
    cache = Path.home() / ".cache" / "ms-playwright"
    if cache.is_dir():
        for pattern in [
            "chromium-*/chrome-linux*/chrome",
            "chromium-*/chrome-win*/chrome.exe",
            "chromium_headless_shell-*/**/headless_shell",
        ]:
            for candidate in sorted(cache.glob(pattern)):
                if candidate.is_file():
                    return str(candidate)
    for candidate in [
        Path(os.environ.get("ProgramFiles", "")) / "Google/Chrome/Application/chrome.exe",
        Path(os.environ.get("ProgramFiles(x86)", "")) / "Google/Chrome/Application/chrome.exe",
        Path(os.environ.get("LOCALAPPDATA", "")) / "Google/Chrome/Application/chrome.exe",
    ]:
        if str(candidate) and candidate.is_file():
            return str(candidate)
    return None


def find_available_port(preferred: int, attempts: int = 10) -> int:
    """Next-available-port rule: the preferred port is a preference,
    not a demand. Probe upward; never kill whatever holds a port."""
    for port in range(preferred, preferred + attempts):
        with socket.socket() as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                sock.bind(("127.0.0.1", port))
            except OSError:
                continue
            return port
    raise RuntimeError(f"no free port in {preferred}..{preferred + attempts - 1}")


def git_commit(root: Path) -> str:
    try:
        result = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        if result.returncode == 0:
            return result.stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        pass
    return "unknown"


def build_frozen_demo(root: Path) -> Path:
    site_dir = root / "freeze-site"
    print("capture_screenshots: building frozen demo")
    result = subprocess.run(
        [sys.executable, str(root / "scripts" / "freeze.py"), "--out", str(site_dir)],
        cwd=root,
        capture_output=True,
        text=True,
        timeout=300,
    )
    if result.returncode != 0 or not (site_dir / "index.html").exists():
        raise RuntimeError(
            "freeze.py failed (is the project venv active?): "
            + (result.stderr.strip()[-500:] or result.stdout.strip()[-500:])
        )
    return site_dir


def capture(root: Path, browser: str) -> list[Path]:
    site_dir = build_frozen_demo(root)
    shots_dir = root / "screenshots"
    gallery_dir = root / "docs" / "assets"
    shots_dir.mkdir(exist_ok=True)
    gallery_dir.mkdir(parents=True, exist_ok=True)

    port = find_available_port(PREFERRED_PORT)
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(site_dir))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    print(f"capture_screenshots: serving {site_dir} at http://127.0.0.1:{port}/")
    if port != PREFERRED_PORT:
        print(
            f"capture_screenshots: preferred port {PREFERRED_PORT} was "
            f"taken; using {port} instead"
        )
    extra_args = shlex.split(os.environ.get("CAPTURE_CHROME_ARGS", ""))
    jobs = [
        (name, page, width, height, theme, shots_dir / f"{name}.png")
        for name, page, width, height, theme in STANDARD_SHOTS
    ] + [
        (name, page, 1280, 900, "light", gallery_dir / f"{name}.png")
        for name, page in GALLERY_SHOTS
    ]
    written: list[Path] = []
    try:
        with tempfile.TemporaryDirectory() as tmp:
            staged: list[tuple[Path, Path]] = []
            for name, page, width, height, theme, final_path in jobs:
                out = Path(tmp) / f"{name}.png"
                command = [
                    browser,
                    "--headless=new",
                    "--disable-gpu",
                    "--no-sandbox",
                    "--hide-scrollbars",
                    f"--window-size={width},{height}",
                    f"--screenshot={out}",
                    "--virtual-time-budget=8000",
                ]
                if theme == "dark":
                    command.append("--force-dark-mode")
                command.extend(extra_args)
                command.append(f"http://127.0.0.1:{port}/{page}")
                result = subprocess.run(command, capture_output=True, text=True, timeout=120)
                if result.returncode != 0 or not out.exists() or out.stat().st_size == 0:
                    raise RuntimeError(f"browser failed for {name}: {result.stderr.strip()[-500:]}")
                staged.append((out, final_path))
                print(
                    f"capture_screenshots: captured {final_path.name} "
                    f"({width}x{height}, {theme}, {page})"
                )
            for staged_path, final_path in staged:
                shutil.move(str(staged_path), str(final_path))
                written.append(final_path)
    finally:
        server.shutdown()
        server.server_close()

    manifest = {
        "commit": git_commit(root),
        "captured_at": datetime.now(timezone.utc).isoformat(),
        "source": (
            "frozen demo (scripts/freeze.py), home page, default "
            "Slate palette; dark via --force-dark-mode (Auto theme, "
            "dark OS preference), light is the plain default. "
            "Gallery shots in docs/assets/ are the same freeze at "
            "1280x900 light."
        ),
        "shots": [
            {
                "file": f"{name}.png",
                "width": width,
                "height": height,
                "theme": theme,
            }
            for name, _page, width, height, theme in STANDARD_SHOTS
        ],
        "gallery": [f"docs/assets/{name}.png" for name, _page in GALLERY_SHOTS],
    }
    (shots_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    print(f"capture_screenshots: manifest commit {manifest['commit']}")
    return written


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=repo_root())
    args = parser.parse_args(argv)
    browser = find_browser()
    if browser is None:
        print(
            "capture_screenshots: no Chrome/Chromium found on PATH, in "
            "the Playwright cache, or in the usual Windows locations. "
            "Install Chrome or Chromium, then re-run. Existing "
            "screenshots were left untouched.",
            file=sys.stderr,
        )
        return 1
    try:
        capture(args.root, browser)
    except RuntimeError as exc:
        print(f"capture_screenshots: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
