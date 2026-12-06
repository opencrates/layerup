"""Build LayerUp's public site from kit/: the kid page, the grown-ups' crate guide, the build guides and the
printable mission books. Output goes to site/dist/.

    uv run python tools/build_site.py

Nothing here is written by hand: change kit/*.yaml and rebuild. GitHub Pages publishes site/dist.
Adapted from Skywave's tools/build_site.py: same page builders and helpers, without the parts only an app-driven
crate needs (levels, patches, Command Center).
"""
from __future__ import annotations

import html
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlencode

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from theme import with_theme  # noqa: E402  (light/dark on every page; see tools/theme.py)

ROOT = Path(__file__).resolve().parents[1]
KIT, DIST = ROOT / "kit", ROOT / "site" / "dist"
REPO = "opencrates/layerup"
CRATE = "LayerUp"
WHO = {"kid": "Kid", "grown-up": "Grown-up", "grown-up helps": "Kid, grown-up helps", "together": "Together"}
e = html.escape


def prep_time(m) -> str:
    """The grown-up's prep for a box, as kit/missions says: 'about 45 min', marked as an estimate until timed."""
    p = m["prep"]
    return f"about {p['minutes']} min" + ("" if p.get("timed") else " (estimate)")


def prep_average(missions) -> int:
    """The average prep per box, to the nearest 5 minutes."""
    return 5 * round(sum(m["prep"]["minutes"] for m in missions) / len(missions) / 5)


def kit_version() -> str:
    try:
        return subprocess.run(["git", "describe", "--tags", "--always", "--dirty"], cwd=ROOT, capture_output=True, text=True).stdout.strip() or "dev"
    except OSError:
        return "dev"


def load():
    parts = yaml.safe_load((KIT / "parts.yaml").read_text())
    features = {f["id"]: f for f in yaml.safe_load((KIT / "features.yaml").read_text())["features"]}
    missions = [yaml.safe_load(p.read_text()) for p in sorted((KIT / "missions").glob("*.yaml"))]
    return parts, features, missions


def load_bench() -> dict:
    f = KIT / "bench.yaml"
    return {b["id"]: b for b in (yaml.safe_load(f.read_text()) or {}).get("tests", [])} if f.exists() else {}


def load_ranks() -> list[dict]:
    f = KIT / "ranks.yaml"
    return (yaml.safe_load(f.read_text()) or {}).get("ranks", []) if f.exists() else []


# ---------- money and orders (same rules as Skywave's crate guide) ----------

LOCAL = {"print"}                                     # nothing to order ahead
GENERIC = {"online", "print", "printables"}           # buy anywhere, or print it
STATUS_TAG = {"test": '<span class="st test">fit being tested</span>', "est": '<span class="st est">estimate</span>'}


def first_sentence(text: str) -> str:
    return re.split(r"(?<=[.!?])\s", text.strip(), maxsplit=1)[0]


def usd(v: float, cents: bool = True) -> str:
    return f"${v:,.2f}" if cents and v != int(v) else f"${v:,.0f}"


def box_rows(parts_doc, n: int) -> list[dict]:
    """What box n's orders hold: its own parts, less any bought with an earlier box, plus later boxes' parts that
    are bought with this one (marked for_box), so each box's total is what its orders really cost."""
    own = [r for pm in parts_doc["missions"] if pm["mission"] == n for r in pm["rows"] if "id" in r and r.get("buy_with", n) == n]
    early = [dict(r, for_box=pm["mission"]) for pm in parts_doc["missions"] if pm["mission"] != n
             for r in pm["rows"] if "id" in r and r.get("buy_with") == n]
    return own + early


def bought_earlier(parts_doc, n: int) -> list[dict]:
    return [r for pm in parts_doc["missions"] if pm["mission"] == n for r in pm["rows"] if "id" in r and r.get("buy_with", n) != n]


def box_cost(rows) -> float:
    return sum(r["price"] for r in rows if r.get("kind") in ("part", "shipping"))


def lead_days(r, stores) -> int:
    return (r.get("days") or stores[r["store"]]["days"])[1]


def box_lead(rows, stores) -> int:
    return max([lead_days(r, stores) for r in rows if r.get("kind") in ("part", "shipping")] or [0])


