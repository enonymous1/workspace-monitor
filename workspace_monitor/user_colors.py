"""One palette colour per user, shared by the attendance map and
the schedule.

Colours are assigned by roster order (sorted email), not by hash:
a 10-colour hash palette gave three demo users the same teal.
The same user gets the same colour everywhere — map pins, table
dots, legend, and schedule events — so the colour identifies
the person across pages, while the type badges identify the
kind of work.

An admin can reassign a user's colour from the Users tab; the
stored colour (``users.color``) overrides the palette for that
user only, and the palette assignment of everyone else does not
move. Clearing it restores the palette colour.
"""

from __future__ import annotations

import colorsys
import re

_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


def is_valid_color(value: str | None) -> bool:
    """A ``#rrggbb`` hex colour, as an ``<input type="color">`` sends."""
    return isinstance(value, str) and bool(_COLOR_RE.match(value))


def _palette(count: int = 20) -> tuple[str, ...]:
    """Twenty saturated colours, hues spaced by the golden angle
    so neighbours are as distinct as possible, all dark enough
    to read on the light map tiles in both themes."""
    return tuple(
        "#%02x%02x%02x"
        % tuple(
            round(c * 255) for c in colorsys.hls_to_rgb((i * 0.618033988749895) % 1.0, 0.42, 0.72)
        )
        for i in range(count)
    )


PALETTE = _palette()


def build_user_colors(emails, overrides: dict[str, str | None] | None = None) -> dict[str, str]:
    """One palette colour per user, by sorted roster order.

    ``overrides`` maps an email to its stored ``users.color``
    (``None`` means no stored colour). A valid stored colour
    replaces the palette colour for that user only; invalid or
    missing values fall back to the palette, so a bad row can
    never break the map or the schedule.
    """
    ordered = sorted(set(emails))
    colors = {email: PALETTE[i % len(PALETTE)] for i, email in enumerate(ordered)}
    for email, color in (overrides or {}).items():
        if email in colors and is_valid_color(color):
            colors[email] = color
    return colors
