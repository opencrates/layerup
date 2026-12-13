"""The sync check and the site builder.

Each sync rule in the README gets a test that breaks a copy of the real kit in exactly that way and checks the error
is raised. A rule with no test here is a rule that can quietly stop working. Adapted from Skywave's tests/test_tools.py.
"""
import html
import importlib.util
import re
import shutil
import subprocess
from datetime import date
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
# Words that must never be published (a family's location, names, contact details): one per line in the git-ignored
# .private-words file (empty or missing on CI and in other people's copies).
PRIVATE_FILE = ROOT / ".private-words"
PRIVATE = [w.strip() for w in (PRIVATE_FILE.read_text().splitlines() if PRIVATE_FILE.exists() else [])
           if w.strip() and not w.lstrip().startswith("#")]
TODAY = date(2026, 12, 6)


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "tools" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
build_site = _load("build_site")


@pytest.fixture
def kit(tmp_path):
    """A copy of everything check.py reads, to break on purpose."""
    shutil.copytree(ROOT / "kit", tmp_path / "kit")
    return tmp_path


def edit_yaml(path, fn):
    doc = yaml.safe_load(path.read_text())
    fn(doc)
    path.write_text(yaml.safe_dump(doc, sort_keys=False, allow_unicode=True))


def m01(kit):
    return kit / "kit/missions/01-build-it.yaml"


def parts(kit):
    return kit / "kit/parts.yaml"


def run(kit):
    return check.run(kit, today=TODAY)


def assert_error(kit, pattern):
    errs = run(kit)[0]
    assert any(re.search(pattern, e) for e in errs), f"expected /{pattern}/ in {errs}"


def assert_warning(kit, pattern):
    errs, warns, _ = run(kit)
    assert not errs, errs
    assert any(re.search(pattern, w) for w in warns), f"expected /{pattern}/ in {warns}"


# ---------- the real kit ----------

def test_real_kit_passes():
    errors, _, counts = check.run(ROOT, today=TODAY)
    assert errors == []
    assert counts["parts"] > 40 and counts["steps"] >= 10


def test_untouched_copy_passes(kit):
    assert run(kit)[0] == []


# ---------- parts ----------

def test_duplicate_part_id(kit):
    edit_yaml(parts(kit), lambda d: d["missions"][0]["rows"][1].update(id=d["missions"][0]["rows"][0]["id"]))
    assert_error(kit, r"part id m01-printer-kit is used twice")


def test_part_id_under_wrong_mission(kit):
    edit_yaml(parts(kit), lambda d: d["missions"][1]["rows"][0].update(id="m01-sheet"))
    assert_error(kit, r"m01-sheet is listed under mission 2")


@pytest.mark.parametrize("price", [None, "about 10", True])
def test_part_without_a_real_price(kit, price):
    edit_yaml(parts(kit), lambda d: d["missions"][1]["rows"][0].update(price=price))
    assert_error(kit, r"has no price")


def test_ok_price_needs_a_quote_date(kit):
    edit_yaml(parts(kit), lambda d: d["missions"][0]["rows"][0].pop("quoted"))
    assert_error(kit, r"m01-printer-kit is marked ok but has no quoted date")


def test_stale_quote_is_a_warning(kit):
    errs, warns, _ = check.run(kit, today=date(2027, 6, 1))
    assert not errs and any("more than 60 days ago" in w for w in warns)


def test_unknown_price_status(kit):
    edit_yaml(parts(kit), lambda d: d["missions"][0]["rows"][0].update(price_status="confirmed"))
    assert_error(kit, r"price_status should be ok, test or est")


def test_a_part_from_an_unknown_store_is_an_error(kit):
    edit_yaml(parts(kit), lambda d: d["missions"][0]["rows"][0].update(store="corner-shop"))
    assert_error(kit, r"m01-printer-kit comes from store 'corner-shop'")


def test_a_store_needs_its_delivery_days(kit):
    edit_yaml(parts(kit), lambda d: d["stores"]["prusa"].update(days=[14, 7]))
    assert_error(kit, r"store prusa needs days")


def test_a_part_bought_with_a_later_box_is_an_error(kit):
    edit_yaml(parts(kit), lambda d: d["missions"][1]["rows"][1].update(buy_with=5))
    assert_error(kit, r"bought with mission 5; that has to be an earlier mission")


def test_a_part_whose_fit_is_being_tested_names_its_bench_test(kit):
    def f(d):
        row = next(r for pm in d["missions"] for r in pm["rows"] if r.get("price_status") == "test")
        row.pop("bench")
    edit_yaml(parts(kit), f)
    assert_error(kit, r"fit is still being tested; name the bench test")


def test_a_part_naming_an_unknown_bench_test(kit):
    edit_yaml(parts(kit), lambda d: d["missions"][2]["rows"][0].update(bench=["ghost"]))
    assert_error(kit, r"names bench test ghost, which neither bench/")


def test_parts_list_and_mission_file_agree_on_the_name(kit):
    edit_yaml(parts(kit), lambda d: d["missions"][0].update(name="Build It Now"))
    assert_error(kit, r"mission 1 is called 'Build It Now', but its mission file calls it 'Build It'")


