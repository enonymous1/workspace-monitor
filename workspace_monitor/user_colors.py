"""One palette colour per user, shared by the attendance map and
the schedule.

Colours are assigned by roster order (sorted email), not by hash:
a 10-colour hash palette gave three demo users the same teal.
The same user gets the same colour everywhere — map pins, table
dots, legend, and schedule events — so the colour identifies
the person across pages, while the type badges identify the
kind of work.
"""

from __future__ import annotations

import colorsys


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


def build_user_colors(emails) -> dict[str, str]:
    """One palette colour per user, by sorted roster order."""
    ordered = sorted(set(emails))
    return {email: PALETTE[i % len(PALETTE)] for i, email in enumerate(ordered)}
