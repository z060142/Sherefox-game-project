# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""The staged debate's drama tables and strings (docs/data-schema.md §3.4; docs/debate-drama-v2.md), checked against
the oracle. Static: no CLI run.

1. tables: data/d1sScene, d1sSceneRow, d1sSceneCond are a fresh ``drama.flow_tables()`` (column for column; the
   extra columns are recomputed: keys through tools/d1s_strings.py, the d1Stage staging encoding from literal maps
   here and against every d1Stage row with the same staging); d1sSceneFlag, d1sSceneReplace and the entry tables are
   ``drama.FLAGS`` / ``EXTRA_REPLACED`` / ``EVENT_REPLACED`` / ``load_chapter("d01s").acts.entry`` again;
2. source: source/localization/d01s/strings_d01s.csv is what ``d1s_strings.build_rows`` gives for today's game;
3. strings: every key the tables name exists in strings/zh-TW.csv and strings/en.csv and is not empty;
4. overrides: each D1S_<id> has acts_strings.csv's text, and <id> keeps its text of BASE (English: or the
   designers' current text);
5. untouched: every string of BASE keeps its key and its zh-TW (ZH_REIMPORTED: the designers' current text); its
   English is BASE's or the designers' current text
   (source/localization/, the regular files: a re-import of the designers' English, e.g. d5a9646, is allowed); a
   string added since BASE is a staged row or comes from the designers' files; every data/**/*.json of BASE keeps its
   structure (row count and columns) and every flow of BASE still exists;
6. resolution: ``staged_key`` / ``scene_text_key`` give, for every acts_strings.csv id, every UI_V2_SEG_* /
   SYS_D01_SEG_* id and every scene row (all seven scene files), a key whose zh-TW / en is the oracle's staged text
   (``lines._texts()`` order: ui -> package -> acts_strings.csv; a new line's own text and scenes_en.csv English).

BASE is the commit before the staged data (the main line it was built on); bump it when an unstaged table's
structure or a zh-TW string changes on purpose. Prints PASS / FAIL per part; exit 0 / 1. Writes no file (git output is read in memory); no temp
file is left behind (tests/tempwatch.py).

Usage (from the project root):
    uv run tests/check_d1s_data.py
"""

from __future__ import annotations

import csv
import io
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "ref" / "src"))
from tempwatch import TempWatch  # noqa: E402

import d1s_strings as SS  # noqa: E402
from sherefox_ref.v2 import drama as D  # noqa: E402
from sherefox_ref.v2 import lines as LN  # noqa: E402
from sherefox_ref.v2.data import load_chapter  # noqa: E402

BASE = "c510212"
# The staged screen (docs/flows.md §4.16, flows/d01s_debate_ui.xtflow) and the whole chapter 103 (§4.17) add rows
# appended at the end: chapter 103's steps (steps.json), the bridge scene's script rows and their cue rows; nothing
# else may change. Its five game-side strings
# (UI_V2_SEG_ENTRY_PROMPT / _ENTRY_WRONG / _NO_EVIDENCE / _RES_WIN / _RES_LOSE) are the designers' since c403928.
SCREEN_STRINGS: set = set()
# strings of BASE whose zh-TW the designers changed on purpose (design commit): accepted only as the designers'
# current text (source/localization/), zh-TW and English. UI_V2_GRADE_LABEL is shared with chapter 101's result card.
ZH_REIMPORTED = {"UI_V2_GRADE_LABEL": "eb46710"}
SCREEN_ROWS = {"data/steps.json": lambda r: r.get("chapter") == 103,
               "data/script.json": lambda r: r.get("chapter") == 103,
               "data/bgmCues.json": lambda r: r.get("scene") == "D01_search_permit"}
# chapter 103's investigation writing (docs/flows.md §4.18, docs/data-schema.md §3.5): its strings are the rows of the
# generated source/localization/d01s/strings_d01s_inv.csv (zh-TW the designers', English this repository's drafts);
# the investigation's support tables gain columns (every column of BASE keeps its values, row for row)
INV_SOURCE = ROOT / "source" / "localization" / "d01s" / "strings_d01s_inv.csv"
INV_COLUMNS = {"data/flow/d1iClaim.json", "data/flow/d1iItem.json", "data/flow/d1iSpot.json"}


def inv_strings() -> set:
    raw = INV_SOURCE.read_bytes().decode("utf-8").lstrip("\ufeff") if INV_SOURCE.exists() else ""
    return {r["ID"] for r in csv.DictReader(io.StringIO(raw, newline=""))}
DATA = ROOT / "data"
# the d1Stage encoding (docs/data-schema.md §3.2), written out independently of tools/build_data.py
FIG = {"Sherefox": "sherefox", "塞德里克": "cedric", "海德太太": "mrs_hyde", "巴斯克維爾": "baskerville", "亞瑟": "arthur",
       "艾琳": "irene", "瑪莎": "martha", "布里格斯": "briggs", "": ""}
FACE = {"鎮定": 0, "不安": 1, "被逼到角落": 2, "動怒": 3, "罪惡感": 4}
SPOT = {"spot_l": 1, "spot_c": 2, "spot_r": 3}
GRADE = {"cold": 1, "warm": 2}
ZOOM = {"zoom_l": 1, "zoom_c": 2, "zoom_r": 3}
ONESHOT = ("flash", "shake", "speed", "card")
STAGING_COLS = ("style", "slot_l", "slot_c", "slot_r", "faceCode", "focus", "spot", "grade", "flash", "shake", "speed",
                "zoom")       # no card column: no title cards since 16.14 (drama.build rejects fx card)


LOC = ROOT / "source" / "localization"


def designer_texts() -> dict:
    """key -> (zh-TW, en) of the designers' regular localization files (source/localization/, as imported), with the
    D01 speakers' name keys made as tools/build_data.py makes them."""
    import build_data as BD
    out = {k: (v["zh-TW"], v["en"]) for k, v in json.loads((LOC / "strings.json").read_text(encoding="utf-8")).items()}
    out.update({k: (v["zh-TW"], v["en"])
                for k, v in json.loads((LOC / "d01" / "strings_d01.json").read_text(encoding="utf-8")).items()})
    for name in ("ui_strings_d01.csv", "evidence_d01.csv", "script_d01.csv"):
        for r in csv.DictReader(io.StringIO((LOC / "d01" / name).read_text(encoding="utf-8-sig"))):
            out[r["ID"]] = (r["zh-TW"], r["en"])
            if name == "script_d01.csv" and r["speaker_en"]:
                slug = BD.d01_speaker_slug(r["speaker_en"])
                for key in (f"SPK_{slug}", f"SPK_D01_{slug}"):
                    out.setdefault(key, (r["speaker_zh"], r["speaker_en"]))
    return out


def table(name: str) -> list[dict]:
    return json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))


def parse_strings(text: str) -> dict:
    rows = list(csv.reader(io.StringIO(text)))
    return {r[0]: r[1] for r in rows[1:]}


def strings_now() -> dict:
    zh = parse_strings((ROOT / "strings" / "zh-TW.csv").read_text(encoding="utf-8"))
    en = parse_strings((ROOT / "strings" / "en.csv").read_text(encoding="utf-8"))
    return {k: {"zh-TW": zh.get(k), "en": en.get(k)} for k in sorted(set(zh) | set(en))}


def git(*args: str) -> bytes:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, check=True).stdout


