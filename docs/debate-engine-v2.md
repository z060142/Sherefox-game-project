# v2 論戰引擎（D01《守靈夜消失的遺囑》，v2 demo M1）

狀態：M1 草案 2026-11-19。依據：參考模型 `ref/src/sherefox_ref/v2/`（本里程碑的唯一判準：`resolve.py` 的 `resolve_round`、`policy.py` 的 `decide` 與抽籤順序契約、`results.py`、`known.py`）與 `ref/data/d01_debate.json`、`ref/data/d01_extra.json`；設計文字 `00_core_rules.md`、`11_demo_chapter.md` 只作參考。ref 的 SPEC-QUESTION 都是已定的決定，引擎照做。XTAtrium docs 04、05 §5.4、08 §8.2～§8.5a。

本里程碑只有遊戲邏輯：引擎流圖、衍生表與 headless 驗證。沒有 UI，`game.json` 沒有接上這張圖（v1 檔案一律不動）。

E1／E2（2026-11-19）：模糊預兆一律顯示「他若開口，會說」的牌（企劃 898b522，00_core_rules §15〔M2〕；§2.1 `d1TellCard`、§3.4）；亂數改用框架的 `atrium.rng.stream`，論戰有自己的種子 `d1Seed`（§3.4）。

4.4（2026-11-19）：結果區加上章節的結局（ref `epilogue.py`）：S08 的台詞、S09 報紙的版本與附加段、S10 筆記的版本與附加段（`d1EpS08`／`d1EpS09`／`d1EpS10`），名聲細項的名稱 `d1EpRep`，私事次數 `d1Privates`，好感 `d1FavInspector`／`d1FavMrsHyde`（§2.1、§2.2）；`check_debate_v2` 逐項比對，並要求預設的 60 場論戰合起來走到每一句結局台詞。

M2（2026-11-19）：`game.json` 已接上（`tools/gen_flows.py` 把 §2 的訊號、集合與衍生表加進去，`flows` 中排在 `d01_debate_ui` 之後），論戰畫面見 `docs/flows.md` §4.12、`docs/ui-contracts.md` d1debate。

## 1. 檔案與產生方式

| 檔案 | 內容 | 產生 |
|---|---|---|
| `flows/d01_debate_engine.xtflow` | 引擎：一回合結算＋下一回合對手決定＋結算結果 | `uv run tools/gen_debate_v2.py`（`--check` 只比對） |
| `data/d01/d1Claim.json` 等 7 張 | 衍生表（§5） | 同上 |
| `flows/d01s_debate_engine.xtflow`、`data/d01s/d1sClaim.json` 等 9 張 | 分段論戰引擎（§10；表見 §10.8） | 同上（同一次執行產生兩個變體） |
| `tools/gen_debate_v2.py` | 產生器：資料、狀態鍵、規則（以 Python 寫成、逐行對應 ref）；`setup(變體)` 選資料集與名稱前綴 | — |
| `tools/v2trace.py` | 追蹤編譯器（§3.1） | — |
| `tests/check_debate_v2.py` | 重產 → 以 ref 重播 → headless harness → 逐回合逐欄比對 | `uv run tests/check_debate_v2.py [--variant d01s]` |

**資料來源的決定**：產生器直接讀 `ref/data/` 的兩個 JSON，而且透過 ref 自己的載入器（`sherefox_ref.v2.data.load_chapter`：exclusive 雙向合併、breakers 與 breakable_by 合併、`follow_pct = round(behavior.tendency × 100)`）。不在 `data/d01/` 放第二份拷貝，避免引擎與 oracle 對資料的讀法分歧；`data/d01/*.json` 全是衍生表。資料改了就重產（`--check` 會報 stale）。

不要手改產生的 `.xtflow` 與 `data/d01/*.json`。

產生器碰到它沒有建模的資料形狀會停下（`_static_checks`）：出牌順序沒點名的謊言／有利事實（ref 的「依手牌順序補在最後」；分段資料的改口牌除外，見 §10.6）、最後一張牌順序不是 `[@pickup, <卡>]`、`opp_refute` 的 via 不是證物也不是卡。

圖的大小（2026-12-24）：`d01` 4430 節點／11134 邊（expr 1842、map.set 762、constant 427、gate 356、coll.add 308、map.get 285、lookup 115、coll.remove 114、format 113）；`d01s` 6000 節點／17152 邊（§10.9）。

## 2. 介面

### 2.1 world 訊號

名稱一律 `d1` 前綴。接進主遊戲時照抄 `tools/gen_debate_v2.py` 的 `SIGNALS`。

輸入（debate UI 在脈衝之前寫好；同 tick 先執行的圖或更早）：

| 訊號 | 型別 | 意義 |
|---|---|---|
| `d1Start` | pulse | 開始一場論戰：依攜帶集合重設狀態、抽第 1 回合的對手決定。**攜帶集合（§2.2 的 `d1Carry`、`d1Appraised`、`d1Notes`）要在前一個 tick 或更早寫好**（集合查詢讀到的是 tick 開始時的內容，08 §8.3.2） |
| `d1Warmup` | string | 熱身結果 `pass_clean`／`pass`／`fail`（`d1Warmup` 表；只影響結算的督察好感） |
| `d1Lock` | pulse | 鎖定：結算本回合，抽下一回合的對手決定，論戰結束時算結果 |
| `d1CmdKind` | string | 玩家行動：`argue`（議論：正論／詭辯／心理牌／抓住他的話）、`intercept`（反駁・截斷）、`dismantle`（反駁・拆台）、`stall`（打迷糊仗）、`cut`（終局：截斷他的最後一張牌）、`accept`（終局承受／§7.5 放棄）、`last_stand`（§7.5 玩家自己的最後一張牌）。與 ref `PA` 同字 |
| `d1CmdClaim` | string | 說法 id（`01A`…）；`CATCH` 或 `CATCH:<卡>`＝抓住他的話（`CATCH` 自動對到本回合可抓的卡） |
| `d1CmdTarget` | string | 拆台的目標卡；§7.5 的目標卡（空字串＝不指定，取他鏈上第一張可破的謊言） |
| `d1CmdGuard` | number | 1＝本回合預先啟動援護 |
| `d1Seed` | number | 論戰的種子（整數，\|值\| < 2⁴⁹）：`d1Start` 時以它重設引擎的亂數流（§3.4）。debate UI 在步驟開始時寫入（`docs/flows.md` §4.12） |
| `d1OppAct`、`d1OppCard` | string | **劇本／測試用**：非空時本回合對手照這個行動（與 ref `OA` 同字）與卡出手，不用儲存的 AI 決定。遊戲寫空字串。AI 照樣在鎖定後抽下一回合的決定 |

輸出（引擎寫入 `d1State`，下一 tick 起可讀；全部由 `d1State` 推得）：

| 訊號 | 型別 | 意義 |
|---|---|---|
| `d1Phase` | string | `idle`／`choose`（一般回合）／`endgame`（他要打最後一張牌：截斷或承受）／`laststand`（§7.5：最後一擊或放棄）／`over` |
| `d1Round`、`d1RoundLimit` | number | 下一個要打的回合；回合上限 20（設計裁決：第 20 回合結束仍未分勝負＝聽眾散場，可信度百分比高者勝，最好 4 級） |
| `d1PlayerHp`／`d1PlayerMax`、`d1OppHp`／`d1OppMax` | number | 兩邊可信度 |
| `d1PCombo`、`d1OCombo` | number | 連擊 |
| `d1Hachiku` | number | 破竹層數 |
| `d1Broken`、`d1BrokenUntil` | number | 破防（下一回合生效中）、持續到第幾回合結束 |
| `d1Shisshu` | number | 失守 |
| `d1PsychP/G/A`、`d1PsychEndP/G/A`、`d1ThreshP/G/A` | number | 三條心理量表：目前值（已自然衰退）、上一回合事件後的值（ch §12 的「心理」欄）、門檻 |
| `d1OverP/G/A` | number | 超過門檻：P＝困獸、G＝認罪傾向、A＝怒氣 |
| `d1Cracks`、`d1Denials`、`d1GuardUsed` | number | 裂痕 c、否定事實次數、援護已用 |
| `d1CatchCard` | string | 本回合可「抓住他的話」的卡（空＝沒有） |
| `d1Endgame`、`d1LastCard`、`d1Dying` | string、string、number | 待打的終局回合：觸發 `ronpa`／`zero`、他要打的卡、是否為垂死反撲 |
| `d1LastCardUsed`、`d1PlayerLocked` | number | 他的最後一張牌已打出；§7.5 回合待打 |
| `d1HandCount` | number | 他手上的牌數（含不利事實與保留的撿走證物，不含最後一張牌） |
| `d1Outcome`、`d1Grade`、`d1EndReason` | string、number、string | `win`／`loss`、評級 1～5、結束原因（`REASONS`：`confession`、`zero`、`second_ronpa`、`dying_cut`、`last_card_cut`、`round_limit`…，同 ref） |
| `d1Truth`、`d1RepDelta`、`d1RepAfter`、`d1NextStartHp`、`d1Note`、`d1Paper` | | 結算（ref `results.compute`）：真相度 %、名聲增減、名聲結果、下一場起始可信度加成、筆記版本 `full`／`half`／`wrong`、報紙 `decent`／`normal`／`ugly` |
| `d1Privates`、`d1FavInspector`、`d1FavMrsHyde` | number | 4.4：說過私事的次數（`priv`，結算畫面的「×n」）；好感變化（`FAV_WHO`：警督，之後是私事的人；`d1Favour` 的數字版，沒有變化為 0） |
| `d1TellAction` | string | 他這一手的真正行動（UI 不顯示；給除錯與對手筆記） |
| `d1TellClarity`、`d1TellShown1`、`d1TellShown2`、`d1TellStar` | string | 預兆：`clear`／`vague`；顯示的行動（標準順序 立論、強辯、反駁、周旋；明示只有 Shown1；終局回合 Shown1＝`last`）；★（只標在真正行動上、且只在行為規則指向它時；空＝無） |
| `d1TellCard`、`d1TellPartial` | string、number | 預兆顯示的牌：明示＝他要說的牌（立論／強辯、終局的最後一張牌；不開口時空）；**模糊＝「他若開口，會說」的牌**（00_core_rules §15〔M2〕：他真的開口就是他說的牌〔口誤時是那張不利事實〕，不開口時是回合開始時以立論選牌規則〔不含口誤〕選定、留在手上的牌；無牌可立論時空）。1＝顯示前半句（那張牌是不利事實） |
| `d1TellRule`、`d1TellForced` | number、string | 適用的傾向規則（②①④，0＝無）；強制來源 `rule3`／`rage`／`endgame`／`none` |

