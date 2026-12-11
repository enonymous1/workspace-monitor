"""Theme picker, palettes, scrollbars, and shell accessibility.

Mode is Light/Dark/Auto (Auto follows the OS live) and Palette is
Slate/Ocean/Forest/Ember/Plum, each with light and dark variants.
Stored values are the mode and palette; Bootstrap/AdminLTE read
the resolved data-bs-theme. The canonical core tokens below are
shared with the project templates — changing a value here means
changing it there. Shell CSS/JS are vendored, never a CDN.
"""

from __future__ import annotations

import re
from pathlib import Path

from conftest import login

REPO_ROOT = Path(__file__).resolve().parent.parent
CSS = (REPO_ROOT / "workspace_monitor" / "static" / "style.css").read_text(encoding="utf-8")
BASE = (REPO_ROOT / "workspace_monitor" / "templates" / "base.html").read_text(encoding="utf-8")
THEME_JS = (REPO_ROOT / "workspace_monitor" / "static" / "theme.js").read_text(encoding="utf-8")

CORE_KEYS = [
    "bg",
    "surface",
    "text",
    "muted",
    "border",
    "accent",
    "on-accent",
    "scrollbar-thumb",
]
CANONICAL = {
    "slate": {
        "light": "#ffffff #f6f7f9 #1a1d21 #5b6470 #d9dee5 #0b5cad #ffffff #b9c2cd",
        "dark": "#12161b #1b2129 #e8ecf1 #9aa7b5 #2c3540 #4da3e8 #0b1520 #3d4855",
    },
    "ocean": {
        "light": "#f7fbfc #e8f3f5 #12303a #3f6470 #c3dde3 #0e7490 #ffffff #9fc6cf",
        "dark": "#0a1a20 #12262e #e0f2f5 #93b8c2 #23434e #38bdf8 #08222e #2e5563",
    },
    "forest": {
        "light": "#f9fbf7 #edf4e8 #1d2e1a #4a6444 #cfdfc6 #2f7d32 #ffffff #aec7a4",
        "dark": "#101a10 #1a291a #e6f2e2 #a3bfa0 #2e452c #7bc96f #10240f #3d5c3a",
    },
    "ember": {
        "light": "#fffaf5 #fdf0e2 #38220f #75563a #ecd3b8 #b45309 #ffffff #dcb98f",
        "dark": "#1d130b #2a1d12 #f7ead9 #c9ab8a #4a3421 #f59e0b #2a1a05 #63472a",
    },
    "plum": {
        "light": "#fcf9fd #f3eaf7 #2e1a3a #644a75 #ddcbe8 #7e22ce #ffffff #c4a8d9",
        "dark": "#1a1024 #261838 #f1e8fa #bda3d4 #402a5c #c084fc #240f38 #553a75",
    },
}


def token_block(palette, mode):
    match = re.search(
        rf'html\[data-palette="{palette}"\]\[data-bs-theme="{mode}"\] \{{(.*?)\n\}}',
        CSS,
        re.DOTALL,
    )
    assert match, f"missing token block {palette}/{mode}"
    return dict(re.findall(r"--wm-([\w-]+):\s*([^;]+);", match.group(1)))


