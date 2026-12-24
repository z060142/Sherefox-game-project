# Tests

Headless playthrough checks for the flows (`docs/flows.md`). They replay recorded title/paper/vn clicks with
`xtatrium run --replay ... --ports` and compare the UI port trace with the data tables (`data/*.json`,
`strings/*.csv`).

## Prerequisites

- The XTAtrium CLI at framework commit 5aad137 or later (AT-046: `atrium.ui.list` field references and
  `atrium.textf`; AT-047: `bare` value arrays; the flows do not compile on older builds): the SDK built with
  `pwsh <XTAtrium>\tools\install-sdk.ps1 -Out <sdk-dir>`, or a Release build of an XTAtrium checkout
  (`dotnet build src\XTAtrium.Headless -c Release`). No location is assumed; see Environment below.
- The packed UI bundle: `xtatrium pack --game .` (after any change under `ui/`).
- AT-036 (`xtatrium compile --game`, framework 4352f29 or later): `check_case.py`, `check_playthrough.py` and
  `check_debate_play.py` first run `xtatrium compile --game <repo root>` (`tests/xt_cli.py` `compile_game`)
  and stop when an endpoint does not resolve. By hand: `xtatrium compile --game .`.
- AT-092 (framework 9a24aad or later): string values in the CLI's line output are escaped (backslash doubled, LF / CR /
  TAB as `\n` / `\r` / `\t`, other control characters as `\u` + 4 hex digits, `\"` in quoted values), one record per
  line. The trace parsers undo it (`check_playthrough.parse_events` / `unescape` / `unquote`; `check_music.trace_lines`;
  `xtatrium trace` values are JSON-quoted) and stop on a line that is not a record.
- The XTFrame converter (`xtframe-import`), only needed to re-import `ui/boards`: the npm package
  `@xtframe/converter-win32-x64` is not published, so install it from a local tarball of the XTFrame distribution:
  `npm install --no-save <path-to-xtframe-converter-win32-x64-0.15.0.tgz>` (the binary is then
  `node_modules\@xtframe\converter-win32-x64\bin\xtframe-import.exe`). It is deliberately not in `package.json`.
- Run every command from the repository root; the game is always given as `.` (a relative path).
- [uv](https://docs.astral.sh/uv/) (`winget install astral-sh.uv` or `pip install uv`); the scripts use the standard
  library only.

Environment (no personal defaults; the checks stop with a message when no CLI is found):

| Variable | Meaning |
|---|---|
| `XTATRIUM_EXE` | the CLI to use; overrides the rest |
| `XTATRIUM_SDK` | the installed SDK directory (holds `xtatrium.exe` and `xtframe/`); used by every check when `XTATRIUM` is not set |
| `XTATRIUM` | an XTAtrium checkout; its `src/XTAtrium.Headless/bin/Release/net10.0/xtatrium.exe` is used |
| `XTATRIUM_XTFRAME_DIR` | the XTFrame runtime directory; default the SDK's `xtframe/`, `<XTATRIUM>/artifacts/xtframe`, or `xtframe/` next to the CLI |

Order: `XTATRIUM_EXE`, then `XTATRIUM_SDK`, then `XTATRIUM`, then `xtatrium` on `PATH`. Localization packages are imported
with `uv run tools/build_data.py --import-localization <dir>` (the design repo's `localization/`,
github.com/z060142/research-prototype-2); the directory is always an argument.

## Run

From the project root:

```
uv run tests/check_playthrough.py
uv run tests/check_playthrough.py --frames <dir>     # also writes title.png, vn_line.png, paper_ch2.png
```

It regenerates the recordings first (`tests/gen_playthrough.py`, from the `steps` and `script` tables), then runs:

| Check | Recording | What it asserts |
|---|---|---|
| data | — | `script.playable` and `script.sceneKey` follow their rules (`docs/data-schema.md` §3); every vn scene of Ch.1-3 has playable rows |
| `ch1_playthrough[zh-TW]`, `[en]` | `ch1_playthrough.atrec` (`--lang en` for the second) | each of Ch.1's 21 playable lines is shown once, in order, with the right text and name plate, while vn is the only visible main screen; the Ch.1 paper shows both pages; the run ends on the Ch.2 opening paper, page 1, with the Ch.1 result strip; nothing on stderr |
| `full_run` | `full_run.atrec` | every line of Ch.1-3 the story shows, in order (the vn scenes, the debate and warmup scenes' opening lines and the warmup's wrap-up, `script.cue`, and the result scenes' lose lines); the four papers (CH01..CH04_OPEN) with every port that has a `papers` column (result strip, side column, advert, picture id); the title's end card (`title.ended`); a click on the card emits `title.end_dismiss` and clears `title.ended` with the title still the only main screen, and the chapter list then starts Ch.3 (its lines again, up to a second end card); Enter on the card dismisses it too, and the Ch.3 entry, clicked again with the same value (AT-040 `.emitted`), then opens the Ch.3 paper, where the run ends |
| `lang_toggle` | `lang_toggle.atrec` | the title's language toggle flips `title.lang_en` (true, false, true); the Ch.1 paper and first line are then in English |

Exit code 0 and a final `ok` line when everything passes; each failure is printed as `FAIL ...`.

`--frames` replays `ch1_playthrough` with `--ui-frames` into `<dir>/_ppm` (about 340 full-size PPM frames, ~1 GB,
deleted afterwards) and converts three of them to PNG.

## Replaying by hand

```
xtatrium run --game . --replay tests/ch1_playthrough.atrec --ticks 447 --ports
xtatrium play --game . --replay tests/ch1_playthrough.atrec
```

The recordings name the game as `.` in their header (`tests/play_harness` for the debate recordings that run against
the harness copy); run from the repository root and pass `--game` with exactly that string, or the CLI warns that the
recording's game differs. The recordings carry no hash checkpoints (they are generated, not
recorded), so give `--ticks` (printed by `uv run tests/gen_playthrough.py`).

## Settings overlay

```
uv run tests/check_settings.py
```

It regenerates `tests/settings.atrec` (`tests/gen_playthrough.py` `settings`) and replays it with `--ports`: the
title's Quit Game emits `title.quit` (a no-op headless; main feeds `atrium.app.quit` from it); the title's Settings
opens the overlay, Esc closes it; on Ch.1's opening paper F1 opens it, Backspace closes it, Esc with no overlay open
opens it and a click on the dimmed screen closes it (the paper stays on page 1); English / 繁體中文 flip the title's
`lang_en` and `settings.lang_sel`, and `settings.current` follows the language; 大字譯名 goes off and on (a click on
On while it is on sends nothing); every `res_options` write is the selected auto option only (`display.native*` are 0
headless). It also checks the game.json `display` block and that the settings surface is modal, right below cutin.

## Title version panel

`uv run tests/check_settings.py` also checks the title's version panel (docs/ui-contracts.md「title：版本選單」). It
regenerates eight recordings (`tests/gen_playthrough.py` `title_menus`): `title_menu.atrec`, `title_menu_debate.atrec`,
`title_menu_trial.atrec`, `title_menu_staged.atrec`, `title_menu_chapter.atrec`, and the same with `_en` (first the title's language toggle, so the panel's rows are written
again in English), and replays each with `--ports` and with `xtatrium trace --signals world.*`:

| Recording | What it asserts |
|---|---|
| (static) | `data/versions.json` has the rows staged, staged_debate, old, old_debate, trial in this order with their chapter, debateOnly and enabled (103/0, 103/1, 101/0, 101/1, 102/0, all enabled); `game.json` registers the table; the imported `ui/project/title/title.xt`: the v2 entry emits `menu_open` and shows `UI_V2_TITLE_ENTRY`, `CHAP_D01_TITLE`, `UI_V2_MENU_VERSIONS`; the panel `#v2menu` is `display=menu_on`, `focus-trap`, Esc closes; `#ver-list` repeats `versions`, a row is `disabled=item(enabled) \| not` and sends `set(version, repeat.index)`, its title and note bind `item(title)` / `item(note)`, the tag `UI_V2_MENU_WIP` is `display=item(enabled) \| not`; no `v2dev` / `stagedev`; the chapter entries, settings, quit and the language toggle are disabled while the panel is open |
| `title_menu`, `title_menu_en` | the rows the panel shows when it opens: the five titles and notes in the language of the moment, enabled true for all five (`_en`: written in zh-TW at start, again in English after the toggle); `menu_on` true after each open, false after 返回, Esc on the panel, Esc on 返回 and the chosen row; the title's emits are exactly the opens, the closes, the chosen `version` (and `lang_toggle`): a click where the v2 entry is and on Ch.1's place outside the panel sends nothing while the panel stays open; a disabled row (none now) never takes the focus; from Enter on the entry the focus goes panel, 返回, rows 0, 1, 2, 3, 4, panel, 返回, row 0 (Tab), row 1 (Down), row 0 (Up), row 1, row 2 (Down); after every close the focus is back on the entry; Enter on `old`: `world.stepRow` changes once, to D01_00, `world.verStart` with it, no `world.d1Dev`; the title is hidden |
| `title_menu_debate`, `_en` | the row `old_debate`: `world.stepRow` -> D01_06 (`d1debate`), `world.d1Dev` true, no `world.verStart` |
| `title_menu_trial`, `_en` | the row `trial`: `world.stepRow` -> STG_00 (`d1show`), `world.verStart` |
| `title_menu_staged`, `_en` | the row `staged_debate` (enabled since the staged screen, docs/flows.md §4.16): `world.stepRow` -> D01S_06 (`d1sdebate`, chapter 103), `world.d1Dev` true (the fixed loadout), no `world.verStart` |
| `title_menu_chapter`, `_en` | the row `staged` (the whole chapter 103, docs/flows.md §4.17): `world.stepRow` -> D01S_00 (`paper`), `world.verStart`, no `world.d1Dev` |

## Investigation area arrows

```
uv run tests/check_nav.py
```

It replays `tests/ch3_warmfail.atrec` (ending in Ch.3's investigation) plus clicks appended in a temporary copy:
▶ twice, then ◀ twice; each must reach its arrow and emit `nav` (+1 / -1). Regression for the area name covering ◀.

## Music and the debate jingles

```
uv run tests/check_music.py
```

It checks the game.json `audio` block against the files under `audio/` and `tools/gen_flows.py` `MUSIC` (loop
points), `flowBgm` (play, fade), the music flow's commands (the crossfade play, the cut's play after a 0.2 s timer,
the stop) and the jingle `sound` nodes; then `data/bgmCues.json` against the design's cue table
(`source/staging/bgm_cues_ch01-03.csv`): every cue reaches a shown line with its track after the fallback and its
fade (the Ch.3 cues past the warm-up and the Ch.4 teaser are only checked here). Then it replays
`tests/ch1_debate.atrec`, `tests/ch2_lose.atrec` and `tests/ch3_warmfail.atrec` with `--trace` (into a temporary
directory that is deleted). The music commands do not reach the trace, so it reads the music flow's own values (located
with `compile --emit ir`). The expected sequence of (track, fade) is derived from the route of each replay (`ROUTES`:
the moments and scenes it passes through) with `bgmCues` and `flowBgm`, and printed; `world.bgm` must follow it tick
by tick, each change must make exactly its commands (cross: one play with a 1.5 s fade-in; cut: a 0.2 s stop, then a
play at full volume 0.2 s later; silence: one stop), and `atrium.music.playing` must follow within two ticks. Ch.1:
BGM01 -> BGM11 (paper) -> BGM02 -> BGM04 (cut, S03 L004) -> BGM05 -> BGM06 -> BGM12 -> BGM11 -> BGM12 (notes) ->
BGM11 (Ch.2 paper) and one `SFX_DEB_WIN`; Ch.2 lost twice: one `SFX_DEB_LOSE` per defeat, the lose lines end in
silence (out); Ch.3 to the investigation: BGM03 at S03, BGM04 (cut) at S03 L003. It takes a few minutes (the traces
are large).