### 2.2 集合

| 集合 | 種類 | 寫入者 | 內容 |
|---|---|---|---|
| `d1Carry`、`d1Appraised`、`d1Notes` | list string（unique） | UI | 攜帶的證物、做過的鑑定、找到的人物筆記／觀察（`d1Start` 前一 tick 寫好） |
| `d1State` | map number | 引擎 | 全部狀態（§3.2）；UI 讀 §2.1 的輸出即可 |
| `d1Events` | list string | 引擎 | 上一次 lock 的事件紀錄，依播放順序（§2.3）；每次 lock 先清空 |
| `d1PChain` | list string | 引擎 | 玩家的論證鏈（說法 id，依接上順序；`CATCH:<卡>`＝抓住他的話的節點）。裂痕：`d1State` 的 `pk_<說法>` |
| `d1OChain` | list string | 引擎 | 他的鏈（卡 id，依順序） |
| `d1Hand`、`d1Knocked` | list string | 引擎 | 他的手牌（順序同 ref）、被打下而可周旋重提的謊言 |
| `d1Known` | list string（unique） | 引擎 | 玩家已知項目（攜帶、鑑定、筆記、他說過的駁倒台詞 `said:…`、抓到的不利事實） |
| `d1Record` | list string | 引擎 | 公開紀錄，一筆一行：`回合\|說法\|用法\|詭辯\|裂痕\|真`（用法 `argue`／`intercept`／`dismantle`／`cut`／`last_stand`） |
| `d1ClaimList` | list string | 引擎 | **下一回合**的說法選擇器內容（ref `known.claim_list`）：抓住他的話在最前，其餘依資料順序、只列可用的（攜帶了證物、解鎖條件已知、沒被駁倒作廢）。依證物分組用 `d1Claim.evidence` |
| `d1ClaimSoph`、`d1ClaimCrack`、`d1ClaimStand` | map number | 引擎 | 鍵＝說法 id：顯示為詭辯、會紅色裂痕（與公開紀錄互斥）、已在鏈上（不能再接，仍可用來反駁） |
| `d1Rep`、`d1Favour` | list string | 引擎 | 結束時：名聲細項 `項目\|增減`（`grade_<n>`、`cracks`、`private`、`psych_card`、`stalls`、`denials`）、好感變化 `對象\|增減`（`inspector`、`mrs_hyde`） |
| `d1EpRep` | list string | 引擎 | 4.4：`d1Rep` 的項目名稱（同順序；結算畫面逐項檢查，不必拆字串） |
| `d1EpS08`、`d1EpS09`、`d1EpS10` | list string | 引擎 | 4.4，結束時（ref `epilogue.epilogue`）：S08 依序播的台詞 id；S09 報紙＝版本的頭條與導言兩行，接著附加段（L007 公開過艾琳的身世、L008 勝利且否定事實 ≥ 1 或裂紋 ≥ 3）；S10 筆記＝版本的行（真相度 ≥ 70 L001～L003、40～69 L004～L005、＜ 40 L006），接著附加段（L007 沒說過 07A／07B、L008 見 ref 的 SPEC-QUESTION、L009 敗北）。「說過」＝公開紀錄裡有（`sd_<說法>` > 0，任何用法） |

`atrium.ui.list` 可直接以 `d1ClaimList` 為來源，欄位用 `table:d1Claim[id].evidence`、`map:d1ClaimSoph` 等組出清單。

### 2.3 事件紀錄（`d1Events`）

每筆是 `|` 分隔的字串，第一欄是種類；數字 `%.6g`，布林 1／0，「沒有」為空字串或 0。順序＝ ref `resolve_round` 的事件順序（演出與配音照這個順序）。清單型欄位拆成緊跟其後的子紀錄。

| 紀錄 | 欄位 |
|---|---|
| `round\|回合` | 每次 lock 的第一筆 |
| `pAttach\|說法\|連擊\|論證\|基礎\|連擊倍率\|承接\|重提\|破竹\|破防\|承接前一句` | 玩家接上一節。倍率沒套用時寫 1；`承接前一句`＝承接成立時前一個節點的說法（承接台詞用的一對），否則空 |
| `oAttach\|卡\|連擊` | 他接上一節（卡種類查 `d1Card.kind`：不利事實＝口誤） |
| `pDmg\|量\|原因\|後`、`oDmg\|量\|原因\|後` | 原因：`argument`、`exposed`、`refuted`、`contradiction`、`whiff`、`fact_miss`、`stalemate`、`stall_repeat`、`bad_cut`、`dying`、`last_card`／`intercept`、`dismantle`、`whiff`、`stalemate`、`argument` |
| `oHeal\|前\|後`、`healVoid` | 周旋回復；困獸中作廢 |
| `reraise\|卡` | 周旋重提一張被打下的謊言 |
| `redCrack\|說法\|與之矛盾的說法`、`redCrackRemoved\|說法` | 紅色裂痕：第二欄是公開紀錄中最早說過、與它互斥的說法（矛盾台詞用的一對）；子紀錄＝因此從鏈上拿掉的節點 |
| `exposed\|說法`、`refuted\|說法\|駁倒台詞\|變成已知`、`blocked\|說法` | 議論對反駁：被拆穿、被駁倒（台詞 id `REFUTE_D01_*`）、被擋下 |
| `intercept\|說法\|卡\|成功\|抓漏洞\|被周旋擋下` | 截斷 |
| `dismantle\|說法\|卡\|成功` | 拆台 |
| `stall\|他的行動\|連續` | 打迷糊仗 |
| `guardSaved\|後` | 援護生效 |
| `broken\|原因\|到第幾回合` | 破防（`intercepted`、`rebut_whiff`、`crossed_P/G/A`） |
| `hachiku\|前\|後`、`shisshu\|1 或 0` | 破竹變化（只在改變時）、失守開始／解除 |
| `psych\|事件\|ΔP\|ΔG\|ΔA\|P\|G\|A` | 心理事件（`lie_down_proper`、`lie_down_soph`、`fact_down_soph`、`own_rebut_whiff`、`stalled`、`hit_player`、`few_options`、說法的 `heart_knot`／`weakness`／`private`／`psych_card`） |
| `crossed\|P/G/A` | 超過門檻 |
| `ronpa\|keystone 或 chain`、`ronpaNode\|說法` | 論破（子紀錄＝當下的論證鏈） |
| `reverseRonpa`、`reverseRonpaNode\|卡` | 反論破 |
| `endgame\|ronpa 或 zero\|裂痕` | 進入終局 |
| `lastCard\|卡\|被截斷\|垂死\|傷害\|他回到`、`lastCardRemoved\|說法` | 他的最後一張牌；子紀錄＝因此拿掉的有裂痕節點 |
| `lastStand\|說法\|目標\|成功\|可信度`、`lastStandDestroyed\|卡` | §7.5 |
| `rule3Armed` | 規則 ③ 待執行（他第一次 ≤ 50%） |
| `over\|win 或 loss\|評級\|原因` | 論戰結束 |

流圖不產生任何顯示文字；台詞與名稱用 `d1Claim`／`d1Card` 的 loc 鍵（`label`、`line`、`push`、`retract`、`down`、`tell`、`catch`…）。

## 3. 內部做法

### 3.1 一回合＝一個純函式，以追蹤編譯器產生

