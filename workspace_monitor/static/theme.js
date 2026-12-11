// Theme picker: Mode (light/dark/auto; Auto follows the OS live)
// and Palette (slate/ocean/forest/ember/plum, each with light and
// dark variants). Stored values are the mode and palette, never
// the resolved theme. Bootstrap/AdminLTE read the resolved
// data-bs-theme attribute; style.css maps the palette tokens onto
// their variables. Picking a palette keeps the menu open so
// palettes can be previewed live; Escape/outside-click closes it.
(function () {
  "use strict";
  var DEFAULT_MODE = "auto";
  var DEFAULT_PALETTE = "slate";
  var MODE_KEY = "wm-theme-mode";
  var PALETTE_KEY = "wm-theme-palette";
  var LEGACY_KEY = "wm-theme";
  var PALETTES = ["slate", "ocean", "forest", "ember", "plum"];
  var media = window.matchMedia("(prefers-color-scheme: dark)");
  var button = document.getElementById("theme-button");
  var menu = document.getElementById("theme-menu");
  if (!button || !menu) { return; }
  var modeItems = Array.prototype.slice.call(
    menu.querySelectorAll("[data-theme-choice]")
  );
  var paletteItems = Array.prototype.slice.call(
    menu.querySelectorAll("[data-palette-choice]")
  );
  var items = modeItems.concat(paletteItems);

  function normalizeMode(value) {
    return (value === "light" || value === "dark" || value === "auto")
      ? value : DEFAULT_MODE;
  }
  function normalizePalette(value) {
    return PALETTES.indexOf(value) !== -1 ? value : DEFAULT_PALETTE;
  }
  function resolveTheme(mode) {
    if (mode === "dark") { return "dark"; }
    if (mode === "light") { return "light"; }
    return media.matches ? "dark" : "light";
  }
  function currentMode() {
    return normalizeMode(
      document.documentElement.getAttribute("data-theme-mode")
    );
  }
  function currentPalette() {
    return normalizePalette(
      document.documentElement.getAttribute("data-palette")
    );
  }
  function applyMode(mode) {
    mode = normalizeMode(mode);
    document.documentElement.setAttribute("data-theme-mode", mode);
    document.documentElement.setAttribute("data-bs-theme", resolveTheme(mode));
    modeItems.forEach(function (item) {
      item.setAttribute(
        "aria-checked",
        item.getAttribute("data-theme-choice") === mode ? "true" : "false"
      );
    });
  }
  function applyPalette(palette) {
    palette = normalizePalette(palette);
    document.documentElement.setAttribute("data-palette", palette);
    paletteItems.forEach(function (item) {
      item.setAttribute(
        "aria-checked",
        item.getAttribute("data-palette-choice") === palette
          ? "true" : "false"
      );
    });
  }
  function store(key, value) {
    try { localStorage.setItem(key, value); }
    catch (e) { /* storage unavailable */ }
  }
  function setMode(mode) {
    applyMode(mode);
    store(MODE_KEY, normalizeMode(mode));
    try { localStorage.removeItem(LEGACY_KEY); } catch (e) {}
  }
  function setPalette(palette) {
    applyPalette(palette);
    store(PALETTE_KEY, normalizePalette(palette));
  }

  function openMenu() {
    menu.hidden = false;
    button.setAttribute("aria-expanded", "true");
    var active = modeItems.filter(function (item) {
      return item.getAttribute("aria-checked") === "true";
    })[0] || items[0];
    active.focus();
  }
  function closeMenu(refocus) {
    menu.hidden = true;
    button.setAttribute("aria-expanded", "false");
    if (refocus) { button.focus(); }
  }

  button.addEventListener("click", function () {
    if (menu.hidden) { openMenu(); } else { closeMenu(false); }
  });
  modeItems.forEach(function (item) {
    item.addEventListener("click", function () {
      setMode(item.getAttribute("data-theme-choice"));
      closeMenu(true);
    });
  });
  paletteItems.forEach(function (item) {
    item.addEventListener("click", function () {
      // Stay open: palettes are meant to be previewed live.
      setPalette(item.getAttribute("data-palette-choice"));
    });
  });
  menu.addEventListener("keydown", function (event) {
    var index = items.indexOf(document.activeElement);
    if (event.key === "Escape") {
      event.preventDefault(); closeMenu(true);
    } else if (event.key === "ArrowDown") {
      event.preventDefault();
      items[(index + 1) % items.length].focus();
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      items[(index - 1 + items.length) % items.length].focus();
    } else if (event.key === "Home") {
      event.preventDefault(); items[0].focus();
    } else if (event.key === "End") {
      event.preventDefault(); items[items.length - 1].focus();
    }
  });
  document.addEventListener("click", function (event) {
    if (!menu.hidden && !event.target.closest(".theme-picker")) {
      closeMenu(false);
    }
  });
  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape" && !menu.hidden) { closeMenu(true); }
  });
  media.addEventListener("change", function () {
    if (currentMode() === "auto") { applyMode("auto"); }
  });

  applyMode(currentMode());
  applyPalette(currentPalette());
})();