def test_parts_row_feature_from_another_mission(kit):
    edit_yaml(parts(kit), lambda d: d["missions"][0]["rows"].append({"feature": "printer-brain"}))
    assert_error(kit, r"mission 1 lists feature printer-brain, which features.yaml puts in mission 6")


def test_parts_row_unknown_feature(kit):
    edit_yaml(parts(kit), lambda d: d["missions"][0]["rows"].append({"feature": "teleporter"}))
    assert_error(kit, r"row points at feature teleporter")


def test_a_part_with_no_kind_counts_nowhere_so_it_is_an_error(kit):
    edit_yaml(parts(kit), lambda d: d["missions"][3]["rows"][0].pop("kind"))
    assert_error(kit, r"m04-enclosure kind should be part, optional or shipping")


@pytest.mark.parametrize("field", ["name", "model"])
def test_a_part_needs_a_name_and_model(kit, field):
    edit_yaml(parts(kit), lambda d: d["missions"][0]["rows"][0].pop(field))
    assert_error(kit, rf"m01-printer-kit needs a {field}")


@pytest.mark.parametrize("link", ["javascript:alert(1)", "http://example.com/"])
def test_links_must_be_https(kit, link):
    edit_yaml(parts(kit), lambda d: d["missions"][0]["rows"][0].update(link=link))
    assert_error(kit, r"m01-printer-kit link should start with https://")


def test_store_url_must_be_https(kit):
    edit_yaml(parts(kit), lambda d: d["stores"]["prusa"].update(url="javascript:alert(1)"))
    assert_error(kit, r"store prusa url should start with https://")


def test_guide_manual_must_be_https(kit):
    edit_yaml(m01(kit), lambda d: d["guide"].update(manual="javascript:alert(1)"))
    assert_error(kit, r"guide.manual should be an https:// link")


def test_a_bad_quote_date_is_an_error_not_a_crash(kit):
    edit_yaml(parts(kit), lambda d: d["missions"][0]["rows"][0].update(quoted="Nov 24 2026"))
    assert_error(kit, r"quoted date 'Nov 24 2026' should look like")


def test_a_bench_name_must_be_a_list(kit):
    edit_yaml(parts(kit), lambda d: d["missions"][2]["rows"][0].update(bench="camera"))
    assert_error(kit, r"m03-camera bench should be a list")


@pytest.mark.parametrize("count", [0, 2])
def test_every_mission_is_in_the_parts_list_once(kit, count):
    def f(d):
        five = next(pm for pm in d["missions"] if pm["mission"] == 5)
        d["missions"].remove(five)
        if count == 2:
            d["missions"] += [five, five]
    edit_yaml(parts(kit), f)
    assert_error(kit, rf"mission 5 should be listed once, not {count} times")


# ---------- features ----------

def features(kit):
    return kit / "kit/features.yaml"


def test_duplicate_feature(kit):
    edit_yaml(features(kit), lambda d: d["features"].append(dict(d["features"][0])))
    assert_error(kit, r"is listed twice")


def test_unknown_feature_status(kit):
    edit_yaml(features(kit), lambda d: d["features"][0].update(status="done"))
    assert_error(kit, r"has unknown status done")


def test_unknown_feature_kind(kit):
    edit_yaml(features(kit), lambda d: d["features"][0].update(kind="app"))
    assert_error(kit, r"kind should be firmware, design, print-list, lesson or doc")


def test_feature_needs_a_path(kit):
    edit_yaml(features(kit), lambda d: d["features"][0].pop("path"))
    assert_error(kit, r"needs a path")


def test_built_feature_without_its_file(kit):
    edit_yaml(features(kit), lambda d: next(f for f in d["features"] if f["id"] == "filter-box").update(status="built"))
    assert_error(kit, r"filter-box is marked built but designs/filter-box/ isn't in the repo")


def test_built_feature_with_its_file_passes(kit):
    edit_yaml(features(kit), lambda d: next(f for f in d["features"] if f["id"] == "filter-box").update(status="built"))
    (kit / "designs/filter-box").mkdir(parents=True)
    assert run(kit)[0] == []


def test_mission_file_missing_one_of_its_features(kit):
    edit_yaml(m01(kit), lambda d: d["features"].remove("first-print"))
    assert_error(kit, r"features.yaml gives this mission first-print, but the mission file doesn't list it")


def test_mission_file_lists_another_missions_feature(kit):
    edit_yaml(m01(kit), lambda d: d["features"].append("printer-brain"))
    assert_error(kit, r"lists printer-brain, which features.yaml puts in mission 6")


# ---------- missions and ranks ----------

def test_missing_mission_file(kit):
    (kit / "kit/missions/12-the-showcase.yaml").unlink()
    assert_error(kit, r"no file for mission 12")


def test_two_files_for_one_mission(kit):
    shutil.copy(m01(kit), kit / "kit/missions/01-copy.yaml")
    assert_error(kit, r"mission 1 has 2 files")


def test_mission_number_outside_range(kit):
    edit_yaml(features(kit), lambda d: d["features"][0].update(mission=13))
    assert_error(kit, r"mission 13 isn't a whole number from 1 to 12")