做法沿用 v1（`docs/debate-engine.md` §3.1）：狀態全部在數字 map `d1State`（一變數一鍵），集合查詢讀到 tick 開始時的內容，所以「本回合＋下一回合的對手決定」是狀態與指令的一張無環純函式圖，`d1Lock` 依邊的順序執行效果，最後每個鍵一個 `map.set`。

和 v1 不同的是寫法。v2 的回合邏輯分支多（四種玩家行動 × 四種對手行動、終局、§7.5、論破、反論破…），所以不手寫運算式，而是在 `tools/gen_debate_v2.py` 用 Python **逐行照 ref 寫一份**，以符號值執行（`tools/v2trace.py`）：

- 數值是運算式節點（`N`），字串是 `S`（常數、`lookup`、`select`、`format`）。資料在產生時代入，所以大部分條件在產生器裡就摺疊掉。
- 對遊戲狀態的分支（`T.when(cond, then, else)`）兩邊都執行，結束時每個改變過的變數以 `cond ? a : b` 合併；單純的 Python `if` 只用在資料（常數）上。
- 每個效果（事件紀錄、清單鏡像的增刪、亂數抽籤、map 寫入）依程式順序記下，守衛＝當下的路徑條件。輸出時連續同守衛的效果共用一個 `atrium.gate`。
- 數值與 ref 位元相同：常數摺疊用 Python float（＝IEEE double），每個運算保留 ref 的運算元順序並完整加括號（例：`d = base × 連擊倍率`、`× 1.2`、`× 0.5`、`× (1 + 0.1 × 破竹)`、`× 1.25`，沒套用的倍率就不乘）。
- 共用或過大的子運算式各成一個 `atrium.expr`，其餘內聯。

### 3.2 狀態鍵（`d1State`）

純量（`SCALARS`）：`act` 進行中、`r` 下一個回合、`php`／`ohp`、`pcb`／`ocb` 連擊、`hk` 破竹、`bu` 破防到第幾回合、`ss` 失守、`p0..2` 心理（衰退後）、`e0..2` 上一回合事件後、`o0..2` 超過門檻、`cr0..2` 曾經超過、`cracks`、`den`、`cc`／`cn` 本回合／下回合可抓的卡（索引 + 1）、`nu` 下一次立論打不利事實、`few` 選項所剩無幾已觸發、`r3f`／`r3p` 規則 ③、`nclr` 下一個預兆明示、`nir` 不能截斷的回合、`sstk`／`stalls` 打迷糊仗、`fps`／`fkl`／`fhp` 規則 ②①④ 的條件、`gu` 援護已用、`priv`、`pcu`、`bz` 雙方歸零、`out` 結果、`grade`、`why`、`eg`／`egc`／`egd` 待打的終局回合、`rdn` 已論破、`rev`、`pl` §7.5 待打、`lcu` 最後一張牌已用、`rl` 保留的最後一張牌、`h1`／`h2` 他最近兩手、`wu` 熱身；結果 `truth`、`nfc`、`kl`、`rdl`、`rpa`、`nhp`、`note`、`paper`。

對手決定（`DEC_KEYS`，描述等待鎖定的那一手）：`da` 行動、`dc` 卡（結算用的真正出牌）、`dcl` 清晰度、`ds1`／`ds2` 顯示的行動、`dst` ★、`dp` 預兆的牌只顯示前半句、`drl` 規則、`dfo` 強制、`dtc` 預兆顯示的牌（§2.1 `d1TellCard`）。

清單與集合以「每一項一個鍵」表示，順序用遞增序號：

| 鍵 | 意義 |
|---|---|
| `pc_<說法>`、`pk_<說法>` | 在玩家鏈上的序號（0＝不在）、該節點有裂痕；抓住他的話的節點鍵是 `pc_CU1` 等 |
| `kc_`、`sd_`、`vd_`、`pu_`、`sn_<說法>` | 被拿掉過（重提 ×0.5）、第一次說出的公開紀錄序號（紅色裂痕與「與之矛盾的說法」）、被駁倒作廢、一場一次的心理作用已觸發、說過幾次（私事好感） |
| `hd_`、`oc_`、`rr_`、`kk_<卡>` | 在他手上的序號、在他鏈上的序號、周旋重提的序號、被打下的序號 |
| `kn_<項目>`（`kn_said<i>`＝第 i 句 `said:`）、`car_<證物>`、`pe_<證物>` | 已知、攜帶、被他撿走 |
| `pcs`、`ocs`、`hs`、`rrs`、`kks`、`rs` | 各序號計數器 |

`d1PChain` 等清單集合是這些鍵的**鏡像**：效果在 ref 改清單的同一點做 `coll.add`／`remove`，所以兩者同序；需要清單內容的事件（`ronpaNode` 等）在那一點用 `atrium.coll.forEach` 逐項寫子紀錄（先寫紀錄、再做移除）。驗證兩者都比（§6）。

### 3.3 進入點

- `d1Start`：清空引擎的清單、依攜帶集合寫初值（撿走證物＝優先序前兩個沒帶的；第一個保留為最後一張牌，其餘進手牌）、抽第 1 回合的對手決定、寫說法選擇器、`map.clear` 後寫全部鍵。
- `d1Lock`（`act` 且未結束時才作用）：清空 `d1Events` → 結算（ref `resolve_round`：一般回合／終局回合／§7.5 回合三選一、規則 ③、回合上限、下一回合開始的衰退與可抓的卡）→ 未結束時抽下一回合的對手決定 → 寫說法選擇器 → 結束時寫 `d1Rep`／`d1Favour` → 每個鍵 `map.set`。

### 3.4 對手 AI 與亂數（ref `policy.decide`）

決定在上一回合結算完就抽好（第 1 回合在 `d1Start`），所以鎖定前已固定。決定圖與 ref 逐條對應：可用行動（手上沒牌就不能立論／強辯；怒氣中只有強辯／反駁，忽略規則 ⑤；規則 ⑤ 連兩次同一行動就換）、規則 ③（強辯＋明示）、傾向規則 ②＞①＞④、清晰度、口誤、基本行動、誘餌、★（只標在真正行動、且只在行為規則指向它時）、出牌順序。

**抽籤只在 ref 抽的時候抽，順序相同**（`policy.py` 的契約：1 傾向是否照做 percent、2 清晰度 weighted、3 基本行動 weighted、4 口誤 percent〔只在他真的開口（立論／強辯）時，00_core_rules §15〔M2〕〕、5 誘餌 uniform）。`weighted` 是 `roll(總權重)` 依標準順序取第一個累計權重大於它的、`percent(p)` 是 `roll(100) < p`、`uniform(xs)` 是 `xs[roll(len)]`。

**模糊預兆的牌**（E1，企劃 898b522）：決定的開頭以立論的選牌規則（`choose_card`，不含口誤；困獸待打的不利事實照算）選出「他若開口，會說」的牌。選牌不用亂數（出牌順序固定），所以不抽籤。他真的開口就說這張（口誤時說那張不利事實、只顯示前半句，所以「欲言又止」仍只出現在他真的開口的回合）；不開口時這張留在手上（`dc` 為 0，只有 `dtc` 帶它）。無牌可立論時誘餌已排除立論／強辯，兩個候選都不開口，`dtc` 為 0。明示預兆照舊（只有開口才帶牌）。不開口而那張牌是不利事實（正常的牌已用完、或困獸待打）時照樣只顯示前半句（§8 待確認 2）。

**亂數流**（E2）：亂數來自框架的 `atrium.rng.stream`（XTAtrium 04 §4.3：每個節點自己的 xoshiro128** 狀態，種子以 SplitMix64 展開，`roll` 推 `[0, n)` 的無偏整數〔Lemire〕再發 `done`；狀態進雜湊與快照），與模擬的全域亂數、執行的種子無關。ref 的 `rng.py` 是它逐位元的 Python 移植（對照序列：種子 0、n＝6 → 4,1,0,3,3,5,1,3；種子 12345、n＝100 → 25,21,77,30,24,83,64,99，見 `ref/tests/test_v2_rng.py`），是 ref 真正的亂數（`play.play(攜帶, 種子)`），不是測試時的替換。

**抽籤的排程：每個抽籤一條流**。一個節點只有一份狀態，而且框架的環判定含脈衝邊（04 §4.3、53 §53.6）：「流的值 → 閘的條件 → 同一個流的 `roll`」是編譯錯誤。契約中後面的抽籤依賴前面抽到的值（基本行動只在傾向沒照做時抽；口誤只在行動是立論／強辯時抽；誘餌的 n＝其餘可用行動數，依行動而定），所以同一個 dispatch 內不可能讓一個節點依序抽完一次決定（`done` 串接也一樣是環）；改成多 tick 依序抽會讓決定晚兩個 tick 才出來，動到 UI 與所有重播的時序。因此 ref 與引擎都用**五條流，契約的每個抽籤一條**（ref `rng.DebateRng`；引擎 `rs_tendency`、`rs_clarity`、`rs_base`、`rs_slip`、`rs_decoy`），第 k 條（k＝契約編號 1..5）的種子＝`d1Seed × 8 + k`：

