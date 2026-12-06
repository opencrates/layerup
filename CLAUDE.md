# Working on this crate

Read README.md first. This crate is an early idea: the kit files under `kit/` were generated from the original
parts research (2026-11-24) and are now the single source of truth. Edit them directly.

Rules:
- Words: a grown-up makes the crate (orders, prints, packs); the kid builds what's in it; someone designs a
  crate. Don't use "make" for anything else.
- Facts live in `kit/`. If you add a site or mission books later, generate them from `kit/`, the way
  [Skywave](https://github.com/opencrates/skywave) does.
- Nothing here is for sale. Never add prices charged to families, margins or subscription terms. Part retail prices
  with a "checked" date are fine.
- No family's location, names or contact details anywhere. A git-ignored `.private-words` file may list words that
  must never be published; check new text against it.
- Don't write build steps from memory of a product's manual. Mark anything unconfirmed as bench-test or estimate.
- Commits are GPG-signed; commit and push only when the maintainer asks.
