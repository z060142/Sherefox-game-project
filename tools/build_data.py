# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Build the Sherefox data tables and string tables for Ch.1-3.

Usage (from the project root):
    uv run tools/build_data.py                      build data/*.json and strings/*.csv, then validate
    uv run tools/build_data.py --check              build in memory and validate only (writes nothing)
    uv run tools/build_data.py --import-localization <dir>
                                                    copy a new localization package into source/localization/ first
    uv run tools/build_data.py --import-staging <dir>
                                                    copy the design repo's staging/ cue tables into source/staging/ first

Inputs (all inside the project):
    source/localization/   localization package (strings.json, *.csv)
    source/tags/tags_ch01-03.csv   per-card / per-node tag values (category, value, slug, grazing, hidden, police)
    source/staging/staging_ch01-03.csv   per-line VN staging (bg, standees, focus, style); merged into the script table
    source/staging/bgm_cues_ch01-03.csv   the design's per-scene BGM cues (design repo staging/); -> data/bgmCues.json
    docs/design/*.md       design snapshots (01-systems, 02-numbers, 10-cases)
    docs/rulings.md        design rulings not yet in the snapshots (applied as constants below, cited by id)

Everything is deterministic: fixed row order, LF line endings, UTF-8 without BOM.
Standard library only. Exit code 1 when validation finds an error; count mismatches are warnings.
The table and column meanings are documented in docs/data-schema.md.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import shutil
import sys
from pathlib import Path

import gen_flows  # the delivered BGM tracks (MUSIC) and the fade lengths (FADE_SECONDS); no data is read on import

ROOT = Path(__file__).resolve().parent.parent
LOC = ROOT / "source" / "localization"
TAG_FILE = ROOT / "source" / "tags" / "tags_ch01-03.csv"
STAGING_FILE = ROOT / "source" / "staging" / "staging_ch01-03.csv"
# The design repo's per-scene BGM cue table (its staging/ folder; --import-staging copies it here)
CUE_FILE = ROOT / "source" / "staging" / "bgm_cues_ch01-03.csv"
STAGING_IMPORT = ("bgm_cues_ch01-03.csv", "bgm_cues_d01.csv")
DESIGN = ROOT / "docs" / "design"
DATA_OUT = ROOT / "data"
STRINGS_OUT = ROOT / "strings"

CHAPTERS = (1, 2, 3)
LANGS = ("zh-TW", "en")

# ---------------------------------------------------------------- fixed vocabularies

# Tag categories: design wording -> machine id (01-systems 2.4 / 2.8, glossary "Tag").
TAG_CATEGORIES = {"時間": "time", "地點": "place", "人物": "person", "物理": "phys", "物理特性": "phys", "醜聞": "scandal"}
CATEGORY_IDS = ("time", "place", "person", "phys", "scandal")

GRADES = {"一般": "common", "關鍵": "key", "劇情": "story", "黃金": "golden", "替代": "substitute"}
APPRAISAL = {"無": "none", "醫療": "medical", "機械": "mechanical", "雙重": "dual"}
APPRAISAL_COST = {"none": 0, "medical": 1, "mechanical": 1, "dual": 2}  # 01-systems 1.5
# Tag file `hidden` column (10-cases 標籤值 需鑑定 column, ruling D8) -> the card appraisals that reveal the tag.
HIDDEN_KINDS = {"no": (), "medical": ("medical", "dual"), "mech": ("mechanical", "dual"),
                "mechanical": ("mechanical", "dual")}
TAG_COLUMNS = ["owner", "category", "value", "slug", "grazing", "hidden", "police", "note"]

# Opponent actions (glossary): design wording -> machine id.
ACTIONS = {"主張": "assert", "猛攻": "rush", "補強": "reinforce", "設陷": "trap"}

# English labels used in the localization notes of the debate line library (S90) -> machine id.
LIBRARY_LABELS = {
    "Assert": "assert", "Onslaught": "rush", "Reinforce": "reinforce", "Set a Trap": "trap",
    "Scorched Earth": "scorched", "Solid Chain": "solid", "Sophistry": "sophistry", "Rebut": "rebut",
    "Observe": "observe", "Clash": "clash", "Cut-In": "cutin", "Standoff": "standoff",
    "Unstoppable 1": "unstoppable1", "Unstoppable 2": "unstoppable2", "Unstoppable 3": "unstoppable3",
    "Unstoppable": "unstoppable", "Breached": "breached", "Cornered": "cornered",
    "banner line for 論破 (Break)": "bannerBreak", "banner line for 動搖 (Shaken)": "bannerShaken",
    "banner line for 破竹 (Unstoppable)": "bannerUnstoppable",
    "Unstoppable (preview)": "unstoppablePreview", "Cornered, Breached": "corneredBreached",
}

# Leading-parenthesis tokens in debate / warm-up lines of the script -> act cue.
ACT_TOKENS = {
    "預兆": "tell", "預兆・動搖": "tell", "主張": "assert", "猛攻": "rush", "補強": "reinforce", "設陷": "trap",
    "反駁": "rebut", "反駁論破": "rebutBreak", "實證連鎖": "solid", "實證連鎖論破": "solidBreak",
    "詭辯": "sophistry", "觀察": "observe", "截斷": "cutin", "動搖": "shaken", "提示": "hint",
    "誤判": "misjudge", "鑑定後": "appraised", "尾聲・玉石俱焚": "tail", "出示": "present",
}

# Scene heading text (script L001) -> step kind / sub label.
SCENE_KINDS = (
    ("報紙頭版", "paper", "open"), ("熱身小論戰", "warmup", ""), ("主論戰", "debate", ""),
    ("蒐證", "investigate", ""), ("結算", "result", ""), ("結案筆記", "vn", "notes"),
    ("日常", "vn", "daily"), ("事件", "vn", "event"),
)

# Scripted pseudo-speakers -> script kind (they get no SPK_ key).
PSEUDO_SPEAKERS = {"（場景標題）": "heading", "（證物描述）": "evidence", "（演出）": "staging",
                   "（分支）": "branch", "（備註）": "note"}

# ---------------------------------------------------------------- hand-mapped design data
# Scene slugs for the 10-cases 「場景與登場人物」 rows (identifiers only; no display text exists).
SCENE_SLUGS = {
    "事務所廚房兼客廳": "kitchen", "報時鳥鐘錶店（事務所樓下）": "clock_shop",
    "駁船鍋爐室": "boiler_room", "駁船甲板": "deck", "碼頭": "dock",
}

# Hotspots come from the 「調查點」 table of each chapter in 10-cases (ids HS_CH0n_nn). The table gives the name,
# zone (區域), yielded card(s), case-note line and hint; the identifiers below are the only hand-made part.
# Zone label (區域) -> zone slug. Ch.3 zones are the three scenes themselves (rulings D9, D10).
ZONE_SLUGS = {
    "廚房": "kitchen", "客廳": "living_room",
    "櫃台": "counter", "店面": "shop_floor", "店門外": "outside", "後室門口": "back_room",
    "角落": "corner", "櫃台後": "behind_counter",
    "鍋爐室": "boiler_room", "甲板": "deck", "碼頭": "dock",
}
# Ch.3 zone label -> scene slug (Ch.1 and Ch.2 have a single scene, taken from the scene table).
CH3_ZONE_SCENES = {"鍋爐室": "boiler_room", "甲板": "deck", "碼頭": "dock"}
# Hotspot flags the design table states in words; the build cross-checks the words against these ids.
HOTSPOT_POST_DEBATE = {"HS_CH02_08"}                   # name ends with （論戰後）
# Ruling F3: granted by the flow when the main debate ends, no tick cost; excluded from the tick ratio (F1).
HOTSPOT_AUTO = {"HS_CH02_08"}
HOTSPOT_REQUIRES = {"HS_CH03_23": "missing:G-01"}      # name says 只在缺少 G-01 時出現 (01-systems 1.9, ruling D11)
HOTSPOT_REVISIT = {"HS_CH03_03", "HS_CH03_07"}         # note starts with （事件中已取得 (card picked up during the event)
HOTSPOT_PHASES = ("investigate", "postDebate")
SCREEN_W, SCREEN_H = 1280, 720
# Ruling C1 / C2 (docs/rulings.md) and explicit 強攻 marks in 10-cases.
STRONG = {"E01_03", "E02_01", "E03_04", "G-01"}
# Ruling D2: required evidence per case. Required cards are never opponent-obtainable (ruling D3).
REQUIRED = {"E01_03", "E02_02", "E02_06", "E03_02", "E03_07"}
# Golden output of key evidence (10-cases 結算・黃金線索).
GOLDEN_OUT = {"E02_01": "G-01"}
# Ruling E1: the 「待續」 card after the final paper.
END_CARD_KEY = "UI_TO_BE_CONTINUED"
# The v2 demo chapter D01 in the step table (docs/flows.md §4.13): its own chapter number, outside the v1 range, and
# rows D01_xx after the v1 rows. M3 rows: investigation -> carry screen -> debate (M4 inserts the story steps).
D01_CHAPTER = 101
# M4a (docs/flows.md §4.14): S01 opening paper -> S02 / S03 vn -> S04 warm-up -> S05 investigation -> S06 carry -> S07
# debate. (kind, scene, arg)
# v2 demo 4.4 (docs/flows.md §4.15): S08 result (its lines, then the result screen) -> S09 closing paper (the papers
# group D01_CLOSE_<d1Paper>: main resolves the arg) -> S10 Arthur's notes -> S11 the placeholder (back to title)
D01_STEPS = (("paper", "S01", "D01_OPEN"), ("vn", "S02", ""), ("vn", "S03", ""), ("d1warmup", "S04", ""),
             ("d1investigate", "S05", ""), ("d1carry", "S06", ""), ("d1debate", "S07", ""), ("d1result", "S08", ""),
             ("paper", "S09", "D01_CLOSE"), ("d1notes", "S10", ""), ("d1end", "S11", ""))
# D01 scenes whose lines become script rows (sceneKey D01_Sxx): the paper, the two vn scenes, the warm-up (its lines
# are shown by the d01_warmup flow, which reads their speakers from the script table), the debate's S07 (v2 demo 4.3)
# and (4.4) the result's S08 and Arthur's notes S10 (lines picked by the engine: d1EpS08 / d1EpS10, ref epilogue.py)
D01_SCRIPT_SCENES = ("S01", "S02", "S03", "S04", "S07", "S08", "S10")
# S07 around the debate (docs/flows.md §4.2, §4.12; ref sherefox_ref.v2.lines): the lines the dialogue flow plays,
# by script.cue: before the debate (pre), after a win (postWin), after a loss (postLose; L016 is the loss line on the
# debate screen). The other S07 lines (no cue) are shown by the debate screen itself; the dialogue never picks them.
D01_S07_CUES = {1: "pre", 2: "pre", 3: "pre", 12: "postWin", 13: "postWin", 14: "postWin", 15: "postWin",
                17: "postLose", 18: "postLose", 19: "postLose"}
D01_STAGING_FILE = ROOT / "source" / "staging" / "staging_d01.csv"
# The D01 cue table (design repo staging/bgm_cues_d01.csv). Its one pseudo start id stands for "when the investigation
# step begins" (no script line); the music flow looks it up on a d1investigate step.
D01_CUE_FILE = ROOT / "source" / "staging" / "bgm_cues_d01.csv"
D01_CUE_PSEUDO = {"SCR_D01_S05_START": "S05"}
# Ruling C3: endgame second-claim refuters.
TAIL_REFUTERS = {2: ["E02_07", "E02_01"], 3: ["E03_05", "E03_03"]}
# Debate and warm-up scenes: lines played on the vn around the debate screen (script.cue, data-schema §3). The
# leading lines up to round 1 or the player's first move are `pre` (derived); the lines after the outcome are
# listed here from 20-script: Ch.1 S05 the confession after 論破 (L027-L035, the win route only: the S06 lose
# branch narrates the other ending); Ch.2 S05 Wolfhart's cup in the tail (L041-L042, only when the tail is
# parried, i.e. a win: a wrong card in the tail is L047's graze, shown as the round's result line); Ch.3 S04 the
# inspector's wrap-up: L006-L009 when the warm-up is passed (`postWin`), F001-F004 instead when it fails with three
# mistakes (`postLose`; the localization note: "plays instead of L006-L009"). Every other line of these scenes is the
# recommended route's transcript (cue empty, not played). Ranges are seq (an F line's seq is VARIANT_SEQ + n).
VARIANT_SEQ = 1000
# Ruling G5: the warm-up's wrong-card retorts (SCR_CH0n_Sss_Wnnn; the localization note names the observation card:
# "plays after MSG_WARMUP_WRONG when OBS_CH03_01 is presented"). seq = RETORT_SEQ + n (after the F lines); cue
# `wrong:<card>` (data-schema §3), played on the vn by debate_ui / dialogue in the middle of the warm-up.
RETORT_SEQ = 2000
DEBATE_POST = {"CH01_S05": [("postWin", 27, 35)], "CH02_S05": [("postWin", 41, 42)],
               "CH03_S04": [("postWin", 6, 9), ("postLose", VARIANT_SEQ + 1, VARIANT_SEQ + 4)]}
PLAYER_MOVES = {"present", "rebut", "rebutBreak", "solid", "solidBreak", "sophistry", "observe"}
# Warm-up (10-cases Ch.3 熱身; ruling B16: a single card, either one). Ruling G5: the hand is the two refuters and the
# chapter's warm-up observation cards (OBS_CH0n_nn in the localization package, grade `observation`), in that order.
WARMUP = {3: {"refuters": ["E03_05", "E03_02"]}}

# VN staging vocabularies (docs/ui-contracts.md, vn section). Characters without a standee yet use a slug of
# their English name so the UI can add the standee later.
STAGING_BGS = {"", "office_night", "office_day", "kitchen_morning", "clockshop", "dock_fog", "barge_deck",
               "boiler_room", "debate", "d01_hall", "d01_parlour",
               "d01_study", "d01_basement"}   # the last two: chapter 103's talks (tools/d1s_inv.py)
STAGING_CHARS = {"sherefox", "arthur", "baskerville", "victor", "wolfhart", "valet", "partner",
                 "landlady", "mrs_hyde", "briggs", "cedric_composed", "irene",   # these five: the v2 demo D01
                 "martha", "cedric_uneasy"}   # chapter 103's talks (tools/d1s_inv.py)
STAGING_PLACEHOLDER_CHARS = {"holloway", "gresham", "tommy", "old_tom"}
STAGING_COLUMNS = ["id", "bg", "slot_l", "slot_c", "slot_r", "focus", "style", "note"]
# BGM cue table (design staging README; 設計總覽 §十一): columns, the design's track ids (BGM01-BGM20) and silence
CUE_COLUMNS = ["cue_id", "chapter", "start_id", "bgm", "fallback", "fade", "note"]
CUE_TRACK = r"BGM(0[1-9]|1[0-9]|20)"
CUE_NONE = "NONE"
STAGING_STYLES = (0, 1, 2)

# ---------------------------------------------------------------- helpers

errors: list[str] = []
warnings: list[str] = []


def err(msg: str) -> None:
    errors.append(msg)


def warn(msg: str) -> None:
    warnings.append(msg)


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig")


def read_csv(path: Path) -> list[dict]:
    return list(csv.DictReader(io.StringIO(read_text(path))))


def md_section(text: str, heading_re: str) -> str:
    """Body of the first markdown section whose heading matches, up to the next heading of the same or higher level."""
    m = re.search(heading_re, text, re.M)
    if not m:
        raise SystemExit(f"design snapshot: heading not found: {heading_re}")
    level = len(re.match(r"#+", text[m.start():]).group(0))
    rest = text[m.end():]
    nxt = re.search(r"^#{1,%d} " % level, rest, re.M)
    return rest[: nxt.start()] if nxt else rest


def md_rows(section: str) -> list[list[str]]:
    rows = []
    for line in section.splitlines():
        line = line.strip()
        if line.startswith("|") and not re.match(r"^\|\s*:?-{3}", line):
            rows.append([c.strip() for c in line.strip("|").split("|")])
    return rows


def leading_int(cell: str, default: int | None = None) -> int:
    m = re.match(r"\s*(-?\d+)", cell)
    if m:
        return int(m.group(1))
    if default is None:
        raise SystemExit(f"design snapshot: expected a number, got {cell!r}")
    return default


def slug_upper(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "_", text.replace("'", "")).strip("_").upper()


def ch_key(c: int) -> str:
    return f"CH{c:02d}"


# ---------------------------------------------------------------- design snapshot parsing

def parse_systems() -> dict:
    text = read_text(DESIGN / "01-systems.md")
    scale = {}
    for row in md_rows(md_section(text, r"^### 1\.3 ")):
        m = re.match(r"Ch\.(\d+) ", row[0])
        if m and int(m.group(1)) in CHAPTERS:
            c = int(m.group(1))
            scale[c] = {
                "scenes": leading_int(row[1]), "hotspots": leading_int(row[2]),
                "common": leading_int(row[3]), "key": leading_int(row[4]), "story": leading_int(row[5]),
                "ticks": -1 if row[6].startswith("不限") else leading_int(row[6]),
                "appraisals": leading_int(row[7]),
            }
    reveal = {}
    for row in md_rows(md_section(text, r"^### 1\.5 ")):
        kind = {"醫療鑑定": "medical", "機械鑑定": "mechanical", "雙重鑑定": "dual"}.get(row[0])
        if kind and kind != "dual":
            reveal[kind] = [TAG_CATEGORIES[c] for c in re.findall(r"【(.+?)】", row[2])]
    reveal["dual"] = sorted(set(reveal["medical"]) | set(reveal["mechanical"]), key=CATEGORY_IDS.index)
    reveal["none"] = []
    for c in CHAPTERS:
        if c not in scale:
            raise SystemExit(f"01-systems 1.3: no row for Ch.{c}")
    return {"scale": scale, "reveal": reveal}


def parse_numbers() -> dict:
    text = read_text(DESIGN / "02-numbers.md")
    core = {}
    for row in md_rows(md_section(text, r"^## 一、")):
        core[row[0]] = row[1]  # 前期 column
    early = {
        "playerHp": leading_int(core["玩家主導權"]),
        "breakPct": leading_int(core["論破扣血（對手最大主導權）"]),
        "breakLine": 0 if core["破防線（4 張以上實證連鎖觸發動搖的條件）"] == "無" else leading_int(core["破防線（4 張以上實證連鎖觸發動搖的條件）"]),
        "tailPenalty": int(re.search(r"(\d+)", core["尾聲應對錯誤"]).group(1)),
        "tailRounds": leading_int(core["尾聲長度"]),
        "clarity": [int(x) for x in core["預兆清晰度（明示／模糊／偽裝）"].split("／")],
    }
    weights = {}
    for row in md_rows(md_section(text, r"^## 四、")):
        t = {"犯人型": "culprit", "庇護者型": "protector"}.get(row[0])
        if t:
            weights[t] = [int(x) for x in row[1:5]]
    cases = {}
    for row in md_rows(md_section(text, r"^## 五、")):
        m = re.match(r"Ch\.(\d+)$", row[0])
        if m and int(m.group(1)) in CHAPTERS:
            c = int(m.group(1))
            base = re.match(r"(\d+) \+ 4n", row[4])
            cases[c] = {"hp": leading_int(row[2], 0), "nodeCap": leading_int(row[3]),
                        "base": int(base.group(1)) if base else 0}
    # 02-numbers 五 prose overrides of the 01-systems 1.3 appraisal counts, e.g. 「Ch.2 鑑定 3 次」
    # (數值總表 has precedence over 系統規格).
    appraisals = {int(c): int(n) for c, n in re.findall(r"Ch\.(\d+) 鑑定 (\d+) 次", md_section(text, r"^## 五、"))}
    return {"early": early, "weights": weights, "cases": cases, "appraisals": appraisals}


def parse_cases() -> dict:
    text = read_text(DESIGN / "10-cases-ch01-04.md")
    out = {}
    for c in CHAPTERS:
        body = md_section(text, rf"^## Ch\.{c} ")
        scenes = []
        for row in md_rows(md_section(body, r"^### 場景與登場人物"))[1:]:
            if row[0] == "人物":
                break
            scenes.append((row[0], [p.strip() for p in row[1].split("、")]))
        evidence = {}
        for row in md_rows(md_section(body, r"^### 證物表"))[1:]:
            evidence[row[0]] = {"grade": row[2], "tags": row[3], "appraisal": row[4]}
        behaviour = {}
        for row in md_rows(md_section(body, r"^#### 對手行為表"))[1:]:
            behaviour[row[0]] = row[1]
        spots_sec = md_section(body, r"^### 調查點")
        spots = []
        for row in md_rows(spots_sec)[1:]:
            if len(row) != 6:
                raise SystemExit(f"10-cases Ch.{c} 調查點: expected 6 columns, got {row!r}")
            spots.append({"id": row[0], "name": row[1], "zone": row[2],
                          "yields": [] if row[3] in ("", "—") else [e.strip() for e in row[3].split("、")],
                          "note": row[4], "hint": "" if row[5] in ("", "—") else row[5]})
        m = re.search(r"共 (\d+) 個調查點，(\d+) 個產出證物、(\d+) 個只寫進案件筆記", spots_sec)
        if not m:
            raise SystemExit(f"10-cases Ch.{c} 調查點: summary sentence not found")
        out[c] = {"scenes": scenes, "evidence": evidence, "behaviour": behaviour, "hotspots": spots,
                  "hotspotSummary": tuple(int(x) for x in m.groups())}
    return out


def parse_gestures(cell: str) -> dict:
    res = {}
    for part in cell.split("；"):
        if "＝" in part:
            k, v = part.split("＝", 1)
            if k.strip() in ACTIONS:
                res[ACTIONS[k.strip()]] = v.strip()
    return res


def parse_rules(cell: str) -> str:
    stripped = re.sub(r"（[^）]*）", "", cell)
    nums = re.findall(r"(?<![\d.])([1-5])(?![\d.%])", stripped)
    return ",".join(sorted(set(nums), key=int))


# ---------------------------------------------------------------- localization loading

# The v2 demo chapter D01 (design repo localization/d01/, README there): strings_d01.json (script + evidence) and
# ui_strings_d01.csv (the UI_V2_ keys, not part of strings_d01.json) are merged into the game's string tables. Keys the
# UI needs that the package does not have yet are placeholder rows in d01_placeholders.csv (written in this repo,
# note "PLACEHOLDER: ..."; to be replaced by the design session's rows).
D01_DIR = LOC / "d01"
D01_IMPORT = ("README.md", "strings_d01.json", "script_d01.csv", "evidence_d01.csv", "ui_strings_d01.csv")
D01_PLACEHOLDERS = LOC / "d01_placeholders.csv"
D01_DATELINE = "NEWS_D01_DATELINE"     # the D01 papers' date line (ui_strings_d01.csv, design 48be4a6)


def merge_d01(strings: dict) -> None:
    """Add the D01 package's keys (and the placeholder rows) to `strings`; a key that is already there with another
    text is an error (the v1 and D01 key spaces must not overlap)."""
    if not (D01_DIR / "strings_d01.json").exists():
        return
    rows = {k: {"zh-TW": v["zh-TW"], "en": v["en"]} for k, v in json.loads(read_text(D01_DIR / "strings_d01.json")).items()}
    for src in (D01_DIR / "ui_strings_d01.csv", D01_PLACEHOLDERS):
        if src.exists():
            for r in read_csv(src):
                if r["ID"] in rows:
                    err(f"{src.name}: {r['ID']} is already in the D01 package")
                rows[r["ID"]] = {"zh-TW": r["zh-TW"], "en": r["en"]}
    for k, v in rows.items():
        if k in strings and strings[k] != v:
            err(f"D01 string {k} differs from the v1 string with the same key")
        strings[k] = v


# ---------------------------------------------------------------- the debate stage (v2 stage prototype)
# docs/data-schema.md §3.2. Every scene file the designers ship (design repo v2/demo/*_scenes.csv, copied unchanged into
# source/staging/d1_scenes/) becomes the table d1Stage; the per-line staging overrides of the real debate's playback
# become d1StageLine; the showcase's play list is source/staging/d1_show.csv. Lines without an existing string key
# get placeholder keys STG_D01_<scene>_<line> (zh-TW from the scene file, English from stage_placeholders.csv).
STAGE_DIR = ROOT / "source" / "staging"
D1_SCENES_DIR = STAGE_DIR / "d1_scenes"                 # design repo v2/demo/*_scenes.csv (UTF-8 with BOM)
# files whose scenes may use a name or word the build does not know yet: such a scene is skipped with a warning
# (every other file must build completely)
D1_SCENES_LENIENT = {"act3_scenes.csv", "ending_scenes.csv"}
D1_SHOW_FILE = STAGE_DIR / "d1_show.csv"                # scene,skip_lines: the showcase's play list
# game-side scenes the designers have not written (same columns as their files, which stay unchanged copies)
D1_SCENES_LOCAL = STAGE_DIR / "d1_scenes_local.csv"
# the showcase's operation cards (design repo v2/demo/trial_ops.csv, an unchanged copy): one card before the scene it
# names (show_before_scene), END ones where d1_show.csv has its END row; table d1Ops, strings OPS_D01_<step>_<field>
D1_OPS_FILE = STAGE_DIR / "d1_trial_ops.csv"
D1_OPS_COLUMNS = ["step", "show_before_scene", "stage", "title", "table", "bag", "host_note", "tell", "player_op", "result"]
D1_OPS_END = "END"
D1_OPS_CHIPS = 4          # table / bag parts (split at 「／」) the card has room for
# rows 1-3 name the warm-up's observation cards by summaries; the card shows the official texts (design repo
# v2/demo/debate_data_acts.json acts.entry.cards, an unchanged copy): summary -> card id, in table and player_op
D1_ACTS_FILE = STAGE_DIR / "d1_debate_data_acts.json"
D1_OPS_ENTRY = {"搜身沒找到附錄": "ENT1", "海德太太親自來接": "ENT2", "囚車還沒到": "ENT3"}
D1_OPS_ENTRY_ROWS = ("1", "2", "3")
# the showcase's {claim} (the recall scene: the inspector reads back the claim he noted) is the label of this claim
STAGE_SHOW_CLAIM = "CLM_D01_11A"
D1_DEBATE_STAGING = STAGE_DIR / "d1_debate_staging.csv"  # key,center,light,fx,note: overrides by line key
STAGE_PLACEHOLDERS = LOC / "stage_placeholders.csv"
STAGE_SCENE_COLUMNS = ["scene", "condition", "line", "speaker", "zh-TW", "existing_id", "left", "center", "right",
                       "cedric_face", "light", "fx", "line_condition"]
STAGE_CHAPTER = 102
STAGE_KIND = "d1show"     # chapter 102 「演出試作」 (the title's dev chip): one d1show step; its arg is the play list
# a name in the scene file -> (speaker key, figure id on the d1debate stage); 旁白 = narration (no name plate)
STAGE_PEOPLE = {"Sherefox": ("SPK_SHEREFOX", "sherefox"), "塞德里克": ("SPK_D01_CEDRIC", "cedric"),
                "海德太太": ("SPK_MRS_HYDE", "mrs_hyde"), "巴斯克維爾": ("SPK_INSPECTOR_BASKERVILLE", "baskerville"),
                "亞瑟": ("SPK_ARTHUR", "arthur"), "艾琳": ("SPK_IRENE", "irene"), "瑪莎": ("SPK_MARTHA", "martha"),
                "布里格斯": ("SPK_BRIGGS", "briggs")}
STAGE_NARRATOR = "旁白"
STAGE_FIGS = {fig for _, fig in STAGE_PEOPLE.values()}
STAGE_FACES = {"鎮定": 0, "不安": 1, "被逼到角落": 2, "動怒": 3, "罪惡感": 4}   # d1debate.face
STAGE_SPOTS = {"spot_l": 1, "spot_c": 2, "spot_r": 3}
STAGE_GRADES = {"cold": 1, "warm": 2}
STAGE_FX = ("flash", "shake", "speed", "zoom_l", "zoom_c", "zoom_r", "card")


# The title's version menu (docs/data-schema.md §3.3, docs/ui-contracts.md title): one row per version the v2 entry's
# panel lists, in `order`. A row starts its chapter from the first step (debate_only 0) or at the chapter's debate step
# with the fixed loadout (debate_only 1); a row with enabled 0 is listed but does nothing. Table `versions`.
VERSIONS_FILE = STAGE_DIR / "versions.csv"
VERSIONS_COLUMNS = ["id", "order", "title_key", "note_key", "chapter", "debate_only", "enabled"]


VERSIONS_DEBATE_KIND = "d1debate"   # a debate_only row enters its chapter's step of this kind (tools/gen_flows.py)
# the staged D01 (chapter 103): a debate_only row of a chapter without a d1debate step enters its step of this kind
# (tools/gen_flows.py VERSIONS_STAGED_KIND)
VERSIONS_STAGED_KIND = "d1sdebate"
# Chapter 103 「分段論戰」 (docs/data-schema.md §3.3, docs/flows.md §4.16, §4.17): the whole new chapter, D01's steps
# with two changes (design v2/11_demo_chapter.md §0.3): the warm-up S04 is not played, the bridge scene search_permit
# (a vn step, STAGED_BRIDGE) takes its place; the debate is the staged one (kind d1sdebate, the flow d01s_debate_ui).
# The other steps are D01's kinds; their flows branch on world.d1Staged (tools/gen_flows.py).
STAGED_CHAPTER = 103
STAGED_BRIDGE = "search_permit"      # ref/data/d01s_drama/bridge_scenes.csv; its script rows: build_staged_script
STAGED_STEPS = tuple((i, {"d1warmup": "vn", "d1debate": VERSIONS_STAGED_KIND}.get(k, k),
                      STAGED_BRIDGE if k == "d1warmup" else scene, arg) for i, (k, scene, arg) in enumerate(D01_STEPS))


def build_versions(strings: dict, steps: list[dict]) -> list[dict]:
    """versions: the rows of versions.csv sorted by `order` (the panel's row index is the table row). An enabled row
    must have its start in the steps table (its chapter's first step, or its debate step when debate_only)."""
    if not VERSIONS_FILE.exists():
        err(f"{VERSIONS_FILE.name} is missing")
        return []
    rows = read_csv(VERSIONS_FILE)
    if rows and list(rows[0].keys()) != VERSIONS_COLUMNS:
        err(f"{VERSIONS_FILE.name}: columns {list(rows[0].keys())} != {VERSIONS_COLUMNS}")
        return []
    out = []
    for r in rows:
        where = f"{VERSIONS_FILE.name} {r['id']!r}"
        if not re.fullmatch(r"[a-z][a-z0-9_]*", r["id"]):
            err(f"{where}: id is not [a-z][a-z0-9_]*")
        nums = {}
        for col in ("order", "chapter", "debate_only", "enabled"):
            if not re.fullmatch(r"\d+", r[col].strip()):
                err(f"{where}: {col} {r[col]!r} is not a whole number")
                nums[col] = 0
            else:
                nums[col] = int(r[col])
        for col in ("debate_only", "enabled"):
            if nums[col] not in (0, 1):
                err(f"{where}: {col} must be 0 or 1")
        for col in ("title_key", "note_key"):
            if r[col] not in strings:
                err(f"{where}: {col} {r[col]!r} is not a string key")
        if nums["enabled"] == 1:
            kinds = {x["kind"] for x in steps if x["chapter"] == nums["chapter"]}
            if not kinds:
                err(f"{where}: enabled, but chapter {nums['chapter']} has no steps")
            elif nums["debate_only"] == 1 and not kinds & {VERSIONS_DEBATE_KIND, VERSIONS_STAGED_KIND}:
                err(f"{where}: enabled and debate_only, but chapter {nums['chapter']} has no {VERSIONS_DEBATE_KIND} "
                    f"or {VERSIONS_STAGED_KIND} step")
            elif nums["debate_only"] == 0 and not any(x["idx"] == 0 for x in steps if x["chapter"] == nums["chapter"]):
                err(f"{where}: enabled, but chapter {nums['chapter']} has no first step (idx 0)")
        out.append({"id": r["id"], "order": nums["order"], "titleKey": r["title_key"], "noteKey": r["note_key"],
                    "chapter": nums["chapter"], "debateOnly": nums["debate_only"], "enabled": nums["enabled"] == 1})
    if len({r["order"] for r in out}) != len(out):
        err(f"{VERSIONS_FILE.name}: two rows with the same order")
    return sorted(out, key=lambda r: r["order"])


def stage_ops_rows() -> list[dict]:
    """The operation cards (d1_trial_ops.csv), as the file has them."""
    if not D1_OPS_FILE.exists():
        err(f"{D1_OPS_FILE.name} is missing")
        return []
    rows = read_csv(D1_OPS_FILE)
    if rows and list(rows[0].keys()) != D1_OPS_COLUMNS:
        err(f"{D1_OPS_FILE.name}: columns {list(rows[0].keys())} != {D1_OPS_COLUMNS}")
        return []
    return rows


def stage_playlist() -> list[str]:
    """The d1show step's arg: d1_show.csv's scenes, each operation card (`ops_<step>`) right before the scene it names,
    the END cards at the END row, in step order."""
    ops = stage_ops_rows()
    out = []
    for scene, _ in stage_show():
        key = D1_OPS_END if scene == D1_OPS_END else scene
        out += [f"ops_{r['step']}" for r in ops if r["show_before_scene"] == key]
        if scene != D1_OPS_END:
            out.append(scene)
    return out


def build_ops(strings: dict, en: dict, used: set) -> list[dict]:
    """d1Ops: one row per operation card (string keys of its texts; table / bag split into chips at 「／」, a value
    wholly in full-width parentheses is a note shown as muted text); adds the OPS_D01_* strings (zh-TW from the file,
    English from stage_placeholders.csv, where the zh-TW must equal it)."""
    rows = stage_ops_rows()
    cards = {}
    if D1_ACTS_FILE.exists():
        cards = json.loads(read_text(D1_ACTS_FILE)).get("acts", {}).get("entry", {}).get("cards", {})
    else:
        err(f"{D1_ACTS_FILE.name} is missing")
    replaced = set()

    def entry(step: str, text: str) -> str:
        if step not in D1_OPS_ENTRY_ROWS:
            return text
        for summary, cid in D1_OPS_ENTRY.items():
            if f"「{summary}」" in text:
                if cid not in cards:
                    err(f"{D1_ACTS_FILE.name}: acts.entry.cards has no {cid}")
                    continue
                text = text.replace(f"「{summary}」", f"「{cards[cid]}」")
                replaced.add(summary)
        return text

    def key(k: str, zh: str, where: str) -> str:
        used.add(k)
        r = en.get(k)
        if r is None or not r["en"]:
            err(f"{where}: no English for {k} in {STAGE_PLACEHOLDERS.name}")
            return k
        if r["zh-TW"] != zh:
            err(f"{where}: {k} zh-TW in {STAGE_PLACEHOLDERS.name} differs from {D1_OPS_FILE.name} ({zh!r})")
        strings[k] = {"zh-TW": zh, "en": r["en"]}
        return k

    out, steps = [], set()
    for r in rows:
        step = r["step"]
        where = f"{D1_OPS_FILE.name} step {step}"
        if not step.isdigit() or step in steps:
            err(f"{where}: the step must be a number, once")
            continue
        steps.add(step)
        pre = f"OPS_D01_{step}"
        row = {"id": f"ops_{step}", "step": int(step), "before": r["show_before_scene"]}
        for field, col, name in (("stage", "stage", "STAGE"), ("title", "title", "TITLE"), ("host", "host_note", "HOST"),
                                 ("tell", "tell", "TELL"), ("op", "player_op", "OP"), ("result", "result", "RESULT")):
            v = entry(step, r[col]) if col == "player_op" else r[col]
            row[field] = key(f"{pre}_{name}", v, where) if v else ""
        for field, col in (("t", "table"), ("b", "bag")):
            v = entry(step, r[col]) if col == "table" else r[col]
            name = col.upper()
            row[f"{field}Note"] = ""
            for i in range(1, D1_OPS_CHIPS + 1):
                row[f"{field}{i}"] = ""
            if not v:
                continue
            if v.startswith("（") and v.endswith("）") and "（" not in v[1:-1]:
                row[f"{field}Note"] = key(f"{pre}_{name}", v, where)
                continue
            parts = v.split("／")
            if len(parts) > D1_OPS_CHIPS:
                err(f"{where}: {col} has {len(parts)} parts (the card shows {D1_OPS_CHIPS})")
            for i, part in enumerate(parts[:D1_OPS_CHIPS], start=1):
                row[f"{field}{i}"] = key(f"{pre}_{name}_{i}", part, where)
        out.append(row)
    for summary in D1_OPS_ENTRY:
        if summary not in replaced:
            err(f"{D1_OPS_FILE.name}: the summary 「{summary}」 is not in rows {', '.join(D1_OPS_ENTRY_ROWS)}")
    scenes = [sc for sc, _ in stage_show()]
    for row in out:
        if row["before"] != D1_OPS_END and row["before"] not in scenes:
            err(f"{D1_OPS_FILE.name} step {row['step']}: show_before_scene {row['before']!r} is not in {D1_SHOW_FILE.name}")
        if row["before"] == D1_OPS_END and D1_OPS_END not in scenes:
            err(f"{D1_OPS_FILE.name} step {row['step']}: END card, but {D1_SHOW_FILE.name} has no END row")
    return out


def stage_show() -> list[tuple[str, set[int]]]:
    """The showcase's play list (d1_show.csv): (scene, the line numbers it does not play); the row END is where the
    END operation cards go (no scene)."""
    if not D1_SHOW_FILE.exists():
        err(f"{D1_SHOW_FILE.name} is missing")
        return []
    out = []
    for r in read_csv(D1_SHOW_FILE):
        try:
            skips = {int(x) for x in r["skip_lines"].split()}
        except ValueError:
            err(f"{D1_SHOW_FILE.name} {r['scene']}: skip_lines {r['skip_lines']!r} is not a list of line numbers")
            skips = set()
        out.append((r["scene"], skips))
    return out


def stage_words(light: str, fx: str, where: str, bad=None) -> dict:
    """The light (state) and fx (one-shot) words of a stage row -> the d1Stage / d1StageLine number columns."""
    bad = bad or err
    out = {"spot": 0, "grade": 0, "flash": 0, "shake": 0, "speed": 0, "zoom": 0, "card": 0}
    for w in light.split():
        if w in STAGE_SPOTS:
            if out["spot"]:
                bad(f"{where}: two spot words in light {light!r}")
            out["spot"] = STAGE_SPOTS[w]
        elif w in STAGE_GRADES:
            if out["grade"]:
                bad(f"{where}: two colour grades in light {light!r}")
            out["grade"] = STAGE_GRADES[w]
        else:
            bad(f"{where}: unknown light word {w!r}")
    for w in fx.split():
        if w not in STAGE_FX:
            bad(f"{where}: unknown fx word {w!r}")
        elif w.startswith("zoom_"):
            out["zoom"] = {"zoom_l": 1, "zoom_c": 2, "zoom_r": 3}[w]
        else:
            out[w] = 1
    return out


STAGE_WORD_COLUMNS = ("spot", "grade", "flash", "shake", "speed", "zoom", "card")


def stage_codes(r: dict, where: str, bad=None) -> dict:
    """The d1Stage encoding of a scene file row's staging (columns speaker, left, center, right, cedric_face, light,
    fx): the speaker key `who`, narration `style`, the figures `slot_l` / `slot_c` / `slot_r`, Cedric's `face`, who
    is lit (`focus`), and the light / fx number columns of stage_words. A name or word the encoding does not know
    goes to `bad` (the scene is not built)."""
    bad = bad or err
    figs = {}
    for col in ("left", "center", "right"):
        name = r[col]
        if name and name not in STAGE_PEOPLE:
            bad(f"{where}: unknown person {name!r} in {col}")
        figs[col] = STAGE_PEOPLE[name][1] if name in STAGE_PEOPLE else ""
    spk = r["speaker"]
    if spk and spk != STAGE_NARRATOR and spk not in STAGE_PEOPLE:
        bad(f"{where}: unknown speaker {spk!r}")
    who, fig = STAGE_PEOPLE.get(spk, ("", ""))
    if r["cedric_face"] not in STAGE_FACES:
        bad(f"{where}: unknown cedric_face {r['cedric_face']!r}")
    w = stage_words(r["light"], r["fx"], where, bad)
    # who is lit: the speaker's slot (a bystander only when the row puts them in the centre)
    focus = 0
    if fig:
        focus = {figs["left"]: 1, figs["center"]: 2, figs["right"]: 3}.get(fig, 0)
        if not focus:
            warn(f"{where}: {spk} speaks but stands in no slot (name only)")
    return {"who": who, "style": 1 if spk == STAGE_NARRATOR else 0, "slot_l": figs["left"], "slot_c": figs["center"],
            "slot_r": figs["right"], "face": STAGE_FACES.get(r["cedric_face"], 0), "focus": focus, **w}


def build_stage(strings: dict) -> tuple[list[dict], list[dict]]:
    """d1Stage (one row per scene line) and d1StageLine (the debate playback's overrides); adds the STG_D01_* keys."""
    en = {r["ID"]: r for r in read_csv(STAGE_PLACEHOLDERS)} if STAGE_PLACEHOLDERS.exists() else {}
    for k, r in en.items():
        if not k.startswith(("STG_D01_", "OPS_D01_")):
            if not r["zh-TW"] or not r["en"]:
                err(f"{STAGE_PLACEHOLDERS.name}: {k} needs zh-TW and en")
            v = {"zh-TW": r["zh-TW"], "en": r["en"]}
            if k in strings and strings[k] != v:
                err(f"{STAGE_PLACEHOLDERS.name}: {k} is already a string with another text")
            strings[k] = v
    used_stg = set()
    show = {sc: sk for sc, sk in stage_show() if sc != D1_OPS_END}

    def stg(key: str, zh: str, where: str, bad) -> str:
        used_stg.add(key)
        r = en.get(key)
        if r is None or not r["en"]:
            bad(f"{where}: no English for {key} in {STAGE_PLACEHOLDERS.name}")
            return key
        if r["zh-TW"] and r["zh-TW"] != zh:
            bad(f"{where}: {key} zh-TW in {STAGE_PLACEHOLDERS.name} differs from the scene file")
        strings[key] = {"zh-TW": zh, "en": r["en"]}
        return key

    rows, seen, scene_file = [], set(), {}
    files = sorted(D1_SCENES_DIR.glob("*.csv"))
    if not files:
        err(f"{D1_SCENES_DIR.relative_to(ROOT)}: no scene files")
    if D1_SCENES_LOCAL.exists():
        files.append(D1_SCENES_LOCAL)
    for path in files:
        src = read_csv(path)
        if src and list(src[0].keys()) != STAGE_SCENE_COLUMNS:
            err(f"{path.name}: columns {list(src[0].keys())} != {STAGE_SCENE_COLUMNS}")
            continue
        by_scene: dict[str, list[dict]] = {}
        for r in src:
            if r["scene"] in scene_file and scene_file[r["scene"]] != path.name:
                err(f"{path.name}: scene {r['scene']} is also in {scene_file[r['scene']]}")
            scene_file[r["scene"]] = path.name
            by_scene.setdefault(r["scene"], []).append(r)
        for scene, srows in by_scene.items():
            problems: list[str] = []
            bad = problems.append if path.name in D1_SCENES_LENIENT else err
            built = []
            for r in srows:
                where = f"{path.name} {scene}:{r['line']}"
                rid = f"{scene}:{r['line']}"
                if rid in seen:
                    err(f"{where}: duplicate row")
                seen.add(rid)
                c = stage_codes(r, where, bad)
                w = {k: c[k] for k in STAGE_WORD_COLUMNS}
                key = f"STG_D01_{scene}_{r['line']}"
                card_no = card_title = text = ""
                if w["card"]:
                    no, _, title = r["zh-TW"].partition("\u3000")
                    if not title:
                        bad(f"{where}: a card's text is '<small line>　<title>' (full-width space)")
                    card_no, card_title = stg(key + "_NO", no, where, bad), stg(key + "_TITLE", title, where, bad)
                elif r["existing_id"]:
                    text = r["existing_id"]
                    if text not in strings:
                        bad(f"{where}: existing_id {text} is not a string key")
                else:
                    text = stg(key, r["zh-TW"], where, bad)
                # the showcase's own text: {claim} filled with the label of STAGE_SHOW_CLAIM (a showcase-only string)
                text_show = text
                if text.startswith("STG_D01_") and "{claim}" in strings[text]["zh-TW"]:
                    text_show = text + "_SHOW"
                    strings[text_show] = {lg: strings[text][lg].replace("{claim}", strings[STAGE_SHOW_CLAIM][lg])
                                          for lg in ("zh-TW", "en")}
                built.append({"id": rid, "scene": scene, "seq": leading_int(r["line"]), "who": c["who"], "text": text,
                              "textShow": text_show,
                              "style": c["style"], "slot_l": c["slot_l"],
                              "slot_c": c["slot_c"], "slot_r": c["slot_r"],
                              "face": c["face"], "focus": c["focus"], "light": r["light"],
                              "fx": r["fx"], **w, "cardNo": card_no, "cardTitle": card_title,
                              "condition": r["condition"], "lineCondition": r["line_condition"],
                              "showcase": leading_int(r["line"]) not in show.get(scene, set())})
            if problems:
                warn(f"{path.name}: scene {scene} skipped: " + "; ".join(problems))
                continue
            rows += built
    ops = build_ops(strings, en, used_stg)
    for k in en:
        if k.startswith(("STG_D01_", "OPS_D01_")) and k not in used_stg:
            err(f"{STAGE_PLACEHOLDERS.name}: {k} names no scene line or operation card text")
    scenes = {r["scene"] for r in rows}
    for scene, skips in show.items():
        if scene not in scenes:
            err(f"{D1_SHOW_FILE.name}: scene {scene!r} is not in d1Stage")
        for n in skips:
            if f"{scene}:{n}" not in seen:
                err(f"{D1_SHOW_FILE.name}: {scene} has no line {n}")
    lines = []
    if D1_DEBATE_STAGING.exists():
        for r in read_csv(D1_DEBATE_STAGING):
            where = f"{D1_DEBATE_STAGING.name} {r['key']}"
            if r["center"] and r["center"] not in STAGE_FIGS:
                err(f"{where}: unknown figure {r['center']!r} (one of {sorted(STAGE_FIGS)})")
            w = stage_words(r["light"], r["fx"], where)
            if w.pop("card"):
                err(f"{where}: card is not allowed in the debate (it would change the playback's waits)")
            lines.append({"key": r["key"], "center": r["center"], **w})
    return rows, lines, ops


# ---------------------------------------------------------------- the staged debate's drama (d01s)
# docs/data-schema.md §3.4, docs/debate-drama-v2.md §3. The tables come from the oracle's own parser
# (ref/src/sherefox_ref/v2/drama.py: load() and flow_tables()) over the copied design tables in ref/data/d01s_drama/,
# the same principle as the engine tables (tools/gen_debate_v2.py): the screen and the oracle never read the CSVs
# differently. The staged strings are tools/d1s_strings.py's rows (written to source/localization/d01s/).
D1S_TABLES = ("d1sScene", "d1sSceneRow", "d1sSceneCond", "d1sSceneFlag", "d1sSceneReplace", "d1sSceneEntry",
              "d1sSceneEntryReason", "d1sSceneEntryCard")


def build_staged(strings: dict) -> tuple[dict, str, list[str]]:
    """The staged drama tables (D1S_TABLES) and strings. Adds the staged string rows to `strings` (which must hold
    every other game string). Returns (tables, the text of source/localization/d01s/strings_d01s.csv, the scene rows
    without English)."""
    import d1s_strings as SS
    from sherefox_ref.v2 import drama as D
    from sherefox_ref.v2 import lines as LN
    from sherefox_ref.v2.data import load_chapter
    try:
        rows, no_en = SS.build_rows(strings)
    except (SS.StagedStringError, D.DramaDataError) as e:
        err(f"staged strings: {e}")
        return {n: [] for n in D1S_TABLES}, "", []
    for r in rows:
        strings[r["ID"]] = {"zh-TW": r["zh-TW"], "en": r["en"]}
    over = frozenset(r["ID"][len(SS.OVERRIDE_PREFIX):] for r in rows if r["source"] == "override")

    def sk(k: str) -> str:
        return SS.staged_key(k, over)

    dr = D.load()
    ft = D.flow_tables(dr)
    scenes = [{**r, "nextKey": sk(r["next_line"])} for r in ft["scene"]]
    # scene rows: flow_tables' row, then the keys the screen shows and the d1Stage encoding of the staging
    unknown: list[str] = []
    scene_rows = []
    by_no = {r.no: r for r in dr.index}
    for fr in ft["row"]:
        ir = by_no[fr["scene"]]
        x = dr.rows[ir.scene][fr["line"] - 1]
        where = f"{ir.file} {x.ident}"
        c = stage_codes({"speaker": x.speaker, "left": x.left, "center": x.center, "right": x.right,
                         "cedric_face": x.face, "light": x.light, "fx": x.fx}, where, unknown.append)
        if c["who"] != fr["who"]:
            unknown.append(f"{where}: speaker {x.speaker!r} is {fr['who']!r} in drama.py, {c['who']!r} in d1Stage")
        text = SS.scene_text_key(ir.scene, x.line, over)
        card_no = card_title = ""
        if c["card"]:
            if x.existing_id:
                unknown.append(f"{where}: a title card with an existing_id ({x.existing_id})")
            card_no, card_title = text + "_NO", text + "_TITLE"
        scene_rows.append({**fr, "sceneName": ir.scene, "text": text,
                           "swapText": "|".join(sk(k) for k in fr["swap_key"].split("|")) if fr["swap_key"] else "",
                           "style": c["style"], "slot_l": c["slot_l"], "slot_c": c["slot_c"], "slot_r": c["slot_r"],
                           "faceCode": c["face"], "focus": c["focus"],
                           **{k: c[k] for k in STAGE_WORD_COLUMNS}, "cardNo": card_no, "cardTitle": card_title})
    if unknown:
        err("staged scene rows use staging the d1Stage encoding does not know (tools/build_data.py STAGE_*): "
            + "; ".join(unknown))
    # excuse flags (docs/debate-drama-v2.md §2.3): set_when exact (drama.FLAGS), read_by as the conditions reading it
    data_flags = {}
    try:
        raw = json.loads(read_text(D.DEBATE_JSON))
        data_flags = {f["flag"]: f for f in (raw.get("drama") or {}).get("excuse_flags", ())}
    except OSError:
        err(f"{D.DEBATE_JSON.name} is missing")
    flags = []
    for i, f in enumerate(D.FLAGS):
        reads = sorted({cr["cond"] for cr in ft["cond"]
                        if (cr["code"] == D.T_FLAG and cr["arg"] == i)
                        or (cr["code"] == D.T_FLAG_SET_THIS_ROUND and cr["arg"] in (i, -1))})
        flags.append({"idx": i, "flag": f.name, "lines": "|".join(f.lines), "scenes": "|".join(f.scenes),
                      "sceneNos": "|".join(str(dr.by_name[s].no) for s in f.scenes),
                      "readConds": "|".join(str(n) for n in reads),
                      "readScenes": "|".join(r["scene"] for r in ft["scene"] if r["cond"] in reads),
                      "readRows": "|".join(f"{r['scene']}:{r['line']}" for r in ft["row"] if r["cond"] in reads),
                      "readBy": "|".join(data_flags.get(f.name, {}).get("read_by", ()))})
    # default lines a scene replaces besides its rows' keys (docs/debate-drama-v2.md §5.1, §7)
    replace = [{"scene": dr.by_name[sc].no, "sceneName": sc, "event": 0, "key": k, "text": sk(k)}
               for sc, ks in D.EXTRA_REPLACED.items() for k in ks]
    replace += [{"scene": -1, "sceneName": "", "event": D.EVENT_CODE[ev], "key": k, "text": sk(k)}
                for ev, ks in D.EVENT_REPLACED.items() for k in ks]
    # the entry exchange (§16.10; ref entry.py, lines.entry_card_key)
    acts = load_chapter("d01s").acts
    ent = acts.entry
    entry = [{"failAt": ent.fail_at, "limitWon": acts.limits[0], "limitLost": ent.first_limit_on_fail,
              "reasons": len(ent.reasons), "cards": len(ent.cards)}]
    reasons = [{"idx": i, "reason": rid, "answer": ans, "answerKey": sk(LN.entry_card_key(ans))}
               for i, (rid, ans) in enumerate(ent.reasons)]
    cards = [{"idx": i, "id": cid, "key": sk(LN.entry_card_key(cid))} for i, cid in enumerate(ent.cards)]
    tables = {"d1sScene": scenes, "d1sSceneRow": scene_rows, "d1sSceneCond": ft["cond"], "d1sSceneFlag": flags,
              "d1sSceneReplace": replace, "d1sSceneEntry": entry, "d1sSceneEntryReason": reasons,
              "d1sSceneEntryCard": cards}
    return tables, SS.rows_text(rows), no_en


def load_localization() -> dict:
    strings = json.loads(read_text(LOC / "strings.json"))
    evidence_rows = read_csv(LOC / "evidence_ch01-03.csv")
    script_rows = read_csv(LOC / "script_ch01-03.csv")
    ui_rows = read_csv(LOC / "ui_strings.csv")
    return {"strings": strings, "evidence": {r["ID"]: r for r in evidence_rows},
            "script": script_rows, "ui": ui_rows}


def load_tags() -> list[dict]:
    if not TAG_FILE.exists():
        raise SystemExit(f"missing {TAG_FILE.relative_to(ROOT)}")
    rows = []
    raw = read_csv(TAG_FILE)
    if raw and list(raw[0].keys()) != TAG_COLUMNS:
        err(f"{TAG_FILE.name}: header must be {','.join(TAG_COLUMNS)}, got {','.join(raw[0].keys())}")
    for i, r in enumerate(raw, start=2):
        if not r.get("owner", "").strip() or r["owner"].lstrip().startswith("#"):
            continue
        rows.append({k: (v or "").strip() for k, v in r.items()} | {"_line": i})
    return rows


# ---------------------------------------------------------------- builders

def build_tags(tag_rows: list[dict], appraisal_of: dict) -> tuple[dict, dict]:
    """owner -> {"tags", "grazing", "hidden", "police"} (lists in file order), and
    tag id -> design value text (for the TAG_ display keys, ruling D13)."""
    out: dict[str, dict] = {}
    values: dict[str, str] = {}
    for r in tag_rows:
        where = f"{TAG_FILE.name}:{r['_line']}"
        cat = TAG_CATEGORIES.get(r.get("category", ""))
        if not cat:
            err(f"{where}: unknown tag category {r.get('category')!r}")
            continue
        value, slug = r.get("value", ""), r.get("slug", "")
        if not value or not slug:
            err(f"{where}: every tag needs a value and an ASCII slug (ruling C4)")
            continue
        if not re.fullmatch(r"[a-z0-9_]+", slug):
            err(f"{where}: slug {slug!r} must match [a-z0-9_]+")
            continue
        tag = f"{cat}:{slug}"
        if values.setdefault(tag, value) != value:
            err(f"{where}: slug {tag} is used for both {values[tag]!r} and {value!r}")
        entry = out.setdefault(r["owner"], {"tags": [], "grazing": [], "hidden": [], "police": []})
        if tag in entry["tags"]:
            err(f"{where}: duplicate tag {tag} on {r['owner']}")
            continue
        entry["tags"].append(tag)
        grazing = r.get("grazing", "").lower()
        if grazing in ("擦邊", "1", "true", "yes", "y"):
            entry["grazing"].append(tag)
        elif grazing:
            err(f"{where}: grazing must be 擦邊 or empty, got {grazing!r}")
        hidden = r.get("hidden", "").lower() or "no"
        if hidden not in HIDDEN_KINDS:
            err(f"{where}: hidden must be medical/mech/no, got {hidden!r}")
            continue
        if hidden != "no":
            if r["owner"] not in appraisal_of:
                err(f"{where}: only evidence tags can be hidden")
            elif appraisal_of[r["owner"]] not in HIDDEN_KINDS[hidden]:
                err(f"{where}: {hidden} tag on a card whose appraisal is {appraisal_of[r['owner']]}")
            entry["hidden"].append(tag)
        police = r.get("police", "").lower()
        if police in ("yes", "1", "true"):
            if hidden == "no":
                err(f"{where}: police=yes needs a hidden tag")
            entry["police"].append(tag)
        elif police not in ("", "no"):
            err(f"{where}: police must be yes or empty, got {police!r}")
    return out, values


# Display-key category names (localization README: TAG_<TIME|PLACE|PERSON|PHYSICAL|SCANDAL>_<slug>,
# the same names as UI_TAG_<category>).
TAG_KEY_CATEGORY = {"time": "TIME", "place": "PLACE", "person": "PERSON", "phys": "PHYSICAL", "scandal": "SCANDAL"}


def tag_key(tag: str) -> str:
    """Ruling D13: display key TAG_<CATEGORY>_<SLUG>, e.g. TAG_PLACE_BOILER_ROOM."""
    cat, slug = tag.split(":", 1)
    return f"TAG_{TAG_KEY_CATEGORY[cat]}_{slug.upper()}"


# Opponent gesture keys (localization README: GESTURE_<OPPONENT>_<ASSERT|ONSLAUGHT|REINFORCE|TRAP>).
GESTURE_OPPONENT = {1: "ARTHUR", 2: "FITCH", 3: "PIERCE"}
GESTURE_ACTION = {"assert": "ASSERT", "rush": "ONSLAUGHT", "reinforce": "REINFORCE", "trap": "TRAP"}


def gesture_key(c: int, action: str) -> str:
    return f"GESTURE_{GESTURE_OPPONENT[c]}_{GESTURE_ACTION[action]}"


def reason_order(eid: str) -> tuple[list[str], int]:
    """Fixed display order: correct slot = first byte of SHA-256(id) mod 3; B then C fill the other slots."""
    correct = hashlib.sha256(eid.encode("utf-8")).digest()[0] % 3
    wrong = iter([f"{eid}_REASON_B", f"{eid}_REASON_C"])
    keys = [f"{eid}_REASON_A" if i == correct else next(wrong) for i in range(3)]
    return keys, correct


def build_script(loc: dict, banners: dict) -> tuple[list[dict], dict]:
    rows = []
    info = {"scenes": {}, "speakers": {}, "evidence_lines": {}, "appraisal_line": {}, "retorts": {}}
    for r in loc["script"]:
        # L = the scene's lines; F = a variant played instead of some L lines (Ch.3 S04 F001-F004, the warm-up
        # failure): it sorts after the scene's L lines, seq = VARIANT_SEQ + n; W = a warm-up retort to a wrong card
        # (ruling G5, Ch.3 S04 W001-W002), seq = RETORT_SEQ + n
        m = re.fullmatch(r"SCR_CH(\d\d)_S(\d\d)_([LFW])(\d{3})", r["ID"])
        if not m:
            err(f"script: bad id {r['ID']}")
            continue
        c, s = int(m.group(1)), int(m.group(2))
        l = int(m.group(4)) + {"L": 0, "F": VARIANT_SEQ, "W": RETORT_SEQ}[m.group(3)]
        if c not in CHAPTERS:
            # Ruling E1: the Ch.4 S01 lines are only the lead of the final paper (CH04_OPEN), not script rows.
            continue
        rows.append((c, s, l, r))
    rows.sort(key=lambda t: (t[0], t[1], t[2]))
    out = []
    state = {}
    for c, s, l, r in rows:
        scene = f"S{s:02d}"
        skey = (c, scene)
        zh, note = r["zh-TW"], r["note"]
        kind = PSEUDO_SPEAKERS.get(r["speaker_zh"], "line")
        if kind == "heading" and l != 1:
            kind = "subheading"
        if l == 1:
            if kind != "heading":
                err(f"script: {r['ID']} is L001 but not a scene heading")
            step_kind, sub = "", ""
            if s != 90:
                for word, k, sb in SCENE_KINDS:
                    if word in zh:
                        step_kind, sub = k, sb
                        break
                if not step_kind:
                    err(f"script: cannot classify scene heading {r['ID']} {zh!r}")
            info["scenes"][skey] = {"kind": step_kind or "library", "sub": sub, "heading": r["ID"]}
            state = {"branch": "", "round": 0}
        speaker = ""
        if kind == "line":
            speaker = "SPK_" + slug_upper(r["speaker_en"])
            info["speakers"].setdefault(speaker, (r["speaker_zh"], r["speaker_en"]))
        if kind == "branch":
            state["branch"] = {"勝利": "win", "敗北": "lose"}.get(zh.strip(), "")
            if not state["branch"]:
                err(f"script: unknown branch label {zh!r} in {r['ID']}")
        scene_kind = info["scenes"].get(skey, {}).get("kind", "")
        evidence, act, node, banner = [], "", "", []
        appraisal = "appraisal" in [seg.strip() for seg in note.split("|")]
        nm = re.search(r"\bevidence ((?:E\d\d_\d\d)|(?:G-\d\d))\b", note)
        if nm:
            evidence.append(nm.group(1))
            info["evidence_lines"].setdefault(nm.group(1), [])
            if appraisal:
                info["appraisal_line"][nm.group(1)] = r["ID"]
            else:
                info["evidence_lines"][nm.group(1)].append(r["ID"])
        if scene_kind in ("debate", "warmup") and kind == "line":
            rm = re.match(r"（第 (\d+) 回合", zh)
            if rm:
                state["round"] = int(rm.group(1))
            pm = re.match(r"（([^）]*)）", zh)
            if pm and not rm:
                inner = pm.group(1)
                for tok in inner.split("，"):
                    word = tok.strip().split(" ")[0]
                    if word in ACT_TOKENS:
                        act = ACT_TOKENS[word]
                        break
                if act:
                    for e in re.findall(r"E\d\d_\d\d|G-\d\d", inner):
                        if e not in evidence:
                            evidence.append(e)
                    nn = re.search(r"N(\d)", inner)
                    if nn:
                        node = f"{ch_key(c)}_N{nn.group(1)}"
            if not node:
                nn = re.search(r"亮起節點：N(\d)", zh)
                if nn:
                    node = f"{ch_key(c)}_N{nn.group(1)}"
        if kind == "staging":
            for tier, word in re.findall(r"【(大字|印)：([^】]+)】", zh):
                name = re.sub(r"×\d+$", "", word)
                key = banners.get((tier, name))
                if key:
                    banner.append(key)
                else:
                    err(f"script: {r['ID']} banner 【{tier}：{word}】 has no CUT_/STAMP_ key")
        if re.fullmatch(r"SCR_CH\d\d_S\d\d_W\d{3}", r["ID"]):
            om = re.search(r"when (OBS_CH\d\d_\d\d) is presented", note)
            if not om or kind != "line" or scene_kind != "warmup":
                err(f"script: {r['ID']} is a retort line but not a warm-up line naming its card (when OBS_... is presented)")
            elif om.group(1) in info["retorts"]:
                err(f"script: {om.group(1)} has two retort lines")
            else:
                info["retorts"][om.group(1)] = r["ID"]
        inactive = any(seg.strip().startswith("Not triggered") or "not yet unlocked" in seg for seg in note.split("|"))
        out.append({
            "id": r["ID"], "chapter": c, "scene": scene, "sceneKey": f"{ch_key(c)}_{scene}", "seq": l, "kind": kind,
            "speaker": speaker,
            "text": r["ID"], "branch": state.get("branch", ""),
            "round": state.get("round", 0) if scene_kind in ("debate", "warmup") else 0,
            "act": act, "node": node, "evidence": ",".join(evidence), "appraisal": appraisal,
            "banner": ",".join(banner), "inactive": inactive,
            # Shown by a dialogue runner: a spoken / narrated line (kind line, incl. system and newspaper lines),
            # not marked inactive, and not in the S90 tell library (data-schema §3).
            "playable": kind == "line" and not inactive and s != 90,
            "cue": "",
        })
    script_cues(out, info)
    return out, info


def script_cues(rows: list[dict], info: dict) -> None:
    """script.cue of the debate / warm-up scenes (DEBATE_POST; data-schema §3)."""
    for (c, scene), sc in info["scenes"].items():
        if sc["kind"] not in ("debate", "warmup"):
            continue
        skey = f"{ch_key(c)}_{scene}"
        rs = [r for r in rows if r["sceneKey"] == skey and r["playable"]]
        for r in rs:
            if r["round"] > 0 or r["act"] in PLAYER_MOVES:
                break
            r["cue"] = "pre"
        for cue, lo, hi in DEBATE_POST.get(skey, []):
            got = [r for r in rs if lo <= r["seq"] <= hi]
            if len(got) != hi - lo + 1:
                err(f"script: DEBATE_POST {skey} seq {lo}-{hi} are not all playable rows")
            for r in got:
                if r["cue"]:
                    err(f"script: {r['id']} is both {r['cue']} and {cue}")
                r["cue"] = cue
    for skey in DEBATE_POST:
        if not any(r["sceneKey"] == skey and r["cue"] for r in rows):
            err(f"script: DEBATE_POST names {skey}, which is not a debate or warm-up scene")
    # ruling G5: a retort is played when its card is presented in the warm-up (cue wrong:<card>)
    by_id = {r["id"]: r for r in rows}
    for card, lid in info["retorts"].items():
        r = by_id[lid]
        if not r["playable"] or r["cue"]:
            err(f"script: retort {lid} must be a playable line without another cue")
        r["cue"] = f"wrong:{card}"


# D01 speaker keys stay as they were when the designers rename a speaker's English name (the key is an id the flows,
# the stage tables and the oracle use): design d5a9646 renamed Irene to Eileen; SPK_IRENE now reads "Eileen".
D01_SPEAKER_KEY_SLUG = {"EILEEN": "IRENE"}


def d01_speaker_slug(speaker_en: str) -> str:
    slug = slug_upper(speaker_en)
    return D01_SPEAKER_KEY_SLUG.get(slug, slug)


def build_d01_script(strings: dict) -> list[dict]:
    """Script rows of the v2 demo D01 scenes the step table plays (D01_SCRIPT_SCENES; docs/flows.md §4.14), from the
    package's script_d01.csv: chapter D01_CHAPTER, sceneKey D01_Sxx, the scene heading SCR_D01_Sxx_TITLE first (seq 0,
    not played), then the L lines (seq = line number; a line inserted later carries a letter after its number, e.g.
    L002A, and gets seq = number + letter / 10, so it plays right after its number). The rest of the columns as v1's
    rows (no debate markers, cue empty). A speaker gets SPK_D01_<slug> when the package has that key, else
    SPK_<slug>, made from the CSV's speaker columns when no string has it yet (as v1's speakers)."""
    path = D01_DIR / "script_d01.csv"
    if not path.exists():
        return []
    out = []
    for r in read_csv(path):
        m = re.fullmatch(r"SCR_D01_(S\d\d)_(TITLE|L(\d{3})([A-I]?))", r["ID"])
        if not m or m.group(1) not in D01_SCRIPT_SCENES:
            continue
        scene, title = m.group(1), m.group(2) == "TITLE"
        kind = "heading" if title else PSEUDO_SPEAKERS.get(r["speaker_zh"], "line")
        speaker = ""
        if kind == "line":
            slug = d01_speaker_slug(r["speaker_en"])
            speaker = f"SPK_D01_{slug}" if f"SPK_D01_{slug}" in strings else f"SPK_{slug}"
            if speaker not in strings:
                strings[speaker] = {"zh-TW": r["speaker_zh"], "en": r["speaker_en"]}
        cue = D01_S07_CUES.get(int(m.group(3)), "") if scene == "S07" and not title else ""
        seq = 0 if title else int(m.group(3)) + ((ord(m.group(4)) - 64) / 10 if m.group(4) else 0)
        out.append({
            "id": r["ID"], "chapter": D01_CHAPTER, "scene": scene, "sceneKey": f"D01_{scene}",
            "seq": seq, "kind": kind, "speaker": speaker, "text": r["ID"], "branch": "",
            "round": 0, "act": "", "node": "", "evidence": "", "appraisal": False, "banner": "", "inactive": False,
            "playable": kind == "line", "cue": cue,
        })
    # the speakers of the debate screen's spoken lines (BEAT_D01_*, REACT_D01_*, TELL_D01_HINT_*: their name plates,
    # ref sherefox_ref.v2.lines), made the same way when no string has them yet (Martha, Irene)
    for r in read_csv(path):
        if r["ID"].startswith(("BEAT_D01_", "REACT_D01_", "TELL_D01_")) and r["speaker_zh"] not in PSEUDO_SPEAKERS:
            slug = d01_speaker_slug(r["speaker_en"])
            if f"SPK_D01_{slug}" not in strings and f"SPK_{slug}" not in strings:
                strings[f"SPK_{slug}"] = {"zh-TW": r["speaker_zh"], "en": r["speaker_en"]}
    out.sort(key=lambda r: (r["scene"], r["seq"]))
    for scene in D01_SCRIPT_SCENES:
        if not any(r["scene"] == scene and r["playable"] for r in out):
            err(f"script: D01 {scene} has no line in {path.name}")
    return out


# chapter 103's bridge scene on the vn (docs/flows.md §4.17): the hall of S03 (it follows S03 L015 in the same
# place); a person of the scene file -> the vn figure (STAGE_PEOPLE's stage figure, Cedric as cedric_composed: the
# scene's face is 鎮定 throughout)
STAGED_BRIDGE_BG = "d01_hall"
STAGED_BRIDGE_FIGS = {"cedric": "cedric_composed"}


def build_staged_script() -> list[dict]:
    """Script rows of chapter 103's bridge scene (STAGED_BRIDGE, ref/data/d01s_drama/bridge_scenes.csv read through
    the oracle's loader): sceneKey D01_<scene> (tools/gen_flows.py scene_key: chapter 103 uses D01's keys, so S02,
    S03 and the ending scenes are D01's rows), id and text = the line's string key (tools/d1s_strings.py
    scene_text_key: SCN_D01S_search_permit_<line>), the speaker's key from the scene file, the staging from its
    left / center / right columns (focus = the speaker's slot), already merged (no row in the staging files)."""
    import d1s_strings as SS
    out = []     # no heading row: the bridge scene has no title key
    for x in SS.drama().rows[STAGED_BRIDGE]:
        key = SS.scene_text_key(STAGED_BRIDGE, x.line)
        slots = []
        for name in (x.left, x.center, x.right):
            fig = STAGE_PEOPLE[name][1] if name in STAGE_PEOPLE else ""
            if name and not fig:
                err(f"script: {STAGED_BRIDGE} {x.line}: unknown person {name!r}")
            fig = STAGED_BRIDGE_FIGS.get(fig, fig)
            if fig and fig not in STAGING_CHARS:
                err(f"script: {STAGED_BRIDGE} {x.line}: no vn figure for {name!r}")
            slots.append(fig)
        who = STAGE_PEOPLE.get(x.speaker, ("", ""))[1]
        who = STAGED_BRIDGE_FIGS.get(who, who)
        focus = slots.index(who) + 1 if who and who in slots else 0
        if not x.who or x.who != STAGE_PEOPLE.get(x.speaker, ("",))[0]:
            err(f"script: {STAGED_BRIDGE} {x.line}: speaker {x.speaker!r} has no name plate key")
        out.append({
            "id": key, "chapter": STAGED_CHAPTER, "scene": STAGED_BRIDGE, "sceneKey": f"D01_{STAGED_BRIDGE}",
            "seq": x.line, "kind": "line", "speaker": x.who, "text": key, "branch": "", "round": 0, "act": "",
            "node": "", "evidence": "", "appraisal": False, "banner": "", "inactive": False, "playable": True,
            "cue": "", "bg": STAGED_BRIDGE_BG, "slot_l": slots[0], "slot_c": slots[1], "slot_r": slots[2],
            "focus": focus, "style": 0})
    if not out:
        err(f"script: chapter {STAGED_CHAPTER} has no {STAGED_BRIDGE} lines")
    return out


def merge_staging(script: list[dict]) -> None:
    """Add bg / slot_l / slot_c / slot_r / focus / style to every script row from the staging file."""
    if not STAGING_FILE.exists():
        err(f"staging: {STAGING_FILE.relative_to(ROOT)} not found")
        return
    rows = []
    for f in (STAGING_FILE, D01_STAGING_FILE):   # v1, then the v2 demo D01 (written in this repo, same columns)
        part = read_csv(f) if f.exists() else []
        if part and list(part[0].keys()) != STAGING_COLUMNS:
            err(f"staging: {f.name} header must be {','.join(STAGING_COLUMNS)}, got {','.join(part[0].keys())}")
            return
        rows += part
    by_id: dict[str, dict] = {}
    for r in rows:
        if r["id"] in by_id:
            err(f"staging: duplicate row for {r['id']}")
        by_id[r["id"]] = r
    script_ids = {s["id"] for s in script}
    for sid in sorted(by_id.keys() - script_ids):
        err(f"staging: {sid} is not a script id")
    chars = STAGING_CHARS | STAGING_PLACEHOLDER_CHARS
    for line in script:
        r = by_id.get(line["id"])
        if r is None:
            err(f"staging: no row for script line {line['id']}")
            line.update({"bg": "", "slot_l": "", "slot_c": "", "slot_r": "", "focus": 0, "style": 0})
            continue
        slots = [r["slot_l"], r["slot_c"], r["slot_r"]]
        if r["bg"] not in STAGING_BGS:
            err(f"staging {r['id']}: unknown bg {r['bg']!r}")
        for name, cid in zip(("slot_l", "slot_c", "slot_r"), slots):
            if cid and cid not in chars:
                err(f"staging {r['id']}: unknown character id {cid!r} in {name}")
        shown = [c for c in slots if c]
        if len(shown) != len(set(shown)):
            err(f"staging {r['id']}: the same character stands in two slots")
        try:
            focus, style = int(r["focus"]), int(r["style"])
        except ValueError:
            err(f"staging {r['id']}: focus and style must be integers")
            focus, style = 0, 0
        if focus not in (0, 1, 2, 3):
            err(f"staging {r['id']}: focus {focus} not in 0..3")
        elif focus and not slots[focus - 1]:
            err(f"staging {r['id']}: focus {focus} points at an empty slot")
        if style not in STAGING_STYLES:
            err(f"staging {r['id']}: style {style} not in 0..2")
        line.update({"bg": r["bg"], "slot_l": slots[0], "slot_c": slots[1], "slot_r": slots[2],
                     "focus": focus, "style": style})


def load_bgm_cues(loc: dict) -> list[dict]:
    """The design's per-scene BGM cue table (source/staging/bgm_cues_ch01-03.csv), validated row by row: unique
    cue ids, start_id a script line ID (the localization's script, Ch.4 S01 included), one cue per line, bgm / fallback
    a design track id (BGM01-BGM20) or NONE, fade cross / cut / out, and the track that plays resolved: bgm when it
    is delivered (tools/gen_flows.py MUSIC) or NONE, else the fallback (which must itself be delivered or NONE).
    `out` fades to silence, so it needs a resolved NONE."""
    if not CUE_FILE.exists():
        err(f"bgm cues: {CUE_FILE.relative_to(ROOT)} not found")
        return []
    rows = read_csv(CUE_FILE)
    if rows and list(rows[0].keys()) != CUE_COLUMNS:
        err(f"bgm cues: header must be {','.join(CUE_COLUMNS)}, got {','.join(rows[0].keys())}")
        return []
    script_ids = {r["ID"] for r in loc["script"]}
    seen_ids, seen_lines, out = set(), set(), []
    for r in rows:
        cid, sid, bgm, fb, fade = r["cue_id"], r["start_id"], r["bgm"], r["fallback"], r["fade"]
        where = f"bgm cue {cid or '?'}"
        if not re.fullmatch(r"BGM_CH\d\d_\d\d", cid):
            err(f"{where}: bad cue_id {cid!r}")
        if cid in seen_ids:
            err(f"{where}: duplicate cue_id")
        seen_ids.add(cid)
        m = re.fullmatch(r"SCR_CH(\d\d)_S(\d\d)_[LFW]\d{3}", sid)
        if sid not in script_ids or not m:
            err(f"{where}: start_id {sid!r} is not a script line ID")
            continue
        if r["chapter"] != str(int(m.group(1))):
            err(f"{where}: chapter {r['chapter']!r} differs from its start_id {sid}")
        if sid in seen_lines:
            err(f"{where}: a second cue on {sid}")
        seen_lines.add(sid)
        if bgm != CUE_NONE and not re.fullmatch(CUE_TRACK, bgm):
            err(f"{where}: bgm {bgm!r} is not a track id (BGM01-BGM20) or {CUE_NONE}")
        if fb and fb != CUE_NONE and not re.fullmatch(CUE_TRACK, fb):
            err(f"{where}: fallback {fb!r} is not a track id (BGM01-BGM20) or {CUE_NONE}")
        if fade not in gen_flows.FADE_SECONDS:
            err(f"{where}: fade {fade!r} is not one of {', '.join(gen_flows.FADE_SECONDS)}")
            continue
        if bgm == CUE_NONE or bgm in gen_flows.MUSIC:
            track = bgm
        elif fb == CUE_NONE or fb in gen_flows.MUSIC:
            track = fb
        else:
            err(f"{where}: {bgm} is not delivered (tools/gen_flows.py MUSIC) and has no delivered fallback ({fb!r})")
            continue
        if fade == "out" and track != CUE_NONE:
            err(f"{where}: fade out fades to silence, but the cue plays {track}")
        out.append({"cue": cid, "start": sid, "bgm": "" if track == CUE_NONE else track, "fade": fade})
    return out


def build_bgm_cues(loc: dict, script: list[dict], sinfo: dict, papers: list[dict]) -> list[dict]:
    """bgmCues (data-schema §14): per script line a dialogue or paper can show, the cue in effect there (staging
    README rules 1, 3, 4): the latest cue at or before the line in its scene, a cue on a branch line counting only on
    that branch. Shown lines: the playable rows (a debate / warm-up scene: only its `pre` opening lines, after which
    the debate's own music rules take over) and the papers' leads (papers.bodyKey; Ch.4's is not a script row,
    ruling E1). Every scene of Ch.1-3 must start with a cue (rule 1) and every cue must reach a shown line."""
    cues = load_bgm_cues(loc)
    at = {c["start"]: c for c in cues}
    bodies = {p["bodyKey"] for p in papers}
    lines: list[tuple[int, str, str, str, bool]] = []   # (chapter, scene, id, branch, shown) in play order
    for r in script:
        if r["scene"] == "S90":
            continue
        kind = sinfo["scenes"].get((r["chapter"], r["scene"]), {}).get("kind", "")
        shown = r["cue"] == "pre" if kind in ("debate", "warmup") else r["playable"]
        lines.append((r["chapter"], r["scene"], r["id"], r["branch"], shown))
    for r in sorted(loc["script"], key=lambda r: r["ID"]):   # chapters past the prototype: only their paper lead
        m = re.fullmatch(r"SCR_CH(\d\d)_S(\d\d)_L\d{3}", r["ID"])
        if m and int(m.group(1)) not in CHAPTERS:
            lines.append((int(m.group(1)), f"S{m.group(2)}", r["ID"], "", r["ID"] in bodies))
    for (c, scene), sc in sorted(sinfo["scenes"].items()):
        if sc["kind"] != "library" and sc["heading"] not in at:
            err(f"bgm cues: Ch.{c} {scene} does not start with a cue (no cue on {sc['heading']})")
    rows, used = [], set()
    key, common, branch_cue = None, None, {}
    for c, scene, lid, branch, shown in lines:
        if (c, scene) != key:
            key, common, branch_cue = (c, scene), None, {}
        cue = at.get(lid)
        if cue and branch:
            branch_cue[branch] = cue
        elif cue:
            common = cue
        eff = (branch_cue.get(branch) or common) if branch else common
        if shown and eff:
            used.add(eff["cue"])
            rows.append({"line": lid, "cue": eff["cue"], "scene": f"{ch_key(c)}_{scene}", "bgm": eff["bgm"],
                         "fade": eff["fade"], "secs": gen_flows.FADE_SECONDS[eff["fade"]]})
    for cue in cues:
        if cue["cue"] not in used:
            err(f"bgm cue {cue['cue']}: {cue['start']} governs no line a dialogue or paper shows")
    return rows


def build_d01_cues() -> list[dict]:
    """bgmCues rows of the v2 demo D01 (design staging/bgm_cues_d01.csv; docs/flows.md §4.10, §4.14), same columns as
    v1's: per line of script_d01.csv, the latest cue at or before it in its scene (S07 onward too: those scenes have
    no step yet, so their rows never apply), plus one row for each pseudo start id (D01_CUE_PSEUDO: the
    investigation step's start). Validation as load_bgm_cues: unique ids, start ids that exist, design track ids or
    NONE, a fade kind, a delivered track (else the fallback), `out` only to silence; every cue governs a row."""
    if not D01_CUE_FILE.exists():
        err(f"bgm cues: {D01_CUE_FILE.relative_to(ROOT)} not found")
        return []
    rows = read_csv(D01_CUE_FILE)
    if rows and list(rows[0].keys()) != CUE_COLUMNS:
        err(f"bgm cues D01: header must be {','.join(CUE_COLUMNS)}")
        return []
    lines = [r["ID"] for r in read_csv(D01_DIR / "script_d01.csv") if re.fullmatch(r"SCR_D01_S\d\d_L\d{3}[A-I]?", r["ID"])]
    cues, seen = {}, set()
    for r in rows:
        cid, sid, bgm, fb, fade = r["cue_id"], r["start_id"], r["bgm"], r["fallback"], r["fade"]
        where = f"bgm cue {cid or '?'}"
        if not re.fullmatch(r"BGM_D01_\d\d", cid) or cid in seen or r["chapter"] != "D01":
            err(f"{where}: bad or duplicate cue_id, or chapter {r['chapter']!r} is not D01")
        seen.add(cid)
        if sid not in lines and sid not in D01_CUE_PSEUDO:
            err(f"{where}: start_id {sid!r} is not a D01 script line or pseudo id")
            continue
        if sid in cues:
            err(f"{where}: a second cue on {sid}")
        for t in (bgm, fb):
            if t and t != CUE_NONE and not re.fullmatch(CUE_TRACK, t):
                err(f"{where}: {t!r} is not a track id (BGM01-BGM20) or {CUE_NONE}")
        if fade not in gen_flows.FADE_SECONDS:
            err(f"{where}: fade {fade!r} is not one of {', '.join(gen_flows.FADE_SECONDS)}")
            continue
        if bgm == CUE_NONE or bgm in gen_flows.MUSIC:
            track = bgm
        elif fb == CUE_NONE or fb in gen_flows.MUSIC:
            track = fb
        else:
            err(f"{where}: {bgm} is not delivered (tools/gen_flows.py MUSIC) and has no delivered fallback ({fb!r})")
            continue
        if fade == "out" and track != CUE_NONE:
            err(f"{where}: fade out fades to silence, but the cue plays {track}")
        cues[sid] = {"cue": cid, "bgm": "" if track == CUE_NONE else track, "fade": fade}
    out, used, cur, scene = [], set(), None, None
    last: dict[str, dict] = {}     # scene -> the cue in effect at its last line
    for lid in sorted(lines) + sorted(D01_CUE_PSEUDO):
        sc = D01_CUE_PSEUDO.get(lid) or lid.split("_")[2]
        if sc != scene:
            scene, cur = sc, None
        cur = cues.get(lid, cur)
        if cur:
            last[sc] = cur
            used.add(cur["cue"])
            out.append({"line": lid, "cue": cur["cue"], "scene": f"D01_{sc}", "bgm": cur["bgm"], "fade": cur["fade"],
                        "secs": gen_flows.FADE_SECONDS[cur["fade"]]})
    # chapter 103's bridge scene (docs/flows.md §4.17) has no cue of its own and plays right after S03 L015: staging
    # README rule 1 (a cue lasts until the next cue fires) keeps the cue in effect at S03's last line
    import d1s_strings as SS
    keep = last.get("S03")
    if keep is None:
        err(f"bgm cues D01: no cue in effect at the end of S03 for {STAGED_BRIDGE}")
    else:
        for x in SS.drama().rows[STAGED_BRIDGE]:
            out.append({"line": SS.scene_text_key(STAGED_BRIDGE, x.line), "cue": keep["cue"],
                        "scene": f"D01_{STAGED_BRIDGE}", "bgm": keep["bgm"], "fade": keep["fade"],
                        "secs": gen_flows.FADE_SECONDS[keep["fade"]]})
    for c in cues.values():
        if c["cue"] not in used:
            err(f"bgm cue {c['cue']}: governs no D01 line")
    return out


def build_tells(loc: dict, script_rows: list[dict]) -> tuple[list[dict], dict]:
    by_id = {r["ID"]: r for r in loc["script"]}
    tells, gesture_en = [], {}
    counters: dict[str, int] = {}
    last_sub: dict[tuple, str] = {}
    for row in script_rows:
        if row["scene"] != "S90" or row["kind"] in ("heading", "note"):
            continue
        src = by_id[row["id"]]
        segs = [s.strip() for s in src["note"].split("|")]
        head, rest = segs[0], segs[1:]
        category, action = "", ""
        m = re.match(r"Tell line: (.+?) \(gesture: (.+)\)$", head)
        if m:
            category, action = "tell", LIBRARY_LABELS.get(m.group(1), "")
            gesture_en.setdefault((row["chapter"], action), m.group(2))
        elif (m := re.match(r"(Action|Endgame) line: (.+)$", head)):
            category, action = m.group(1).lower(), LIBRARY_LABELS.get(m.group(2), "")
        else:
            for prefix, cat in (("Sherefox action line", "sfAction"), ("Reaction line", "reaction"),
                                ("Tutorial hint line", "tutorialHint"), ("Cornered", "cornered"),
                                ("Taunt when Breached", "taunt"), ("Sherefox state line", "sfState"),
                                ("State tutorial hint", "stateHint"), ("Arthur Tell-hint line", "arthurHint"),
                                ("Arthur state line", "arthurState")):
                if head.startswith(prefix):
                    category = cat
                    break
            for seg in rest:
                if seg.startswith("action: "):
                    action = LIBRARY_LABELS.get(seg[8:], "")
                elif seg in LIBRARY_LABELS:
                    action = LIBRARY_LABELS[seg]
            key = (row["chapter"], category)
            if action:
                last_sub[key] = action
            elif category in ("sfAction", "reaction", "sfState", "arthurState", "stateHint"):
                action = last_sub.get(key, "")
        if not category:
            err(f"tells: cannot classify library line {row['id']} note {src['note']!r}")
            continue
        case = f"{ch_key(row['chapter'])}_MAIN"
        group = f"{case}:{category}:{action}"
        n = counters.get(group, 0)
        counters[group] = n + 1
        gesture = gesture_key(row["chapter"], action) if category == "tell" else ""
        tells.append({"id": row["id"], "chapter": row["chapter"], "case": case, "category": category,
                      "action": action, "speaker": row["speaker"], "text": row["id"], "gesture": gesture,
                      "inactive": row["inactive"], "group": group, "n": n})
    for t in tells:
        t["groupSize"] = counters[t["group"]]
    return tells, gesture_en


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="validate only, write nothing")
    ap.add_argument("--import-localization", metavar="DIR", help="copy a localization package into source/localization/")
    ap.add_argument("--import-staging", metavar="DIR",
                    help="copy the design repo's staging/ cue tables (bgm_cues_ch01-03.csv) into source/staging/")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    if args.import_localization:
        src = Path(args.import_localization)
        LOC.mkdir(parents=True, exist_ok=True)
        for name in ("README.md", "strings.json", "ui_strings.csv", "tutorial.csv",
                     "evidence_ch01-03.csv", "script_ch01-03.csv", "glossary.csv"):
            shutil.copyfile(src / name, LOC / name)
        if (src / "d01").is_dir():   # the v2 demo chapter D01 (merged by load_localization)
            (LOC / "d01").mkdir(exist_ok=True)
            for name in D01_IMPORT:
                shutil.copyfile(src / "d01" / name, LOC / "d01" / name)
        print(f"imported localization from {src}")
    if args.import_staging:
        src = Path(args.import_staging)
        CUE_FILE.parent.mkdir(parents=True, exist_ok=True)
        for name in STAGING_IMPORT:
            shutil.copyfile(src / name, CUE_FILE.parent / name)
        print(f"imported staging cue tables from {src}")

    systems = parse_systems()
    numbers = parse_numbers()
    cases = parse_cases()
    loc = load_localization()
    strings: dict[str, dict] = {k: dict(v) for k, v in loc["strings"].items()}
    merge_d01(strings)
    ev_loc = loc["evidence"]

    # ---- evidence base data from the localization package (NAME note carries grade / appraisal)
    ev_ids = sorted({m.group(1) for k in ev_loc if (m := re.fullmatch(r"(E\d\d_\d\d)_NAME", k))})
    base = {}
    for eid in ev_ids:
        note = ev_loc[f"{eid}_NAME"]["note"]
        g = re.search(r"grade: (\S+)", note)
        a = re.search(r"appraisal: (\S+)", note)
        grade = GRADES.get(g.group(1) if g else "", "")
        appraisal = APPRAISAL.get(a.group(1) if a else "", "")
        if not grade or not appraisal:
            err(f"evidence {eid}: cannot read grade/appraisal from note {note!r}")
        cats = [TAG_CATEGORIES.get(x) for x in ev_loc[f"{eid}_TAGS"]["zh-TW"].split("・")]
        if None in cats:
            err(f"evidence {eid}: unknown tag category in {ev_loc[eid + '_TAGS']['zh-TW']!r}")
        base[eid] = {"chapter": int(eid[1:3]), "grade": grade, "appraisal": appraisal, "cats": cats}
        d = cases[int(eid[1:3])]["evidence"].get(eid)
        if not d:
            warn(f"evidence {eid}: not in the 10-cases evidence table")
        else:
            if GRADES.get(d["grade"]) != grade or APPRAISAL.get(d["appraisal"]) != appraisal \
                    or [TAG_CATEGORIES.get(x) for x in d["tags"].split("・")] != cats:
                warn(f"evidence {eid}: localization grade/appraisal/tags differ from 10-cases")
    base["G-01"] = {"chapter": 2, "grade": "golden", "appraisal": "none", "cats": ["phys", "scandal"]}  # ruling C2
    base["S-01"] = {"chapter": 3, "grade": "substitute", "appraisal": "none", "cats": ["phys", "scandal"]}
    # Ruling G5: the warm-up's observation cards (OBS_CH0n_nn: NAME / TAGS / DESC). Held only during the warm-up and
    # refuting nothing; the TAGS row gives tag categories only (no tag values: they never reach the board).
    obs_ids = sorted({m.group(1) for k in ev_loc if (m := re.fullmatch(r"(OBS_CH\d\d_\d\d)_NAME", k))})
    for oid in obs_ids:
        c = int(oid[6:8])
        note = ev_loc[f"{oid}_NAME"]["note"]
        if c not in WARMUP or "warm-up" not in note or "does NOT refute" not in note:
            err(f"evidence {oid}: not a warm-up observation card of a chapter with a warm-up (note {note!r})")
        cats = [TAG_CATEGORIES.get(x) for x in ev_loc.get(f"{oid}_TAGS", {}).get("zh-TW", "").split("・")]
        if None in cats:
            err(f"evidence {oid}: unknown tag category in {oid}_TAGS")
        base[oid] = {"chapter": c, "grade": "observation", "appraisal": "none", "cats": cats}
    for c, w in WARMUP.items():
        w["hand"] = w["refuters"] + [o for o in obs_ids if base[o]["chapter"] == c]

    # ---- nodes (claim nodes from the CLM_ notes; tail and warm-up nodes from rulings C3 / B16)
    node_rows_src = []
    for k, r in ev_loc.items():
        m = re.fullmatch(r"CLM_CH(\d\d)_N(\d)", k)
        if m:
            note = r["note"]
            truth_m = re.search(r"truth: (\S)", note)
            ref_m = re.search(r"refuted by: (.*)$", note)
            refs = re.findall(r"E\d\d_\d\d|G-\d\d", ref_m.group(1) if ref_m else "")
            node_rows_src.append((int(m.group(1)), "claim", int(m.group(2)), k, truth_m and truth_m.group(1) == "真", refs))
    node_rows_src.sort(key=lambda t: (t[0], t[2]))

    tag_rows = load_tags()
    script_rows_tmp = []  # filled below

    # ---- banners (CUT_ = 大字, STAMP_ = 印)
    banners = {}
    for r in loc["ui"]:
        m = re.fullmatch(r"(CUT|STAMP)_[A-Z0-9_]+", r["ID"])
        if m and not r["ID"].endswith(("_LOG", "_SUB")):
            banners[("大字" if m.group(1) == "CUT" else "印", r["zh-TW"])] = r["ID"]

    script, sinfo = build_script(loc, banners)
    script += build_d01_script(strings)
    merge_staging(script)
    script += build_staged_script()      # staging merged already (from its scene file)
    tells, _gesture_en = build_tells(loc, script)

    # Tail and warm-up node text: CLM_CH0n_T1 / CLM_CH0n_W1 (localization package).
    for c in CHAPTERS:
        if c in TAIL_REFUTERS:
            node_rows_src.append((c, "tail", 1, f"CLM_{ch_key(c)}_T1", False, TAIL_REFUTERS[c]))
        if c in WARMUP:
            node_rows_src.append((c, "warmup", 1, f"CLM_{ch_key(c)}_W1", False, WARMUP[c]["refuters"]))

    def node_id(c, kind, idx):
        return f"{ch_key(c)}_{ {'claim': 'N', 'tail': 'T', 'warmup': 'W'}[kind] }{idx}"

    appraisal_of = {e: b["appraisal"] for e, b in base.items()}
    tags, tag_values = build_tags(tag_rows, appraisal_of)
    for owner in tags:
        known = owner in base or any(owner == node_id(c, k, i) for c, k, i, *_ in node_rows_src)
        if not known:
            err(f"{TAG_FILE.name}: unknown owner {owner}")

    # ---- tag display names (ruling D13): TAG_<category>_<slug>. Keys the localization package does not
    # have yet get the design value as zh-TW and, until translated, the same text as en (warning).
    tag_table = []
    untranslated = []
    for tag in sorted(tag_values):
        key = tag_key(tag)
        if key not in strings:
            strings[key] = {"zh-TW": tag_values[tag], "en": tag_values[tag]}
            untranslated.append(key)
        cat, slug = tag.split(":", 1)
        tag_table.append({"id": tag, "category": cat, "slug": slug, "nameKey": key})
    if untranslated:
        warn(f"{len(untranslated)} TAG_ display keys are not in the localization package; en = zh-TW text "
             f"until translated (ruling D13): {','.join(untranslated)}")

    # ---- nodes table
    nodes = []
    refutes_of: dict[str, list[str]] = {}
    for c, kind, idx, text_key, truth, refs in node_rows_src:
        nid = node_id(c, kind, idx)
        case = f"{ch_key(c)}_{'WARMUP' if kind == 'warmup' else 'MAIN'}"
        t = tags.get(nid, {"tags": [], "grazing": []})
        if not t["tags"]:
            err(f"node {nid}: no tags in {TAG_FILE.name}")
        nodes.append({"id": nid, "chapter": c, "case": case, "kind": kind, "idx": idx, "textKey": text_key,
                      "tags": ",".join(t["tags"]), "grazingTags": ",".join(t["grazing"]),
                      "truth": bool(truth), "refutable": bool(refs), "refutedBy": ",".join(refs)})
        for e in refs:
            refutes_of.setdefault(e, []).append(nid)

    # ---- hotspots (10-cases 「調查點」 tables are canonical; yielded cards are checked against the evidence)
    hotspots = []
    yielded: dict[str, str] = {}
    for c in CHAPTERS:
        design_scenes = cases[c]["scenes"]
        scene_slugs = [SCENE_SLUGS.get(name) for name, _ in design_scenes]
        if None in scene_slugs:
            err(f"10-cases Ch.{c}: a scene has no slug in SCENE_SLUGS")
            continue
        per_scene_count: dict[str, int] = {}
        for spot in cases[c]["hotspots"]:
            hid = spot["id"]
            if not re.fullmatch(rf"HS_CH{c:02d}_\d\d", hid):
                err(f"10-cases Ch.{c} 調查點: bad id {hid!r}")
                continue
            zone_label = spot["zone"]
            zone = ZONE_SLUGS.get(zone_label)
            if not zone:
                err(f"{hid}: zone {zone_label!r} has no slug in ZONE_SLUGS")
                continue
            if len(scene_slugs) == 1:
                scene = scene_slugs[0]
            else:
                scene = CH3_ZONE_SCENES.get(zone_label)
                if scene not in scene_slugs:
                    err(f"{hid}: zone {zone_label!r} is not one of the Ch.{c} scenes")
                    continue
            ys = spot["yields"]
            if len(ys) > 2:
                err(f"{hid}: yields more than 2 cards (01-systems 1.2)")
            typ = "inspect" if not ys else "evidence"
            if any("證詞" in ev_loc.get(f"{e}_NAME", {}).get("zh-TW", "") for e in ys):
                typ = "testimony"  # the card is a witness statement (01-systems 1.2: 證詞)
            phase = "postDebate" if hid in HOTSPOT_POST_DEBATE else "investigate"
            requires = HOTSPOT_REQUIRES.get(hid, "")
            auto = hid in HOTSPOT_AUTO
            if auto and phase != "postDebate":
                err(f"{hid}: an auto-grant hotspot must be phase=postDebate")
            revisit = hid in HOTSPOT_REVISIT
            # The design states these flags in words; the constants above must agree with the words.
            if ("論戰後" in spot["name"]) != (phase == "postDebate"):
                err(f"{hid}: design name {spot['name']!r} and HOTSPOT_POST_DEBATE disagree")
            if ("只在缺少 G-01 時出現" in spot["name"]) != bool(requires):
                err(f"{hid}: design name {spot['name']!r} and HOTSPOT_REQUIRES disagree")
            if spot["note"].startswith("（事件中已取得") != revisit:
                err(f"{hid}: design note {spot['note']!r} and HOTSPOT_REVISIT disagree")
            if revisit and not ys:
                err(f"{hid}: a revisit hotspot must yield the card it revisits")
            name_key, note_key, hint_key = f"{hid}_NAME", f"{hid}_NOTE", f"{hid}_HINT"
            if name_key not in strings:
                err(f"{hid}: string key {name_key} missing")
            if not ys and note_key not in strings:
                err(f"{hid}: inspect-only hotspot has no {note_key}")
            if ys and note_key in strings:
                err(f"{hid}: {note_key} exists but the hotspot yields a card")
            if bool(spot["hint"]) != (hint_key in strings):
                err(f"{hid}: design hint is {'present' if spot['hint'] else 'absent'} but {hint_key} "
                    f"{'exists' if hint_key in strings else 'is missing'}")
            # The design name may carry authoring notes (trailing parenthesised note, 「的新調查點」); the string
            # table holds only the on-screen name (ruling F4). Accept the raw name or the name with them stripped.
            stripped_name = re.sub(r"（[^（）]*）\s*$", "", spot["name"]).strip()
            stripped_name = re.sub(r"的新調查點$", "", stripped_name)
            for key, want in ((name_key, spot["name"]), (note_key, None if ys else spot["note"]),
                              (hint_key, spot["hint"] or None)):
                ok = {want, stripped_name} if key == name_key else {want}
                if want and key in strings and strings[key]["zh-TW"] not in ok:
                    warn(f"{key}: zh-TW text differs from the 10-cases 調查點 table")
            lines = [ln for e in ys for ln in sinfo["evidence_lines"].get(e, [])]
            for e in ys:
                if e in yielded:
                    err(f"hotspots: {e} yielded by both {yielded[e]} and {hid}")
                yielded[e] = hid
            i = per_scene_count.get(scene, 0)
            per_scene_count[scene] = i + 1
            hotspots.append({"id": hid, "chapter": c, "scene": scene, "area": 0, "zone": zone, "type": typ,
                             "phase": phase, "yields": ",".join(ys), "lines": ",".join(lines),
                             "nameKey": name_key, "noteKey": "" if ys else note_key,
                             "hintKey": hint_key if spot["hint"] else "", "requires": requires,
                             "revisit": revisit, "auto": auto,
                             "x": 100 + (i % 4) * 280, "y": 140 + (i // 4) * 200, "w": 160, "h": 120,
                             "placeholder": True})
        n_all = len(cases[c]["hotspots"])
        n_ev = sum(1 for sp in cases[c]["hotspots"] if sp["yields"])
        n_cond = sum(1 for h in hotspots if h["chapter"] == c and h["requires"])
        want_all, want_ev, want_insp = cases[c]["hotspotSummary"]
        # The summary sentence counts the conditional spot outside the total ("不計入 22 個").
        if (n_all - n_cond, n_ev - n_cond, n_all - n_ev) != (want_all, want_ev, want_insp):
            err(f"10-cases Ch.{c} 調查點: table has {n_all} rows ({n_ev} with cards, {n_cond} conditional) but the "
                f"summary says {want_all} / {want_ev} / {want_insp}")

    # ---- evidence table
    evidence = []
    for eid in list(ev_ids) + ["G-01", "S-01"] + obs_ids:
        b = base[eid]
        if b["grade"] == "observation":
            # ruling G5: warm-up only (obtain=warmup, in opponents.hand); machine tags = the TAGS row's categories
            evidence.append({
                "id": eid, "chapter": b["chapter"], "usable": "", "grade": "observation",
                "nameKey": f"{eid}_NAME", "descKey": f"{eid}_DESC", "tagsKey": f"{eid}_TAGS",
                "tags": ",".join(b["cats"]), "hiddenTags": "", "grazingTags": "", "policeTags": "",
                "appraise": "none", "appraiseCost": 0, "appraisalKey": "",
                "reason0Key": "", "reason1Key": "", "reason2Key": "", "correct": -1,
                "onBoard": False, "strong": False, "scandal": "scandal" in b["cats"], "motive": False,
                "offChain": False, "required": False, "obtainable": False,
                "refutes": ",".join(refutes_of.get(eid, [])), "golden": "", "obtain": "warmup", "hotspot": "",
                "lines": "",
            })
            continue
        t = tags.get(eid, {"tags": [], "grazing": [], "hidden": [], "police": []})
        if not t["tags"]:
            err(f"evidence {eid}: no tags in {TAG_FILE.name}")
        # Grazing values may sit outside the card's category column (10-cases 標籤值), so compare the
        # non-grazing categories (all categories when every value is grazing, e.g. S-01) with the design.
        firm = [x for x in t["tags"] if x not in t["grazing"]] or t["tags"]
        got_cats = sorted({x.split(":")[0] for x in firm})
        d = cases.get(b["chapter"], {}).get("evidence", {}).get(eid)
        want = sorted({TAG_CATEGORIES.get(x) for x in d["tags"].split("・")} if d else set(b["cats"]))
        if got_cats != want:
            warn(f"evidence {eid}: non-grazing tag categories {got_cats} differ from the design categories {want}")
        is_card = b["grade"] in ("common", "key", "story")
        if is_card:
            keys, correct = reason_order(eid)
        else:
            keys, correct = ["", "", ""], -1
        grade = b["grade"]
        spot_row = next((h for h in hotspots if h["id"] == yielded.get(eid)), None)
        if grade == "golden":
            obtain = "golden"
        elif spot_row and spot_row["phase"] == "postDebate":
            obtain = "afterDebate"  # the spot only appears after the main debate
        elif spot_row and spot_row["revisit"]:
            obtain = "event"  # picked up during the event; the spot only replays and appraises
        elif spot_row:
            obtain = "hotspot"
        else:
            obtain = ""
            err(f"evidence {eid}: no hotspot yields it and no other source is defined")
        usable = "3,12" if eid == "G-01" else str(b["chapter"])
        name_key = {"G-01": "G-01", "S-01": "G-01_SUB"}.get(eid, f"{eid}_NAME")
        if eid == "G-01":
            keys = ["G-01_REASON", "", ""]     # the golden clue's one fixed reason (correct stays -1)
        evidence.append({
            "id": eid, "chapter": b["chapter"], "usable": usable, "grade": grade,
            # G-01_DESC / S-01_DESC (S-01's name stays G-01_SUB)
            "nameKey": name_key, "descKey": f"{eid}_DESC" if is_card or eid in ("G-01", "S-01") else "",
            "tagsKey": f"{eid}_TAGS" if is_card else "",
            "tags": ",".join(t["tags"]), "hiddenTags": ",".join(t["hidden"]), "grazingTags": ",".join(t["grazing"]),
            "policeTags": ",".join(t["police"]),
            "appraise": b["appraisal"], "appraiseCost": APPRAISAL_COST[b["appraisal"]],
            "appraisalKey": sinfo["appraisal_line"].get(eid, ""),
            "reason0Key": keys[0], "reason1Key": keys[1], "reason2Key": keys[2], "correct": correct,
            "onBoard": grade != "story",
            "strong": eid in STRONG, "scandal": "scandal" in b["cats"], "motive": False,
            "offChain": grade == "golden", "required": eid in REQUIRED,
            # Ruling D3: common and key cards are obtainable; story / golden / substitute are not. D2 overrides.
            "obtainable": grade in ("common", "key") and eid not in REQUIRED,
            "refutes": ",".join(refutes_of.get(eid, [])), "golden": GOLDEN_OUT.get(eid, ""),
            "obtain": obtain, "hotspot": yielded.get(eid, ""),
            "lines": ",".join(sinfo["evidence_lines"].get(eid, [])),
        })
        if b["appraisal"] != "none" and not sinfo["appraisal_line"].get(eid):
            warn(f"evidence {eid}: appraisal {b['appraisal']} but no appraisal line in the script")

    # ---- opponents
    early = numbers["early"]
    opponents = []
    for c in CHAPTERS:
        beh = cases[c]["behaviour"]
        gest = parse_gestures(beh.get("小動作預兆", ""))
        nc = numbers["cases"][c]
        if c == 1:
            # 庇護者 weights with the actions Arthur does not use (10-cases Ch.1) set to 0.
            w = list(numbers["weights"]["protector"])
            w[1] = w[3] = 0
            typ, clarity, kind = "protector", [100, 0, 0], "pudding"
        else:
            w = list(numbers["weights"]["culprit"])  # ruling B15
            typ, clarity, kind = "culprit", early["clarity"], "main"
        speaker = {1: "SPK_ARTHUR", 2: "SPK_FITCH", 3: "SPK_PIERCE"}[c]
        opponents.append({
            "id": f"{ch_key(c)}_MAIN", "chapter": c, "kind": kind, "speaker": speaker, "type": typ,
            "hp": nc["hp"], "playerHp": 0 if c == 1 else early["playerHp"], "noDamage": c == 1,
            "nodeCap": nc["nodeCap"], "damageBase": nc["base"], "damagePerNode": 4 if nc["base"] else 0,
            "rushMul": 1.25, "w_claim": w[0], "w_rush": w[1], "w_reinforce": w[2], "w_trap": w[3],
            "clear": clarity[0], "fuzzy": clarity[1], "disguise": clarity[2],
            "rules": parse_rules(beh.get("適用行為規則", "")), "ruleBias": 80, "mirror": False,
            "gestureAssert": gesture_key(c, "assert") if "assert" in gest else "",
            "gestureRush": gesture_key(c, "rush") if "rush" in gest else "",
            "gestureReinforce": gesture_key(c, "reinforce") if "reinforce" in gest else "",
            "gestureTrap": gesture_key(c, "trap") if "trap" in gest else "",
            "playerActions": "solid,rebut,observe" if c == 1 else "solid,sophistry,rebut,observe",
            "tail": "" if c == 1 else "scorched", "tailNode": "" if c == 1 else node_id(c, "tail", 1),
            # Ruling D15: Ch.1 needs 2 contradictions by the end of round 3 and the break by the end of round 6.
            "roundLimit": 6 if c == 1 else 0, "contraTarget": 2 if c == 1 else 0,
            "contraDeadline": 3 if c == 1 else 0, "mistakeLimit": 0,
            "hand": "", "handPerMissed": 0 if c == 1 else 1, "hpPerMissed": 0 if c == 1 else 10,
        })
        for act, zh in gest.items():
            key = gesture_key(c, act)
            if key not in strings:
                err(f"gesture {key}: not in the localization package")
            elif strings[key]["zh-TW"] != zh:
                warn(f"gesture {key}: localization zh {strings[key]['zh-TW']!r} differs from 10-cases {zh!r}")
        if c in WARMUP:
            opponents.append({
                "id": f"{ch_key(c)}_WARMUP", "chapter": c, "kind": "warmup", "speaker": "SPK_INSPECTOR_BASKERVILLE",
                "type": "", "hp": 0, "playerHp": 0, "noDamage": True, "nodeCap": 1, "damageBase": 0,
                "damagePerNode": 0, "rushMul": 1.25, "w_claim": 100, "w_rush": 0, "w_reinforce": 0, "w_trap": 0,
                "clear": 100, "fuzzy": 0, "disguise": 0, "rules": "", "ruleBias": 80, "mirror": False,
                "gestureAssert": "", "gestureRush": "", "gestureReinforce": "", "gestureTrap": "",
                "playerActions": "rebut", "tail": "", "tailNode": "", "roundLimit": 0, "contraTarget": 0,
                "contraDeadline": 0, "mistakeLimit": 3, "hand": ",".join(WARMUP[c]["hand"]), "handPerMissed": 0, "hpPerMissed": 0,
            })

    # ---- papers (ruling D5): one paper per chapter boundary. Main headline and lead are the next chapter's
    # script S01; the sidebar carries the previous case's result (win / notorious / lose).
    papers = []
    side = {c: f"NEWS_SIDE_{c:02d}" for c in CHAPTERS}

    def result_keys(c):
        # (headline, sub) for win / notorious / lose of the case that ended in chapter c. Every _SUB is the
        # result's second line (localization README: "second line / subhead"; the stray 第二版／內文 labels
        # were removed from the text on 2026-11-06).
        def sub(key):
            return key if key in strings else ""
        if f"NEWS_{c:02d}_WIN" in strings:
            return [(f"NEWS_{c:02d}_{x}", sub(f"NEWS_{c:02d}_{x}_SUB")) for x in ("WIN", "NOTO", "LOSE")]
        k = f"NEWS_{c:02d}_END"  # a single version fills all three slots
        return [(k, sub(f"{k}_SUB"))] * 3

    def paper(pid, c, kind, group, result_ch, head, sub, body, side_key, ad, res):
        row = {"id": pid, "chapter": c, "kind": kind, "group": group, "resultChapter": result_ch,
               "mastKey": "UI_PAPER_MAST", "pictureId": f"ch{c:02d}", "headlineKey": head, "subKey": sub,
               "bodyKey": body, "page2HeadKey": "", "page2BodyKey": "", "sideKey": side_key, "adKey": ad,
               "datelineKey": "", "pages": 2, "addenda": False}
        for name, (hk, sk) in zip(("Win", "Noto", "Lose"), res):
            row[f"side{name}Key"] = hk
            row[f"side{name}SubKey"] = sk
        papers.append(row)

    no_result = [("", "")] * 3
    for c in CHAPTERS:
        body = next((s["id"] for s in script if s["chapter"] == c and s["scene"] == "S01" and s["seq"] == 3), "")
        if c == 1:
            # No previous case: the side column is the opening city news NEWS_00_OPEN (01-systems 3.3), the
            # result strip is empty, and NEWS_00_OPEN_SUB (the room-to-let notice) is the advert.
            side_key, ad, res = "NEWS_00_OPEN", "NEWS_00_OPEN_SUB", no_result
        else:
            side_key, ad, res = side[c - 1], "", result_keys(c - 1)
        paper(f"{ch_key(c)}_OPEN", c, "open", f"{ch_key(c)}_OPEN", c - 1, f"HEAD_{ch_key(c)}",
              f"HEAD_{ch_key(c)}_SUB", body, side_key, ad, res)
    # Ruling E1: the prototype ends with the Ch.4 opening merged paper (HEAD_CH04 / _SUB and the Ch.4 S01 lead,
    # Ch.3's result in the sidebar), then a 「待續」 card. Ch.4 itself is out of scope.
    last = CHAPTERS[-1]
    nxt = ch_key(last + 1)
    paper(f"{nxt}_OPEN", last + 1, "open", f"{nxt}_OPEN", last, f"HEAD_{nxt}", f"HEAD_{nxt}_SUB",
          f"SCR_{nxt}_S01_L003", side[last], "", result_keys(last))

    # The v2 demo D01's opening paper (S01; docs/flows.md §4.14): L001 is 【masthead・date】headline in one line; the
    # headline (HEAD_D01) is the text after the bracket. The dateline is the package's NEWS_D01_DATELINE (design
    # 48be4a6, shared with the S09 papers; E5: no longer cut out of L001's bracket). L002 is the lead. One page: no
    # second-page story, side news or advert, no previous case.
    l001 = strings.get("SCR_D01_S01_L001")
    if l001:
        head = {}
        for lang in LANGS:
            m = re.fullmatch(r"【[^】]+】\s*(.+)", l001[lang])
            if not m:
                err(f"SCR_D01_S01_L001 [{lang}]: not 【masthead】headline: {l001[lang]!r}")
                continue
            head[lang] = m.group(1).strip()
        if len(head) == 2:
            strings["HEAD_D01"] = head
        paper("D01_OPEN", D01_CHAPTER, "open", "D01_OPEN", 0, "HEAD_D01", "", "SCR_D01_S01_L002", "", "", no_result)
        # 4.4: the engraving news_d01_wake (the board's picture id d01_wake), in v1's engraving slot
        papers[-1].update({"pictureId": "d01_wake", "datelineKey": D01_DATELINE, "pages": 1})
    # The v2 demo D01's closing paper (S09, docs/flows.md §4.15): one row per version (decent / normal / ugly = the
    # engine's d1Paper; the step's arg D01_CLOSE is resolved by main to D01_CLOSE_<version>); the headline is the
    # version's 【masthead】headline line without the bracket (HEAD_D01_CLOSE_<VERSION>), the lead the next line; no
    # picture, one page. `addenda`: the paper flow appends the S09 addenda the engine picked (d1EpS09 from index 2).
    for ver, (hl, body) in (("decent", (1, 2)), ("normal", (3, 4)), ("ugly", (5, 6))):
        src = strings.get(f"SCR_D01_S09_L{hl:03d}")
        if not src:
            continue
        head = {}
        for lang in LANGS:
            m = re.fullmatch(r"【[^】]+】\s*(.+)", src[lang])
            if not m:
                err(f"SCR_D01_S09_L{hl:03d} [{lang}]: not 【masthead】headline: {src[lang]!r}")
                continue
            head[lang] = m.group(1).strip()
        if len(head) == 2:
            strings[f"HEAD_D01_CLOSE_{ver.upper()}"] = head
        paper(f"D01_CLOSE_{ver}", D01_CHAPTER, "close", f"D01_CLOSE_{ver}", 0, f"HEAD_D01_CLOSE_{ver.upper()}", "",
              f"SCR_D01_S09_L{body:03d}", "", "", no_result)
        papers[-1].update({"pictureId": "", "datelineKey": D01_DATELINE, "pages": 1, "addenda": True})

    # ---- BGM cues (design staging table; data-schema §14)
    bgm_cues = build_bgm_cues(loc, script, sinfo, papers)
    bgm_cues += build_d01_cues()

    # ---- steps
    steps = []
    for c in CHAPTERS:
        seq = []
        for (sc, scene), meta in sorted(sinfo["scenes"].items()):
            if sc != c or meta["kind"] == "library":
                continue
            k = meta["kind"]
            arg = {"paper": f"{ch_key(c)}_OPEN", "warmup": f"{ch_key(c)}_WARMUP", "debate": f"{ch_key(c)}_MAIN",
                   "investigate": ch_key(c)}.get(k, "")
            seq.append((k, scene, arg, meta["sub"]))
            if k == "investigate":
                seq.append(("board", "", ch_key(c), ""))
        if c == CHAPTERS[-1]:
            seq.append(("paper", "", f"{ch_key(c + 1)}_OPEN", "transition"))  # ruling E1
            seq.append(("end", "", END_CARD_KEY, ""))
        for i, (k, scene, arg, sub) in enumerate(seq):
            steps.append({"id": f"{ch_key(c)}_{i:02d}", "chapter": c, "idx": i, "kind": k, "sub": sub,
                          "scene": scene, "arg": arg})

    for i, (k, scene, arg) in enumerate(D01_STEPS):
        steps.append({"id": f"D01_{i:02d}", "chapter": D01_CHAPTER, "idx": i, "kind": k, "sub": "", "scene": scene,
                      "arg": arg})
    steps.append({"id": "STG_00", "chapter": STAGE_CHAPTER, "idx": 0, "kind": STAGE_KIND, "sub": "", "scene": "",
                  "arg": ",".join(stage_playlist())})
    for i, k, scene, arg in STAGED_STEPS:
        steps.append({"id": f"D01S_{i:02d}", "chapter": STAGED_CHAPTER, "idx": i, "kind": k, "sub": "", "scene": scene,
                      "arg": arg})

    # ---- chapter titles: CHAP_0n_TITLE from the localization package; fallback: the closing-notes line
    # 「案件名稱：…。」 / "Case name: …."
    for c in CHAPTERS:
        if f"CHAP_{c:02d}_TITLE" in strings:
            continue
        notes_scene = next((sc for (cc, sc), m in sinfo["scenes"].items() if cc == c and m["sub"] == "notes"), None)
        line = f"SCR_{ch_key(c)}_{notes_scene}_L002" if notes_scene else ""
        zh = re.match(r"案件名稱：(.+?)。", strings.get(line, {}).get("zh-TW", ""))
        en = re.match(r"Case name: (.+?)\. ", strings.get(line, {}).get("en", ""))
        if zh and en:
            strings[f"CHAP_{c:02d}_TITLE"] = {"zh-TW": zh.group(1), "en": en.group(1)}
        else:
            err(f"chapter {c}: cannot extract the case title from {line}")

    # ---- chapters
    chapters = []
    for c in CHAPTERS:
        sc = systems["scale"][c]
        chapters.append({
            "id": c, "key": ch_key(c), "titleKey": f"CHAP_{c:02d}_TITLE", "phase": "early",
            "scenes": sc["scenes"], "hotspotsDesign": sc["hotspots"], "commonDesign": sc["common"],
            "keyDesign": sc["key"], "storyDesign": sc["story"], "ticks": sc["ticks"],
            "appraisals": numbers["appraisals"].get(c, sc["appraisals"]),
            "appraisalUnlocked": c >= 2, "assistUnlocked": c >= 2, "sophistry": c >= 2, "sophistryReads": False,
            "states": {1: "", 2: "hachiku"}.get(c, "hachiku,konju,shisshu"),
            "trustShown": c >= 3, "trustDebate": c >= 3, "trustNotoriety": True, "trustDeferred": c == 2,
            "police": c >= 3, "warmup": c in WARMUP, "missToHand": c >= 2,
            "playerHp": early["playerHp"], "breakPct": early["breakPct"], "breakLine": early["breakLine"],
            "breakStrong": 1, "breakChain": 2, "tailPenalty": early["tailPenalty"], "tailRounds": early["tailRounds"],
            "debate": f"{ch_key(c)}_MAIN", "openPaper": f"{ch_key(c)}_OPEN",
            "endPaper": f"{ch_key(c + 1)}_OPEN" if c == CHAPTERS[-1] else "",
            "next": c + 1,
        })

    # ---- difficulty (01-systems 6.1; transcribed, see docs/data-schema.md)
    difficulty = []
    for did, name, desc, v in (
        ("story", "UI_DIFF_STORY", "UI_DIFF_STORY_DESC",
         (1.5, 150, 180, 225, 0.8, 0.5, 12, 25, 12, 5, 15, 30, 40, 1, 2, 3, 20, "portrait", True, True, 4, 0, 0, True, "always", "exact", True, True, "normal")),
        ("standard", "UI_DIFF_NORMAL", "UI_DIFF_NORMAL_DESC",
         (1.0, 100, 120, 150, 1.0, 1.0, 25, 50, 25, 10, 30, 60, 80, 0, 1, 2, 0, "notes", False, True, 0, 0, 0, False, "near", "vague", False, True, "normal")),
        ("master", "UI_DIFF_MASTER", "UI_DIFF_MASTER_DESC",
         (1.0, 100, 120, 150, 1.1, 1.25, 30, 50, 30, 10, 30, 60, 80, 0, 1, 1, 0, "none", False, False, -2, -1, 1, False, "nearDim", "none", False, False, "restricted")),
    ):
        (hpMul, hpE, hpM, hpL, oppMul, claimMul, crit, c10pct, c10min, heal, tailE, tailM, tailL, tailBonus, assists,
         instinct, clearBonus, gestureHint, recommend, estimates, ticks, appr, apprMin, apprUnl, glow, remain,
         repute, retry, save) = v
        difficulty.append({
            "id": did, "nameKey": name, "descKey": desc, "playerHpMul": hpMul, "playerHpEarly": hpE,
            "playerHpMid": hpM, "playerHpLate": hpL, "oppHpMul": oppMul, "claimMul": claimMul, "rushMul": 1.25,
            "trapCrit": crit, "ch10PenaltyPct": c10pct, "ch10PenaltyMin": c10min, "parryCounter": 30,
            "reinforceHealPct": heal, "breakPctEarly": 70, "breakPctMid": 75, "breakPctLate": 80, "shakenRounds": 2,
            "tailWrongEarly": tailE, "tailWrongMid": tailM, "tailWrongLate": tailL, "tailRoundsBonus": tailBonus,
            "assists": assists, "instinct": instinct, "clearBonusPct": clearBonus, "starMark": True,
            "gestureHint": gestureHint, "recommendCell": recommend, "estimates": estimates, "ticksDelta": ticks,
            "appraisalsDelta": appr, "appraisalsMin": apprMin, "appraisalsUnlimited": apprUnl, "hotspotGlow": glow,
            "remainHint": remain, "reputationHint": repute, "retry": retry, "save": save, "trueEnd": True,
            "masterAchievement": did == "master",
        })

    # ---- speakers
    for key, (zh, en) in sinfo["speakers"].items():
        strings[key] = {"zh-TW": zh, "en": en}

    # ---- debate script rows (docs/debate-engine.md §2.4, A-11): ruling G2, Ch.1 R1-R3 follow the tutorial
    # (TUT_01_12/15/17): R1 assert N1 (L003), R2 reinforce N2 (L006), R3 assert N3 (L005), all clear, basis
    # tutorial, scripted (no behaviour-rule memory); R4 on (after a missed break) is the AI. Line ids are the
    # S90 rows of the case's tells (tells.id); the tails are not script rows (the engine plays them itself).
    deb_script = []
    for case, rnd, action, node, line in (("CH01_MAIN", 1, "assert", "CH01_N1", "SCR_CH01_S90_L003"),
                                          ("CH01_MAIN", 2, "reinforce", "CH01_N2", "SCR_CH01_S90_L006"),
                                          ("CH01_MAIN", 3, "assert", "CH01_N3", "SCR_CH01_S90_L005")):
        tell = next((r for r in tells if r["id"] == line), None)
        if tell is None or tell["case"] != case or tell["category"] != "tell" or tell["action"] != action:
            err(f"debScript {case}:{rnd}: {line} is not a {action} tell line of {case}")
        if not any(n["id"] == node and n["case"] == case for n in nodes):
            err(f"debScript {case}:{rnd}: unknown node {node}")
        deb_script.append({"key": f"{case}:{rnd}", "action": action, "lit": node, "scripted": 1, "clarity": "clear",
                           "shown1": action, "shown2": "", "star": "", "starRule": 0, "basis": "tutorial",
                           "lineKey": line})

    # ---- the debate stage (docs/data-schema.md §3.2)
    d1_stage, d1_stage_line, d1_ops = build_stage(strings)
    versions = build_versions(strings, steps)   # after build_stage: its keys are in stage_placeholders.csv

    tables = {"chapters": chapters, "steps": steps, "script": script, "evidence": evidence, "tags": tag_table,
              "hotspots": hotspots,
              "nodes": nodes, "opponents": opponents, "tells": tells, "papers": papers, "difficulty": difficulty,
              "debScript": deb_script, "bgmCues": bgm_cues, "d1Stage": d1_stage, "d1StageLine": d1_stage_line,
              "d1Ops": d1_ops, "versions": versions}
    # the staged debate's drama (docs/data-schema.md §3.4): last, so its strings see every other game string
    d1s_tables, d1s_source, d1s_no_en = build_staged(strings)
    tables.update(d1s_tables)
    # chapter 103's investigation writing (docs/data-schema.md §3.5, docs/flows.md §4.18): thoughts, the reworded
    # private views, the talks (script rows on the vn); last too, so its keys never clash with a game string
    import d1s_inv
    try:
        inv_tables, inv_script, inv_source, _ = d1s_inv.build(strings, STAGE_PEOPLE, STAGING_CHARS)
    except d1s_inv.InvDataError as e:
        err(f"chapter 103 investigation: {e}")
        inv_tables, inv_script, inv_source = {n: [] for n in ("d1sInvThought", "d1sInvView", "d1sTalk")}, [], ""
    script += inv_script
    tables.update(inv_tables)
    if args.check and inv_source and (not d1s_inv.SOURCE.exists()
                                      or d1s_inv.SOURCE.read_bytes() != inv_source.encode("utf-8")):
        err(f"{d1s_inv.SOURCE.relative_to(ROOT).as_posix()} is stale (run uv run tools/build_data.py)")
    import d1s_strings
    if d1s_no_en:
        warn(f"{d1s_strings.SOURCE.name}: scene rows without English (zh-TW used): {', '.join(d1s_no_en)}")
    if args.check and d1s_source and (not d1s_strings.SOURCE.exists()
                                      or d1s_strings.SOURCE.read_bytes() != d1s_source.encode("utf-8")):
        err(f"{d1s_strings.SOURCE.relative_to(ROOT).as_posix()} is stale (run uv run tools/build_data.py)")

    validate_templates(strings)
    validate(tables, strings, systems, base)

    for w in warnings:
        print("warning:", w)
    for e in errors:
        print("error:", e)
    if errors:
        print(f"FAILED: {len(errors)} error(s), {len(warnings)} warning(s)")
        return 1

    if not args.check:
        DATA_OUT.mkdir(exist_ok=True)
        STRINGS_OUT.mkdir(exist_ok=True)
        d1s_strings.SOURCE.parent.mkdir(parents=True, exist_ok=True)
        d1s_strings.SOURCE.write_bytes(d1s_source.encode("utf-8"))
        d1s_inv.SOURCE.write_bytes(inv_source.encode("utf-8"))
        for name, rows in tables.items():
            write_table(DATA_OUT / f"{name}.json", rows)
        for lang in LANGS:
            write_strings(STRINGS_OUT / f"{lang}.csv", strings, lang)
        sync_ui_strings(strings)
    for name, rows in tables.items():
        print(f"{'checked' if args.check else 'wrote'} data/{name}.json: {len(rows)} rows")
    print(f"{'checked' if args.check else 'wrote'} strings/zh-TW.csv, strings/en.csv: {len(strings)} keys")
    print(f"OK: 0 errors, {len(warnings)} warning(s)")
    return 0


# ---------------------------------------------------------------- validation

KEY_COLUMNS = {
    "chapters": ["titleKey"], "script": ["text", "speaker"], "evidence": ["nameKey", "descKey", "tagsKey", "appraisalKey", "reason0Key", "reason1Key", "reason2Key"],
    "nodes": ["textKey"], "opponents": ["speaker", "gestureAssert", "gestureRush", "gestureReinforce", "gestureTrap"],
    "tells": ["text", "speaker", "gesture"], "papers": ["mastKey", "datelineKey", "headlineKey", "subKey", "bodyKey", "page2HeadKey", "page2BodyKey", "sideKey", "adKey",
               "sideWinKey", "sideWinSubKey", "sideNotoKey", "sideNotoSubKey", "sideLoseKey", "sideLoseSubKey"],
    "difficulty": ["nameKey", "descKey"], "tags": ["nameKey"], "hotspots": ["nameKey", "noteKey", "hintKey"],
    "d1Stage": ["who", "text", "textShow", "cardNo", "cardTitle"], "d1StageLine": ["key"],
    "d1Ops": ["stage", "title", "t1", "t2", "t3", "t4", "tNote", "b1", "b2", "b3", "b4", "bNote", "host", "tell", "op",
              "result"],
    "versions": ["titleKey", "noteKey"],
    "d1sScene": ["nextKey"], "d1sSceneRow": ["who", "text", "cardNo", "cardTitle"], "d1sSceneReplace": ["text"],
    "d1sSceneEntryReason": ["answerKey"], "d1sSceneEntryCard": ["key"],
    "d1sInvThought": ["text"], "d1sInvView": ["label"], "d1sTalk": ["who", "rep"],
}
# Engravings the paper board knows (ui#paper.picture; docs/ui-contracts.md paper). "" = no picture.
PAPER_PICTURES = {"", "ch01", "ch02", "ch03", "ch04", "d01_wake"}   # d01_wake: the D01 opening paper (4.4)
LIST_KEY_COLUMNS = {"hotspots": ["lines"], "evidence": ["lines"]}
EVIDENCE_REF_COLUMNS = {"hotspots": ["yields"], "nodes": ["refutedBy"], "opponents": ["hand"], "script": ["evidence"]}


# Strings with named placeholders that the flows fill with atrium.textf (XTAtrium 08 §8.1.4) -> the placeholder names
# they fill (tools/gen_flows.py, tools/gen_debui.py). A placeholder the flow does not fill would show as nothing, so
# each language's text may use only these. The debate's result line (flowEvLine) fills {name} (the opponent) and {n}.
TEXTF_SPK = ("MSG_DEB_TRAP_MISS", "MSG_DEB_SLIP", "MSG_DEB_TRAP_EXPOSED", "MSG_DEB_SHAKEN", "MSG_DEB_REINFORCE",
             "MSG_TAIL_START", "MSG_TAIL_SECOND", "MSG_TAIL_TIMEOUT", "MSG_WARMUP_FAIL")
TEXTF_KEYS = {
    "UI_DEB_ROUND": {"n"}, "UI_CH1_CONTRA": {"n", "r"}, "UI_WARMUP_MISS": {"n"}, "UI_DEB_TELL_LIKELY": {"n"},
    "UI_DEB_TELL_BASIS_RULE": {"n"}, "STAMP_HACHIKU_SUB": {"n"}, "UI_DEB_COUNTER_PREVIEW": {"base", "n", "dmg"},
    "UI_DEB_COUNTER_PREVIEW_RUSH": {"base", "n", "dmg"}, "UI_DEB_LOCK_SUMMARY_ATK": {"action", "node", "cards"},
    "UI_DEB_LOCK_SUMMARY_PARRY": {"node", "card"}, "MSG_CH1_CONTRA": {"name", "n"}, "MSG_DEB_PARRY": {"name", "n"},
    "MSG_TAIL_WRONG": {"name", "n"}, **{k: {"name", "n"} for k in TEXTF_SPK},
    "UI_RES_COST_SEIZE": {"name"}, "WARN_BOARD_NOREASON": {"n"}, "WARN_BOARD_UNAPPR": {"n", "left"},
    "MSG_INV_MISSED": {"n"}, "MSG_INV_RESCUE": {"name"}, "WARN_INV_END": {"left"},
    "UI_BOARD_THRESHOLD": {"stage", "condition"}, "UI_DEB_PREVIEW": {"dmg", "mult", "shaken"},
    "UI_DEB_PREVIEW_HACHIKU": {"pct"}, "UI_DEB_PREVIEW_VS": {"action", "result"}, "UI_RES_READS": {"hit", "total"},
    "UI_NOTES_LOG_ROW": {"n", "tell", "mine", "theirs", "result"}, "UI_NOTES_RULE_COUNT": {"n"},
    "UI_DEB_TELL_CANDIDATES": {"a", "b"}, "UI_SET_RES_CURRENT": {"w", "h"},
}
# The M4c pipeline wrote these templates filled in as `<KEY>__<values>` keys; the UI project's tables still hold them.
STALE_EXPANDED = set(TEXTF_KEYS) | {"MSG_DEB_SHAKEN_END"}
# Keys an earlier build generated that the localization no longer produces; the UI project's tables drop them.
# SPK_BASKERVILLE: the M5c speaker of S04 F001/F002 (speaker_en "Baskerville"; ruling G6: now Inspector Baskerville).
STALE_KEYS = {"SPK_BASKERVILLE"}
PLACEHOLDER = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)(?::\d+)?\}")


def validate_templates(strings: dict) -> None:
    for key, names in TEXTF_KEYS.items():
        if key not in strings:
            err(f"template {key} is missing from the string tables")
            continue
        for lang, text in strings[key].items():
            extra = set(PLACEHOLDER.findall(text.replace("{{", "").replace("}}", ""))) - names
            if extra:
                err(f"template {key}: placeholder(s) {sorted(extra)} in {text!r} ({lang}) are not filled by the flows")


def validate(tables: dict, strings: dict, systems: dict, base: dict) -> None:
    for name, rows in tables.items():
        if not re.fullmatch(r"[a-z][A-Za-z0-9]*", name):
            err(f"table name {name!r} is not [a-z][A-Za-z0-9]*")
        if not rows:
            continue
        cols = list(rows[0].keys())
        for i, row in enumerate(rows):
            if list(row.keys()) != cols:
                err(f"{name}[{i}]: columns differ from row 0")
            for k, v in row.items():
                if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", k):
                    err(f"{name}: bad column name {k!r}")
                if v is None or not isinstance(v, (str, int, float, bool)):
                    err(f"{name}[{i}].{k}: value {v!r} is not number/bool/string")
        for k in cols:
            types = {type(r[k]) for r in rows}
            if len(types - {int, float}) > 1 or (types & {str, bool} and len(types) > 1):
                err(f"{name}.{k}: mixed value types {sorted(t.__name__ for t in types)}")
        ids = [r["id"] for r in rows if "id" in r]
        if len(ids) != len(set(ids)):
            err(f"{name}: duplicate ids")

    def need_key(table, col, key):
        if not key:
            return
        for lang in LANGS:
            if key not in strings or lang not in strings[key]:
                err(f"{table}.{col}: key {key!r} missing in {lang}")
                return

    for table, cols in KEY_COLUMNS.items():
        for row in tables[table]:
            for col in cols:
                need_key(table, col, row[col])
    for table, cols in LIST_KEY_COLUMNS.items():
        for row in tables[table]:
            for col in cols:
                for key in filter(None, row[col].split(",")):
                    need_key(table, col, key)

    ev_ids = {r["id"] for r in tables["evidence"]}
    node_ids = {r["id"] for r in tables["nodes"]}
    for table, cols in EVIDENCE_REF_COLUMNS.items():
        for row in tables[table]:
            for col in cols:
                for e in filter(None, row[col].split(",")):
                    if e not in ev_ids:
                        err(f"{table}.{col}: unknown evidence id {e!r} (row {row.get('id')})")
    for row in tables["evidence"]:
        for n in filter(None, row["refutes"].split(",")):
            if n not in node_ids:
                err(f"evidence.refutes: unknown node {n!r}")
        if row["golden"] and row["golden"] not in ev_ids:
            err(f"evidence.golden: unknown evidence {row['golden']!r}")
        if row["hotspot"] and row["hotspot"] not in {h["id"] for h in tables["hotspots"]}:
            err(f"evidence.hotspot: unknown hotspot {row['hotspot']!r}")
        for col in ("tags", "hiddenTags", "grazingTags", "policeTags"):
            for t in filter(None, row[col].split(",")):
                if t.split(":")[0] not in CATEGORY_IDS:
                    err(f"evidence {row['id']}.{col}: unknown tag category in {t!r}")
        all_tags = set(filter(None, row["tags"].split(",")))
        for col in ("hiddenTags", "grazingTags"):
            if not set(filter(None, row[col].split(","))) <= all_tags:
                err(f"evidence {row['id']}.{col}: not a subset of tags")
        if not set(filter(None, row["policeTags"].split(","))) <= set(filter(None, row["hiddenTags"].split(","))):
            err(f"evidence {row['id']}.policeTags: not a subset of hiddenTags")
        if row["hiddenTags"] and row["appraise"] == "none":
            err(f"evidence {row['id']}: hidden tags on a card that cannot be appraised")
    for row in tables["nodes"]:
        for t in filter(None, row["tags"].split(",")):
            if t.split(":")[0] not in CATEGORY_IDS:
                err(f"node {row['id']}: unknown tag category in {t!r}")
    for row in tables["script"]:
        if row["node"] and row["node"] not in node_ids:
            err(f"script {row['id']}: unknown node {row['node']!r}")
    for row in tables["opponents"]:
        if row["tailNode"] and row["tailNode"] not in node_ids:
            err(f"opponents {row['id']}: unknown tail node")
    # Rulings D2 / D3: required cards exist, are common or key, come from a hotspot, and are never obtainable.
    ev_by_id = {r["id"]: r for r in tables["evidence"]}
    for e in sorted(REQUIRED):
        r = ev_by_id.get(e)
        if r is None:
            err(f"required evidence {e}: not in the evidence table")
            continue
        if not r["required"] or r["obtainable"]:
            err(f"evidence {e}: must be required=true and obtainable=false (rulings D2, D3)")
        if r["grade"] not in ("common", "key") or r["obtain"] not in ("hotspot", "event"):
            err(f"evidence {e}: a required card must be common/key and obtained from a hotspot or the event")
    # Ruling G5: an observation card exists only in a warm-up: in that warm-up's hand, on no board, refuting
    # nothing, with its retort line (cue wrong:<card>).
    hands = {e for o in tables["opponents"] if o["kind"] == "warmup" for e in o["hand"].split(",") if e}
    for r in tables["evidence"]:
        if r["grade"] != "observation":
            if r["obtain"] == "warmup":
                err(f"evidence {r['id']}: obtain=warmup is for observation cards only")
            continue
        if r["usable"] or r["onBoard"] or r["refutes"] or r["obtain"] != "warmup" or r["id"] not in hands:
            err(f"evidence {r['id']}: an observation card must be usable nowhere, off the board, refute nothing, "
                f"obtain=warmup and be in a warm-up hand (ruling G5)")
        retort = next((s for s in tables["script"] if s["cue"] == f"wrong:{r['id']}"), None)
        if retort is None:
            err(f"evidence {r['id']}: no retort line (script cue wrong:{r['id']}, ruling G5)")
    for r in tables["evidence"]:
        if r["required"] and r["id"] not in REQUIRED:
            err(f"evidence {r['id']}: required but not in REQUIRED (ruling D2)")
        if r["obtainable"] and r["grade"] not in ("common", "key"):
            err(f"evidence {r['id']}: only common and key cards may be obtainable (ruling D3)")
    opp_ids = {r["id"] for r in tables["opponents"]}
    paper_groups = {r["group"] for r in tables["papers"]}
    for row in tables["steps"]:
        if row["kind"] in ("warmup", "debate") and row["arg"] not in opp_ids:
            err(f"steps {row['id']}: unknown opponent {row['arg']!r}")
        # the D01 closing paper's arg names a group per version (main resolves D01_CLOSE -> D01_CLOSE_<d1Paper>)
        versions = {f"{row['arg']}_{v}" for v in ("decent", "normal", "ugly")}
        if row["kind"] == "paper" and row["arg"] not in paper_groups and not versions <= paper_groups:
            err(f"steps {row['id']}: unknown paper group {row['arg']!r}")
        v1_steps = [r for r in tables["steps"] if r["chapter"] in CHAPTERS]
        if row["kind"] == "end" and (row["arg"] not in strings or row is not v1_steps[-1]):
            err(f"steps {row['id']}: the end card must be the last step and name a string key (ruling E1)")
    # Ruling D5: each chapter starts with exactly one paper step (the S01 front page) and has no other paper
    # step, except the final transition after the last chapter.
    for c in CHAPTERS:
        cs = [r for r in tables["steps"] if r["chapter"] == c]
        n_paper = sum(r["kind"] == "paper" for r in cs)
        if n_paper != (2 if c == CHAPTERS[-1] else 1) or cs[0]["kind"] != "paper" or cs[0]["scene"] != "S01":
            err(f"steps: Ch.{c} must start with exactly one S01 paper step (ruling D5)")
        if any(r["scene"] == "S01" and r["kind"] != "paper" for r in cs):
            err(f"steps: Ch.{c} has a non-paper S01 step (ruling D5)")
    for r in tables["papers"]:
        if r["kind"] == "open" and not r["bodyKey"]:
            err(f"papers {r['id']}: an opening paper needs the S01 lead as bodyKey (ruling D5)")
        if r["pictureId"] not in PAPER_PICTURES:
            err(f"papers {r['id']}: pictureId {r['pictureId']!r} has no engraving in ui#paper (ui-contracts paper)")
        if bool(r["page2HeadKey"]) != bool(r["page2BodyKey"]):
            err(f"papers {r['id']}: page2HeadKey and page2BodyKey are set together")
    for key, v in strings.items():
        for lang in LANGS:
            if lang not in v or not isinstance(v[lang], str):
                err(f"strings: {key} has no {lang} text")

    # ---- hotspots: placeholder rectangles stay on the 1280x720 screen and do not overlap within a scene
    for h in tables["hotspots"]:
        if h["phase"] not in HOTSPOT_PHASES:
            err(f"hotspots {h['id']}: unknown phase {h['phase']!r}")
        if h["auto"] and (h["phase"] != "postDebate" or not h["yields"] or h["requires"] or h["revisit"]):
            err(f"hotspots {h['id']}: auto needs phase=postDebate, a yielded card, no requires and no revisit")
        if h["requires"] and not re.fullmatch(r"missing:[A-Z]-\d\d", h["requires"]):
            err(f"hotspots {h['id']}: bad requires {h['requires']!r}")
        if not (0 <= h["x"] and h["x"] + h["w"] <= SCREEN_W and 0 <= h["y"] and h["y"] + h["h"] <= SCREEN_H):
            err(f"hotspots {h['id']}: rectangle leaves the {SCREEN_W}x{SCREEN_H} screen")
    for i, a in enumerate(tables["hotspots"]):
        for b in tables["hotspots"][i + 1:]:
            if (a["chapter"], a["scene"]) == (b["chapter"], b["scene"]) and a["x"] < b["x"] + b["w"] \
                    and b["x"] < a["x"] + a["w"] and a["y"] < b["y"] + b["h"] and b["y"] < a["y"] + a["h"]:
                err(f"hotspots {a['id']} and {b['id']}: placeholder rectangles overlap")

    # ---- design counts (01-systems 1.3): warnings only
    for c in CHAPTERS:
        d = systems["scale"][c]
        ev = [r for r in tables["evidence"] if r["chapter"] == c and r["grade"] in ("common", "key", "story")]
        got = {
            "scenes": len({h["scene"] for h in tables["hotspots"] if h["chapter"] == c}),
            "hotspots": len([h for h in tables["hotspots"] if h["chapter"] == c and not h["requires"]]),
            "common": sum(r["grade"] == "common" for r in ev), "key": sum(r["grade"] == "key" for r in ev),
            "story": sum(r["grade"] == "story" for r in ev),
        }
        for k, v in got.items():
            if v != d[k]:
                warn(f"Ch.{c} count mismatch vs 01-systems 1.3: {k} = {v}, design {d[k]}")
        hs = got["hotspots"]
        # Auto-granted spots (ruling F3) cost no tick, so they are not part of the ratio (ruling F1).
        tickable = len([h for h in tables["hotspots"] if h["chapter"] == c and not h["requires"] and not h["auto"]])
        if d["ticks"] > 0 and tickable:
            ratio = d["ticks"] / tickable
            if not 0.65 <= ratio <= 0.75:
                warn(f"Ch.{c}: ticks/tickable hotspots = {d['ticks']}/{tickable} = {ratio:.2f}, design wants about 0.65-0.75 (01-systems 1.3)")
        inspect = sum(h["type"] == "inspect" for h in tables["hotspots"] if h["chapter"] == c and not h["requires"])
        if hs:
            warn(f"Ch.{c}: {inspect}/{hs} hotspots are inspect-only ({inspect * 100 // hs}%; 01-systems 1.2 expects about 40%)") if abs(inspect * 100 - 40 * hs) > 10 * hs else None
        nodes = [n for n in tables["nodes"] if n["chapter"] == c and n["kind"] == "claim"]
        cap = next(o["nodeCap"] for o in tables["opponents"] if o["id"] == f"{ch_key(c)}_MAIN")
        if len(nodes) < cap:
            warn(f"Ch.{c}: {len(nodes)} claim nodes < node cap {cap}")


# ---------------------------------------------------------------- writers

def write_table(path: Path, rows: list[dict]) -> None:
    body = ",\n".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in rows)
    path.write_text("[\n" + body + "\n]\n" if rows else "[]\n", encoding="utf-8", newline="\n")


def write_strings(path: Path, strings: dict, lang: str) -> None:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n", quoting=csv.QUOTE_MINIMAL)
    w.writerow(["key", "text"])
    for key in sorted(strings):
        w.writerow([key, strings[key][lang]])
    path.write_text(buf.getvalue(), encoding="utf-8", newline="\n")


UI_STRINGS_OUT = ROOT / "ui" / "project" / "shared" / "strings"


def sync_ui_strings(strings: dict) -> None:
    """The UI project's string tables = the game's string tables (one source).

    Keys that exist only in the UI project (added by a UI pass before the
    localization package had them) are kept and reported, so nothing is lost.
    """
    if not UI_STRINGS_OUT.is_dir():
        return
    merged = {k: dict(v) for k, v in strings.items()}
    ui_only: set[str] = set()
    for lang in LANGS:
        f = UI_STRINGS_OUT / f"{lang}.csv"
        if not f.exists():
            continue
        rows = list(csv.reader(io.StringIO(f.read_text(encoding="utf-8-sig"))))
        for row in rows[1:] if rows and rows[0][:2] == ["key", "text"] else rows:
            if len(row) >= 2 and row[0] and row[0] not in strings:
                if row[0].split("__")[0] in STALE_EXPANDED and "__" in row[0]:
                    continue   # an expanded template key of M4c (atrium.textf fills the canonical key now)
                if row[0] in STALE_KEYS:
                    continue
                merged.setdefault(row[0], {l: "" for l in LANGS})[lang] = row[1]
                ui_only.add(row[0])
    for lang in LANGS:
        write_strings(UI_STRINGS_OUT / f"{lang}.csv", merged, lang)
    if ui_only:
        print("warning: UI-only string keys (add them to the localization):", ", ".join(sorted(ui_only)))
    print(f"wrote ui/project/shared/strings: {len(merged)} keys")


if __name__ == "__main__":
    sys.exit(main())
