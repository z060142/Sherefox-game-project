# v2 分段論戰的戲（D01，畫面播放規格）

給論戰畫面（`tools/gen_debui_v2.py` 產生的流圖）的作者：分段論戰裡**每一回合播哪些台詞、系統台詞與戲段、依什麼順序**。判準是 ref：

* `ref/src/sherefox_ref/v2/drama.py`：讀表、條件、戲段選擇（純函式、全部查表）。
* `ref/src/sherefox_ref/v2/lines.py` 的分段模式（章節資料有 `acts` 時自動生效；`d01` 舊資料的輸出一行不變）：`staged_opening`、`round_steps`、`staged_outro`、`staged_debate_steps`。
* 測試：`ref/tests/test_v2_drama.py`（讀表失敗、文法、選擇規則逐條）、`ref/tests/test_v2_drama_lines.py`（8 條路線＋360 場種子論戰的不變量與覆蓋、`ref/routes_acts_lines.md` 是最新的）。
* 給企劃看的逐步文字：`ref/routes_acts_lines.md`（`uv run python -m sherefox_ref.v2.routes_acts_lines routes_acts_lines.md`）。

**16.14（使用者裁定 2026-12-24；設計 `1403865` 的字串、`0bbc7af` 的戲段）：階段不對玩家明說。** 段落是我們排節奏用的骨架，對玩家來說就是一場論戰：沒有字卡（三張字卡列已刪，其他行號不變）、沒有段的結果台詞（誰有理由警督在結果戲段裡說，筆記多一行「談過」）、論破條件不是播放的一步（亞瑟的意見，玩家按鈕才說：`lines.advice`）、段的最後一回合開始時警督說一句（事件 `stage_last_round`，§5.5）。下面各節已照這個改。

依據：設計 repo `9d3db8f` 的 `v2/00_core_rules.md` §16（0.7.2）、`v2/22_debate_drama.md`、`v2/11_demo_chapter.md` 0.3、`v2/demo/` 的戲段表。表的複本在 `ref/data/d01s_drama/`（逐位元組，見該處 README）。規則與事件見 `docs/debate-engine-v2.md` §9；畫面原本的播放方式見 `docs/flows.md` §4.12。

## 1. 輸入的表（`ref/data/d01s_drama/`）

| 檔 | 內容 |
|---|---|
| `scene_index.csv` | 每段戲一列：`scene, kind, file, stage, event, claims, card, requires, next, once`。**列的順序有意義**（同一事件多段符合時取最前的） |
| `scene_line_conditions.csv` | 逐行條件：`scene, line, requires`（不成立的那一行不播） |
| `scene_line_swaps.csv` | 依說法換台詞：`scene, line, claim, text_id`（事件的說法是 `claim` 時，那一行改播字串 `text_id`） |
| `entry_scenes.csv` … `ending_scenes.csv`、`bridge_scenes.csv` | 戲段的行：`scene, condition, line, speaker, zh-TW, existing_id, left, center, right, cedric_face, light, fx, line_condition`（`condition`／`line_condition` 只給人看） |
| `scenes_en.csv` | 新寫的行的英文（`existing_id` 非空的行用該字串的英文） |
| `acts_strings.csv` | 新字串：W1A、新 12A、L5、F3、進入事態的三張觀察卡、改口牌 `CARD_D01_L1R`／`L2R`／`L5R`（短標、`_SHORT`、`_PUSH`、`_DOWN`）、`EXCL_D01_01B_W1A_*`、分段的系統台詞 `SYS_D01_SEG_KEY_STAGE`／`_KEY_FINAL`／`_KEY_TOPPLE`／`_CHAIN_READY`，以及**分段版專用**的同名字串（`CLM_D01_12A_LINE`、`REACT_D01_12A`）。見下方「同名字串」 |
| `ui_strings_d01.csv` | 設計的 UI 字串（含 `UI_V2_SEG_*`、`SYS_D01_SEG_*`；repo 的 `source/localization/d01/` 那份還沒有這些列） |

**同名字串**：`acts_strings.csv` 裡的 ID 若在 `strings_d01.json` 也有（D01：`CLM_D01_12A`、`CLM_D01_12A_SHORT`、`CLM_D01_12A_LINE`、`REACT_D01_12A`），**分段論戰取 `acts_strings.csv` 的文字，舊版（不分段）的章取原本的文字**。遊戲要做成兩份字串表（或分段版的覆蓋表），依章節資料有沒有 `acts` 選；不能把同一個 ID 直接合併成一份。ref：`lines._texts()`（分段）的順序是 UI → 套件 → `acts_strings.csv`（後者蓋過前者）。

**改口牌的字串**：章節資料的 `retract.loc`（設計 `9d3db8f` 起有）給 `label`、`state`、`push`、`down`；立論 `state` 是原牌的改口台詞 `CARD_D01_X_RETRACT`，強辯 `CARD_D01_XR_PUSH`，被打下 `CARD_D01_XR_DOWN`，鏈與 `{node}` 用 `CARD_D01_XR`（`_SHORT`）。周旋重提一張改口牌時說它的立論台詞。資料沒有 `loc`（舊的複本）時 ref 退回同名的慣例鍵（`CARD_D01_XR*`，有這個字串才用），再沒有才用原牌的（`drama.retract_loc`）。讀表時檢查 `loc` 的四個字串都存在。

