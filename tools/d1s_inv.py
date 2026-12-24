"""Chapter 103's investigation writing (docs/flows.md §4.18, docs/data-schema.md §3.5): Sherefox's thoughts after a
clue, the private views reworded as her guesses, and the seven talks in AVG presentation.

Source: byte copies of the design repo's tables in source/staging/d1s_inv/ (README there names the design commit):
investigation_reactions.csv, investigation_views.csv, talk_scenes.csv, talk_index.csv. The design gives zh-TW only;
the English is this repository's drafts (source/localization/d01s/inv_en_drafts.csv, written here as drafts and
reviewed by the design team on 2026-12-24: note REVIEWED). ``build(game, people)`` turns them into

* the string rows of source/localization/d01s/strings_d01s_inv.csv (generated; tools/build_data.py writes it and
  merges it; never edit it by hand),
* the tables d1sInvThought, d1sInvView, d1sTalk (data/),
* the talks' script rows (sceneKey D01_<scene>, chapter 103; the dialogue flow plays them on the vn).

Keys: a thought ``INV_D01S_<target>_<when>`` (target E01..E12 / P1, or HSnn for a row whose target is a hotspot
only; when FOUND, A01 / A02 / A04, PN3 / PN4, OBS01), a private view ``INV_D01S_VIEW_<claim>``, a talk row
``TLK_D01S_<scene>_<line>`` (its existing_id when the row has one), a talk's repeat line ``TLK_D01S_<scene>_REPEAT``.
"""

from __future__ import annotations

import csv
import io
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "source" / "staging" / "d1s_inv"
DRAFTS = ROOT / "source" / "localization" / "d01s" / "inv_en_drafts.csv"
SOURCE = ROOT / "source" / "localization" / "d01s" / "strings_d01s_inv.csv"
SPOTS_FILE = ROOT / "data" / "d01" / "d1Hotspot.json"
CHAPTER = 103
COLUMNS = ["ID", "zh-TW", "en", "source", "note"]
FILES = {
    "reactions": ("investigation_reactions.csv", ["target", "hotspot", "when", "original", "arthur", "sherefox"]),
    "views": ("investigation_views.csv", ["evidence", "claim", "text_id", "current_label", "after_reaction",
                                         "fits_now", "gap", "new_view_text"]),
    "scenes": ("talk_scenes.csv", ["scene", "condition", "line", "speaker", "zh-TW", "existing_id", "left", "center",
                                  "right", "cedric_face", "light", "fx", "line_condition"]),
    "index": ("talk_index.csv", ["scene", "hotspot", "location", "with", "gives", "cedric_hint", "new_fact",
                                 "repeat_line"]),
}
NARRATOR = "旁白"
FIRST_VISIT = "第一次調查這個點時"
# a talk's location -> the vn background (the d1inv places' paintings, bg_d01_*.jpg)
LOCATION_BG = {"靈堂": "d01_parlour", "書房門口": "d01_study", "地下室・廚房": "d01_basement", "門廳": "d01_hall"}
# Cedric's face on the vn (the d1debate stage's faces: char_cedric_<face>.png)
CEDRIC_FACE = {"": "cedric_composed", "鎮定": "cedric_composed", "不安": "cedric_uneasy"}
WHEN_FOUND = "發現時"


class InvDataError(ValueError):
    """The design tables cannot be turned into chapter 103's investigation data."""


def read(name: str) -> list[dict]:
    fname, cols = FILES[name]
    raw = (SRC / fname).read_bytes().decode("utf-8").lstrip("\ufeff")
    rd = csv.DictReader(io.StringIO(raw, newline=""))
    if rd.fieldnames != cols:
        raise InvDataError(f"{fname}: header {rd.fieldnames} != {cols}")
    return list(rd)


def spot_id(hs: str) -> str:
    """HS_D01_08 -> HS08 (data/d01/d1Hotspot.json ids)."""
    m = re.fullmatch(r"HS_D01_(\d\d)", hs)
    if not m:
        raise InvDataError(f"unknown hotspot {hs!r}")
    return "HS" + m.group(1)


