# sherefox-ref

Executable reference model ("golden oracle") of the 狐耳摩斯 debate (論戰) rules for
Ch.1-3. Pure Python standard library; pytest is the only dev dependency.

## Setup

Install uv (https://docs.astral.sh/uv/): `powershell -c "irm https://astral.sh/uv/install.ps1 | iex"`
on Windows or `curl -LsSf https://astral.sh/uv/install.sh | sh` elsewhere. Then:

    uv sync
    uv run pytest            # route-table and tag acceptance tests (xfail = design-doc findings)
    uv run python -m sherefox_ref.trace traces   # dump golden JSON traces of the routes

## Layout

- `src/sherefox_ref/model.py` — cards, nodes, board, case config, debate state, actions.
- `src/sherefox_ref/rules.py` — link judging, segment checks, damage formulas, break threshold.
- `src/sherefox_ref/resolve.py` — `resolve_round(state, player_action, opponent_action)`
  following 系統規格 A-1 settlement order; returns `(new_state, events)`.
- `src/sherefox_ref/policy.py` — opponent action choice, tells, fox instinct; driven by an
  injected chooser (`RngChooser(SplitMix64(seed))`); the draw order is a trace contract.
- `src/sherefox_ref/warmup.py` — 熱身小論戰 (A-13).
- `src/sherefox_ref/fixtures.py` — Ch.1 (Arthur), Ch.2 (Fitch), Ch.3 (Pierce + warmup). Cards, 類別：值
  tags (grazing / hidden / police-revealed) and claim nodes are loaded from the game data
  (`../data/evidence.json`, `nodes.json`, `chapters.json`; run `uv run tools/build_data.py` in the project
  root first); each case takes the set of appraised cards (default: what the 推薦路線 implies).
- `tests/test_tags.py` — data tags == the design 標籤值 tables; route chains, decoys, breakers, targets.
- `src/sherefox_ref/trace.py` — golden traces of the recommended routes.

`src/sherefox_ref/v2/` is the v2 (D01) model. `load_chapter("d01s")` loads the staged debate
(00_core_rules §16; `data/d01s_debate.json` is the design repo's `v2/demo/debate_data_acts.json` at 9d3db8f (unchanged at d5a9646),
byte-identical; the traces in `tests/data/` are from daf4b61, unchanged at 9d3db8f): `entry.py` (進入事態),
`routes_acts.py` (forced whole-debate replays; `uv run python -m sherefox_ref.v2.routes_acts` writes
`routes_acts.md`), `tests/test_v2_acts_*.py`, and the designers' traces in `tests/data/` (`uv run python
tests/acts_sim_traces.py` prints the comparison).

The staged debate's drama (which lines, system lines and scenes play, in which order; spec
`../docs/debate-drama-v2.md`): `v2/drama.py` reads the design's scene tables copied in `data/d01s_drama/` (fails
loudly outside the fixed vocabulary) and selects scenes; `v2/lines.py` plays them in staged mode
(`staged_debate_steps`); `uv run python -m sherefox_ref.v2.routes_acts_lines routes_acts_lines.md` writes the
step-by-step text of the eight staged routes; tests `tests/test_v2_drama.py`, `tests/test_v2_drama_lines.py`
(routes + 360 seeded debates, `tests/drama_sim.py`).

Every place where the design text is silent or contradictory is marked `SPEC-QUESTION`
in the source.