- 每條流每次決定最多抽一次，抽的時機、條件與 n 和 ref 相同；所以每條流的抽籤序列在 ref 與引擎逐筆相同（各自都是「這個抽籤在這場論戰中依序的第 1、2、…次」），這就是可證明相同的理由。
- 一條流的守衛與 n 只依賴遊戲狀態和**其他**流的值，圖上沒有環；後面的抽籤讀前面的值靠同一派送內的立即推送（`value` 一律推送，值未變亦推）。沒抽的流的值不被使用（以路徑條件 select 掉）。
- `d1Start` 的串接先發 `reset`（五條流以 `d1Seed` 重設；`reset` 不推輸出），再做第 1 回合的決定；`d1Lock` 的決定接著同一組節點的狀態。
- n：在兩個進入點都是同一常數的流（傾向、清晰度、口誤：100）用 param `n`；其餘（基本行動的總權重、誘餌的候選數）的 `n` 輸入接 `toggle` `rsFrom` 選出的值——`d1Start` 的串接第一步 `setTrue`、`d1Lock` 的第一步 `setFalse`，`n ＝ rsFrom ? 開始時的 n : 鎖定時的 n`。

種子的來源（`docs/flows.md` §4.12）：debate UI 在 `d1debate` 步驟開始時取全域 `atrium.rng` 的下一個值 u，寫 `d1Seed ＝ floor(u × 2²⁴)`。重播可重現（全域亂數由執行的種子決定），同一次執行的兩場論戰種子不同。測試直接寫 `d1Seed`（`tests/check_debate_v2.py` 的 harness），`tests/gen_d1_play.py` 的 `d1_bot` 以全域亂數的移植（`check_debate_v2.ui_debate_seed`）預測遊戲會給的種子。

## 4. 規則對應

全部照 ref（`resolve.py` 的每個函式在產生器裡有同名函式：`_use_claim`→`use_claim`、`_player_attach`、`_opp_attach`、`_reraise`、`_psych_step`、`_stance`、`_enter_endgame`、`_endgame_round`、`_last_stand`…）。ref 會丟 `IllegalAction` 的指令，引擎不驗證（不可用的說法、已在鏈上的說法、援護用第二次、不在他鏈上的拆台目標…），結果未定義：那些按鈕由 UI 依 `d1ClaimList`、`d1ClaimStand`、`d1GuardUsed`、`d1OChain` 停用。

E4（企劃 3689f6d）：拆台失敗的扣血改為「正論打事實 −10，其他（打謊言、詭辯打任何一節）−5」，與截斷一致：ref `resolve.py` 拆台失敗分支 `FACT_MISS if (cd.is_fact and not v.soph) else WHIFF`，產生器同一處加上 `NOT(soph)`。測試：`ref/tests/test_v2_rules.py` 的 `test_failed_intercept_cost`、`test_failed_dismantle_cost`（正論／詭辯 × 謊言／事實）。四條路線的數字不變。

## 5. 衍生表（`data/d01/`）

| 表 | 一列 | 欄 |
|---|---|---|
| `d1Claim` | 說法索引（說法依資料順序，之後是每張不利事實的 `CATCH:<卡>`） | `id`、`idx`、`evidence`、`issue`、`true`、`psychCard`、`private`、`catch`、`card`、`label`、`line`（loc 鍵） |
| `d1Card` | 卡 | `id`、`idx`、`kind`（lie／fav／unfav／pickup／last）、`issue`、`lie`、`fact`、`keystone`、`frames`、`source`、loc 鍵 `label`、`state`、`push`、`retract`、`down`、`tell`、`catch` |
| `d1Evidence` | 證物 | `id`、`appraisal`、`opponentUse`、`key`、`psychCard` |
| `d1Code` | 行動字 | `id`、`side`（opponent 0..5／player 0..6）、`code` |
| `d1Warmup` | 熱身結果 | `id`、`inspector`、`appraisalLimit` |
| `d1KnownItem` | 已知項目 | `id`、`key`（狀態鍵） |
| `d1Refute` | 駁倒台詞 | `id`、`reveals` |

規則常數（傷害、倍率、心理事件、門檻、名聲…）由產生器從 ref `model.py` 與資料代入運算式，不另成表。

## 6. 驗證（`uv run tests/check_debate_v2.py [--variant d01|d01s] [--seeds K] [--route NAME] [--no-play] [--keep DIR] [--verbose]`）

本節是預設（`d01`）的執行；`--variant d01s` 見 §10.10。

1. 重產引擎。
2. **路線 A～D**：每次執行時從 ref `routes.py` 讀（不快取），以 ref `resolve_round` 強制重播（對手行動照路線表，引擎以 `d1OppAct`／`d1OppCard` 覆蓋；每條路線一個種子 1000＋i，AI 照樣每回合決定，決定也比）。ref 標 xfail 的列也一樣比 ref（ref 是判準，不是章節表）。
3. **ref 機器人對局**：`play.play(攜帶集合, 種子)`，論戰種子 1..K × 7 組攜帶集合（四條路線的，加上 `min`〔3 件、熱身失敗〕、`psych`〔通靈板〕、`liars`〔帶走被撿的證物〕），對手完全由 AI 決定；harness 以 `d1Seed` 給引擎同一個種子（§3.4）。
4. **隨機合法行動對局**（fuzz）：同樣的種子與攜帶集合，玩家每回合從所有候選行動（議論、截斷、拆台每個目標、打迷糊仗、25% 機率加援護、終局的截斷／承受、§7.5 的每個目標）隨機挑一個 ref 接受的（`random.Random` 固定種子），對手同 3。補上 ref 機器人不會走到的拆台、援護、駁倒、§7.5 成功等分支。
5. 每個工作（路線一組、每場對局一組）寫一個 harness 專案到暫存目錄，平行 `xtatrium run --seed S --dump`；driver 每 4 tick 一列：第 0 tick 寫指令、種子與攜帶集合、第 1 tick 發脈衝、第 3 tick 把 `d1State`、三張說法 map、全部清單集合與輸出訊號抄進 `hNum`／`hStr`／`hList`（第 0 列閒置：tick 0 的 compare 不發脈衝）。
6. 每回合比對：ref `State` 的每個欄位（由狀態鍵解碼：鏈與手牌依序號排序、已知集合…）、清單鏡像（`d1PChain`、`d1OChain`、`d1Hand`、`d1Knocked`、`d1Known`、`d1Record`）、**完整事件紀錄**（ref 事件依 §2.3 轉寫，逐筆相等）、下一回合的說法選擇器與三個旗標、下一回合的對手決定（行動、卡、預兆的牌、清晰度、顯示、★、前半句、規則、強制）與 `d1TellAction`、`d1TellCard`；結束時比 `results.compute`（評級、原因、回合數、真相度、假說法數、遺漏關鍵證物數、名聲細項與總和、下一場加成、好感、筆記、報紙）。印 PASS／FAIL（第一個分歧的回合與欄位）。

結果（2026-11-19，E1／E2 之後：`atrium.rng.stream`、模糊預兆帶牌、口誤只在開口時判定）：

- `--seeds 4`（預設）：60／60 PASS（路線 4＋機器人 28＋fuzz 28），57 次 harness 執行約 4 秒。
- `--seeds 40`：564／564 PASS（路線 4＋280 場機器人＋280 場 fuzz），561 次 harness 執行約 40 秒。涵蓋同 M1（議論／截斷／拆台／打迷糊仗、拆穿、駁倒、紅色裂痕、承接、重提、破竹、失守、反論破與 §7.5、論破與歸零、垂死反撲、最後一張牌、二次終局、投降、回合上限、規則 ③、怒氣、口誤、選項所剩無幾、心結／弱點／私事／心理牌），另加模糊預兆不開口時的牌。
- 變異檢查（M1）：拆台傷害 10→11、口誤 30%→31% 都被抓到。E2 另做兩個：口誤照舊在行動決定前抽（不論開不開口）、基本行動與誘餌互換流，都在預設的 4 個種子內被抓到（決定的卡／行動不同）。

## 7. 已知限制與框架能力需求

1. ~~沒有可設種子的亂數節點~~：XTAtrium AT-091 `atrium.rng.stream` 已出貨並採用（§3.4）。一個節點無法在同一 dispatch 內依自己前一次的值決定要不要再抽（環判定含脈衝邊），所以用「每個抽籤一條流」；這不是缺口，ref 同樣這樣抽。
2. 純函式圖裡沒有清單值：集合查詢在同一 tick 看不到效果，所以鏈、手牌、已知等改成「每項一鍵＋序號」（§3.2），UI 用的清單另以效果維持鏡像。這是 v1 架構的延伸，不需要框架改動，狀態鍵 282 個（`map.set` 756 個，含開始、鎖定兩條路徑與說法選擇器的 map）。
3. bool 輸出接 number 輸入要經 `select`（Flow 的邊不轉型）；`compare` 在 tick 0 的第一次求值不發 `true` 脈衝（harness 第 0 列閒置）。兩者都不影響遊戲。
4. 引擎不驗證指令合法性（§4）。
5. 產生器只建模 D01 的資料形狀（§1 的停止條件）；其他章節的資料若出牌順序不點名卡、或最後一張牌順序不同，要擴充產生器。