def test_mission_in_the_wrong_rank(kit):
    edit_yaml(m01(kit), lambda d: d.update(rank="Designer"))
    assert_error(kit, r"rank is 'Designer', but kit/ranks.yaml puts mission 1 in 'Builder'")


@pytest.mark.parametrize("field", ["tile", "pitch", "project", "label", "box_items"])
def test_mission_page_fields_are_required(kit, field):
    edit_yaml(m01(kit), lambda d: d["page"].pop(field))
    assert_error(kit, rf"page needs {field}")


@pytest.mark.parametrize("text", ["<b>bold</b>", 'a "quote"', "a `tick`", "fish &amp; chips"])
def test_kit_page_text_must_be_plain(kit, text):
    edit_yaml(m01(kit), lambda d: d["page"].update(pitch=text))
    assert_error(kit, r"page text has markup")


def test_mission_color_must_be_hex(kit):
    edit_yaml(m01(kit), lambda d: d.update(color="purple"))
    assert_error(kit, r"color should be a hex color")


# ---------- guide steps ----------

def steps(d):
    return d["guide"]["steps"]


@pytest.mark.parametrize("status", ["draft", "ready"])
def test_guide_with_no_steps(kit, status):
    edit_yaml(kit / "kit/missions/02-two-colors.yaml", lambda d: d["guide"].update(status=status))
    assert_error(kit, rf"guide is marked {status} but has no steps")


def test_unknown_guide_status(kit):
    edit_yaml(m01(kit), lambda d: d["guide"].update(status="done"))
    assert_error(kit, r"guide status should be")


def test_duplicate_step_id(kit):
    edit_yaml(m01(kit), lambda d: steps(d)[1].update(id=steps(d)[0]["id"]))
    assert_error(kit, r"step id m01-s01 is used twice")


def test_step_id_prefix(kit):
    edit_yaml(m01(kit), lambda d: steps(d)[1].update(id="m02-s01"))
    assert_error(kit, r"step id m02-s01 should start with m01-s")


@pytest.mark.parametrize("field", ["title", "who", "minutes", "text", "check"])
def test_step_missing_field(kit, field):
    edit_yaml(m01(kit), lambda d: steps(d)[0].pop(field))
    assert_error(kit, rf"m01-s01: missing {field}")


@pytest.mark.parametrize("minutes", ["20-30", 1.5, -5])
def test_step_minutes_must_be_whole(kit, minutes):
    edit_yaml(m01(kit), lambda d: steps(d)[0].update(minutes=minutes))
    assert_error(kit, r"m01-s01: minutes should be a whole number")


def test_step_lists_must_be_lists(kit):
    edit_yaml(m01(kit), lambda d: steps(d)[0].update(bench="named-first-print"))
    assert_error(kit, r"m01-s01: bench should be a list")


def test_step_who_must_be_known(kit):
    edit_yaml(m01(kit), lambda d: steps(d)[0].update(who="robot"))
    assert_error(kit, r"who should be kid, grown-up, grown-up helps or together")


def test_step_uses_unknown_part(kit):
    edit_yaml(m01(kit), lambda d: steps(d)[0]["parts"].append("m01-ghost"))
    assert_error(kit, r"uses part m01-ghost, which parts.yaml doesn't have")


def test_step_uses_part_from_a_later_box(kit):
    edit_yaml(m01(kit), lambda d: steps(d)[0]["parts"].append("m04-enclosure"))
    assert_error(kit, r"uses m04-enclosure, which doesn't arrive until mission 4")


def test_part_in_box_no_step_uses(kit):
    def f(d):
        for s in steps(d):
            if "m01-tool-roll" in s.get("parts", []):
                s["parts"].remove("m01-tool-roll")
    edit_yaml(m01(kit), f)
    assert_error(kit, r"part m01-tool-roll is in the box but no guide step uses it")


def test_step_mentions_unknown_feature(kit):
    edit_yaml(m01(kit), lambda d: steps(d)[0].update(features=["teleporter"]))
    assert_error(kit, r"mentions feature teleporter")


def test_step_mentions_a_later_feature(kit):
    edit_yaml(m01(kit), lambda d: steps(d)[0].update(features=["printer-brain"]))
    assert_error(kit, r"mentions printer-brain, which doesn't arrive until mission 6")


def test_step_names_unknown_bench_test(kit):
    edit_yaml(m01(kit), lambda d: steps(d)[0].update(bench=["ghost"]))
    assert_error(kit, r"names bench test ghost, which neither bench/")


def test_draft_guide_on_unproven_things_is_a_warning(kit):
    assert_warning(kit, r"still to verify")
    assert_warning(kit, r"relies on bench test named-first-print, which hasn't passed yet")
    assert_warning(kit, r"relies on first-print, which is still planned")


@pytest.mark.parametrize("pattern", [r"still to verify", r"hasn't passed yet", r"which is still planned"])
def test_ready_guide_cannot_rely_on_unproven_things(kit, pattern):
    edit_yaml(m01(kit), lambda d: d["guide"].update(status="ready"))
    assert_error(kit, pattern)