def luminance(hex_color):
    def channel(value):
        value /= 255
        return value / 12.92 if value <= 0.03928 else ((value + 0.055) / 1.055) ** 2.4

    r, g, b = (channel(int(hex_color[i : i + 2], 16)) for i in (1, 3, 5))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    la, lb = luminance(a), luminance(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def test_picker_present_on_login_and_home(client):
    login_html = client.get("/login").get_data(as_text=True)
    assert 'id="theme-button"' in login_html
    assert 'id="theme-menu"' in login_html
    assert login_html.count('role="menuitemradio"') == 8
    assert ">Mode<" in login_html
    assert ">Palette<" in login_html
    for mode in ("light", "dark", "auto"):
        assert f'data-theme-choice="{mode}"' in login_html
    for palette in CANONICAL:
        assert f'data-palette-choice="{palette}"' in login_html
    assert login_html.count("palette-swatches") == 5
    assert login_html.count("swatch-dot") == 15
    assert 'data-theme-mode="auto"' in login_html
    assert 'data-palette="slate"' in login_html
    assert '<meta name="color-scheme" content="light dark">' in login_html
    assert "favicon.svg" in login_html
    assert "static/theme.js" in login_html
    # Skip link to main content on the login page; the navigation
    # skip link only appears once signed in.
    assert 'class="skip-link" href="#main-content"' in login_html
    assert 'href="#main-nav"' not in login_html

    login(client)
    home_html = client.get("/").get_data(as_text=True)
    assert 'id="theme-button"' in home_html
    assert 'class="skip-link" href="#main-nav"' in home_html
    assert 'id="main-nav"' in home_html
    assert 'id="main-content"' in home_html
    # Exactly one sidebar link is the current page.
    assert home_html.count('aria-current="page"') == 1
    assert "app-sidebar" in home_html
    assert "app-header" in home_html
    from workspace_monitor import __version__

    assert f"v{__version__}" in home_html


def test_theme_defaults_and_legacy_migration():
    for text in (BASE, THEME_JS):
        assert 'DEFAULT_MODE = "auto"' in text
        assert 'DEFAULT_PALETTE = "slate"' in text
        assert "wm-theme-mode" in text
        assert "wm-theme-palette" in text
    # Pre-v3.8 stored light/dark migrates to the mode key once.
    assert 'localStorage.getItem("wm-theme")' in BASE
    assert 'localStorage.setItem("wm-theme-mode", legacy)' in BASE
    assert 'localStorage.removeItem("wm-theme")' in BASE
    # Palette picks keep the menu open for live preview.
    assert "Stay open" in THEME_JS


def test_canonical_palette_tokens():
    for palette, modes in CANONICAL.items():
        for mode, values in modes.items():
            block = token_block(palette, mode)
            expected = dict(zip(CORE_KEYS, values.split()))
            for key, value in expected.items():
                assert block[key] == value, f"{palette}/{mode} --wm-{key}"


def test_palette_contrast_aa():
    # Pairings the mapped Bootstrap/AdminLTE shell actually uses:
    # body/card/table text, muted text, links (accent-hover is the
    # link color so Ember light clears AA on card surfaces),
    # primary buttons, and the sidebar.
    pairs = [
        ("text", "bg"),
        ("text", "surface"),
        ("text", "surface-muted"),
        ("muted", "bg"),
        ("muted", "surface"),
        ("muted", "surface-muted"),
        ("accent-hover", "bg"),
        ("accent-hover", "surface"),
        ("accent-hover", "surface-muted"),
        ("on-accent", "accent"),
        ("on-accent", "accent-hover"),
        ("sidebar-text", "sidebar-bg"),
    ]
    for palette in CANONICAL:
        for mode in ("light", "dark"):
            block = token_block(palette, mode)
            for fg, bg in pairs:
                ratio = contrast(block[fg], block[bg])
                assert ratio >= 4.5, f"{palette}/{mode} {fg} on {bg}: {ratio:.2f} < 4.5"
            # Active sidebar item: white text on sidebar-active.
            ratio = contrast("#ffffff", block["sidebar-active"])
            assert ratio >= 4.5, f"{palette}/{mode} sidebar active: {ratio:.2f} < 4.5"


def test_swatch_variables_defined_both_modes():
    for mode in ("light", "dark"):
        match = re.search(rf'html\[data-bs-theme="{mode}"\] \{{(.*?)\n\}}', CSS, re.DOTALL)
        assert match, f"missing swatch block {mode}"
        for palette in CANONICAL:
            for part in ("bg", "surface", "accent"):
                assert f"--wm-sw-{palette}-{part}:" in match.group(1)


def test_themed_scrollbars_site_wide():
    assert "scrollbar-gutter: stable" in CSS
    assert "scrollbar-width: thin" in CSS
    assert "scrollbar-color: var(--wm-scrollbar-thumb) transparent" in CSS
    assert "*::-webkit-scrollbar" in CSS


def test_adminlte_assets_vendored():
    static = REPO_ROOT / "workspace_monitor" / "static"
    adminlte = (static / "vendor" / "adminlte.min.css").read_text(encoding="utf-8")
    assert "AdminLTE v4.10.0" in adminlte
    assert (static / "vendor" / "adminlte.min.js").exists()
    assert (static / "vendor" / "bootstrap.min.css").exists()
    assert (static / "vendor" / "bootstrap.bundle.min.js").exists()
    assert (static / "vendor" / "bootstrap-icons.min.css").exists()
    assert (static / "vendor" / "fonts" / "bootstrap-icons.woff2").exists()
    assert (static / "theme.js").exists()
    assert (static / "favicon.svg").exists()
    assert "vendor/adminlte.min.css" in BASE
    assert "vendor/bootstrap.bundle.min.js" in BASE
    # No CDN shell assets: the AdminLTE shell must work offline and
    # in the Pages freeze. (Leaflet maps on Attendance/Distance
    # still use their CDN, as before, and are not part of the shell.)
    assert "cdn.jsdelivr.net/npm/admin-lte" not in BASE
    assert "cdn.jsdelivr.net/npm/bootstrap" not in BASE