def parse_when(when: str) -> tuple[str, str, str]:
    """(kind, the item it waits for, the key's suffix): found / appr Axx / note PNx or OBS01."""
    if when == WHEN_FOUND:
        return "found", "", "FOUND"
    if m := re.fullmatch(r"鑑定 (A\d\d) 之後", when):
        return "appr", m.group(1), m.group(1)
    if m := re.fullmatch(r"有筆記 (PN\d) 時", when):
        return "note", m.group(1), m.group(1)
    if m := re.fullmatch(r"有觀察 OBS_D01_(\d\d) 時", when):
        return "note", "OBS" + m.group(1), "OBS" + m.group(1)
    raise InvDataError(f"investigation_reactions.csv: unknown when {when!r}")


def thought_rows() -> list[dict]:
    """d1sInvThought, the reactions file's order: id (key without INV_D01S_), ev ('' for a hotspot-only row), spot,
    when (found / appr / note), need (the appraisal or note it waits for), text (string key)."""
    out = []
    for r in read("reactions"):
        ev = r["target"] if re.fullmatch(r"E\d\d|P1", r["target"]) else ""
        spot = spot_id(r["hotspot"])
        kind, need, suffix = parse_when(r["when"])
        if not ev and kind != "found":
            raise InvDataError(f"investigation_reactions.csv: a hotspot-only row ({r['hotspot']}) waits for {need}")
        tid = f"{ev or spot}_{suffix}"
        out.append({"id": tid, "ev": ev, "spot": spot, "when": kind, "need": need, "text": f"INV_D01S_{tid}",
                    "_zh": r["sherefox"], "_original": r["original"], "_arthur": r["arthur"],
                    "_hs": r["hotspot"]})
    ids = [t["id"] for t in out]
    if len(ids) != len(set(ids)):
        raise InvDataError("investigation_reactions.csv: two rows for the same target and moment")
    return out


def view_rows() -> list[dict]:
    out = []
    for r in read("views"):
        if r["text_id"] != f"CLM_D01_{r['claim']}":
            raise InvDataError(f"investigation_views.csv: {r['claim']}: text_id {r['text_id']}")
        out.append({"claim": r["claim"], "evidence": r["evidence"], "label": f"INV_D01S_VIEW_{r['claim']}",
                    "after": r["after_reaction"], "_zh": r["new_view_text"], "_current": r["current_label"]})
    return out


def parse_gives(gives: str) -> tuple[list[str], list[str], bool]:
    """(evidence, notes, the second half of a pair note): E05、E06 / PN1 / PN3 後半、OBS_D01_01 / 案件筆記（…）."""
    ev, notes, pair = [], [], False
    for tok in gives.split("、"):
        tok = tok.strip()
        if re.fullmatch(r"E\d\d", tok):
            ev.append(tok)
        elif m := re.fullmatch(r"(PN\d)( 後半)?", tok):
            notes.append(m.group(1))
            pair = pair or bool(m.group(2))
        elif m := re.fullmatch(r"OBS_D01_(\d\d)", tok):
            notes.append("OBS" + m.group(1))
        elif not tok.startswith("案件筆記"):
            raise InvDataError(f"talk_index.csv: cannot read gives {gives!r}")
    return ev, notes, pair


