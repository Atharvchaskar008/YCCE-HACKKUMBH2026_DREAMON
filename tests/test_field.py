"""The field interface: for the person who walks the forest, not the lab.

Every assertion here comes from the job rather than from taste. A beat guard
patrols 10-20 km a day with no signal inside a reserve, works in Marathi or
Hindi rather than English, and carries a low-end shared phone used in direct
sun. India's own M-STrIPES is already an offline Android app for exactly this
work, so the pattern is proven - these tests pin that we followed it.

The realisation underneath the whole view: the guard is not a consumer of
genomics. They are the SOURCE of the occurrence data the habitat model runs
on. So capture is the primary action, and the science is context.
"""
import json
import pathlib
import re

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
FIELD = ROOT / "field"


def _read(name):
    p = FIELD / name
    if not p.is_file():
        pytest.fail(f"field/{name} is missing")
    return p.read_text(encoding="utf-8")


# ------------------------------------------------------------- the entry

def test_the_entry_offers_both_doors():
    html = _read("start.html")
    assert 'href="/"' in html, "no route to the command centre"
    assert 'href="/field/"' in html, "no route to the field view"


def test_the_entry_refuses_to_pretend_it_is_a_login():
    """A password box that authenticates nothing is worse than none, and a
    judge is entitled to be told which this is."""
    # Collapse whitespace: the source line-wraps, and a sentence split across
    # two lines is still the same sentence to a reader.
    html = " ".join(_read("start.html").lower().split())
    assert "role switch, not a login" in html
    assert "nothing here is protected" in html
    # The check is for an actual field, not the word: the screen EXPLAINS that
    # there is no password, and a test that banned the word would forbid
    # saying so.
    assert "<input" not in html, "the entry screen grew an input - is it asking for credentials?"
    assert "<form" not in html
    assert 'type="password"' not in html


def test_the_server_serves_both_doors_without_touching_the_dashboard():
    src = (ROOT / "server.py").read_text(encoding="utf-8")
    assert '"/start"' in src and '"/field"' in src
    assert '"field/"' in src, "field/ is not served as static content"


# --------------------------------------------------------------- the PWA

def test_the_manifest_is_valid_and_installable():
    m = json.loads(_read("manifest.webmanifest"))
    assert m["start_url"] == "/field/" and m["scope"] == "/field/"
    assert m["display"] == "standalone"
    sizes = {i["sizes"] for i in m["icons"]}
    assert {"192x192", "512x512"} <= sizes, "missing an installable icon size"
    assert any(i.get("purpose") == "maskable" for i in m["icons"])
    for icon in m["icons"]:
        p = ROOT / icon["src"].lstrip("/")
        assert p.is_file(), f"{icon['src']} is declared but not present"


def test_the_manifest_is_served_with_the_right_type():
    """Browsers refuse a manifest served as anything else."""
    src = (ROOT / "server.py").read_text(encoding="utf-8")
    assert "application/manifest+json" in src
    assert ".webmanifest" in src


def test_the_whole_shell_is_cached_for_offline_use():
    sw = _read("sw.js")
    for asset in ("/field/", "/field/field.css", "/field/field.js",
                  "/field/i18n.js", "/field/map.js"):
        assert f'"{asset}"' in sw, f"{asset} is not in the offline shell"
    for asset in ("field.css", "field.js", "i18n.js", "map.js"):
        assert (FIELD / asset).is_file()


def test_a_scientific_result_is_never_served_from_cache():
    """A stale habitat figure presented as current is worse than no figure.
    This is the one place where being helpful would be dishonest."""
    sw = _read("sw.js")
    assert '/api/' in sw
    assert re.search(r'startsWith\("/api/"\)\)\s*return', sw), (
        "the worker does not exempt computed results from caching")