def encode(x) -> dict:
    """The d1Stage columns of a drama.py scene row (independent of build_data.stage_codes)."""
    figs = {"left": FIG[x.left], "center": FIG[x.center], "right": FIG[x.right]}
    who_fig = FIG.get(x.speaker, "")
    focus = 0
    if who_fig:
        focus = {figs["left"]: 1, figs["center"]: 2, figs["right"]: 3}.get(who_fig, 0)
    out = {"style": int(x.speaker == "旁白"), "slot_l": figs["left"], "slot_c": figs["center"],
           "slot_r": figs["right"], "faceCode": FACE[x.face], "focus": focus,
           "spot": 0, "grade": 0, "flash": 0, "shake": 0, "speed": 0, "zoom": 0}
    for w in x.light.split():
        if w in SPOT:
            out["spot"] = SPOT[w]
        else:
            out["grade"] = GRADE[w]
    for w in x.fx.split():
        if w in ZOOM:
            out["zoom"] = ZOOM[w]
        else:
            assert w in ONESHOT and w != "card", w
            out[w] = 1
    return out


def check_tables(dr, over, bad: list) -> None:
    ft = D.flow_tables(dr)
    sc, rows, cond = table("d1sScene"), table("d1sSceneRow"), table("d1sSceneCond")
    if [{k: r[k] for k in f} for r, f in zip(sc, ft["scene"])] != ft["scene"] or len(sc) != len(ft["scene"]):
        bad.append("d1sScene differs from flow_tables()['scene']")
    if [{k: r[k] for k in f} for r, f in zip(rows, ft["row"])] != ft["row"] or len(rows) != len(ft["row"]):
        bad.append("d1sSceneRow differs from flow_tables()['row']")
    if cond != ft["cond"]:
        bad.append("d1sSceneCond differs from flow_tables()['cond']")
    for r in sc:
        if r["nextKey"] != SS.staged_key(r["next_line"], over):
            bad.append(f"d1sScene {r['scene']}: nextKey {r['nextKey']!r}")
    by_no = {r.no: r for r in dr.index}
    d1stage = {}
    for s in table("d1Stage"):
        d1stage.setdefault(s["id"], s)
    stage_raw = {}   # the scene files the showcase reads: id -> raw staging, to compare encodings
    for p in sorted((ROOT / "source" / "staging" / "d1_scenes").glob("*.csv")):
        for r in csv.DictReader(io.StringIO(p.read_text(encoding="utf-8-sig"))):
            stage_raw[f"{r['scene']}:{r['line']}"] = (r["speaker"], r["left"], r["center"], r["right"],
                                                      r["cedric_face"], r["light"], r["fx"])
    compared = 0
    for r in rows:
        ir = by_no[r["scene"]]
        x = next(y for y in dr.rows[ir.scene] if y.line == r["line"])     # numbers may start above 1
        want = {"sceneName": ir.scene, "text": SS.scene_text_key(ir.scene, x.line, over),
                "swapText": "|".join(SS.staged_key(k, over) for k in r["swap_key"].split("|")) if r["swap_key"] else ""}
        want.update(encode(x))
        if "card" in r or "cardNo" in r:
            bad.append(f"d1sSceneRow {x.ident}: a title-card column (none since 16.14)")
        for k, v in want.items():
            if r[k] != v:
                bad.append(f"d1sSceneRow {x.ident}.{k}: {r[k]!r} (want {v!r})")
        raw = (x.speaker, x.left, x.center, x.right, x.face, x.light, x.fx)
        s = d1stage.get(x.ident)
        if s is not None and stage_raw.get(x.ident) == raw:
            compared += 1
            for k in STAGING_COLS:
                if r[k] != s["face" if k == "faceCode" else k]:
                    bad.append(f"d1sSceneRow {x.ident}.{k}: {r[k]!r}, d1Stage has {s['face' if k == 'faceCode' else k]!r}")
    if compared < 50:
        bad.append(f"only {compared} scene rows compared with d1Stage rows of the same staging")
    # flags, replaced lines, the entry
    flags = table("d1sSceneFlag")
    if [(f["idx"], f["flag"], f["lines"], f["scenes"]) for f in flags] != \
            [(i, f.name, "|".join(f.lines), "|".join(f.scenes)) for i, f in enumerate(D.FLAGS)]:
        bad.append("d1sSceneFlag differs from drama.FLAGS")
    for f in flags:
        if f["sceneNos"] != "|".join(str(dr.by_name[s].no) for s in f["scenes"].split("|") if s):
            bad.append(f"d1sSceneFlag {f['flag']}: sceneNos")
        reads = {str(c["cond"]) for c in cond if (c["code"] == D.T_FLAG and c["arg"] == f["idx"])
                 or (c["code"] == D.T_FLAG_SET_THIS_ROUND and c["arg"] in (f["idx"], -1))}
        if set(filter(None, f["readConds"].split("|"))) != reads:
            bad.append(f"d1sSceneFlag {f['flag']}: readConds {f['readConds']!r} (want {sorted(reads)})")
        names = {r.scene for r in dr.index if str(ft_cond_of(ft, r.no)) in reads}
        if set(filter(None, f["readScenes"].split("|"))) != names:
            bad.append(f"d1sSceneFlag {f['flag']}: readScenes {f['readScenes']!r}")
    rep = table("d1sSceneReplace")
    want = [(dr.by_name[s].no, s, 0, k) for s, ks in D.EXTRA_REPLACED.items() for k in ks]
    want += [(-1, "", D.EVENT_CODE[e], k) for e, ks in D.EVENT_REPLACED.items() for k in ks]
    if [(r["scene"], r["sceneName"], r["event"], r["key"]) for r in rep] != want or \
            any(r["text"] != SS.staged_key(r["key"], over) for r in rep):
        bad.append("d1sSceneReplace differs from drama.EXTRA_REPLACED / EVENT_REPLACED")
    acts = load_chapter("d01s").acts
    e = acts.entry
    if table("d1sSceneEntry") != [{"failAt": e.fail_at, "limitWon": acts.limits[0], "limitLost": e.first_limit_on_fail,
                                   "reasons": len(e.reasons), "cards": len(e.cards)}]:
        bad.append("d1sSceneEntry differs from acts.entry")
    if table("d1sSceneEntryReason") != [{"idx": i, "reason": rid, "answer": a,
                                         "answerKey": SS.staged_key(LN.entry_card_key(a), over)}
                                        for i, (rid, a) in enumerate(e.reasons)]:
        bad.append("d1sSceneEntryReason differs from acts.entry.reasons")
    if table("d1sSceneEntryCard") != [{"idx": i, "id": c, "key": SS.staged_key(LN.entry_card_key(c), over)}
                                      for i, c in enumerate(e.cards)]:
        bad.append("d1sSceneEntryCard differs from acts.entry.cards")