def talk_rows(people: dict, chars: set) -> tuple[list[dict], list[dict]]:
    """(d1sTalk rows, the talks' script rows). `people`: a scene file's name -> (speaker key, stage figure)
    (tools/build_data.py STAGE_PEOPLE); `chars`: the vn's figure ids."""
    spots = {s["id"]: s for s in json.loads(SPOTS_FILE.read_text(encoding="utf-8"))}
    index, script = [], []
    lines = read("scenes")
    for r in read("index"):
        sc, spot = r["scene"], spot_id(r["hotspot"])
        if spot not in spots:
            raise InvDataError(f"talk_index.csv: {sc}: no hotspot {spot}")
        if r["location"] not in LOCATION_BG:
            raise InvDataError(f"talk_index.csv: {sc}: unknown location {r['location']!r}")
        if r["with"] not in people:
            raise InvDataError(f"talk_index.csv: {sc}: unknown person {r['with']!r}")
        # what the talk gives is what the hotspot gave (d1Hotspot.json): the grant stays the hotspot's
        ev, notes, pair = parse_gives(r["gives"])
        s = spots[spot]
        have_ev = [x for x in s["ev"].split(",") if x]
        have_notes = [x for x in (s["note"],) if x] + ([s["pairNote"]] if s["pairNote"] else [])
        if ev != have_ev or sorted(notes) != sorted(have_notes) or pair != bool(s["pairNote"]):
            raise InvDataError(f"talk_index.csv: {sc} gives {r['gives']!r}, the hotspot {spot} gives "
                               f"{have_ev + have_notes}")
        rows = [x for x in lines if x["scene"] == sc]
        if not rows:
            raise InvDataError(f"talk_scenes.csv: no rows for {sc}")
        index.append({"scene": sc, "spot": spot, "sceneKey": f"D01_{sc}", "bg": LOCATION_BG[r["location"]],
                      "who": people[r["with"]][0], "rep": f"TLK_D01S_{sc}_REPEAT", "gives": r["gives"],
                      "_zh": r["repeat_line"]})
        for i, x in enumerate(rows, start=1):
            if int(x["line"]) != i:
                raise InvDataError(f"talk_scenes.csv: {sc} line {x['line']} out of order")
            if x["condition"] not in ((FIRST_VISIT,) if i == 1 else ("",)):
                raise InvDataError(f"talk_scenes.csv: {sc} {i}: condition {x['condition']!r}")
            if x["line_condition"]:
                raise InvDataError(f"talk_scenes.csv: {sc} {i}: a line condition is not supported")
            slots = []
            for name in (x["left"], x["center"], x["right"]):
                if name and name not in people:
                    raise InvDataError(f"talk_scenes.csv: {sc} {i}: unknown person {name!r}")
                fig = people[name][1] if name else ""
                if fig == "cedric":
                    if x["cedric_face"] not in CEDRIC_FACE:
                        raise InvDataError(f"talk_scenes.csv: {sc} {i}: Cedric's face {x['cedric_face']!r}")
                    fig = CEDRIC_FACE[x["cedric_face"]]
                if fig and fig not in chars:
                    raise InvDataError(f"talk_scenes.csv: {sc} {i}: no vn figure {fig!r}")
                slots.append(fig)
            if x["right"] != r["with"]:
                raise InvDataError(f"talk_scenes.csv: {sc} {i}: the person talked to ({r['with']}) is not on the right")
            narr = x["speaker"] == NARRATOR
            if not narr and x["speaker"] not in people:
                raise InvDataError(f"talk_scenes.csv: {sc} {i}: unknown speaker {x['speaker']!r}")
            spk_key, spk_fig = ("", "") if narr else people[x["speaker"]]
            if spk_fig == "cedric":
                spk_fig = CEDRIC_FACE[x["cedric_face"]]
            if not narr and spk_fig not in slots:
                raise InvDataError(f"talk_scenes.csv: {sc} {i}: the speaker {x['speaker']} is not on the stage")
            key = x["existing_id"] or f"TLK_D01S_{sc}_{i}"
            script.append({
                "id": f"TLK_D01S_{sc}_{i}", "chapter": CHAPTER, "scene": sc, "sceneKey": f"D01_{sc}", "seq": i,
                "kind": "line", "speaker": spk_key, "text": key, "branch": "", "round": 0, "act": "", "node": "",
                "evidence": "", "appraisal": False, "banner": "", "inactive": False, "playable": True, "cue": "",
                "bg": LOCATION_BG[r["location"]], "slot_l": slots[0], "slot_c": slots[1], "slot_r": slots[2],
                # narration: no name plate (focus 0) in the narration style the story scenes use (style 1)
                "focus": 0 if narr else slots.index(spk_fig) + 1, "style": 1 if narr else 0,
                "_zh": x["zh-TW"], "_new": not x["existing_id"], "_light": x["light"], "_fx": x["fx"]})
    if {x["scene"] for x in lines} != {t["scene"] for t in index}:
        raise InvDataError("talk_scenes.csv and talk_index.csv name different scenes")
    return index, script