# ---------- bench tests ----------

def bench(kit):
    return kit / "kit/bench.yaml"


def test_duplicate_bench_test(kit):
    edit_yaml(bench(kit), lambda d: d["tests"].append(dict(d["tests"][0])))
    assert_error(kit, r"test kid-builds-mk4s is listed twice")


def test_bench_status_must_be_known(kit):
    edit_yaml(bench(kit), lambda d: d["tests"][0].update(status="maybe"))
    assert_error(kit, r"status should be open, passed or failed")


def test_passed_bench_test_needs_a_result(kit):
    edit_yaml(bench(kit), lambda d: d["tests"][0].update(status="passed"))
    assert_error(kit, r"kid-builds-mk4s is passed; say what was found")


def test_failed_bench_test_needs_a_result(kit):
    edit_yaml(bench(kit), lambda d: d["tests"][0].update(status="failed"))
    assert_error(kit, r"kid-builds-mk4s is failed; say what was found")


def test_bench_test_needs_its_mission(kit):
    edit_yaml(bench(kit), lambda d: d["tests"][0].pop("mission"))
    assert_error(kit, r"kid-builds-mk4s needs the mission it belongs to")


def test_passed_bench_test_clears_the_warning(kit):
    edit_yaml(bench(kit), lambda d: next(t for t in d["tests"] if t["id"] == "named-first-print").update(
        status="passed", result="Printed in 14 minutes on a fresh build."))
    assert not any("named-first-print, which hasn't passed" in w for w in run(kit)[1])


# ---------- the site ----------

class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.hrefs, self.ids = [], set()

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if a.get("id"):
            self.ids.add(a["id"])
        if tag == "a" and a.get("href"):
            self.hrefs.append(a["href"])


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    out = tmp_path_factory.mktemp("dist")
    build_site.build(out)
    return out


def test_site_has_every_page(site):
    names = {str(p.relative_to(site)) for p in site.rglob("*.html")}
    assert names == {"index.html", "crate.html", "guide/index.html", "guide/m01.html", "guide/m01-book.html", "design/index.html"}
    assert (site / ".nojekyll").exists()


def test_site_keeps_private_things_private(site):
    text = "".join(p.read_text() for p in site.rglob("*.html")).lower()
    for secret in ("pricing model", "gross margin", "margins", "subscription price", "per box price", "signups", "refund", *PRIVATE):
        assert secret.lower() not in text, secret
    assert not re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", text), "no email addresses on the public site"


def test_guide_lists_every_box_part(site):
    html = (site / "guide/m01.html").read_text()
    doc = yaml.safe_load((ROOT / "kit/parts.yaml").read_text())
    for r in doc["missions"][0]["rows"]:
        assert build_site.e(r["name"]) in html, r["id"]


def test_guide_steps_are_anchored_and_link_to_prefilled_issues(site):
    p = Links()
    p.feed((site / "guide/m01.html").read_text())
    steps_ = yaml.safe_load((ROOT / "kit/missions/01-build-it.yaml").read_text())["guide"]["steps"]
    for s in steps_:
        assert s["id"] in p.ids
    issues = [h for h in p.hrefs if "issues/new" in h]
    assert len(issues) == 2 * len(steps_)
    for h in issues:
        q = parse_qs(urlparse(h).query)
        assert h.startswith("https://github.com/opencrates/layerup/issues/new?")
        assert q["labels"][0].startswith("feedback,") and q["title"][0].startswith("[m01-s")
        assert "Kit version:" in q["body"][0]


def test_draft_steps_show_what_is_unproven(site):
    html = (site / "guide/m01.html").read_text()
    assert "To verify:" in html and "Bench test to run: Named first print" in html and "Still to design:" in html
    assert "Draft: help us test it" in html


def test_internal_links_resolve(site):
    for page in site.rglob("*.html"):
        p = Links()
        p.feed(page.read_text())
        for h in p.hrefs:
            if h.startswith(("http://", "https://", "mailto:", "#")):
                if h.startswith("#") and len(h) > 1:
                    assert h[1:] in p.ids, f"{page.relative_to(site)} links to missing anchor {h}"
                continue
            target = (page.parent / h.split("#")[0]).resolve()
            if target.is_dir():
                target = target / "index.html"
            assert target.exists(), f"{page.relative_to(site)} links to missing {h}"


def test_outside_links_are_https(site):
    for page in site.rglob("*.html"):
        p = Links()
        p.feed(page.read_text())
        assert not [h for h in p.hrefs if h.startswith("http://")], page


def test_kid_page_has_all_twelve_missions(site):
    html = (site / "index.html").read_text()
    for f in sorted((ROOT / "kit/missions").glob("*.yaml")):
        m = yaml.safe_load(f.read_text())
        assert f'id="mission-{m["mission"]}"' in html and build_site.e(m["name"]) in html


def test_kid_page_escapes_kit_text():
    missions = [yaml.safe_load(p.read_text()) for p in sorted((ROOT / "kit/missions").glob("*.yaml"))]
    missions[0]["page"]["project"] = "</script><script>alert(1)</script>"
    assert "<script>alert(1)" not in build_site.kid_page(missions)