## 8. 待確認

1. M1：沒有（ref 的 SPEC-QUESTION 都已定）。
2. E1：模糊預兆時他不開口，而「會說」的那張是不利事實（正常的牌已用完，或困獸待打的不利事實）：照他開口時的樣子只顯示前半句（「欲言又止」）。這是保守讀法（論點框與他開口時一樣，不洩漏開不開口），但 §15 說「欲言又止」只出現在他真的立論的回合，兩者在這個情形衝突，待企劃確認。
3. E1：「說溜嘴的判定只在他真的立論時進行」的「立論」照原本的口誤規則讀成立論或強辯（開口）；若企劃的意思是只有立論，強辯時不再口誤。
4. E2：論戰的亂數用每個抽籤一條流（§3.4），種子由一個論戰種子導出；設計只說「每次遊玩一個種子」，這是實作上的分法。

## 9. 分段論戰（staged；ref 資料集 `d01s`，00_core_rules §16，規則 0.7.1）

狀態：ref 已完成；引擎已產生（`flows/d01s_debate_engine.xtflow`，介面見 §10，本節描述 ref）。資料：`ref/data/d01s_debate.json`＝設計 repo `v2/demo/debate_data_acts.json` 9d3db8f（d479073 起 `noted_claim.pending_max: 1`；9d3db8f 加上改口牌的 loc 鍵）。設計裁決（規則 0.7.2，7866e40）：ref 的 SPEC-QUESTION 讀法全部成立。給 `tools/gen_debate_v2.py` 的作者：分段規則只在章節資料有 `acts` 時生效（ref `Chapter.acts`；`load_chapter("d01s")`＝`ref/data/d01s_debate.json`＋`d01s_extra.json`），`d01` 的行為、四條路線與 golden trace 位元不變。判準照舊是 ref：`resolve.py`（`_held`、`_stage_step`、`_end_stage`、`_open_stage`、`_recall`、`_thesis_hit`、`_key_ok`、`_break_links_ok`）、`policy.py`、`known.source_of`、`entry.py`。逐條對照設計的 SPEC-QUESTION 標在原始碼。

### 9.1 新的狀態（ref `State` 欄位 → 建議的 `d1State` 鍵）

全部是數字或小列舉，鍵集合固定（每段的欄位以段號 1..N＋1 編，N＋1＝決勝；D01 是 N＝2）。

| ref 欄位 | 建議鍵 | 編碼 |
|---|---|---|
| `entry` | `ent` | 0 不適用／1 進入事態成功／2 失敗（§16.10，只影響第 1 段上限） |
| `stage` | `stg` | 目前的段 1..N，N＋1＝決勝 |
| `stage_round` | `sr` | 這一段已打完的回合數（段內第幾回合＝`sr`＋1）。進入殘局的那一回合不算，殘局那一回合算（§16.2）；決勝也照數（只供顯示） |
| `stage_limit` | `sl` | 這一段的回合上限；決勝 0（無上限） |
| `stage_result[i]` | `res<i>`（i＝1..N） | 0 未判、1 玩家贏（打掉主張）、2 玩家贏（站住兩節）、3 對手守住 |
| `thesis[i]` | `th<i>`（i＝1..N＋1） | 該段主張的位置：0 沒打出過、1 在他鏈上、2 被打掉（作廢或在被打下的牌裡）、3 周旋收回後又在他手上 |
| `stage_noted[i]` | `nt<i>` | 第 i 段裡記下的說法（說法索引＋1，0＝無；畫面「主持人的筆記」） |
| `note` | `note` | 筆記上待議的那一筆（整場同時最多一筆，0.7.1） |
| `stages_won` | `sw` | 贏的段數 |
| `stage_spoke` | `ssp` | 他在這一段開口（立論／強辯）的次數（§16.5「第一次開口」） |
| `pend_down` | `pdn` | 進殘局那一回合主張被打掉，殘局後補判（§16.2） |
| `PNode.stage` | `pst_<說法>` | 玩家鏈上每一節是在哪一段接上的（提回的節＝提回時開的那一段） |

由這些推得、不另存：段內站著的節數 `links_from(i)`＝`pst_* == i` 且在鏈上的節數；決勝的節數＝`links_from(N＋1)`。

卡：改口牌（`L1'`、`L2'`、`L5'`）是 ref `Chapter.cards` 裡 `retract_of` 非空的謊言卡（爭點同原牌、不是要害、`frames` 同原牌），破解清單是資料 `retract.breakable_by`。卡 id 有撇號，產生鍵名時要換字（例：`hd_L2r`）。開場時不在他手上。

### 9.2 事件（`resolve_round` 的新種類；欄位順序即建議的 `d1Events` 欄位）

| ref 事件 | 欄位 | 何時 |
|---|---|---|
| `stage_open` | stage、issue、final、limit、thesis | 一段開始（第 1 段由 `debate_start_events` 給，在第 1 回合之前；其餘在結束上一段的那次 lock 裡） |
| `claim_noted` | claim、stage（記下時的段）、belongs（說法所屬的段）、use（argue／intercept／dismantle） | 拿包裡屬於後面階段的、筆記上沒有待議 |
| `claim_blocked` | claim、stage、belongs、use、reason（`notebook_full`／`past`） | 筆記上已有一筆，或屬於已談過的段 |
| `rebut_void` | — | 記下／擋下的回合他反駁：沒有對象，什麼都不發生 |
| `recall_land` | claim、stage、soph、crack | 提回的節接上（前面可能有 `red_crack`、`player_damage`〔contradiction〕；之後可能有 `card_dropped`） |
| `claim_land` | claim、stage | 回合內玩家的節接上（緊接在 `player_attach`／`opp_damage` 之後；決勝也發） |
| `claim_cut` | claim、card、stage | 截斷成功（在 `intercept` 之後） |
| `claim_dismantle` | claim、card、stage | 拆台成功（在 `dismantle` 之前，與 `opp_damage` 同段） |
| `thesis_void` | card、stage | 主張作廢：段的主張在段結束時（打掉主張而贏），決勝主張在被打掉的當下 |
| `retract_card` | card、of | 改口牌進他手上（緊接在 `thesis_void` 之後） |
| `card_dropped` | card、reason（`stage_won`／`not_after`）、stage 或 claim | 贏段移除 `dropped_if_act_won` 的牌；`not_after_claims` 的說法站上鏈後移除那張牌 |
| `stage_end` | stage、issue、result（`won_thesis`／`won_links`／`held`）、won、thesis_broken、links、stages_won | 段結束 |
| `keystone_break` | claim、card、via（`cut`／`dismantle`） | 抓漏洞成立（緊接在 `ronpa` 之前；`ronpa` 的 via 仍是 `keystone`） |
| `round_limit` | player_pct、opp_pct、ahead（`player`／`opponent`／`level`） | 時限到了（在 `debate_over` 之前；只在分段模式發） |

既有事件的意義不變。進入事態（`entry.py`，不是 `resolve_round`）：`entry_start`、`entry_reason|reason`、`entry_correct|reason|card`、`entry_wrong|reason|card|wrong`、`entry_end|won|wrong`（名稱＝`scene_index.csv` 的 `event`）。

### 9.3 一次 lock 裡的順序（進入點）

1. **進入事態**在論戰之前，自成一段（`entry.answer` 一次一張觀察卡）；結果只決定 `initial_state(..., entry="won"/"lost")` 的 `sl`（失敗＝`on_fail.act_round_limit_first`）。
2. `round` 紀錄。
3. 判定來源（`known.source_of`，下一回合的選擇器旁要顯示的同一個函式）：`noted`／`blocked_noted`／`blocked_past` → 記下回合（`_held`）：玩家的行動是「沒有效果的周旋」；他的立論／強辯照常接上並造成論證（`hit_player`、破竹歸零）、周旋照常回復與重提、反駁 `rebut_void`；之後照常做心理與態勢。`table`／`no_claim` → 一般回合；殘局與 §7.5 回合不受 §16.3 限制。
4. 一般回合結算（同 §4）。截斷／拆台打掉牌時：這一段的主張 → 本回合記「主張被打掉」；決勝的主張 → 當下作廢＋改口牌進手。決勝才判抓漏洞（拆台：回合開始時 (a)(b)(c)；截斷：(b)(c)）、論破（依贏的段數：全贏 1 節、贏 1 段要決勝站著的節 ≥ 3、0 段不能；不看爭點數）與逆論破（照 7.3）。
5. 本回合接上的說法若在某張牌的 `not_after_claims` 裡 → 那張牌離開他的手（`card_dropped`）。
6. 規則 ③。
7. **段的判定**（`_stage_step`，只在論戰未結束時）：這回合進了殘局（或 §7.5 回合）→ 不算回合，主張被打掉的記在 `pdn`；否則 `sr`＋1，然後依序：主張被打掉（本回合或 `pdn`）→ 贏（打掉主張）；`sr` 到上限 → 本段站著的節 ≥ `win_by_standing_links` 贏（站住兩節）否則守住；其他 → 繼續。段結束：`thesis_void`／`retract_card`／`card_dropped`、`stage_end`，接著**開下一段**：`stage_open`，若筆記上待議的說法屬於這一段 → **提回**（`recall_land`：接上、不加連擊、沒有論證、心理作用不生效、算說過〔公開紀錄 use＝`recall`、紅色裂痕、私事、心理牌次數〕、詭辯帶裂紋；本身不觸發論破，也不能打掉主張）。
8. 整場回合上限（`round ≥ round_limit`）：殘局或 §7.5 回合待打時不判（0.7.1：殘局打完再分勝負，模擬是直接收場）；否則 `round_limit` 事件，玩家百分比**高於**對手才贏（等級四）。
9. 下一回合開始的衰退與可抓的卡（不變）。

