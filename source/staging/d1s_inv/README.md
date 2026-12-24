# Chapter 103 investigation writing (design copies)

Byte copies of the design repo's `v2/demo/` tables at commit **d8d2fa0** (branch `v2`), the spec
`v2/24_investigation_talk.md` of the same commit:

| File | What |
|---|---|
| `investigation_reactions.csv` | Sherefox's thought after a clue or a hotspot (`when`: 發現時 / 鑑定 Axx 之後 / 有筆記 PNx 時 / 有觀察 OBS… 時) |
| `investigation_views.csv` | the private views reworded as her guesses (`new_view_text`) |
| `talk_scenes.csv` | the seven talks, one row per line (the debate scene files' columns) |
| `talk_index.csv` | each talk's hotspot, location, what it gives, the repeat line |

Do not edit them: refresh the copies (`git cat-file blob <commit>:v2/demo/<file>`), update the commit above and run
`uv run tools/build_data.py`. `tools/d1s_inv.py` reads them (zh-TW only; the English drafts are
`source/localization/d01s/inv_en_drafts.csv`) and writes `source/localization/d01s/strings_d01s_inv.csv`, the tables
`data/d1sInvThought.json`, `data/d1sInvView.json`, `data/d1sTalk.json` and the talks' rows of `data/script.json`.
See `docs/data-schema.md` §3.5 and `docs/flows.md` §4.18.