## Investigation and clue board

```
uv run tests/check_case.py
uv run tests/check_case.py --frames <dir>     # also writes inv_ch1/2.png, popup_card.png, evbook.png, board_*.png
```

It regenerates `tests/ch1_case.atrec` and `tests/ch2_case.atrec` (`tests/gen_case.py`), replays each with `--ports`
and `--dump`, and checks the port trace, the JSON written into the list ports (`write ... document.<port>` lines of
the port log; a list port reads back as an empty string) and the collections at the end (`docs/flows.md` §6):

| Recording | Route | What it asserts |
|---|---|---|
| `ch1_case` | Ch.1: all 10 hotspots (one click per reaction line), Sherefox's hint, end (nothing left: no warning); chain E01_01 -> E01_04 and every reason correct; to the debate | hotspot list (10 rows, types, all visited at the end), popup kinds, the reaction lines under the popups (`hotspots.lines`, in order, with their name plates), Ch.1 ticks / appraisals hidden, hint lines (`WARN_INV_END_ZERO` by itself after the last spot, §1.7), `held`, no opponent hand, drawer / slots / links / chain plate, ART_SOLID, `debBoard*` equal to the ref board `fixtures.ch1_board`, no golden clue, the debate step opening on the vn with its pre line |
| `ch2_case` | Ch.2: six evidence spots and one inspect spot (E02_05 missed), E02_01 appraised in the evidence book, Arthur's hint; E02_02 and E02_07 appraised on the board, chain I E02_03 -> E02_02 -> E02_04 (E02_04 wrong reason), E02_06 tried next to E02_04 (bounced), chain II E02_06 -> E02_01 -> E02_07 | ticks 8 -> 1, popup kinds (testimony 3, the missed-cards message 4), the reaction lines, the scene name, hint and remark sequences (ART_TIME_LOW, the cards' appraisal lines `evidence.appraisalKey` on the board and as the evidence book's `remark`, `WARN_INV_END` with `{left}` on the first press of 結束蒐證, ART_SOLID, ART_SOPH_1, ART_INVALID), `MSG_INV_MISSED` with `{n}` = 1, appraisals 3 -> 0, the book's card list, `oppHand` = [E02_05], an invalid link shown before the bounce, final links and chain plates (dmg 32.2 / 28), `debBoard*` equal to the ref board for the same route (`ch2_case` with E02_04's reason wrong), `golden` = [G-01] |

The board clicks go to element positions of the boards; the detail panel's reason rows move with the text above them,
so `gen_case.reason_xy` computes them from the strings (a line-count model of the panel).

## Debate engine

`uv run tests/check_debate.py` regenerates the debate engine (`tools/gen_debate.py`), replays every route of
`tests/debate_routes.py` through the reference model `ref/`, writes the harness project `tests/debate_harness/`
and runs it headless once, then prints PASS / FAIL per route with the first diverging round and field. Options:
`--route NAME` (repeatable), `--keep` (keeps the dump in `tests/debate_harness/out/`), `--verbose`. See
`docs/debate-engine.md` §6.

`uv run tests/check_policy.py` checks the opponent AI (`docs/debate-engine.md` §3.4, §6.2): for every situation it
computes the exact distribution of the reference policy (`ref/` `decide_next`, every choice enumerated with its
probability), runs the harness `tests/policy_harness/` headless with `--seed 1..4` in parallel (4000 decisions per
situation in all), and compares the observed frequencies of every tell outcome, lit node and tell line (|z| <= 4,
outcomes the reference cannot produce must never occur); free-play debates driven by the engine's own decisions are
replayed in `ref/`. It also asserts the hard rules on every decision. Options: `--samples N`, `--seeds K`,
`--verbose` (per-cell table). About 30 s.

## Debates, result and consequences (M4c)

```
uv run tests/check_debate_play.py
```

It regenerates the recordings and the scripted-opponent harness (`tests/gen_debate_play.py`; `tests/play_harness/` is a
generated copy of the game whose `debScript` also plays the opponent moves of the ref routes `ch2_route` and
`ch3_route` (keys `CH02_MAIN:<round>` / `CH03_MAIN:<round>`) — game paths
may not leave the game directory — do not edit it), replays them with `--ports` and `--dump` and checks
(`docs/flows.md` §4.8, §4.9):

| Recording | Route | What it asserts |
|---|---|---|
| `ch1_debate` (game) | `ch1_case`'s board; the opening line; R1 rebut E01_06, R2 solid E01_01 -> E01_04, R3 rebut E01_03 against the G2 script rows; the confession | the reveal pairs, the nodes and statuses shown after each round equal the ref route `ch1_route`; the cut-in sequence equals the ref records (full-screen played -> `big`, stamps, demoted 破竹 3 -> the 破竹 stamp); the contradiction counter; the opening line (`script.cue` pre) before the debate; Arthur's confession (S05 L027-L035, `postWin`) on the vn after it; result win, `ART_RES_CLEAN`, no closing line (already played); the result scene's win lines and the notes; the Ch.2 paper strip |
| `ch2_debate` (`play_harness`) | every evidence spot, three appraisals, the ref board `ch2_board`, the five rounds of `ch2_route` | per round: HP of both sides, nodes, 破竹, 動搖, 尾聲 equal the ref; cut-ins; the opening line; Wolfhart's cup (S05 L041-L042, `postWin`) after the debate; result win / comment / Fitch's line; win lines; the Ch.3 paper shows `NEWS_02_WIN`; E02_08 in `held` (F3), G-01 kept, no costs |
| `ch3_debate` (`play_harness`) | `ch2_debate`'s route (G-01 earned), then Ch.3: paper and vn, the warmup (E03_05), the three scenes (E03_07, E03_04 / E03_03, E03_08 / E03_06; nav with E), E03_02 and E03_04 appraised on the board, the ref board `ch3_board` (G-01 is the ninth drawer card: the drawer is scrolled down with the wheel to reach it), the five rounds of `ch3_route`, the result, the win lines, the notes, the final paper | per round of the Ch.3 debate (from `debate_ticks.json` `ch3_debate_from`): HP, nodes (the tail's second claim T1 included), 破竹, 動搖, 尾聲 equal the ref; cut-ins; the warmup's opening and wrap-up lines; the debate's opening line; the scene names in order; `MSG_INV_MISSED_NONE` after both investigations; result win, `ART_RES_CLEAN`, Pierce's line, trust 3 -> 4; win lines and notes; the final paper shows `NEWS_03_WIN`; G-01 kept, no opponent hand |
| `ch2_lose` (game, seeded AI) | `ch2_case`'s first chain (E02_04 left in the drawer with a wrong reason); R1 sophistry on E02_03 -> E02_02 with 臨場硬接 E02_04, the opponent notes opened (N, its three tabs, Escape); observe every round until the debate is lost; the defeat review (Escape); retry (no opening line); lost again; review; continue | 臨場硬接 offered, its only candidate E02_04 (ref `link_kind`: sophistry), the picker title, the chain E02_03 -> E02_02 -> E02_04 with the new dashed link, R1's damage = ref `chain_damage_breakdown`; the board restored after the retry; two defeat screens (win 0, `ART_RES_LOSE`, retry offered), each after a review (notes, tab 2), the log rows (one a round, R1 misread with its `ART_REVIEW_*` line) agreeing with the result's 讀對預兆 row, the gestures; the cost line (E02_01 seized), the opening line played once, the lose lines, the Ch.3 paper shows `NEWS_02_LOSE`, G-01 removed, no E02_08, the missed card's hand |
| `ch2_tailwrong` (`play_harness`) | `ch2_debate`'s route up to R4 (the break), R5 (the tail) answered with an observe | the tail's result line is `SCR_CH02_S05_L047` (design confirmed; ruling G6: the localization dropped its 「（若尾聲出錯牌）」 author note), not `MSG_TAIL_WRONG` |
| `ch3_warmfail` (game) | Ch.3 from the title: paper, vn, the warmup presenting OBS_CH03_01, OBS_CH03_02, OBS_CH03_01 (ruling G5: three mistakes), up to the investigation | the picker lists the whole hand (E03_05, E03_02, OBS_CH03_01, OBS_CH03_02); three warmup rounds; `MSG_WARMUP_WRONG` three times, each followed by the inspector's retort on the vn (W001, W002, W001: `script.cue` `wrong:<card>`); the failure wrap-up S04 F001-F004 (postLose) instead of L006-L009; `caseMod.trust` −1; the investigation opening with `ART_NO_REPORT` (the case's trust 2) and no E03_01; no observation card in `held`; the music (`--trace`, `world.bgm`: BGM01, BGM11, BGM02, BGM03, BGM04, BGM07, BGM05; the scene cues, `docs/flows.md` §4.10) |
| `ch3_warmone` (game) | the same with OBS_CH03_02, then E03_05 (one mistake) | its retort (W002) after one `MSG_WARMUP_WRONG`, no `MSG_WARMUP_PERFECT`; passed: L006-L009 (postWin), not F001-F004; `caseMod.trust` 0 (A-13: only zero mistakes give +1), so the police report E03_01 is held (trust 3); no observation card in `held`; the same music |

