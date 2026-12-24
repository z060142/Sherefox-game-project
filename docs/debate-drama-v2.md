# v2 分段論戰的戲（D01，畫面播放規格）

給論戰畫面（`tools/gen_debui_v2.py` 產生的流圖）的作者：分段論戰裡**每一回合播哪些台詞、系統台詞與戲段、依什麼順序**。判準是 ref：

* `ref/src/sherefox_ref/v2/drama.py`：讀表、條件、戲段選擇（純函式、全部查表）。
* `ref/src/sherefox_ref/v2/lines.py` 的分段模式（章節資料有 `acts` 時自動生效；`d01` 舊資料的輸出一行不變）：`staged_opening`、`round_steps`、`staged_outro`、`staged_debate_steps`。
* 測試：`ref/tests/test_v2_drama.py`（讀表失敗、文法、選擇規則逐條）、`ref/tests/test_v2_drama_lines.py`（8 條路線＋360 場種子論戰的不變量與覆蓋、`ref/routes_acts_lines.md` 是最新的）。
* 給企劃看的逐步文字：`ref/routes_acts_lines.md`（`uv run python -m sherefox_ref.v2.routes_acts_lines routes_acts_lines.md`）。

依據：設計 repo `d479073` 的 `v2/00_core_rules.md` §16（0.7.2）、`v2/22_debate_drama.md`、`v2/11_demo_chapter.md` 0.3、`v2/demo/` 的戲段表。表的複本在 `ref/data/d01s_drama/`（逐位元組，見該處 README）。規則與事件見 `docs/debate-engine-v2.md` §9；畫面原本的播放方式見 `docs/flows.md` §4.12。

## 1. 輸入的表（`ref/data/d01s_drama/`）

| 檔 | 內容 |
|---|---|
| `scene_index.csv` | 每段戲一列：`scene, kind, file, stage, event, claims, card, requires, next, once`。**列的順序有意義**（同一事件多段符合時取最前的） |
| `scene_line_conditions.csv` | 逐行條件：`scene, line, requires`（不成立的那一行不播） |
| `scene_line_swaps.csv` | 依說法換台詞：`scene, line, claim, text_id`（事件的說法是 `claim` 時，那一行改播字串 `text_id`） |
| `entry_scenes.csv` … `ending_scenes.csv`、`bridge_scenes.csv` | 戲段的行：`scene, condition, line, speaker, zh-TW, existing_id, left, center, right, cedric_face, light, fx, line_condition`（`condition`／`line_condition` 只給人看） |
| `scenes_en.csv` | 新寫的行的英文（`existing_id` 非空的行用該字串的英文） |
| `acts_strings.csv` | 新字串（W1A、新 12A、L5、F3、進入事態的三張觀察卡）；同 ID 時蓋過 `strings_d01.json`（12A 的新台詞） |
| `ui_strings_d01.csv` | 設計的 UI 字串（含 `UI_V2_SEG_*`、`SYS_D01_SEG_*`；repo 的 `source/localization/d01/` 那份還沒有這些列） |

**固定的詞**（`drama.py` 讀表時逐一檢查，表外的值一律 `DramaDataError`）：

| 欄 | 可用的值 | 代碼 |
|---|---|---|
| `kind` | `scene`、`prefix` | 1、2 |
| `stage` | `entry`、`法`、`機`、`final`、`any`（章的 `acts.order` 的爭點名都可用） | 段號：`entry` 0、第 i 段 i、`final` N＋1（D01：3）、`any` −1 |
| `event` | 下表 | 1～13 |
| `next` | `scene:<索引裡的戲段>`、`line:<字串>`、`do:land_noted_claim`、`do:break` | 0 無、1 scene、2 line、3 do（do：1 land_noted_claim、2 break） |
| `once` | 0、1 | |
| `speaker` | Sherefox、塞德里克、亞瑟、巴斯克維爾、海德太太、布里格斯、瑪莎、艾琳、旁白、空白（字卡） | `SPK_*`（旁白與字卡沒有名牌，寫空字串） |
| `left`／`center`／`right` | Sherefox／空白或六位旁人／塞德里克 | |
| `cedric_face` | 鎮定、不安、動怒、被逼到角落 | |
| `light` | 空白、`cold`、`spot_c`、`spot_r` | |
| `fx` | 空白、`card`、`flash`、`shake`、`speed`、`zoom_r` | |

