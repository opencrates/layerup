# Working on this crate

Read README.md first: it explains the single-source layout and what `tools/check.py` enforces (the rules live in the Open Crate format, SPEC.md: https://github.com/opencrates/format). LayerUp mirrors
[Skywave](https://github.com/opencrates/skywave)'s structure; its tools and tests are adapted copies of Skywave's,
with the same names, so the Open Crate format can be drawn from both.

Rules:
- Words: a grown-up makes the crate (orders, prints, packs); the kid builds what's in it; someone designs a
  crate. Don't use "make" for anything else on the pages (a test checks). Skywave-style terms: Missions, not Boxes
  ("Mission 4's box" for the physical box). The four tiers are ranks, so they never clash with per-mission levels.
- Facts live in `kit/`. Change them there, never in generated output (`site/dist`), then run `tools/build_site.py`.
- When a design, firmware, Print List or lesson lands in the repo, move its feature from `planned` to `built` in
  `kit/features.yaml` in the same commit; check.py fails if the file isn't at its `path`.
- Don't write build steps from memory of a product's manual. If a step isn't confirmed on a real build, put what's
  unconfirmed in its `verify:` field. A part whose fit isn't proven is `price_status: test` and names its bench test.
- Nothing here is for sale. Never add prices charged to families, margins or subscription terms, and never publish
  the original LayerUp pricing artifacts. Part retail prices with a quoted date are fine.
- No family's location, names or contact details anywhere. The git-ignored `.private-words` file lists words that
  must never be published; the tests scan the repo and site for them.
- Validate before handing anything back: `uv run python tools/check.py`, `uv run pytest --cov=tools`, build the
  site and look at it.
- Never break a real file to see if a test notices, not even for a moment: other sessions and reviewers test the same
  folder. Make the break in a copy of the repo (Skywave's `tools/try_breaks.py` does this: `uv run python
  tools/try_breaks.py FILE BREAKS TESTS` from a Skywave checkout) and throw the copy away.
- A stuck test ends the whole pytest run after 120 seconds (`pytest-timeout`, thread method). Fix the stuck one first:
  tests that failed earlier in that run show only as an `F`.
- Commits are GPG-signed and end with `Co-Authored-By: AI`.