勝利等級：決勝裡贏的段數為 0 時，任何勝利最高等級四（段裡的認罪不受限）。

### 9.4 對手 AI 與抽籤順序（分段模式）

**沒有新增的流，也沒有新增、刪除或搬動的抽籤。** 五條流、順序、`seed × 8 + k` 都同 §3.4：1 傾向 percent、2 清晰度 weighted、3 基本行動 weighted、4 口誤 percent、5 誘餌 uniform。改變的是「哪些牌算數」，所以既有抽籤的條件與 n 會不同：

- 牌的可用性（`model.stage_playable`）：第 i 段只有該段主張、爭點屬於該段的事實牌（有利／不利）與撿來的牌；其他段的主張、他其他的謊言、改口牌都不能打。決勝全開。凡是「他能不能開口」「手上有沒有不利事實（口誤、困獸）」「一般的牌」都只看可用的牌。
- 沒有可用的牌：立論／強辯不在可用行動裡（原本手牌用完的規則）。**怒氣中**沒有可用的牌時，抽籤 3 改為在反駁與周旋間照基本權重選（`weighted(反駁 35, 周旋 20)`，n＝55，原本怒氣是 `weighted(強辯 60, 反駁 40)`），預兆仍因怒氣強制明示。
- 出牌（不抽籤）：困獸／口誤照舊優先；否則這一段第一次開口打這一段的有利事實（依出牌順序的第一張）；否則主張還沒打過就打主張；否則照出牌順序。決勝的出牌順序是資料 `play_order_by_act` 決勝那一欄（依第 1 段勝負選 won／lost），沒列到的牌（剩下的 F1／F2、改口牌…）依手牌順序排在最後。
- **強制主張**：這一段的最後一回合（`sr`＋1 ≥ `sl`）主張還沒打過而且在手上，而到抽籤 4 為止的決定不是「開口說主張」→ 行動改為立論、牌為主張（`dfo`＝`thesis`）。這發生在抽籤 4 之後、抽籤 5 之前：抽籤 1～4 照常抽（條件、n 都不受影響），誘餌的候選是「立論以外的可用行動」，預兆照改過的行動與牌產生。
- 每條流每次決定仍最多抽一次（`ref/tests/test_v2_acts_rules.py::test_draw_contract_unchanged_in_staged_mode`）。

### 9.5 驗證素材

- `ref/src/sherefox_ref/v2/routes_acts.py`：8 條強制對手的整場重播（`ref/routes_acts.md` 是產生的逐回合表；每一手都是 AI 做得出來的）。
- `ref/tests/test_v2_acts_play.py`：`play.play(..., data="d01s")` 300 個種子×5 組攜帶，另有隨機合法行動玩家（會拿包裡的），每回合檢查不變量。
- `ref/tests/test_v2_acts_sim_traces.py`：企劃的 11 場對照紀錄（設計 repo `daf4b61` 的 `v2/sim/traces/acts_0_7_1.json`，9d3db8f 不變）。

## 10. 分段論戰引擎（`d01s`）介面

給論戰畫面（分段版）的作者：只讀本節即可。本節描述 `flows/d01s_debate_engine.xtflow` 的介面；規則本身是 ref（§9），引擎逐回合與 ref 位元相同（§10.10）。沒有寫到的部分與 §2～§5 的 `d01` 引擎相同，只是名稱前綴從 `d1` 換成 `d1s`。

### 10.1 名稱與檔案

- 兩個引擎由同一支產生器產生（`uv run tools/gen_debate_v2.py`；`setup("d01")`／`setup("d01s")`），規則只寫一次：資料有 `acts` 時才編入分段規則，所以 `d01` 的輸出位元不變。
- `d01s` 的一切名稱用前綴 `d1s`：訊號（`d1sStart`、`d1sLock`、`d1sCmdKind`…）、集合（`d1sState`、`d1sEvents`、`d1sPChain`…）、表（`d1sClaim`、`d1sCard`…）。兩個引擎不共用任何訊號、集合或表，可同時載入一個遊戲。圖內的具名節點也加前綴：亂數流 `d1s_rs_tendency`、`d1s_rs_clarity`、`d1s_rs_base`、`d1s_rs_slip`、`d1s_rs_decoy`，toggle `d1s_rsFrom`（流的種子＝`d1sSeed × 8 + k`，同 §3.4）。
- 檔案：`flows/d01s_debate_engine.xtflow`；`data/d01s/` 的 9 張表（§10.8）。資料來源：`load_chapter("d01s")`（`ref/data/d01s_debate.json`＋`d01s_extra.json`）。
- 已接進 `game.json`（2026-12-24）：`tools/gen_flows.py` `staged_engine_decl` 照抄 `gen_debate_v2.setup("d01s")` 之後的 `SIGNALS`、`COLLECTIONS`、`TABLES`（與 `d01` 引擎的名稱有重複＝產生失敗），`flows` 中排在 `d01_debate_engine` 之後。分段論戰畫面 `d01s_debate_ui`（`docs/flows.md` §4.16，排在它前面）送它的脈衝與指令（2026-12-24 起，版本選單的「只玩論戰（新：分階段）」）。畫面要讀的戲的表見 `docs/data-schema.md` §3.4。

### 10.2 輸入訊號

§2.1 的全部輸入，前綴 `d1s`（`d1sStart`、`d1sLock`、`d1sCmdKind`、`d1sCmdClaim`、`d1sCmdTarget`、`d1sCmdGuard`、`d1sOppAct`、`d1sOppCard`、`d1sSeed`、`d1sWarmup`）。`d1sWarmup` 在分段資料只有 `pass`（熱身已拿掉，督察好感不變）。另加：

| 訊號 | 型別 | 意義 |
|---|---|---|
| `d1sEntry` | string | 進入事態的結果，`d1sStart` 時讀（ref `initial_state(..., entry)`）：`lost`＝失敗（第 1 段上限 2），其他（含空字串）＝成功（上限 3）。畫面在 `d1sStart` 之前把 `d1sEntryResult` 抄進來 |
| `d1sEntryStart` | pulse | 進入事態開始（ref `entry.start`）：重設 `d1sEntryState`，`d1sEvents` 寫 `entryStart`、`entryReason\|1` |
| `d1sEntryCard` | string | 玩家選的觀察卡（`d1sEntryCard` 表的 id：`ENT1`、`ENT2`、`ENT3`），在 `d1sEntryAnswer` 之前寫好 |
| `d1sEntryAnswer` | pulse | 回答目前的理由（ref `entry.answer`）。進入事態沒開始、已結束、或卡不在表上時什麼都不做（ref 會丟 IllegalAction；畫面不要送） |

`d1sCmdClaim` 可以是包裡（不在桌上）的說法：引擎自己依 §16.3 判斷來源（記下／擋下），畫面不用改寫指令，只要在鎖定前用 `d1sClaimSource` 警告。

### 10.3 輸出訊號

§2.1 的全部輸出，前綴 `d1s`；不同處：`d1sRoundLimit`＝16（`acts.round_limit`）；`d1sTellForced` 多一個值 `thesis`（這一段最後一回合強制打主張，§9.4）；`d1sEndReason` 同一組（時限仍是 `round_limit`）。新增：

