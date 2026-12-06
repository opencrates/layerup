"""Keeps LayerUp's parts, features, missions, guide and bench tests in step. Run before every commit (CI runs it too).

    uv run python tools/check.py

Errors fail the check. Warnings are printed but pass. tests/test_tools.py breaks a copy of the kit in every way
listed in the README and makes sure each one is caught. Adapted from Skywave's tools/check.py: LayerUp has no app,
so a feature counts as built when its file is in the repo, and bench tests are checks on a real build (kit/bench.yaml)
rather than pytest functions.
"""
from __future__ import annotations

import re
import sys
from datetime import date
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
STATUS = ["planned", "built", "bench-tested", "family-tested"]
KINDS = ("firmware", "design", "print-list", "lesson", "doc")
PRICE_STATUS = ("ok", "test", "est")
BENCH_STATUS = ("open", "passed", "failed")
STALE_DAYS = 60
MISSIONS = 12
WHO = ("kid", "grown-up", "grown-up helps", "together")
KINDS_OF_ROW = ("part", "optional", "shipping")
PAGE_FIELDS = ("tile", "pitch", "project", "design_lesson", "keep", "label", "grown_up_steps", "tool_bin", "box_items")


def a_list(v) -> bool:
    return isinstance(v, list)


def load(root: Path):
    kit = root / "kit"
    parts = yaml.safe_load((kit / "parts.yaml").read_text())
    features = yaml.safe_load((kit / "features.yaml").read_text())["features"]
    missions = [yaml.safe_load(p.read_text()) | {"_file": p.name} for p in sorted((kit / "missions").glob("*.yaml"))]
    return parts, features, missions


def optional(root: Path, name: str, key: str) -> list:
    f = root / "kit" / name
    return (yaml.safe_load(f.read_text()) or {}).get(key, []) if f.exists() else []


def whole(n) -> bool:
    return isinstance(n, int) and not isinstance(n, bool)


