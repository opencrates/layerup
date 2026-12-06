# LayerUp: an Open Crate

**Build a real 3D printer, then upgrade it every month. Ages 10+ (target), with a grown-up.** In the first box your
kid builds a real, widely used printer from a kit: the Original Prusa MK4S. Each box after that gives it a new power:
- color swaps;
- a camera;
- a quiet, filtered enclosure;
- a "brain" that lights up when a print is done;
- and finally five-color printing.

Along the way they design and print things they keep: a rover, a phone case, a glowing lamp, and fixes for things
around the house.

> **Status: early idea. You can't run this crate today.** Its parts were researched on 2026-11-24
> (`kit/parts.yaml`), but nobody has built LayerUp yet, and its guides, Print Lists and printed-part designs don't
> exist. If you want to help design it, see "What's not done" and open an issue.

LayerUp is part of [Open Crates](https://opencrates.org/): open-source build crates for kids. Nothing is sold here.
A grown-up makes the crate, buying each box's parts from the list. The kid builds what's in it. LayerUp isn't
affiliated with Prusa Research.

## How it would work

- **You make the crate.** Each box lists its parts, what each one does, a US price, and where to buy it
  (`kit/parts.yaml`). Order the parts, print the box's guide and Print List (ten tested models for that month's
  power, sorted by how long they take), pack the box, pick the day.
- **Your kid upgrades the printer.** It's real building with screws, clips and plugs. The printer prints some of
  its own upgrade parts first.
- **Then they do the project.** They use the new power to create something real, plus a design lesson that starts
  in Tinkercad and moves to Onshape at 13.
- **Fix-it tickets.** The family hands over requests ("a hook for my keys"), and the kid designs and prints the
  fixes. Real requests from people at home are what keep a tool in use.
- **A tool tray that grows.** Every box adds a printed [Gridfinity](https://gridfinity.xyz/) bin for its tools, so
  by Box 12 every tool has a home.

## The 12 boxes, in four levels

| Box | Level | Name | The new power | Parts (US retail) |
|---|---|---|---|---|
| 1 | Builder | Build It | build the whole printer, frame up | $750 |
| 2 | Builder | Two Colors | a starry print sheet, plus color swaps layer by layer | $93 |
| 3 | Builder | Eyes On | a camera and light bar, on mounts the printer prints itself | $66 |
| 4 | Designer | Stealth Mode | Prusa's enclosure: clear walls, a door, a filter you print | $379 |
| 5 | Designer | Flex & Tough | a satin sheet and a filament dryer for bendy and tough plastics | $163 |
| 6 | Designer | Brains | a tiny computer that talks to the printer: light tower, spool scale, air readout | $104 |
| 7 | Engineer | Moving Parts | bearings, magnets, springs, motors, and a rover with its own brain | $67 |
| 8 | Engineer | Pit Crew | a big 0.6 mm nozzle, a maintenance kit, and a pen tool | $54 |
| 9 | Engineer | Wild Materials | a hardened nozzle for glow-in-the-dark and wood-filled plastics | $131 |
| 10 | Master Builder | Five Colors, Part 1 | build the five-color unit gear by gear and mount it | $394 |
| 11 | Master Builder | Five Colors, Part 2 | tune it up to all five colors | $50 |
| 12 | Master Builder | The Showcase | use every power on one project of your own | $39 |

**About $2,300 in parts for the year,** at US retail on 2026-11-24 before shipping. The printer kit ($657),
enclosure and five-color unit are most of it. Many rows are still estimates, so treat the total as a starting
point. If you already own an MK4S, skip most of Box 1.

A pre-built printer (a Bambu A1 mini combo, about $300–400) prints four colors on day one and is a great choice if
you just want prints. LayerUp is for a kid who wants to know how every part works, because they built it and keep
improving it. Each box's project, design lesson, build time, grown-up steps and tool bin are in `kit/boxes.yaml`.

## Safety (the rules every box keeps)

- **Plastics:** PLA, PETG and TPU only (plus PLA blends like glow, wood and silk, with the hardened nozzle). No ABS
  or ASA, carbon fiber, resin, lasers, drag knives, solvents, or food-contact prints.
- **Heat:** the nozzle runs at 215–290 °C and the bed at 60–85 °C, so hands off while it's hot. Every box lists the
  steps that need a grown-up: the first heat-up, hot nozzle swaps, lifting the printer.
- **Air:** put the printer in a room you can air out, not a bedroom, away from return vents. Box 4 adds Prusa's
  enclosure early in the year, with a filter box you print. That filter is a LayerUp design that doesn't exist yet;
  Prusa's own filtration add-on is the fallback.
- **Fire:** a smoke alarm near the printer, and someone home while it runs. The camera is for checking in, not for
  leaving it alone.
- **Enclosure door:** prop it open for PLA prints, which can jam when it gets warm; close it for PETG and TPU. (To
  confirm: bench test 4.)
- **Batteries:** the rover runs on AA batteries, with no loose lithium cells.

## What you need at home

- A Windows, Mac or Linux computer for the slicer, the free program that turns a 3D model into printer
  instructions.
- Wi-Fi, and a parent's phone for the camera and rover boxes.
- A sturdy table about 55 × 55 cm to start, growing to about 90 × 60 cm by Box 11.
- Filament after the first spools: about $15–25 a month for a kid who prints a lot. The printer takes any 1.75 mm filament.
- Time: Box 1 is a co-build. Prusa quotes about 8 hours for an adult; plan 12–16 hours over two or three weekends
  with a 10–12-year-old. After that, most boxes are a few hours.

## Accounts and privacy

Tinkercad needs a parent's approval under 13. The camera and printer accounts belong to the parent, and the camera
points only at the printer. Sharing designs online is optional and parent-approved.

## What's not done

- **Guides** for each box (the Prusa manual covers Box 1's printer build), Print Lists of tested models, design
  lessons, and fix-it ticket pads.
- **Designs for the printed parts:** the enclosure filter, camera and light-bar mounts, the pen tool, the rover body,
  Gridfinity bins, and the plates a kid bolts on after finishing each level.
- **The "brain":** firmware for a small ESP32 board that reads the printer's status over the home network
  (Prusa's PrusaLink) and drives the light tower and spool scale.
- **Bench tests** on a real build. The full list is in `docs/research.md`.

## Files

- `kit/boxes.yaml`: the 12 boxes and four levels.
- `kit/parts.yaml`: every part by box, with price, status (confirmed, bench-test, estimate), store and link.
- `docs/research.md`: why the MK4S, how the year fits together, safety sources, risks, and the bench tests to run.

## License

Code: MIT (`LICENSE`). Kit content and docs: CC BY-SA 4.0 (`LICENSE-content`). Prusa, Original Prusa, MK4S and
PrusaLink belong to Prusa Research; LayerUp isn't affiliated with them. The name "LayerUp" still needs a trademark
check in toys and educational kits.