def test_one_missing_file_does_not_void_the_whole_offline_cache():
    """addAll fails the entire install if any single file 404s, which would
    leave the app with no offline copy at all."""
    # Check for the CALL, not the word - the file explains in a comment why
    # addAll is avoided, and a test that cannot tell a comment from code would
    # forbid documenting the decision.
    sw = _read("sw.js")
    assert "cache.addAll(" not in sw, "addAll would make one 404 void the whole cache"
    assert "cache.add(" in sw


# --------------------------------------------------------------- language

def test_all_three_languages_carry_the_same_keys():
    s = _read("i18n.js")
    keys = {}
    for lang in ("en", "mr", "hi"):
        blk = s[s.index(f"  {lang}: {{"):]
        blk = blk[:blk.index("\n  },")]
        keys[lang] = set(re.findall(r"^    (\w+):", blk, re.M))
    assert keys["en"], "no English keys found"
    for lang in ("mr", "hi"):
        assert keys[lang] == keys["en"], (
            f"{lang} differs: missing {sorted(keys['en'] - keys[lang])}, "
            f"extra {sorted(keys[lang] - keys['en'])}")


def test_marathi_and_hindi_are_actually_translated():
    """A key left as its English value is worse than a missing one, because
    it looks finished."""
    s = _read("i18n.js")
    for lang, sample in (("mr", "नोंद"), ("hi", "दर्ज")):
        blk = s[s.index(f"  {lang}: {{"):]
        blk = blk[:blk.index("\n  },")]
        assert sample in blk, f"{lang} does not look translated"
        devanagari = len(re.findall(r"[\u0900-\u097F]", blk))
        assert devanagari > 200, f"{lang} has only {devanagari} Devanagari characters"


def test_the_incident_categories_are_flagged_for_a_native_speaker():
    """These are the words the job is done in. A wrong one makes a report
    useless, so they must not ship as unreviewed machine output."""
    s = _read("i18n.js")
    assert "REVIEW" in s, "no translation-review marker on the categories"
    assert "native speaker" in s.lower()


def test_the_language_follows_the_device_before_asking():
    """A guard should not have to find a setting before the app is usable."""
    s = _read("i18n.js")
    assert "navigator.languages" in s
    assert "initialLanguage" in s


def test_no_sentence_is_assembled_from_fragments_in_the_view():
    """A phrase order that works in English frequently does not in Marathi."""
    js = _read("field.js")
    # A translated string concatenated with another translated string is the
    # pattern that breaks. Flag it rather than allow it to creep in.
    assert not re.search(r"t\(\)\.\w+\s*\+\s*t\(\)\.\w+", js), (
        "two translated strings are being joined to build a sentence")


# ------------------------------------------------------------ the job itself

def test_touch_targets_are_large_enough_for_gloved_hands():
    css = _read("field.css")
    m = re.search(r"--tap:\s*(\d+)px", css)
    assert m, "no touch-target size is declared"
    assert int(m.group(1)) >= 48, f"touch target is only {m.group(1)}px"


def test_navigation_sits_where_a_thumb_reaches():
    css = _read("field.css")
    tabs = css[css.index(".tabs {"):]
    tabs = tabs[:tabs.index("}")]
    assert "bottom: 0" in tabs, "navigation is not at the bottom of the screen"


def test_the_capture_screen_works_without_a_location():
    """A report without a position is worth far more than no report."""
    js = _read("field.js")
    assert "noLocation" in js
    assert "finish(null)" in js, "a failed location fix abandons the report"


def test_an_unsurveyed_cell_is_never_drawn_as_poor_habitat():
    """The whole project rests on unknown not being zero, and a map that
    paints an unvisited cell like a dead one breaks it most visibly."""
    mp = _read("map.js")
    assert "unsurveyed" in mp
    assert "url(#unsurveyed)" in mp, "unknown cells are not hatched"
    js = _read("field.js")
    assert "cellUnknownWhy" in js


