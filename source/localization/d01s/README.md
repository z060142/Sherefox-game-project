# Staged D01 debate strings (generated)

`strings_d01s.csv` is written by `uv run tools/build_data.py` from the design copies in `ref/data/d01s_drama/`
(`acts_strings.csv`, `ui_strings_d01.csv`, the scene files, `scenes_en.csv`) through `tools/d1s_strings.py`. Do not
edit it: refresh the copies and rebuild. `--check` fails when it is stale.

Rows by `source`: `ui` (`UI_V2_SEG_*` / `SYS_D01_SEG_*` the game lacks), `acts` (new acts_strings.csv ids), `override`
(`D1S_<id>`: the staged text of an id the game has with another text; the original key is unchanged), `scene`
(`SCN_D01S_<scene>_<line>`: a scene row without an existing_id), `card` (`..._NO` / `..._TITLE` of a title card).
See `docs/data-schema.md` §3.4.