def weeks(days: int) -> str:
    w = -(-days // 7)
    return "a week" if w == 1 else f"{w} weeks"


def ahead(days: int) -> str:
    return "nothing to order ahead" if days <= 0 else f"order {weeks(days)} ahead"


def costs(parts_doc, missions) -> dict[int, float]:
    return {m["mission"]: box_cost(box_rows(parts_doc, m["mission"])) for m in missions}


def unquoted_share(parts_doc) -> float:
    """The share of the year's parts cost not yet checked at a store: estimates, and parts still being tested."""
    rows = [r for pm in parts_doc["missions"] for r in pm["rows"] if r.get("kind") == "part"]
    total = sum(r["price"] for r in rows) or 1
    return sum(r["price"] for r in rows if r.get("price_status") != "ok") / total


def biggest_after_first(cost: dict[int, float]) -> int:
    """Mission 1 is the printer, always the biggest; the useful number is the biggest box after it."""
    rest = {n: v for n, v in cost.items() if n != 1} or cost
    return max(rest, key=rest.get)


def escaped(v):
    """Every string in kit data, HTML-escaped."""
    if isinstance(v, str):
        return e(v, quote=True)
    if isinstance(v, list):
        return [escaped(x) for x in v]
    if isinstance(v, dict):
        return {k: escaped(x) for k, x in v.items()}
    return v


def missions_txt(ns: list[int]) -> str:
    return f"Mission {ns[0]}" if len(ns) == 1 else f"Missions {', '.join(map(str, ns[:-1]))} and {ns[-1]}"


def status_line(missions, bench: dict | None = None) -> str:
    bench = load_bench() if bench is None else bench
    drafts = [m["mission"] for m in missions if (m.get("guide") or {}).get("status") == "draft"]
    ready = [m["mission"] for m in missions if (m.get("guide") or {}).get("status") == "ready"]
    out = []
    if not ready and not any(b.get("status") != "open" for b in bench.values()):
        out.append(f"Early idea: nobody has built {CRATE} yet, so you can't run this crate today.")
    if ready:
        out.append(f"{missions_txt(ready)} {'has a' if len(ready) == 1 else 'have'} family-tested guide{'s' if len(ready) > 1 else ''}.")
    if drafts:
        out.append(f"{missions_txt(drafts)} {'has a draft guide' if len(drafts) == 1 else 'have draft guides'} waiting for a test build.")
    out.append("Every mission has a parts list; most prices are still estimates.")
    return " ".join(out)


# ---------- the kid page ----------

def mission_card(m, bench: dict | None = None) -> str:
    p = m["page"]
    bench = load_bench() if bench is None else bench
    items = "".join(f"<li>{e(x)}</li>" for x in p["box_items"])
    open_ = [b["title"] for b in bench.values() if b.get("mission") == m["mission"] and b.get("status") != "passed"]
    hedge = f'<p class="unproven"><b>Still to prove on a real build:</b> {e("; ".join(open_))}</p>' if open_ else ""
    return f"""<article class="mission" id="mission-{m['mission']}" style="--c:{e(m['color'])}">
<header><span class="n">{m['mission']}</span><div><span class="rank">{e(m['rank'])}</span><h3>{e(m['name'])}</h3></div></header>
<p class="power"><b>New power:</b> {e(p['tile'])}</p>
<p>{e(p['pitch'])}</p>
{hedge}<details class="more"><summary>Project, lesson and the box</summary>
<dl><dt>Project</dt><dd>{e(p['project'])}</dd><dt>Design lesson</dt><dd>{e(p['design_lesson'])}</dd><dt>You keep</dt><dd>{e(p['keep'])}</dd></dl>
<p class="inbox"><b>In the box</b></p><ul>{items}</ul><p class="meta">Build time: {e(p['label'])} · Grown-up: {e(p['grown_up_steps'])} · Tool bin: {e(p['tool_bin'])}</p>
<p class="meta">Your grown-up's prep for this box: {e(prep_time(m))}.</p></details>
</article>"""


def jump_list(missions) -> str:
    """Every mission as one small link, so a reader can go straight to the one they want."""
    return "".join(f'<li><a href="#mission-{m["mission"]}" style="--c:{e(m["color"])}"><b>{m["mission"]}</b>{e(m["name"])}</a></li>'
                   for m in missions)


def kid_page(missions, parts_doc=None, bench: dict | None = None) -> str:
    parts_doc = parts_doc or load()[0]
    bench = load_bench() if bench is None else bench
    tpl = (ROOT / "site/templates/kid.html").read_text()
    cost = costs(parts_doc, missions)
    later = sorted(v for n, v in cost.items() if n != 1)
    big = biggest_after_first(cost)
    name = {m["mission"]: m["name"] for m in missions}
    ranks = "".join(f'<li><b>{e(r["name"])}</b><span>Missions {r["first"]}–{r["last"]}</span></li>' for r in load_ranks())
    for k, v in {"JUMP": jump_list(missions), "MISSIONS": "".join(mission_card(m, bench) for m in missions), "RANKS": ranks,
                 "YEAR": usd(sum(cost.values()), False), "BOX1": usd(cost.get(1, 0), False),
                 "BIGGEST": e(f"Mission {big} ({name[big]}): {usd(cost[big], False)}"),
                 "TYPICAL": usd(later[len(later) // 2] if later else 0, False),
                 "UNQUOTED": f"{round(unquoted_share(parts_doc) * 100)}%",
                 "STATUS": e(status_line(missions, bench))}.items():
        tpl = tpl.replace(f"<!--{k}-->", v)
    return tpl


# ---------- the build guide ----------

CSS = """
:root{color-scheme:light;--bg:#F7F5FB;--card:#fff;--ink:#1E1630;--muted:#5A5070;--line:#DDD6EA;--accent:#6B4FA0;--accent-bg:#6B4FA0;--ok:#17754A;--warn:#8A5A0B;--soft:#EFEAF7}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]){color-scheme:dark;--bg:#151020;--card:#1F1830;--ink:#EEE9F7;--muted:#B3A8C9;--line:#352B4A;--soft:#2A2140;--accent:#B9A1EC;--ok:#4FD39A;--warn:#F2B84B}}
:root[data-theme=dark]{color-scheme:dark;--bg:#151020;--card:#1F1830;--ink:#EEE9F7;--muted:#B3A8C9;--line:#352B4A;--soft:#2A2140;--accent:#B9A1EC;--ok:#4FD39A;--warn:#F2B84B}
.nav{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:17px/1.55 Nunito,system-ui,sans-serif}
.wrap{max-width:860px;margin:0 auto;padding:32px 16px 64px}a{color:var(--accent)}
h1,h2,h3{font-family:"Chakra Petch",system-ui,sans-serif;line-height:1.15;margin:0}h1{font-size:40px}h2{font-size:28px;margin-top:40px}h3{font-size:21px}
.eyebrow{font:700 13px/1 "JetBrains Mono",monospace;letter-spacing:.12em;text-transform:uppercase;color:var(--accent)}
.lede{color:var(--muted);font-size:19px}.top{display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap;align-items:baseline;margin-bottom:24px}
.card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:18px 20px;margin:14px 0}
.missions{display:grid;gap:10px;padding:0;list-style:none}.missions li{display:flex;justify-content:space-between;gap:12px;background:var(--card);border:1px solid var(--line);border-radius:12px;padding:12px 16px}
.badge{display:inline-block;font:700 12px/1 "JetBrains Mono",monospace;letter-spacing:.04em;border-radius:999px;padding:5px 9px;border:1px solid currentColor;white-space:nowrap}
.b-ok{color:var(--ok)}.b-warn{color:var(--warn)}.b-muted{color:var(--muted)}
.scroll{overflow-x:auto}table{width:100%;border-collapse:collapse;font-size:15px}th,td{text-align:left;padding:8px 6px;border-bottom:1px solid var(--line);vertical-align:top}th{font:700 12px "JetBrains Mono",monospace;color:var(--muted);text-transform:uppercase}
td.num{text-align:right;white-space:nowrap}.step{display:grid;grid-template-columns:48px 1fr;gap:14px}
.num-circle{width:40px;height:40px;border-radius:50%;background:var(--accent-bg);color:#fff;display:grid;place-items:center;font:700 18px "Chakra Petch",sans-serif}
.meta{color:var(--muted);font-size:14px;margin:2px 0 8px}.check{background:var(--soft);border-radius:10px;padding:10px 12px;margin:10px 0}
.badges{display:flex;gap:6px;flex-wrap:wrap;margin-top:8px}.badges .badge{white-space:normal;line-height:1.35;text-align:left;border-radius:10px}.chips{display:flex;gap:6px;flex-wrap:wrap;margin:6px 0}.chip{background:var(--soft);border-radius:8px;padding:2px 8px;font-size:14px}
.feedback{font-size:14px}.photo{border:2px dashed var(--line);border-radius:10px;padding:18px;color:var(--muted);text-align:center;font-size:14px;margin:10px 0}
footer{margin-top:48px;color:var(--muted);font-size:14px}
@media print{:root{--bg:#fff;--card:#fff;--ink:#000;--muted:#333;--line:#999;--soft:#eee;--accent:#000}.feedback,.nav,.photo,.noprint,.badges{display:none!important}.card{break-inside:avoid;border-color:#999}body{background:#fff;color:#000;font-size:11pt}.wrap{max-width:none;padding:0}a{color:#000;text-decoration:none}h2{break-after:avoid}}
"""

FOOTER = (f'<footer>{CRATE} is an <a href="https://opencrates.org/">Open Crate</a>. Kit content CC BY-SA 4.0, code MIT, on '
          f'<a href="https://github.com/{REPO}">GitHub</a>. {CRATE} isn\'t affiliated with Prusa Research.</footer>')


def page(title: str, body: str, depth: int = 1) -> str:
    up = "../" * depth
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title><link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Chakra+Petch:wght@600;700&family=Nunito:wght@400;700;800&family=JetBrains+Mono:wght@500;700&display=swap">
<style>{CSS}</style></head><body><div class="wrap"><p class="nav"><span><a href="{up}">{CRATE}</a> · <a href="{up}crate.html">Crate guide</a> · <a href="{up}guide/">Build guide</a></span><!--THEME--></p>{body}{FOOTER}</div></body></html>"""


def issue_link(step_id: str, title: str, version: str, worked: bool) -> str:
    label = "worked" if worked else "stuck"
    q = {"title": f"[{step_id}] {'Worked' if worked else 'Stuck'}: {title}", "labels": f"feedback,{label}",
         "body": f"Step: {step_id}\nKit version: {version}\n\nWhat happened:\n\nPhoto (optional, drag it here):\n"}
    return f"https://github.com/{REPO}/issues/new?{urlencode(q)}"


GUIDE_BADGE = {"ready": '<span class="badge b-ok">Family-tested</span>', "draft": '<span class="badge b-warn">Draft: help us test it</span>'}


def guide_index(missions, version) -> str:
    rows = []
    for m in missions:
        g = m.get("guide", {})
        st = g.get("status", "not-written")
        badge = GUIDE_BADGE.get(st, '<span class="badge b-muted">Coming</span>')
        name = f'<a href="m{m["mission"]:02d}.html">Mission {m["mission"]}: {e(m["name"])}</a>' if g.get("steps") else f'Mission {m["mission"]}: {e(m["name"])}'
        rows.append(f"<li><span>{name}<br><span class='meta'>Grown-up prep {e(prep_time(m))}</span></span>{badge}</li>")
    body = f"""<div class="top"><div><span class="eyebrow">{CRATE} build guide · kit {e(version)}</span><h1>Build it with your kid</h1></div></div>
<p class="lede">Every step, every part and where to buy it. Nobody has built {CRATE} yet, so every guide here is a draft or still coming. If you try a step, the buttons under it tell us whether it worked, and that's how a step earns its Family-tested badge.</p>
<ul class="missions">{''.join(rows)}</ul>
<p class="meta">Built from the kit's source files, so the parts lists here always match the guide steps.</p>"""
    return page(f"{CRATE} build guide", body)


def part_row(r: dict) -> str:
    price = f"${r['price']:.2f}" if r["price"] else "free"
    if r.get("price_status") == "test":
        price += '<br><span class="badge b-warn">fit being tested</span>'
    elif r.get("price_status") == "est":
        price += '<br><span class="badge b-muted">estimate</span>'
    buy = f'<a href="{e(r["link"])}">Buy</a>' if r.get("link") else ""
    return (f"<tr><td><b>{e(r['name'])}</b><br><span class='meta'>{e(r['model'])}</span></td>"
            f"<td>{e(r['job'])}</td><td class='num'>{price}</td><td>{buy}</td></tr>")


def mission_page(m, parts, features, version, bench=None) -> str:
    n = m["mission"]
    bench = load_bench() if bench is None else bench
    rows = [r for pm in parts["missions"] if pm["mission"] == n for r in pm["rows"]
            if "id" in r and r.get("kind") != "shipping" and r.get("buy_with", n) == n]
    by_id = {r["id"]: r for r in rows}
    total = sum(r["price"] for r in rows if r.get("kind") == "part")
    trs = "".join(part_row(r) for r in rows)
    g = m["guide"]
    steps = []
    for i, st in enumerate(g["steps"], 1):
        chips = "".join(f'<span class="chip">{e(by_id[p]["name"])}</span>' for p in st.get("parts", []) if p in by_id)
        badges = []
        for b in st.get("bench", []):
            t = bench.get(b, {})
            ok = t.get("status") == "passed"
            badges.append(f'<span class="badge {"b-ok" if ok else "b-warn"}">{"Bench-tested" if ok else "Bench test to run"}: {e(t.get("title", b))}</span>')
        if st.get("verify"):
            badges.append(f'<span class="badge b-warn">To verify: {e(st["verify"])}</span>')
        coming = [features[f]["title"] for f in st.get("features", []) if features.get(f, {}).get("status") == "planned"]
        if coming:
            badges.append(f'<span class="badge b-warn">Still to design: {e("; ".join(coming))}</span>')
        steps.append(f"""<div class="card step" id="{e(st['id'])}"><div class="num-circle">{i}</div><div>
<h3>{e(st['title'])}</h3><div class="meta">{e(WHO.get(st['who'], st['who']))} · about {st['minutes']} min · step {e(st['id'])}</div>
{f'<div class="chips">{chips}</div>' if chips else ''}<p>{e(st['text'])}</p>
<div class="photo">Photo from the test build goes here</div>
<div class="check"><b>Check it works:</b> {e(st['check'])}</div>
<div class="badges">{''.join(badges)}</div>
<p class="feedback"><a href="{e(issue_link(st['id'], st['title'], version, True))}">This step worked</a> · <a href="{e(issue_link(st['id'], st['title'], version, False))}">I got stuck</a></p>
</div></div>""")
    mins = sum(s["minutes"] for s in g["steps"])
    manual = f' Prusa\'s own <a href="{e(g["manual"])}">assembly manual</a> has the detailed steps; this guide says who does what and when to stop.' if g.get("manual") else ""
    body = f"""<div class="top"><div><span class="eyebrow">Mission {n} · {e(m['rank'])} · kit {e(version)}</span><h1>{e(m['name'])}</h1></div>
{GUIDE_BADGE.get(g['status'], '')}</div>
<p class="lede">{e(m['page']['pitch'])}{manual}</p>
<p class="noprint"><a href="m{n:02d}-book.html">Print the kid's mission book</a> (build steps and a print log, folded into a booklet) · <button type="button" onclick="print()">Print this guide</button></p>
<h2>What to buy</h2><div class="card"><div class="scroll"><table><thead><tr><th>Part</th><th>What it does</th><th>Price</th><th></th></tr></thead><tbody>{trs}</tbody></table></div>
<p class="meta">About ${total:,.0f} in parts before shipping. Prices are US retail at quantity 1; most are still estimates, so check them before you order.</p></div>
<h2>Before build day</h2><div class="card"><p class="meta"><b>Grown-up prep: {e(prep_time(m))}.</b> {e(m['prep']['what'])}</p>{e(g.get('grown_up_prep', ''))}</div>
<h2>Build it · about {mins / 60:.0f} hours{" (a guess until a family builds it)" if any(s.get("verify") for s in g["steps"]) else ""}</h2>{''.join(steps)}"""
    return page(f"Mission {n}: {m['name']} · {CRATE} guide", body)


# ---------- the printable mission book ----------

def chunk(items: list, size, budget: int) -> list[list]:
    """Group items into pages so each page's text stays under a budget (a half-letter page holds about 1,300
    characters of step text at the book's type size)."""
    pages, cur, used = [], [], 0
    for it in items:
        n = size(it)
        if cur and used + n > budget:
            pages.append(cur)
            cur, used = [], 0
        cur.append(it)
        used += n
    return pages + ([cur] if cur else [])


def book_pages(m, parts) -> list[str]:
    """The mission book's pages in reading order, each one half a sheet of letter paper (5.5 x 8.5 in)."""
    n, g, p = m["mission"], m["guide"], m["page"]
    box = [r for pm in parts["missions"] if pm["mission"] == n for r in pm["rows"] if r.get("kind") == "part"]
    pages = [f"""<div class="cover"><span class="eyebrow">{CRATE} · Mission {n} · {e(m['rank'])}</span><h1>{e(m['name'])}</h1>
<p class="lede">My mission book</p><p class="power">{e(p['tile'])}</p><p class="who">This book belongs to: ____________________</p></div>""",
             f"""<h2>Before build day</h2><p class="small"><b>For your grown-up ({e(prep_time(m))}).</b> {e(g.get('grown_up_prep', ''))}</p>
<h2>What's in the box</h2><ul class="boxes">{''.join(f'<li>{e(r["name"])}</li>' for r in box)}</ul>
<p class="small">Tick each one off as you lay it on the table.</p>"""]
    steps = list(enumerate(g["steps"], 1))
    for group in chunk(steps, lambda st: len(st[1]["text"]) + len(st[1]["check"]) + 160, 1300):
        pages.append("".join(f"""<div class="bstep"><b class="num">{i}</b><div><h3>{e(st['title'])}</h3>
<p class="meta">{e(WHO.get(st['who'], st['who']))} · about {st['minutes']} min</p><p>{e(st['text'])}</p>
<p class="check">☐ <b>Check it works:</b> {e(st['check'])}</p></div></div>""" for i, st in group))
    pages.append(f"""<h2>This month</h2><p><b>Project:</b> {e(p['project'])}</p><p><b>Design lesson:</b> {e(p['design_lesson'])}</p>
<p><b>You keep:</b> {e(p['keep'])}</p><p><b>New bin for your tool tray:</b> {e(p['tool_bin'])}</p>""")
    rows = "".join("<tr><td></td><td></td><td></td><td class='pts'>great · okay · try again</td></tr>" for _ in range(9))
    log = f"""<h2>Print log</h2><p class="small">Write down every print: what it was, how long it took, and how it came out. A print that failed tells you the most.</p>
<table><thead><tr><th>Date</th><th>What I printed</th><th>Time</th><th>How it came out</th></tr></thead><tbody>{rows}</tbody></table>"""
    pages += [log, log]
    end = [f'<div class="cover back"><h2>Mission {n} complete</h2><p class="date">Date: ______________</p>'
           f'<p class="small">{CRATE} is an Open Crate: open-source build crates for kids. opencrates.org</p></div>']
    while (len(pages) + len(end)) % 4:
        pages.append('<h2>Notes</h2><div class="lines"></div>')            # a booklet needs a multiple of 4 pages
    return pages + end


def booklet_order(n: int) -> list[tuple[int, int]]:
    """The page pairs for each printed side, so a double-sided stack folds into a book (saddle stitch).
    Side 1 of sheet k: last-but-2k on the left, 2k+1 on the right; side 2: 2k+2 left, last-1-2k right (1-based)."""
    out = []
    for k in range(n // 4):
        out += [(n - 2 * k, 2 * k + 1), (2 * k + 2, n - 1 - 2 * k)]
    return out


def book_page(m, parts=None) -> str:
    """The mission book, printed at home. On screen the pages read in order; printed, they come out in booklet
    order (fold the stack in half) or two to a sheet in reading order (cut and stack)."""
    parts = parts or load()[0]
    pages = book_pages(m, parts)
    n = len(pages)
    pg = lambda i: f'<section class="page" data-page="{i}">{pages[i - 1]}<span class="folio">{i}</span></section>'
    screen = "".join(pg(i) for i in range(1, n + 1))
    booklet = "".join(f'<div class="side">{pg(a)}{pg(b)}</div>' for a, b in booklet_order(n))
    single = "".join(f'<div class="side">{pg(i)}{pg(i + 1)}</div>' for i in range(1, n + 1, 2))
    how = f"""<div class="howto noprint"><span class="eyebrow">{CRATE} · Mission {m['mission']}</span><h1>{e(m['name'])}: mission book</h1>
<p class="lede">{n} pages, half the size of a sheet of letter paper. Print it at home: no screen needed at the build table except Prusa's manual.</p>
<div class="modes" role="radiogroup" aria-label="How to print">
<label><input type="radio" name="mode" value="booklet" checked> <b>As a booklet</b>: print double-sided, flipping on the short edge, on {n // 4} sheets. Fold the stack in half and staple the fold twice.</label>
<label><input type="radio" name="mode" value="single"> <b>One side only</b>: {n // 2} sheets, two pages each in reading order. Cut each sheet in half, stack the pages, and staple the top corner.</label></div>
<p><button type="button" onclick="print()">Print</button></p></div>"""
    script = """<script>for (const r of document.querySelectorAll('[name=mode]')) r.addEventListener('change', () => { document.body.dataset.mode = r.value; });</script>"""
    body = f'{how}<div class="screen-pages noprint">{screen}</div><div class="print-booklet">{booklet}</div><div class="print-single">{single}</div>{script}'
    return (page(f"Mission {m['mission']}: {m['name']} mission book · {CRATE}", body)
            .replace("</style>", BOOK_CSS + "</style>").replace('<div class="wrap">', '<div class="wrap book">', 1))


BOOK_CSS = """
.book .page{--ink:#1E1630;--muted:#5A5070;--accent:#6B4FA0;--soft:#EEF3F8;--line:#CCD;color-scheme:light}  /* paper stays paper in dark mode */
.book .page{width:5.5in;height:8.5in;box-sizing:border-box;padding:.42in .45in .5in;position:relative;overflow:hidden;background:#fff;color:#1E1630;font-size:10.5pt;line-height:1.4}
.book .page h1{font-size:30pt;margin:.1in 0}.book .page h2{font-size:15pt;margin:.12in 0 .06in}.book .page h3{font-size:12pt;margin:0}.book .page p{margin:.05in 0}
.book .page .eyebrow{color:#6B4FA0}.book .page .meta,.book .page .small{font-size:9pt;color:#334}.book .folio{position:absolute;bottom:.22in;left:0;right:0;text-align:center;font:9pt "JetBrains Mono",monospace;color:#556}
.screen-pages{display:grid;gap:18px;justify-items:center}.screen-pages .page{box-shadow:0 2px 10px rgba(0,0,0,.25);border-radius:4px;max-width:100%;height:auto;aspect-ratio:5.5/8.5;overflow:hidden}
@media (max-width:600px){.screen-pages .page{width:100%;font-size:9pt;overflow:visible;min-width:0}}
.cover{display:grid;justify-items:center;text-align:center;gap:.08in;padding-top:.6in}.cover .power{font-size:13pt;max-width:3.6in}.cover .who{margin-top:1.4in}.cover.back{padding-top:2.5in}
.bstep{display:grid;grid-template-columns:.38in 1fr;gap:.1in;margin-bottom:.14in}.bstep .num{width:.32in;height:.32in;border-radius:50%;background:#1E1630;color:#fff;display:grid;place-items:center;font:700 12pt "Chakra Petch",sans-serif}
.bstep .check{background:#EFEAF7;border-radius:6px;padding:.05in .08in}
.boxes{margin:.06in 0;padding:0;list-style:none}.boxes li{padding-left:.26in;position:relative;margin:.05in 0}.boxes li::before{content:"";position:absolute;left:0;top:.03in;width:.14in;height:.14in;border:1.5px solid #1E1630;border-radius:2px}
.date{font-weight:700}
.book table{width:100%;border-collapse:collapse;font-size:8.5pt}.book th,.book td{border:1px solid #889;padding:.03in}.book td{height:.42in}.book td.pts{font-size:7pt;color:#556}
.lines{height:6.6in;background:repeating-linear-gradient(#fff 0 .32in,#BBC 0 calc(.32in + 1px))}
.print-booklet,.print-single{display:none}
.howto .modes{display:grid;gap:8px;margin:12px 0}.howto label{display:block;background:var(--card);border:1px solid var(--line);border-radius:10px;padding:10px 12px}
@media print{
  @page{size:letter landscape;margin:0}
  body{background:#fff}.book{padding:0;max-width:none;margin:0}.noprint,.nav,footer{display:none!important}
  body:not([data-mode=single]) .print-booklet{display:block}body[data-mode=single] .print-single{display:block}
  .side{display:flex;width:11in;height:8.5in;break-after:page;page-break-after:always}.side:last-child{break-after:auto}
  .page{box-shadow:none;border-radius:0}
}
"""


# ---------- the crate guide: a grown-up's page for running the boxes at home ----------

def order_table(rows, stores) -> str:
    """The box's parts as one order per store, in the order the stores first come up, each with its subtotal."""
    buy = [r for r in rows if r.get("kind") in ("part", "shipping")]
    out = []
    for key in dict.fromkeys(r["store"] for r in buy):
        st, mine = stores[key], [r for r in buy if r["store"] == key]
        lo = min((r.get("days") or st["days"])[0] for r in mine)
        hi = max(lead_days(r, stores) for r in mine)
        when = "" if key in LOCAL or hi == 0 else f" · usually {lo}–{hi} days"
        name = f'<a href="{e(st["url"])}">{e(st["name"])}</a>' if st.get("url") else e(st["name"])
        out.append(f'<tr class="store"><th>{name}<span>{when}</span></th><th class="num">{usd(box_cost(mine))}</th></tr>')
        for r in mine:
            title = f'<a href="{e(r["link"])}">{e(r["name"])}</a>' if r.get("link") and r.get("kind") != "shipping" else e(r["name"])
            why = r.get("job") or ""
            if r.get("for_box"):
                title += f" <b>(for Mission {r['for_box']})</b>"
            note = r.get("note") or ""
            out.append(f'<tr><td>{title}<span class="model">{e(r["model"])}</span>'
                       f'{f"<span class=why>{e(why)}</span>" if why else ""}{f"<span class=stock>{e(note)}</span>" if note else ""}</td>'
                       f'<td class="num">{usd(r["price"]) if r["price"] else "free"}<br>{STATUS_TAG.get(r.get("price_status"), "")}</td></tr>')
    return f'<div class="order"><table><tbody>{"".join(out)}</tbody></table></div>'


KIND_NAME = {"firmware": "Firmware", "design": "Printed-part designs", "print-list": "Print Lists",
             "lesson": "Design lessons", "doc": "Printables for the box"}


def disclaimer_html() -> str:
    """The fine print beside the shopping lists, from kit/disclaimer.yaml (the one place its words live)."""
    d = yaml.safe_load((KIT / "disclaimer.yaml").read_text())
    return f'<p class="fine">{e(d["text"].format(age=d["age"]))}</p>'


def crate_page(parts_doc, features, missions, books: set[int] | None = None, bench: dict | None = None) -> str:
    """The grown-up's guide to running LayerUp at home: the year, the monthly rhythm, each box as one order per
    store with how early to order, the cost trade-offs, and how to help. Every number comes from parts.yaml."""
    stores, books = parts_doc["stores"], books or set()
    bench = load_bench() if bench is None else bench
    boxes = [(m, box_rows(parts_doc, m["mission"])) for m in missions]
    cost = {m["mission"]: box_cost(rows) for m, rows in boxes}
    by_n = {m["mission"]: m for m in missions}
    year = sum(cost.values())
    top = max(cost.values())
    big = biggest_after_first(cost)
    later = sorted(cost[n] for n in cost if n != 1)
    typical = later[len(later) // 2] if later else 0
    longest = max(box_lead(rows, stores) for _, rows in boxes)
    crates = "".join(
        f'<a class="crate" role="listitem" href="#box-{m["mission"]}" aria-label="Mission {m["mission"]}, {e(m["name"])}, {usd(cost[m["mission"]], False)}">'
        f'<i style="height:{max(10, round(cost[m["mission"]] / top * 100))}%"></i><b>{m["mission"]}</b></a>' for m, _ in boxes)
    tiles = "".join(f'<div class="tile"><b>{b}</b><span>{t}</span></div>' for b, t in [
        (usd(year, False), "parts for the whole year, before shipping"),
        (usd(cost[1], False), "Mission 1, the printer kit and its first supplies"),
        (usd(cost[big], False), f"the biggest after Mission 1: Mission {big}, {e(by_n[big]['name'])}"),
        (usd(typical, False), "a typical mission after Mission 1 (the middle of 2–12)"),
        (f"{round(unquoted_share(parts_doc) * 100)}%", "of the year's parts cost isn't checked at a store yet"),
        (f"{prep_average(missions)} min", "your prep for a typical box: order, print, pack (an estimate)"),
    ])
    cards = []
    for m, rows in boxes:
        n = m["mission"]
        used = [k for k in dict.fromkeys(r["store"] for r in rows if r.get("kind") in ("part", "shipping")) if k not in LOCAL]
        facts = [m["page"].get("label") or "", f"grown-up: {m['page'].get('grown_up_steps', '')}", ahead(box_lead(rows, stores)),
                 f"{len(used)} stores" if len(used) > 1 else "1 store" if used else ""]
        extra = ""
        earlier = bought_earlier(parts_doc, n)
        if earlier:
            extra += ('<div class="extra"><h4>Already bought with an earlier box</h4><ul>'
                      + "".join(f'<li>{e(r["name"])} <span class="model">(with Mission {r["buy_with"]})</span></li>' for r in earlier) + "</ul></div>")
        prints = (f'<a href="guide/m{n:02d}-book.html">Mission book</a><a href="guide/m{n:02d}.html">Grown-up build guide</a>'
                  if n in books else "<span>Mission book: still being written.</span>")
        pm = next((x for x in parts_doc["missions"] if x["mission"] == n), {})
        note = f'<p class="pitch">{e(pm["note"])}</p>' if pm.get("note") else ""
        cards.append(f"""<details class="box" id="box-{n}"><summary>
<span class="badge-n" style="background:{e(m['color'])}">{n}</span>
<span class="sum-t"><h3>{e(m['name'])}</h3><span>{e(first_sentence(m['page']['pitch']))}</span></span>
<span class="sum-r"><b>{usd(cost[n], False)}</b><span class="ahead">{ahead(box_lead(rows, stores))}</span><span class="prep">{e(prep_time(m).removesuffix(" (estimate)"))} of prep</span></span></summary>
<div class="box-body"><p class="pitch">{e(m['page']['pitch'])}</p>{note}
<div class="facts">{''.join(f'<span class="fact">{e(f)}</span>' for f in facts if f)}</div>
<p class="prep-what"><b>Grown-up prep, {e(prep_time(m))}:</b> {e(m['prep']['what'])}</p>
{order_table(rows, stores)}{extra}
<div class="printlist"><b>Print:</b> {prints}</div></div></details>""")

    allrows = [(m["mission"], r) for m, rows in boxes for r in rows]
    generic = sum(r["price"] for _, r in allrows if r.get("kind") == "part" and r.get("generic"))
    filament = sum(r["price"] for _, r in allrows if r.get("kind") == "part" and r.get("filament"))
    kit = max((r for r in box_rows(parts_doc, 1) if r.get("kind") == "part"), key=lambda r: r["price"], default={"price": 0, "name": ""})
    big2 = sorted((n for n in cost if n != 1), key=cost.get, reverse=True)[:2]
    big2_txt = " plus ".join(f"Mission {n} ({by_n[n]['name']})" for n in big2)
    save = [
        ("Already own an MK4S?", usd(kit["price"], False),
         f"is the {kit['name'].lower()}. If the printer is already on your bench, skip it and keep the rest of Mission 1: "
         "the build is the lesson, but every later mission works on any MK4S."),
        ("Shop the generic parts", usd(generic, False),
         "of the year is filament, tools and small electronics any store sells. Most of those prices are estimates: buy where "
         "you usually shop, and multi-packs are often cheaper."),
        ("Filament is the running cost", usd(filament, False),
         "of filament comes in the boxes. A kid who prints a lot will want more, about $15–25 a month; the printer takes "
         "any 1.75 mm filament."),
        ("Spread the big boxes", usd(sum(cost[n] for n in big2), False),
         f"is {big2_txt}, the biggest after the printer. "
         "Nothing says one box a month: give a big one two months."),
    ]
    save_html = "".join(f'<div class="card"><h3>{e(t)}</h3><span class="big">{e(b)}</span><p>{e(x)}</p></div>' for t, b, x in save)
    tests = "".join(f'<li><b>{e(t["title"])}</b> <span class="model">(Mission {t["mission"]}): {e(t["what"])}</span></li>'
                    for t in sorted(bench.values(), key=lambda t: t["mission"]) if t.get("status") == "open")
    by_kind: dict[str, list] = {}
    for f in features.values():
        if f.get("status") == "planned":
            by_kind.setdefault(f.get("kind", "doc"), []).append(f)
    planned = "".join(f'<li><b>{KIND_NAME.get(k, k)}</b> <span class="model">{len(fs)} to do, in missions '
                      f'{", ".join(str(n) for n in sorted({f["mission"] for f in fs}))}</span></li>'
                      for k, fs in by_kind.items())
    books_txt = (f"Mission {', '.join(str(n) for n in sorted(books))} has a draft mission book to print; the others are still being written."
                 if books else "The mission books are still being written.")
    tpl = (ROOT / "site/templates/crate.html").read_text()
    for k, v in {"STATUS": e(status_line(missions, bench)), "YEAR": crates, "TILES": tiles, "BOXES": "".join(cards), "DISCLAIMER": disclaimer_html(),
                 "SAVE": save_html, "TESTS": tests or "<li>None right now.</li>", "PLANNED": planned or "<li>None right now.</li>",
                 "BOOKS": e(books_txt), "LONGEST": weeks(longest)}.items():
        tpl = tpl.replace(f"<!--{k}-->", v)
    return tpl


IGNORED = {".DS_Store", "Thumbs.db"}                     # left by the computer's file browser; safe to remove


# Review mode ("Review mode" in the opencrates.github.io README): every page carries this small loader. It does
# nothing unless someone opened a page with ?edit, which turns review mode on in that browser; only then does it
# load the hub's review.js, which lets the owner queue notes on words or blocks and file them as one GitHub issue.
# It tells review.js which kit file a page's words come from, so fixes land in kit/ and never in site/dist.
REVIEW_JS = "https://opencrates.org/review.js"
REVIEW_REPO = "opencrates/layerup"
REVIEW_IDS = [["^box-(\\d+)$", "kit/parts.yaml, box $1 (its mission words: kit/missions/$01-*.yaml)"],
              ["^m(\\d+)-s(\\d+)$", "kit/missions/$1-*.yaml, guide step $2"]]
REVIEW_LOADER = ('<script>(function(){try{var q=new URLSearchParams(location.search),k="oc-review";'
                 'if(q.has("edit")){if(/^(off|0|false|no)$/i.test(q.get("edit")))localStorage.removeItem(k);'
                 'else localStorage.setItem(k,"1")}'
                 'if(localStorage.getItem(k)!=="1")return;var c=CONFIG,s=document.createElement("script");'
                 's.src=c.src;s.dataset.ocReview="";s.dataset.repo=c.repo;s.dataset.kit=c.kit;s.dataset.kitIds=c.ids;'
                 'document.head.appendChild(s)}catch(e){}})()</script>')


def review_source(rel: str) -> str:
    """Where the words on a generated page come from, for review notes."""
    m = re.fullmatch(r"guide/m(\d\d)(-book)?\.html", rel)
    if m:
        found = sorted(KIT.glob(f"missions/{m[1]}-*.yaml"))
        return (found[0].relative_to(ROOT).as_posix() if found else "kit/missions/") + (", levels (its parts list: kit/parts.yaml)" if m[2] else ", guide")
    return {"index.html": "kit/missions/ and kit/features.yaml; page words in site/templates/kid.html",
            "crate.html": "kit/parts.yaml; page words in site/templates/crate.html",
            "guide/index.html": "kit/missions/; page words in tools/build_site.py"}.get(rel, "kit/")


def with_review_loader(rel: str, page: str) -> str:
    """The page with the review-mode loader just before its last </body> (or </html>)."""
    cfg = json.dumps({"src": REVIEW_JS, "repo": REVIEW_REPO, "kit": review_source(rel), "ids": json.dumps(REVIEW_IDS)})
    tag = REVIEW_LOADER.replace("CONFIG", cfg.replace("<", "\\u003c"))
    for end in ("</body>", "</html>"):
        head, sep, tail = page.rpartition(end)
        if sep:
            return head + tag + sep + tail
    return page + tag


def build(out: Path) -> None:
    """Write the whole site into `out`, removing what an earlier build left (a withdrawn guide page)."""
    if out.exists():
        def ours(p: Path) -> bool:
            rel = p.relative_to(out)
            if p.name in IGNORED or p.is_dir():
                return True
            return str(rel) in (".nojekyll", "index.html", "crate.html") or (rel.parts[0] == "guide" and len(rel.parts) == 2 and p.suffix == ".html")
        unexpected = sorted(str(p.relative_to(out)) for p in out.rglob("*") if not ours(p))
        if unexpected:
            raise SystemExit(f"{out} has files this script didn't write ({', '.join(unexpected)}); not wiping it")
    # build every page first: a broken kit raises here and leaves the old site alone
    parts, features, missions = load()
    bench = load_bench()
    version = kit_version()
    books = {m["mission"] for m in missions if m.get("guide", {}).get("steps")}
    pages = {"index.html": kid_page(missions, parts, bench), "crate.html": crate_page(parts, features, missions, books, bench),
             "guide/index.html": guide_index(missions, version), ".nojekyll": ""}
    for m in missions:
        if m.get("guide", {}).get("steps"):
            pages[f"guide/m{m['mission']:02d}.html"] = mission_page(m, parts, features, version, bench)
            pages[f"guide/m{m['mission']:02d}-book.html"] = book_page(m, parts)
    pages = {rel: with_theme(text) if rel.endswith(".html") else text for rel, text in pages.items()}
    if out.exists():
        shutil.rmtree(out)
    (out / "guide").mkdir(parents=True)
    for rel, text in pages.items():
        (out / rel).write_text(with_review_loader(rel, text) if rel.endswith(".html") else text)


def main():
    build(DIST)
    print("built", sorted(str(p.relative_to(DIST)) for p in DIST.rglob("*.html")))


if __name__ == "__main__":
    main()