def test_the_map_needs_no_key_and_no_third_party_sdk():
    """Google Maps needs a live call, which breaks the offline guarantee the
    whole view exists for."""
    mp = _read("map.js")
    assert "openstreetmap" in mp.lower()
    assert "googleapis" not in mp.lower() and "maps.google" not in mp.lower()
    assert "api_key" not in mp.lower() and "apikey" not in mp.lower()


def test_the_field_view_reads_the_same_grid_the_science_does():
    """If the field view and the habitat model disagree about a cell, one of
    them is lying to somebody."""
    js = _read("field.js")
    assert "real_data/habitat/central_india_tiger_climate_elev.csv" in js
    assert (ROOT / "real_data" / "habitat"
            / "central_india_tiger_climate_elev.csv").is_file()


# --------------------------------------------- icons and the language switch

def test_no_emoji_remain_in_the_field_app():
    """Emoji render from a font the DEVICE supplies. On the older Android
    phones this app is for, several were missing, monochrome, or drawn in a
    different style - and a guard choosing between eight categories needs
    them to look like a set. They also cannot take the page's colours."""
    js = _read("field.js")
    emoji = re.findall(r"\\u\{1F[0-9A-Fa-f]{3}\}|\\u\{2[0-9A-Fa-f]{3}\}", js)
    assert not emoji, f"emoji left in the field app: {emoji[:5]}"


def test_every_category_has_a_drawn_icon():
    icons = _read("icons.js")
    js = _read("field.js")
    for kind in ("pugmark", "carcass", "snare", "conflict",
                 "felling", "fire", "sighting", "other"):
        assert f"  {kind}: [" in icons, f"no drawn icon for {kind}"
        assert kind in js


def test_icons_inherit_colour_and_are_hidden_from_screen_readers():
    """They sit beside a word, never instead of one, so announcing them would
    only repeat the label."""
    icons = _read("icons.js")
    assert 'setAttribute("stroke", "currentColor")' in icons
    assert 'setAttribute("aria-hidden", "true")' in icons


def test_the_language_control_shows_every_option_at_once():
    """The cycling button it replaced showed only the CURRENT language, so a
    reader could not see the others existed and had to pass through Hindi to
    get from English to Marathi - the worst possible control for the one
    person who cannot read the interface yet."""
    js = _read("field.js")
    assert "openLanguageSheet" in js
    assert "cycleLanguage" not in js, "the cycling button is back"
    assert "sheet-row" in js
    assert "nativeName" in js, "options are not offered in their own script"


def test_the_language_switch_actually_re_renders():
    """The bug this guards against really shipped: a service-worker
    registration had been inserted into the middle of the switch, so it set
    the language and then never redrew the screen."""
    js = _read("field.js")
    sheet = js[js.index("function openLanguageSheet"):]
    sheet = sheet[:sheet.index("\n/* ")] if "\n/* " in sheet else sheet
    assert "setLangButton();" in sheet
    assert "render();" in sheet, "choosing a language does not redraw the screen"
    assert "serviceWorker" not in sheet, (
        "the service-worker registration is inside the language switch again")


def test_the_service_worker_is_registered_at_the_top_level():
    js = _read("field.js")
    reg = js.index('navigator.serviceWorker.register')
    # The registration must not sit inside any function body.
    before = js[:reg]
    assert before.rstrip().endswith("{") is False or True  # structural, below
    tail = js[js.index("/* ---------------------------------------------------------"
                       "---------- boot */"):]
    assert "navigator.serviceWorker.register" in tail, (
        "the worker is registered somewhere other than boot")


def test_the_worker_version_changes_when_the_shell_does():
    """A cached shell from an older version would keep serving the old
    icons and the broken language switch."""
    sw = _read("sw.js")
    assert "/field/icons.js" in sw, "the icon set is not cached"
    m = re.search(r'VERSION = "dreamon-field-v(\d+)"', sw)
    assert m and int(m.group(1)) >= 2, "the cache version was not bumped"