**固定的詞**（`drama.py` 讀表時逐一檢查，表外的值一律 `DramaDataError`）：

| 欄 | 可用的值 | 代碼 |
|---|---|---|
| `kind` | `scene`、`prefix` | 1、2 |
| `stage` | `entry`、`法`、`機`、`final`、`any`（章的 `acts.order` 的爭點名都可用） | 段號：`entry` 0、第 i 段 i、`final` N＋1（D01：3）、`any` −1 |
| `event` | 下表 | 1～16 |
| `next` | `scene:<索引裡的戲段>`、`line:<字串>`、`do:land_noted_claim`、`do:break` | 0 無、1 scene、2 line、3 do（do：1 land_noted_claim、2 break） |
| `once` | 0、1 | |
| `speaker` | Sherefox、塞德里克、亞瑟、巴斯克維爾、海德太太、布里格斯、瑪莎、艾琳、旁白、空白 | `SPK_*`（旁白沒有名牌，寫空字串） |
| `left`／`center`／`right` | Sherefox／空白或六位旁人／塞德里克 | |
| `cedric_face` | 鎮定、不安、動怒、被逼到角落 | |
| `light` | 空白、`cold`、`spot_c`、`spot_r` | |
| `fx` | 空白、`flash`、`shake`、`speed`、`zoom_r`（`card` 在企劃的詞表裡，但 16.14 起分段的戲不能用：讀表時拒絕） | |

另外檢查：索引的戲段在指定的檔裡有行、行號從 1 以上遞增（可以不從 1 開始、可以有缺號：企劃刪掉一行時其他行號不變，0bbc7af 的三段開場從第 2 行起）；回合開始的事件（`stage_last_round`、`rounds_left_4`、`rounds_left_1`）的列只有這一個事件、是 `scene`、條件不讀回合的值（§2.1 的 Ctx 詞：`stage_won`、`stage_claim_broken`、`topic_closed`、`opp_hp`、`opp_off_guard`、`player_pct?opp_pct`），逐行條件也一樣；`claims`／`card` 是章裡的說法與牌；`existing_id`、`text_id`、`line:` 是存在的字串；逐行條件與換詞指到存在的行；新寫的行都有英文；`drama.excuse_flags` 的旗標名與 §2.3 的表相同（章節資料沒有 `drama` 段時不比對）。`bridge_scenes.csv` 的 `search_permit` 不是論戰的戲（蒐證前播），讀表時檢查、不進索引。

### 1.1 事件（`event` 欄）與 ref 事件的對應

| 代碼 | 戲的事件 | ref 事件（`resolve_round`／`entry.py`） | 欄位 |
|---|---|---|---|
| 1 | `entry_start` | `entry_start` | |
| 2 | `entry_reason` | `entry_reason` | reason |
| 3 | `entry_correct` | `entry_correct` | reason、card |
| 4 | `entry_wrong` | `entry_wrong` | reason、card、wrong |
| 5 | `entry_end` | `entry_end` | won |
| 6 | `stage_open` | `stage_open`（第 1 段由 `debate_start_events`） | stage、final |
| 7 | `stage_end` | `stage_end` | won、thesis_broken、stages_won |
| 8 | `claim_land` | `claim_land`（只有一般回合玩家議論接上） | claim |
| 9 | `claim_cut` | `claim_cut` | claim、card |
| 10 | `claim_dismantle` | `claim_dismantle` | claim、card |
| 11 | `claim_noted` | `claim_noted` | claim、stage、belongs |
| 12 | `claim_refused` | `claim_blocked`（reason `notebook_full`／`past`） | claim、stage、belongs |
| 13 | `round_limit` | `round_limit` | player_pct、opp_pct |
| 14 | `stage_last_round` | 沒有 ref 事件：回合開始的狀態（`lines.press_due`：不是決勝、這一回合是這一段的最後一回合、論戰還沒結束） | （沒有；條件不讀 Ctx） |
| 15 | `rounds_left_4` | 沒有 ref 事件：回合開始時整場還剩 4 回合（含這一回合；上限 16 時第 13 回合；`lines.rounds_left`），論戰還沒結束；任何段（含決勝） | （同上） |
| 16 | `rounds_left_1` | 同上，剩 1 回合（最後一回合） | （同上） |

`recall_land` 不是戲的事件：它由 `do:land_noted_claim` 使用。`keystone_break` 由 `do:break` 使用。

## 2. 戲的狀態（整場一份，固定的數字鍵）

ref `drama.DramaState`；`to_map()` 給建議的鍵名。開場時全部歸零。