M5c also checks, in `ch1_debate` / `ch2_debate` / `ch3_debate`, the result's 讀對預兆 row (`UI_RES_READS`, hit = the ref
route's reads, `tests/debate_routes.py` `round_read`), in `ch2_debate` the `preview_vs` of every round (the ref
resolution of the locked action against the opponent's actual action; the harness tells are clear), and in
`ch3_debate` the warmup's passed wrap-up (L006-L009, postWin), and that no observation card (OBS_CH03_*) appears outside the warmup's picker (no port write, not in `held`).

Texts the flows fill with `atrium.textf` (the counters, the round, the cost line) are compared with the zh-TW
template filled the same way (`zf()`), not with a pre-expanded key.

The story playthroughs (`check_playthrough.py`) now go through every warmup, debate and result step the shortest
sure way (`gen_debate_play.minimal`: the opening lines, the warmup's first card and its wrap-up lines, observe until
the debate ends, continue, the lose lines), so their line lists include the result scenes' lose branch and the
papers' strips are the lose variants. Their investigations click once per reaction line, press 結束蒐證 twice (the
first press warns) and close the missed-cards message (`gen_case.end`).
`check_debate.py`, `check_policy.py` and `check_playthrough.py` use the CLI of `tests/xt_cli.py` (`XTATRIUM_EXE`,
else the installed SDK, else the `XTATRIUM` checkout).

## v2 demo: the D01 debate screen (M2)

```
uv run tests/check_debate_v2.py                 # the engine against the ref (unchanged by M2)
uv run tests/check_d1_play.py [--shots DIR]
```

`check_d1_play.py` regenerates the recordings (`tests/gen_d1_play.py`) and replays them with `--ports`. Each one starts
at the title's version row `old_debate` (the v2 entry, then that row of its version panel: `gen_d1_play.choose`) and plays the whole D01 debate by clicking the `d1debate` screen (action, evidence, claim,
target, cover, lock, one click per text step of the playback), then (4.4) the ending: S08, the result screen, S09, S10 and S11's back to title
(E8: first a click beside the button and a wait; `check_d1_full` checks S11 is still shown then, with its heading
UI_V2_NEXT_PLACEHOLDER and the button UI_V2_BACK_TITLE; `check_d1_m3` checks the carry confirm box no longer carries
UI_V2_CARRY_LEFT_ASK: S06 L009 already ends with the question).