def run(root: Path = ROOT, today: date | None = None) -> tuple[list[str], list[str], dict]:
    errors: list[str] = []
    warnings: list[str] = []
    err, warn = errors.append, warnings.append
    parts_doc, features, missions = load(root)
    today = today or date.today()

    # bench tests: the checks a real build has to pass
    bench = {}
    for b in optional(root, "bench.yaml", "tests"):
        bid = b.get("id", "?")
        if bid in bench:
            err(f"bench.yaml: test {bid} is listed twice")
        bench[bid] = b
        if not whole(b.get("mission")):
            err(f"bench.yaml: {bid} needs the mission it belongs to")
        if b.get("status") not in BENCH_STATUS:
            err(f"bench.yaml: {bid} status should be one of {', '.join(BENCH_STATUS)}")
        elif b["status"] != "open" and not b.get("result"):
            err(f"bench.yaml: {bid} is {b['status']}; say what was found in result")
        if not b.get("title") or not b.get("what"):
            err(f"bench.yaml: {bid} needs a title and what to test")

    # parts: unique ids, real prices, fresh quotes, known stores, unproven fits named by a bench test
    part_mission: dict[str, int] = {}
    feature_rows: list[tuple[str, int]] = []
    for m in parts_doc["missions"]:
        for row in m["rows"]:
            if "feature" in row:
                feature_rows.append((row["feature"], m["mission"]))
                continue
            pid = row["id"]
            if pid in part_mission:
                err(f"parts.yaml: part id {pid} is used twice")
            if not pid.startswith(f"m{m['mission']:02d}-"):
                err(f"parts.yaml: {pid} is listed under mission {m['mission']}; ids start with their mission number")
            part_mission[pid] = m["mission"]
            if row.get("kind") not in KINDS_OF_ROW:
                err(f"parts.yaml: {pid} kind should be one of {', '.join(KINDS_OF_ROW)}; without it the part counts nowhere")
            for k in ("name", "model"):
                if not isinstance(row.get(k), str) or (k == "name" and not row[k]):
                    err(f"parts.yaml: {pid} needs a {k}" + (" ('' if there's none)" if k == "model" else ""))
            if row.get("link") is not None and not str(row["link"]).startswith("https://"):
                err(f"parts.yaml: {pid} link should start with https://")
            bw = row.get("buy_with")
            if bw is not None and not (whole(bw) and 1 <= bw < m["mission"]):
                err(f"parts.yaml: {pid} is bought with box {bw!r}; that has to be an earlier box")
            if row.get("store") not in (parts_doc.get("stores") or {}):
                err(f"parts.yaml: {pid} comes from store {row.get('store')!r}, which the stores list doesn't have")
            if not isinstance(row.get("price"), (int, float)) or isinstance(row.get("price"), bool):
                err(f"parts.yaml: {pid} has no price")
            ps = row.get("price_status")
            if ps not in PRICE_STATUS:
                err(f"parts.yaml: {pid} price_status should be one of {', '.join(PRICE_STATUS)}")
            if ps == "ok":
                q = row.get("quoted")
                if not q:
                    err(f"parts.yaml: {pid} is marked ok but has no quoted date")
                else:
                    try:
                        when = date.fromisoformat(str(q))
                    except ValueError:
                        err(f"parts.yaml: {pid} quoted date {q!r} should look like 2026-11-24")
                    else:
                        if (today - when).days > STALE_DAYS:
                            warn(f"parts.yaml: {pid} price was quoted {q}, more than {STALE_DAYS} days ago")
            if ps == "test" and not row.get("bench"):
                err(f"parts.yaml: {pid}'s fit is still being tested; name the bench test that will prove it")
            if not a_list(row.get("bench", [])):
                err(f"parts.yaml: {pid} bench should be a list, like [camera]")
            for b in row.get("bench", []) if a_list(row.get("bench", [])) else []:
                if b not in bench:
                    err(f"parts.yaml: {pid} names bench test {b}, which kit/bench.yaml doesn't have")

    for key, st in (parts_doc.get("stores") or {}).items():
        if st.get("url") is not None and not str(st["url"]).startswith("https://"):
            err(f"parts.yaml: store {key} url should start with https://")
        days = st.get("days")
        if not (isinstance(days, list) and len(days) == 2 and all(whole(d) for d in days) and 0 <= days[0] <= days[1]):
            err(f"parts.yaml: store {key} needs days as [fewest, most]")

    # features: unique ids, known status and kind; built means the file is really here
    fmap = {}
    for f in features:
        if f["id"] in fmap:
            err(f"features.yaml: {f['id']} is listed twice")
        if f["status"] not in STATUS:
            err(f"features.yaml: {f['id']} has unknown status {f['status']}")
        if f.get("kind") not in KINDS:
            err(f"features.yaml: {f['id']} kind should be one of {', '.join(KINDS)}")
        if not f.get("path"):
            err(f"features.yaml: {f['id']} needs a path, where its file will live")
        elif f["status"] != "planned" and not (root / f["path"]).exists():
            err(f"features.yaml: {f['id']} is marked {f['status']} but {f['path']} isn't in the repo")
        fmap[f["id"]] = f
    for fid, n in feature_rows:
        if fid not in fmap:
            err(f"parts.yaml: row points at feature {fid}, which features.yaml doesn't have")
        elif fmap[fid]["mission"] != n:
            err(f"parts.yaml: mission {n} lists feature {fid}, which features.yaml puts in mission {fmap[fid]['mission']}")

    # the parts list names each mission the way its mission file does
    names = {m.get("mission"): m.get("name") for m in missions}
    for pm in parts_doc["missions"]:
        if pm.get("mission") in names and pm.get("name") != names[pm["mission"]]:
            err(f"parts.yaml: mission {pm['mission']} is called {pm.get('name')!r}, but its mission file calls it {names[pm['mission']]!r}")

    # every mission has exactly one parts-list entry and one mission file
    listed = [pm.get("mission") for pm in parts_doc["missions"]]
    for n in range(1, MISSIONS + 1):
        if listed.count(n) != 1:
            err(f"parts.yaml: mission {n} should be listed once, not {listed.count(n)} times")
    numbers = [m.get("mission") for m in missions]
    for n in range(1, MISSIONS + 1):
        if numbers.count(n) == 0:
            err(f"kit/missions: no file for mission {n}")
        elif numbers.count(n) > 1:
            err(f"kit/missions: mission {n} has {numbers.count(n)} files")
    used_numbers = ({f.get("mission") for f in features} | {m.get("mission") for m in parts_doc["missions"]} | set(numbers)
                    | {b.get("mission") for b in bench.values()})
    for n in used_numbers:
        if not whole(n) or not 1 <= n <= MISSIONS:
            err(f"mission {n!r} isn't a whole number from 1 to {MISSIONS}")

    # ranks: each mission's rank is the one whose range holds it
    ranks = optional(root, "ranks.yaml", "ranks")
    rank_of = {n: r.get("name") for r in ranks for n in range(r.get("first", 0), r.get("last", -1) + 1)}
    for m in missions:
        if ranks and m.get("rank") != rank_of.get(m.get("mission")):
            err(f"{m['_file']}: rank is {m.get('rank')!r}, but kit/ranks.yaml puts mission {m.get('mission')} in {rank_of.get(m.get('mission'))!r}")

    # missions and guide steps
    seen_steps = set()
    for m in missions:
        n, where = m["mission"], m["_file"]
        for fid in m.get("features", []):
            if fid not in fmap:
                err(f"{where}: lists feature {fid}, which features.yaml doesn't have")
            elif fmap[fid]["mission"] != n:
                err(f"{where}: lists {fid}, which features.yaml puts in mission {fmap[fid]['mission']}")
        mine = {fid for fid, f in fmap.items() if f["mission"] == n}
        for fid in mine - set(m.get("features", [])):
            err(f"{where}: features.yaml gives this mission {fid}, but the mission file doesn't list it")
        page = m.get("page") or {}
        for k in PAGE_FIELDS:
            if not page.get(k):
                err(f"{where}: page needs {k} (the kid page and crate guide show it)")
        guide = m.get("guide") or {}
        ready = guide.get("status") == "ready"
        if guide.get("manual") is not None and not str(guide["manual"]).startswith("https://"):
            err(f"{where}: guide manual should be an https:// link")
        steps = guide.get("steps") or []
        if guide.get("status") not in ("not-written", "draft", "ready"):
            err(f"{where}: guide status should be not-written, draft or ready")
        if guide.get("status") in ("draft", "ready") and not steps:
            err(f"{where}: guide is marked {guide['status']} but has no steps")
        used = set()
        for st in steps:
            sid = st.get("id", "?")
            if sid in seen_steps:
                err(f"{where}: step id {sid} is used twice")
            seen_steps.add(sid)
            if not sid.startswith(f"m{n:02d}-s"):
                err(f"{where}: step id {sid} should start with m{n:02d}-s")
            for k in ("title", "who", "minutes", "text", "check"):
                if not st.get(k):
                    err(f"{where} {sid}: missing {k}")
            if st.get("minutes") and not (whole(st["minutes"]) and st["minutes"] > 0):
                err(f"{where} {sid}: minutes should be a whole number")
            for k in ("parts", "features", "bench"):
                if not a_list(st.get(k, [])):
                    err(f"{where} {sid}: {k} should be a list")
                    st[k] = []
            if st.get("who") and st["who"] not in WHO:
                err(f"{where} {sid}: who should be one of {', '.join(WHO)}")
            for pid in st.get("parts", []):
                if pid not in part_mission:
                    err(f"{where} {sid}: uses part {pid}, which parts.yaml doesn't have")
                elif part_mission[pid] > n:
                    err(f"{where} {sid}: uses {pid}, which doesn't arrive until mission {part_mission[pid]}")
                used.add(pid)
            for fid in st.get("features", []):
                if fid not in fmap:
                    err(f"{where} {sid}: mentions feature {fid}, which features.yaml doesn't have")
                elif fmap[fid]["mission"] > n:
                    err(f"{where} {sid}: mentions {fid}, which doesn't arrive until mission {fmap[fid]['mission']}")
                elif fmap[fid]["status"] == "planned":
                    (err if ready else warn)(f"{where} {sid}: the guide relies on {fid}, which is still planned")
            for t in st.get("bench", []):
                if t not in bench:
                    err(f"{where} {sid}: names bench test {t}, which kit/bench.yaml doesn't have")
                elif bench[t].get("status") != "passed":
                    (err if ready else warn)(f"{where} {sid}: relies on bench test {t}, which hasn't passed yet")
            if st.get("verify"):
                (err if ready else warn)(f"{where} {sid}: still to verify: {st['verify']}")
        if steps:
            box = {r["id"] for pm in parts_doc["missions"] if pm["mission"] == n for r in pm["rows"]
                   if "id" in r and r.get("kind") == "part"}
            for pid in sorted(box - used):
                err(f"{where}: part {pid} is in the box but no guide step uses it")

    # kit text is shown on the public pages as HTML: plain words only, never markup
    def strings(v):
        if isinstance(v, str):
            yield v
        elif isinstance(v, dict):
            for x in v.values():
                yield from strings(x)
        elif isinstance(v, list):
            for x in v:
                yield from strings(x)
    for m in missions:
        if not re.fullmatch(r"#[0-9A-Fa-f]{6}", str(m.get("color", ""))):
            err(f"{m['_file']}: color should be a hex color like #6B4FA0")
        for text in strings({k: m.get(k) for k in ("name", "rank", "page", "guide")}):
            if re.search(r"[<>\"`]|&\w+;|&#", text):
                err(f"{m['_file']}: page text has markup ({text[:40]!r}); the pages show kit text as HTML, so use plain words")

    counts = {"parts": len(part_mission), "features": len(fmap), "steps": len(seen_steps), "bench": len(bench),
              "built": sum(f["status"] != "planned" for f in fmap.values())}
    return errors, warnings, counts


def main() -> int:
    errors, warnings, c = run()
    for w in warnings:
        print("warning:", w)
    for e in errors:
        print("ERROR:", e)
    print(f"\n{len(errors)} errors, {len(warnings)} warnings. "
          f"{c['parts']} parts, {c['features']} features ({c['built']} built), {c['steps']} guide steps, "
          f"{c['bench']} bench tests.")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
