# D01 staged debate: drama tables (copies)

Byte-identical copies of design repo files. Do not edit: a new delivery replaces the files and this commit line.
Read by `ref/src/sherefox_ref/v2/drama.py`, which fails loudly on anything outside the fixed vocabulary
(docs/debate-drama-v2.md).

Since design commit **0bbc7af** (16.14, stages are not announced to the player): `method_scenes.csv`,
`act1_scenes.csv`, `final_scenes.csv`, `scene_index.csv`, `scenes_en.csv`, `acts_strings.csv` and
`ui_strings_d01.csv` are that commit's (the three title cards deleted, the other line numbers unchanged, so those
scenes start at line 2; the host asks the next question instead of announcing it; `method_press` / `act1_press` on the
new event `stage_last_round`; the keystone and chain-ready lines and the UI strings reworded). Every other file is
still d5a9646's (`scene_line_conditions.csv`, `scene_line_swaps.csv`, `entry_scenes.csv`, `act3_scenes.csv`,
`ending_scenes.csv`, `bridge_scenes.csv`; they are the same at 0bbc7af).

Since design commit **ca69901** (the police van replaces the 16-round counter): `scene_index.csv`, `scenes_en.csv`
and `ending_scenes.csv` are that commit's (`van_near` on `rounds_left_4`, `van_here` on `rounds_left_1`); every other
file of this folder is the same at ca69901 as listed above.

Since design commit **970cdc1** (Arthur's break-ready advice, the final topic, the result label; Cedric lit when he
speaks): `acts_strings.csv` and `ui_strings_d01.csv` are eb46710's (the same at 970cdc1: `SYS_D01_SEG_CHAIN_READY`
reworded in 17da467; `UI_V2_SEG_BREAK_READY` new, `UI_V2_SEG_D01_TOPIC_3` and `UI_V2_GRADE_LABEL` changed in
fce5c6a / eb46710), `act1_scenes.csv`, `ending_scenes.csv`, `final_scenes.csv` and `scenes_en.csv` are 970cdc1's
(`act1_open` line 6, `act1_win_cut` line 7 and `timeout_win` line 3 light `spot_r`; `any_07` line 6 reworded). Every
other file of this folder is the same at 970cdc1 as listed above.

| File | Source |
| --- | --- |
| scene_index.csv, scene_line_conditions.csv, scene_line_swaps.csv | v2/demo/ |
| entry_scenes.csv, method_scenes.csv, act1_scenes.csv, act3_scenes.csv, final_scenes.csv, ending_scenes.csv, bridge_scenes.csv | v2/demo/ |
| scenes_en.csv, acts_strings.csv | v2/demo/ |
| ui_strings_d01.csv | localization/d01/ui_strings_d01.csv (same file as source/localization/d01/ui_strings_d01.csv) |

bridge_scenes.csv (`search_permit`) is not a debate scene: it is copied with the others and checked, not indexed.
