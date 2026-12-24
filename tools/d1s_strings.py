"""The staged D01 debate's strings (d01s; docs/debate-drama-v2.md §1 「同名字串」, docs/data-schema.md §3.4).

One helper for every generator that names a staged string, so they all resolve an id the same way:

* ``staged_key(id)``: the string key the staged debate shows for a design id: ``D1S_<id>`` when acts_strings.csv
  gives the id another text than the game already has (a *staged override*; the original key keeps its text for the
  unstaged debate), else the id itself.
* ``scene_text_key(scene, line)``: the key of a scene row's text: its ``existing_id`` through ``staged_key``, or the
  new line's key ``SCN_D01S_<scene>_<line>``.
* ``build_rows(game)``: the staged string rows (source/localization/d01s/strings_d01s.csv), derived from the copied
  design tables in ref/data/d01s_drama/ through the oracle's own loader (``drama.load``). tools/build_data.py writes
  that file and merges it; refreshing the copies and rebuilding is the whole update. Never edit the file by hand.

Rows (``source`` column):
  ``ui``        a ``UI_V2_SEG_*`` / ``SYS_D01_SEG_*`` row of ui_strings_d01.csv the game does not have;
  ``acts``      an acts_strings.csv id the game does not have, under its own id;
  ``override``  an acts_strings.csv id the game has with another text, under ``D1S_<id>``;
  ``scene``     a scene row without an existing_id: ``SCN_D01S_<scene>_<line>`` (zh-TW from the scene file, English
                from scenes_en.csv; a row without English gets the zh-TW and a note);
  ``card``      a title-card row (fx ``card``) split for the stage's card (d1Stage cardNo / cardTitle):
                ``..._NO`` / ``..._TITLE`` (zh-TW split at the full-width space, English at ``": "``).
"""

from __future__ import annotations

import csv
import io
import sys
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "ref" / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "ref" / "src"))

from sherefox_ref.v2 import drama as D  # noqa: E402

SOURCE = ROOT / "source" / "localization" / "d01s" / "strings_d01s.csv"
COLUMNS = ["ID", "zh-TW", "en", "source", "note"]
OVERRIDE_PREFIX = "D1S_"
SCENE_PREFIX = "SCN_D01S_"
UI_PREFIXES = ("UI_V2_SEG_", "SYS_D01_SEG_")
CARD_FX = "card"
CARD_SEP_ZH = "\u3000"
CARD_SEP_EN = ": "


class StagedStringError(ValueError):
    """The design tables cannot be turned into staged strings (a key clash, a card text without its separator)."""


def scene_key(scene: str, line: int) -> str:
    return f"{SCENE_PREFIX}{scene}_{line}"


def drama():
    return D.load()


def build_rows(game: dict) -> tuple[list[dict], list[str]]:
    """The staged string rows for a game whose strings (before these rows) are `game` (key -> {"zh-TW", "en"}).
    Returns (rows, the scene rows without English as "scene:line")."""
    dr = drama()
    rows: list[dict] = []
    no_en: list[str] = []
    keys: set = set()

    def add(key: str, zh: str, en: str, source: str, note: str = "") -> None:
        if key in keys or key in game:
            raise StagedStringError(f"staged string {key} clashes with a key that exists")
        keys.add(key)
        rows.append({"ID": key, "zh-TW": zh, "en": en, "source": source, "note": note})

    for k, (zh, en) in dr.ui.items():       # (a) ui_strings_d01.csv, file order
        if k.startswith(UI_PREFIXES) and k not in game and k not in dr.strings:
            add(k, zh, en, "ui")
    for k, (zh, en) in dr.strings.items():  # (b) acts_strings.csv, file order
        if k not in game:
            add(k, zh, en, "acts")
        elif (game[k]["zh-TW"], game[k]["en"]) != (zh, en):
            add(OVERRIDE_PREFIX + k, zh, en, "override", f"staged text of {k}")
    for sc, srows in dr.rows.items():       # (c) the scene files' new lines, file order
        for x in srows:
            if x.existing_id:
                continue
            en = x.en
            note = ""
            if not en:
                en, note = x.text, "no English in scenes_en.csv: zh-TW used"
                no_en.append(x.ident)
            key = scene_key(sc, x.line)
            add(key, x.text, en, "scene", note)
            if x.fx == CARD_FX:
                zh_no, sep, zh_title = x.text.partition(CARD_SEP_ZH)
                en_no, sep2, en_title = en.partition(CARD_SEP_EN)
                if not sep or not zh_title or CARD_SEP_ZH in zh_title:
                    raise StagedStringError(f"{x.ident}: a title card's zh-TW is '<number>\u3000<title>': {x.text!r}")
                if not sep2 or not en_title:
                    raise StagedStringError(f"{x.ident}: a title card's English is '<number>: <title>': {en!r}")
                add(key + "_NO", zh_no, en_no, "card")
                add(key + "_TITLE", zh_title, en_title, "card")
    return rows, no_en


def rows_text(rows: list[dict]) -> str:
    """The CSV text of source/localization/d01s/strings_d01s.csv (UTF-8 with BOM like the other sources, LF)."""
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=COLUMNS, lineterminator="\n")
    w.writeheader()
    for r in rows:
        w.writerow(r)
    return "\ufeff" + buf.getvalue()


def read_rows(path: Path = SOURCE) -> list[dict]:
    raw = path.read_bytes().decode("utf-8").lstrip("\ufeff")
    rd = csv.DictReader(io.StringIO(raw, newline=""))
    if rd.fieldnames != COLUMNS:
        raise StagedStringError(f"{path.name}: header {rd.fieldnames} != {COLUMNS}")
    return list(rd)


@lru_cache(maxsize=None)
def overrides() -> frozenset:
    """The design ids that have a staged override (from the built source file)."""
    return frozenset(r["ID"][len(OVERRIDE_PREFIX):] for r in read_rows() if r["source"] == "override")


def staged_key(sid: str, over=None) -> str:
    """The key the staged debate shows for the design string id `sid` ('' stays '')."""
    if not sid:
        return sid
    over = overrides() if over is None else over
    return OVERRIDE_PREFIX + sid if sid in over else sid


def scene_text_key(scene: str, line: int, over=None) -> str:
    """The key of the text of scene row `scene`:`line` (any scene file, the bridge scene included)."""
    rows = drama().rows[scene]
    x = rows[line - 1]
    if x.line != line:
        raise KeyError(f"{scene}:{line}")
    return staged_key(x.existing_id, over) if x.existing_id else scene_key(scene, line)