| 鍵 | 欄位 | 編碼 | 何時改 |
|---|---|---|---|
| `dStg` | stage | 0 進入事態、1..N 段、N＋1 決勝 | `stage_open` |
| `dRsn` | reason | 進入事態正在問／剛回答的理由 id（0 無） | `entry_reason`、`entry_correct`、`entry_wrong` |
| `dEnt` | entry | 0 未定、1 贏、2 輸 | `entry_end` |
| `dSw` | stages_won | 贏的段數 | `stage_end`（取事件的 stages_won） |
| `dNote` | note | 筆記上待議的說法：說法在章資料的索引＋1（0 無；D01 的順序＝`d01s_debate.json` 的 `claims`） | `claim_noted` 設、`recall_land` 清 |
| `dRnd` | round | 正在播的回合（開場 0） | 每回合播放開始 |
| `dHeld` | held | 1＝這回合是記下或擋下的回合 | 每回合播放開始設、結束清 |
| `dScR` | scene_round | 最後一次播「接上／截斷／拆台」戲段的回合 | 播那種戲段時 |
| `dP<n>` | played[n] | 索引第 n 列（0 起）播過＝1 | 播出時（含 prefix） |
| `dF<i>` | flags[i] | 藉口旗標 i：0 未設，否則＝設下的回合 | §2.3 |

**事件的順序就是更新的順序**：每筆事件先依上表更新狀態，再選戲（例：`entry_end` 先設 `dEnt` 再選 `entry_win`／`entry_lose`；`stage_open` 先設 `dStg` 再選開場戲）。

### 2.1 每筆事件另外帶的值（`Ctx`，不存）

| 值 | 來源 |
|---|---|
| claim、card | 事件欄位 |
| stage_won、stage_claim_broken | `stage_end` 的 won、thesis_broken |
| topic_closed | `claim_refused`：事件的 belongs ＜ stage（說法所屬的段已談過） |
| opp_hp、opp_off_guard | **回合開始**時他的可信度與是否破防（§16.7 (c) 用回合開始的值；`d1State` 回合前的值） |
| player_pct、opp_pct | 回合結算後雙方可信度的百分比（＝`round_limit` 事件的兩欄） |

### 2.2 條件的文法與代碼

```
expr  := and ('|' and)*            '|' 或
and   := unary ('&' unary)*        '&' 且（比 '|' 先結合）
unary := '!' unary | '(' expr ')' | term       '!' 否定後面整個 unary，比較式也整個否定（!stages_won>=2）
term  := 布林詞 | flag:<旗標> | played:<戲段> | reason=<整數> | stages_won<op><整數> | opp_hp<op><整數>% | player_pct<op>opp_pct
op    := >= | <= | > | < | =
```

空字串＝成立。沒有空白。流圖不解析文字：用 ref `drama.flow_tables()` 產生的 **DNF 表**（析取標準式：幾個子句「或」起來，每個子句是幾個詞「且」起來）。

| 代碼 | 詞 | 成立條件 | op／arg |
|---|---|---|---|
| 1 | `entry_won` | `dEnt` ＝ 1 | |
| 2 | `reason` | `dRsn` op arg | arg＝理由 id |
| 3 | `stage_won` | Ctx.stage_won | |
| 4 | `stage_claim_broken` | Ctx.stage_claim_broken | |
| 5 | `noted_claim` | `dNote` ≠ 0 且那個說法所屬的段 ＝ `dStg` | |
| 6 | `note_pending` | `dNote` ≠ 0 | |
| 7 | `topic_closed` | Ctx.topic_closed | |
| 8 | `stages_won` | `dSw` op arg | |
| 9 | `opp_hp` | 回合開始他的可信度 × 100 op arg × 上限 | arg＝百分比 |
| 10 | `opp_off_guard` | 回合開始他處於破防 | |
| 11 | `player_pct?opp_pct` | player_pct op opp_pct | |
| 12 | `flag` | `dF<arg>` ＞ 0 | arg＝旗標號 |
| 13 | `flag_set_this_round` | `dF<arg>` ＝ `dRnd`（arg ＝ −1：任一旗標） | arg＝同一條件裡點名的那個旗標；條件沒點名或點了好幾個時 −1 |
| 14 | `played` | `dP<arg>` ＝ 1 | arg＝索引列號 |

op 代碼：0 無（布林）、1 `=`、2 `>=`、3 `<=`、4 `>`、5 `<`。否定寫在 DNF 的 `neg` 欄（1＝這個詞要不成立）。

D01 的全部條件（`flow_tables()["cond"]`，依出現順序編號；0＝恆真）：

