# LayerUp research notes (2026-11-24)

These notes come from the parts research for LayerUp. Prices are US retail at quantity 1, from prusa3d.com, Printed
Solid, Creality, Adafruit, SparkFun and other US stores; Amazon prices couldn't be checked. Parts are in
`kit/parts.yaml`.

## Why build a printer at all

We found no one offering this. Kids' printers (Toybox, Aoseed, Bambu A1 mini) arrive ready to print. 3D-printing subscriptions
are filament samples or adult project kits. STEM boxes ship a different project every month. The only build-a-printer
series was an adult partwork that ended in 2015: Eaglemoss "3D Create & Print", 90 issues, about £700. The closest
kid precedent is GoBox: one robot that gains a part each month, for ages 13+.

Bambu Lab launched MakerKids on 2026-11-18: free project lessons for families, grouped by age. Free lessons and a
pre-built printer cover "get prints". LayerUp is about building the machine and understanding it.

## Why the Original Prusa MK4S kit

- It's a real build with pre-cut cables and no soldering, and an illustrated manual.
- Safety and reliability: nozzle-sensor auto-leveling, a filament sensor, power-loss recovery, and thermal runaway
  protection.
- It has the deepest official upgrade tree: camera, nozzles, sheets, and the MMU3 five-material unit.
- Time: Prusa quotes about 8 hours for an adult; plan 12–16 for a 10–12-year-old.
- Printers under $300 arrive about 95% assembled, which removes the build.

The enclosed CORE One kit (about $925) is the alternative if the enclosure should be built in.

## How the year fits together

Almost every mission changes the printer, adds a project and a design lesson, and leaves something to keep. Missions that
had drifted into standalone projects were wired back into the printer:
- the ESP32 becomes the printer's status light and spool scale, through PrusaLink's local API;
- the rover uses Mission 5's printed tires and gets its own second brain;
- the pen tool joins the Mission 8 pit-crew box.

Scanning and a vinyl cutter were dropped. The filtered enclosure moved up to Mission 4. The five-color unit is split
across Missions 10–11, so the finale doesn't depend on a first-try calibration.

## Why kids quit, and what each box does about it

Families who stop using home printers name the same five reasons:
1. A failed first print.
2. Long prints.
3. Leveling and clogs.
4. "Nothing to print."
5. The parent ends up doing it.

LayerUp's answers:
- a named first print that takes about 15 minutes (to be sliced and tested: bench test `named-first-print`);
- a spare nozzle in Mission 1;
- Print Lists sorted by time, with picks under 30 minutes;
- the Mission 8 pit-crew kit;
- family fix-it tickets;
- every grown-up step listed on its mission.

## Safety sources

PLA, PETG and TPU only: no ABS, resin, carbon fiber or lasers. UL Chemical Insights reports that HEPA-plus-carbon
enclosures sharply cut peak particles in tests, and recommends keeping printers out of bedrooms and away from HVAC
returns. NIOSH has similar guidance. The Mission 4 filter is a LayerUp design, not the tested product, so claim no
percentage for it.

## Risks

- **One printer company.** The MK4S is late in its life, with the CORE One line as its successor. Keep the missions
  defined by what they add, so the printer can change.
- **The five-color unit.** The MMU3 is the year's hardest build, 4–8 hours plus calibration. Splitting it across two
  missions and writing a troubleshooting page are the mitigations.

## Bench tests to run on a real build

The list now lives in `kit/bench.yaml`, where each test has an id that parts and guide steps point at, and a
status (open, passed, failed) with what was found.