def test_crate_guide_escapes_kit_text():
    parts_, features_, missions = build_site.load()
    parts_["missions"][0]["rows"][0]["name"] = "<img src=x onerror=alert(1)>"
    parts_["stores"]["prusa"]["name"] = '"><script>alert(2)</script>'
    out = build_site.crate_page(parts_, features_, missions)
    assert "<img src=x" not in out and "<script>alert(2)" not in out


def money_in(html: str, label: str) -> str:
    m = re.search(r"<b>(\$[\d,]+)</b><span>" + re.escape(label), html)
    assert m, label
    return m.group(1)


def test_the_kid_page_and_crate_guide_agree_on_costs(site):
    kid, crate = (site / "index.html").read_text(), (site / "crate.html").read_text()
    assert f'class="amt">{money_in(crate, "parts for the whole year")}<small>' in kid
    assert f"Mission 1, the printer kit: {money_in(crate, 'Mission 1, the printer kit')}" in kid
    big = re.search(r"<b>(\$[\d,]+)</b><span>the biggest after Mission 1: Mission (\d+), ([^<]+)", crate)
    assert big and f"The biggest after the printer, Mission {big[2]} ({big[3]}): {big[1]}" in kid
    assert big[2] != "1"
    assert f"about {money_in(crate, 'a typical mission after Mission 1')}</li>" in kid
    share = re.search(r"<b>(\d+%)</b><span>of the year's parts cost isn't checked", crate)
    assert share and f"<li>{share[1]} of that isn't checked at a store yet" in kid
    assert "<!--" not in kid.split("<style>")[0] + kid.split("</style>")[1]
    assert not re.search(r"<!--[A-Z0-9]+-->", kid + crate), "every placeholder filled"


def test_the_year_adds_up_to_the_parts_list(site):
    doc = yaml.safe_load((ROOT / "kit/parts.yaml").read_text())
    total = sum(r["price"] for pm in doc["missions"] for r in pm["rows"] if r.get("kind") == "part")
    assert money_in((site / "crate.html").read_text(), "parts for the whole year") == f"${total:,.0f}"


@pytest.mark.parametrize("page", ["index.html", "crate.html"])
def test_nothing_on_the_shared_pages_is_selling_or_says_where_we_live(site, page):
    html = (site / page).read_text().lower()
    for words in ("buy now", "subscribe", "/month", "best value", "suggested price", "skip or cancel", "installments",
                  "ships with", "ask us", *PRIVATE):
        assert not re.search(whole_word(words), html), words


def whole_word(w: str) -> str:
    """A regex for w that won't match inside a longer word, but still matches 'name@' at the start of an address."""
    w = w.lower()
    return (r"(?<!\w)" if w[:1].isalnum() else "") + re.escape(w) + (r"(?!\w)" if w[-1:].isalnum() else "")


@pytest.mark.parametrize("page", ["index.html", "crate.html", "guide/index.html", "guide/m01.html", "guide/m01-book.html"])
def test_make_only_ever_means_making_the_crate(site, page):
    """Open Crates' words: a grown-up makes the crate (orders, prints, packs), a kid builds what's in it, and someone
    designs a crate. 'Make' never means anything else on the pages families read."""
    text = re.sub(r"(?s)<(script|style)\b.*?</\1>", " ", (site / page).read_text())
    text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text))
    loose = [m.group(0) for m in re.finditer(r"(?i)\b(make|makes|making|made|maker|makers)\b.{0,24}", text)
             if not re.match(r"(?i)(make|makes|making) the crates?\b", m.group(0))]
    assert not loose, loose


def test_the_pages_point_at_the_public_repo_and_its_licenses(site):
    for page in ("index.html", "crate.html", "guide/m01.html"):
        html = (site / page).read_text()
        assert 'href="https://github.com/opencrates/layerup"' in html, page
        assert 'LayerUp is an <a href="https://opencrates.org/">Open Crate</a>' in html, page
    assert "MIT-licensed" in (site / "crate.html").read_text() and "CC BY-SA" in (site / "crate.html").read_text()
    assert (ROOT / "LICENSE").read_text().startswith("MIT License")
    assert "Attribution-ShareAlike 4.0" in (ROOT / "LICENSE-content").read_text()


def test_kid_page_is_honest_about_where_it_stands(site):
    html = (site / "index.html").read_text()
    assert "nobody has built LayerUp yet" in html
    assert html.count("Still to prove on a real build:") == len({b["mission"] for b in build_site.load_bench().values()})


def test_status_line_reads_right_for_one_or_many_and_drops_early_idea_once_tested():
    _, _, missions = build_site.load()
    for m in missions[:3]:
        m["guide"]["status"] = "draft"
    assert "Missions 1, 2 and 3 have draft guides" in build_site.status_line(missions, {})
    passed = {"x": {"mission": 1, "status": "passed"}}
    assert "nobody has built" not in build_site.status_line(missions, passed)