| id | 條件 | DNF |
|---|---|---|
| 1 | `reason=1` | reason=1 |
| 2 | `reason=2` | reason=2 |
| 3 | `reason=3` | reason=3 |
| 4 | `entry_won` | entry_won |
| 5 | `!entry_won` | NOT entry_won |
| 6 | `stage_won` | stage_won |
| 7 | `!stage_won` | NOT stage_won |
| 8 | `stage_won&stage_claim_broken` | stage_won AND stage_claim_broken |
| 9 | `stage_won&!stage_claim_broken` | stage_won AND NOT stage_claim_broken |
| 10 | `flag:excuse_candle&!flag_set_this_round` | flag:excuse_candle AND NOT flag_set_this_round |
| 11 | `!played:act1_cut_11&!played:act1_cut_03A&!played:act1_cut_12A` | NOT played:act1_cut_11 AND NOT played:act1_cut_03A AND NOT played:act1_cut_12A |
| 12 | `topic_closed` | topic_closed |
| 13 | `note_pending` | note_pending |
| 14 | `noted_claim` | noted_claim |
| 15 | `!played:final_09A` | NOT played:final_09A |
| 16 | `stages_won>=1&(opp_hp<=50%\|opp_off_guard)` | stages_won>=1 AND opp_hp<=50% OR stages_won>=1 AND opp_off_guard |
| 17 | `player_pct>opp_pct` | player_pct>opp_pct |
| 18 | `player_pct<=opp_pct` | player_pct<=opp_pct |
| 19 | `stage_claim_broken` | stage_claim_broken |
| 20 | `!stage_claim_broken` | NOT stage_claim_broken |
| 21 | `played:act1_cut_11` | played:act1_cut_11 |
| 22 | `flag:excuse_only_uncle` | flag:excuse_only_uncle |
| 23 | `!flag:excuse_only_uncle` | NOT flag:excuse_only_uncle |
| 24 | `stages_won>=2` | stages_won>=2 |
| 25 | `stages_won>=1&!stages_won>=2` | stages_won>=1 AND NOT stages_won>=2 |
| 26 | `!stages_won>=1` | NOT stages_won>=1 |

（`ref/tests/test_v2_drama_lines.py::test_doc_condition_table` 檢查這張表與資料一致。）

### 2.3 藉口旗標（`drama.excuse_flags` 的 `set_when` 寫成確切的規則）

| 號 | 旗標 | 播出這些字串之一時設 | 這些戲段播完時設 | 讀它的 |
|---|---|---|---|---|
| 0 | `excuse_candle` | `CARD_D01_L1_RETRACT`（他說出 L1′，或周旋改口重提 L1：同一句藉口）、`CARD_D01_L1R_PUSH`（用強辯說出 L1′）、`CUT_D01_03A_L1`（03A 或 12A 打掉 L1） | `act1_win_cut` | `act1_03A_callback` |
| 1 | `excuse_only_uncle` | `CARD_D01_L2_DOWN` | — | `final_open` 第 4～7 行 |
| 2 | `excuse_unknown_codicil` | — | `act1_win_cut`、`act1_win_links`、`act1_lose` | 沒有（`final_cut_10B` 自帶回咬） |

* 「播出」包括戲段的行：行的 `existing_id`（換詞後）就是那個字串。值＝設下時的 `dRnd`；已設的不再改。
* **只有真的播出才設**（寫手審 release 1 時確認）：說法事件本身不設旗標；戲段沒演（`once` 用掉、條件不成立、留到以後、`claim_scenes=False`）時，設它的是實際播出的那句預設台詞（例：截斷 L2 而沒有戲段時，他被打下的 `CARD_D01_L2_DOWN`），被戲段取代而沒播的預設台詞不設。ref 一直是這樣做的（`lines._Staged.emit` 先拿掉被取代的台詞，再對播出的每一行呼叫 `drama.note_line`）；`ref/tests/test_v2_drama_lines.py::test_excuse_flags_follow_played_lines` 檢查每個旗標的值＝第一個（非記下／擋下的）回合裡播出那句或那段戲的回合，戲段開與關都是。畫面：戲段列在顯示時（`lineP`）、播放的台詞在那一步顯示時（被取代而清空的不算）、戲段在播完時設。
* **記下／擋下的回合（`dHeld` ＝ 1）不設任何旗標**（§16.9）；開場（回合 0）也不設。
* `act1_win_links` 不設 `excuse_candle`（它沒有那句藉口）。

## 3. 流圖要建的表（`drama.flow_tables()`）

| 表 | 一列 | 欄 |
|---|---|---|
| `d1Scene` | 索引一列（順序＝索引） | `no`、`scene`、`kind`（1／2）、`stage`（段號／−1）、`events`（位元：1 << 事件代碼）、`claims`（`|` 分隔，空＝任何）、`card`（空＝任何）、`cond`、`next`（0～3）、`next_scene`（索引列號，−1）、`next_line`（字串 ID）、`next_do`（1／2）、`once` |
| `d1SceneRow` | 索引裡的戲段的一行 | `scene`（索引列號）、`line`、`who`（`SPK_*`／空）、`key`（`existing_id`，空＝新台詞）、`ident`（`<scene>:<line>`，新台詞的字串 ID）、`left`、`center`、`right`、`face`、`light`、`fx`、`cond`、`swap_claim`、`swap_key`（同序 `|` 分隔）、`claim_fill`（1＝台詞有 `{claim}`） |
| `d1SceneCond` | DNF 的一個詞 | `cond`、`clause`（1..）、`code`、`op`、`arg`、`neg` |

新台詞的字串：`ident` 對 `scenes_en.csv`／戲段檔的 zh-TW（建議產生成字串表的 `SCN_D01_<scene>_<line>` 一類的鍵，這份規格不決定鍵名）。