| Check | Recording | What it asserts |
|---|---|---|
| `route A`, `route A [en]` | `d1_routeA.atrec` on `tests/d1play_harnessA` | ref route A (ch §12.1) with Cedric's moves pinned through the engine's `d1OppAct`／`d1OppCard` test hook (a flow the harness adds): the result screen shows grade 1 and 9 rounds, a win; round 9 was shown; back to title leaves only the title; nothing on stderr |
| `route B`, `route C [en]` | `d1_routeB.atrec`, `d1_routeC.atrec` on `tests/d1play_harnessB`, `C` | ref routes B (talking board, seize his words, he gives up: grade 1, 5 rounds) and C (sophistry, a private matter, the picked-up keys as his last card taken, a second endgame: grade 3, 10 rounds), each with its own loadout |
| `route D` | `d1_routeD.atrec` on `tests/d1play_harnessD` | ref route D (ch §12.4; the harness also swaps in route D's loadout): grade 5, 8 rounds, a loss (Reverse Break, then the last card fails; route D names L1 as the target, no longer on his chain, so no target is clicked: same result) |
| `replay after a win`, `replay after a loss [en]` | `d1_twiceA.atrec`, `d1_twiceD.atrec` on harnesses A, D | v2 demo E6: route A (won) / D (lost) to the end and back to the title, then the version row `old_debate` again: the second debate's first visible tick shows a new debate and its round 1 the engine's |
| `seeded AI (seed 3)` | `d1_bot.atrec` on the game itself | nothing pinned: the engine's AI on the debate seed the UI draws from the run's rng (`check_debate_v2.py` `ui_debate_seed`) against the moves of ref `play.bot` on the same seed; the outcome matches ref |

Since v2 demo 4.3 each recording also clicks S07 L001-L003 on the vn before the debate, clicks the opening step (S07
L004) and clicks the lines after it (L012-L015 after a win, L017-L019 after a loss) before the ending. For the
four routes the check also compares the whole playback step by step with ref `sherefox_ref.v2.lines` (name plate, line
and system line of every step, in order; the opening step; the tell line `hint_who` / `hint` of every round, from
the AI's tell on the debate seed the UI draws), a hand-written sample of the chapter's §12 text for two to four
rounds per route (`CHAPTER_SAMPLE`, `CHAPTER_TELL`: the lines must show in the chapter's order, so a reading that
ref and the game share is still checked against the chapter), and the S07 lines on the vn with their name plates.

E6 (V1): every run also checks the debate screen on its first visible tick (`check_first_tick`, `fresh_ports`): every
d1debate port but the triggers and outputs holds the new debate's initial state (round 1, full credibility on both
sides, empty chains / record / picker, calm gauges, composed, combo and 破竹 0, phase 1, no tell, tell line, playback
line or float); a port without an expected value fails the check.

The harnesses (`tests/d1play_harnessA/` … `D/`, copies of the game; gitignored) are deleted when the check ends, and the
check fails if it leaves anything behind (the temp-leak check below). `--shots DIR` also writes review screenshots in
zh-TW and en (`xtatrium shot`): the claim picker in an ordinary round, a playback line, the 論破 cut-in, the endgame
prompt with the last gasp, the §7.5 round, the result screen after a win and after a loss (4.4).

The four routes also check every round's playback lines (E3, `check_lines`): from the ref's events of the round,
the system lines ch §12.0 calls for among BOTH_REBUT, CUT_EMPTY, MISS_WRONG, TOPPLE_MISS_FACT／WRONG, FOOLED,
FOG_REPEAT, CLASH, LASTCARD_HIT／NOHEAL／REMOVE, ZERO_WIN, KEY_BREAK／NORMAL, DENY_FACT and S07 L005／L006 are shown with
their numbers, none of the others is, and the 斷 stamp shows exactly when the player's combo resets (ruling 7). E7:
also CHAIN_READY / REV_READY ({n}, {issues}), CHAIN_NOBREAK (once), LASTSTAND_OK, DESPERATE_HIT and BLOCKED, and every
round's cut-ins equal ref's (`ref_cutins`: 論破, 動搖, 破竹, 困獸, 失守, 逆論破 and the seals, the endgame cut's 截 too).

```
uv run tests/check_d1_lines.py [--shots DIR]
```

Scripted debates (forced opponent, route A's loadout unless noted, harnesses `tests/d1play_harnessS1` … `S5`, recordings
`tests/d1_lines_S*.atrec`; all deleted at the end) for the lines the routes do not reach, with the same per-round
`check_lines`:

| Check | What it asserts |
|---|---|
| `S1` | 截斷 vs his 反駁 (BOTH_REBUT, no FOOLED), a clash, a 正論 拆台 on his fact (TOPPLE_MISS_FACT −10), a 拆台 that does not break L1 (TOPPLE_MISS_WRONG −5), 打迷糊仗 vs 反駁 twice (FOOLED once, then FOG_REPEAT), a sophistry cut on a fact (DENY_FACT), a 破竹 drop with the combo kept (no 斷) and an exposure with combo 1 (斷); English chosen in the settings overlay before round 4 (lines, round counter, `hachiku_text`, the record's rounds follow); no evidence chosen when a round starts (R4) |
| `S2` | a Break with one crack, his last card taken: LASTCARD_HIT with his recovery and LASTCARD_REMOVE, the debate goes on, then ZERO_WIN on the second zero; the Break round is clicked on `ui#cutin` and `ui#d1debate` while the cut-in plays; grade 3, a win |
| `S3` | both sides stall to round 20: a loss on credibility as ref says, UI_V2_TIME_UP |
| `S4` | E4, a loadout with the talking board: 破竹 held at 3 (HACHIKU_KEEP after the round's last system line, never at 0), 困獸 from round 5 (a sidestep's voided heal says nothing), his last card P05 hits with the recovery voided (LASTCARD_NOHEAL then LASTCARD_CORNERED), then ZERO_WIN |
| `S5` | E4: a cut sealed by last round's sidestep (CUT_SEALED), a sophistry 拆台 on another issue's fact (TOPPLE_MISS_WRONG −5), a sophistry 拆台 that knocks down a fact while he rebuts (DENY_FACT, OPP_REBUT_MISS) |

| `S7` | E7: E05 / E06 left (he holds P06): 承接 03A → 02A (a ↔ pair in the other order) and 02A → 04B, BLOCKED, CUT_D01_03A_L1, 03B and REACT_D01_03B against P06, 05B refuted with the work order (REFUTE_D01_05B, NOW_KNOWN), a 拆台 on P06, CUT_D01_09A_L3, his slip U2 and 抓住他的話 on it (the chain and the public record, opened with R, show `CARD_D01_U2_SHORT`, never `UI_V2_SEIZE`), CHAIN_NOBREAK, a cut into his rebuttal under cover |
| `S8` | E7: route D with A04: REV_READY, then the last stand with 04B on L4: LASTSTAND_OK, her credibility 42 (30%) when round 9 shows, the debate goes on |
| `S9` | E7: 承接 05A → 01C, 11A → 11B, two contradictions (EXCL_D01_01D_05A / 05A_05B catch and sell before REDCRACK), his credibility to 0 without a Break (S07 L006), K1 cut: grade 4; the ending's S10 L008 |
| `S10`, `S11` | E7: the dying gasp hits: her endgame cut fails / she takes it (DESPERATE_HIT), grade 1 |
| `S12`, `S13` | E7: his 強辯 with P07 / P06, 承接 08A → 10A, a 拆台 that knocks L3 down (CARD_D01_L3_DOWN), the endgame cut on P05 (P05_DOWN and the 截 seal); P05 taken with no crack (BEAT_D01_LASTCARD_3) |
| `S14` | E7: route D's last stand with the red-crack 06A: 30% then −10 (32); E8: told in two steps, LASTSTAND_OK at 42, then his catch and her hard sell and REDCRACK at 32 (`RED_LAST`), and 06B's row greyed with UI_V2_CLAIM_VOID |

E7: every scenario's whole playback is also checked step by step against ref, every round's cut-ins (the big words and
seals, `check_d1_play.ref_cutins`), `E7_REACHED` the lines each scenario is there to show, and a scenario that ends has
its S08 / S10 lines checked against ref epilogue. `--shots DIR` writes a TOPPLE_MISS_FACT line (S1), a LASTCARD_HIT
line (S2), and (E7) each newly shown line, the catch node on the chain and in the public record, the last stand's 30%
and the endgame cut's 截 seal, in zh-TW and en.

E8 (design rulings): every round of every scenario (and of the four routes in `check_d1_play`) is checked at its choice
by `check_d1_play.check_e8`: the damage preview `preview_text` (ref `preview.py`), the red crack's cost
`crack_cost_text`, the one-line description `desc_text` of the choice (no pointer moves in a recording: nothing
hovered), the vague tell's line `tell_possible` (★ and UI_V2_TELL_LIKELY on the likelier action), the cover count
`guard_left_text`, the public record's `record_cracks` and every claim row's `note` (UI_V2_CLAIM_RESTATE /
UI_V2_CLAIM_VOID); the cut opener SHF_D01_CUT_OPEN_n is part of the step-by-step playback. `E8_REACHED` keeps the
scenarios reaching each case (a preview, a cost, every description, the stall-repeat warning (S3), a restated row (S9
R8), a void row (S14 R8), a starred and an unstarred vague line, a record with cracks); `HOVER_PROBE` (S1 R2) moves the
pointer (`pm`, `gen_d1_play.Rec.hover`) over 截斷, 拆台, 打迷糊仗 and 援護 and off again, each with its description;
the record is also opened in S9 R9 (three cracks). `--shots DIR` adds each description, the preview with a starred
vague line, the cost, the restated and void rows, the record header, the endgame heading, a cut opener and the red crack
after the last stand.

## v2 demo: every D01 string shown or listed (E7)

```
uv run tests/check_d1_strings.py                       # static: every key referenced or on NOT_DISPLAYED
uv run tests/check_d1_strings.py --coverage DIR [--all]  # which keys the test runs showed
```

Static (no CLI): every key of `source/localization/d01/` is referenced by a flow, a board, a data table (the vn's
playable script rows only; not `data/bgmCues.json`, which only times the music) or a generator's key pattern, or is on `NOT_DISPLAYED` with the reason (design rulings,
templates, headings, class C questions for the design team; `docs/d01-string-coverage.md`). A new string nothing shows,
a listed key that is shown after all, or a listed key that no longer exists fails it. `--coverage DIR`: run the D01
checks with `SHEREFOX_TEXTLOG=DIR` (`check_playthrough.parse_events` then appends every string value of each port
trace to `DIR/<check>.txt`), and this lists per key the checks whose screens showed its text (placeholders as
wildcards) and the referenced keys no check showed.

## v2 demo: re-importing the D01 text (text rewrite)

A new delivery of `script_d01.csv`, `evidence_d01.csv` and `strings_d01.json` (a writer's hand-off or the design repo's
`localization/d01/`; `README.md` and `ui_strings_d01.csv` there are never touched) goes in with one command, no hand
edits:

```
uv run tools/import_d01_text.py DIR [--dry-run]
```

It validates first (the JSON equals the two CSVs; no key removed; every key keeps its placeholders; a new script line
`SCR_D01_Sxx_Lnnn` + one letter, e.g. `L002A`, has a row in `source/staging/staging_d01.csv`), copies the three files
in the repo's formatting (LF, the JSON as `indent=1`), runs `tools/build_data.py` and `tools/gen_flows.py`, the
`--check` of build_data, gen_flows, gen_debate and gen_debate_v2, `xtatrium pack --game .` and
`tests/check_d1_strings.py`. Then run the ref tests (one known old failure, `test_tags`), `check_debate_v2`,
`check_d1_story`, `check_d1_play`, `check_d1_lines`, `check_d1_m3`, `check_d1_full`, `check_d1_fuzz`, `check_music` and
the v1 checks (`check_playthrough`, `check_case`, `check_debate`, `check_debate_play`, `check_nav`, `check_policy`,
`check_settings`): every line expectation comes from the CSVs and the generated tables, so no test needs editing for
new text. A new line only needs its staging row (an inserted line plays after its number: build_data gives it
`seq` = number + letter / 10, and the music cue table carries the scene's cue on to it). Last, the text fit:

```
uv run tests/shots_d1_text.py DIR [--lang zh-TW|en] [--top N] [--boxes a,b] [--list]
```

Not a pass/fail check: for every box that shows D01 text (the vn dialogue and notes boxes, the warm-up's point,
observation cards and dialogue box, the hotspot note's description and Arthur's comment, the evidence list's
description, appraisal result and line, private-view rows, the people notes, the carry screen's rows, Arthur's lines,
first-visit line and confirm box, the debate's speech band, system line, tell / hint boxes, tell card and gesture) it
renders the longest strings that can appear there (`--top`, default 6; every candidate of a small box) by replaying
`tests/d1_m3.atrec` on a copy of the game whose string table puts each candidate in place of a key the box shows
(the carry confirm with every item left behind), and writes `DIR/<lang>/<box>/*.png` and `index.tsv`. Run
`check_d1_m3` first (it regenerates the recording). The claim and card labels are not part of a text rewrite
(`tests/shots_d1_labels.py`); the papers come from `check_d1_story --shots` (S01) and `check_d1_full --shots` (S09).

## v2 demo: the D01 chapter (M3)

```
uv run tests/check_d1_m3.py [--shots DIR]
```

`check_d1_m3.py` regenerates `tests/d1_m3.atrec` (`tests/gen_d1_m3.py`) and replays it with `--ports` in zh-TW and en,
from the title's version row `old` (chapter 101; since M4a through the S01 paper, S02 / S03 and a clean warm-up, `gen_d1_story.py`
`story()`) to the debate's end and (4.4) the ending:

| Check | What it asserts |
|---|---|
| `chapter [zh-TW]`, `[en]` | every hotspot's note (name, description, Arthur's comment, what is taken, the note line; PN3 only once HS04 and HS05 are both seen), all six places done; the evidence list (13 items), A01 and A04 appraised (result, Arthur's line, the count runs out, E02 can no longer be appraised), E01's private views (none, 01A, 01B, 01C, 01D) and 01A chosen; the notes page (5); the carry screen's first-visit line (gone on the second visit after Back), Ask Arthur pressed nine times against the S06 priority order (L008, L004+L005, L003, L006, L007, L011, L012, L012, then L012 with route A's nine chosen), the no-room line, the confirm list (what stays), no L010 (E6: route A carries E05-E07, nothing he could pick up stays); the debate's claim picker starting on 01A when E01 is chosen and on nothing for evidence without a view; route A's result (grade 1, 9 rounds, a win); nothing on stderr |
| `loadout` | what reached the debate (`xtatrium trace` of the harness's mirror signals): `d1Carry` = route A's nine, `d1Appraised` = A01, A04, `d1Notes` = the five notes, `d1PrivNote[E01]` = 01A |

The harness `tests/d1m3_harness/` (route A's pinned opponent from `gen_d1_play.py` plus the mirror flow; gitignored) is
deleted when the check ends, and the check fails if it leaves anything behind (the temp-leak check below). `--shots DIR`
writes the review screenshots (zh-TW and en): each place with its hotspots, a hotspot note, the evidence list with an
appraisal and with a private view, the notes page, the carry screen (first visit, an Arthur line, the confirm list;
L010 is in `check_d1_full.py`'s replays since E6), a playback line with the formula names and a stamp; and `DIR/overlays/` (every hotspot rectangle with its id over
each place, with ImageMagick).

### D01 click probes: every list row, the private views

```
uv run tests/check_d1_views.py
```

`check_d1_views.py` regenerates `tests/d1_views.atrec` (`tests/gen_d1_views.py`, on the route A harness
`tests/d1views_harness/`, gitignored and deleted at the end) and replays it with `--ports --dump` in zh-TW and en. Every
clickable row is clicked at five points (the centre, 2 px inside its left and right ends and its top and bottom edges,
as drawn: a box's children start inside its border), and each click must select that row (`d1_views_ticks.json`
`checks`, read from the list ports): the place tabs (`d1inv.locs`), the evidence list entries (`d1book.cards`), every
private-view row of every evidence before the appraisals and the rows the two appraisals unlock (`d1book.opts`: the
rows shown and the one chosen), the carry rows taken and put down (`d1carry.items`), the debate's evidence chips and
claim rows on round 1 (`d1debate.ev_list` / `claims`; a chip must start the picker on its private view when that claim
is in the picker) and his two links on round 7 with Dismantle (`d1debate.ochain`). The private views are set on all
13 evidence, then must stay per evidence after stray clicks inside the list (below the entries, the description, the
heading, the gaps between the rows, the tab strip), the pointer over the rows, the appraisals, a view changed twice and
cleared (E08), the notes tab and back, close and reopen, the language switched and back, and the carry screen's Back;
`d1PrivNote` at the end (`--dump`) must equal what was chosen. The warm-up's observation cards are clicked at the five
points in recordings of their own (written to a temporary directory): each run's `d1warm` port trace must equal the
centre run's. Regression for the private-view rows that could not be chosen (fixed with this check: `i1OptSel` was a
map of 8 that kept every claim ever shown, and the last evidence's "(no view yet)" read the view from before the
click; docs/flows.md §4.13).

### D01 story (M4a)

```
uv run tests/check_d1_story.py [--shots DIR]
```

`check_d1_story.py` regenerates `tests/d1_story_{clean,pass,fail}.atrec` and `tests/d1_story_ticks.json`
(`tests/gen_d1_story.py`) and replays them with `--ports` in zh-TW and en, from the title's version row `old`:

| Check | What it asserts |
|---|---|
| `clean`, `pass`, `fail` `[zh-TW]`, `[en]` | the S01 paper (headline, dateline, lead, page 1, no strip or engraving); every S02 and S03 line in script order with its name plate, staging and the chapter tab, the vn the only main screen; every warm-up line in the reference model's order (`ref sherefox_ref.v2.warmup`) with its speaker, the point, the mistakes count, the observations, `choosing` exactly on a point; L013 only on a clean pass, L005 on a mistake, L014 + L015 on the third; `world.d1Warmup` = pass_clean / pass / fail (`xtatrium trace`, zh-TW run); the investigation follows with 2 / 2 / 1 appraisals; the clean run reaches the carry screen; nothing on stderr |

Picks: clean W1 W2 W3; pass W2 (wrong), W1, W2, W1 (already used: wrong), W3; fail W2, W3, W1, W1. `--shots DIR` writes
the S01 paper, S02 with the landlady, S03 with Arthur's aside (L002A), with Briggs and with Cedric, a point with the three observations, a wrong pick
(L005), the success (L013) and the failure (L014, L015). `tests/check_music.py` replays `d1_story_clean` for the D01
cues. The check fails if it leaves anything behind (the temp-leak check below).

`check_d1_play.py` (M2) now enters through the title's version row `old_debate` (formerly the dev shortcut `v2dev`: the D01 debate row with route A's set).

## Edge smoothing, msaa 1 vs msaa 4 (report aid)

`uv run tests/aa_compare.py OUTDIR [--screens title,debate] [--zoom N]` uses `xtatrium shot` (no window, frame-exact) to
render `full_run.atrec` at one tick per screen with the software renderer (reference), wgpu `--msaa 1` and wgpu
`--msaa 4`. For each screen it prints, per GPU mode against software, the pixels whose largest channel difference
exceeds 16 and the largest difference (also in `report.json`), and writes `zoom_<screen>.png` (sw | m1 | m4, 3x
nearest-neighbour, source range labelled). It is not a pass/fail check. Rerun it whenever XTAtrium pins a new XTFrame
tag and report the numbers to the framework session. `--against OLDDIR` also compares each mode with an earlier run (for example an uncompressed bundle
against a BC7 one) and writes `zoom_vs_<screen>.png`; the stamp and calligraphy cut-in frames come from the debate
recordings. Keep each tag's output outside the repo for comparison.

### D01 debate music (4.3)

`tests/check_music.py` also regenerates `tests/gen_d1_play.py`'s recordings and replays routes A, B and D on their
harnesses (deleted afterwards): title BGM01, S07 L001's silence, BGM07 (cut) when the debate starts, BGM08 at his first
破防, BGM09 on 論破, silence from S07 L007 (B, he gives up) or the loss (D, L016) and at L015 (A, B), BGM09 again with
L012 after B's silence; BGM10 (no track) on D's Reverse Break sends no command.

## v2 demo: the D01 chapter end to end (4.4)

```
uv run tests/check_d1_full.py [--shots DIR]
```

`check_d1_full.py` regenerates `tests/d1_full{A,B,C,D}.atrec` and `tests/d1_full_ticks.json` (`tests/gen_d1_full.py`)
and replays them with `--ports` on `tests/d1full_harness{A..D}` (gen_d1_play's harness: Cedric's moves pinned through
the engine's test hook; deleted at the end). Each run starts at the title's version row `old`: S01 paper, S02 / S03, the
warm-up (A-C passed with mistakes, the ref routes' `pass`; route D fails it), the real investigation (every evidence hotspot, only the route's note hotspots,
the route's appraisals), the carry screen (the route's nine, confirm, yes, then L010 where something he could pick up stays: C, D), the debate with the route's moves,
S07's lines after it, S08, the result screen, the S09 paper, S10, the S11 placeholder, back to the title, and the
chapter started again up to its investigation. Route A runs in zh-TW and en, B-D in zh-TW.

| Check | What it asserts |
|---|---|
| `route A after v1 Ch.1-3` | E6: `d1_fullA_v1.atrec`: v1's three chapters the shortest sure way (`gen_playthrough.play_chapters`), the end card dismissed, then route A's chapter; the same assertions |
| `route A`-`D` | the chapter's hand-written ending (`CHAPTER`: §2 S08-S10, §12.x 結算) equals ref `epilogue` on the route's final state; the S08 lines on the vn in that order; the result screen: grade (`UI_V2_GRADE_<n>`), rounds, win, the reputation rows (label with ×n, direction only) and favour rows, and none of the hidden values (truth %, reputation total / delta) anywhere in its ports; the S09 headline (`HEAD_D01_CLOSE_<VERSION>`), lead with the addenda run on after it, no picture; the S10 lines; S11; back to title leaves only the title; the debate's credibility values have at most two decimals and are never below 0, and are 1 after a Break (A, B); the restart: the S01 paper, then an investigation with 2 appraisals, nothing found, no place done; nothing on stderr |

E6 adds to every run: the evidence list button's count before the list is first opened (V5: evidence and psych cards
only); the debate on its first visible tick (`check_d1_play.check_first_tick`); every D01 screen other than the debate
(`d1warm`, `d1inv`, `d1book`, `d1carry`, `d1result`, `d1end`), each time it is shown, already shows on its first visible
tick what it shows 5 ticks later and has all its list ports written (`check_settled`). Route D's restart goes on (a
loss, then a replay): the investigation without HS25 and HS06, the nine evidence found carried, the confirm list naming
only the talking board, L010 (V3: E05 / E06, never found, could be picked up), the new debate's first visible tick and
its round 1. Route B's restart also skips HS19: everything found is carried, the confirm goes straight to L010.

Conditions the routes do not reach are covered by the ref tests (`ref/tests/test_v2_epilogue.py`: one test per
condition row of S08-S10) and at engine level by `check_debate_v2.py`, which requires its 60 default debates
(routes, seeded play, fuzz) to reach every S08 / S09 / S10 line between them, compared item by item with ref.
`--shots DIR` writes the S01 paper with the engraving, the warm-up's point (no dialogue box), the result screen for a
grade-1 win (A), a grade-3 win (C) and a loss (D), the three S09 versions, two S10 pages and S11, in zh-TW and en.

`check_d1_play.py`, `check_d1_lines.py` and `check_d1_m3.py` now also play the ending after the debate (the outcome
panel is gone): they check the result screen's grade, rounds and outcome, and the routes of `check_d1_play.py` end
back on the title. `check_music.py`'s D01 routes go on through BGM12 (S08 and the result screen), BGM11 (S09),
BGM02 (S10) and BGM01 (S11, kept by the title).

E6 (V2): `check_music.py` also replays `d1_twiceA` / `d1_twiceD` (a debate won / lost, back to the title, the dev
entry again): after S11's BGM01 only S07 L001's silence and BGM07 (cut), nothing of the debate before in between.

## v2 demo: the D01 debate UI fuzz (5.2)

```
uv run tests/check_d1_fuzz.py                 # the default seeds: 48 debates, about a minute (ten runs at a time)
uv run tests/check_d1_fuzz.py --seeds N       # seeds 1..N, loadouts A, B, C, D in turn
uv run tests/check_d1_fuzz.py --only B:29     # one debate (loadout:seed)
uv run tests/check_d1_fuzz.py --plan 150      # ref only: the situations each seed reaches (to pick seeds)
```

The engine does not reject an illegal command, so the `d1debate` screen must offer exactly the legal ones (v2 demo plan
§2 decision 3). Each seed plays a whole debate from the title's version row `old_debate` with Cedric's real AI (nothing pinned; the
debate seed is the one the screen draws from the run's rng, `check_debate_v2.ui_debate_seed`), on route A's loadout
(the game itself) or B (the talking board), C or D's carry set (`tests/d1fuzz_harness{B,C,D}`: `gen_d1_play`'s harness
with `pin=False`, deleted at the end). A recording cannot branch on the screen, so the reference model is stepped while
it is written: ref `legal.legal_moves` (`ref/src/sherefox_ref/v2/legal.py`, tests `ref/tests/test_v2_legal.py`) gives
the round's legal commands, ref `policy.decide` his move. The fuzz picks at random among what is legal (action, evidence
chip, claim row, target on his chain, cover, lock; the endgame's cut / take; §7.5's last card / give up), wanders first
(other actions, evidence and claims, cover on and off, greyed-out items and keys that must do nothing: 拆台 with his chain
empty, illegal claim rows, targets for an action without one, cover when spent, lock, keys 1-4 and V in the endgame and
§7.5) and notes after each click what the screen must show. Around it, at random: the public record opened and closed
(button or R; closed with its button, R or 關閉), the settings overlay (F1 or Esc; closed with Esc, Backspace or the
dimmed screen) with the language switched in it from round 2 on, the playback clicked anywhere and on `ui#cutin`.