另外檢查：索引的戲段在指定的檔裡有行、行號 1..n 連續；`claims`／`card` 是章裡的說法與牌；`existing_id`、`text_id`、`line:` 是存在的字串；逐行條件與換詞指到存在的行；新寫的行都有英文；`drama.excuse_flags` 的旗標名與 §2.3 的表相同（章節資料沒有 `drama` 段時不比對）。`bridge_scenes.csv` 的 `search_permit` 不是論戰的戲（蒐證前播），讀表時檢查、不進索引。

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
| 11 | `topic_closed` | topic_closed |
| 12 | `note_pending` | note_pending |
| 13 | `noted_claim` | noted_claim |
| 14 | `!played:final_09A` | NOT played:final_09A |
| 15 | `stages_won>=1&(opp_hp<=50%\|opp_off_guard)` | stages_won>=1 AND opp_hp<=50% OR stages_won>=1 AND opp_off_guard |
| 16 | `player_pct>opp_pct` | player_pct>opp_pct |
| 17 | `player_pct<=opp_pct` | player_pct<=opp_pct |
| 18 | `stage_claim_broken` | stage_claim_broken |
| 19 | `!stage_claim_broken` | NOT stage_claim_broken |
| 20 | `played:act1_cut_11` | played:act1_cut_11 |
| 21 | `flag:excuse_only_uncle` | flag:excuse_only_uncle |
| 22 | `stages_won>=2` | stages_won>=2 |
| 23 | `stages_won>=1&!stages_won>=2` | stages_won>=1 AND NOT stages_won>=2 |
| 24 | `!stages_won>=1` | NOT stages_won>=1 |

（`ref/tests/test_v2_drama_lines.py::test_doc_condition_table` 檢查這張表與資料一致。）

### 2.3 藉口旗標（`drama.excuse_flags` 的 `set_when` 寫成確切的規則）

| 號 | 旗標 | 播出這些字串之一時設 | 這些戲段播完時設 | 讀它的 |
|---|---|---|---|---|
| 0 | `excuse_candle` | `CARD_D01_L1_RETRACT`（他說出 L1′，或周旋改口重提 L1：同一句藉口）、`CUT_D01_03A_L1`（03A 或 12A 打掉 L1） | `act1_win_cut` | `act1_03A_callback` |
| 1 | `excuse_only_uncle` | `CARD_D01_L2_DOWN` | — | `final_open` 第 4～7 行 |
| 2 | `excuse_unknown_codicil` | — | `act1_win_cut`、`act1_win_links`、`act1_lose` | 沒有（`final_cut_10B` 自帶回咬） |

* 「播出」包括戲段的行：行的 `existing_id`（換詞後）就是那個字串。值＝設下時的 `dRnd`；已設的不再改。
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
2. **鏈頭優先**：某候選的 `next` 是 `scene:X` 時，X 不當候選（它要在鏈裡、在前一段之後播）。
3. **prefix**：候選中第一個 `kind` ＝ prefix 的先播（播完記 `dP`）。它不佔「一回合一段」。
4. **主戲段**：候選中第一個 `kind` ＝ scene 的。E 是接上／截斷／拆台而 `dScR` ＝ `dRnd`（這回合已播過一段）→ 不播。
5. 播主戲段：記 `dP`；E 是接上／截斷／拆台時 `dScR` ← `dRnd`。行依序：逐行條件不成立的行跳過；換詞表有 E 的說法的列 → 那一行改播 `swap_key`；`{claim}` 填筆記上那個說法的短標（`CLM_D01_<說法>_SHORT`）。
6. **next**：
   * `scene:X`：X 的段號吻合（−1 或 ＝ `dStg`）、`once` 沒用掉、`cond` 成立 → 依 5 播 X，再看 X 的 next；否則跳過（「條件不符的 next 直接跳過」）。
   * `line:K`：論戰後接字串 K。D01 只有時限的兩段，K 必須是論戰後 S07 台詞的第一句（§7）。
   * `do:land_noted_claim`：這次 lock 有 `recall_land`（提回的說法 c）→ 找 c 的「接上」版：把 E 換成 `claim_land`、說法 c 再跑 1、4 的候選（不看 `dScR`），有的話播它**從第 2 行起**（第 1 行是她的說法台詞，記下時說過了），記 `dP`，不改 `dScR`；沒有的話播她的說法台詞 `CLM_D01_<c>_LINE`。沒有 `recall_land` → 什麼都不做。
   * `do:break`：論破由規則判定（`keystone_break`＋`ronpa` 紀錄照常播 `STATE_D01_SHF_BREAK`、L005）。戲段不改判；測試確認戲段播出的回合都有 `keystone_break`。