## 4. 選擇規則（`drama.play_event`）

一筆事件 E（已依 §2 更新狀態）：

1. **候選**：索引列 r 依序，全部成立才算：E 的代碼在 r 的 `events` 裡；`r.stage` 是 −1 或等於 `dStg`；`claims` 空或含 E 的說法；`card` 空或等於 E 的牌；`once` ＝ 0 或 `dP<r>` ＝ 0；`cond` 成立。
2. **鏈頭優先**：某候選的 `next` 是 `scene:X` 時，X 不當候選（它要在鏈裡、在前一段之後播；22_debate_drama.md `9d3db8f`：「被別人的 `next` 指到的場景不參加上一條的比較」）。
3. **prefix**：候選中第一個 `kind` ＝ prefix 的先播（播完記 `dP`）。它不佔「一回合一段」。
4. **主戲段**：候選中第一個 `kind` ＝ scene 的。E 是接上／截斷／拆台而 `dScR` ＝ `dRnd`（這回合已播過一段）→ 不播。
5. 播主戲段：記 `dP`；E 是接上／截斷／拆台時 `dScR` ← `dRnd`。行依序：逐行條件不成立的行跳過；換詞表有 E 的說法的列 → 那一行改播 `swap_key`；`{claim}` 填筆記上那個說法的短標（`CLM_D01_<說法>_SHORT`）。
6. **next**：
   * `scene:X`：X 的段號吻合（−1 或 ＝ `dStg`）、`once` 沒用掉、`cond` 成立 → 依 5 播 X，再看 X 的 next；否則跳過（「條件不符的 next 直接跳過」）。
   * `line:K`：論戰後接字串 K。D01 只有時限的兩段，K 必須是論戰後 S07 台詞的第一句（§7）。
   * `do:land_noted_claim`：這次 lock 有 `recall_land`（提回的說法 c）→ 找 c 的「接上」版：把 E 換成 `claim_land`、說法 c 再跑 1、4 的候選（不看 `dScR`），有的話播它**從第 2 行起**（第 1 行是她的說法台詞，記下時說過了），記 `dP`，不改 `dScR`；沒有的話播她的說法台詞 `CLM_D01_<c>_LINE`。沒有 `recall_land` → 什麼都不做。
   * `do:break`：論破由規則判定（`keystone_break`＋`ronpa` 紀錄照常播 `STATE_D01_SHF_BREAK`、L005）；這一回合他的周旋重提（改口）台詞不播（§5.1）。戲段不改判；測試確認戲段播出的回合都有 `keystone_break`。

「被反駁擋下的回合保留到下次」不需要狀態：擋下就沒有 `claim_land`，戲段沒播、`dP` 沒記。

接上版與截斷版是不同的戲段，各自 `once`，所以各播一次。第 1、2 段的接上戲與 `act1_cut_*` 是 `stage` `any`：那一段沒演到的，決勝第一次打出來照樣演（`once`、一回合一段不變）；`method_cut_*` 只在第 1 段（9d3db8f）。

**說法戲段的開關**（給分兩步做的畫面）：`staged_debate_steps(..., claim_scenes=False)`／`play_event(..., claim_scenes=False)` 把「說法層級」的列（`kind` prefix，或 `events` 全是 `claim_land`／`claim_cut`／`claim_dismantle` 的列，`drama.claim_level`）當成不在索引裡：候選不看它們、鏈不接它們、`do:land_noted_claim` 找不到接上版而播說法台詞。結構性的戲（進入事態、開場、記下／擋下、提回、段的結果、結尾）照播。預設開。

## 5. 一回合的播放（`lines.round_steps` 分段模式）

步驟（`Step`）多兩種：`kind` ＝ `scene`（戲段的一行：`scene`、`row`、`line`＝`existing_id`／換詞後的字串或 `<scene>:<line>`、`who`、`staging`＝left, center, right, 表情, 燈光, fx、`args`＝`{claim}` 的值）與 `pick`（進入事態她出示觀察卡的那一刻，`args` 的 `card`＝卡的字串 `ENT_D01_<n>`；答對時沒有台詞也沒有系統台詞〔畫面上不顯示〕，答錯時 `sys`＝卡的字串，見 §6）。其他步驟同 `docs/flows.md` §4.12（每筆紀錄＝前置步＋主步＋後置步）。`args` 也帶系統台詞的數字（只給 `routes_acts_lines.md` 看；畫面照舊自己填）：可信度與傷害一律是整數（四捨五入、不小於 0，`lines._whole`，同分段畫面的量表）。

回合開始：`dRnd` ← 回合；`dHeld` ← 這回合有 `claim_noted`／`claim_blocked`。

### 5.1 說法的戲（接上／截斷／拆台）

