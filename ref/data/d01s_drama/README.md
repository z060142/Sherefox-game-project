# D01 staged debate: drama tables (copies)

Byte-identical copies of design repo files at commit **d5a9646** (`v2/demo/` unless noted; since 9d3db8f only
`method_scenes.csv` and `scenes_en.csv` changed: `method_win` row 4 says 妳 instead of 您). Do not edit: a new
delivery replaces the files and this commit line. Read by `ref/src/sherefox_ref/v2/drama.py`, which fails loudly on
anything outside the fixed vocabulary (docs/debate-drama-v2.md).

Exception: `method_scenes.csv`, `act1_scenes.csv` and `scenes_en.csv` are from design commit **c2f76b4** (the
stage title cards: 「第 1 段　翻案」／「第 2 段　指認」, Part 1: Clearing His Name / Part 2: Naming the Culprit /
Final: Proving It); every other file is still d5a9646's.

| File | Source |
| --- | --- |
| scene_index.csv, scene_line_conditions.csv, scene_line_swaps.csv | v2/demo/ |
| entry_scenes.csv, method_scenes.csv, act1_scenes.csv, act3_scenes.csv, final_scenes.csv, ending_scenes.csv, bridge_scenes.csv | v2/demo/ |
| scenes_en.csv, acts_strings.csv | v2/demo/ |
| ui_strings_d01.csv | localization/d01/ui_strings_d01.csv (same file as source/localization/d01/ui_strings_d01.csv since the d5a9646 import) |

bridge_scenes.csv (`search_permit`) is not a debate scene: it is copied with the others and checked, not indexed.