| 訊號 | 型別 | 意義（都描述下一回合，即鎖定後的狀態） |
|---|---|---|
| `d1sStage`、`d1sStageCount` | number | 目前的段 1..N＋1；段數 N＋1（D01＝3，3＝決勝） |
| `d1sStageFinal` | number | 1＝決勝 |
| `d1sStageIssue`、`d1sThesis` | string | 這一段的爭點 id（`法`／`機`／`動`）與主張卡（`L2`／`L1`／`L5`） |
| `d1sThesisStatus` | string | 這一段主張的狀態：`unsaid`（還沒打出、在他手上）、`on_chain`、`down`（被打下或作廢）、`back_in_hand`（打出後被周旋收回） |
| `d1sStageRound`、`d1sStageLimit` | number | 這一段的第幾回合（ref `stage_round + 1`）與上限（決勝 0＝無上限）。殘局／§7.5 回合待打時第幾回合不前進 |
| `d1sRound`、`d1sRoundLimit` | number | 整場的回合與上限（同 §2.1） |
| `d1sStageResult1`、`d1sStageResult2` | string | 每段結果：空＝未判、`won_thesis`（打掉主張）、`won_links`（站住兩節）、`held`（他守住） |
| `d1sStagesWon` | number | 贏的段數 |
| `d1sLinks` | number | 這一段接上而仍站著的節數（ref `links_from(stage)`，提回的節算在它被提回的段） |
| `d1sLinksFinal` | number | 決勝接上而仍站著的節數（ref `links_from(final)`） |
| `d1sBreakRow`、`d1sBreakNeed` | string、number | 決勝的論破條件（16.7，ref `_break_links_ok`）：依贏的段數 `all`（全贏，需 1 節）／`some`（需 3 節）／`none`（不能論破，`d1sBreakNeed`＝0）。目前的節數是 `d1sLinksFinal`；另需破防且本回合有接上一節 |
| `d1sNoted`、`d1sNotedStage` | string、number | 筆記上待議的說法（空＝沒有）與它要在第幾段開場時提回 |
| `d1sStageNoted1..3` | string | 每一段裡記下的說法（「主持人的筆記」，空＝沒有） |
| `d1sEntryReason` | number | 進入事態正在問的理由 id（1..3；未開始或已結束時 0） |
| `d1sEntryWrong`、`d1sEntryLimit` | number | 累計答錯次數；失敗門檻（3） |
| `d1sEntryResult` | string | 空＝進行中／未開始、`won`、`lost` |
| `d1sEntryFirstLimit` | number | 這個結果給第 1 段的回合上限（`lost`＝2，其他 3） |

### 10.4 集合

§2.2 的全部集合，前綴 `d1s`（`d1sCarry`、`d1sAppraised`、`d1sNotes` 由畫面在 `d1sStart` 前一 tick 寫好；`d1sState`、`d1sEvents`、`d1sPChain`、`d1sOChain`、`d1sHand`、`d1sKnocked`、`d1sKnown`、`d1sRecord`、`d1sClaimList`、`d1sClaimVoid`、`d1sClaimSoph`、`d1sClaimCrack`、`d1sClaimStand`、`d1sRep`、`d1sFavour`、`d1sEpS08..10`、`d1sEpRep` 由引擎寫）。不同處與新增：

| 集合 | 種類 | 內容 |
|---|---|---|
| `d1sEvents` | list string | 同 §2.3，加 §10.5 的新紀錄。**`d1sStart` 之後不是空的**：第 1 段開場的 `stageOpen`（ref `debate_start_events`）。進入事態的兩個脈衝也各自清空它再寫進入事態的紀錄 |
| `d1sHand`、`d1sOChain`、`d1sKnocked` | list string | 改口牌的 id 帶撇號（`L1'`、`L2'`、`L5'`，`d1sCard` 表的 id） |
| `d1sRecord` | list string | 用法多一種 `recall`（提回的說法也算說過） |
| `d1sClaimList` | list string | 同 ref `known.claim_list`：**包裡的說法也列**（ref 的選擇器不灰掉），W1A（沒有證物）永遠在；E01（主持人展示的物證）的說法不必攜帶 |
| `d1sClaimSource` | map string | 鍵＝說法 id（含 `CATCH:<卡>`），值＝下一回合用它議論／截斷／拆台時的來源（ref `known.source_of`）：`table`、`noted`（會被記下）、`blocked_noted`（筆記上已有一筆，會被擋下）、`blocked_past`（屬於已談過的段，會被擋下）。殘局、§7.5 回合與決勝一律 `table`；抓住他的話一律 `table` |
| `d1sTable` | list string | 下一回合桌上的證物（資料順序）：持有（攜帶或主持人展示）且屬於目前這一段；決勝、殘局、§7.5 回合時是持有的全部 |
| `d1sBag` | list string | 攜帶了但不在桌上的證物（資料順序；主持人展示的物證不在包裡） |
| `d1sEntryState` | map number | 進入事態：`on`（已開始）、`ri`（正在問的理由索引，0 起）、`wr`（答錯次數）、`res`（0 進行中／1 won／2 lost） |

主持人展示的物證：`d1sEvidence.host`＝1（`hostStage`＝它展示的段）。說法屬於哪一段：`d1sClaim.stage`；證物：`d1sEvidence.stage`。

### 10.5 事件紀錄（新的紀錄種類）

格式同 §2.3（`|` 分隔、數字 `%.6g`、布林 1／0）。順序＝ ref `resolve_round` 的事件順序。

| 紀錄 | ref 事件 | 欄位 | 何時 |
|---|---|---|---|
| `stageOpen\|段\|爭點\|決勝\|上限\|主張` | `stage_open` | | `d1sStart`（第 1 段）；結束一段的那次 lock 裡緊接在 `stageEnd` 之後 |
| `claimNoted\|說法\|段\|所屬段\|用法` | `claim_noted` | 用法 `argue`／`intercept`／`dismantle` | 拿包裡屬於後面的段的說法、筆記是空的：記下（這一回合玩家的行動是沒有效果的周旋） |
| `claimBlocked\|說法\|段\|所屬段\|用法\|原因` | `claim_blocked` | 原因 `notebook_full`／`past` | 筆記上已有一筆，或屬於已談過的段 |
| `rebutVoid` | `rebut_void` | | 記下／擋下的回合他反駁：沒有對象 |
| `recall\|說法\|段\|詭辯\|裂痕` | `recall_land` | | 提回：開場之後，筆記上的說法接上她的鏈（前面可能有 `pDmg\|10\|contradiction` 與 `redCrack`，之後可能有 `cardDropped`） |
| `recallVoid\|說法` | `recall_void` | | 提回時說法已不可用（D01 資料不會發生） |
| `claimLand\|說法\|段` | `claim_land` | | 回合內她的節接上（緊接在 `pAttach`、`oDmg` 之後） |
| `claimCut\|說法\|卡\|段` | `claim_cut` | | 截斷成功（緊接在 `intercept` 之後） |
| `claimDismantle\|說法\|卡\|段` | `claim_dismantle` | | 拆台成功（在 `dismantle` 之前） |
| `thesisVoid\|卡\|段` | `thesis_void` | | 主張作廢：段的主張在段結束時（打掉主張而贏），決勝的主張在被打掉的當下 |
| `retractCard\|卡\|原卡` | `retract_card` | | 改口牌進他手上（緊接在 `thesisVoid` 之後） |
| `cardDropped\|卡\|原因\|段或說法` | `card_dropped` | 原因 `stage_won`（第三欄＝段）／`not_after`（第三欄＝站上鏈的說法） | 牌離開他的手 |
| `stageEnd\|段\|爭點\|結果\|贏\|打掉主張\|站著的節\|贏的段數` | `stage_end` | 結果 `won_thesis`／`won_links`／`held` | 段結束 |
| `keystoneBreak\|說法\|卡\|方式` | `keystone_break` | 方式 `cut`／`dismantle` | 抓漏洞（緊接在 `ronpa\|keystone` 之前） |
| `roundLimit\|她的百分比\|他的百分比\|領先` | `round_limit` | 領先 `player`／`opponent`／`level`（百分比是 0～1 的比值） | 時限到了（在 `over` 之前） |
| `entryStart`、`entryReason\|理由`、`entryCorrect\|理由\|卡`、`entryWrong\|理由\|卡\|答錯次數`、`entryEnd\|贏\|答錯次數` | `entry_*`（ref `entry.py`） | | 進入事態的兩個脈衝 |

紅色裂痕 `redCrack` 的第二欄（與之矛盾的說法）在提回時也看同一次 lock 裡稍早說過的說法。

### 10.6 狀態鍵與內部做法

`d1sState` 的鍵＝§3.2 的全部（卡的鍵把撇號換成 `r`：`hd_L2r`、`oc_L1r`、`kk_L5r`…），加：

| 鍵 | 意義 |
|---|---|
| `ent` | 進入事態結果 1 won／2 lost |
| `stg`、`sr`、`sl` | 目前的段、這一段已打完的回合數、這一段的上限（決勝 0） |
| `res1`、`res2` | 段結果 0 未判／1 打掉主張／2 站住兩節／3 守住 |
| `th1..th3` | 主張狀態 0 unsaid／1 on_chain／2 down／3 back_in_hand（ref `_sync_theses`，每次 lock 結束時同步） |
| `nt1..nt3` | 每段記下的說法（說法索引＋1） |
| `nb` | 筆記上待議的說法（說法索引＋1；整場最多一筆） |
| `sw`、`ssp`、`pdn` | 贏的段數、他這一段開口的次數、進殘局那一回合主張被打下（殘局後補判） |
| `pst_<說法>` | 她的鏈上這一節接上的段（ref `PNode.stage`） |

做法同 §3：一次 lock＝一個純函式（產生器裡逐行照 ref 寫的 `held`、`thesis_hit`、`not_after`、`stage_step`、`end_stage`、`open_next_stage`、`recall`、`staged_cards`）。段轉換與提回**在結束那一段的同一次 lock 裡**做（ref `resolve_round` 結尾的 `_stage_step`），沒有另外的「下一段」脈衝。