* **插入點**：`round` 紀錄（她說出說法的那一步）。選擇用這回合的事件往後看找到的 `claim_land`／`claim_cut`／`claim_dismantle`（一回合最多一個），狀態是這回合播放開始時的狀態。理由：戲段的第一行就是她的說法台詞，放在事件紀錄的位置（論證的系統台詞之後）會倒過來。
* `round` 紀錄的前置步順序：`BEAT_D01_REDCRACK_1`、`BEAT_D01_09A_1`、L011（照舊）→ **prefix 的行** → 截斷的開口 `SHF_D01_CUT_OPEN_n`（有主戲段時不播、輪流的計數不動）→ **主戲段的行**（取代她的說法台詞）；後置步照舊（亞瑟的詭辯提示、通靈板）。
* **主戲段取代的預設台詞**：
  1. 這次交手的說話：她的說法台詞、截斷的開口、`pAttach` 的主台詞（承接台詞或他的反應）、成功的 `intercept`／`dismantle` 的主台詞（他被打下的那句）。系統台詞（`SYS_D01_ATTACH`、`CUT_*`、`KEY_*`、`DISMANTLE`…）照播。
  2. 這回合任何一步的台詞等於主戲段某一行的 `existing_id`（例：`REACT_D01_09A_1/2/3`、`BEAT_D01_07A_2`、`REACT_D01_08B`、`CARD_D01_L2_DOWN`、`CARD_D01_L5_DOWN`、`CUT_D01_03A_L1`）。
  3. 小表 `drama.EXTRA_REPLACED`：`any_07` 另外取代 `BEAT_D01_07A_1`（瑪莎倒抽一口氣；戲段第 3 行由她開口）。
  
  這三條涵蓋寫手的註記：`final_09A`、`any_07`、`final_08B` 不再播預設的反應，`CARD_D01_L5_DOWN` 只在 L5 不是被 08A／10A／10B 的戲段打掉時（例如拆台）單獨播。
* prefix（`act1_03A_callback`）不取代任何東西：播完接戲段或照常的交手。
* **論破的戲之後**：這回合播的主戲段的 `next` 是 `do:break` 時，他這一回合周旋重提（改口）的台詞（`reraise` 紀錄的主台詞）不播；回復、論證等系統台詞與數字照舊（9d3db8f：「`do:break` 的戲演完直接論破，他同一回合的周旋、改口台詞不播」）。依 `next` 判斷，不看戲段名。

### 5.2 記下與擋下的回合（`dHeld` ＝ 1）

* `round` 紀錄只播她的說法台詞（說法「不算說過」：紅色裂紋提示、09A 提示、詭辯提示、通靈板的演出都不播）。
* `claim_noted` 紀錄：前置步 `deflect_method`／`deflect_opp`（依段），主步 `SYS_D01_SEG_NOTED`（`{claim}`＝說法全名 `CLM_D01_<說法>`）。
* `claim_blocked` 紀錄：前置步 `deflect_past`（已談過的段；同時筆記已滿也是它）或 `deflect_full`，主步 `SYS_D01_SEG_BLOCKED`。
* 他的行動照舊播（立論／強辯的台詞；他反駁時 `rebut_void` 沒有台詞；他的論證造成的傷害沒有系統台詞，同拆台回合）。
* 尾巴的心理牌註記與私事不播（沒說出口）；援護沒觸發照播 `SYS_D01_COVER_WASTED`（§16.13）。不設旗標。

### 5.3 換段（同一次 lock 的後段）

依紀錄順序：

1. **回合的尾巴**（`HACHIKU_KEEP`、`PSYCH_NOTE`、`PRIVATE`、`COVER_WASTED`）移到 `stage_end` 之前（它們說的是這一回合）。
2. `thesis_void`、`retract_card`、`card_dropped` 沒有台詞（`method_win` 第 1 行就是改口）。
3. `stage_end`：前置步＝結果戲段（警督說出誰有理），主步沒有台詞（16.14：不播 `UI_V2_SEG_RESULT_*`；畫面的筆記多一行 `UI_V2_SEG_NOTE_DONE_*`），之後才是下一段的開場；結果戲段（`method_win`／`method_lose`／`act1_win_cut`／`act1_win_links`／`act1_lose`）。它們的 `next` 指向下一段的開場，但那時 `dStg` 還是舊段，依規則 6 跳過。
4. `stage_open`：後置步＝開場戲段（16.14 起沒有字卡，從第 2 行起）→ 鏈 `recall`（`noted_claim`）→ `do:land_noted_claim`。論破條件不再加在後面（6）。
5. 提回的紀錄（`recall_land` 之前可能有紅色裂紋的 `pDmg`、`redCrack`）：`pDmg|contradiction` 播亞瑟 `BEAT_D01_REDCRACK_1`、矛盾的兩句 `EXCL_*_CATCH`／`_SELL`（對象取公開紀錄裡最早的互斥說法，含這回合說的）、`SYS_D01_REDCRACK`，與一般接上相同；`recall_land` 主步 `SYS_D01_SEG_RECALLED`（`{claim}` 全名），後置步：詭辯（非心理牌）`SYS_D01_CRACK`、第一次心理牌 `SYS_D01_PSYCH_NOTE`、私事 `SYS_D01_PRIVATE`（每個說法一次）。
6. **論破條件**（16.14 起不是播放的一步；`lines.advice`：玩家在決勝的選擇畫面按「問亞瑟的意見」時亞瑟說的話，第 1、2 段時是 `UI_V2_SEG_GOAL`）：贏的段數 ＝ N → `UI_V2_SEG_BREAK_ALL`；`break_need` 沒有值（0 段）→ `UI_V2_SEG_BREAK_NONE`；其他 → `UI_V2_SEG_BREAK_SOME`（`{n}` ＝ 決勝站著的節，含剛提回的）。論破提示（`UI_V2_RONPA_READY`，`lines.break_ready`：決勝、他這回合破防、不在殘局、`break_need` 有值、站著的決勝節＋1 ≥ 需要的節數）亮著時改說 `UI_V2_SEG_BREAK_READY`，取代 `_ALL`／`_SOME`（企劃 eb46710；條件是行動之前的提示，不是論破之後才播的 `SYS_D01_SEG_CHAIN_READY`）。