「被反駁擋下的回合保留到下次」不需要狀態：擋下就沒有 `claim_land`，戲段沒播、`dP` 沒記。

接上版與截斷版是不同的戲段，各自 `once`，所以各播一次。

## 5. 一回合的播放（`lines.round_steps` 分段模式）

步驟（`Step`）多兩種：`kind` ＝ `scene`（戲段的一行：`scene`、`row`、`line`＝`existing_id`／換詞後的字串或 `<scene>:<line>`、`who`、`staging`＝left, center, right, 表情, 燈光, fx、`args`＝`{claim}` 的值）與 `pick`（進入事態她出示的觀察卡，`line`＝卡的字串 `ENT_D01_<n>`）。其他步驟同 `docs/flows.md` §4.12（每筆紀錄＝前置步＋主步＋後置步）。`args` 也帶系統台詞的數字（只給 `routes_acts_lines.md` 看；畫面照舊自己填）。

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
3. `stage_end`：主步系統台詞 `UI_V2_SEG_RESULT_WIN_CUT`／`_WIN_LINKS`／`_LOSE`，後置步＝結果戲段（`method_win`／`method_lose`／`act1_win_cut`／`act1_win_links`／`act1_lose`）。它們的 `next` 指向下一段的開場，但那時 `dStg` 還是舊段，依規則 6 跳過。
4. `stage_open`：後置步＝開場戲段（第 1 行是字卡，就是這一段的標題）→ 鏈 `recall`（`noted_claim`）→ `do:land_noted_claim`。決勝開場而沒有提回時，最後加一步論破條件（5）。
5. 提回的紀錄（`recall_land` 之前可能有紅色裂紋的 `pDmg`、`redCrack`）：`pDmg|contradiction` 播亞瑟 `BEAT_D01_REDCRACK_1`、矛盾的兩句 `EXCL_*_CATCH`／`_SELL`（對象取公開紀錄裡最早的互斥說法，含這回合說的）、`SYS_D01_REDCRACK`，與一般接上相同；`recall_land` 主步 `SYS_D01_SEG_RECALLED`（`{claim}` 全名），後置步：詭辯（非心理牌）`SYS_D01_CRACK`、第一次心理牌 `SYS_D01_PSYCH_NOTE`、私事 `SYS_D01_PRIVATE`（每個說法一次），決勝時再加論破條件。
6. **論破條件**（決勝開場一次）：贏的段數 ＝ N → `UI_V2_SEG_BREAK_ALL`；`break_need` 沒有值（0 段）→ `UI_V2_SEG_BREAK_NONE`；其他 → `UI_V2_SEG_BREAK_SOME`（`{n}` ＝ 決勝站著的節，含剛提回的）。

### 5.4 分段模式其他的改變

* 改口牌 X′ 的立論、強辯、重提都說 `CARD_D01_X_RETRACT`；被打下沒有自己的台詞（退回共用的 `REACT_D01_LIE_SOPH`）；`{node}` 用原牌的短標。
* `SYS_D01_CHAIN_NOBREAK`：只在決勝；條件改為「這回合接上、站著的決勝節數夠（§16.7 依贏的段數）、他結算時沒有破防」。
* 互斥的一對沒有台詞時（`01B`／`W1A`）只播 `SYS_D01_REDCRACK`。

## 6. 開場（`lines.staged_opening`）

1. `SCR_D01_S07_L001`（旁白）。L002、L003 不播（章 0.3）。
2. 進入事態：`entry.start` 的事件（`entry_start` → `entry_open`；`entry_reason` → `entry_reason_<n>`）。每次她出示一張卡：一步 `pick`，接著 `entry.answer` 的事件：答對 `entry_answer_<n>` 再 `entry_reason_<n+1>`；答錯 `entry_wrong` 再 `entry_reason_<n>`（同一理由再問一次）；最後 `entry_end` → `entry_win`／`entry_lose`。（索引裡 `entry_open → entry_reason_1`、`entry_answer_n → entry_reason_n+1`、`entry_answer_3 → entry_win` 的鏈在那一刻條件還不成立〔理由還沒換、結果還沒定〕，依規則 6 跳過，由事件播出：結果相同、不會重播。）
3. `SCR_D01_S07_L004`（系統）。
4. 第 1 段開場：`debate_start_events` 的 `stage_open` → `method_open`。`entry_win`／`entry_lose` 的 `next: scene:method_open` 在進入事態時段號不符而跳過，所以 L004 夾在中間（章 0.3 的順序）。