對手 AI（§9.4）：牌的可用性逐段判定；決勝的出牌順序依第 1 段結果選 `play_order_by_act` 的 won／lost 那一欄；出牌順序沒點名的牌（決勝時剩下的 F1／F2、改口牌…）依手牌順序（`hd_` 序號）排在最後；怒氣中沒有可用的牌時抽籤 3 是 `weighted(反駁 35, 周旋 20)`（同一條 `d1s_rs_base` 流，n＝55）；強制主張在抽籤 4 之後、抽籤 5 之前。五條流與抽籤契約同 §3.4，每條流每次決定最多抽一次。

### 10.7 進入點

1. `d1sEntryStart` → 若干次 `d1sEntryAnswer`（每次之前寫 `d1sEntryCard`）：只動 `d1sEntryState` 與 `d1sEvents`。
2. 寫 `d1sCarry`／`d1sAppraised`／`d1sNotes`、`d1sEntry`、`d1sSeed`，下一 tick `d1sStart`：清空引擎的清單、依攜帶集合與進入事態結果寫初值（第 1 段開場，`sl`＝3 或 2）、`d1sEvents` 寫 `stageOpen|1|法|0|<上限>|L2`、抽第 1 回合的決定、寫選擇器、`d1sClaimSource`、`d1sTable`、`d1sBag`。
3. 每回合 `d1sLock`：清空 `d1sEvents` → 判定來源（§16.3：記下／擋下回合或一般回合；殘局與 §7.5 回合不受限）→ 結算 → 站上鏈的說法的 `not_after_claims` → 規則 ③ → 段的判定、結束、開下一段與提回 → 整場時限（殘局或 §7.5 回合待打時不判）→ 下一回合開始的衰退 → 抽下一回合的決定 → 選擇器與來源、桌上與包裡 → 結束時的結算 → 寫回全部鍵。

### 10.8 衍生表（`data/d01s/`）

§5 的 7 張（前綴 `d1s`），欄位相同，另加：`d1sClaim.stage`（說法屬於的段；抓住他的話 0）；`d1sCard.stage`（牌的爭點所屬的段）、`thesisOf`（是第幾段的主張，0＝不是）、`retractOf`（改口牌取代的原卡）；`d1sEvidence.stage`、`host`（主持人展示）、`hostStage`。新表 `d1sEntryCard`（`id`、`idx`：觀察卡 ENT1..3）與 `d1sEntryReason`（`idx`、`id`＝理由 id、`answer`＝正確的卡）。改口牌的 loc 鍵（`label`、`state`、`push`、`down`）取自資料的 `retract.loc`（9d3db8f：`CARD_D01_L1R` 等；短名照慣例是 `<label>_SHORT`），沒有時用原卡的；`tell`、`retract`、`catch` 為空字串。產生器跟其他 loc 鍵一樣直接讀 `ref/data/d01s_debate.json`（ref 載入器不讀 loc）。

### 10.9 圖的大小

6000 節點／17152 邊（expr 2668、map.set 983、constant 531、gate 456、coll.add 400、map.get 360、lookup 178、coll.remove 154、format 143）；狀態鍵 356 個。`d01` 引擎不變：4430／11134。

### 10.10 驗證（`uv run tests/check_debate_v2.py --variant d01s [--seeds K] [--route NAME] [--no-play] [--verbose]`）

同 §6 的 harness 與逐回合逐欄比對，加上：

1. **8 條路線**（ref `routes_acts.py`，執行時讀）：強制對手，每條一個種子 2000＋i、一次 harness 執行；每條路線前面先跑進入事態（依路線的 won／lost，以種子決定答錯幾次、在哪裡答錯），每次回答後比 `d1sEntryState`、進入事態的事件與輸出。
2. **補充的劇本局**（`STAGED_SCRIPTED`，種子 3000＋i）：強制的前段（每一手都是 AI 在那個狀態做得出來的，執行時以 `possible_decisions` 檢查），之後 ref 機器人對 AI 打到結束：`keystone cut`（截斷 L2 抓漏洞）、`retractions`（他打出 L2′、L1′、L5′）。
3. **ref 機器人對局**：`play.play(攜帶, 種子, data="d01s", entry=…)`，種子 1..K × 5 組攜帶（ref `test_v2_acts_play.py` 的 full／psych／min／clock／liars）× 進入事態 won／lost。
4. **隨機合法行動對局**：同樣的種子、攜帶與進入事態結果；玩家每回合從 ref `legal.legal_moves` 隨機挑一個 ref 接受的（含包裡的說法＝記下與擋下、每個拆台目標、援護、殘局與 §7.5 的選擇）。
5. 每回合比：ref `State` 每個欄位（含 §16 的全部欄位與鏈上每節的段）、清單鏡像、完整事件紀錄（起始的 `stageOpen` 也比）、選擇器與四張說法 map（含 `d1sClaimSource`，逐一對 `known.source_of`）、`d1sTable`／`d1sBag`、§10.3 的段輸出、下一回合的決定與預兆；結束時 `results.compute` 與 `epilogue`（`results.py`／`epilogue.py` 在分段資料下不必改）。

結果（2026-12-24）：

- `--variant d01s`（`--seeds 4`）：90／90 PASS（路線 8＋劇本局 2＋機器人 40＋隨機 40），90 次 harness 執行約 20 秒。`--seeds 20`：410／410 PASS（約 100 秒）。
- 預設（`d01`）不變：60／60、結局台詞 29／29；`uv run tools/gen_debate_v2.py --check` 對兩個變體都通過，`d01` 的輸出位元不變。
- 結局台詞（只印、不判失敗）：分段 25／29（沒走到 S08 L009／L010〔通靈板：P1 的說法屬於決勝〕、S09 L008、S10 L005）。

涵蓋（預設的 90 場，多少場走到；`--seeds 4` 的完整執行任何一項為 0 就判失敗，列為不可達的除外）：

| 項目 | 場數 | 項目 | 場數 |
|---|---|---|---|
| 記下 | 40 | 提回 | 40 |
| 擋下：筆記已有一筆 | 27 | 擋下：已談過的段 | 31 |
| 段結果：打掉主張 | 48 | 段結果：站住兩節 | 26 |
| 段結果：守住 | 48 | 論破：全贏（1 節） | 39 |
| 論破：贏 1 段（3 節） | 4 | 0 段：到決勝而不能論破 | 33 |
| 抓漏洞：拆台 | 2 | 抓漏洞：截斷 | 1（劇本局） |
| 逆論破 | 3 | 時限：她領先 | 1 |
| 時限：他領先 | 2 | L1′／L2′／L5′ 打出 | 1／1／1（劇本局） |
| F3 因 `not_after_claims` 離手 | 1 | 她在段內歸零 | 1 |
| 進入事態 won／lost | 49／41 | 他在段內歸零（殘局在決勝之前） | 0：不可達 |

他在段內歸零不可達：決勝之前最多 6 個算數的回合（3＋3；進入殘局的回合不算，但殘局只能由歸零進入），他有 230。對 ref 做完整的分支定界搜尋（玩家每回合只議論或截斷強辯、只用桌上的說法；他周旋、立論或強辯任何可打的牌；四組攜帶），決勝前他最低剩 71.64；沒算進的行動（拆台 10、反駁落空 5、打迷糊仗 3）每回合都比議論少。所以段內的殘局（`pdn` 補判、段的回合不前進）只有在 `d1sStageRound` 的規則上由「殘局待打時不前進」的程式碼覆蓋，沒有對局走到。

變異檢查（改產生器 → `--variant d01s` 失敗 → 還原）：

| 變異 | 結果 |
|---|---|
| 筆記上已有一筆時仍可再記下 | 63／90，第一個：路線 4 第 2 回合 `stage_noted` |
| 提回的節加連擊 | 50／90，路線 3 第 2 回合 `player_combo` |
| 段的最後一回合不強制主張 | 32／90，路線 5 第 2 回合 決定的牌 |
| 提回的節不算這一段站著的節 | 50／90，路線 3 第 2 回合 鏈上的段 |
| 決勝的主張被打掉時不立即作廢 | 56／90，路線 8 第 7 回合 他的手牌 |
| 時限平手算她贏 | 沒抓到（90／90）：沒有一場在時限時兩邊百分比相等（浮點的比值幾乎不會相等） |

### 10.11 限制與待確認

1. 進入事態的無效回答（未開始、已結束、卡不在表上）引擎不做事；ref 會丟 IllegalAction。畫面只送有效的卡。
2. `d1sTable`／`d1sBag` 在殘局、§7.5 回合與決勝把持有的證物全放桌上（跟 `known.source_of` 一致：那些回合沒有 §16.3 的限制）；ref 沒有這兩張清單的函式（`routes_acts._table` 只看段），這是引擎的定義。
3. 他在段內歸零不可達（§10.10），相關的程式碼路徑沒有對局驗證。
4. 時限平手（兩邊百分比相等）沒有對局走到。
5. 框架限制：沒有遇到。分段規則全部能以 §3 的做法表示；集合的容量（`d1sState` 1024、`d1sEvents` 512）足夠。harness 的 `hNum` 上限 65536，所以分段的路線每條一次 harness 執行。