| Checked | What it asserts |
|---|---|
| after every click | the enabled set equals ref's, both ways, naming the item: the action buttons (`mode`, `can_dismantle`), the evidence chips (`ev_list` = the picker's evidence, in order), every claim row's `ok` for the chosen action, a target chip taken exactly when ref allows that target, `guard_ok`, `can_lock`, `need_target`, `picker_on`; the selection (`act`, the chips' and rows' `sel`, `guard_armed`) is what the clicks made; `phase` is 0 (a round not shown when its choice starts: the screen stopped progressing) |
| each round shown | the round counter, `mode`, both credibilities (two decimals), both chains (our cracks), the public record (round, rebut, sophistry, red crack, standing / down), the tell (`tell_clear`, `tell_a` / `tell_b`, `tell_star`, `tell_card`, `tell_partial`) |
| each round's playback | `check_d1_play.check_steps` (every step and the tell's lines against ref `lines`) and `check_lines` (the system lines and their numbers, the 斷 stamp), in the language of that round |
| the end | the result screen's grade, rounds and outcome; nothing on stderr |

It prints a line per seed (rounds, grade, the situations reached) and a summary: debates, rounds, how many reached each
situation (a successful 拆台, cover set, cover that saved, 抓住他的話, a Break, his last card, the dying gasp, the §7.5
round, a Reverse Break, the round limit) and what was done around them. The default seeds (`CURATED`, picked with
`--plan`, and seeds 1-36) reach every situation; a default run that misses one fails. Random play loses most debates,
so the wins and the rare situations come from the curated seeds. Claim rows are clicked at their centre (until E6 the
faded floating number `#float-me` took the fourth row's clicks; the board now gives it `pointer-events: none`). E6 (V4):
each round shown also checks the labels: both chains and the public record show the short labels
(`CLM_D01_<id>_SHORT`, `CARD_D01_<card>_SHORT`), the claim rows the full titles. E7: a 抓住他的話 node and row show
the caught U card's short label (`CARD_D01_U1_SHORT` / `U2_SHORT`), the picker's row `UI_V2_SEIZE`; the expectation is
written from that rule, not read from the generated table. Every round's cut-ins are checked too (`check_lines`).
E8: after every click also the preview, the red crack's cost and the description against ref (`check_d1_play`
`e8_preview` / `e8_crack` / `e8_desc`) and every claim row's restated / void tag (the refuted claims are listed greyed
after the others, their evidence chip after the picker's when it has no other claim; greyed-out clicks include them);
each round shown also the vague tell's line, the cover count and the record's crack count.

