# LayerUp's design system

LayerUp's pages are built on the **Open Crates design system**: one foundation every crate shares (type, spacing,
shapes, motion, components, accessibility rules), with LayerUp's colors on top. The foundation and its guide live in
the Open Crate format: [DESIGN.md](https://github.com/opencrates/format/blob/main/DESIGN.md).

- **Reference page:** https://opencrates.org/layerup/design/ shows every token in light and dark, every contrast pair
  with its ratio, each mission color, and the components, drawn with the same CSS as the pages. Its tokens, for Figma
  (Tokens Studio) or Style Dictionary: https://opencrates.org/layerup/design/tokens.json.
- **The theme:** [`theme.json`](theme.json). Change a color there, never in a page.
- **How pages get it:** `tools/theme.py` calls `opencrate.design.with_design` on every page `tools/build_site.py`
  writes. The crate guide, the build guide and the mission book use the shared `crate-guide`, `build-guide` and
  `mission-book` patterns, so they match every other crate's; the kid page's own styles use tokens only (the tests
  check no raw color is left).
- **Check:** `uv run opencrate design check` (CI runs it, and so do the tests). It fails if any color pair drops
  below WCAG AA in light or dark, or if a mission or rank color can't carry its white badge number (3:1).

## The look

Filament purple and lilac, with warm spool brown for the year strip.

| Role | Light | Dark | Where |
|---|---|---|---|
| Page (`--oc-bg`) | `#F7F5FB` | `#151020` | every page |
| Text (`--oc-ink`, `--oc-ink-muted`) | `#1E1630`, `#5A5070` | `#EEE9F7`, `#B3A8C9` | |
| Purple (`--oc-accent`, `--oc-accent-ink`) | `#6B4FA0` | `#B9A1EC` | links, labels, borders, badges |
| Night band (`--oc-night`) | `#1A1129` | `#100A1A` | heroes and call-to-action bands |
| Lilac glow (`--oc-glow`) | `#C9B3F5` | `#C9B3F5` | the main button and accents in night bands |
| Spool (`--oc-bar`, `--oc-bar-deep`) | `#C98A4B` to `#8A4A12` | same | the crate guide's year strip |

## LayerUp's own pieces

- **Ranks and mission colors** (`kit/missions/*.yaml` `color`): one color per rank (Builder, Designer, Engineer and
  Master Builder), on each mission's number tile, card edge (`oc-card oc-card--top`, `--c`), jump
  link and crate-guide badge. Each carries white text, so each needs 3:1 against white; the check tests all twelve.
- **Plan cards** (`.plan`): the grown-ups' cost, safety and "what you need at home" cards, on `oc-card`.
- **The mission book**: paper stays paper in dark mode (the `mission-book` pattern's print tokens).
