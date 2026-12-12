# LayerUp: an Open Crate

**Build a real 3D printer, then upgrade it every month. Ages 10+ (target), with a grown-up.** In the first box your
kid builds a real, widely used printer from a kit: the Original Prusa MK4S. Each mission after that gives it a new power:
- color swaps;
- a camera;
- a quiet, filtered enclosure;
- a "brain" that lights up when a print is done;
- and finally five-color printing.

Along the way they design and print things they keep: a rover, a phone case, a glowing lamp, and fixes for things
around the house.

> **Status: early idea. You can't run this crate today.** Its parts were researched on 2026-11-24
> (`kit/parts.yaml`), but nobody has built LayerUp yet. Mission 1 has a draft guide; the Print Lists and
> printed-part designs don't exist. If you want to help design it, see "What's not done" and open an issue.

LayerUp is part of [Open Crates](https://opencrates.org/): open-source build crates for kids. Nothing is sold here.
A grown-up makes the crate, buying each mission's parts from the list. The kid builds what's in it. LayerUp isn't
affiliated with Prusa Research.

Site: the kid page (`index.html`), the grown-ups' crate guide (`crate.html`: every box as one order per store, how
early to order, cost trade-offs) and the build guides with printable mission books (`guide/`), built from this repo
and published by GitHub Pages at https://opencrates.org/layerup/.

## How it would work

- **You make the crate.** Each mission's box lists its parts, what each one does, a US price, and where to buy it.
  Order the parts, print the mission book and the month's Print List (ten tested models for that month's power,
  sorted by how long they take), pack the box, pick the day.
- **Your kid upgrades the printer.** It's real building with screws, clips and plugs. The printer prints some of
  its own upgrade parts first.
- **Then they do the project.** They use the new power on something real, plus a design lesson that starts in
  Tinkercad and moves to Onshape at 13.
- **Fix-it tickets.** The family hands over requests ("a hook for my keys"), and the kid designs and prints the
  fixes. Real requests from people at home are what keep a tool in use.