def drafts() -> dict[str, str]:
    raw = DRAFTS.read_bytes().decode("utf-8").lstrip("\ufeff")
    rd = csv.DictReader(io.StringIO(raw, newline=""))
    if rd.fieldnames != ["ID", "en", "note"]:
        raise InvDataError(f"{DRAFTS.name}: header {rd.fieldnames}")
    out = {}
    for r in rd:
        if r["ID"] in out:
            raise InvDataError(f"{DRAFTS.name}: {r['ID']} twice")
        out[r["ID"]] = r["en"]
    return out


def build(game: dict, people: dict, chars: set) -> tuple[dict, list[dict], str, list[str]]:
    """(tables d1sInvThought / d1sInvView / d1sTalk, the talks' script rows, the text of strings_d01s_inv.csv,
    warnings). `game`: every other game string (key -> {"zh-TW", "en"}); the new rows are added to it."""
    zh_of = {k: v["zh-TW"] for k, v in game.items()}
    th = thought_rows()
    for t in th:   # the thought follows the hotspot's own description and Arthur's line: they must be the game's
        n = t["_hs"][-2:]
        if zh_of.get(f"HS_D01_{n}_DESC") != t["_original"] or zh_of.get(f"HS_D01_{n}_ART") != t["_arthur"]:
            raise InvDataError(f"investigation_reactions.csv: {t['id']}: original / arthur differ from "
                               f"HS_D01_{n}_DESC / _ART")
    vw = view_rows()
    for v in vw:
        if zh_of.get(f"CLM_D01_{v['claim']}") != v["_current"]:
            raise InvDataError(f"investigation_views.csv: {v['claim']}: current_label differs from CLM_D01_{v['claim']}")
    talks, script = talk_rows(people, chars)
    en = drafts()
    rows: list[dict] = []
    keys: set = set()

    def add(key: str, zh: str, source: str) -> None:
        if key in keys or key in game:
            raise InvDataError(f"{key} clashes with a key that exists")
        if key not in en:
            raise InvDataError(f"{DRAFTS.name}: no English draft for {key}")
        keys.add(key)
        rows.append({"ID": key, "zh-TW": zh, "en": en[key], "source": source, "note": "English: draft"})

    for t in th:
        add(t["text"], t["_zh"], "thought")
    for v in vw:
        add(v["label"], v["_zh"], "view")
    for t in talks:
        for x in [s for s in script if s["scene"] == t["scene"] and s["_new"]]:
            add(x["text"], x["_zh"], "talk")
        add(t["rep"], t["_zh"], "repeat")
    extra = sorted(set(en) - keys)
    if extra:
        raise InvDataError(f"{DRAFTS.name}: drafts for keys that do not exist: {', '.join(extra)}")
    for r in rows:
        game[r["ID"]] = {"zh-TW": r["zh-TW"], "en": r["en"]}
    warns = [f"{x['id']}: light {x['_light'] or '-'} / fx {x['_fx'] or '-'} not shown (the vn has neither)"
             for x in script if x["_light"] or x["_fx"]]

    def clean(rs: list[dict]) -> list[dict]:
        return [{k: v for k, v in r.items() if not k.startswith("_")} for r in rs]
    tables = {"d1sInvThought": clean(th), "d1sInvView": clean(vw), "d1sTalk": clean(talks)}
    return tables, clean(script), rows_text(rows), warns


def rows_text(rows: list[dict]) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=COLUMNS, lineterminator="\n")
    w.writeheader()
    for r in rows:
        w.writerow(r)
    return "\ufeff" + buf.getvalue()