## v2 demo: every claim and card label on the debate screen (E6, review screenshots)

```
uv run tests/shots_d1_labels.py DIR
```

Not a pass/fail check: a copy of the game (`tests/d1labels_harness`, deleted at the end) writes pages straight into
`ui#d1debate` once round 1 of the `old_debate` row's debate is shown: per claim (30 and the two 抓住他的話 rows) the picker's
four rows from it, the confirm row with its full title and a card's, our chain and his chain (seven short labels each);
then the public record (14 rows a page). Shots in zh-TW and en under `DIR/labels/<lang>/`. E7: before shooting it checks
the labels against the design's keys (a claim `CLM_D01_<id>` / `_SHORT`; a 抓住他的話 row `UI_V2_SEIZE` in the picker
and the caught U card's `CARD_D01_<U>_SHORT` on the chains and in the record) and exits 1 on a mismatch.

Text waits for the player (playtest fix on `v2-stage`, docs/flows.md §4.12): a playback step with a spoken line, a
system line or narration stays until the advance click; only the steps without text (numbers only, a cut-in only,
nothing) go on after their dwell. Every D01 recording generator therefore clicks exactly once per text step: the count
is `len(ref lines.round_steps(...))` per round (`gen_d1_play.text_steps`, the debate's `Memo` started by `opening`),
the clicks `ADV_GAP` (150 ticks; measured at most 102 from a click to the next text step) apart, `SLOW_GAP` (300) in
the rounds the review screenshots use; the fuzz keeps fast clicks, twice the text steps and records plus a margin
(extra clicks land on nothing). `check_d1_play` adds: (a) `check_wait`: route A's round 1 is left alone 16 s after
its lock; 15 s after it the round's first text step is still the only one shown, with the advance mark `st_wait` on;
(b) `check_advance` (every route and the seeded AI): one text step before each click, none after the last, `st_wait`
on just before every click and off while choosing, the opening L004 once before its click; (c) every record with
numbers only (a float without a new step) went on before the next click, and at least one was played.

## The debate stage (v2 stage prototype)

```
uv run tests/check_d1_stage.py [--shots DIR]
```

`check_d1_stage.py` regenerates `tests/d1_stage.atrec` and `tests/d1_stage_ticks.json` (`tests/gen_d1_stage.py`: the
title's version row `trial` (formerly the 開發：演出試作 chip), a click per scene row and per operation card, none on a title card) and replays it with `--ports` in zh-TW and en:
every row of the showcase's playlist (the d1show step's `steps.arg`, the rows `d1Stage.showcase` keeps) reaches
`ui#d1debate` on its row (line, name plate, slots, who is lit, Cedric's face, spot, colour grade, zoom, and each
flash / shake / speed one-shot exactly on its row), two title cards on `ui#cutin` with no line while they play, scene
mode and phase 1 throughout, the title at the end. Then `tests/d1_bot.atrec` (the game's own AI): every playback line
shows with phase 1, Sherefox left and Cedric right, the speaker's slot lit, a bystander in the centre; the centre is
empty when the choice comes back. The operation cards (`d1Ops`): the play list is `PLAY_ORDER`; each of the 9 cards is
shown exactly once, in order, with its texts on the `ops_*` ports, still shown just before its click, gone after it,
the next scene starting on that click; the `recall` row names claim 11A instead of `{claim}`. `--shots DIR` writes one
wgpu screenshot per showcase beat (`beats` in the ticks file), `--ops-shots DIR` the cards and the rows around them
(`ops_beats`; zh-TW and en). No temp files are left behind.

## The staged debate's drama data (d01s)

```
uv run tests/check_d1s_data.py
```

Static (no CLI). The tables `d1sScene`, `d1sSceneRow`, `d1sSceneCond` equal a fresh `drama.flow_tables()` column for
column, and their extra columns are recomputed (keys through `tools/d1s_strings.py`; the d1Stage staging encoding from
literal maps, and against every `d1Stage` row with the same staging); `d1sSceneFlag`, `d1sSceneReplace` and the entry
tables equal `drama.FLAGS` / `EXTRA_REPLACED` / `EVENT_REPLACED` / `acts.entry`; `source/localization/d01s/
strings_d01s.csv` is `build_rows()` of today's game; every key the tables name exists and is non-empty in both
languages; each staged override `D1S_<id>` has acts_strings.csv's text and `<id>` keeps its old text; every string,
data table and flow of `BASE` (the commit before the staged data; bump it on a deliberate change) is unchanged;
`staged_key` / `scene_text_key` resolve every acts_strings.csv id, every `UI_V2_SEG_*` / `SYS_D01_SEG_*` id and every
scene row to the oracle's staged text (`lines._texts()`). Prints PASS / FAIL per part; no temp files.

## The staged debate screen (d01s)

```
uv run tests/check_d1s_play.py [--only 1,5] [--no-gen] [--keep]
```

`tests/gen_d1s_play.py` writes the recordings first (`--no-gen` skips it): `d1s_route1`..`8` (ref `routes_acts`
routes 1-8 through the harness copies `tests/d1splay_harness<n>`: the opponent's moves pinned through the staged
engine's `d1sOppAct` / `d1sOppCard`, each preceded by its entry exchange: won with the picks of
`check_debate_v2.entry_run` on a fixed Python seed, some of them wrong, or lost), `d1s_routec1`..`c5` (the coverage
routes `gen_d1s_play.COVER`: seeded debates of the oracle's coverage test, `ref/tests/drama_sim.py` player / carry set /
seed with its entry picks, replayed through `tests/d1splay_harnessc<n>` the same way; chosen by greedy cover so that
with the routes and the bot run every scene the oracle reaches is played), `d1s_bot` (the game itself, run seed
5: the engine's AI on the debate seed the screen draws, played by ref `play.bot`), `d1s_twice` (route 1, back to
the title, the row `staged_debate` again). The oracle drives the clicks: one click per text step and scene row (no
title cards since 16.14; a right pick shows no step; the host's line before a stage's last round, ref
`lines.press_steps`, after the playback before that round), a click on an observation card for each of her picks, the
round's action / evidence / claim / target / cover, 問亞瑟的意見 and lock (and, where the bag holds another claim, that
claim selected first to read its warning). Route 1's harness also writes private views (`gen_d1s_play.priv_views`,
`d1PrivNote`) when the debate starts. The harness copies are removed at the end (`--keep` keeps them).