## 7. 結尾

* **時限**（`round_limit` 紀錄）：後置步 `timeout_win`（我方百分比較高）或 `timeout_lose`；它取代論戰結束紀錄的 `UI_V2_TIME_UP`（`drama.EVENT_REPLACED`）。輸了照舊在結束紀錄後播 `SCR_D01_S07_L016`。
* 論戰後（`lines.staged_outro`，與今天的 vn 相同）：贏 `L012`～`L015`、輸 `L017`～`L019`。時限戲段的 `line:` 必須等於第一句，不同就丟例外。
* 其他結局照舊（論破、殘局、最後一張牌、§7.5、放棄）。

## 8. 待確認（SPEC-QUESTION，程式碼裡同名標記）

| 號 | 地方 | 問題 | 現在的做法 |
|---|---|---|---|
| D1 | `entry_*` 的 `requires` | `reason=<n>` 不在設計的詞表裡 | 當成「目前的理由 id」 |
| D2 | 索引的 `next: scene:` | 進入事態與換段的鏈和事件重複 | 鏈在條件／段號不符時跳過，由事件播；只有 `→ recall` 真的靠鏈 |
| D3 | 索引順序 | `recall` 排在 `final_open` 前面，照「取最前」會先提回、開場戲不播 | 鏈頭優先（§4 規則 2） |
| D4 | `do:break` | 條件成立但論戰因別的原因結束（沒有論破）時戲段播不播 | 照設計：條件成立就播，`do:break` 只交給規則；測試的 368 場都沒有這種情形 |
| D5 | 插入點 | 「在事件那一步」放戲段會排在論證系統台詞之後 | 放在她說出說法的那一步（§5.1） |
| D6 | 提回 | 提回的接上版算不算「一回合一段」、prefix 要不要播 | 不算；prefix 不播 |
| D7 | `flag_set_this_round` | 指哪個旗標、何時算設下 | 同一條件點名的旗標；播出時才設，所以同回合後面才說的不算 |
| D8 | 旗標 | 記下的回合「不設藉口旗標」是否也適用他的台詞 | 記下／擋下的回合一律不設 |
| D9 | 時限 | `UI_V2_TIME_UP` 與 L016 | 戲段取代 TIME_UP；L016 照舊（章 0.3「L005～L019 照舊」） |
| D10 | 換段標題 | `UI_V2_SEG_N` 要不要當系統台詞播 | 不播；開場戲段的字卡就是標題，`UI_V2_SEG_*` 只在 HUD |
| D11 | 段的結果 | 系統台詞與結果戲段的先後 | 系統台詞先 |
| D12 | 論破條件 | 要不要一句台詞、何時 | 決勝開場一次（提回之後） |
| D13 | 記下的回合 | 她的說法台詞播不播；他論證的傷害有沒有系統台詞 | 播；沒有（同拆台回合） |
| D14 | 提回 | 紅色裂紋、詭辯、私事、心理牌的句子與順序 | §5.3 第 5 點 |
| D15 | 尾巴 | 換段的回合尾巴放哪 | 放在 `stage_end` 前 |
| D16 | 保留的提示 | `BEAT_D01_09A_1`（亞瑟在 09A 前的提醒）、亞瑟的詭辯提示要不要被戲段取代 | 保留 |
| L3、L7 | 改口牌 | 沒有 `_PUSH`、`_DOWN`、短標（`CARD_D01_X'`） | §5.4 |
| L6 | 互斥 | `EXCL_D01_01B_W1A_*` 不存在 | 只播系統台詞 |
| L8 | 舊系統台詞 | `KEY_NORMAL`（決勝前打掉 L2 也說「可信度高於 50%」）、`CHAIN_READY`（說「涵蓋爭點」）、拆台抓漏洞沒有 `KEY_BREAK`（字面是截斷） | 照舊播，待企劃決定要不要分段版 |
| L9 | 12A | 決勝裡 12A 接上的預設反應仍是 `REACT_D01_12A`（說花圈花錢），配不上新的 12A 台詞 | 照舊 |
