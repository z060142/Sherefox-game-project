# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Check the settings overlay (docs/ui-contracts.md settings, title; docs/flows.md §4.1, §4.11) headless.

Usage (from the project root):
    uv run tests/check_settings.py

It regenerates tests/settings.atrec (tests/gen_playthrough.py settings) and replays it with --ports:

1. The title's 離開遊戲 emits title.quit and the run goes on (atrium.app.quit is a no-op headless); main's flow
   feeds an atrium.app.quit node from it.
2. The title's 設定 shows the settings surface (modal, above everything but cutin in game.json); Esc closes it.
   On Ch.1's opening paper F1 opens it, Backspace closes it; Esc with no overlay open opens it, a click on the
   dimmed screen closes it. The paper stays on page 1 throughout (the keys go to the overlay or open it).
3. Text language: picking English / 繁體中文 flips title.lang_en (the title's switch, one state) and
   settings.lang_sel, and settings.current follows the language (UI_SET_RES_CURRENT, {w} x {h} = 0 x 0 headless).
4. 大字譯名: sub_on goes false, then true; a click on 開 while it is on sends nothing. debate_ui reads world.cutinSub,
   and its beat gate reads world.settingsShown (the debate pauses while settings is open, as with the notes).
5. res_options: every write is the auto option only (UI_SET_RES_AUTO in the language of the moment, selected):
   display.nativeWidth/Height are 0 headless, so no preset fits.
6. settings_display: with display.* as a window writes them (native 1920x1080, rendering 1600x900, borderless):
   res_options = auto and the presets up to 1920 x 1080, auto selected; mode_sel 1; current 1600 x 900; picking
   1280 x 720 moves `sel` to it (atrium.display.set itself is a no-op headless).
7. The title's version panel (docs/ui-contracts.md title, docs/flows.md §4.1; tests/gen_playthrough.py title_menus,
   six recordings: zh-TW, and the same after the title's language toggle for English): the versions table and the
   imported board (the rows' bindings); the v2 entry opens the panel (menu_on); its five rows in the order
   staged, staged_debate, old, old_debate, trial with their titles and notes in the language of the moment, all
   enabled (a disabled row, enabled 0 in versions.csv, would show the 製作中 tag and never take the focus); a click
   where the v2 entry is and one on Ch.1's place outside the panel send nothing while it is open; 返回 and Esc
   (on the panel and on 返回) close it and the focus comes back to the entry; Enter on the entry opens it, Tab /
   Down / Up move only between 返回 and the enabled rows; Enter on `old` starts chapter 101 at its first step (and
   world.verStart), a click on `old_debate` its debate step with world.d1Dev, on `staged_debate` chapter 103's
   staged debate step (kind d1sdebate, docs/flows.md §4.16) with world.d1Dev (the fixed loadout), on `staged`
   chapter 103 at its first step (docs/flows.md §4.17) with world.verStart, on `trial` chapter 102's showcase
   (`xtatrium trace --signals world.*`).
No warning or error on stderr. The checks write no files besides the regenerated recordings.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
import check_playthrough as cp  # noqa: E402
import gen_playthrough  # noqa: E402
from xt_cli import EXE, XTFRAME, compile_game  # noqa: E402

# the version panel (docs/ui-contracts.md title): the rows in this order, (chapter, debateOnly, enabled) each
MENU_ROWS = {"staged": (103, 0, True), "staged_debate": (103, 1, True), "old": (101, 0, True),
             "old_debate": (101, 1, True), "trial": (102, 0, True)}
MENU_TITLES = {"staged": "UI_V2_MENU_STAGED", "staged_debate": "UI_V2_MENU_STAGED_DEBATE", "old": "UI_V2_MENU_OLD",
               "old_debate": "UI_V2_MENU_OLD_DEBATE", "trial": "UI_V2_MENU_TRIAL"}


def lists(events, port: str) -> list[tuple[int, list]]:
    out = []
    for t, kind, rest in events:
        if kind == "write" and rest.startswith(port + " "):
            out.append((t, json.loads(json.loads(rest[len(port) + 1:]))))
    return out


def check_static(fail: cp.Failures) -> None:
    game = json.loads((ROOT / "game.json").read_text(encoding="utf-8"))
    fail.check(game.get("display") == {"mode": "windowed", "resolution": "auto", "msaa": 1, "gpuImageBudget": 300}, f"game.json display {game.get('display')}")
    order = [s["ui"] for s in game["ui"]["surfaces"]]
    surf = next((s for s in game["ui"]["surfaces"] if s["ui"] == "settings"), {})
    fail.check(surf.get("modal") is True and surf.get("visible") is False, f"game.json settings surface {surf}")
    fail.check("settings" in order and order.index("settings") == order.index("cutin") - 1,
               f"game.json surfaces: settings must be right below cutin ({order})")
    fail.check("flows/settings.xtflow" in game["flows"], "game.json flows: no settings")
    main = json.loads((ROOT / "flows" / "main.xtflow").read_text(encoding="utf-8"))
    quits = {n["id"] for n in main["nodes"] if n["type"] == "atrium.app.quit"}
    fail.check(any(e["from"] == "ui#title.quit" and e["to"].split(".")[0] in quits for e in main["edges"]),
               "main: ui#title.quit does not reach an atrium.app.quit node")
    deb = json.loads((ROOT / "flows" / "debate_ui.xtflow").read_text(encoding="utf-8"))
    fail.check(any(e["from"] == "world.cutinSub" for e in deb["edges"]), "debate_ui does not read world.cutinSub")
    # the debate pauses while settings is open, as with the notes: main writes world.settingsShown, and it reaches
    # the expression that gates debate_ui's beat
    fail.check(any(e["from"] == "settingsVis.out" and e["to"] == "world.settingsShown" for e in main["edges"]),
               "main does not write world.settingsShown")
    beat = next((n for n in deb["nodes"] if n["id"] == "beatOk"), {})
    fed = {e["to"].split(".")[0] for e in deb["edges"] if e["from"] == "world.settingsShown"}
    reach = {e["to"].split(".")[0] for e in deb["edges"] if e["from"].split(".")[0] in fed}
    fail.check("settingsOnN" in beat.get("params", {}).get("expr", "") and "beatOk" in reach,
               "debate_ui: the beat gate does not read world.settingsShown")


def check_display(fail: cp.Failures, zh: dict) -> None:
    label = "settings_display"
    ticks = gen_playthrough.settings_display()
    events, err = cp.run("settings_display", ticks, None, None)
    for line in err.splitlines():
        fail.check(not line.startswith(("warning:", "error:")), f"{label}: stderr: {line}")
    tr = cp.Trace(events)
    d = gen_playthrough.DISPLAY
    fail.check(tr.last("settings.mode_sel") == 1, f"{label}: mode_sel {tr.last('settings.mode_sel')}")
    want = zh["UI_SET_RES_CURRENT"].replace("{w}", str(d["width"])).replace("{h}", str(d["height"]))
    fail.check(tr.last("settings.current") == want, f"{label}: current {tr.last('settings.current')!r} != {want!r}")
    writes = [rows for _, rows in lists(events, "settings document.res_options")]
    labels = [zh["UI_SET_RES_AUTO"], "1280 × 720", "1600 × 900", "1920 × 1080"]
    fail.check(len(writes) >= 3, f"{label}: res_options written {len(writes)} time(s)")
    if len(writes) >= 3:
        fail.check([r["label"] for r in writes[-2]] == labels and [r["sel"] for r in writes[-2]] == [True, False, False, False],
                   f"{label}: res_options after display.changed {writes[-2]}")
        fail.check([r["label"] for r in writes[-1]] == labels and [r["sel"] for r in writes[-1]] == [False, True, False, False],
                   f"{label}: res_options after picking 1280 x 720 {writes[-1]}")
    if not fail.items:
        print(f"{label}: res_options {labels}, sel auto -> 1280 x 720; mode_sel 1; current {want}")


# ---------------------------------------------------------------- the title's version panel

def world_trace(name: str, ticks: int) -> list[tuple[int, str, str]]:
    """`xtatrium trace --signals world.*` of a recording: (tick, signal, new value or "pulse")."""
    p = subprocess.run([str(EXE), "trace", "--game", ".", "--replay", str(ROOT / "tests" / f"{name}.atrec"),
                        "--ticks", str(ticks), "--signals", "world.*"], capture_output=True, text=True,
                       encoding="utf-8", cwd=ROOT, env=dict(os.environ, XTATRIUM_XTFRAME_DIR=XTFRAME))
    if p.returncode != 0:
        raise SystemExit(f"error: xtatrium trace {name} exited {p.returncode}\n{p.stderr}")
    out = []
    for line in p.stdout.splitlines():
        m = re.match(r"^t(\d+) (world\.\w+) (?:pulse|.* -> (.*))$", line)
        if m:
            out.append((int(m.group(1)), m.group(2), m.group(3) if m.group(3) is not None else "pulse"))
    return out


def check_menu_static(fail: cp.Failures) -> None:
    rows = cp.load("versions")
    fail.check([r["id"] for r in rows] == list(MENU_ROWS), f"versions: rows {[r['id'] for r in rows]}")
    for r in rows:
        want = MENU_ROWS.get(r["id"])
        fail.check((r["chapter"], r["debateOnly"], r["enabled"]) == want,
                   f"versions {r['id']}: chapter / debateOnly / enabled {(r['chapter'], r['debateOnly'], r['enabled'])} != {want}")
    game = json.loads((ROOT / "game.json").read_text(encoding="utf-8"))
    fail.check(game["tables"].get("versions") == "data/versions.json", "game.json: no table versions")
    xt = (ROOT / "ui" / "project" / "title" / "title.xt").read_text(encoding="utf-8")

    def elem(eid: str) -> str:
        m = re.search(rf'<div id="{eid}"[^>]*>(?:[^<]*</div>)?', xt)
        return m.group(0) if m else ""
    for eid, parts in (("btn-v2", ['on:click="emit(menu_open)"', 'bind:disabled="menu_on"']),
                       ("btn-v2-k", ["@UI_V2_TITLE_ENTRY"]), ("btn-v2-t", ["@CHAP_D01_TITLE"]),
                       ("btn-v2-go", ["@UI_V2_MENU_VERSIONS"]),
                       ("v2menu", ['bind:display="menu_on"', "focus-trap", 'on:key(Escape)="emit(menu_close)"']),
                       ("menu-head", ["@UI_V2_MENU_VERSIONS"]),
                       ("menu-back", ["@BTN_BACK", "emit(menu_close)", "key(Escape)"]),
                       ("ver-row", ['bind:disabled="item(enabled) | not"', "set(version, repeat.index)", "key(Escape)"]),
                       ("ver-title", ['bind:text="item(title)"']), ("ver-note", ['bind:text="item(note)"']),
                       ("ver-tag", ['bind:display="item(enabled) | not"', "@UI_V2_MENU_WIP"])):
        e = elem(eid)
        fail.check(bool(e) and all(x in e for x in parts), f"title.xt #{eid}: wants {parts}, has {e[:200]!r}")
    fail.check('<repeat id="ver-list" port="versions">' in xt, "title.xt: #ver-list is not a repeat of versions")
    for gone in ("v2dev", "stagedev", "btn-v2-dev", "btn-stage-dev"):
        fail.check(gone not in xt, f"title.xt still has {gone}")
    for eid in ("btn-ch1", "btn-ch2", "btn-ch3", "btn-settings", "btn-quit", "lang-toggle"):
        fail.check('bind:disabled="menu_on"' in elem(eid), f"title.xt #{eid} is not disabled while the panel is open")


def check_menu_run(fail: cp.Failures, name: str, ticks: int, zh: dict, en: dict) -> None:
    lang_en = name.endswith("_en")
    L = en if lang_en else zh
    plan = gen_playthrough.TITLE_MENU_PLAN[name]
    at = {}
    for what, t in plan:
        at.setdefault(what, []).append(t)
    events, err = cp.run(name, ticks, None, None)
    for line in err.splitlines():
        fail.check(not line.startswith(("warning:", "error:")), f"{name}: stderr: {line}")
    tr = cp.Trace(events)
    emits = [(t, k[5:]) for t, _, _, ch in tr.ticks for k in ch if k.startswith("emit:title.")]

    # the rows: the list the panel shows when it opens (the last write before the first open), in this language
    first_open = at["open"][0] if "open" in at else at["open:enter"][0]
    writes = [(t, rows) for t, rows in lists(events, "title document.versions")]
    shown = [rows for t, rows in writes if t <= first_open]
    rows = [next(r for r in cp.load("versions") if r["id"] == vid) for vid in MENU_ROWS if
            any(r["id"] == vid for r in cp.load("versions"))]   # in the spec's order, not the table's
    want = [{"title": L[r["titleKey"]], "note": L[r["noteKey"]], "enabled": r["enabled"]} for r in rows]
    fail.check([r["titleKey"] for r in rows] == [MENU_TITLES[v] for v in MENU_ROWS],
               f"{name}: title keys {[r['titleKey'] for r in rows]}")
    fail.check(bool(shown) and shown[-1] == want, f"{name}: the panel's rows {shown[-1] if shown else None} != {want}")
    if lang_en:
        zh_rows = [{"title": zh[r["titleKey"]], "note": zh[r["noteKey"]], "enabled": r["enabled"]} for r in rows]
        fail.check([w for _, w in writes][:1] == [zh_rows] and len(shown) >= 2,
                   f"{name}: the rows were not written in zh-TW first, then again in English after the toggle")
    fail.check([x["enabled"] for x in want] == [True, True, True, True, True], f"{name}: enabled {want}")
    fail.check(L["UI_V2_MENU_WIP"] in ("製作中", "In progress"), f"{name}: UI_V2_MENU_WIP {L['UI_V2_MENU_WIP']!r}")

    # menu_on follows the opens and the closes (a chosen version closes it too)
    menu = [(t, ch["title.menu_on"]) for t, _, _, ch in tr.ticks if "title.menu_on" in ch and t > 0]
    opens = sorted(at.get("open", []) + at.get("open:enter", []))
    closes = sorted(t for k, ts in at.items() if k.startswith(("close:", "choose:")) for t in ts)
    want_menu = sorted([(t + 1, True) for t in opens] + [(t + 1, False) for t in closes])
    fail.check(menu == want_menu, f"{name}: menu_on {menu} != {want_menu}")
    want_emits = sorted([(t, "title.menu_open") for t in opens] + [(t, "title.menu_close") for k, ts in at.items()
                        if k.startswith("close:") for t in ts] + [(t, "title.version") for k, ts in at.items()
                        if k.startswith("choose:") for t in ts] + [(t, "title.lang_toggle") for t in at.get("lang", [])])
    fail.check(sorted(emits) == want_emits, f"{name}: title emits {sorted(emits)} != {want_emits}")
    for k in ("stray:entry", "stray:ch1"):
        for t in at.get(k, []):
            fail.check(not any(te == t for te, _ in emits), f"{name}: {k} at t={t} sent {[e for e in emits if e[0] == t]}")
            on = [v for tt, v in menu if tt <= t + 1]
            fail.check(on[-1:] == [True], f"{name}: {k}: the panel is not open at t={t}")

    # keyboard: 返回 and the enabled rows only (the disabled rows never take the focus)
    focus = [(t, rest.split(" ")[2][1:-len(".Focus")]) for t, kind, rest in events
             if kind == "event" and rest.startswith("title CONNECTION #") and rest.endswith(".Focus pulse")]
    off = [f"ver-list/{i}/ver-row" for i, r in enumerate(cp.load("versions")) if not r["enabled"]]
    fail.check(not any(f in off for _, f in focus), f"{name}: a disabled row took the focus: {focus}")
    if "open:enter" in at:
        t0, t1 = at["open:enter"][0], at["choose:old"][0]
        seq = [f for t, f in focus if t0 < t <= t1]
        want_seq = ["v2menu", "menu-back", "ver-list/0/ver-row", "ver-list/1/ver-row", "ver-list/2/ver-row",
                    "ver-list/3/ver-row", "ver-list/4/ver-row", "v2menu", "menu-back", "ver-list/0/ver-row",
                    "ver-list/1/ver-row", "ver-list/0/ver-row", "ver-list/1/ver-row", "ver-list/2/ver-row"]
        fail.check(seq == want_seq, f"{name}: focus from Enter on the entry to Enter on old {seq} != {want_seq}")
        back = [f for t, f in focus if any(t == c + 1 for k, ts in at.items() if k.startswith("close:") for c in ts)]
        fail.check(back == ["btn-v2"] * len([1 for k, ts in at.items() if k.startswith("close:") for _ in ts]),
                   f"{name}: the focus after a close {back} (want the v2 entry each time)")

    # the step a chosen version starts (and nothing before it)
    steps = cp.load("steps")
    choose = [(k.split(":")[1], ts[0]) for k, ts in at.items() if k.startswith("choose:")]
    if not choose:
        fail.check(False, f"{name}: no version chosen")
        return
    vid, tc = choose[0]
    ch, deb, _ = MENU_ROWS[vid]
    want_row = next(i for i, r in enumerate(steps) if r["chapter"] == ch and
                    (r["kind"] in ("d1debate", "d1sdebate") if deb else r["idx"] == 0))
    wt = world_trace(name, ticks)
    rows_set = [(t, v) for t, sig, v in wt if sig == "world.stepRow"]
    fail.check(rows_set == [(tc + 1, str(want_row))], f"{name}: world.stepRow {rows_set} != {[(tc + 1, str(want_row))]}"
               f" ({vid}: {steps[want_row]['id']})")
    dev = [v for t, sig, v in wt if sig == "world.d1Dev"]
    fail.check(dev == (["true"] if deb else []), f"{name}: world.d1Dev {dev}")
    ver = [t for t, sig, v in wt if sig == "world.verStart"]
    fail.check(ver == ([] if deb else [tc + 1]), f"{name}: world.verStart at {ver}")
    gone = [t for t, _, v, _ in tr.ticks if t > tc and "title" not in v]   # (a D01 screen shows a tick late)
    fail.check(bool(gone) and gone[0] <= tc + 3, f"{name}: the title is still shown after {vid} (hidden at {gone[:1]})")
    if not fail.items:
        print(f"{name}: rows {[x['title'] for x in want]}; menu_on {[v for _, v in menu]}; {vid} -> "
              f"{steps[want_row]['id']} ({steps[want_row]['kind']}){' d1Dev' if deb else ''}")


def check_menu(fail: cp.Failures, zh: dict, en: dict) -> None:
    check_menu_static(fail)
    for name, ticks in gen_playthrough.title_menus().items():
        check_menu_run(fail, name, ticks, zh, en)


def main() -> int:
    compile_game()
    fail = cp.Failures()
    check_static(fail)
    label = "settings"
    ticks = gen_playthrough.settings()
    events, err = cp.run("settings", ticks, None, None)
    for line in err.splitlines():
        fail.check(not line.startswith(("warning:", "error:")), f"{label}: stderr: {line}")
    tr = cp.Trace(events)
    zh, en = cp.strings("zh-TW"), cp.strings("en")

    emits = [(t, k[5:]) for t, _, _, ch in tr.ticks for k in ch if k.startswith("emit:")]
    quit_t = [t for t, k in emits if k == "title.quit"]
    fail.check(len(quit_t) == 1, f"{label}: title.quit emitted at {quit_t}")
    fail.check(bool(quit_t) and tr.ticks[-1][0] > quit_t[0] + 100,
               f"{label}: the run stopped after the quit (t={tr.ticks[-1][0]}; quit is a no-op headless)")

    # visibility: open (title), close (Esc), open (F1 on the paper), close (Backspace), open (Esc), close (scrim)
    shown, flips = False, []
    for t, _, visible, _ in tr.ticks:
        if ("settings" in visible) != shown:
            shown = not shown
            flips.append(shown)
    fail.check(flips == [True, False, True, False, True, False], f"{label}: settings visibility changes {flips}")
    opens = [k for _, k in emits if k in ("title.open_settings", "paper.settings")]
    fail.check(opens == ["title.open_settings", "paper.settings", "paper.settings"], f"{label}: opened by {opens}")
    closes = [t for t, k in emits if k == "settings.close"]
    fail.check(len(closes) == 3, f"{label}: settings.close at {closes}")
    paper_pages = {ports.get("paper.page") for _, ports, visible, _ in tr.ticks if "paper" in visible}
    fail.check(paper_pages == {1}, f"{label}: paper pages while it is shown {paper_pages}")
    fail.check(cp.main_visible(tr.ticks[-1][2]) == {"paper"}, f"{label}: main screens at the end {tr.ticks[-1][2]}")

    # language: one switch (the title's) driven from the settings screen
    lang_en = [ch["title.lang_en"] for _, _, _, ch in tr.ticks if "title.lang_en" in ch]
    fail.check(lang_en[-2:] == [True, False], f"{label}: title.lang_en changes {lang_en}")
    lang_sel = [ch["settings.lang_sel"] for _, _, _, ch in tr.ticks if "settings.lang_sel" in ch]
    fail.check(lang_sel == [0, 1, 0], f"{label}: settings.lang_sel changes {lang_sel}")
    cur = [ch["settings.current"] for _, _, _, ch in tr.ticks if "settings.current" in ch]
    want = [s["UI_SET_RES_CURRENT"].replace("{w}", "0").replace("{h}", "0") for s in (zh, en, zh)]
    fail.check(cur == want, f"{label}: settings.current {cur} != {want}")

    # 大字譯名
    sub = [ch["settings.sub_on"] for _, _, _, ch in tr.ticks if "settings.sub_on" in ch]
    fail.check(sub == [True, False, True], f"{label}: settings.sub_on changes {sub}")
    toggles = [t for t, k in emits if k == "settings.toggle_sub"]
    fail.check(len(toggles) == 2, f"{label}: toggle_sub at {toggles} (the click on 開 while on must send nothing)")

    # res_options: only auto when display.native* are 0 (headless)
    writes = lists(events, "settings document.res_options")
    labels = [[r["label"] for r in rows] for _, rows in writes]
    fail.check(len(writes) >= 3, f"{label}: res_options written {len(writes)} time(s)")
    fail.check(all(len(rows) == 1 and rows[0]["sel"] is True for _, rows in writes),
               f"{label}: res_options must be the selected auto option only: {writes}")
    want_l = [[zh["UI_SET_RES_AUTO"]], [en["UI_SET_RES_AUTO"]], [zh["UI_SET_RES_AUTO"]]]
    dedup = [l for i, l in enumerate(labels) if i == 0 or l != labels[i - 1]]
    fail.check(dedup == want_l, f"{label}: res_options labels {dedup} != {want_l}")

    check_display(fail, zh)
    check_menu(fail, zh, en)

    if not fail.items:
        print(f"{label}: quit emitted (no-op headless); opened by {', '.join(opens)}; closed by Esc, Backspace, "
              f"the dimmed screen; lang_sel {lang_sel}; sub_on {sub}; res_options {dedup}")
    for f in fail.items:
        print("FAIL " + f)
    print("ok" if not fail.items else f"{len(fail.items)} failure(s)")
    return 0 if not fail.items else 1


if __name__ == "__main__":
    sys.exit(main())