| Check | What it asserts |
|---|---|
| steps | every playback step and scene row from S07 L001 to the last line after the debate equals ref `lines.staged_opening`, `round_steps` (staged, claim scenes on: `gen_d1s_play.CLAIM_SCENES`) and `staged_outro`, in order, with `press_steps` before a stage's last round (a right pick in the entry shows nothing, a wrong one the card's text as the system line): speaker, text (the staged key, `tools/d1s_strings.py`), system line with the oracle's values (`Step.args`; credibility and damage whole numbers, no decimal point), scene rows' figures and Cedric's face; no title card (`ui#cutin` card_seq never changes) and no stage result line; per round the big words and seals (check_d1_play `ref_cutins`), the floating numbers `float_opp` / `float_me` at each `_seq` change (ref `lines.records`: −{dmg} of every `oDmg` / `pDmg`, + the change of the whole numbers of an `oHeal`; whole numbers, `lines._whole`) and the tell's lines (`tell_lines` on the debate seed) |
| choosing | per round just before the lock: `seg_topic` (the header's only line), `thesis_label` / `thesis_state`, `note_done1` / `note_done2` (a finished topic, `UI_V2_SEG_NOTE_DONE_*`), `note_text` / `note_on` (`{topic}`), `ronpa_ready` (ref `lines.break_ready`, §16.7: final stage, off guard, `all` or links + 1 ≥ need), `ev_table` (ids, exhibit, selection) and `ev_bag` (ids, src, selection), the chosen evidence's claims and the selected one, the warning of the claim locked (ref `known.source_of`) and of another bag claim (`{topic}`); the claim preselected right after the evidence is chosen (the private view, route 1; none elsewhere); the tell's lines before 問亞瑟的意見 and Arthur's advice (ref `lines.advice`; `UI_V2_SEG_BREAK_READY` while `ronpa_ready` is up) in his slot after it; `preview_text` (ref `preview.preview` as a whole number, ref `lines._whole`; empty for a claim whose source is not `table`, also for the bag probe); `hp_me` / `hp_opp` whole numbers (half up) |
| wait | one advance click, one text step; the ▶ (`st_wait`, exactly one mark on the board) before every click; no step while the entry's cards are offered and no ▶ then (route 1 also sends the advance input there); route 1 round 1: the same text 15 s after its lock without input |
| result | `res_on`, `res_title`, `res_grade`, `res_rounds`, `res_s1` / `res_s2` (one row per topic, as the notebook says it), `phase` 2; 回到標題 shows the title again |
| first tick | the first visible tick of a debate (each recording) and of the second debate of `d1s_twice`: the topic line, thesis, notebook, warning, lists, playback lines, tell and result overlay are all empty; at stage 1's opening scene (`method_open`) the topic line is already round 1's |
| stage words | 16.14: from the debate's first tick to the result's button no removed stage port (`seg_title`, `seg_round_text`, `seg_score`, `seg_r1` / `seg_r2`, `seg_goal`, `seg_links`, `res_score`, the masthead's round count `round_text`) is written, no title card shows, and no string port of `d1sdebate` or `cutin` matches `STAGE_WORDS` (第 N 段, 這一段, 已贏, 決勝, 進入事態, the stage names and their English); the imported UI declares none of the removed ports |
| coverage | every scene the oracle reaches (the eight routes and the 360 seeded debates of `ref/tests/test_v2_drama_lines.py`) is in some recording whose steps passed; prints scenes total / reachable / played and any scene left; at least one round asks Arthur while the break-ready banner is up |

Routes 1 and 5 also run in English. No `warning:` / `error:` line on stderr; nothing left in `%TEMP%`.

Review screenshots: `uv run tests/shots_d1s.py OUT_DIR` (the same recordings; the moments are found in each
recording's port trace: the entry with its cards, a wrong pick, choosing in stage 1 and in the final stage, an amber
and a red warning, a noted round's playback, the recall, the break, the result overlay, a time-limit ending; zh-TW and
English, `--renderer wgpu --msaa 4`). `--nolabels`: the 16.14 review (the entry, each topic's first choosing screen,
a stage change, the host's lines before a stage's last round, a noted-claim warning, Arthur's advice in a stage and in
the final, a won and a lost result overlay, the time limit). The harness copies are removed afterwards.

## The staged debate UI fuzz (d01s)

```
uv run tests/check_d1s_fuzz.py                 # the default seeds: 26 debates, about 90 s (four runs at a time)
uv run tests/check_d1s_fuzz.py --seeds N       # seeds 1..N, loadouts F and P in turn
uv run tests/check_d1s_fuzz.py --only P:86     # one debate (loadout:seed)
uv run tests/check_d1s_fuzz.py --plan 96       # oracle only: the situations each seed reaches (to pick seeds)
```

The staged screen's counterpart of the D01 fuzz above (`check_d1_fuzz.py`, whose `Ref`, `Sel` and expectations it
imports; the staged ones come from `check_d1s_play.py` and `gen_d1s_play.py`). Each seed starts at the title's row
`staged_debate` (debate only) with Cedric's real AI on the debate seed the screen draws (nothing pinned), on the fixed
carry set (loadout F, the game itself) or the oracle's `psych` carry set (loadout P, `tests/d1sfuzz_harnessP`:
`gen_d1s_play.build_harness` with that set and every round's `d1sOppAct` row empty, so the engine's AI decides; deleted
at the end). The oracle (`ref/src/sherefox_ref/v2`) is stepped while the recording is written: the entry exchange's
picks are drawn at random, wrong ones included (`ref entry`; won or lost), ref `legal.legal_moves` gives each round's
legal commands, ref `policy.decide` his move. Per seed a skill sets how often the committed move is ref `play.bot`'s
instead of a uniform draw among the legal ones (random play loses most debates). Before committing it wanders: other
actions, evidence from the table and from the bag (so the yellow "will be noted" and red "this round is wasted"
warnings show and are then left: cancelled; locking a claim with its warning up: confirmed), claims, targets, cover on
and off, greyed-out items and keys that must do nothing (拆台 with his chain empty, illegal and void claim rows, targets
for an action without one, cover when spent, lock, keys 1-4 and V in the endgame and §7.5), 問亞瑟的意見 (button or A) at
random moments. Around it: the public record (button or R; closed with 關閉 or R: the open panel covers the button on
this board), the settings overlay (F1 or Esc; Esc, Backspace or the dimmed screen) with the language switched from
round 2 on, the entry's cards picked by click or key 1-3 with the advance input or key 4 sent while they are offered,
the playback (claim scenes, the round-start scenes `stage_last_round` / `van_near` / `van_here`, cut-ins, the lines
after the debate) clicked fast, anywhere for its first half, a few clicks on `ui#cutin`.

| Checked | What it asserts |
|---|---|
| after every click | the enabled set equals the oracle's, both ways, naming the item: the action buttons (`mode`, `can_dismantle`), every row of `ev_table` and `ev_bag` (ids, exhibit / source, the chosen one: `check_d1s_play.lists`), every claim row's `ok` for the chosen action, a target chip taken exactly when the oracle allows it, `guard_ok`, `can_lock`, `need_target`, `picker_on`; the selection is what the clicks made (a click on a greyed-out item changed nothing); claim rows' labels (the staged keys), sophistry and restated / void tags; `preview_text` (`check_d1s_play.preview_want`), `crack_cost_text`, `desc_text`; the pre-lock warning (`check_d1s_play.warning`); the tell's lines before an ask, Arthur's advice in his slot after it (`check_d1s_play.advice_text`, ref `lines.advice`); `ronpa_ready`; `phase` 0 (else the screen stopped progressing) |
| each round shown | `check_d1s_play.header` (the topic line, thesis, notebook, break-ready banner), both credibilities as whole numbers, both chains with their short labels, the tell (`tell_*`, `tell_possible`), the cover count and record cracks |
| the playback | every step from S07 L001 to the last line after the debate (`check_d1s_play.check_steps`: the opening with its picks, each round's `round_steps` with the claim scenes on, the next round's `press_steps`, the outro), in the language of that round; every round's cut-ins and floating numbers (`float_opp` / `float_me`: `check_d1s_play.floats_want` / `floats_shown`) |
| the end | the result overlay (`res_title`, `res_grade`, `res_rounds`, `res_s1` / `res_s2`, `phase` 2) and 回到標題 back to the title |
| 16.14 | the removed ports (`check_d1s_play.REMOVED_PORTS`) never exist in the trace; no string port of `d1sdebate` / `cutin` (list rows included) matches `check_d1s_play.STAGE_WORDS`, a stage number (第 N 段 / 幕, Stage / Part / Act N) or a round counter (Round N of M, N／M 回合, the removed `UI_V2_ROUND` / `UI_V2_SEG_ROUND` / `UI_V2_SEG_SCORE` templates); a design line that matches is printed as a NOTE, not failed |
| always | a debate that does not end (40 rounds), nothing enabled, nothing on stderr (any `warning: script:` line included), nothing left in `%TEMP%` |