### 5.5 回合開始的戲（`lines.round_start_event`／`press_steps`；事件 14～16）

一回合開始、玩家選行動之前，最多一個事件：整場剩 4 回合 → `rounds_left_4`（`van_near`），剩 1 回合 → `rounds_left_1`（`van_here`，接著時限結局原本的第一句；設計 ca69901，囚車）；否則若是一段的最後一回合 → `stage_last_round`（下面）。同一回合兩者都成立時只播囚車（段的那一句不播）。播在上一回合的播放之後，所以那一次播放裡的開場戲（換段）在前、囚車在後。各 `once`；論戰已結束不播。`ref/tests/test_v2_drama_lines.py::test_police_van_at_four_and_one_rounds_left`、`::test_police_van_wins_over_the_stage_last_round_and_follows_an_opening`。

段的最後一回合（事件 14 `stage_last_round`）：

一段（不是決勝）的最後一回合開始、玩家選行動之前（`State.stage_round + 1 ＝ stage_limit`、沒有結果；第 1 段進入事態輸了只有 2 回合時是第 2 回合）：以這個事件選戲（`method_press`／`act1_press`，`once`），播在上一回合的播放之後、選擇畫面之前。段在最後一回合之前就結束（主張被打掉）時不播；決勝不播。戲的狀態是上一回合播完的狀態（`dRnd` 還是上一回合的），所以條件不能讀回合的值（§1）。`staged_debate_steps` 的每一回合多一欄 `press`。測試：`ref/tests/test_v2_drama_lines.py::test_stage_last_round_plays_once_per_stage_at_its_last_round`。

### 5.4 分段模式其他的改變

* 改口牌 X′：上面「改口牌的字串」。
* 要害論點的系統台詞：截斷打掉而論破 `SYS_D01_KEY_BREAK`（照舊）；拆台打掉而論破 `SYS_D01_SEG_KEY_TOPPLE`；打掉但沒有論破：決勝前 `SYS_D01_SEG_KEY_STAGE`、決勝 `SYS_D01_SEG_KEY_FINAL`（截斷與拆台都是；取代 `SYS_D01_KEY_NORMAL`）。
* 鏈長論破的前一步：`SYS_D01_SEG_CHAIN_READY`（取代 `SYS_D01_CHAIN_READY`）。
* `SYS_D01_CHAIN_NOBREAK`：只在決勝；條件改為「這回合接上、站著的決勝節數夠（§16.7 依贏的段數）、他結算時沒有破防」。
* 互斥的一對都有台詞（9d3db8f 補了 `EXCL_D01_01B_W1A_*`）；ref 仍保留「沒有台詞就只播 `SYS_D01_REDCRACK`」的退路。

## 6. 開場（`lines.staged_opening`）

1. `SCR_D01_S07_L001`（旁白）。L002、L003 不播（章 0.3）。
2. 進入事態：`entry.start` 的事件（`entry_start` → `entry_open`；`entry_reason` → `entry_reason_<n>`）。每次她出示一張卡：一步 `pick`，接著 `entry.answer` 的事件：答對 `entry_answer_<n>` 再 `entry_reason_<n+1>`；答錯 `entry_wrong` 再 `entry_reason_<n>`（同一理由再問一次）。卡上的字是第三人稱的筆記，不是她說的話（寫手審 release 1）：**答對**時 `pick` 不顯示任何東西，直接接 `entry_answer_<n>`；**答錯**時 `pick` 把卡的字放在系統字幕（`sys`，沒有說話者），再接 `entry_wrong`。測試 `ref/tests/test_v2_drama_lines.py::test_entry_pick_shows_no_line_of_hers`；最後 `entry_end` → `entry_win`／`entry_lose`。（索引裡 `entry_open → entry_reason_1`、`entry_answer_n → entry_reason_n+1`、`entry_answer_3 → entry_win` 的鏈在那一刻條件還不成立〔理由還沒換、結果還沒定〕，依規則 6 跳過，由事件播出：結果相同、不會重播。）
3. `SCR_D01_S07_L004`（系統）。
4. 第 1 段開場：`debate_start_events` 的 `stage_open` → `method_open`（從第 2 行起，沒有字卡）。`entry_win`／`entry_lose` 的 `next: scene:method_open` 在進入事態時段號不符而跳過，所以 L004 夾在中間（章 0.3 的順序）。