def ft_cond_of(ft, no: int) -> int:
    return ft["scene"][no]["cond"]


def referenced_keys() -> dict:
    """Every string key the tables name -> where."""
    out: dict = {}

    def add(k: str, where: str) -> None:
        if k:
            out.setdefault(k, where)
    for r in table("d1sScene"):
        add(r["next_line"], "d1sScene.next_line")
        add(r["nextKey"], "d1sScene.nextKey")
    for r in table("d1sSceneRow"):
        for col in ("who", "key", "text"):
            add(r[col], f"d1sSceneRow {r['ident']}.{col}")
        for col in ("swap_key", "swapText"):
            for k in r[col].split("|"):
                add(k, f"d1sSceneRow {r['ident']}.{col}")
    for r in table("d1sSceneFlag"):
        for k in r["lines"].split("|"):
            add(k, f"d1sSceneFlag {r['flag']}.lines")
    for r in table("d1sSceneReplace"):
        add(r["key"], "d1sSceneReplace.key")
        add(r["text"], "d1sSceneReplace.text")
    for r in table("d1sSceneEntryReason"):
        add(r["answerKey"], "d1sSceneEntryReason.answerKey")
    for r in table("d1sSceneEntryCard"):
        add(r["key"], "d1sSceneEntryCard.key")
    return out


