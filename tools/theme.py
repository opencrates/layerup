"""The Open Crates design system on every page, in LayerUp's colors.

The system itself (tokens, base styles, components, the crate-guide and build-guide patterns, and the light/dark
toggle) lives in the Open Crate format, `opencrate.design`; see DESIGN.md there. LayerUp's colors are in
design/theme.json, and its own notes in design/README.md.

How a page takes part:
- it has one `<!--THEME-->` where the toggle goes, and a <title>; `with_theme` puts the fonts, the CSS and the
  toggle script in the head just before the <title>, so the page's own <style> comes after them and wins;
- it uses tokens (var(--oc-ink), var(--oc-space-4)), never raw colors or sizes;
- a page built on a shared pattern asks for it with <!--oc:pattern:crate-guide--> or <!--oc:pattern:build-guide-->.
"""
from __future__ import annotations

from pathlib import Path

from opencrate import design

ROOT = Path(__file__).resolve().parents[1]
THEME = design.load(ROOT / "design" / "theme.json")
MARK, KEY, TOGGLE = design.MARK, "oc-theme", design.TOGGLE
HEAD = design.head(THEME)          # what a page without a pattern gets, just before its <title>


def with_theme(page: str) -> str:
    """The page with the design system in its head and the toggle where its <!--THEME--> mark is."""
    return design.with_design(page, THEME)