## 7. 結尾

* **時限**（`round_limit` 紀錄）：後置步 `timeout_win`（我方百分比較高）或 `timeout_lose`；它取代論戰結束紀錄的 `UI_V2_TIME_UP`（`drama.EVENT_REPLACED`）。輸了照舊在結束紀錄後播 `SCR_D01_S07_L016`。
* 論戰後（`lines.staged_outro`，與今天的 vn 相同）：贏 `L012`～`L015`、輸 `L017`～`L019`。時限戲段的 `line:` 必須等於第一句，不同就丟例外。
* 其他結局照舊（論破、殘局、最後一張牌、§7.5、放棄）。

## 8. 待確認（SPEC-QUESTION，程式碼裡同名標記）

狀態：**定**＝企劃已確認或已改資料（`9d3db8f`）；**換**＝原本的變通已由真字串或新規則取代；**待**＝仍照 ref 的讀法、等企劃。

| 號 | 狀態 | 地方 | 問題 | 做法 |
|---|---|---|---|---|
| D1 | 定 | `entry_*` 的 `requires` | `reason=<n>` | 22_debate_drama.md 的詞表已收：警督正在問第 n 個理由 |
| D2 | 待 | 索引的 `next: scene:` | 進入事態與換段的鏈和事件重複 | 鏈在條件／段號不符時跳過，由事件播；只有 `→ recall` 真的靠鏈 |
| D3 | 定 | 索引順序 | `recall` 排在 `final_open` 前面 | 鏈頭優先（§4 規則 2），企劃已寫進 22_debate_drama.md |
| D4 | 待 | `do:break` | 條件成立但論戰因別的原因結束（沒有論破）時戲段播不播 | 條件成立就播；測試的全部論戰都沒有這種情形 |
| D5 | 定 | 插入點 | 說法的戲放在哪一步 | 她說出說法的那一步（§5.1）；企劃看過 `routes_acts_lines.md` 同意 |
| D6 | 待 | 提回 | 提回的接上版算不算「一回合一段」、prefix 要不要播 | 不算；prefix 不播 |
| D7 | 待 | `flag_set_this_round` | 指哪個旗標、何時算設下 | 同一條件點名的旗標；播出時才設 |
| D8 | 待 | 旗標 | 記下的回合「不設藉口旗標」是否也適用他的台詞 | 記下／擋下的回合一律不設 |
| D8b | 待 | `excuse_candle` | 用強辯說出 L1′（`CARD_D01_L1R_PUSH`）算不算「說出 L1′」 | 算 |
| D9 | 待 | 時限 | `UI_V2_TIME_UP` 與 L016 | 戲段取代 TIME_UP；L016 照舊 |
| D10 | 待 | 換段標題 | `UI_V2_SEG_N` 要不要當系統台詞播 | 不播；開場戲段的字卡就是標題 |
| D11 | 定 | 段的結果 | 系統台詞與結果戲段的先後 | 戲先、系統台詞後、再接下一段開場（企劃 9d3db8f；原本的讀法相反） |
| D12 | 待 | 論破條件 | 要不要一句台詞、何時 | 決勝開場一次（提回之後） |
| D13 | 待 | 記下的回合 | 她的說法台詞播不播；他論證的傷害有沒有系統台詞 | 播；沒有 |
| D14 | 定 | 提回 | 紅色裂紋、詭辯、私事、心理牌的句子與順序 | §5.3 第 5 點（企劃同意） |
| D15 | 待 | 尾巴 | 換段的回合尾巴放哪 | 放在 `stage_end` 前 |
| D16 | 待 | 保留的提示 | `BEAT_D01_09A_1`、亞瑟的詭辯提示要不要被戲段取代 | 保留 |
| L3、L7 | 換 | 改口牌 | 沒有 `_PUSH`、`_DOWN`、短標 | 9d3db8f 的 `CARD_D01_XR*` 與 `retract.loc` |
| L6 | 換 | 互斥 | `EXCL_D01_01B_W1A_*` 不存在 | 9d3db8f 已補 |
| L8 | 換 | 舊系統台詞 | `KEY_NORMAL`、`CHAIN_READY` 的字面、拆台抓漏洞沒有台詞 | 9d3db8f 的 `SYS_D01_SEG_*`（§5.4） |
| L9 | 換 | 12A | 預設反應 `REACT_D01_12A` 配不上新 12A | 9d3db8f 的分段版同名字串（§1「同名字串」） |
| K1 | 待 | 截斷版的抓漏洞戲 | `act3_dismantle_L2` 在截斷時也演（9d3db8f），但要 L2 決勝時還在他手上：第 1 段的最後一回合 AI 會強制打出主張，所以平常打不到；只有「拆台沒論破→他周旋重提 L2→再截斷」或 AI 做不出的強制重播 | 測試用一場強制重播（`KEY_CUT`）確認；請企劃確認這條路是否需要 |