- **A tool tray that grows.** Every mission adds a printed [Gridfinity](https://gridfinity.xyz/) bin for its tools,
  so by Mission 12 every tool has a home.
- **Four ranks.** Builder (Missions 1–3), Designer (4–6), Engineer (7–9) and Master Builder (10–12). Finishing a
  rank earns an engraved plate that bolts onto the printer.

The twelve missions, their parts and what they cost are on the [kid page](https://opencrates.org/layerup/) and in the
[crate guide](https://opencrates.org/layerup/crate.html), generated from `kit/`. The year comes to about $2,300 in
parts at US retail before shipping, mostly the printer kit, the enclosure and the five-color unit; many rows are still
estimates. If you already own an MK4S, skip most of Mission 1.

A pre-built printer (a Bambu A1 mini combo, about $300–400) prints four colors on day one and is a great choice if
you just want prints. LayerUp is for a kid who wants to know how every part works, because they built it and keep
improving it.

## Safety (the rules every mission keeps)

- **Plastics:** PLA, PETG and TPU only (plus PLA blends like glow, wood and silk, with the hardened nozzle). No ABS
  or ASA, carbon fiber, resin, lasers, drag knives, solvents, or food-contact prints.
- **Heat:** the nozzle runs at 215–290 °C and the bed at 60–85 °C, so hands off while it's hot. Every mission lists the
  steps that need a grown-up: the first heat-up, hot nozzle swaps, lifting the printer.
- **Air:** put the printer in a room you can air out, not a bedroom, away from return vents. Mission 4 adds Prusa's
  enclosure early in the year, with a filter box you print. That filter is a LayerUp design that doesn't exist yet;
  Prusa's own filtration add-on is the fallback.
- **Fire:** a smoke alarm near the printer, and someone home while it runs. The camera is for checking in, not for
  leaving it alone.
- **Enclosure door:** prop it open for PLA prints, which can jam when it gets warm; close it for PETG and TPU. (To
  confirm: bench test `pla-in-enclosure`.)
- **Batteries:** the rover runs on AA batteries, with no loose lithium cells.

## What you need at home

- A Windows, Mac or Linux computer for the slicer, the free program that turns a 3D model into printer
  instructions.
- Wi-Fi, and a parent's phone for the camera and rover missions.
- A sturdy table about 55 × 55 cm to start, growing to about 90 × 60 cm by Mission 11.
- Filament after the first spools: about $15–25 a month for a kid who prints a lot. The printer takes any 1.75 mm filament.
- Time: Mission 1 is a co-build. Prusa quotes about 8 hours for an adult; plan 12–16 hours over two or three weekends
  with a 10–12-year-old. After that, most missions take a few hours.

## Accounts and privacy

Tinkercad needs a parent's approval under 13. The camera and printer accounts belong to the parent, and the camera
points only at the printer. Nothing leaves the home unless a grown-up approves it: Mission 3's camera snapshots and
Mission 12's published design go through the parent's account. Sharing designs online is optional.

## What's not done

- **Guides:** Mission 1 has a draft guide that follows Prusa's assembly manual chapter by chapter; its times and
  who-does-what are guesses until a kid builds one. Missions 2–12 have parts lists only.
- **Everything in `kit/features.yaml`:** Print Lists, design lessons, the fix-it ticket pad and builder's log, the
  printed-part designs (filter box, camera mounts, pen holder, belt gauge, starter rover body, rank plate art), the
  "brain" firmware for an ESP32 that reads the printer's status from PrusaLink, and the rover firmware. All planned.
- **Bench tests** on a real build: all twelve in `kit/bench.yaml` are open.

## One source of truth

Every fact lives in exactly one place. Everything else is generated from it and checked against it, the same way
[Skywave](https://github.com/opencrates/skywave) works.

| What | Where | Generated into |
|---|---|---|
| Parts, prices, stores, delivery days, quote dates | `kit/parts.yaml` | crate guide, guide "What to buy" tables, the kid page's costs |
| Everything LayerUp has to deliver, and its status | `kit/features.yaml` | guide badges ("Still to design"), the crate guide's help list |
| Mission copy, box contents, guide steps | `kit/missions/NN-*.yaml` | kid page, crate guide, guide pages, printable mission book |
| The four ranks | `kit/ranks.yaml` | kid page; checked against each mission's rank |
| Checks a real build has to pass | `kit/bench.yaml` | guide badges, the crate guide's help list |
| Why the MK4S, safety sources, risks | `docs/research.md` | (read it) |
| The pages' colors | `design/theme.json` (on the [Open Crates design system](https://github.com/opencrates/format/blob/main/DESIGN.md)) | every page, the reference page at `design/`; see `design/README.md` |

`tools/check.py` runs the shared Open Crate check; its rules live in the [Open Crate format](https://github.com/opencrates/format) (its SPEC.md), and `kit/crate.yaml` sets this crate's own options. It fails if any of these drift apart:

- two parts share an id, an id doesn't start with its mission number, or a part is bought with a later box;
- a part has no price, an unknown store or price status, or a price marked `ok` with no quoted date;
- a part marked `test` (fit not proven) names no bench test, or names one `kit/bench.yaml` doesn't have;
- a store's delivery days aren't `[fewest, most]`;
- a feature is listed twice, has an unknown status or kind, or has no path;
- a feature is marked built but its file isn't in the repo at its path;
- a mission file and `features.yaml` disagree about which mission owns a feature;
- a mission has no file (or two), or a mission number is outside 1–12;
- a mission's rank isn't the one `kit/ranks.yaml` gives its number;
- the parts list and a mission file name a mission differently;
- a guide marked `draft` or `ready` has no steps, or a step is missing its title, who, minutes, text or check;
- a step uses a part that isn't in `parts.yaml` or arrives in a later mission, or a feature from a later mission;
- a part is in the box but no guide step uses it;
- a step names a bench test that doesn't exist;
- a guide marked `ready` still has `verify:` notes, relies on a planned feature, or on a bench test that hasn't
  passed (warnings while `draft`);
- a bench test is listed twice, has an unknown status, or is marked passed or failed with no result;
- kit page text contains markup (the pages show it as HTML, so it must be plain words).

`tests/test_tools.py` breaks a copy of the kit in each of these ways and checks the error appears. It also builds the
site and checks it: every placeholder filled, the kid page and crate guide agree on costs, links resolve, kit text is
escaped, "make" only ever means making the crate, nothing reads as selling, and no word from `.private-words`
appears anywhere in the repo.

Prices quoted more than 60 days ago are warnings. Feature status moves `planned -> built -> bench-tested ->
family-tested`. A guide moves `not-written -> draft -> ready` once every step has a family's "this worked".

## Work on it

```bash
uv sync
uv run python tools/check.py        # sync check
uv run pytest --cov=tools           # the check's rules and the built site
uv run python tools/build_site.py   # site/dist
```

CI runs all three on every push and publishes `site/dist` to GitHub Pages from `main`.

## Help out

Open an issue for a price you checked, a dead link, a part that didn't fit, or a guide step that worked or tripped
you up (each step's buttons open one for you). Pull requests are welcome: change facts in `kit/`, then run the
commands above. Never put a family's location, names or contact details in an issue, a commit or the kit.
Maintainers can list words that must never be published in a git-ignored `.private-words` file (one per line);
the tests then fail if any of them appears anywhere in the repo or on the site.

## License

Code: MIT (`LICENSE`). Kit content and docs: CC BY-SA 4.0 (`LICENSE-content`). Prusa, Original Prusa, MK4S and
PrusaLink belong to Prusa Research; LayerUp isn't affiliated with them. The name "LayerUp" still needs a trademark
check in toys and educational kits.