def oracle_texts(dr) -> dict:
    """The oracle's staged (zh-TW, en) of every string id (lines._texts order: ui -> package -> acts_strings.csv)."""
    out = dict(dr.ui)
    out.update(D.package_strings())
    out.update(dr.strings)
    zh = LN._texts()
    for k, v in out.items():
        assert zh.get(k) == v[0], k
    return out


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parts: list[tuple[str, list]] = []
    with TempWatch() as tw:
        dr = D.load()
        game = strings_now()
        src = SS.read_rows()
        staged_ids = {r["ID"] for r in src}
        over = frozenset(r["ID"][len(SS.OVERRIDE_PREFIX):] for r in src if r["source"] == "override")
        if over != SS.overrides():
            parts.append(("overrides()", ["d1s_strings.overrides() differs from the source file"]))

        bad: list = []
        check_tables(dr, over, bad)
        parts.append(("tables = flow_tables() / loader", bad))

        bad = []
        pre = {k: v for k, v in game.items() if k not in staged_ids}
        rows, _ = SS.build_rows(pre)
        if SS.rows_text(rows).encode("utf-8") != SS.SOURCE.read_bytes():
            bad.append(f"{SS.SOURCE.relative_to(ROOT).as_posix()} is not build_rows() of today's game (stale)")
        for r in src:
            g = game.get(r["ID"])
            if g is None or (g["zh-TW"], g["en"]) != (r["zh-TW"], r["en"]):
                bad.append(f"{r['ID']}: strings/*.csv {g} != the source row")
        parts.append(("source/localization/d01s = build_rows()", bad))

        bad = []
        for k, where in referenced_keys().items():
            g = game.get(k)
            if g is None or not g["zh-TW"] or not g["en"]:
                bad.append(f"{where}: {k} missing or empty ({g})")
        parts.append(("referenced keys exist in both languages", bad))

        bad = []
        base = {}
        bzh = parse_strings(git("show", f"{BASE}:strings/zh-TW.csv").decode("utf-8"))
        ben = parse_strings(git("show", f"{BASE}:strings/en.csv").decode("utf-8"))
        for k in set(bzh) | set(ben):
            base[k] = {"zh-TW": bzh.get(k), "en": ben.get(k)}
        design = designer_texts()

        def pre_ok(k: str) -> bool:
            """A string of BASE now: same key and zh-TW; English as in BASE or the designers' current text."""
            g = game.get(k)
            if g is not None and k in ZH_REIMPORTED:
                return k in design and design[k] == (g["zh-TW"], g["en"])
            return g is not None and g["zh-TW"] == base[k]["zh-TW"] and (
                g["en"] == base[k]["en"] or (k in design and design[k] == (g["zh-TW"], g["en"])))
        for sid in sorted(over):
            zh, en = dr.strings[sid]
            if game.get(SS.OVERRIDE_PREFIX + sid) != {"zh-TW": zh, "en": en}:
                bad.append(f"{SS.OVERRIDE_PREFIX}{sid} is not acts_strings.csv's text")
            if sid not in base or not pre_ok(sid):
                bad.append(f"{sid}: the original changed (or was not in {BASE})")
            if (game[sid]["zh-TW"], game[sid]["en"]) == (zh, en):
                bad.append(f"{sid}: an override, but the game's text equals acts_strings.csv")
        for sid, (zh, en) in dr.strings.items():
            if sid not in over and game.get(sid) != {"zh-TW": zh, "en": en}:
                bad.append(f"{sid}: no override, but the game's text is not acts_strings.csv's")
        parts.append(("staged overrides", bad))

        bad = []
        en_changed = 0
        for k, v in base.items():
            if not pre_ok(k):
                bad.append(f"string {k} changed since {BASE}: {v} -> {game.get(k)} (designers: {design.get(k)})")
            elif game[k]["en"] != v["en"]:
                en_changed += 1
        added = set(game) - set(base)
        stray = sorted(k for k in added - staged_ids - SCREEN_STRINGS - inv_strings()
                       if k not in design or design[k] != (game[k]["zh-TW"], game[k]["en"]))
        if stray or not staged_ids <= added:
            bad.append(f"strings added since {BASE} that are neither staged rows nor the designers': {stray[:10]}")
        listed = git("ls-tree", "-r", "--name-only", BASE, "--", "data", "flows").decode("utf-8").split()
        for rel in listed:
            p = ROOT / rel
            if not p.exists():
                bad.append(f"{rel} is gone since {BASE}")
            elif rel.endswith(".json"):
                old, new = json.loads(git("show", f"{BASE}:{rel}")), json.loads(p.read_bytes())
                if rel in SCREEN_ROWS and isinstance(new, list) and len(new) > len(old):
                    extra = new[len(old):]
                    if not all(SCREEN_ROWS[rel](r) for r in extra):
                        bad.append(f"{rel}: rows added since {BASE} that are not the staged screen's")
                    new = new[:len(old)]
                if rel in INV_COLUMNS and isinstance(new, list) and len(new) == len(old):
                    if any({c: n.get(c) for c in o} != o for o, n in zip(old, new)):
                        bad.append(f"{rel}: a column of {BASE} changed (chapter 103 only adds columns)")
                    new = [{c: n[c] for c in o if c in n} for o, n in zip(old, new)]
                shape = (lambda rows: (len(rows), [list(r) for r in rows]) if isinstance(rows, list) else type(rows).__name__)
                if shape(old) != shape(new):
                    bad.append(f"{rel}: row count or columns differ from {BASE}")
        parts.append((f"strings (zh-TW; English = BASE or the designers', {en_changed} re-imported), tables' structure "
                      f"and flows as of {BASE}", bad))

        bad = []
        orc = oracle_texts(dr)
        ids = list(dr.strings) + [k for k in dr.ui if k.startswith(SS.UI_PREFIXES)]
        for sid in ids:
            k = SS.staged_key(sid, over)
            want = {"zh-TW": orc[sid][0], "en": orc[sid][1]}
            if game.get(k) != want:
                bad.append(f"staged_key({sid}) = {k}: {game.get(k)} (the oracle: {want})")
        n = 0
        for sc, srows in dr.rows.items():
            for x in srows:
                n += 1
                k = SS.scene_text_key(sc, x.line, over)
                if x.existing_id:
                    want = {"zh-TW": orc[x.existing_id][0], "en": orc[x.existing_id][1]}
                else:
                    want = {"zh-TW": x.text, "en": x.en or x.text}
                if game.get(k) != want:
                    bad.append(f"scene_text_key({x.ident}) = {k}: {game.get(k)} (the oracle: {want})")
                for c, tid in x.swaps:
                    k2 = SS.staged_key(tid, over)
                    if game.get(k2) != {"zh-TW": orc[tid][0], "en": orc[tid][1]}:
                        bad.append(f"swap {x.ident} {c}: {k2} is not the oracle's {tid}")
        if n < 250:
            bad.append(f"only {n} scene rows resolved")
        parts.append((f"staged_key / scene_text_key = the oracle ({len(ids)} ids, {n} scene rows)", bad))
    if tw.leaks:
        parts.append(("no temp left", [f"left behind: {', '.join(tw.leaks)}"]))
    fails = 0
    for name, b in parts:
        print(("FAIL " if b else "PASS ") + name)
        for line in b[:20]:
            print("  " + line)
        if len(b) > 20:
            print(f"  ... {len(b) - 20} more")
        fails += bool(b)
    print("FAILED" if fails else "OK", f"{len(parts) - fails}/{len(parts)}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