It prints a line per seed (rounds, outcome, grade, the situations reached), a summary and a coverage table (each
situation with the seeds that reached it): the entry won / lost, each of the first two stages won / lost, a claim
noted, its warning cancelled, recalled later, a wasted round and its warning cancelled, a break, a win, a loss, a
timeout, both police-van scenes, a stage's last round, a claim scene, Arthur asked in a stage and in the final, an
endgame round, the §7.5 round, and a win of each grade (1-4). The default seeds (`CURATED`, picked by greedy cover of `--plan 96`, and
seeds 1-20: F79, P86, P67, F29, P48, F39 and F1..P20) reach every situation; a default run that misses one fails.
`EXCLUDED` (empty now) is for seeds left out while the screen and the oracle disagree on an open question. Found by
this fuzz and fixed: (1) the screen: when a round had two tail steps before a stage's end (`SYS_D01_HACHIKU_KEEP` and
`SYS_D01_COVER_WASTED`), the second was played after the next stage's opening scene; (2) the oracle: ref
`lines._sys_args` filled the credibilities of the staged system lines (`{hp_o}` / `{hp_p}` of `SYS_D01_CLASH` and
`SYS_D01_SLIP_NODMG`, the fallback `{hp}`) with the round's end values, so a line before a break's lock at 1 or a later
stall cost disagreed with the screen; a line now shows them as they are at its record (`lines.gauges_at`, planner
ruling; `ref/tests/test_v2_line_credibility.py` pins seeds P:8 R11 and F:89 R12).

## Chapter 103, the whole staged chapter

```
uv run tests/check_d1s_chapter.py
```

`tests/gen_d1s_chapter.py` writes `tests/d1s_chapter.atrec` and the harness `tests/d1schap_harness` (tests/gen_d1_play.py's
harness of route A, pinning chapter 101's opponent, plus a flow `d1stest` that pins the staged opponent to ref
`routes_acts` route 1 by `world.d1sRound`; no loadout swap). One session from the title (docs/flows.md §4.17):

1. the row `staged`: S01, S02, S03, `search_permit`, the investigation (every hotspot as chapter 103 shows it:
   `tests/gen_d1s_inv.py` `Inv` clicks the note's second step, the talks on the vn and the one-line notes after them;
   A01 and A04, each followed by a click on the remark for her line, then E02, refused),
   the carry screen (Ask Arthur on arrival, `routes_acts.FULL`'s eight, Ask Arthur twice, a ninth that does not fit,
   confirm, yes), the staged debate through `tests/gen_d1s_play.py` `staged_play` itself (route 1's entry picks, rounds,
   outro; started by the carry screen's yes), the result overlay's 繼續, S08, the result screen, S09, S10, S11's back;
2. the row `old`: chapter 101 as `tests/gen_d1_full.py` plays route A (warm-up, investigation, carry, pinned debate,
   ending, back to the title);
3. the row `staged` again: the evidence hotspots only, A01, seven carried (`SECOND_CARRY`), up to the staged debate's
   first choosing screen (`staged_play` without rounds), then 議論 so that the picker shows (screenshot).

Replayed in zh-TW and English. Asserted: the warm-up never shows in chapter 103; S02, S03 and the six `search_permit`
lines in order with their text and name plate (the scene file's speakers, each in focus); the investigation starts
with 2 appraisals, nothing found, an empty notes page; after two appraisals the third is not offered and refused;
W1-W3 not on the notes page; the carry list without E01, `{max}` 8, full at 8, the ninth refused with
`UI_V2_CARRY_FULL`; Ask Arthur L008, L007, L012 with eight (L011 never) and L008, L007, L011 with seven; the confirm
list of what stays (never E01); the first choosing screen's `ev_table` / `ev_bag` (ids, exhibit, source) equal the
reference model's for the loadout handed over (`check_d1s_play.lists` on `initial_state`), both runs, and nothing left
behind is offered; the overlay's button text `BTN_RES_CONTINUE`; S08, the result screen (grade, rounds, win,
reputation rows, favour), the S09 headline and body, S10 against ref `epilogue` / `results.compute` of route 1's final
state; S11 and back to the title; chapter 101 in between starts clean (its warm-up, 2 appraisals, nothing found, an
empty notes page, 13 carry rows with `{max}` 9) and reaches its result and the title; chapter 103 again starts clean;
every D01 screen settled on its first visible tick (`check_d1_full.check_settled`); no stderr line. The harness is
removed at the end; nothing left in `%TEMP%`.

Review screenshots: `uv run tests/shots_d1s_chapter.py OUT_DIR` (search_permit, the investigation, the evidence list
after the refused third appraisal, the notes page, the carry screen with eight and the ninth refused, the first
choosing screen, the overlay, S08, the result screen, S09, S10, S11, the second run's carry and choosing screens;
zh-TW and English, `--renderer wgpu --msaa 4`).

## Chapter 103's investigation writing

```
uv run tests/check_d1s_inv.py
```

`tests/gen_d1s_inv.py` writes three recordings (game `.`, no harness) and `tests/d1s_inv_ticks.json`; its `Inv` is a model
of what the investigation shows that follows the data tables (`d1iSpot`, `d1iItem`, `d1iThought`, `d1sInvThought`,
`d1sTalk`, the talks' script rows), not the flow, and puts an expectation (string keys) at every step
(docs/flows.md §4.18):

1. `d1s_inv1`: the row `staged`, the story, then every hotspot with each item found before its note (STUDY, ATTIC,
   PARLOR, BASEMENT, BEDROOM, HALL), every talk, every repeat line, the evidence list: A01 and A04 with her line, every
   card;
2. `d1s_inv2`: chapter 103 again, every note found before its item (HS04, HS05, HS13 first), A02 with her line, A01 left
   before the click (her line waits and plays in the investigation when the list closes), the cards again;
3. `d1s_inv101`: chapter 101 (row `old`, its warm-up), every hotspot, A01 and A04, every card.

Replayed in zh-TW and English. Asserted: a hotspot's note (title, description, Arthur's name plate and line, `UI_V2_GOT`,
`UI_V2_GOT_NOTE`) and, after one click, her thought under it (`popup_line2`); every talk row on the vn (text, name plate
or none for narration, the three figures, focus, background, the quick bar hidden) in order, then the investigation
again with the list button's count of what was found; the one-line notes after a talk (what it gave, its thoughts on
discovery), the repeat lines (the person's plate); the thoughts that wait for A01, A02, A04, PN3, PN4, OBS01 played
once each where the model plays them (both orders of item and note) and never otherwise; the appraisal's remark, the
▶, her line after the click; each card's thoughts (`thought1..3`, `thoughts_on`, `thoughts_dy`) and its private views'
labels = `INV_D01S_VIEW_*` (all 30 seen over the two runs); every screen settled on its first visible tick; in chapter
101 none of it (no `popup_line2`, no card thoughts, no ▶, no vn during the investigation, no new view label; the views
are `CLM_D01_*`); no stderr line; nothing left in `%TEMP%`.

Review screenshots: `uv run tests/shots_d1s_inv.py OUT_DIR` (a hotspot's two steps and the moment before, each talk's
first line and a line of the person on the right, a repeat line, a waiting thought playing, a card with thoughts, the
private views in the new wording; zh-TW and English, `--renderer wgpu --msaa 4`).

### Chapter 103 against the seeded opponent (the published game)

```
uv run tests/check_d1s_chapter_bot.py [--gen]
```

`tests/gen_d1s_chapter_bot.py` writes `tests/d1s_chapter_bot.atrec` and `tests/d1s_chapter_bot_ticks.json`: the game
itself (header `"game": "."`, run seed 5, no harness, nothing pinned, so it replays on a published copy of the game),
one run of chapter 103 from the title's row `staged` to the title: the story, the investigation and the carry screen
exactly as the first run of `tests/gen_d1s_chapter.py` (its `story`, `investigate`, `carry`, `debate`), the staged
debate planned as the bot run of `tests/gen_d1s_play.py` (`bot_rounds`: the engine's AI on the debate seed the screen
draws, `check_debate_v2.ui_debate_seed(5)`, no rng draw before the debate step; the player ref `play.bot`), the
overlay's 繼續 and the ending to the title (`gen_d1_play.epilogue`). The check replays the committed recording in
zh-TW (`--gen` rewrites it first) and asserts: the recording and ticks file equal what the generator writes now; the
story, investigation, carry and first choosing screen as `check_d1s_chapter.Checker` checks its first run; the whole
debate as `check_d1s_play.check_run` checks the bot run (steps, choosing screens, waits, result overlay; on the debate
seed); the ending (`Checker.ending` on the seeded debate's final state; prints outcome and grade); the last tick shows
the title; `check_d1_full.check_settled`; no stderr line; nothing left in `%TEMP%`.

## Temp-leak check (D01 checks)

The D01 checks (`check_d1_play`, `check_d1_lines`, `check_d1_m3`, `check_d1_story`, `check_d1_full`, `check_d1_fuzz`, `check_d1_views`, `check_d1s_fuzz`) count only what
their own run creates (`tests/tempwatch.py`; `shots_d1_labels.py` too): the run gets a directory `%TEMP%/sherefox-run-*` and points TEMP / TMP /
TMPDIR and Python's tempfile at it, for itself and every child process (the xtatrium CLI included). Anything left in
it at the end, or a new entry with one of our prefixes (`sherefox-`, `d1shots-`, `d1m3shots-`, `d1storyshots-`,
`d1linesshots-`, `d1fullshots-`) in the real %TEMP%, fails the check; files other processes put in %TEMP%
(`tmp<guid>.tmp`) no longer do.