def test_rebuild_removes_withdrawn_pages(tmp_path):
    (tmp_path / "guide").mkdir()
    (tmp_path / "guide" / "m07.html").write_text("old")
    build_site.build(tmp_path)
    assert not (tmp_path / "guide" / "m07.html").exists()


def test_build_refuses_to_wipe_an_unexpected_folder(tmp_path):
    (tmp_path / "important.txt").write_text("keep")
    with pytest.raises(SystemExit):
        build_site.build(tmp_path)


def test_build_ignores_finder_files(tmp_path):
    (tmp_path / ".DS_Store").write_text("x")
    build_site.build(tmp_path)
    assert (tmp_path / "index.html").exists()


def test_broken_kit_leaves_the_old_site(tmp_path, monkeypatch):
    out = tmp_path / "dist"
    build_site.build(out)
    broken = tmp_path / "kit"
    shutil.copytree(ROOT / "kit", broken)
    (broken / "features.yaml").write_text("features: [")
    monkeypatch.setattr(build_site, "KIT", broken)
    with pytest.raises(yaml.YAMLError):
        build_site.build(out)
    assert (out / "index.html").exists()


@pytest.mark.parametrize("n", [4, 8, 12, 16, 20])
def test_booklet_order_uses_every_page_once(n):
    pairs = build_site.booklet_order(n)
    assert sorted(p for pair in pairs for p in pair) == list(range(1, n + 1))
    assert pairs[0] == (n, 1)                                 # the outside sheet: back cover beside the front cover
    assert all(a + b == n + 1 for a, b in pairs)              # facing pages of one side always add up to n + 1
    assert [b for _, b in pairs[0::2]] == list(range(1, n // 2, 2))   # front sides carry the odd pages, outside in


def test_mission_book_is_a_multiple_of_four_pages():
    _, _, missions = build_site.load()
    m = next(m for m in missions if m["guide"]["steps"])
    assert len(build_site.book_pages(m, build_site.load()[0])) % 4 == 0


@pytest.mark.skipif(not PRIVATE, reason="no .private-words file in this copy")
def test_no_private_words_anywhere_in_the_repo():
    files = subprocess.run(["git", "ls-files", "-co", "--exclude-standard", "-z"], cwd=ROOT, capture_output=True,
                           check=True).stdout.decode().split("\0")
    found = []
    for name in filter(None, files):
        path = ROOT / name
        if not path.is_file():
            continue
        text = path.read_bytes().decode("utf-8", "ignore").lower()
        found += [f"{name}: {w}" for w in PRIVATE if re.search(whole_word(w), text)]
    assert not found, found


def test_fine_print_shows_once_on_the_crate_guide_only(tmp_path):
    """The parts-and-steps disclaimer lives in kit/disclaimer.yaml and appears once, beside the shopping lists."""
    build_site.build(tmp_path)
    d = yaml.safe_load((ROOT / "kit/disclaimer.yaml").read_text())
    text = d["text"].format(age=d["age"])
    crate = (tmp_path / "crate.html").read_text()
    assert crate.count(build_site.e(text)) == 1
    for claim in ("recommendations only", "mistakes", "supervise", "Suggested age", "no warranty", "Nothing is sold"):
        assert claim in text
    for f in tmp_path.rglob("*.html"):
        if f.name != "crate.html":
            assert "recommendations only" not in f.read_text(), f


def test_every_page_carries_the_review_loader_that_stays_off_for_visitors(tmp_path):
    """Review mode (hub README): one tiny loader per page, which only loads the hub's review.js after ?edit, and which
    names a real kit file as the source of each page's words, so review notes lead back to kit/, not site/dist."""
    import json as _json
    build_site.build(tmp_path)
    pages = sorted(tmp_path.rglob("*.html"))
    assert pages
    for f in pages:
        text = f.read_text()
        assert text.count('k="oc-review"') == 1, f
        tag = text[text.index('<script>(function(){try{var q=new URLSearchParams'):]
        tag = tag[:tag.index("</script>")]
        assert 'if(localStorage.getItem(k)!=="1")return;' in tag            # visitors stop here
        assert tag.index("return;") < tag.index("createElement")
        cfg = _json.loads(re.search(r"var c=(\{.*?\}),s=", tag)[1])
        assert cfg["src"] == "https://opencrates.org/review.js"
        assert cfg["repo"] == "opencrates/layerup"
        rel = f.relative_to(tmp_path).as_posix()
        source = cfg["kit"].split(";")[0].split(",")[0].split(" and ")[0]
        assert (build_site.ROOT / source).exists(), (rel, source)
        for pattern, hint in _json.loads(cfg["ids"]):
            re.compile(pattern)
            assert hint.startswith("kit/")
        assert text.index('k="oc-review"') > text.rfind("<body") or "<body" not in text


def test_review_loader_goes_before_the_end_of_any_page():
    assert build_site.with_review_loader("crate.html", "<html><body>x</body></html>").endswith("</script></body></html>")
    assert build_site.with_review_loader("index.html", "<html>x</html>").endswith("</script></html>")
    assert build_site.with_review_loader("index.html", "x").endswith("</script>")
    assert build_site.review_source("guide/m01-book.html").endswith(", levels (its parts list: kit/parts.yaml)")
    assert build_site.review_source("guide/m99.html") == "kit/missions/, guide"
    assert build_site.review_source("other.html") == "kit/"


# ---------- grown-up prep time (kit/missions prep:) ----------

def _missions():
    return build_site.load()[2]


def test_every_box_says_how_long_the_grown_ups_prep_takes():
    """prep: is the one place a box's prep time lives: whole minutes, honest about being an estimate, plain words."""
    missions = _missions()
    assert len(missions) == 12
    for m in missions:
        p = m.get("prep")
        assert isinstance(p, dict), m["mission"]
        assert isinstance(p["minutes"], int) and 5 <= p["minutes"] <= 240, m["mission"]
        assert isinstance(p["timed"], bool), m["mission"]
        assert p["what"].strip().endswith(".") and not re.search(r"[<>`]", p["what"]), m["mission"]
        assert re.search(r"\border\b|\borders\b", p["what"]) and "pack the box" in p["what"], m["mission"]


def test_prep_shows_as_an_estimate_until_a_family_times_it():
    m = {"prep": {"minutes": 45, "timed": False, "what": "x."}}
    assert build_site.prep_time(m) == "about 45 min (estimate)"
    m["prep"]["timed"] = True
    assert build_site.prep_time(m) == "about 45 min"
    assert build_site.prep_average([{"prep": {"minutes": 40}}, {"prep": {"minutes": 52}}]) == 45   # 46 → nearest 5
    assert build_site.prep_average([{"prep": {"minutes": 60}}, {"prep": {"minutes": 70}}]) == 65


def test_the_pages_show_each_boxs_prep_exactly_as_the_kit_says(site):
    """The drift check: change a box's prep in kit/missions and every page that shows it changes with it."""
    missions = _missions()
    crate = (site / "crate.html").read_text()
    kid = (site / "index.html").read_text()
    for m in missions:
        n, p = m["mission"], m["prep"]
        box = crate[crate.index(f'id="box-{n}"'):]
        box = box[:box.index("</details>")]
        assert f"about {p['minutes']} min of prep" in box, n
        assert html.escape(p["what"]) in box and build_site.prep_time(m) in box, n
        card = kid[kid.index(f'id="mission-{n}"'):]
        card = card[:card.index("</details>")]
        assert html.escape(build_site.prep_time(m)) in card, n
        guide = site / f"guide/m{n:02d}.html"
        if guide.exists():
            assert html.escape(p["what"]) in guide.read_text(), n
    avg = build_site.prep_average(missions)
    assert f"<b>{avg} min</b><span>your prep for a typical box" in crate


# ---------- light and dark (tools/theme.py) ----------

def test_every_page_has_one_theme_toggle_and_its_script_in_the_head(site):
    pages = sorted(site.rglob("*.html"))
    assert pages
    for f in pages:
        text = f.read_text()
        assert "<!--THEME-->" not in text, f
        assert text.count('class="oc-theme"') == 1, f
        assert text.count('value="light"') == 1 and text.count('value="dark"') == 1, f
        head = text[:text.index("<title")]
        assert 'localStorage.getItem(k)' in head and '"oc-theme"' in head, f      # runs before anything is drawn


def test_every_page_has_dark_colors_for_the_device_and_for_a_pick(site):
    for f in sorted(site.rglob("*.html")):
        text = f.read_text()
        assert re.search(r"prefers-color-scheme: ?dark\) ?\{ ?:root:where\(:not\(\[data-theme=light\]\)\)", text), f
        assert re.search(r":root:where\(\[data-theme=dark\]\) ?\{", text), f


# ---------- the design system (design/theme.json on opencrate.design) ----------

def test_the_theme_passes_the_design_check_with_every_mission_and_rank_color():
    from opencrate import design
    from opencrate.kit import load as load_kit
    theme = design.load(ROOT / "design" / "theme.json")
    assert theme.name == "LayerUp" and theme.prefix == "lu"
    assert design.check(theme, load_kit(ROOT)) == []


def test_pages_use_tokens_not_raw_colors_or_fonts():
    sources = {f.name: "".join(re.findall(r"<style>(.*?)</style>", f.read_text(), re.S)) for f in (ROOT / "site/templates").glob("*.html")}
    sources["build_site.py"] = (ROOT / "tools/build_site.py").read_text()
    for name, text in sources.items():
        assert not re.findall(r"#[0-9A-Fa-f]{6}\b", text), name
        assert "fonts.googleapis" not in text and "Chakra Petch" not in text, name


def test_site_has_the_design_reference_page_and_tokens(site):
    import json as _json
    page = (site / "design/index.html").read_text()
    assert "LayerUp design system" in page and "Every check passes" in page
    tokens = _json.loads((site / "design/tokens.json").read_text())
    assert tokens["color"]["accent"]["$value"]["hex"] == "#6B4FA0"
    for f in ("index.html", "crate.html", "guide/index.html", "guide/m01.html", "guide/m01-book.html"):
        text = (site / f).read_text()
        assert "--oc-accent:#6B4FA0" in text and "fonts.googleapis.com" in text, f
    assert ".ocp-book .page{" in (site / "guide/m01-book.html").read_text()
    assert ".ocp-book" not in (site / "guide/m01.html").read_text()


def test_every_page_uses_only_tokens_it_defines(site):
    from opencrate import design
    for f in sorted(site.rglob("*.html")):
        assert design.undefined_tokens(f.read_text()) == set(), f


def test_every_page_has_the_site_bar_favicon_and_link_preview(site):
    """The shared chrome (opencrate.design.chrome): the bar lists the crate's pages from any depth, marks the current
    one, and each page names its own address."""
    import yaml as _yaml
    crate = _yaml.safe_load((ROOT / "kit/crate.yaml").read_text())
    for f in sorted(site.rglob("*.html")):
        rel = f.relative_to(site).as_posix()
        text = f.read_text()
        assert text.count('<nav class="oc-sitebar"') == 1 and 'href="https://opencrates.org/"' in text, rel
        assert 'rel="icon" href="data:image/svg+xml,' in text and 'property="og:title"' in text, rel
        url = crate["site"] + ("" if rel == "index.html" else rel.removesuffix("index.html"))
        assert f'<link rel="canonical" href="{url}">' in text, rel
        current = {"index.html": "For kids", "crate.html": "Crate guide", "guide/index.html": "Build guide",
                   "design/index.html": "Design system"}.get(rel)
        if current:
            assert f'aria-current="page">{current}</a>' in text, rel
        assert text.count('aria-current="page"') == (1 if current else 0), rel
    deep = (site / "guide/index.html").read_text()
    assert 'href="../crate.html">Crate guide</a>' in deep and 'href="../design/">Design system</a>' in deep


def test_with_theme_needs_one_mark_and_a_title():
    theme = _load("theme")
    good = "<html><head><title>t</title></head><body><!--THEME--></body></html>"
    out = theme.with_theme(good)
    assert out.index(theme.HEAD) < out.index("<title") and theme.TOGGLE in out
    for bad in ("<title>t</title>no mark", "<title>t</title><!--THEME--><!--THEME-->", "<!--THEME--> but no title"):
        with pytest.raises(ValueError):
            theme.with_theme(bad)


# ---------- mission cards: short, with more on demand, and a list to jump to any of them ----------

def test_each_mission_has_a_card_to_jump_to_with_its_details_folded_away(site):
    kid = (site / "index.html").read_text()
    missions = _missions()
    for m in missions:
        assert kid.count(f'href="#mission-{m["mission"]}"') == 1 and kid.count(f'id="mission-{m["mission"]}"') == 1, m["mission"]
    assert 'class="more oc-more"' in kid and "location.hash" in kid


def test_each_boxs_prep_counts_the_orders_its_parts_list_really_needs():
    """'Place 3 orders' has to stay true when kit/parts.yaml changes: one order per store with nothing local about it
    (a hardware-store trip, your printer, things already at home and fees are not orders)."""
    local = {"hardware", "print", "print3d", "custom", "home", "fees", "printables"}
    parts, _, missions = build_site.load()
    for m in missions:
        n = m["mission"]
        stores = {r["store"] for r in build_site.box_rows(parts, n) if r.get("kind") == "part" and not r.get("for_box")}
        stores |= {r["store"] for pm in parts["missions"] if pm["mission"] != n for r in pm["rows"]
                   if "id" in r and r.get("kind") == "part" and r.get("buy_with") == n}
        orders = len(stores - local)
        said = re.search(r"Place (\d+) orders?", m["prep"]["what"])
        assert (int(said[1]) if said else 0) == orders, (n, orders, m["prep"]["what"])
        assert ("hardware" in stores) == ("hardware-store trip" in m["prep"]["what"]), n


def test_a_rebuild_over_the_card_the_ci_wrote_still_works(tmp_path):
    """CI writes crate.json into the built site; a second build into the same folder must not call it a stray file."""
    build_site.build(tmp_path)
    (tmp_path / "crate.json").write_text("{}")
    build_site.build(tmp_path)
    assert (tmp_path / "index.html").exists()


def test_every_mission_needs_its_rank(kit):
    edit_yaml(sorted((kit / "kit/missions").glob("01-*.yaml"))[0], lambda d: d.pop("rank"))
    assert_error(kit, "needs rank")


def test_a_kit_the_review_loader_cant_read_leaves_the_old_site_alone(tmp_path, monkeypatch):
    """The loader needs `repo` in kit/crate.yaml; if that's wrong the build stops before it deletes the published site."""
    build_site.build(tmp_path)
    before = (tmp_path / "index.html").read_text()

    def broken(root):
        raise ValueError("kit/crate.yaml needs repo: owner/name")
    monkeypatch.setattr(build_site, "_load_kit", broken)
    with pytest.raises(ValueError, match="repo"):
        build_site.build(tmp_path)
    assert (tmp_path / "index.html").read_text() == before


def test_a_missing_fine_print_stops_the_build(monkeypatch):
    monkeypatch.setattr(build_site, "_disclaimer_html", lambda root: "")
    with pytest.raises(FileNotFoundError, match="disclaimer.yaml"):
        build_site.disclaimer_html()
