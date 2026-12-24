# 流圖（M4c：Ch.1～3 全程可玩：劇情、蒐證、線索板、熱身、論戰、結算）

v2 示範關卡 D01：M4a 2026-11-19（S01 報紙、S02～S03 劇情、S04 熱身、D01 的場景 BGM，§4.10、§4.14）；4.3 2026-11-19（論戰的劇情：S07、串場、亞瑟的預兆台詞、論戰音樂，§4.2、§4.10、§4.12）；4.4 2026-11-19（結局：S08 台詞與結算畫面、S09 章末報紙、S10 結案筆記、S11 佔位與回到標題，§4.15；S01 報紙的版畫、熱身的對白框、論戰畫面的可信度數字，§4.12、§4.14）。

狀態：場景 BGM 2026-11-07（設計的逐場景 BGM 表 `source/staging/bgm_cues_ch01-03.csv` → `data/bgmCues.json`：台詞與報紙顯示時以場景的 cue 優先於時機預設，淡化分 cross／cut／out，結尾卡淡出靜音，§2.1、§4.1、§4.2、§4.10；`tests/check_music.py` 加 Ch.3 熱身重播，§6）。音樂 2026-11-06（第一批音檔：背景音樂播放與論戰結束音效，§4.8、§4.10，`tests/check_music.py`，§6）。G5／G6 2026-11-06（熱身手牌 4 張、觀察卡 OBS_CH03_01／02，選擇器列出整手；出示觀察卡＝失誤，`MSG_WARMUP_WRONG` 之後在 vn 播放警督的反駁 W001／W002，§4.2、§4.8；熱身失敗與一次失誤以主遊戲測試，§6）。M5c 2026-11-06（XTAtrium 4352f29 起的 SDK：AT-036 `xtatrium compile --game` 在每個跑主遊戲的檢查之前執行，§6；熱身失敗的收尾台詞 S04 F001～F004 與熱身的 `postWin`／`postLose`，§4.2、§4.8；尾聲出錯牌的結算台詞，§4.8；重新論戰不重播開場台詞，§4.1、§4.2；「全部調查完畢」自動跳出結束確認，§4.4；鑑定台詞 `evidence.appraisalKey`，§4.6；論戰的對手筆記覆蓋層、預估列候選比較 `preview_vs`、狀態列旗標 `st_flags`、臨場硬接、敗北回顧，§4.8；結算的讀對預兆，§4.9；音樂掛鉤，§4.10）。M5b 2026-11-06（論戰場景的開場與收尾台詞在 vn 播放，`script.cue`，§4.2；蒐證彈窗的反應台詞、結束蒐證的確認與漏證／補撿訊息、場景名、警方報告的筆記，§4.4；論破門檻的 `{stage}`、標籤分隔符號，§4.5、§4.6；預估列 `UI_DEB_PREVIEW`（裁決 G4）與詭辯鈕的原因，§4.8；結算不重播已播過的結局台詞，§4.9）。M5a 2026-11-06（XTAtrium 5aad137：AT-047 `atrium.ui.list` 的 `bare` 寫行動鈕的可用狀態，§4.8；AT-046 `atrium.ui.list` 的欄位參照取代組合鍵表、`atrium.textf` 取代展開的字串鍵，§5.2、§7.2；AT-043 跨圖脈衝同 tick，`debCmd*` 不再鎖住，§4.8；`debScript` 以 `columns` 宣告）。M4c 草案 2026-11-06（論戰 UI、書法大字、結算與後果接上論戰引擎，§4.8、§4.9；之前：M3 M2 第二輪之後：蒐證、證物冊、線索板接上 UI 並把板面交給論戰引擎；AT-040 `.emitted` 與 `find` 的 `from`／`filters`、AT-041 `atrium.gate`／`expr.truth` 已採用）。依據：`docs/architecture.md` §3、§8；`docs/ui-contracts.md`（title、vn、paper、investigate、board、evbook）；`docs/data-schema.md` §1～§5、§9、§13；`docs/debate-engine.md` §2.2；`docs/rulings.md`（C4、D2～D4、D11、F1、F3、F5、F6）；01-systems §1、§2、§3.1；XTAtrium docs 02 §2.3、04、05 §5.4、08 §8.1～§8.5a。

本文件說明 `flows/*.xtflow` 每一張圖做什麼、圖與圖之間經哪些 `world.*` 訊號與集合溝通、「步驟」的介面合約，以及已知限制。M3 範圍：標題 → 選章 → 開場報紙 → 逐行播放 vn 場景 → 蒐證（調查點、刻度、鑑定、提示、證物冊、保底、漏證）→ 線索板（放卡、理由、拉線判定、推理鏈、鑑定、進入論戰前檢查、交給論戰引擎的板面）→ 熱身（Ch.3）→ 論戰（布丁論戰、Ch.2、Ch.3）→ 結算（後果、重新論戰、結算場景台詞）→ 下一章。語言可即時切換。

## 1. 產生方式

全部由 `tools/gen_flows.py` 產生（論戰 UI 與結算圖在 `tools/gen_debui.py`，由 gen_flows 匯入；論戰引擎 `debate_engine`／`debate_warmup` 由 `tools/gen_debate.py` 產生；`uv run tools/gen_flows.py`；`--check` 只比對、不寫檔；`--stats` 印節點數）。產生器同時寫三樣東西，改任何一樣都改產生器再重產，不要手改：

- `flows/*.xtflow`：下表六張圖。
- `data/flow/*.json`：流圖用的輔助表（§5），全部由 `data/*.json` 推導。
- `game.json` 中流圖擁有的條目：`signals` 的 `trust`／`bookOpen`／`caseOutcome`、`collections`（§2.2）、`tables` 的 `flow*`（整組重寫：不再產生的表從 `game.json` 與 `data/flow/` 刪掉；`--check` 把多出來的檔案算成過期）與 `debScript`（物件形式，帶 `columns`）、`flows` 的清單與順序。其他條目原樣保留。

`flows` 依序載入 `main`、`settings`、`dialogue`、`paper`、`investigate`、`board`、`debate_ui`、`debate_engine`、`debate_warmup`、`d01_warmup`、`d01_investigate`、`d01_debate_ui`、`d01_debate_engine`、`d01s_debate_ui`（分段論戰畫面，§4.16）、`d01s_debate_engine`（分段論戰引擎，`docs/debate-engine-v2.md` §10）、`d01_end`、`result`、`music`（`debate_ui` 在引擎之前：它寫的值與送的脈衝引擎同 tick 都收到；引擎寫的值 `debate_ui` 下一 tick 才讀到，`docs/debate-engine.md` §7.6）；載入順序就是同一 tick 內的執行順序（05 §5.4「跨圖可見性」）。

| 圖 | 節點／邊 | 職責 |
|---|---|---|
| `main` | 77／155 | 應用狀態機：語言切換（標題與設定共用）、選章、步驟執行器（`steps` 表）、畫面可見性、證物冊、對手筆記與設定覆蓋層、結尾卡、重新論戰旗標、離開遊戲 |
| `settings` | 54／84 | 設定覆蓋層的內容（§4.11）：解析度與視窗模式（`atrium.display.set`、`display.*`）、大字譯名 |
| `dialogue` | 87／176 | `vn` 步驟：依 `script` 表逐列把可播放的對白寫進 `ui#vn`；論戰／熱身步驟前後的台詞與熱身中的反駁（§4.2）；結算步驟的場景台詞（§4.9） |
| `paper` | 44／71 | `paper` 步驟：依 `papers` 表填 `ui#paper`，兩頁翻完即結束 |
| `investigate` | 699／1253 | `investigate` 步驟（01-systems §1）與證物冊 `ui#evbook` |
| `board` | 1915／4124 | `board` 步驟（01-systems §2）：抽屜、板面、理由、拉線判定、推理鏈、鑑定、進入論戰、論戰引擎的板面輸入 |
| `debate_ui` | 1739／3377 | `debate`、`warmup` 步驟（§4.8）：引擎輸入、`ui#debate`、`ui#cutin`、`ui#notes`、玩家選擇、臨場硬接、揭示播放（含熱身的反駁，裁決 G5）、敗北回顧、論戰結束音效 |
| `result` | 140／210 | `result` 步驟（§4.9）：`ui#result`、信任度、報紙側欄的結果、證物後果、重新論戰 |
| `d01_debate_ui` | 967／1796 | v2 示範關卡 D01 的論戰畫面（§4.12）：開發入口的攜帶集合、`d01_debate_engine` 的指令、`ui#d1debate`、`ui#cutin`、事件紀錄的播放、結果框 |
| `d01s_debate_ui` | 3700／7900 | 分段論戰畫面（§4.16，`gen_debui_v2` 的變體 `d01s`）：進入事態、`d01s_debate_engine` 的指令、`ui#d1sdebate`、`ui#cutin`、戲段的選擇與播放、結果框 |
| `d01_warmup` | 76／127 | v2 示範關卡 D01 的熱身論戰（§4.14）：`ui#d1warm`、三個論點與三條觀察、失誤、`world.d1Warmup` |
| `d01_end` | — | v2 示範關卡 D01 的結算畫面（§4.15，`tools/gen_end_v2.py`）：`ui#d1result` 的等級、名聲明細、好感、繼續 |
| `music` | 108／191 | 背景音樂（§4.10）：`world.bgmMoment`、場景 cue（`bgmCues`）、`world.bgm`、`atrium.music.play`／`stop`（bgm 通道；cross 1.5 秒交叉淡化、cut 0.2 秒淡出後全音量、out 2 秒淡出） |

### 1.1 寫法上的三條規則

1. **邊的順序**：一個節點依檔案順序沿各邊送出值或脈衝（05 §5.4）。需要看到「已結算」值的脈衝先經 `merge` 或閘（脈衝輸出在送出前結算）。條件效果一律走閘：運算式條件用 `atrium.gate`（`cond` ＝運算式的數值，08 §8.5a），布林條件用「脈衝閘」（`state` 的 `guard`）。
2. **不能回授**：Kahn 排序含所有節點邊（含脈衝邊），所以「一個值決定某脈衝能不能通過，而那個脈衝又改這個值」在圖裡是環。這類狀態一律放在 map 集合（`invState`、`boardState`、`caseNum`、`dlgState`）：寫入是效果、讀取是查詢，兩者之間沒有邊。代價是同一 tick 內讀不到新值（下一條）。
3. **集合在下一 tick 才讀得到**：效果立刻改變集合，但輸入沒變的查詢只在下一 tick 的第 (4) 步重算（08 §8.0、§8.3.2）。所以「先改再讀」的工作拆成兩個 tick：第二段掛在一個 1 ms、不重複的 `timer` 上（它在下一 tick 的第 (4) 步觸發）。產生器把所有 `timer` 宣告在最後，所以那一步裡每個查詢都已先重算（第 (4) 步依宣告順序執行）。`forEach` 是例外：它在觸發當下複製集合，迭代中鍵值改變的查詢會立即重算，所以「清空 → addAll → forEach」可以在同一個脈衝內完成。

## 2. world 訊號與集合

### 2.1 訊號

全部在 `game.json` 的 `signals` 宣告。值型訊號在一張圖內只有一個寫入邊（05 §5.3）；脈衝可由多張圖寫入。

| 訊號 | 型別 | 寫入者 | 讀取者 | 意義 |
|---|---|---|---|---|
| `world.language` | string | `main`（另：`--lang`） | 宿主、全部 `atrium.text`、`investigate`／`board`（重寫清單） | 目前語言（08 §8.1 自動宣告）。 |
| `world.chapter` | number | `main` | `dialogue`、`investigate`、`board` | 目前步驟所屬的章（`steps.chapter`）；尚未選章時 0。 |
| `world.stepRow` | number | `main` | （除錯用） | 目前步驟在 `steps` 表的列號；−1＝沒有步驟。 |
| `world.stepKind` | string | `main` | 各步驟圖 | 目前步驟的 `steps.kind`。 |
| `world.stepArg` | string | `main` | `paper` | 目前步驟的 `steps.arg`。 |
| `world.stepScene` | string | `main` | `dialogue` | 目前步驟的 `steps.scene`。 |
| `world.stepBegin` | pulse | `main` | 各步驟圖 | 每進入一個步驟發一次（值先寫好再發）；選章時若所選的列就是目前列，也再發一次（重玩同一章）。 |
| `world.stepDone` | pulse | 各步驟圖 | `main` | 目前步驟結束；`main` 在下一 tick 前進到下一列。 |
| `world.bookOpen` | bool | `main` | `investigate` | 證物冊覆蓋層開著。 |
| `world.trust` | number | `result` | `investigate`、`board`、`debate_ui`（`chapter_values`） | 警督信任度永久值（01-systems §3.1，起始 3）＝ 3 ＋ `progress.trustAdj`（結算圖讀不到自己寫的 world 值，所以永久值存在集合）。本案有效值＝永久值＋`caseMod.trust`（熱身），夾在 0～5。 |
| `world.caseOutcome` | string | `result` | `paper` | 上一案的結果：`win`／`notorious`／`lose`（§3.3 判定順序；Ch.1 未達成記 `lose`）；按結算的「繼續」時寫入。 |
| `world.resultLines`、`world.resultBranch` | pulse、string | `result` | `main`、`dialogue` | 結算畫面按「繼續」：播放結算場景（`steps.scene`）中 `script.branch` ＝ `win`／`lose` 的台詞。 |
| `world.debRetry` | pulse | `result` | `main` | 重新論戰（A-14）：步驟回到論戰（`cur.decrement`）。 |
| `world.debRetrying` | bool | `main` | `main`、`dialogue`、`debate_ui` | 目前的論戰步驟是由重新論戰進入的（`debRetry` 時 true，下一次 `stepDone` 時 false；在步驟開始的脈衝之前寫好）：不播開場台詞（§4.2），板面還原為鎖定時的樣子（§4.8）。 |
| `world.notesOpen`、`world.notesShown` | pulse、bool | `debate_ui`、`main` | `main`、`debate_ui` | 打開對手筆記覆蓋層（`ui#notes`）；覆蓋層開著（論戰暫停，§4.8）。 |
| `world.settingsShown` | bool | `main` | `debate_ui` | 設定覆蓋層開著（論戰暫停，同對手筆記，§4.8、§4.11）。 |
| `world.bgmDeb` | string | `debate_ui` | `music` | 論戰中的音樂時機（§4.10）。 |
| `world.cutinSub` | bool | `settings` | `debate_ui` | 大字譯名（01-systems §4.6、§4.7 在地化）：預設開；英文時且開著才寫 `cutin.subtitle`（§4.8、§4.11）。 |
| `world.bgmMoment`、`world.bgm` | string | `music` | `music`（播放） | 目前的音樂時機，與要播的 BGM id：場景 cue 生效時是 cue 的曲子，否則是時機的曲子；空字串＝靜音（§4.10）。 |
| `world.vnLine` | string | `dialogue` | `music` | vn 目前顯示的劇本行 id（`script.id`；每次顯示一行時寫入，換步驟不清除，§4.10 以場景比對排除上一步驟的行）。 |
| `world.endCard` | bool | `main` | `music` | 結尾卡（`UI_TO_BE_CONTINUED`）正顯示（＝`ui#title.ended`）：音樂淡出（§4.10）。 |
| `world.bgmD1`、`world.d1Cue` | string | `d01_debate_ui` | `music`、`dialogue` | D01 論戰中的音樂時機；論戰結束後 vn 要播的 S07 cue（`postWin`／`postLose`，§4.12 4.3 追加）。 |
| `world.d1Warmup` | string | `d01_investigate`（選章時預設 `pass`）、`d01_warmup`（結果確定時） | `d01_investigate`（鑑定次數）、`d01_debate_ui` | D01 熱身的結果 `pass_clean`／`pass`／`fail`（§4.14）。 |
| `world.d1Dev` | bool | `main` | `d01_debate_ui` | 標題版本選單的「只玩論戰」列（`debateOnly` 1；原本的開發入口）進入了論戰列（選章與整章的列時 false）：論戰載入路線 A 的固定攜帶（§4.1、§4.13）。 |
| `world.d1Staged` | bool | `main` | `dialogue`、`paper`、`d01_investigate`、`d01_end` | 目前步驟屬於章 103（分段論戰的整章，§4.17）：`steps.chapter` ＝ 103，與 `world.chapter` 同時寫入、在步驟開始的脈衝之前。章 103 共用 D01 的步驟種類與流圖，它們在這個訊號上分岔（`tools/gen_flows.py` `STAGED_CHAPTER`）。 |
| `world.verStart`、`world.verChapter` | pulse、number | `main` | `d01_investigate` | 標題版本選單的整章列（`debateOnly` 0）開始了章 `verChapter`（值先寫好再發）：章自己的流圖據此做開局重置，同 `ui#title.chapter.emitted`（§4.1）。 |
| `world.d1StepBack` | pulse | `d01_investigate` | `main` | 攜帶畫面的「返回」：步驟回到上一列（`cur.decrement`，§4.13）。 |
| `world.d1TalkKey`、`world.d1TalkGo`、`world.d1TalkEnd`、`world.d1TalkBack` | string、pulse、pulse、pulse | `d01_investigate`（Key、Go、Back）、`dialogue`（End） | `dialogue`、`main` | 章 103 的對話（§4.18）：Key（場景鍵 `D01_<scene>`）先寫好再發 Go：`dialogue` 在 vn 上逐行播放，`main` 下一 tick 換到 vn；播完 End；`d01_investigate` 把對話之後要顯示的東西準備好以後發 Back，`main` 下一 tick 換回 d1inv。 |
| `world.debGo` | pulse | `dialogue` | `main`、`debate_ui` | 論戰／熱身步驟的開場台詞（`script.cue` = `pre`）播完（沒有時在步驟開始的同一 tick）：論戰畫面出現、論戰開始（§4.2、§4.8）。 |
| `world.debEnd`、`world.debCue` | pulse、string | `debate_ui` | `dialogue` | 論戰結束（原本的 `stepDone`）；`debCue` ＝ 收尾台詞的 `script.cue`：論戰勝利或熱身通過 `postWin`、其他（含熱身失敗：本案信任度 −1）`postLose`。 |
| `world.vnShow` | pulse | `dialogue` | `main` | 有收尾台詞（或熱身的反駁）：畫面換回 vn。 |
| `world.debAside`、`world.debAsideCue` | pulse、string | `debate_ui` | `dialogue` | 熱身出示觀察卡後（裁決 G5）：在 vn 播放 `script.cue` ＝ `debAsideCue`（`wrong:<卡>`）的台詞，論戰暫停（§4.2、§4.8）。 |
| `world.debBack` | pulse | `dialogue` | `main`、`debate_ui` | 反駁台詞播完：畫面換回 debate，論戰繼續。 |
| `deb*`、`dw*` | | `debate_ui`／引擎 | | 論戰引擎的介面（`docs/debate-engine.md` §2.1）；`debOppBonus`（漏證加成）由 `debate_ui` 寫。 |

### 2.2 集合

| 集合 | 種類 | 寫入者 | 內容 |
|---|---|---|---|
| `held` | list string | `investigate` | 本案已取得的卡（含劇情證物）；蒐證開始時清空 |
| `appraised` | list string | `investigate`、`board` | 已鑑定的卡 |
| `golden` | list string | `board` | 已取得的黃金線索；跨章保留（Ch.2 取得 G-01，Ch.3 使用），每次鎖板依該章結果加入或移除 |
| `oppHand` | list string | `investigate` | 漏證進對手手牌的卡（D4：每張手牌 +1、主導權 +10，由論戰接線時套用） |
| `caseNum` | map number | `investigate`、`board` | `appr`：本案剩餘鑑定次數 |
| `invState` | map number | `investigate` | `ticks` 剩餘刻度、`sc` 場景索引、`pop` 彈窗開著、`pl` 彈窗目前的反應台詞（0 起）、`msg` 結束訊息（1 補撿、2 漏證）、`arm` 「結束蒐證」已按過一次 |
| `invStr` | map string | `investigate` | `spot`：彈窗所屬的調查點（閘只讀集合，不讀彈窗自己的輸出，§1.1 第 2 條） |
| `spotSeen`、`spotsHere` | map number | `investigate` | 已調查的點；目前場景的點（id → 0 未調查／1 已調查），`spots` 清單的來源 |
| `toFind`、`needed` | list string | `investigate` | 調查點還能給的卡；其中的必需證物 |
| `notes`、`newCards` | list string | `investigate` | 案件筆記（檢視點的 `noteKey`）；證物冊打開後才取得的卡（紅點） |
| `caseSpots`、`sceneSpots` | list string | `investigate` | 迭代用的暫存清單 |
| `visSpots` | list string | `investigate` | 本案會出現的調查點（條件點依 `golden`）；「全部調查完畢」＝ `spotSeen` 的張數 ≥ 它的張數 |
| `bookList` | map bool | `investigate` | `evbook.cards` 的來源：卡 → 已揭露（目前分頁的卡，依序） |
| `row0`～`row2` | list string（5） | `board` | 三條推理鏈，卡一律從 pos 0 連續排放 |
| `reason` | map number | `board` | 卡 → 選的理由 1～3（顯示順序） |
| `caseCards`、`boardCards` | list string | `board` | 本章可上板的卡（`flowCase.cards`）；其中已持有或黃金線索的＝抽屜 |
| `boardState` | map number | `board` | `locked`、`armed`、`bouncing`、`placeMode`、`solidSaid`、`invalidSaid` |
| `slotList`／`slotPos`、`linkMap`、`chainMap`／`chainCards`／`chainSolid`／`chainSoph`、`drawerList`／`drawRset`／`drawPlaced` | map | `board` | 四個清單 port 的來源與欄位（§5.2） |
| `debBoard`、`debBoardOk`、`debBoardLink` | list（24） | `board` | 論戰引擎的板面輸入（`docs/debate-engine.md` §2.2，宣告與 `tools/gen_debate.py` 相同） |
| `dlgState` | map number | `dialogue` | `row`：目前顯示的劇本列 |
| `dbui`、`dbuiS` | map number／string | `debate_ui`（`result` 讀 `maxd`／`maxc`，寫 `res`） | 論戰 UI 的狀態（§4.8） |
| `debBoardS`、`debBoardOkS`、`debBoardLinkS` | list（24） | `debate_ui` | 鎖定時的板面（論戰第一次開始時存；重新論戰時還原，臨場硬接不留下，§4.8） |
| `uiImpK`、`uiImpS`、`uiImpO` | map number | `debate_ui` | 臨場硬接的候選：卡 → 連結種類（1 實證／2 詭辯）、所在的散卡格、理由正確 |
| `notesRule` | map number | `debate_ui` | 已記下的行為規則 1～5（跨章保留，不清空） |
| `uiNoteG`、`uiNoteR`、`uiLog`、`uiLogMis`、`uiLogNote` | map | `debate_ui` | `notes.gestures`（行動鍵 → 小動作鍵）、`notes.rules`（規則鍵 → 次數文字）、`notes.log`（回合 → 列文字、讀錯、評語鍵）的來源 |
| `caseMod` | map number | `debate_ui` | `trust`：熱身給本案的信任度修正；每章的開場報紙步驟清空 |
| `progress` | map number | `result` | `trustAdj`：永久信任度相對 3 的增減（跨章） |
| `uiNodeIds`、`uiShat`、`uiCands`、`uiParryAll`、`uiParry`、`evF`、`evN` | list | `debate_ui` | 節點 id、反駁候選與事件紀錄的拆欄（§4.8） |
| `uiActOn`、`uiActWhy` | list bool／string（4） | `debate_ui` | `debate.act_enabled`／`act_reason` 的值陣列（`bare`，§4.8） |
| `uiNodes`；`uiChains`／`uiChPos`／`uiChLink`／`uiChSel` | map | `debate_ui` | `debate.nodes`（節點 → state）與 `debate.chains`（卡 → 鏈、位置、link、sel）的來源（§4.8） |
| `resStats`、`resCosts` | map string／list | `result` | 統計（已在地化的標籤 → 值）與代價兩個清單 port 的來源 |
| `setRes`、`setResOn` | list string（6、1） | `settings` | `settings.res_options` 的來源：選項文字；選中那一項的文字（`sel` ＝ `coll:setResOn.contains`） |
| 引擎的集合 | | 引擎 | `debState`、`dwState`、`debOn`、`debEvents`、`debSnap`、`debAssisted`（`docs/debate-engine.md` §2.2） |

## 3. 步驟合約

一個步驟流圖：

- **接收**：`world.stepKind`、`world.stepArg`、`world.stepScene`、`world.chapter`（值）與 `world.stepBegin`（脈衝）。同一 tick 內 `main` 先執行，所以步驟流圖在 `stepBegin` 到達時看到的值已是新步驟的值。
- **啟動**：只在 `world.stepKind` 等於自己的種類時回應 `world.stepBegin`（脈衝閘）。
- **結束**：發一次 `world.stepDone`。
- **畫面**：步驟流圖不寫 `ui#<id>.visible`；可見性只由 `main` 決定（§4.1）。
- **UI 輸入**：只在自己的步驟進行中處理（以種類相符的閘擋住）。值型 out port 的點擊一律接 `ui#<surface>.<port>.emitted`（AT-040），同一項連點兩次也會反應；值本身在第 (5) 步先到，脈衝在第 (8) 步。

## 4. 各圖細節

### 4.1 `main`

- **語言**、**結尾卡**：同 M2；結尾卡顯示中（`ended`）同時寫 `world.endCard`（音樂淡出，§4.10）。
- **選章**：`ui#title.chapter` → `find(steps, chapter, idx = "0")`；每次 `ui#title.chapter.emitted` 以 `filter(sample)` 把列號送進計數器 `cur`。若所選的列就是 `cur`（例如結尾卡關掉後連點同一章時值不變），另由一個以「相等」為 guard 的閘直接發 `world.stepBegin`。
- **版本選單**（ui-contracts「title：版本選單」，分支 `v2-stage`）：`menu` 狀態（closed／open）：`ui#title.menu_open` → open；`ui#title.menu_close` 與開始了一個版本（`verGo`）→ closed；`menu.index` → `ui#title.menu_on`。`ui#title.versions` 由 `atrium.ui.list`（來源 `versions` 表，`key` `id`，`title`／`note` 在地化）在啟動後與每次換語言（`lang` 狀態的 `isEnUi.true`／`.false`；`main` 自己寫 `world.language`，所以不用 `lang_changed`）的下一 tick 寫入。選一列：`ui#title.version` 是 `versions` 的列號 → 讀 `chapter`、`debateOnly`、`enabled`；起點列 `verRow` ＝ `debateOnly` ? `find(steps, chapter, kind = "d1debate")` : `find(steps, chapter, idx = "0")`。`ui#title.version.emitted` 只在 `enabled && verRow >= 0` 時通過（`verGo`），否則什麼都不做（停用的列，或章還不存在）。`verGo` 依序：`endBack` false、`entry` 切到 `ver`、`d1dev`（`debateOnly` 1 → true，0 → false）、整章的列寫 `world.verChapter` 再發 `world.verStart`（給章自己的流圖：`d01_investigate` 在 `verChapter` ＝ 101 時重置 D01，同 `title.chapter` ＝ 101）、`retrying` false、`pickGo`（同選章的鎖存：`pickRow` ＝ `entry` 為 `ver` 時 `verRow`，否則 `chStart.row`）。原本的兩條開發入口（`v2dev`、`stagedev`）與 `entry` 的 `dev`／`stage` 狀態移除：`old_debate` 列等於 `v2dev`，`trial` 列（章 102 的第一列就是 `d1show`）等於 `stagedev`。
  - **章 103**（分段論戰的整章，§4.17；只玩論戰 §4.16）：步驟 `D01S_00`～`D01S_10`（`docs/data-schema.md` §3.3）。`staged` 列（整章，啟用）從 idx 0 開始並發 `world.verStart`（`verChapter` 103：`d01_investigate` 做開局重置，同章 101）。`staged_debate` 列（只玩論戰，啟用）的起點＝該章 kind `d1debate` 的列，沒有時取 kind `d1sdebate` 的列（`VERSIONS_STAGED_KIND`，`tools/gen_flows.py`、`tools/build_data.py`），並設 `world.d1Dev`（`d01s_debate_ui` 寫固定攜帶組）。分段畫面結果框的鈕：只玩論戰時「回到標題」送 `world.d1sBack`，`main` 同 S11 的回到標題（`endBack`、`chPick` −1、畫面回標題）；整章時「繼續」送 `world.stepDone`（§4.17）。畫面狀態多一個 `d1sdebate`（kind `d1sdebate` 的步驟開始的下一 tick 顯示，同 `D1_LATE`）；設定鍵 `ui#d1sdebate.settings`。`main` 寫 `world.d1Staged`（`chapter.value` ＝ 103）；章 103 的 S09 報紙 `D01_CLOSE` 換成 `D01_CLOSE_<world.d1sPaper>`（章 101 仍是 `world.d1Paper`）。
- **步驟前進**：`world.stepDone` → `cur.increment`（同 M2）。
- **畫面**：`screen` 狀態 `title`／`paper`／`vn`／`investigate`／`board`／`debate`／`result`，由 `kind` 的 `compare.true` 切換；`world.resultLines` → vn（結算場景的台詞）。`warmup` 與 `debate` 在步驟開始的脈衝（`rebegin`，`cur.value` 的最後一條邊，場景與章已結算）上決定：該場景有 `script.cue` = `pre` 的可播放列 → vn，否則 → debate；`world.debGo` → debate、`world.vnShow` → vn（§4.2）。
- **重新論戰**：`world.debRetry` → toggle `retrying` 設 true（寫 `world.debRetrying`）→ `cur.decrement`（結算步驟的前一列就是論戰步驟），步驟重新開始；這時有開場台詞也直接換到論戰畫面（`debPre` 要求 `!retrying`）。`world.stepDone` 把它設回 false。
- **對手筆記**（M5c，01-systems §4.4）：`notes` 狀態（closed／open）：`world.notesOpen` → open；`ui#notes.close` → closed；每次步驟開始 → closed。寫 `ui#notes.visible` 與 `world.notesShown`。modal 覆蓋層（`game.json` 的 `ui.surfaces` 在 cutin 之前；surfaces 不是流圖擁有的條目，手寫）。
- **設定**（ui-contracts settings）：`settings` 狀態（closed／open）：`ui#title.open_settings`、各畫面與證物冊、對手筆記的 `ui#<surface>.settings`（Esc／F1，ui-contracts「開啟設定」）→ open；`ui#settings.close` → closed；步驟開始不關。寫 `ui#settings.visible` 與 `world.settingsShown`（開著時論戰暫停，同對手筆記，§4.8）。modal 覆蓋層，在 cutin 之前、證物冊與對手筆記之後。文字語言：`ui#settings.pick_lang.emitted` 依值送 `lang.to_zh`／`lang.to_en`（與標題的切換同一個 `lang` 狀態），`lang.index` → `ui#settings.lang_sel`。
- **離開遊戲**：`ui#title.quit` → `atrium.app.quit`（XTAtrium 09 §9.6；headless 無作用）。
- **證物冊**：`book` 狀態（closed／open）：蒐證中 `ui#investigate.book` → open；`ui#evbook.close` → closed；每次步驟開始 → closed。寫 `ui#evbook.visible` 與 `world.bookOpen`。證物冊是 modal 覆蓋層，開著時下層收不到輸入。

### 4.2 `dialogue`

- `sceneKey` ＝ `format("CH0{a}_{b}", world.chapter, 場景)`（＝`script.sceneKey`）。
- 游標放在 `dlgState["row"]`。`first` ＝ `find(script, sceneKey, filters {"playable": "true"})`；`next` ＝ 同一個 find 加 `from = row + 1`（AT-040），所以場景中不可播放的列會被跳過，不再假設可播放列連續、也不假設標題在第一列。
- 步驟開始顯示 `first`；每個 `ui#vn.advance` 顯示 `next`；`next` 為 −1（場景結束）時發 `world.stepDone`。`atBegin` toggle 選 first／next，經 `merge` 結算後由 `atrium.gate`（`pick >= 0`／`pick < 0`）分流。顯示列以 `filter(sample)` 鎖住並寫回 `dlgState`；`line_seq` 在文字之後 +1。
- 顯示列 → `ui#vn` 各 port、章名、選項、`trust` 同 M2；顯示列的 `script.id` 寫 `world.vnLine`（場景 BGM cue，§4.10）。
- **結算步驟的台詞**（D6）：`result` 步驟裡 `world.resultLines` 是第二個入口；兩個 find 多一個條件 `branch` ＝（結算步驟時）`world.resultBranch`、（vn 步驟時）空字串（vn 場景沒有 branch 列）。播完發 `world.stepDone`。

- **論戰與熱身步驟的台詞**（`script.cue`，`docs/data-schema.md` §3）：`first`／`next` 之外另有一對 find（`dfirst`／`dnext`），以 `cue` 為篩選欄。步驟開始（種類 debate／warmup）時找 `pre`：有就逐行播放，播完（或一開始就沒有）發 `world.debGo`。`world.debEnd` 時改找 `world.debCue`（`postWin`／`postLose`）：有就發 `world.vnShow` 並逐行播放，播完（或沒有）發 `world.stepDone`。v2 示範關卡的 `d1debate` 步驟（4.3）同樣處理：`pre` ＝ S07 L001～L003，論戰結束後的 cue 取 `world.d1Cue`，收尾台詞播完送 `world.debBack`（回到 d1debate，步驟不結束）。重新論戰（A-14，`world.debRetrying`）時不播開場台詞：找的 cue 換成沒有任何列的 `-`，所以步驟開始的同一 tick 就發 `world.debGo`（M5c；M5b 會重播）。分類：Ch.1 S05 L002、Ch.2 S05 L002、Ch.3 S06 L002、Ch.3 S04 L002～L004 是 `pre`；Ch.1 S05 L027～L035（論破後亞瑟招認）、Ch.2 S05 L041～L042（尾聲 Wolfhart 擋下配重）與 Ch.3 S04 L006～L009（熱身通過時警督收場）是 `postWin`；Ch.3 S04 F001～F004（熱身失敗：失誤 3 次、本案信任度 2，取代 L006～L009；在地化包 2026-11-06）是 `postLose`。其餘是推薦路線的逐字稿，不播放（Ch.2 S05 L047、Ch.3 S06 L046 是尾聲出錯牌時的結算台詞，§4.8）。
- **熱身的反駁**（裁決 G5）：Ch.3 S04 W001／W002 的 `cue` 是 `wrong:OBS_CH03_01`／`wrong:OBS_CH03_02`。`world.debAside`（`debate_ui`，熱身中出示觀察卡、`MSG_WARMUP_WRONG` 停留之後）：`asideMode` 開，找的 cue 換成 `world.debAsideCue`，發 `world.vnShow`（不經 `dfirst` 的檢查：`debate_ui` 只在劇本有該 cue 的列時才發；同一脈衝裡 cue 換過去之前 `dfirst` 還是舊值）並逐行播放；播完發 `world.debBack`（`main` 換回 debate，`debate_ui` 繼續揭示播放），不結束步驟。`world.debEnd` 與步驟開始時 `asideMode` 關。

### 4.3 `paper`

同 M2。結果條依 `world.caseOutcome` 選 `sideLose*`（`lose`）／`sideNoto*`（`notorious`）／`sideWin*`（其他，含從標題直接選章時的空字串）。

### 4.4 `investigate`（01-systems §1；ui-contracts investigate、evbook）

**開始**（`stepBegin` 且種類為 investigate）：清空本案集合與 `invState`；`held` 加入本章 `obtain = event` 的卡（Ch.3：E03_02、E03_05）；警察參與章且 `world.trust ≥ 3` 時加入警方報告的卡（`flowCase.policeCards`，Ch.3 E03_01，其隱藏標籤全部算揭露，01-systems §3.1、F6）；`invState.ticks` ＝ `chapters.ticks`（−1 不限）；`caseNum.appr` ＝ `chapters.appraisals`；開場台詞 `ART_OPEN_CH0n`（警察章而沒有報告時 `ART_NO_REPORT`）。下一 tick：逐一檢查本章的調查點（`flowCase.spots`，不含 `phase = postDebate` 與 `auto` 的點；條件點 `requires = missing:G-01` 只在 `golden` 沒有 G-01 時算）：會產出卡且該卡尚未持有 → 加入 `toFind`，必需的再加入 `needed`；然後建第一個場景。

**場景**：`flowScene`（章、索引）給背景、場景名（`area_name` ＝ `SCENE_CH0x_*`，`flowScene.nameKey`）與點清單；`spotsHere` 以 forEach 重建（條件點依 `golden` 決定出現與否），`atrium.ui.list` 寫 `ui#investigate.spots`（欄位參照 `table:flowSpot[id].*`、`name` 在地化，§5.2）。左右箭頭（`nav`）改 `invState.sc`，下一 tick 重建（只有 Ch.3 有三個場景；切換不花刻度）。

**點一個調查點**（`spot.emitted`；彈窗與證物冊沒開、刻度未用完）：

| 情況 | 刻度 | 彈窗 | 其他 |
|---|---|---|---|
| 第一次調查（任何類型） | −1（刻度有限時） | — | `spotSeen`、`spotsHere` 標 1，清單重寫 |
| 檢視點 | 同上 | 1：`nameKey`／`noteKey` | `noteKey` 加入案件筆記 |
| 證物點、卡未持有 | 同上 | 2（證詞點 3）：卡名、說明、等級 | 卡加入 `held`，移出 `toFind`／`needed`，證物冊紅點 +1 |
| 證物點、卡已持有（事件中已取得、警方報告、再訪） | 同上 | 1：卡名、說明 | — |
| 已調查過 | 不扣 | 同上重播 | — |

已調查過的點免費重播（01-systems §1.2）；`revisit` 點與信任度 ≥3 時的 `HS_CH03_01` 第一次也扣 1 刻度並只顯示情報（F5、F6）：`HS_CH03_01` 這時是檢視點，彈窗與案件筆記用 `HS_CH03_01_NOTE_REPORT`（`flowSpot.reportNote` ＝ 筆記鍵加 `_REPORT`，字串表有才填）。

**反應台詞**：彈窗內文下方是該點的反應台詞（`hotspots.lines` 中可播放、不是鑑定台詞的列，依序；`flowSpot.nLines`、`line0..`／`spk0..`，旁白沒有名牌）：`popup_speaker`／`popup_line` 先顯示第一句；點一下（`dismiss`）還有下一句 → `invState.pl` +1，下一 tick `popup_line_seq` +1；最後一句之後的那一下才關閉彈窗（`popup_more` 告訴 UI 這一下是否關閉，卡片在關閉時才飛向證物冊）。鑑定台詞（`evidence.appraisalKey`）不在這裡播（它說的是隱藏標籤）。點擊後亞瑟的一句（Ch.1 沒有，亞瑟還不是助手，§1.11）：刻度用完 `ART_TIME_OUT`、剩 3 格 `ART_TIME_LOW`，否則取得關鍵證物 `ART_FOUND_KEY`、劇情證物 `ART_FOUND_PLOT`、替代證物 `ART_SUB_FOUND`。

**彈窗關閉**（最後一句之後的 `dismiss`）：刻度已用完時，若還缺必需證物 → 亞瑟補撿（§1.7）：缺的卡全部加入 `held`，彈窗以訊息樣式（`popup_kind` 4）顯示 `MSG_INV_RESCUE`（`{name}` ＝ 補撿的卡名，以 `UI_TAG_SEP` 連接），台詞列是亞瑟的 `ART_RESCUE`；下一次關閉（或沒有缺卡時這一次）→ 結束蒐證。

**全部調查完畢**（§1.7，M5c）：最後一個沒看過的調查點的彈窗關閉時（刻度未用完、必需證物已齊、`spotSeen` 張數 ≥ `visSpots` 張數），提示氣泡自動顯示 `WARN_INV_END_ZERO` 並把 `invState.arm` 設 1（再按一次「結束蒐證」就結束）；每案只跳一次（`invState.auto`）。不強制：點調查點或換場景照樣解除。Ch.2～3 的刻度少於調查點（裁決 F1），實際只有 Ch.1 會觸發；Ch.1 也用這句（設計沒有 Sherefox 版）。

**結束蒐證**（`end`，只在 `can_end` ＝ `needed` 為空時）：第一次按下只在提示氣泡顯示確認（01-systems §1.7）：Ch.2～3 `WARN_INV_END`（`atrium.textf` 填 `{left}` ＝ 剩餘刻度，值在按下時鎖住；全部調查完畢時 `WARN_INV_END_ZERO`）；Ch.1（刻度不限、亞瑟還不是助手，§1.11）還有卡沒找到時 `SHF_C1_REMAIN`，都找到了就不確認。第二次按下才結束；之間點了調查點或切換場景要重新確認（`invState.arm`）。結束（或上述刻度用完）：`toFind` 中 `obtainable` 的卡在 `chapters.missToHand` 時進 `oppHand`（§1.8、D3、D4）；`missToHand` 的章下一 tick 以訊息彈窗顯示 `MSG_INV_MISSED`（`{n}` ＝ `oppHand` 張數；0 張時 `MSG_INV_MISSED_NONE`），關閉後發 `world.stepDone`；Ch.1 直接發。

**提示**（`ask_hint`）：`toFind` 的張數 ≥4 `ART_REMAIN_MANY`、1～3 `ART_REMAIN_FEW`、0 `ART_REMAIN_NONE`；Ch.1 為 Sherefox 的 `SHF_C1_REMAIN`（還有）／`SHF_C1_IDLE`（沒有了；設計只有這兩句 SHF_）。

**證物冊**：打開時與換分頁、選卡、鑑定、換語言後（下一 tick）重寫 `cards`：0 本案證物（`held` 中非劇情證物）、1 黃金線索（`golden`）、2 私人收藏（`held` 中的劇情證物）；`notes` 寫案件筆記。詳情：`sel_name`／`sel_desc`／`sel_tags`（§4.6）／`sel_grade`；`sel_can_appraise` ＝ 已解鎖、有隱藏標籤且未揭露、剩餘次數夠。關閉時清空 `newCards`。

**鑑定**（§4.6）在證物冊與線索板共用同一套規則。台詞寫在證物冊自己的 `evbook.remark`／`remark_seq`（M5c；證物冊打開時清空）。

### 4.5 `board`（01-systems §2；ui-contracts board）

**開始**：清空板面、理由、`boardState`；下一 tick 由 `caseCards`（`flowCase.cards`：`usable` 含本章且 `onBoard` 的卡，證物表順序）挑出已持有或在 `golden` 中的卡成為抽屜 `boardCards`（G-01 在 Ch.3、S-01 只有取得時），再刷新。

**板面**：三條鏈各是一個清單 `row0`～`row2`，卡一律從 pos 0 連續排放（不留空格），所以「一列＝一條鏈」、第 c 列第 i 張就在格 5c + i。

- **放卡**（`place` ＝ chain × 5 + pos，已選卡時）：卡插到該列的 pos；該列較短時接在尾端（`coll.insert` 夾住索引）。若卡原本在別的列先移出；已在同一列不動（重排請先收回）；列滿 5 張 → `MSG_CHAIN_MAX`。
- **收回**（`unplace`）：移出，同列後面的卡往前補。若補上之後相鄰的兩張沒有共同標籤（無效），缺口右邊的卡全部退回抽屜。
- **理由**（`reason` 1～3，非黃金／替代證物）：寫 `reason`，相連的連結隨之重判（實證與詭辯互換，不會變無效，§2.3）。沒選理由的卡不能連結（M4c 照設計 §2.3 修正，M3 照 ref 視為理由錯誤）：它與左右鄰的連結為 0（不畫線，鏈在那裡斷開），不算進銅牌的張數；沒有共同標籤時照樣是無效（放下時彈回）。

**連結判定**（格 s 與 s+1，裁決 C4、ref `rules.link_kind`；全部是純查詢，每 tick 依板面重算）：對左卡的每個標籤 t（`flowCard.tag0..3`）：右卡也有 t（`table.has`），且兩邊都揭露它（不是隱藏標籤、或該卡已鑑定、或警方報告揭露）→ 共享；共享且兩邊都沒有把它標為擦邊 → 堅實。沒有共享 → 3 無效；任一張沒選理由 → 0；有堅實、兩邊理由都正確、都不是替代證物 → 1 實證（有黃金線索時 4）；其他 → 2 詭辯。

**刷新**（每次變動的下一 tick；這時每個查詢都已重算）：
1. 剛放下的卡（`placeMode`）旁有無效連結 → 亞瑟 `ART_INVALID`（每章一次），0.35 秒後卡退回抽屜（`bouncing` 期間不收輸入），再重寫清單；無效連結在這 0.35 秒內以 kind 3（剪刀）顯示。
2. 收回造成的無效相鄰 → 缺口右邊退回（上述），再重寫清單。
3. 剛放下的卡的新連結：含替代證物 `ART_SUB_LINK`；詭辯 `ART_SOPH_1`～`4` 輪流；本章第一條實證 `ART_SOLID`。
4. 寫四個清單（§5.2）：`slots`、`links`、`chain_info`（鏈序 0、1、2；預估傷害 `atrium.expr` `14 * (10 + 5 * 實證 + 8 * 詭辯) / 10`，與 ref `chain_damage_breakdown` 同形，2 張以上才有）、`drawer`。

**詳情面板**：選卡（`select.emitted`）後顯示名稱、說明、標籤（§4.6）、等級、三個理由（資料的顯示順序 `reason0Key`～`reason2Key`；G-01 只有固定的 `G-01_REASON`）、已選理由、`sel_fixed`（黃金／替代）、`sel_can_appraise`。`opponent_name` ＝ 對手 `speaker`；`threshold_text` ＝ `UI_BOARD_THRESHOLD`（`atrium.textf`：`{stage}` ＝ `UI_STAGE_EARLY`／`MID`／`LATE`、`{condition}` ＝ `UI_BOARD_COND_*`，依 `chapters.phase`；Ch.1～3 都是前期）。

**鑑定**：同證物冊（§4.6），台詞寫在 `remark`。

**進入論戰**（`to_debate`，§2.7）：沒有任何 2 張以上的鏈 → `MSG_BOARD_NOCHAIN`，不進入。板上有沒選理由的卡、或還有可鑑定的卡且有剩餘次數 → 第一次按下只顯示 `WARN_BOARD_NOREASON`／`WARN_BOARD_UNAPPR`，再按一次才進入；之後任何板面變動都重新要求確認。警告以 `atrium.textf` 填 `{n}`（沒選理由的張數／可鑑定的張數）與 `{left}`（剩餘鑑定次數），值在警告的脈衝上鎖住。通過後：
1. 寫 `debBoard`／`debBoardOk`／`debBoardLink`（`docs/debate-engine.md` §2.2）：格 0～14 ＝ 板面（空格與沒選理由的卡 `-`〔不參戰，§2.7〕、ok 1、link 0；link 1 實證〔含黃金〕、2 詭辯、鏈尾 0；ok ＝ 理由正確或固定），之後是不在板上的抽屜卡，從 15 起依抽屜順序（ok 依理由，未選為 0），`-` 補到 24 格。
2. 黃金線索（§2.3，默默收進）：`evidence.golden` 有值的卡，在抽屜中且理由正確 → 加入 `golden`，否則移除（Ch.2 E02_01 → G-01）。
3. 鎖定（之後不收輸入），發 `world.stepDone`。

### 4.6 共用：揭露、鑑定、標籤文字

- **揭露**：卡沒有隱藏標籤、或在 `appraised`、或（警察章、信任度 ≥3 且 `flowCard.policeFull`）。產生器要求 `policeTags` 為空或等於 `hiddenTags`（目前只有 E03_01）。
- **鑑定**（01-systems §1.5）：未解鎖（Ch.1）或沒有選卡 → 無反應；`appraiseCost` 0 或已揭露 → `ART_APPR_NONE`；剩餘次數不足 → `ART_APPR_EMPTY`；否則加入 `appraised`、`caseNum.appr` 扣掉次數，台詞是該卡的鑑定台詞 `evidence.appraisalKey`（§1.5 第 3 步「鑑定台詞」；`flowCard.apprLine`；Ch.2 E02_01／02／07、Ch.3 E03_01／02／04，都是亞瑟），沒有時依類型 `ART_APPR_MED_DONE`／`ART_APPR_MECH_DONE`／`ART_APPR_DUAL`（M5c）。線索板寫在 `remark`，證物冊寫在 `evbook.remark`。
- **標籤文字**（`sel_tags`）：每個標籤的 `tags.nameKey` 文字，未揭露的隱藏標籤寫 `UI_TAG_HIDDEN`（「？」），以 `UI_TAG_SEP`（「・」／「, 」）隔開（線索板與證物冊）。

### 4.7 （M3 的 `stubs` 已移除：熱身、論戰、結算由 §4.8、§4.9 接手）

### 4.8 `debate_ui`（`debate`、`warmup` 步驟；01-systems §4.4、§4.7、A-13；ui-contracts debate、cutin）

**節拍**：圖是無環的（Kahn 排序含脈衝邊），所以「一個階段結束後觸發下一個階段」不能接成脈衝鏈（那會回到自己的條件）。每一 tick 由 `clock` 的變化產生一個節拍脈衝；每個階段是一個 `atrium.gate`（節拍 ＋ 只讀 `dbui` 的條件），只寫下一階段的旗標或時間（`rsAt`、`r2`、`r3`、`sel`、`instAt`、`lockAt`、`pb`／`pbAt`、`holdAt`、`finAt`，時間以 `clock.seconds` 計）。

**開始**（`world.debGo`，種類 debate／warmup：場景的開場台詞播完之後，§4.2）：鎖住 `steps.arg` → `world.debCase`（`debScript` 恆為空字串＝用 `debCase`，表見 `docs/debate-engine.md` §2.4）；`world.debOppBonus` ＝ 主論戰時 `oppHand` 張數 × `opponents.hpPerMissed`（D4；手牌 port `hand` ＝ 張數 × `handPerMissed`）；清空 `dbui`／`dbuiS`；反駁候選 `uiCands` ＝ 主論戰：`debBoard` 的卡（板上與抽屜）、熱身：`opponents.hand`（裁決 G5：事件中取得的 E03_05、E03_02 與觀察卡 OBS_CH03_01、OBS_CH03_02，依此順序；觀察卡只在這裡，不進 `held`，蒐證、線索板、證物冊與主論戰都看不到）；發 `world.debStart`；0.1 秒後開始第 1 回合。

**一回合的畫面**（`rs`）：選擇重設（行動、鏈段、卡、目標、援護、訊息）、`hpO`／`hpM` ＝ 引擎值；**把引擎的輸出鎖住**（`snap`：回合、預兆各欄、動搖、尾聲、破竹、困獸、失守、矛盾、直覺、援護、失效次數、上限、脆弱數、熱身的回合／失誤／說法），所以揭示期間引擎已經寫好的下一回合預兆不會提早出現；`uiNodeIds` ＝ `debOn`（熱身：`dwClaim`）。下一拍（`r2`）重寫三個清單：

| port | 來源（列鍵） | 欄位 | 內容 |
|---|---|---|---|
| `nodes` | `uiNodes`（節點 id → state） | `text`、`src` ＝ `table:flowNodeView[id].*` | state：4 粉碎中（`uiShat`）＞3 第二說詞＞1 亮起＞2 脆弱（不在 `debNode`）＞0 |
| `chains` | `uiChains`（卡 → 鏈） | `pos`、`link`、`sel` ＝ `map:uiChPos`／`uiChLink`／`uiChSel`；`name` ＝ `table:flowCard[id].nameKey` | 鏈的格依序；link ＝ `debBoardLink`，本回合被設陷斷開（`debSnap` ≥ 回合）6、已援護（`debAssisted`）5；sel ＝ 在選中的鏈段內 |
| `parry_cards` | `uiParry`（卡） | `name` ＝ `table:flowCard[id].nameKey` | 選了反駁時＝`uiParryAll`：主論戰＝候選中破解亮起節點（`debCard` r1～r3／rT）且已揭露的卡；熱身＝整手，不過濾（裁決 G5） |

**顯示**（都是純查詢）：`mode`、立繪（`flowDebCase.char`：該講者在劇本中最常用的立繪）、名牌與類型、壓力錶（`dbui` 的 `hpO`／`hpM` 與鎖住的上限）、`round_text`／`counter_text`／`tell_star_text`／`claim_preview`（`atrium.textf`：`UI_DEB_ROUND` `{n}`、`UI_CH1_CONTRA` `{n}`／`{r}`、`UI_WARMUP_MISS`、`UI_DEB_TELL_LIKELY`、`UI_DEB_COUNTER_PREVIEW(_RUSH)` `{base}`／`{n}`／`{dmg}`，`dmg` 照引擎的 `base + per × n`、猛攻 ×`rushN`／`rushD`；依據小銅牌 `UI_DEB_TELL_BASIS_RULE` 的 `{n}` ＝ `flowWord.code`）、預兆（台詞、小動作、清晰度、依據銅牌 `flowWord`、候選 A／B 與 ★；尾聲的玉石俱焚以猛攻圖示顯示）、狀態、直覺與援護燈、`phase`、`float_*`、`result_line`。

**可按的行動**（§4.4、A-5、A-13）：實證連鎖＝板上有卡；詭辯＝本章開放（`playerActions`）且板上有未斷開的詭辯連結，或本回合還能臨場硬接（還沒硬接過、有散卡、板上有卡）；反駁＝有亮起節點、不在失守，且有候選卡（或論破回合／尾聲可改出示鏈段）；觀察＝主論戰。熱身只有反駁。按了不可按的行動：不選取，確認列顯示原因（`MSG_DEB_NO_TARGET`、`MSG_DEB_NOSOPH`、`MSG_DEB_NOPARRY_SHISSHU`／`_NOCARD`）。`act_enabled`（四個行動依序可按與否）／`act_reason`（原因的字串鍵，在地化：同上，詭辯鈕改用短句 `UI_DEB_NOSOPH_REASON`；熱身的實證／詭辯／觀察與未開放的詭辯沒有原因）以 `atrium.ui.list` 的 `bare` 寫成值陣列（`uiActOn`／`uiActWhy`），每回合按鈕設定時（`r3`）與換語言時重寫，所以不可按的按鈕變灰並印出原因。

**選擇**（只在 phase 0；值型 port 經 `.emitted`）：`act`；`seg`：第一下＝起點，第二下＝終點（同一條鏈、中間的連結都在且沒斷開；否則重選起點）；`target`：可見的非脆弱節點（攻擊時）；`card`：反駁選擇器（清掉鏈段）；`back`：先退卡／鏈段，再退行動；`assist`：切換；`instinct`：發 `world.debInstinct`，0.1 秒後重新鎖住預兆，同時蓋 `STAMP_SEEN`。

**能否鎖定**：實證＝鏈段只有實證連結、目標可見、至少一張卡與目標共享標籤（A-2）；詭辯＝鏈段含詭辯連結、同上；反駁＝不在失守、有亮起節點，且（單張：破解亮起節點、已揭露；熱身：手牌的任一張，不破解的卡由引擎判失誤）或（鏈段：論破回合或尾聲、含破解證物、全部已揭露、論破回合要過門檻：Ch.1 E01_03 理由正確；否則強攻卡＋失效次數 − 破竹 3 的減免，或 2 張以上全實證，ref `break_threshold_met`）；觀察一律可以。單張反駁在論破回合本身就是論破時（Ch.1 E01_03、門檻 1 張時的強攻卡）以「一張卡的鏈段」送出（引擎只在鏈段上判論破）。確認列：可鎖時是 `UI_DEB_LOCK_SUMMARY_ATK`（`{action}` 行動鈕文字、`{node}` 目標、`{cards}` 鏈段「起 → 訖」）／`_PARRY`（`{node}` 亮起節點、`{card}` 出示的卡或鏈段）／`_OBSERVE`，不可鎖時是提示（`MSG_DEB_SELECT_CHAIN`／`NOSOLID`／`NOSOPH`／`NOTAG`／`SELECT_PARRY`）；預估列的候選比較（M5c，§4.4「依當前預兆列出每個候選行動下的結果」）：`preview_vs` ＝ 預兆的每個候選（`tell_a`、`tell_b`）一段 `UI_DEB_PREVIEW_VS`「若{action}：{result}」（`{action}` ＝ `UI_ACT_*`），全形空白隔開；`{result}` 照引擎的公式（`docs/debate-engine.md` §3.1）：攻擊對主張／猛攻＝`MSG_DEB_CLASH`＋「鏈傷害 ÷2／−主張傷害（猛攻 ×1.25、困獸 ×1.25、第 15 回合起 +5）」；詭辯對設陷＝`MSG_DEB_TRAP_HIT`＋「0／−25」（援護待命時 0）；其他＝鏈傷害（實證對補強 ÷2；有脆弱節點 +10）；反駁對攻擊＝`MSG_DEB_PARRY`（反擊 30 × 破竹），對防守＝`MSG_DEB_PARRY_WHIFF`。觀察、尾聲、熱身與 Ch.1（沒有主導權）不顯示。論破回合的論破傷害不列（預估列已有「可以論破」）。預估列（裁決 G4）：攻擊時 `UI_DEB_PREVIEW`（`atrium.textf`：`{dmg}` ＝ 鏈傷害，含動搖 ×1.5 與破竹；`{mult}` ＝ 推理鏈倍率 1 ＋ 0.5 × 實證 ＋ 0.8 × 詭辯，動搖、破竹、對決表修正之前；`{shaken}` ＝ 動搖時 `UI_DEB_PREVIEW_SHAKEN`，否則空白），破竹有層數時接 `UI_DEB_PREVIEW_HACHIKU`（`{pct}` ＝ 10 × 層數），可以論破時接 `UI_DEB_PREVIEW_BREAK`；反駁 `UI_DEB_PREVIEW_PARRY`。

**臨場硬接**（M5c；01-systems §4.4 詭辯「或此時臨場硬接一條新的詭辯連結」、A-2「論戰中臨場硬接的連結照同一規則判定」、A-7、§4.4 我方推理鏈「被打斷的詭辯連結……也不能臨場硬接補上」）：選了詭辯、鏈段沒有虛線（確認列 `MSG_DEB_NOSOPH`「要硬接一條嗎？」）、鏈段終點是該鏈的最後一張且鏈未滿 5 張、本回合還沒硬接過（`dbui.impR`）、有散卡（`debBoard` 15～）時 `improv_ok`。按 `improv` → `dbui.imp` 1，逐一檢查散卡與鏈段終點的連結（線索板的規則 §4.5：共享的已揭露標籤、擦邊、理由、替代證物；沒選理由或沒有共享 → 不列），可接的寫進 `parry_cards`（`picker_title` ＝ `BTN_DEB_SOPH_NEW`）。選一張（`card`）：該卡放進鏈尾的下一格（`debBoard`／`debBoardOk` 以 `removeAt`＋`insert` 改寫）、鏈尾格的 `debBoardLink` ＝ 連結種類、原散卡格寫 `-`；鏈段延伸到新卡；`impR` ＝ 本回合。只有鏈尾會長，所以被設陷斷開的連結不會被補上。引擎不用改：它在鎖定時讀 `debBoard*`（下一 tick 起已是新值），判定與 ref 相同（ref 沒有臨場硬接；同一條鏈段在 ref 以加長後的板面結算，`tests/check_debate_play.py` ch2_lose 比對傷害）。硬接的連結保留到論戰結束；重新論戰時板面還原（論戰第一次開始時把 `debBoard*` 存進 `debBoardS*`，`world.debRetrying` 時倒回來）。已知差異：A-7「抓住鏈段中最後建立的一條詭辯連結」引擎以位置取最後一條（ref 同），硬接的連結在鏈尾，順向鏈段時兩者一致。

**鎖定**：`debCmd*` 直接跟著選擇（行動、鏈段、卡、目標、援護）寫到匯流排，鎖定時已是結算好的值；發 `world.debLock`（引擎在同一 tick 收到值與脈衝，AT-043，`docs/debate-engine.md` §7.6；M4c 在鎖定脈衝上以 `filter(sample)` 鎖住的寫法已拿掉）；phase 1。

**狀態列旗標**（M5c，§4.4 狀態列）：`st_flags` ＝ 依序 `MSG_DEB_NO_REINFORCE`（引擎 `debNoReinf`：上回合陷阱落空）、`MSG_DEB_MUST_ATTACK`（`debMustAtk`：上回合陷阱被拆穿）、`MSG_DEB_IMPATIENT`（第 15 回合起，有主導權的論戰），以 `UI_TAG_SEP` 連接；回合開始時鎖住。逆・論破警告要有能逆・論破的對手（Ch.1～3 沒有），沒做。聽眾不耐沒有短的字串鍵，用 `MSG_DEB_IMPATIENT` 整句。

**揭示播放**（0.1 秒後；`dbui.pb`：1 取下一筆 → 以 `|` 拆進 `evF`／`evN` → 2 播放 → 3 等到 `pbAt`）：

| 紀錄 | 演出 | 停留 |
|---|---|---|
| `reveal`、`wReveal` | `reveal_me`／`reveal_opp`／`reveal_combo`／`reveal_seq`；`reveal_line`：我攻對手守＝Sherefox 的 `sfAction` 台詞、我守對手攻＝對手的 `action` 台詞、交鋒／僵持＝`reaction`，玉石俱焚＝`cornered`（G3，回合數輪流）；熱身＝警督的說法 | 1.4 秒 |
| `cutin` | 播放全幕者 → `cutin.big`＋`big_seq`；印章與降級的破竹 3 → `stamp`＋`stamp_seq`（`stamp_n` 層數）；英文且 `world.cutinSub`（大字譯名，預設開，設定畫面可關，§4.11）時 `subtitle` ＝ `<id>_SUB`（破竹印章 `STAMP_HACHIKU_SUB` 以 `atrium.textf` 填層數 `{n}`） | 1.6／4.0（論破）／0.6 秒 |
| `dmgOpp`、`dmgPlayer`、`heal` | `float_*` 「−n」「+n」；壓力錶跟著紀錄的「後」值 | 0.6 秒 |
| `nodeRemoved`、`nodeAdded` | 節點粉碎（state 4）／加入，清單重寫 | 有台詞時 0.6 秒 |
| 其他 | `flowEvLine`（`case|種類|欄`）有台詞的寫進 `result_line`（截斷：`MSG_DEB_PARRY`；尾聲出錯牌 `tailResult|0`：Ch.2 `SCR_CH02_S05_L047`、Ch.3 `SCR_CH03_S06_L046`〔設計確認，`tools/gen_debui.py` `TAIL_WRONG`；行首的作者註記已由在地化移除，裁決 G6〕，其他 `MSG_TAIL_WRONG`）；台詞以 `atrium.textf` 填 `{name}`（對手）與 `{n}`（反擊量、矛盾數、尾聲反撲 `debCase.tw`），鍵與 `{n}` 存在 `dbuiS.rl`／`dbui.rln` | 0.6 秒或 0 |

**熱身的觀察卡**（裁決 G5）：`wReveal` 播放時記下出示的卡；`wMistake` 播放時（`result_line` ＝ `MSG_WARMUP_WRONG`），若劇本有 `cue` ＝ `wrong:<卡>` 的列（觀察卡），記下 `dbui.ret`／`dbuiS.rc`；它的停留（0.6 秒）結束時發 `world.debAside`（`world.debAsideCue` ＝ `dbuiS.rc`）、`dbui.aside` 1：節拍停住（同對手筆記），vn 播放警督的反駁（§4.2）；`world.debBack` 時 `aside` 0，接著播下一筆紀錄。所以第 3 次失誤時順序是 `MSG_WARMUP_WRONG` → 反駁 → `MSG_WARMUP_FAIL` → 收尾台詞 F001～F004。選擇 vn 而不是對手的台詞泡泡：揭示期間泡泡被揭示帶蓋住，而且反駁比泡泡（3／4 行）長；vn 有名牌、整句與點擊前進，和熱身其他的警督台詞一致。

第一筆之後 phase 2（結算數字，`result_line` 可見）。每回合第一句有台詞的紀錄另存在 `dbuiS.lr1`／`dbui.lrn1`（回合紀錄的結果欄）。`skip`／`next`（播放中）＝快轉：其餘紀錄每拍一筆、不播大字。播完：壓力錶＝引擎值、節點與清單重寫、停 1.5 秒（或 `next`）；沒結束 → 下一回合；結束（`debOver`／`dwOver`）→ phase 3，1.2 秒（或 `next`）後：主論戰敗北（`debOutcome` ＝ `loss`）先打開對手筆記的回合紀錄（敗北回顧，下述；`dbui.rev` 1），等它關掉（`world.notesShown` 變 false → `rev` 2）才往下；熱身把 `dwTrustDelta` 寫進 `caseMod.trust`，寫 `world.debCue`（熱身：`dwTrustDelta` < 0〔失誤 3 次〕→ `postLose`，否則 `postWin`）、發 `world.debEnd`（收尾台詞由 `dialogue` 播放，之後才結束步驟，§4.2）。

**對手筆記**（M5c，01-systems §4.4 亞瑟的對手筆記；ui-contracts notes）：主論戰中按 `BTN_DEB_NOTES` 或 N（`ui#debate.notes`）→ `world.notesOpen`（`main` 顯示覆蓋層）。開著時節拍停住（`beat` 經 `!world.notesShown` 的閘），揭示與計時都不推進（§4.4「翻閱時畫面暫停」）；熱身沒有對手筆記。
- **這位對手**：`opp_name`、`opp_type`、`opp_desc`（`flowDebCase.typeDesc` ＝ `UI_TYPE_*_DESC`）；`gestures`：權重 > 0 的行動（`debCase.w0..w3`），對手第一次以該行動翻牌（`reveal` 紀錄）後記下小動作（`dbui.gl<n>`，`debCase.g0..g3`），之前是 `UI_NOTES_GESTURE_EMPTY`。
- **行為規則**：翻牌時，規則 1～4 ＝本回合的 `debTellRule`（回合開始時鎖住）是 r 且對手的行動正是規則指向的（1 補強、2 設陷、3 猛攻、4 主張）；規則 5 ＝對手前兩手相同（`dbui.oh1`／`oh2`）而這一手不同，且本案有規則 5。第一次觸發時記進 `notesRule`（跨章保留），本場次數 `dbui.rc<r>`（`UI_NOTES_RULE_COUNT`）。劇本列的回合 `debTellRule` 為 0，不記規則 1～4。
- **回合紀錄**：每回合播完時一列 `UI_NOTES_LOG_ROW`（`{n}` 回合、`{tell}` 預兆：明示＝行動名、模糊＝`UI_DEB_TELL_CANDIDATES`、`{mine}` `BTN_DEB_*`、`{theirs}` `UI_ACT_*`／尾聲 `UI_TAIL`、`{result}` 該回合第一句結算台詞），文字在寫入當下的語言組好；讀錯＝引擎的讀對次數（`debReads`）這回合沒有增加；讀錯時的評語 `ART_REVIEW_*`：尾聲 `TAIL`、反駁對防守 `PARRY_WHIFF`、詭辯對設陷 `TRAP`、攻擊對攻擊 `CLASH`、攻擊對補強 `HEAL`，其他（例：失守以外對攻擊觀察）沒有（`DISGUISE` Ch.1～3 用不到）。
- 三個清單在每回合開始、打開時、換語言時重寫；分頁 `tab` ＝ 開始時 0、`select_tab`、敗北回顧時 2；`review` ＝ `dbui.rev` ≠ 0。
- **敗北回顧**（§4.2 SCR_RESULT「敗北時，結算前先開啟對手筆記的回合紀錄，紅框標出讀錯的回合」）：上述，`review` true（UI 對讀錯的列加紅框並顯示評語）。

**音樂時機**（§4.10）：`world.bgmDeb` ＝ 熱身 `warmup`；Ch.1 布丁論戰 `pudding`（裁決 H2）；主論戰 `debate`，播放到對手的主導權第一次 ≤ 50%（`dmgOpp` 紀錄的「後」值）或第一次動搖（`statusGained|shaken`）之後 `debate2`（H1）；論破（`break|1`）之後 `break` 直到結束（H3）；大字 `CUT_REVERSE`／`CUT_BRINK` 之後 `reverse`／`brink`，`CUT_COUNTER` 回到 `break`（H3，Ch.1～3 不會觸發）。時機跟著揭示播放（`dbui.m8`／`m9`／`m10`），重新論戰時重來；論戰或熱身步驟開始（`world.stepBegin`）時就清掉上一場的 m8～m10，布丁論戰的判斷讀步驟自己的案件（`world.stepArg` 的 `flowDebCase.mode`），所以開場台詞期間已是這場論戰的時機。

**論戰結束音效**（docs/audio-requests.md §3.5）：主論戰結束（第 3 階段開始，`debOver`）時播一次：`debOutcome` win → `sound` `SFX_DEB_WIN`、loss → `SFX_DEB_LOSE`（`game.json` `audio.cues`，分類 `se`）；之後才是收尾台詞與結算。熱身（沒有結算畫面）與 Ch.1 的「未達成」不播（設計沒有指定未達成的音效）。

### 4.9 `result`（`result` 步驟；01-systems §4.2 SCR_RESULT、§3.1～3.3、§8.8、A-14；ui-contracts result）

引擎的輸出在論戰結束後保留，結算圖直接讀。

- `win`：`debOutcome` win 1／unachieved 2／其他 0；`opp_line`：勝利或未達成時，論戰場景最後一回合對手的第一句無標記台詞（`flowDebCase.winLine`：Ch.1 L028、Ch.2 L046、Ch.3 L045），敗北空白；勝利時若這句已在論戰後的 vn 播過（`script.cue` = `postWin`，`flowDebCase.winPlayed`：Ch.1 L028）也空白，不重播。
- `stats`（`resStats`，依序）：回合數、讀對預兆（M5c：`UI_RES_READS` 代入 `{hit}` ＝ 引擎的 `debReads`、`{total}` ＝ 回合數，整句當標籤、值空白）、截斷次數、最大單次傷害（`dbui.maxd`）、最長連鎖（`dbui.maxc`）、論破次數（`dbui.brks`：播放到的 `break|1` 紀錄）、援護使用、狐耳直覺使用、剩餘主導權（沒有主導權的論戰不列傷害、援護與主導權）。標籤在寫入時在地化（`resStats` 的鍵是文字）。讀對＝那一回合玩家的行動是對手實際行動的有利應對（A-15 破竹的定義：對攻擊截斷、失守中對攻擊觀察、對補強觀察〔Ch.4 起詭辯也算，裁決 B20〕、對設陷實證或觀察、醜聞動搖或論破成立；尾聲回合＝答對），由引擎計算（`docs/debate-engine.md` §3.2 `rd`）。
- 信任度（§3.1）：永久值 `perm` ＝ 3 ＋ `progress.trustAdj`；變動 ＝ `chapters.trustDebate` 時勝 +1／敗 −1，加 `trustNotoriety` 且惡名 ≥3 時 −1（設計是下一案開始時套用，數值相同）；`trust_from`／`to` 只在 `chapters.trustShown`（Ch.3）顯示。
- `comment`：勝利 惡名 0 `ART_RES_CLEAN`、1～2 `MID`、≥3 `NOTORIOUS`；敗北（含未達成）`LOSE`、惡名 ≥3 `LOSE_NOTO`。
- `costs`（敗北）：信任度下降時 `UI_RES_COST_TRUST`，再加本案的扣押（10-cases：Ch.2 E02_01、Ch.3 E03_04，`flowDebCase.seize`；`UI_RES_COST_SEIZE` 以 `atrium.textf` 填卡名 `{name}`）。清單寫的是已在地化的文字（寫入當下的語言；清單本來就只在結算開始時寫一次）。`can_retry` ＝ 敗北。
- **繼續**：寫 `progress.trustAdj`、`world.caseOutcome`（§3.3：敗北 `lose`、勝利且惡名 ≥3 `notorious`、否則 `win`）；勝利時加入本章 `obtain = afterDebate` 的卡（F3：E02_08 進私人收藏 `held`）；Ch.2 敗北移除 G-01（10-cases：Ch.3 改由 S-01 取代）；`world.resultBranch`（win／lose）後發 `world.resultLines`，`dialogue` 播放結算場景的那一支，播完結束步驟。
- **重新論戰**（A-14）：發 `world.debRetry`。所有後果都在「繼續」時才套用，所以重來時沒有東西要還原；板面（`debBoard*`）不變，引擎由 `debStart` 重設。

### 4.10 `music`（背景音樂；裁決 H1～H3、設計的逐場景 BGM 表、`docs/audio-requests.md`、XTAtrium 03 §3.9）

- **時機** `world.bgmMoment` ＝ 依步驟種類：沒有步驟 `title`、`paper`／`vn` `daily`、`investigate`、`board`、`result`；`end` 步驟在結尾卡顯示中（`world.endCard`）`end`，卡關掉之後 `title`；`debate`／`warmup` 步驟＝`debate_ui` 的 `world.bgmDeb`（§4.8）。
- **時機的曲子** `flowBgm`（`tools/gen_debui.py` `BGM`）：title BGM01、daily BGM02、investigate BGM05、board BGM06、debate BGM07、debate2 BGM08、pudding BGM12、warmup BGM07、break BGM09、reverse／brink BGM10、result BGM11、end 靜音（空字串；設計表 Ch.4 預告報紙列的備註「UI_TO_BE_CONTINUED 時淡出」）。`flowBgm.play` ＝ 這個 id 有音檔（`tools/gen_flows.py` `MUSIC`）或是靜音；`fade`／`secs` ＝ end `out`（2 秒），其餘 `cross`（1.5 秒）。
- **場景 cue**（`data/bgmCues.json`，`tools/build_data.py` 由設計表產生，`docs/data-schema.md` §14）：每一個可顯示的劇本行一列，記它當下生效的 cue（場景中位置在它之前、最近的一個 cue；分支行上的 cue 只在該分支生效）與解析後的曲子、淡化。生效條件（`cueOk`）：找得到列，而且
  - `paper` 步驟：查該報紙的導言 `papers.bodyKey`（`world.stepArg` 的那一份；Ch.4 預告報紙也是）；
  - 其他步驟：查 `world.vnLine`，且該列的 `scene` ＝ 目前步驟的場景（`CH0{章}_{steps.scene}`；上一步驟殘留的行因此不算），且步驟是 `vn`、`result`（結算畫面之後的場景台詞；結算畫面本身沒有台詞，用時機 result）或 `debate`／`warmup` 而論戰畫面尚未接手（`world.debGo` 之前，toggle `debOn`，每次步驟開始清掉）。論戰與熱身場景的表列只有開場台詞（`pre`），所以收尾台詞、熱身的反駁與 F001～F004 都回到論戰時機（設計表規則 4：cue 只定開場的曲子，之後由 H1～H3 接手；Ch.3 熱身全程 BGM07）。
  - v2 示範關卡 D01（M4a）：場景鍵是 `D01_{steps.scene}`（`tools/gen_flows.py` `scene_key`，章 101）；沒有劇本行的 D01 步驟查固定的列（`D01_FIXED_CUES`）：`d1warmup` 查 `SCR_D01_S04_L001`（熱身全程 BGM07，含失敗）、`d1investigate` 查假 ID `SCR_D01_S05_START`、`d1carry` 查 `SCR_D01_S06_L001`，找到就生效（不比對場景）。`d1debate`（4.3）：S07 L001～L003 在 vn 播時照 cue（L001 靜音）；`world.debGo` 之後時機＝`world.bgmD1`（§4.12）；論戰結束（`world.debEnd`）後 `debOn` 關掉，收尾台詞照 cue（L012 BGM09、L015 靜音、L016 起靜音）；論戰開始後 `world.vnLine` 仍是 L003 時（`pre` 的行）不算。
  - 沒有台詞的畫面（蒐證、線索板、論戰畫面、結算畫面、標題、結尾卡）用時機的曲子（規則 5）；回到有台詞的場景時，顯示中那一行的列就是「該場景最近的 cue」，所以 cue 自動重新生效。蒐證場景的 cue 永遠不會生效，`tools/gen_flows.py` 在產生時檢查它等於 investigate 的曲子（BGM05）。
- **要播的曲子** `world.bgm` ＝ `cueOk` 時 cue 的曲子，否則時機的曲子；淡化同理（cue 的 `fade`／`secs`，否則時機的）。
- **播放**：`world.bgm` 改變（`filter` deadband）→ 1 ms 計時器（下一 tick 的第 4 步，選擇鏈與其他圖的寫入都已結算；一個 tick 內改變多次只觸發一次；`autostart` 讓開機時播出標題曲）→ cue 生效或 `flowBgm.play` 為 1 時取樣當下的淡化與 id → 第二個 deadband 只在 id 與上次不同時送出（同一首不重啟，規則 2；沒有音檔的 id（BGM10）維持目前的曲子；從 BGM10 回到原曲也不重啟）→ 鎖住這次的淡化，經 `merge` 結算後分流：
  - 靜音（空字串）：`atrium.music.stop`，`fadeOut` ＝ 淡化秒數（cross 1.5、cut 0.2、out 2.0）；
  - `cut`：`atrium.music.stop`（`fadeOut` 0.2）並啟動 0.2 秒計時器，到時 `atrium.music.play`（`fadeIn` 0：新曲以全音量開始；框架在 `fadeIn` 0 時直接釋放已淡出的前任）。計時器在第二次 cut 時重來；期間若改成靜音或交叉淡化的曲子，到時不播（條件在觸發時才讀）；
  - 其他（`cross`）：`atrium.music.play`（`fadeIn` 1.5：新曲淡入、舊曲同時以同樣秒數淡出）。
- 淡化秒數：`tools/gen_flows.py` `FADE_SECONDS`（設計表 README：cross 1.5 秒交叉淡化、cut 0.2 秒淡出後新曲全音量、out 2.0 秒淡出到靜音）；時機之間的切換也用 cross（原本 1 秒，2026-11-07 改成設計的 1.5 秒）。
- 宣告：`game.json` 的 `audio`（`tools/gen_flows.py` `audio_decl` 產生）：`music.<BGM id>` ＝ `audio/bgm/<id>.mp3`、`loop` true、`loopStart`／`loopEnd`（44.1 kHz 樣本數，跳過結尾靜音，`audio/README.md`）、分類 `bgm`；`channels` ＝ `["bgm"]`；`cues` 見 §4.8 的論戰結束音效。只宣告已交付的檔案（缺檔載入就失敗，產生器也會先檢查）。
- 觀測（給 `tests/check_music.py`）：`bgmPlays`／`bgmStops`（`counter`，每次 play／stop 指令 +1）、`bgmFadeA`／`bgmSecsA`（上一次換曲的淡化）、`cueOk`／`cueBgm`／`momBgm`，與 `bgmNow`（`atrium.music.playing` 的 `cue`：通道的目標曲，停止後為空字串）。音樂指令不進 `--trace` 的效果紀錄，所以檢查讀這些值。
- 換曲只改表：時機改 `flowBgm`（`tools/gen_debui.py` `BGM`），場景改設計表（`--import-staging`）；新曲加進 `MUSIC`，之後重跑 `tools/build_data.py`（設計表中未交付的曲子改用 fallback，交付後自動改用原曲）。

### 4.11 `settings`（設定覆蓋層的內容；ui-contracts settings；XTAtrium 09）

- `current` ＝ `atrium.textf`（`UI_SET_RES_CURRENT`，`{w}` ＝ `display.width`、`{h}` ＝ `display.height`）；值邊，`display.*` 或語言改變時跟著變。headless 為「目前：0 × 0」。
- `mode_sel` ＝ `display.mode`（`windowed` 0、`borderless` 1、`fullscreen` 2）。`pick_mode.emitted` → `atrium.display.set`（`mode` ＝ 所選，寬高 ＝ 目前選的解析度，自動為 0 × 0）。
- 解析度：選項 0 ＝ 自動，1～5 ＝ 1280×720、1600×900、1920×1080、2560×1440、3840×2160；只列不超過 `display.nativeWidth/Height` 的（兩邊都遞增，所以列出的一定是前綴，第 i 項就是第 i 個預設值）。`pick_res.emitted` → `atrium.display.set`（寬高查表，自動 0 × 0）並記下選項（`filter(sample)`，初始 0 ＝ 自動，同 `game.json` 的 `display.resolution`）。`res_options` 在開始時、選了解析度、`display.changed`、語言改變時重寫（一個 1 ms 計時器之後，讓文字與選項先結算）：清空 `setRes` → 加 `UI_SET_RES_AUTO` 的文字 → 合乎原生解析度的預設值（不分語言的數字）→ `setResOn` 只放選中那一項 → `atrium.ui.list`。headless 只有「自動」。
- 大字譯名：`toggle`（初始開）；`ui#settings.toggle_sub` 翻轉，寫 `ui#settings.sub_on` 與 `world.cutinSub`。
- 限制：選中的解析度只是「上次選的」：用 `play --width/--height` 以固定解析度啟動時，畫面上仍標「自動」（沒有讀回目前解析度設定的訊號）。

### 4.12 `d01_debate_ui`（v2 示範關卡 D01 的論戰畫面；v2 demo M2；ui-contracts d1debate；`docs/debate-engine-v2.md` §2）

由 `tools/gen_debui_v2.py` 產生（`tools/gen_flows.py` 匯入）；引擎 `d01_debate_engine` 由 `tools/gen_debate_v2.py` 產生，兩者在 `flows` 中排在 `debate_warmup` 之後、`result` 之前（UI 在引擎之前：指令與脈衝引擎同 tick 收到）。輔助表 `d1uiClaim`、`d1uiCard`、`d1uiEv`、`d1uiLine`（`data/flow/`：說法的短標、台詞、爭點鍵、證物名鍵；牌的台詞鍵；`CUT_D01_<說法>_<卡>` 與 `LINK_D01_<a>_<b>` 有字串的才列）。UI 狀態在 map `u1`（數字）、`u1S`（字串）；各段工作掛在每 tick 的節拍上、由 `u1` 的旗標或時刻選出（同 §4.8）。

- **開始**（M3）：`d1debate` 步驟開始（§4.13：攜帶畫面之後，或標題的開發入口直接進入這一列）→ 本圖清空狀態；`world.d1Dev`（開發入口）時寫入路線 A 的攜帶、鑑定、筆記（ref `routes.py`）、`d1Warmup` ＝ `pass_clean`、清掉私下的看法；否則用攜帶步驟寫好的集合與章的 `d1Warmup`。0.1 秒後送 `d1Start`（引擎要在前一 tick 或更早看到攜帶集合）。同時取全域 `atrium.rng` 的下一個值 u，寫論戰種子 `world.d1Seed` ＝ floor(u × 2²⁴)（`docs/debate-engine-v2.md` §3.4：引擎在 `d1Start` 以它重設亂數流；重播可重現，同一次執行的兩場論戰不同）。
- **一回合**：引擎輸出在顯示回合時鎖存（`L_*`），選擇在 `act`（1 議論、2 截斷、3 拆台、4 打迷糊仗、5 終局截斷、6 承受／放棄、7 §7.5 反駁）、`ev`、`claim`、`target`、`armed`。可選與否全由 UI 判斷（引擎不驗證，debate-engine-v2 §4）：議論只能用不在鏈上的說法（抓住他的話只在議論）；截斷、拆台、終局截斷、§7.5 只能用證物的說法；拆台要他鏈上有節並點選一節；援護每場一次且只在一般回合；終局只有截斷／承受，§7.5 只有反駁／放棄。說法選擇器＝`d1ClaimList`（依證物分組，抓住他的話在最前），正論／詭辯、紅色裂紋、已在鏈上、心理牌、私事由 `d1ClaimSoph`／`d1ClaimCrack`／`d1ClaimStand` 與 `d1uiClaim` 標出。鎖定時 `d1CmdKind`／`d1CmdClaim`／`d1CmdTarget`／`d1CmdGuard` 已在匯流排上，再送 `d1Lock`；同時在公開紀錄（`u1Rec*`）加一列（說法、用法、當時顯示的詭辯與紅色裂紋）。
- **播放**：鎖定 0.1 秒後逐筆讀 `d1Events`（`|` 拆成 `u1F`／`u1N`），每筆決定說話者與台詞（Sherefox 的說法台詞／承接台詞／打迷糊仗台詞；他的立論／強辯／改口／駁倒台詞、說法接上時的反應〔`REACT_D01_<說法>`，否則詭辯或爭點的共用反應〕、被打下的台詞〔`CUT_D01_*`、事實被詭辯打下 `REACT_D01_FACT_SOPH_1/2`、謊言被詭辯打下 `REACT_D01_LIE_SOPH`，資料沒有 `_DOWN`／`_PUSH`／`_RETRACT` 的牌退回共用反應或立論台詞〕、擋下與落空的反應；亞瑟的援護…）、系統台詞（`SYS_D01_*` 等樣板，以 `atrium.textf` 填 `{name}`、`{hp}`、`{dmg}`、`{formula}`…）、兩邊可信度與浮動數字、大字或印章（`ui#cutin`，同 v1 的 id：論破、逆論破、破竹、失守、困獸、破防觸發的動搖；印章截、落空、交鋒、援護、中計、破竹、斷），再停留：有文字的一步（台詞、系統台詞、旁白）停在畫面上直到玩家按下一步（點畫面或 Space，`ui#d1debate.skip`；`u1.wt`），沒有計時；沒有文字的一步（只有數字 0.5 秒、只有大字 1.6 秒、什麼都沒有 0）照舊依時間自己往下，點一下也提前往下。大字與印章照樣在該步播放，不延長也不收掉文字；大字播放中按下一步就到下一筆。對白框的 ▶（port `st_wait`）只在等玩家時顯示（播放或戲段播放器的一列）。（試玩回報：論戰後的台詞會自己跑掉；原本系統台詞 1.8、台詞 2.4、大字 1.6、論破 4 秒後自己往下。）播完 0.6 秒後顯示下一回合，論戰結束則顯示結果框（評級 `UI_V2_GRADE_<n>`、回合數），「回到標題」送 `world.d1Back`，`main` 切回標題。
- **不顯示的數值**（隱藏數值裁決）：心理量表只給三段（平常＜門檻−15≦浮動＜門檻≦失常，`FLOAT_BAND`）與塞德里克的表情（罪惡感越線＞怒氣越線＞困獸＞任一量表浮動或破防＞平常）；不顯示門檻、量表數值、真相度、名聲總和。
- **與 v1 共用 `ui#cutin`**：兩張圖都寫同一組 port；本圖的序號從 100001 起（初值仍是 0），不會與 v1 論戰寫過的序號相同而漏播。
- **M3 追加**：私下的看法是說法選擇器的預設（§4.13）；`SYS_D01_ATTACH` 的 `{formula}` 帶倍率名稱（`UI_V2_F_COMBO`、`_FOLLOW`、`_RESTATE`、`_HACHIKU`、`_GUARD`，沒套用的倍率不列）；印章改為文字印 `UI_V2_STAMP_*`（`cutin.stamp` ＝ `V2_TR`／`V2_BL`、`cutin.stamp_text`；截斷成功「截」、拆台成功「拆」、落空、交鋒、中計、援護在各自的角，破竹層數下降「斷」；破竹上升不蓋印，第 3 層仍是大字）；論破提示：他破防且再接一節就達鏈長時，鏈已涵蓋 2 個爭點 → `UI_V2_RONPA_READY`，只涵蓋 1 個而本回合有可接上的另一爭點的說法 → `UI_V2_RONPA_READY_ISSUE`，否則不亮（裁決 d）。模糊的預兆不顯示小動作（裁決 a）。
- **E1 追加**（企劃 898b522，00_core_rules §15〔M2〕）：預兆的論點框標題 `tell_head`：模糊而且有牌（`d1TellCard` 非空，即「他若開口，會說」的牌）→ `UI_V2_TELL_IF_SPEAKS`，其餘（明示、終局以外）→ `UI_V2_TELL_HEAD`；模糊而沒有牌（無牌可立論）時論點框不顯示（同明示不開口）。
- **E3 追加**（M2 審查 R2～R7、企劃 e20fd81 裁定 7）：系統台詞的條件與數字一律取自這一回合的事件紀錄（`d1Events`，依順序；另把下一筆拆進 `u1G`／`u1GN` 當一筆前瞻）與玩家自己的指令（`act`、鎖定時記下的那句說法是否詭辯 `u1.soph`），不再讀預兆的 `d1TellAction`（那是 AI 的決定，劇本回合 `d1OppAct` 會蓋掉它）。逐項：截斷落空時，下一筆是他的 `oDmg`（他反駁）→ `SYS_D01_BOTH_REBUT`、是 `oHeal`／`healVoid`（周旋）→ `CUT_EMPTY`、是他的 `oAttach` → `MISS_WRONG`（上一回合周旋造成的「不能截斷」那次不播：§12.0 沒有對應的句子）；拆台落空（下一筆是 `dismantle`）：那一節是事實且說法是正論 → `SYS_D01_TOPPLE_MISS_FACT`、不是事實 → `_MISS_WRONG`，`{dmg}`／`{hp}` 取自 `pDmg`；`SYS_D01_FOOLED` 改在 `stall` 紀錄、只在對反駁且不是連續的那次；每次打迷糊仗在 `stall` 紀錄播他的 `REACT_D01_FOGGED`；他的最後一張牌命中：論戰結束（`world.d1Outcome` 非空）→ `LASTCARD_NOHEAL`，繼續 → `LASTCARD_HIT`（`{pct}`、`{hp_o}` 取自緊接的 `lastCard` 紀錄；困獸作廢回復的那次不播），被拿掉的有裂痕節點在最後一筆 `lastCardRemoved` 播 `LASTCARD_REMOVE`（`{n}` ＝ 筆數）；`SCR_D01_S07_L005`（論破）、`L006`（歸零）只在論戰真的進入殘局時播；`second_zero` 結束 → `SYS_D01_ZERO_WIN`；雙方都接上 → 他的 `pDmg` 播 `SYS_D01_CLASH`（`{dmg_p}`、`{hp_o}` 取自前面的 `pAttach`、`oDmg`）；截斷紀錄：抓漏洞 → `KEY_BREAK`、打掉要害但沒論破 → `KEY_NORMAL`、打掉事實 → `DENY_FACT`；截斷強辯 `CUT_PUSH` 以傷害判斷。小印「斷」改為玩家連擊歸零（被拆穿、被駁倒、他的最後一張牌命中，且回合開始時連擊 > 0），破竹掉層不再蓋印。每回合開始重設選的證物（R4）；換證物時清掉前一個證物的說法（再套用私下的看法）。破竹與公開紀錄的回合改用字串鍵 `UI_STATE_HACHIKU`、`UI_DEB_ROUND`（R7，port `hachiku_text`、`record.n`）。測試：`tests/check_d1_play.py`（路線 A～D 逐回合）與 `tests/check_d1_lines.py`（劇本 S1～S3）以 ref 的事件推出每回合該播的句子與數字。
- **E4 追加**（企劃 3689f6d）：拆台落空：詭辯打在另一爭點的事實上也是 `SYS_D01_TOPPLE_MISS_WRONG`（−5，規則見 debate-engine-v2 §4 E4；截斷的同類照舊 `MISS_WRONG`）；上一回合截斷打到周旋後被封住的截斷 → `SYS_D01_CUT_SEALED`（不帶數字，取代原本的不播）；拆台時他反駁 → 他的 `oDmg` 落空紀錄播 `SYS_D01_OPP_REBUT_MISS`（`{hp}`；拆台本身的結果先播；截斷時仍是 `BOTH_REBUT`）；他的最後一張牌打中而困獸使回復作廢 → `LASTCARD_NOHEAL`，接著在 `healVoid` 紀錄播 `SYS_D01_LASTCARD_CORNERED`（只在殘局回合；一般回合周旋的回復作廢不播）；詭辯拆台打掉事實 → `dismantle` 紀錄播 `SYS_D01_DENY_FACT`；`SYS_D01_HACHIKU_KEEP`：回合的最後一筆紀錄之後多一步「尾巴」（清空拆欄、`u1.tail`），條件＝一般回合、論戰沒有結束、回合開始時破竹 ≥ 1 且結算後層數不變。測試：`tests/check_d1_lines.py` S4、S5。
- **4.3 追加**（論戰的劇情；選行規則以 ref `ref/src/sherefox_ref/v2/lines.py` 為準，測試 `ref/tests/test_v2_lines.py`）：
  - **S07 的前後**：`d1debate` 步驟開始時 `dialogue` 先在 vn 播 S07 L001～L003（`script.cue` `pre`，§4.2），`world.debGo` 之後 `main` 換到 d1debate、本圖重設並送 `d1Start`；開發入口同一條路（音樂也一樣）。論戰開始時先播一步系統台詞 L004（`u1.intro`，回合 1 顯示前）。播放完畢且論戰結束 → `world.d1Cue`（`postWin`／`postLose`）與 `world.debEnd`：vn 播勝利 L012～L015、敗北 L017～L019，播完 `dialogue` 送 `world.debBack`，回到 d1debate 的暫時結果框（之後由結算畫面接手）；步驟不結束，引擎的結果留在 `d1State` 與輸出訊號。
  - **一筆紀錄多步**：每筆紀錄＝前置步（`pre`）＋主步（原本的台詞、系統台詞、大字、數字）＋後置步（`post`）；`EXTRAS` 表列出每一步的條件（只讀紀錄欄位、鎖定時的說法、回合開始時鎖存的值、回合之間才改的旗標），`u1.sub` 是目前第幾步，`preN`／`postN` 算出步數。每一步同時寫說話者、台詞與系統台詞（沒有的寫空字串），`line_seq` 每步 +1；台詞以 `atrium.textf` 填 `{item}`／`{place}`（`d1uiRefute`）。
  - **加入的句子**（ref `round_steps`）：說法本回合帶紅色裂紋 → 先 `BEAT_D01_REDCRACK_1`；用 09A → 先 `BEAT_D01_09A_1`，接上時艾琳 `REACT_D01_09A_3`（前）、海德太太 `REACT_D01_09A_2`（後）；殘局打出最後一張牌（垂死反撲以外）→ 回合第一步 S07 L011，命中時在他的扣血之前播他那張牌的台詞，P05 再加 `BEAT_D01_LASTCARD_4`＋警督 `_2`（c ≥ 1）或警督 `_3`（c ＝ 0），之後 `_5`（Sherefox）與 `_6`（亞瑟，論戰繼續時）；06B 且帶了 E07 → `SOPH_06B_1`，06C → `SOPH_06C_1`，其他因鑑定而成詭辯的說法 → `SOPH_03C_1`；第一次用通靈板 → `P1A_1`（演出，無名牌）與接上後的 `P1A_2`；02C 接上 → 海德太太 `02C_1`；07A 接上或截斷成功 → 瑪莎 `07A_1`、布里格斯 `07A_2`；被駁倒（經撿走的證物）→ `REFUTED_3`／`_4`（06B／04C 經 E07 時先 `_1`／`_2`）；失守開始 → `STATE_D01_SHF_BREACHED`、`STATE_D01_ART_BREACHED`；本場第一次互相接上 → CLASH 之前 `BEAT_D01_CLASH_1`／`_2`；垂死反撲進入殘局 → S07 L009；他放棄（罪惡感，`surrender`）→ L007、L008 之後 `SYS_D01_WIN`（不再用 `UI_V2_GIVE_UP`）；回合上限敗北 → `UI_V2_TIME_UP` 之後 L016。
  - **S07 與 §12.0 重疊時的選擇**：L005（論破）與 `KEY_BREAK` 都播（C4）；L007 取代同字的 `BEAT_D01_GIVEUP_1`；L010 取代垂死反撲時亞瑟的提示（它就是那張牌的預兆台詞）；L016 在論戰畫面播（`LASTSTAND_FAIL` 之後），所以敗北後的 vn 從 L017 開始；L011 在殘局回合開頭播（§12.3 R5 沒寫出來）。
  - **預兆的台詞**（port `hint_who`、`hint`；預兆面板右側、心理量表下方的小框，選擇中才顯示，不蓋住論點框）：4.3 的選法已由 E5 取代（下述）。
  - **修正**：他立論／強辯的台詞改依他這回合真正的行動（測試掛鉤 `d1OppAct` 有值時用它，否則 AI 的決定）；他對接上的反應的「詭辯」改看鎖定時的說法（`d1ClaimSoph` 播放時已是下一回合的）。
  - **4.4**：論戰結束後的暫時結果框拿掉了（S07 收尾台詞之後步驟結束，§4.15）。可信度的數字（兩邊的可信度 port、浮動數字、系統台詞的 `{hp}`／`{dmg}` 等）一律四捨五入到兩位小數、不小於 0（章節 §12 表格的寫法：103.49、82.8、43.31）。論破或進入殘局的紀錄（`ronpa`、`endgame`）把他的可信度設為引擎結算後的 `world.d1OppHp`（1 並鎖定，論戰結束時 0）：之前停在論證紀錄的原始值（例：路線 B 第 5 回合顯示 117.178）。
  - **音樂**（staging README）：本圖寫 `world.bgmD1`：開始 `d1open`（BGM07，cut，即 L004 的 cue）→ 他第一次 ≤ 50% 或破防 `debate2`（BGM08）→ 論破或進入殘局 `break`（BGM09）→ 逆論破 `reverse`（BGM10，無音檔則照舊；§7.5 成功回到 BGM09）；L007 那一步與敗北的結束紀錄起 `hush`（靜音，out）。之後的 vn 由 S07 的 cue 接手（§4.10）。
- **E5 追加**（企劃 6a94528 的提示規則、93d037b 的路線；選行以 ref `lines.py` `tell_lines`／`round_steps` 為準，測試 `ref/tests/test_v2_lines.py`）：
  - **預兆的台詞**（最多兩句，依序 port `hint_who`／`hint` 與新增的 `hint2_who`／`hint2`，兩個氣泡上下排）：明示預兆（殘局以外）先播他的預兆台詞 `TELL_D01_<行動>_n`（同一行動的幾句輪流，本場計數 `u1` `tc<代碼>`；模糊預兆不播：隱藏數值裁決）；接著至多一句亞瑟的提示，依序取第一個條件成立且次數沒用完的（用完往下遞補）：① `HINT_LAST` 殘局（最後一張牌、垂死反撲，每次）② `HINT_SLIP` 半句（每次）③ `HINT_KEY` 論點框是要害（每場一次）④ `HINT_NOCUT` 論點框是謊言而本回合說法選擇器裡顯示為正論的說法沒有一個在它的可破解清單（`d1uiBreak`；詭辯不算；每場一次）⑤ `HINT_FACT` 論點框是有利的事實（不利的事實是半句，不算；每場一次）⑥ 明示時的行動提示（每種一場一次）。③～⑤看論點框的牌（`d1uiCard` `key`／`lie`／`fav`），明示模糊都算。殘局：P05 先 `BEAT_D01_LASTCARD_1` 再 `HINT_LAST`；垂死反撲先 `HINT_LAST` 再塞德里克的 S07 L010（§12.1 R9、§12.3 R5）。§7.5 沒有。
  - **狀態與系統台詞**：破竹升層 `STATE_D01_SHF_HACHIKU_n`（原有），本場第一次升層後加一步亞瑟 `STATE_D01_ART_HACHIKU`（`hachiku` 紀錄的後置步）；他本場第一次破防：`broken` 紀錄的主步播 Sherefox `STATE_D01_SHF_SHAKEN`（與動搖大字同步）；他進入困獸（`crossed` P）：後置步亞瑟 `STATE_D01_ART_CORNERED`；詭辯的節接上（不含心理牌）：`pAttach` 的最後一個後置步 `SYS_D01_CRACK`。一場一次的旗標用「下一筆才生效」（`hkP`→`hkA`、`shkP`→`shk`，同交鋒串場）。
  - **回合尾巴**（最後一筆紀錄之後，`TAILS` 依序，各自條件成立才播，`u1.tail` 記到第幾個）：`SYS_D01_HACHIKU_KEEP`（E4）、本場第一次用心理牌 `SYS_D01_PSYCH_NOTE`、說出帶私事的說法 `SYS_D01_PRIVATE`（每個說法一次，`u1Pv`；`{person}` ＝ `d1uiClaim.person`，ref `private_favour` 的人）、援護已佈置而本回合沒觸發（沒有 `guardSaved` 紀錄）且論戰沒結束 `SYS_D01_COVER_WASTED`。章節只寫出 B R1（心理牌註記接在 CLASH 之後）與 C R6（私事接在 CLASH 之後），與尾巴一致；四者之間的先後章節沒有寫，照「新句排在原有的之後」。
  - 測試：`tests/check_d1_play.py`（路線 A～D 的每一步與預兆台詞對 ref；手抄樣本加 A1、A4、B1、C6 與殘局的兩句預兆）、`tests/check_d1_lines.py`（各劇本也逐步對 ref；S6 私事與援護沒用上；`E5_REACHED` 列出輪流、遞補、半句、P05、裂紋、心理牌、困獸各在哪個劇本回合）。
- **E6 追加**（M5 審查 V1、V2、V4、5.2 的發現）：
  - **開場的第一個可見 tick**（V1）：`world.debGo` 時畫面就顯示，但引擎的第 1 回合要到開場一步（S07 L004）播完才鎖存。從步驟開始（`world.stepBegin`）與 `debGo` 起，到第 1 回合顯示為止，每個 port 都是新論戰的初始狀態：鎖存值 `L_<x>` 在這段期間是章的常數（ref `model.initial_state`：回合 1／`max_rounds`、雙方滿可信度、心理量表起始值與門檻 → 平常、表情 0、連擊與破竹 0、`choose`），之後才是引擎的鎖存值 `Lr_<x>`（同一個脈衝上切換，所以那個脈衝當下要讀的用 `Lr_<x>`）；兩條鏈、公開紀錄、證物與說法清單寫成空清單（從永遠空的 `u1None`，期間內的換語言也一樣）；`phase` 1（忙碌，開場一步接著播）、`hpM`／`hpO` 滿值；論點框（`tell_on`）、預兆台詞、播放的台詞與系統台詞、浮動數字都是空的，各自等到第 1 回合、第一個播放步、第一個浮動數字才寫（`fresh` 狀態節點）；論破進度與拆台按鈕不讀上一場的鏈。測試：`tests/check_d1_play.py` 的 `check_first_tick`（每條路線的第一場、`d1_twiceA`／`D` 打完一場後從開發入口再玩一場）與 `tests/check_d1_full.py`（章的第一場、路線 D 敗北後重玩到論戰）。
  - **音樂旗標**（V2）：`u1`（含 `m8`／`m9`／`m10`／`hush`）與各集合在步驟開始時也清空（原本只在 `debGo`）：同一局的第二場論戰不再先閃一下 BGM09。`tests/check_music.py` 的 `d1_twiceA`／`d1_twiceD`。
  - **短標**（V4，企劃 db14007）：兩條鏈的節與公開紀錄用 `d1uiClaim.short`（`CLM_D01_<id>_SHORT`）、`d1uiCard.short`（`CARD_D01_<牌>_SHORT`）；說法選擇器、確認列與系統台詞的 `{claim}`／`{node}` 仍用全名。抓住他的話的節與紀錄顯示 `UI_V2_SEIZE`（「抓住他的話」／Seize His Words），不是被抓的 U 牌的標籤（設計假設是 U 牌的 `_SHORT`；待企劃決定，沒有自己加 ID）。E7 由下方取代。
- **E7 追加**（企劃 4ac5faf 的裁定與字串稽核；選行以 ref `lines.py` 為準，測試 `ref/tests/test_v2_lines.py`；字串覆蓋表 `docs/d01-string-coverage.md`）：
  - **抓住他的話的節**：鏈上與公開紀錄顯示被抓那張 U 牌的短標（`d1uiClaim` 的 catch 列 `short` ＝ `CARD_D01_<U>_SHORT`，中英文同一個 ID）；`UI_V2_SEIZE` 只留在說法選擇器的那一列（`label`）。
  - **論破的條件**：鏈長論破（引擎紀錄 `ronpa|chain`）在 `STATE_D01_SHF_BREAK` 之前先播 `SYS_D01_CHAIN_READY`（`{n}` ＝ 我方鏈長 `d1PChain`、`{issues}` ＝ 鏈涵蓋的爭點全名，依鏈上第一次出現的順序，以 `UI_TAG_SEP` 連接）；抓漏洞的論破（`ronpa|keystone`）照舊只播 `KEY_BREAK`。逆論破在 `SYS_D01_REVERSE` 之前先播 `SYS_D01_REV_READY`（他的鏈 `d1OChain`）。
  - **鏈夠長而他沒有破防**：我方接上一節，回合結算後鏈長 ≥ 論破門檻，而他在結算時不處於破防（`world.d1BrokenUntil` < 本回合）→ `pAttach` 紀錄的最後一個後置步播 `SYS_D01_CHAIN_NOBREAK`（`{n}` 鏈長），每場一次（`u1` `nbP`→`nb`）。
  - **自相矛盾**（章 §7 互斥表）：紅色裂紋的代價紀錄（`pDmg` `contradiction`）之前先播他的 `EXCL_D01_<a>_<b>_CATCH`、再播 Sherefox 的 `_SELL`（a、b 依 ID 排序），之後才是 `SYS_D01_REDCRACK`；被矛盾的那句取公開紀錄裡最早的一列（`d1uiExcl`：每個說法的互斥說法與兩句台詞；`u1Used`：每個說法第一次進公開紀錄的列號）。§7.5 的最後一張牌帶紅色裂紋：見 E8。
  - **承接**：章 §8 標 ↔ 的一對，兩個順序都播同一句 `LINK_D01_<a>_<b>`（`d1uiLine` 加反向列；ref `link_key`）。
  - **小印**：殘局截斷成功（含垂死反撲）也蓋「截」（章 §12.1 R9）。
  - 測試：`tests/check_d1_play.py` 的 `check_lines` 也比對每回合的大字與小印（`ref_cutins`：論破、動搖、破竹、困獸、失守、逆論破與各小印，依紀錄順序；罪惡感、怒氣越線沒有大字），以及 CHAIN_READY／REV_READY／NOBREAK／LASTSTAND_OK／DESPERATE_HIT／BLOCKED 的數字；`tests/check_d1_lines.py` S7～S14；`tests/check_d1_strings.py`（每個 D01 字串不是畫面引用就是在「不顯示」清單上）。
- **E8 追加**（企劃對 E7 未顯示字串的裁定，v2 demo 計畫 E8；選行與預估以 ref 為準：`lines.py`、`preview.py`、`known.py`，測試 `ref/tests/test_v2_e8.py`）：
  - **截斷的開口**：一般回合的截斷成功（引擎紀錄 `intercept|<說法>|<牌>|1|…`）時，`round` 紀錄的前置步最後一個播 Sherefox 的 `SHF_D01_CUT_OPEN_n`，緊接該說法自己的台詞。截掉的是要害論點（`d1uiCard.key`，L2）且本場還沒用過 `_3` 時播 `_3`；其餘在 `_1`、`_2` 之間輪流，從 `_1` 開始（`u1` `co` ＝ 播過的 1／2 次數、`coK` ＝ 播過 3）。截斷落空、拆台、殘局的截斷都不播。ref `lines.cut_open`。
  - **§7.5 最後一擊帶紅色裂紋**：引擎（`docs/debate-engine-v2.md` §2.3 的紀錄順序）先寫 `lastStand|…|1|42`（回到 30%），被毀的節之後再寫一筆 `pDmg|10|contradiction|32`；畫面因此先播 `SYS_D01_LASTSTAND_OK`（42），再播該組矛盾台詞（`EXCL_*_CATCH`／`_SELL`）與 `SYS_D01_REDCRACK`（−10 → 32，`{c}` 為記上裂紋後的總數）。ref `resolve._last_stand` 同步改成兩筆事件。
  - **預估論證** `preview_text`（`UI_V2_DMG_PREVIEW`）：選了議論與說法的一般回合，在確認列顯示 ref `preview.preview` 的值（最多兩位小數）：基礎值（正論 12、詭辯 16、抓住他的話 18）×連擊（`L_PCombo` + 1，最多 5）×承接 1.2（所選說法與鏈上最後一節同爭點，或 `d1uiCont` 的劇本承接對；紅色裂紋的說法先拿掉它矛盾的節，`d1uiExcl`）×重提 0.5（`d1State` `kc_<說法>`）×破竹（`L_Hachiku`）×他破防 1.25（`L_Broken`）。只用玩家看得到的狀態，不讀他的量表、手牌或這回合的行動；他反駁時這節沒接上，預估就不會兌現。
  - **紅色裂紋的代價** `crack_cost_text`（`UI_V2_CLAIM_CRACK_COST`，`{n}` ＝ 規則常數 `CONTRADICTION` 10）：選了帶紅色裂紋的說法（任何用說法的行動）時在確認列。
  - **說法列的標籤**：`claims` 加 `note`：被打掉、可以重提的說法（`kc_<說法>`、不在鏈上、不是抓住他的話）＝ `UI_V2_CLAIM_RESTATE`；被駁倒作廢的說法由引擎的新清單 `d1ClaimVoid`（ref `known.void_rows`：攜帶且解鎖的作廢說法）列在該證物的其他說法之後，`ok` 0（反灰、點了不收）、`note` ＝ `UI_V2_CLAIM_VOID`；只有作廢說法的證物排在證物欄最後。
  - **一行說明** `desc_text`：滑鼠停在 截斷／拆台／打迷糊仗／援護 或一列說法上（板子的 `hover` out port：`act2`／`act3`／`act4`／`guard`／說法 ID，離開寫空字串），否則選中的說法（詭辯 `UI_V2_CLAIM_SOPH_DESC`、抓住他的話 `UI_V2_SEIZE_DESC`），否則選中的行動（`UI_V2_REBUT_CUT_DESC`、`_TOPPLE_DESC`、`UI_V2_ACT_STALL_DESC`），否則已佈置的援護（`UI_V2_SUPPORT_DESC`）。上一回合打過迷糊仗（`d1State` `sstk` > 0）時打迷糊仗的說明換成 `UI_V2_ACT_STALL_REPEAT`。議論與正論沒有說明。只在選擇中（`d_ph` 1）。
  - **其他**：援護按鈕上的剩餘次數 `guard_left_text`（`UI_V2_SUPPORT_LEFT`，用掉前 1、之後 0）；模糊預兆的一行 `tell_possible`（`UI_V2_TELL_POSSIBLE`，兩個候選行動名，有★的那個後面接「 ★」與 `UI_V2_TELL_LIKELY`）；公開紀錄標題列的 `record_cracks`（`UI_V2_RECORD_CRACKS`，回合開始時的裂紋數 `L_Cracks`）。殘局的小標 `UI_V2_ENDGAME` 是板上文字。
  - 測試：`tests/check_d1_play.py` `check_e8`（四條路線、`check_d1_lines` 每個劇本的每回合：預估、代價、說明、模糊預兆的一行、援護次數、紀錄裂紋數、每列說法的標籤）；`check_steps` 逐步比對開口；`tests/check_d1_fuzz.py` 每次點擊後比對預估、代價、說明與每列標籤，每回合比對其餘三項；`tests/check_d1_lines.py` `E8_REACHED`、`HOVER_PROBE`、`RED_LAST`。
- **舞台**（v2 舞台試作，分支 `v2-stage`；表 `docs/data-schema.md` §3.2，port 見 ui-contracts d1debate 舞台）：
  - **論戰的播放**：順序不變；停留與點擊見上方「播放」（有文字的一步等玩家）。播放中（`phase` 1）畫面是舞台：左 Sherefox、右塞德里克（表情照 `face`）；每一步的說話者決定誰亮（`st_focus`：Sherefox 1、塞德里克 3、旁人 2；系統台詞與無名牌的台詞 0，後者用旁白樣式 `st_style` 1）；旁人（`BYSTANDERS`：亞瑟、警督、艾琳、瑪莎、海德太太、布里格斯）開口就站到中間（`u1S` `cen`，到下一回合顯示時清空）。該步的台詞鍵在 `d1StageLine` 有列時，加上它的中間人物、燈光（`st_spot`、`st_grade`、`st_zoom`，只在這一步）與一次性效果（`st_flash_seq`、`st_shake_seq`、`st_speed_seq`）。換位置時離開的人物寫到 `st_<位置>_out`＋序號（淡出）。開場的第一個可見 tick 同 E6：上一場的值不會出現。
  - **戲段播放器**：播 `d1Stage` 的戲段清單（逗號分隔的場景 id）：`d1show` 步驟開始時播 `steps.arg`（`source/staging/d1_show.csv` 的清單；只播 `showcase` 為 true 的列；播完回到標題，不另加字卡），之後可由 `world.d1ScenePlay`＋`world.d1Scene` 呼叫，播完送 `world.d1SceneDone`（`d1show` 時另送 `world.d1ShowEnd`，`main` 回到標題）。狀態在 `u1`：`sc` 播放中、`sr` 目前列、`sci` 清單位置、`sFrom` 找下一列的起點、`sNx` 下一拍取下一列、`sShow` 剛換列（下一拍才發一次性效果與字卡）、`sAt` 字卡結束時刻、`sGo` 開始（清單寫入後 0.05 秒才取第一列：清單的查詢晚一兩個 tick 才讀到）。一列一次點擊（`ui#d1debate.skip`）；字卡列寫 `ui#cutin.card_no`／`card_title`／`card_seq`，1.8 秒內不收點擊、台詞不顯示，之後沒有台詞的字卡列自己往下。戲段的列寫同一組 port（`speech_who`、`speech`、`face`、`st_*`；`sys_line` 空白；`round_text` ＝ `CHAP_STG_TITLE`；`stage_scene` true：隱藏兩邊的可信度）。
  - **操作卡**（`d1Ops`，`docs/data-schema.md` §3.2）：播放清單的項目 `ops_<step>` 沒有戲段列；輪到它時顯示該卡（`u1` `sOp` 1、`sOr` ＝ `d1Ops` 的列），等玩家按下一步（`ui#d1debate.skip`），一按卡片收起、清單往下（下一個戲段的第一列或字卡接著出現）。卡片寫 `ops_on` 與 `ops_*`（文字、籌碼、`ops_has_t`／`ops_has_b`），見 ui-contracts d1debate 舞台。試作播放用 `d1Stage.textShow`（`recall` 第 1 列的 `{claim}` 已填入 11A 的說法），其他呼叫者用 `text`。
  - **截斷成功的一刻**：「截」印章（`sm1`、`sm9`）的同一個脈衝另送 `ui#cutin.cut_fx_seq`（集中線與白閃）與 `d1debate.opp_push_seq`（塞德里克推近 1.1 倍再回來，約 0.9 秒）；停留不變。
  - **`main`**：標題版本選單的 `trial` 列（章 102，第一列就是 `d1show`；原本的開發小鈕 `stagedev`）進入 `d1show` 那一列（§4.1 版本選單）；`d1show` 顯示 d1debate（晚一個 tick，同 `D1_LATE`）；`world.d1ShowEnd` 同 S11 的回到標題。**音樂**：`d1show` 的時機是 `debate`（BGM07）。
- **已知限制**：互相接上時 `SYS_D01_ATTACH` 與 `SYS_D01_CLASH` 都播（§12.1 第 3 回合只寫 CLASH，且把算式放進 `{dmg_p}`）；結算畫面、名聲與好感明細、回到標題由 4.4 接上（§4.15）。

### 4.13 `d01_investigate`（v2 示範關卡 D01 的蒐證、證物清單、人物筆記、攜帶選擇；v2 demo M3；ui-contracts d1inv、d1book、d1carry）

由 `tools/gen_inv_v2.py` 產生（`tools/gen_flows.py` 匯入），在 `flows` 中排在 `d01_debate_ui` 之前。設計：`v2/11_demo_chapter.md` S05、S06、§3.1～§3.3、§13。輔助表 `d1iSpot`（調查點：場景、名稱／描述／亞瑟評語鍵、矩形、圖示、取得的證物 `ev`（逗號，最多 2）、筆記 `note`、成對的點 `pair`／`pairNote`）、`d1iScene`（六個地點：背景 id、名稱鍵、點清單）、`d1iItem`（證物、心理牌、人物筆記、觀察：名稱／文字／種類鍵、鑑定 `appr` 與鑑定台詞／結果鍵）、`d1iClaim`（私下的看法的選項：說法的證物、短標、解鎖項目；`-` ＝「還沒有看法」，`~` ＝結尾標記）。調查點的矩形是本倉庫寫的 `data/d01/d1Hotspot.json`（設計沒有座標；依背景圖放在對應物件上，人物點放在立繪上）。UI 狀態在 map `i1`（數字）、`i1S`（字串）；要讀回集合的工作掛在下一個節拍上（同 §4.12）。

**D01 是步驟表的一章**（主線 2026-11-19 架構決定）：章號 101（`tools/build_data.py` 的 `D01_CHAPTER`，不與 v1 的 1～3 重疊），排在 v1 列之後（v1 的結尾卡仍是 v1 最後一列，`build_data` 的檢查改為只看 v1 章）。M4a 起的列（§4.14）：`D01_00` `paper`（S01）→ `D01_01` `vn`（S02）→ `D01_02` `vn`（S03）→ `D01_03` `d1warmup`（S04）→ `D01_04` `d1investigate`（S05）→ `D01_05` `d1carry`（S06）→ `D01_06` `d1debate`（S07，§4.12）。標題的「v2 示範關卡」像目錄一樣選章（`chapter` ＝ 101，從 S01 報紙開始）；開發入口（標題的小鈕 `v2dev`）直接進入 `d1debate` 那一列（`tools/gen_flows.py` 由步驟表找出，不寫死列號），並由 `main` 寫 `world.d1Dev` ＝ true（選章時 false），論戰載入路線 A 的固定攜帶與 `pass_clean`。（`v2-stage` 起：兩者改為標題版本選單的 `old` 與 `old_debate` 列，§4.1；下文的「開發入口」即 `old_debate` 列。）之後還會插入 S07 台詞、S08～S11。

- **選章（章的開始）**：`ui#title.chapter.emitted` 且值為 101 → 清空本章全部狀態（`i1*`、`d1PrivNote`），寫入常數清單（地點、可攜帶的 13 件、筆記 5 條、鑑定 3 項、說法），各地點未看的點數，`world.d1Warmup` ＝ `pass`（熱身步驟 `d1warmup` 在結果確定時改寫，§4.14；它也決定鑑定次數）。之後各步驟需要的東西都在跨步驟的集合裡：看過的點 `i1Seen`、取得的證物 `i1Have`、筆記 `i1Notes`、做過的鑑定 `i1Appr`（剩餘次數＝熱身 `fail` 時 1、否則 2，減去已做的）、私下的看法 `d1PrivNote`、攜帶的選擇 `i1Sel`。
- **`d1investigate` 開始**（第一次或攜帶畫面「返回」後）：下一節拍重建點與地點分頁。地點分頁 `pick_loc` 換地點（自由移動，沒有刻度）。
- **調查點**（彈窗關著時）：第一次調查 → 記入 `i1Seen`、該地點未看數 −1、取得物：證物／心理牌進 `i1Have`，人物筆記／觀察進 `i1Notes`；`PN3` 要 HS04、HS05 都看過才取得（ref `optional_known`：both hotspots needed），在第二個點取得。每次（含重看）彈窗顯示名稱、描述、亞瑟的評語（`SPK_ARTHUR`）、`UI_V2_GOT`（`{list}` ＝ 該點證物名，`UI_TAG_SEP` 連接）與（取得或已取得筆記時）`UI_V2_GOT_NOTE`。案件筆記點只有描述與評語（設計：只是氣氛，不進判定；沒有清單）。
- **證物清單／人物筆記頁**（`ui#d1book`，modal；可見性由 `main` 管：蒐證中按 `book`／`notes` 開、`close` 或步驟開始關）：卡片＝取得的證物與心理牌（資料順序）；選卡顯示種類、名稱、描述；可鑑定（E01、E02、E04）時「請亞瑟鑑定」與 `UI_V2_APPRAISE_LEFT`（0 次時 `UI_V2_APPRAISE_NONE`），鑑定後顯示 `UI_V2_APPRAISED` 與結果（`APR_*_RESULT`）、亞瑟的鑑定台詞（`APR_*_LINE`），卡上標 `UI_V2_APPRAISED`。私下的看法：`-` 加上該證物「現在已解鎖」的說法（解鎖項目已取得或已鑑定；心理牌也可選），選一句寫 `d1PrivNote[證物]`，選 `-` 清掉。各列的選取狀態 `i1OptSel`（說法 → 是否選中）在每次重建清單時清空（它以說法為鍵；只清一次而一直累積時，8 格滿了之後新的說法寫不進去，那些列按了也不會亮，是 60ed969 起的錯誤）。重建時每列以變動的鍵讀 `d1PrivNote`（不變的鍵不會立刻重讀，XTAtrium 08 §8.0），所以 `i1ClAll` 以結尾標記 `~`（`d1iClaim` 的一列，沒有證物用它，永遠不顯示）收尾，讓下一次重建的第一列（`-`，讀選中證物的看法）的鍵一定改變。人物筆記頁：取得的人物筆記與觀察（種類、名稱、全文），`UI_V2_NOTES_DESC`。關閉時清掉「新」標記（`i1New`，`book_new` 的紅點數）。
- **結束蒐證** → `world.stepDone`（沒有條件；設計沒有時間限制或必需證物）。
- **`d1carry` 開始**：清空本次說過的亞瑟台詞（`i1Said`）、對話框；第幾次進入 `cv` +1（第一次顯示 `SCR_D01_S06_L001`）。清單＝取得的證物與心理牌（資料順序；未取得的不列）。點一列拿起／放下；已有 9 件時再拿 → 對話框 `UI_V2_CARRY_FULL`。計數 `SCR_D01_S06_L002`（`{max}` 9、`{n}`）。
- **問亞瑟的意見**（裁決：免費、可按任意次、一次一句）：由上往下第一個條件成立且本次還沒說過的：L008（E05 已取得且未選）→ L004＋L005（選了通靈板；Sherefox 的 L005 在第二行）→ L003（E12）→ L006（E09）→ L007（E03）→ L011（少於 9 件）→ L012（都不符合或都說過；可重複）。說過的記入 `i1Said`（L012 不記）。
- **確定**：取得但未選的東西（證物與心理牌）以 `UI_TAG_SEP` 連接填入 `SCR_D01_S06_L009`（`{list}`），不顯示會被撿走的；沒有留下的東西時直接出發。確認後若有**證物**留下 → 對話框 L010，點一下出發；否則直接出發。取消回到選擇。**返回** → `world.d1StepBack`（`main` 回到上一列，即 `d1investigate`）。
- **出發**：清空並依資料順序寫 `d1Carry`（選的）、`d1Appraised`（做過的鑑定）、`d1Notes`（取得的筆記），再發 `world.stepDone`；`d1debate` 開始後 0.1 秒才送 `d1Start`（§4.12），引擎在前一 tick 以前就讀得到。
- **論戰的預設說法**（§4.12）：選證物（或換行動時沿用的證物）有私下的看法，而且那句說法在本回合的 `d1ClaimList`、行動可用（議論時不在鏈上）→ 說法選擇器預設停在那句。
- **E3 追加**（企劃 e20fd81）：地點分頁用短名（`d1iScene.tab`：有 `SCENE_D01_<地點>_TAB` 的用它，目前是閣樓；全名留給標題）；地下室站著瑪莎（`char_martha.png`，廚房桌右側，HS18）、門廳的布里格斯改為自帶長椅的坐姿（`char_briggs_seated.png`，門前，不與背景的長椅重疊，HS26）；攜帶畫面「返回」不重置鑑定次數，再進來算新的一次，亞瑟說過的話可以再說（裁定 4，`tests/check_d1_m3.py`）。
- **E6 追加**（M5 審查 V3、V5 與畫面稽核）：
  - **L010**（V3，企劃裁定 (c)）：確定時只要宅邸裡還有對手撿得走的東西（ref `model.pickups_for`：撿取順序裡有 `opponent_use`、沒帶走的證物，由產生器從 ref 的資料推出 `PICKABLE`，含玩家沒找到的）就播 L010，不列出是什麼；留下的清單（L009）仍只列找到的。沒有「找到卻沒帶」的東西時不出確認框，直接播 L010（還有撿得走的）或出發。
  - **新項目數字**（V5）：證物清單按鈕的數字與「新」標記只算證物與心理牌；人物筆記與觀察不再加入 `i1New`。
  - **第一個可見 tick**（V1 的稽核）：蒐證、攜帶、熱身三個畫面的 port 在步驟開始的脈衝上寫、下一 tick 才讀回，`main` 因此晚一個 tick 才顯示它們（`D1_LATE`）；證物清單也在按鈕後一個 tick 才打開。結算畫面與 S11 原本就沒有問題。測試：`tests/check_d1_full.py` `check_settled`（每次顯示的第一個 tick 等於 5 tick 後、清單 port 都寫過）。
- **E7 追加**（企劃 4ac5faf）：地下室的分頁用新的 `SCENE_D01_BASEMENT_TAB`（與閣樓同一條規則，中英文都用短名）；分頁文字框維持 135 px 寬可換行（英文 "Mr Cedric's bedroom" 仍需要）。有短名的地點，全名（`SCENE_D01_ATTIC`、`SCENE_D01_BASEMENT`）畫面上沒有地方顯示（蒐證畫面沒有地點標題），`d1iScene` 拿掉沒有用到的 `name` 欄，列給企劃（`docs/d01-string-coverage.md`）。
- **已知限制**：蒐證與攜帶畫面的音樂由 D01 的 cue 表決定（§4.10）；地點與攜帶畫面沒有第一次出現的提示行以外的教學；地點分頁的完成點只看「都調查過」。

### 4.14 v2 示範關卡 D01 的劇情與熱身（M4a；`paper`、`vn`、`d01_warmup`；ui-contracts paper、vn、d1warm）

設計：`v2/11_demo_chapter.md` §2 S01～S04、§3.2（OBS_D01_W1～W3）。

- **S01 開場報紙**：v1 的 `paper` 步驟，`papers` 的 `D01_OPEN` 列（`docs/data-schema.md` §9）：頭條 `HEAD_D01`（由 L001 去掉括號）、日期線 `NEWS_D01_DATELINE`（E5，設計 48be4a6，與 S09 共用；原本從 L001 括號拆出的 `HEAD_D01_DATE` 已移除）、導言 L002，一頁。`paper` 圖新增兩欄的讀取：`datelineKey` → `paper.dateline`（v1 空白，照舊）、`pages`（v1 2、D01 1；`pg` 到 `pages + 1` 結束步驟）。
- **S02、S03**：v1 的 `vn` 步驟與 `dialogue` 圖。D01 的劇本列（`docs/data-schema.md` §3）的場景鍵是 `D01_Sxx`：`dialogue` 與 `music` 的場景鍵改由 `scene_key`（章 101 → `D01_{場景}`，其他 → `CH0{章}_{場景}`）產生；章名頁籤：章 101 不在 `chapters` 表，用標題入口的案名 `CHAP_D01_TITLE`。演出（`source/staging/staging_d01.csv`）：S02 事務所夜景 `office_night`，Sherefox 左、房東太太中、亞瑟右；S03 L001 是隔天早上在貝克街（`office_day`，旁白），L002 起是海德宅門廳 `d01_hall`（設計的 S05 門廳背景）；L002A（文本重寫新增：亞瑟低聲說掛鐘與煤氣燈）Sherefox 左、亞瑟右，亞瑟說話；L003 起警督與 Sherefox（BGM04 的切入仍在 L003）；布里格斯被押著時警督站中間、布里格斯在右；塞德里克（`cedric_composed`）從靈堂出來後在右，中間依序是警督、亞瑟（介紹）、海德太太；L013～L014 亞瑟與 Sherefox 低聲交談；L015 警督。
- **S04 熱身**（`d1warmup` 步驟，`tools/gen_warm_v2.py` → `flows/d01_warmup.xtflow`；規則以 ref 為準：`ref/src/sherefox_ref/v2/warmup.py`，資料 `ref/data/d01_extra.json` `warmup_play`，測試 `ref/tests/test_v2_warmup.py`）：畫面是一串 S04 台詞，一次一行。狀態在 map `w1`：`n`（顯示 `SCR_D01_S04_L<n>`）、`pt`（論點 0～2）、`mis`（失誤）。步驟開始 → L001。點一下（`ui#d1warm.advance`，論點等待選擇時不收）→ 下一行：L001 → L002；回答 L003 → L004 → L006；L007 → L008 → L009；L010 → L011 → L012；L005 → 目前的論點再問一次；L012 → 零失誤時 L013，否則結束；L013、L015 結束；L014 → L015。結束 ＝ `world.stepDone`。論點（L002、L006、L009）等待選擇（`choosing`）：`ui#d1warm.pick` ＝ 1～3（觀察 W1～W3），等於 `pt + 1` 為正確 → 回答的第一行；否則失誤 +1 → L005，第 3 次失誤 → L014（不先播 L005）。用對過的觀察再選一次自然是錯的（每個論點的答案不同；企劃 3689f6d 確認算答錯）。不扣可信度。**結果**在確定的那一下寫 `world.d1Warmup`：答完第三點時 `pass_clean`（零失誤）或 `pass`，第 3 次失誤時 `fail`；`d01_investigate` 由它算鑑定次數（`fail` 1、其他 2）。
- **ui#d1warm 的值**：`line`、`speaker`（劇本表該列的說話者；系統台詞不顯示名牌）、`focus`（Sherefox 1、警督 3、其他 0）、`line_seq`、`choosing`、`point`（目前的論點，L001 時空白；結束台詞時仍顯示最後的論點）、`miss_text`（`UI_WARMUP_MISS`，`{n}` ＝ 失誤）、`title`（`SCR_D01_S04_TITLE`）、`obs1`～`obs3`（`OBS_D01_W1`～`W3`）。三條觀察一開始就全部可選（設計：現場一眼可見，自動取得），不進人物筆記頁。
- **音樂**：§4.10（S01 BGM11、S02 BGM02、S03 L001 BGM03、L003 起 BGM04（cut）、熱身 BGM07、蒐證 BGM05、攜帶 BGM06）。
- **4.4**（企劃 a853521）：S01 報紙有鋼版畫 `d01_wake`（`papers.pictureId`），在 v1 的版畫位置，導言兩欄排滿右側（沒有副標的空位）；熱身畫面在論點等待選擇時不顯示下方對白框（論點只在上方的論點框），見 ui-contracts paper、d1warm 追加。
- **測試**：`tests/check_d1_story.py`（`tests/gen_d1_story.py` 的三條錄影，中英文）：從標題逐行點過 S01～S03（每行的文字、名牌、演出對 `script_d01.csv` 與演出檔），熱身三種結果的每一行對 ref 的順序，`world.d1Warmup` 與蒐證的鑑定次數；`tests/check_music.py` 的 `d1_story_clean`。`tests/check_d1_m3.py` 的錄影改為從標題經 S01～S04（零失誤）進入蒐證。

### 4.15 v2 示範關卡 D01 的結局（4.4；`dialogue`、`paper`、`d01_end`、`main`；ui-contracts d1result、d1end、paper）

設計：`v2/11_demo_chapter.md` §2 S08～S11、§13（結算畫面、下一章預告佔位）、§12.1～§12.4 的結算表。選行規則以 ref `ref/src/sherefox_ref/v2/epilogue.py` 為準（測試 `ref/tests/test_v2_epilogue.py`）；引擎把結果寫成 `d1EpS08`／`d1EpS09`／`d1EpS10`（`docs/debate-engine-v2.md` §2.2），流圖只照清單播放、不做判斷。

- **步驟**：`D01_06` `d1debate`（S07）之後是 `D01_07` `d1result`（S08）→ `D01_08` `paper`（S09，`arg` ＝ `D01_CLOSE`）→ `D01_09` `d1notes`（S10）→ `D01_10` `d1end`（S11）。開發入口（`d1debate` 那一列）也一路走到 S11。
- **論戰的結束**：S07 收尾台詞（勝利 L012～L015、敗北 L017～L019）播完 `dialogue` 送 `world.stepDone`（和 v1 一樣；4.3 的暫時結果框拿掉了）。
- **S08 與結算畫面的順序**：先播 S08 的台詞，再出結算畫面。理由：S08 的台詞是 S07 收尾同一個場面（靈堂裡海德太太道謝、布里格斯、警督、亞瑟）的延續；結算畫面的標題是「世人怎麼看這一場」，接著就是世人看到的章末報紙。`d1result` 開始時 `main` 切到 vn，`dialogue` 依 `d1EpS08` 逐行播放（下述清單模式）；播完 `dialogue` 送 `world.d1ResScreen`，`main` 切到 `d1result`；它的「繼續」送 `world.stepDone`。
- **清單模式**（`dialogue`）：`d1result`、`d1notes` 步驟的台詞不是整個場景，而是引擎選的行：游標 `dlgState["li"]`（開始 0，每顯示一行 +1），顯示的列＝`find(script, id, d1EpS08[li])`（`d1notes` 用 `d1EpS10`）；清單結束（取不到列）時：`d1result` 送 `world.d1ResScreen`，`d1notes` 送 `world.stepDone`。顯示列寫 vn 各 port 與 `world.vnLine` 同一般 vn。S08、S10 的劇本列與演出：`build_data` 的 `D01_SCRIPT_SCENES` 加入 S08、S10；演出在 `source/staging/staging_d01.csv`（S08 在靈堂，對話的人物立繪；S10 照 v1 的結案筆記：無背景、筆記樣式 style 1）。
- **結算畫面**（`flows/d01_end.xtflow`，`tools/gen_end_v2.py`）：`win`、`grade_text`（`UI_V2_GRADE_<n>`）、`rounds_text` 是即時值；名聲明細與好感清單在 `world.d1ResScreen`（以及步驟中換語言時）重寫：依 ref 的順序（等級、裂紋、私事、心理牌、迷糊仗、否定事實）逐項檢查 `d1EpRep` 有沒有那一項，有就加一列：文字（`UI_V2_REP_*`；裂紋、私事、否定事實帶次數 `{n}` ＝ `d1Cracks`／`d1Privates`／`d1Denials`）與方向（ref 常數 `REP_*` 的正負：↑／↓，不給數字）；好感依 `FAV_WHO`（警督，之後是私事的人）讀 `world.d1Fav<Who>`，不為 0 就加 `UI_V2_FAVOR_LINE`（名牌、「+1」／「−1」）。隱藏數值：不寫名聲總和、名聲結果、下一場加成、真相度與筆記版本；真相度只決定 S10 播哪一版。
- **S09 章末報紙**：v1 的 `paper` 步驟（E5：日期線 `NEWS_D01_DATELINE`；內文欄數依長度，下述）。`main` 把 `arg` `D01_CLOSE` 換成 `D01_CLOSE_<world.d1Paper>`（`decent`／`normal`／`ugly`），所以 `paper` 與 `music` 不用特判就拿到該版本的列（`docs/data-schema.md` §9）。`papers.addenda` 為 true 時，內文＝導言，接著 `d1EpS09` 第 3、4 項（附加段）接在導言之後（英文以空格分隔，中文直接相接；不用換行：文字繪製會把 U+000A 畫成缺字方塊，已回報）。無圖、一頁（點一下結束）；版面見 ui-contracts paper 追加。E5：`paper` 圖算內文字數（導言＋顯示的附加段，`flowTextLen` 的目前語言欄）寫 `paper.cols`／`paper.col_h`：一欄能排下（`tools/gen_flows.py` `PAPER_COLS`：中文一欄 26 字×6 行、英文 67 字元×6 行）就一欄置中，否則兩欄，欄高＝ceil((ceil(字數／每欄每行字數)＋1)／2) 行（多一行是英文比例字寬的保險）×行高。
- **S10 亞瑟的結案筆記**：`d1notes` 步驟，清單模式播 `d1EpS10`（版本的行，接著附加段），在 vn 上同 v1 的結案筆記，播完結束步驟。
- **S11 佔位**：`d1end` 步驟，`main` 顯示 `d1end`（文字是板上的字串鍵；E8：標題 `UI_V2_NEXT_PLACEHOLDER`、按鈕 `UI_V2_BACK_TITLE`，畫面停在這裡直到按下按鈕或 Enter）。「回到標題」（`ui#d1end.back`）：`main` 把步驟游標設為 −1（沒有步驟：`world.stepKind` 空字串，音樂的時機回到 title），畫面回到標題。再從標題選 v2 示範關卡：從 S01 重新開始，D01 的狀態都由各步驟在開始時清掉（選章時 `d01_investigate` 清空蒐證、筆記、鑑定、攜帶與私下的看法並把 `d1Warmup` 設回 `pass`；熱身、論戰、結算各自在步驟開始重設），`tests/check_d1_full.py` 驗證重新開始後的蒐證畫面是全新的一章。
- **音樂**（§4.10，cue BGM_D01_14～20）：S08 的行照場景 cue（勝利 L001 的 BGM12；E5，設計 48be4a6：敗北的 S08 只有 L011～L012，L011 是 `BGM_D01_20` 靜音，所以敗北時 S08 與結算畫面全程靜音、不播 BGM_D01_14，到 S09 報紙的 BGM11 才恢復），結算畫面接在 S08 的行之後，cue 繼續生效（staging README 規則 1）；S09 的報紙查該版本導言的列（BGM11，三個版本各自的 cue）；S10 BGM02；S11 是固定 cue 列（`D01_FIXED_CUES` 的 `d1end` ＝ `SCR_D01_S11_L001`，BGM01）；回到標題時時機是 title（BGM01），同一首不重播（README：S11 的主題曲回到標題時不中斷）。
- **測試**：`tests/check_d1_full.py`（四條路線從標題到 S11 再回到標題、重新開始；路線 A 另跑英文）；`check_d1_play`／`check_d1_lines`／`check_d1_m3` 的錄影也走完結局並檢查結算畫面；`tests/check_music.py` 的 D01 路線延伸到 BGM12、BGM11、BGM02、BGM01。

### 4.16 `d01s_debate_ui`（分段論戰畫面；分支 `v2-stage`；ui-contracts d1sdebate；`docs/debate-engine-v2.md` §10；播放規格 `docs/debate-drama-v2.md`）

由 `tools/gen_debui_v2.py` 的變體 `d01s` 產生（`gen_d01sui`；`gen_flows.py` 匯入）：同一份程式碼，`setup("d01s")` 選分段的章資料（`load_chapter("d01s")`）、UI `d1sdebate`、固定攜帶組與序號基準，分段的行為只在 `STAGED` 時編入；產生完再把圖裡的名稱整批換掉（`rename_graph`：引擎的訊號、集合、表 `d1*` → `d1s*`，畫面狀態 `u1*` → `us*`，輔助表 `d1ui*` → `d1sui*`）。所以 `flows/d01_debate_ui.xtflow` 位元不變，兩張圖除了 `ui#cutin` 不共用任何名稱；本圖寫 `ui#cutin` 的序號（大字、印章、字卡、集中線）從 200001 起。`flows` 中排在 `d01_debate_engine` 之後、`d01s_debate_engine` 之前。輔助表 `d1suiClaim`／`Card`／`Ev`／`Line`／`Break`／`Refute`／`Excl`／`Cont`（同 §4.12，顯示的鍵經 `tools/d1s_strings.py` `staged_key`；沒有證物的說法 W1A 在證物 `NOEV`，名稱 `UI_V2_SEG_NO_EVIDENCE`；改口牌的台詞取 `drama.retract_loc`；互斥最多三個，`d1suiExcl` 依資料取欄數）與 `d1suiSwap`（戲段行依說法換詞，`<列號>:<說法>`）。戲的表直接讀 `data/d1sScene*.json`（`docs/data-schema.md` §3.4）。

- **進入點**：`main`（§4.1）的 `staged_debate` 列進入章 103 的 `d1sdebate` 步驟並設 `world.d1Dev`；畫面在步驟開始的下一 tick 顯示（同 `D1_LATE`）。沒有 vn 的開場：步驟開始時就清空狀態、寫固定攜帶組（ref `routes_acts` 路線 1：`FULL`、鑑定 A01 與 A04、全部筆記；產生時讀 ref）、`d1sWarmup` ＝ `pass`、論戰種子 `world.d1sSeed`（同 §4.12：全域 `atrium.rng` 的下一個值）。
- **順序**（`u1.seq`，企劃裁定：S07 L001 → 進入事態 → L004 → `method_open` → 回合 → 收尾 → 結果）：0.1 秒後送 `d1sEntryStart`，播放自己的一步 S07 L001（旁白，`u1.intro` 2）；之後讀 `d1sEvents` 的進入事態紀錄（`entryStart`、`entryReason`…）並播它們的戲；警督問完理由時出示三張觀察卡（`ent_choose`；`ent_c1..3` ＝ `ENT_D01_*`）。點一張（`ent_pick`）→ 答對（卡＝`d1sSceneEntryReason` 裡 `dRsn` 那個理由的答案）時不播任何一步；答錯時先播一步系統字幕：卡的字（沒有說話者，`intro` 3；卡是第三人稱的筆記，不是她的台詞，寫手審 release 1，規格 §6）→ 寫 `d1sEntryCard`、送 `d1sEntryAnswer`，0.1 秒後播回答的紀錄與戲（答對：`entry_answer_<n>`；答錯：`entry_wrong` 再同一個理由）。`d1sEntryResult` 有值後：`ent_on` 關、寫 `d1sEntry`、送 `d1sStart`，播系統台詞 L004（`intro` 1），接著播 `d1sStart` 的 `stageOpen`（`method_open`；16.14 起沒有字卡），再顯示第 1 回合。論戰結束且播完：S07 的收尾台詞（`staged_outro`：勝 L012～L015、敗 L017～L019，講者取 `script_d01.csv`；`intro` 10..／20..）在本畫面的舞台播（規格 §7 讓收尾也可以在 vn；選在畫面內：一步一句、順序與文字同 oracle），然後結果框（`res_on`，`phase` 2）；「回到標題」送 `world.d1sBack`，`main` 同 S11 回到標題（`cur` ＝ −1）。第二場論戰從步驟開始全部重設。
- **戲的播放器**（`staged_player`，規格 §4）：每筆紀錄的步驟＝前置步＋（戲）＋主步＋（戲）＋後置步。戲在主步之前：`entry*`、`claimNoted`、`claimBlocked`、`stageEnd`；之後：`stageOpen`、`roundLimit`。紀錄先依規格 §2 更新戲的狀態（map `usD`：`dStg`、`dRsn`、`dEnt`、`dSw`、`dNote`、`dRnd`、`dHeld`、`dScR`、`dP<n>`、`dF<i>`），下一拍再選戲。選擇在產生時由表編成運算式：每個條件號一個（DNF，詞代碼 1～14），每個索引列一個候選（事件、段、`once`、說法／牌、條件），鏈頭優先、prefix 與主戲段、說法事件一回合一段；`CLAIM_SCENES` ＝ False 時說法層級的列（`drama.claim_level`）不算（`staged_debate_steps(claim_scenes=False)`）。戲段一行一次點擊；逐行條件不成立的行跳過；沒有字卡（16.14，企劃 0bbc7af 刪掉三張字卡列；`drama.build` 拒絕 `fx` `card`，分段畫面不寫 `ui#cutin` 的字卡）；`next`：`scene:` 在段號、`once`、條件此刻成立時接著播，`do:land_noted_claim` 在本次 lock 有提回時播被提回的說法的接上版（`zkL<n>`：事件 `claim_land`、說法＝`s_rcl`、沒有指定牌、段號／`once`／條件此刻成立的第一列）**從第 2 行起**（第 1 行是她記下時說過的說法台詞；記 `dP`，不改 `dScR`、不取代任何台詞），沒有接上版時播她那句說法台詞，`line:`／`do:break` 不播東西（`do:break` 的效果見下）。播出的戲記 `dP`；藉口旗標：播出的行的原 ID、播完的戲段（記下／擋下的回合與開場不設）。戲段行的立繪、亮的位置、表情、燈光與一次性效果用 `d1sSceneRow` 的演出編碼（同 `d1Stage`）；`{claim}` 填事件的說法或筆記上的說法的短標。時限的戲播出時，`over` 紀錄的 `UI_V2_TIME_UP` 不播（`drama.EVENT_REPLACED`）。
- **分段的系統台詞與步驟**（ref `lines.round_steps` 分段模式，規格 §5）：記下／擋下的回合（鎖定時 `d1sClaimSource` 不是 `table`）只播她的說法台詞，紅色裂紋、09A、詭辯與通靈板的提示、心理牌與私事的尾巴都不播，公開紀錄不加列；`claimNoted` 主步 `SYS_D01_SEG_NOTED`、`claimBlocked` `SYS_D01_SEG_BLOCKED`（`{claim}` 全名）；`stageEnd` 前先播回合的尾巴（`nxSE`：下一筆是 `stageEnd`；尾巴的每一步都在它之前：尾巴步沒有紀錄，保留 `nxSE`。`tests/check_d1s_fuzz.py` 找到的錯誤：原本只有第一步在前，例如破竹維持之後的 `SYS_D01_COVER_WASTED` 排到開段的戲之後），主步沒有台詞（16.14：誰有理由警督在結果戲段裡說，筆記多一行「談過」；不播 `UI_V2_SEG_RESULT_*`）；論破條件 `UI_V2_SEG_BREAK_*` 不再是播放的一步（亞瑟的意見，見下）；提回 `SYS_D01_SEG_RECALLED`，後置步詭辯 `SYS_D01_CRACK`、第一次心理牌、私事，提回前的紅色裂紋播亞瑟的提醒與該說法的矛盾台詞；提回的說法進公開紀錄。要害論點：`SYS_D01_SEG_KEY_STAGE`／`_FINAL`（取代 `KEY_NORMAL`），拆台打掉而論破 `SYS_D01_SEG_KEY_TOPPLE`；鏈長論破前 `SYS_D01_SEG_CHAIN_READY`；`SYS_D01_CHAIN_NOBREAK` 只在決勝（§16.7）。被提回的說法：開段的那次 lock 由引擎的 `d1sStageNoted<i>`（之前某段記下、屬於新段的那一筆）。
- **回合開始的戲**（16.14，企劃 0bbc7af／ca69901；oracle `lines.round_start_event`／`press_steps`）：播放結束、要顯示下一回合時（`staged_end` 的 `eRound1`／`eRound`，程式裡標 ROUND-START HOOK），依引擎的值選一個事件：整場剩 4／1 回合（`d1sRoundLimit − d1sRound + 1`，含這一回合）→ `rounds_left_4`／`rounds_left_1`（代碼 15／16，`van_near`／`van_here`），否則 `d1sStageFinal` ＝ 0、`d1sStageLimit` ＞ 0 且 `d1sStageRound` ＝ `d1sStageLimit`（這一段的最後一回合）→ `stage_last_round`（代碼 14，`method_press`／`act1_press`）；有事件時先跑一次戲段（`u1.prs` ＝ 事件代碼、`zPh` 3），各 `once`，玩家點過那一句之後（`zPrsEnd`）才在 HOLD 後顯示回合；不成立時照舊直接顯示。戲段的條件不能讀回合的值（`drama.build` 檢查），所以跑在上一回合的戲的狀態上。
- **選擇的畫面**（ui-contracts d1sdebate）：報頭不寫總回合數（`round_text`，16.14／企劃 771a88e；結果框的回合數照舊）；標頭只有一行 `seg_topic`（16.14：沒有段的編號、名稱、圓點、已贏幾段、這一段第幾回合）、他的主張（`thesis_label`、`thesis_state`；沒有目標與站住的節）、警督的筆記（`note_done1`／`note_done2`：談完的事 `UI_V2_SEG_NOTE_DONE_*`＋事由；`note_text`：待議的一筆 `UI_V2_SEG_NOTE_ITEM`，`{topic}` 填它所屬段的事由，兩者都沒有時空狀態；`note_on`）都讀引擎在顯示回合時（與播放中開段時）鎖存的輸出（`Ls_*`）。標頭從第 1 段的 `stageOpen` 紀錄起就顯示（`frS`；引擎的值在 `d1sStart` 時就有了，oracle 的順序不變）；主張與筆記仍到第 1 回合顯示才寫，筆記的「談過」在播放中開下一段時（`rcOpenG` 的鎖存）就出現。**亞瑟的意見**（`ask`，鈕 `#btn-ask`／鍵 A，選擇中；oracle `lines.advice`）：第 1、2 段 `UI_V2_SEG_GOAL`，決勝 `UI_V2_SEG_BREAK_ALL`／`_SOME`（`{n}` ＝ `Ls_LinksFinal`）／`_NONE`；按下時論破提示（下面的 `ronpa_ready`，`brReady`）正亮著 → 改說 `UI_V2_SEG_BREAK_READY`（取代 `_ALL`／`_SOME`；企劃 eb46710；按下那一刻的值記在 `u1.advR`，`rs` 清掉；oracle `lines.break_ready`，就是提示的條件、看的是行動之前，不是論破之後的 `SYS_D01_SEG_CHAIN_READY`）；寫進提示氣泡中亞瑟那一格（`u1.adv`：第二格是亞瑟 → 2，否則第一格是亞瑟或空 → 1，否則 2），名牌亞瑟，到下一回合顯示（`rs`）為止；不是引擎的輸入。兩邊的可信度（`hp_me`／`hp_opp`）與**系統台詞裡的可信度和傷害數字**、**預估論證**（`preview_text` 的 `{n}`）與**浮動數字**（`float_opp`／`float_me`）在分段畫面都四捨五入成整數、不小於 0（`WN`；oracle `lines._whole`；系統台詞裡的可信度是那一筆紀錄當下的值，不是回合結束時的值：沒有自己數值的那句取前一筆紀錄之後的值（§4.12 E3），所以同一回合稍後的論破鎖在 1、打迷糊仗的代價不會提早出現在前面的句子裡（企劃裁定，`tests/check_d1s_fuzz.py` 找到 oracle `_sys_args` 原本用回合結束值；oracle `lines.gauges_at`）；同一個值在三處一樣：傷害的浮動數字 ＝ 系統台詞的 `{dmg}`，他回復的浮動數字 ＝ 那句 `{hp_before}`→`{hp_after}` 兩個整數的差；不分段的畫面照舊兩位小數）。預估論證（`preview_text`）只在說法的來源是 `table` 時顯示（會被記下或擋下的說法不顯示：警告已經說這一回合會落空）。證物欄分兩組：說法選擇器（`d1sClaimList`、`d1sClaimVoid`）的證物依序，在 `d1sBag` 的進「包裡」（`src`：該證物說法的 `d1sClaimSource`，記下 1、擋下 2），其餘進「桌上」（抓住他的話最前、沒有證物的列最後；`exhibit` ＝ `d1sEvidence.host`）。可選與否同 §4.12（＝ ref `legal.py`；包裡的說法不灰掉）。鎖定前的警告（`warn_text`、`warn_kind`）：選了說法、行動是議論／截斷／拆台時依 `d1sClaimSource`：會記下 → `UI_V2_SEG_WARN_NOTE`（`{topic}` 說法所屬段的事由 `UI_V2_SEG_D01_TOPIC_<n>`；心理牌再接 `UI_V2_SEG_WARN_NOTE_PSYCH`）1；筆記已有一筆 → `_WARN_NOTED` 2；已談過的段 → `_WARN_PAST` 2；紅色裂紋的代價（`crack_cost_text`）照舊顯示。鎖定鈕不鎖。論破提示（`ronpa_ready`，文字 `UI_V2_RONPA_READY`）依 §16.7：選擇中、決勝、他這回合破防、`d1sBreakRow` 不是 `none` 而且（`all`，或 `d1sLinksFinal`＋1 ≥ `d1sBreakNeed`）；舊的鏈長進度（`show_ronpa`）在分段畫面不顯示。
- **私下的看法**：同 §4.12（章 101 的畫面的同一段程式碼：讀 `d1PrivNote`，那是蒐證的集合、不屬於引擎，所以不改名）；只玩論戰的列在步驟開始清掉（`world.d1Dev`）。測試：`tests/check_d1s_play.py` 路線 1 的試驗台在 `d1sStart` 寫入看法，選證物的那一刻檢查預設的說法；其他路線沒有看法、不預設。
- **進入事態與結果的 port**：`ent_on`（步驟開始到進入事態結束）、`ent_wrong_text`（`UI_V2_SEG_ENTRY_WRONG`「答錯 {n}／{max}」，遊戲側字串，`entryWrong` 紀錄播放時更新）、`ent_choose`；結果框 `res_title`（`UI_V2_SEG_RES_WIN`／`_LOSE`，遊戲側）、`res_grade`（`UI_V2_GRADE_LABEL`＋`UI_V2_GRADE_<n>`）、`res_rounds`（`UI_V2_RESULT_ROUNDS`）、`res_s1`／`res_s2`（與筆記同字：`UI_V2_SEG_NOTE_DONE_*`＋事由；16.14 沒有段的編號與已贏幾段）。進入事態沒有小標（`UI_V2_SEG_ENTRY` 不顯示）。`stage_scene`（兩邊的可信度隱藏）只在進入事態中。
- **音樂**：同 §4.12 的時機（`d1open`、`debate2`、`break`、`reverse`、`hush`），寫 `world.bgmD1s`；`music` 在 kind `d1sdebate` 的步驟讀它（§4.10）。進入事態與開場也是 `d1open`（BGM07），沒有另外的企劃指定。
- **說法層級的戲**（`CLAIM_SCENES` ＝ True，規格 §5.1；oracle `staged_debate_steps(claim_scenes=True)`）：
  - **前瞻**：播放開始（`lockT`）時把這一回合的全部紀錄以 `|` 拆進清單 `usZ`（lock 時清空），`zLaEv` ＝ 第一個 `claimLand`／`claimCut`／`claimDismantle` 的事件代碼（8／9／10，0 沒有），`zLaClaim`、`zLaCard` 是它後面的欄位。紀錄種類的字不會是別的紀錄的欄位值，所以 `indexOf` 找得到的就是那一筆。
  - **插入點**：`round` 紀錄的子步驟走到截斷開口的位置（`d_sub == xCoP`：亞瑟的紅色裂紋提醒、09A 提醒、S07 L011 之後）時先跑一次戲段（`clmWant`，同 `PRE_SCENE` 的做法：`zPre`、`pb` 4 → 跑完回 2）：事件＝前瞻的事件（`zEv`、`zClaim`、`zCard` 在 `round` 紀錄上取前瞻值），prefix 先、主戲段後。主戲段播出時記 `u1.zCS1` ＝ 索引列號＋1 與 `dScR` ＝ `dRnd`。
  - **被取代的預設台詞**（`zCS1` ≠ 0 時）：她的說法台詞（`sp1`）、截斷開口（`xCo`，計數不動）、`pAttach` 的承接或反應（`sp3`／`sp3b`）、截斷／拆台成功時他被打下的台詞（`sp7`／`sp8`）不播；系統台詞照播。另外，主步與有固定鍵的附加步若是表 `d1suiRepl`（`<索引列>:<說法>:<鍵>`：主戲段依那個說法換詞後的每一行的 `existing_id`，加 `drama.EXTRA_REPLACED`；原鍵與分段鍵 `D1S_*` 都列）裡的台詞，那一步不播（附加步：條件 `rpR_<名> < 0`，不佔步數；主步：說話者與台詞清空）。實際上被拿掉的是 `REACT_D01_09A_3`／`_2`（`final_09A`）與 `BEAT_D01_07A_1`／`_2`（`any_07`）。
  - **`do:break`**：主戲段的 `next` 是 `do:break`（`zBrkOn`）時，這一回合 `reraise` 紀錄的主台詞（他周旋重提／改口）不播。
  - 第 1、2 段的接上戲與 `act1_cut_*` 是 `stage` `any`，決勝第一次打出來照樣演；`once`、藉口旗標（`act1_03A_callback`）都照 §2 的狀態。
- 測試：`tests/check_d1s_play.py`、`tests/check_d1s_fuzz.py`（隨機點擊；`tests/README.md`）。

### 4.17 章 103：分段論戰的整章（`staged` 列；ui-contracts d1inv、d1book、d1carry、d1sdebate、d1result）

設計：`v2/11_demo_chapter.md` §0.3（新版與舊版的差別表、`search_permit`）。章 103 是 D01 的另一份步驟列（`docs/data-schema.md` §3.3），**不複製畫面或流圖**：用 D01 的步驟種類與 `vn`、`paper`、`d1inv`、`d1book`、`d1carry`、`d1result`、`d1end`，論戰換成分段畫面 `d1sdebate`（§4.16）。各圖在 `world.d1Staged`（`main` 寫，§2.1）上分岔；章 101 的行為不變。

- **步驟**：`D01S_00` S01 報紙 → `D01S_01` S02 → `D01S_02` S03（照播，L015 留著）→ `D01S_03` `search_permit`（vn，S04 熱身整段不播）→ `D01S_04` 蒐證 → `D01S_05` 攜帶 → `D01S_06` 分段論戰 → `D01S_07` S08 與結算畫面 → `D01S_08` S09 報紙 → `D01S_09` S10 → `D01S_10` S11。標題版本選單的 `staged` 列進入 `D01S_00`。
- **場景鍵**：`scene_key`（`tools/gen_flows.py`）對章 101 與 103 都給 `D01_{場景}`（`is_d01`），所以 S02、S03、S08、S10 的劇本列、音樂 cue（§4.10）與章名頁籤 `CHAP_D01_TITLE` 都和章 101 共用。
- **`search_permit`**：普通的 `vn` 步驟，`dialogue` 照劇本列逐行播放。劇本列由 `tools/build_data.py` `build_staged_script` 從 `ref/data/d01s_drama/bridge_scenes.csv`（oracle 的讀表）產生：六行，文字鍵 `SCN_D01S_search_permit_1..6`（`tools/d1s_strings.py`，字串表已有，沒有新鍵）、說話者鍵與左中右的人物取自場景檔，名牌亮在說話者所在的格，背景是 S03 的門廳 `d01_hall`。音樂：場景沒有自己的 cue，照設計表 README 規則 1 延續 S03 最後生效的 cue（BGM04），`bgmCues` 為這六行各有一列。
- **開局重置**：`world.verStart` 且 `verChapter` 為 101 或 103 → `d01_investigate` 清空蒐證、筆記、鑑定、攜帶、私下的看法（同章 101，§4.13）。之後每個步驟開始時各自重設：分段畫面與引擎在論戰步驟開始與 `d1sStart`，結算畫面在 `world.d1ResScreen`，`dialogue` 的清單游標在步驟開始。103 → 101 → 103 在同一次執行中各自從乾淨的狀態開始（`tests/check_d1s_chapter.py`）。
- **蒐證**（`tools/gen_inv_v2.py`）：調查點與取得物不變；企劃的新寫法（念頭、看法的新措辭、對話改成 AVG）見 §4.18。鑑定次數固定為分段資料的 `appraisal_limit`（2），不看 `world.d1Warmup`；E01 照樣可以鑑定。熱身的三條觀察 W1～W3 在 `d1investigate` 步驟開始時加進 `i1Notes`（「照樣自動取得」）；和章 101 一樣不列在人物筆記頁（§4.14；人物筆記頁不能捲動，八項會超出面板），也不進論戰的筆記（`d1sNotes` 只取調查點給的筆記，同固定攜帶組）。
- **攜帶**：清單不列主持人展示的物證（分段資料 `carriable` false 的證物，E01）；上限＝分段資料的 `carry_limit`（8）：計數 `SCR_D01_S06_L002` 的 `{max}`、`full`、拿第 9 件時的 `UI_V2_CARRY_FULL`、問亞瑟的 L011（「少於 8 件」）都用它。確定時留下的清單（L009）不列 E01；L010 的「撿得走的東西」用分段資料的撿取順序（去掉主持人的物證）。出發時寫 `d1sCarry`／`d1sAppraised`／`d1sNotes`（章 101 寫 `d1Carry`／…），再發 `world.stepDone`。
- **論戰**：`d01s_debate_ui` 只在 `world.d1Dev`（只玩論戰的列）時寫固定攜帶組；整章時讀攜帶步驟寫好的集合（引擎在 `d1sStart` 讀，那是進入事態之後，早就寫好了）。`d1sWarmup` 一律 `pass`（分段資料沒有熱身）。私下的看法（`d1PrivNote`，蒐證的證物清單寫的；不改名）同章 101：選證物時說法選擇器預設停在那句（§4.12 的規則，§4.16）；只玩論戰的列在步驟開始時清掉它（沒有蒐證）。論戰結束後 S07 的收尾在分段畫面內播（§4.16），然後是結果框：整章時鈕的文字是 `BTN_RES_CONTINUE`（`ui#d1sdebate.res_back_text`），按下送 `world.stepDone`，接著是結算步驟；只玩論戰時照舊「回到標題」。
- **結局**（S08～S11，同 §4.15）：`dialogue` 的清單模式在章 103 讀 `d1sEpS08`／`d1sEpS10`，`paper` 的附加段讀 `d1sEpS09`，`main` 的報紙版本讀 `world.d1sPaper`；結算畫面（`tools/gen_end_v2.py`）的每一個值都以 `world.d1Staged` 選分段引擎的同名輸出：等級 `d1sGrade`、勝負 `d1sOutcome`、回合 `d1sRound − 1`、名聲明細 `d1sEpRep` 與次數 `d1sCracks`／`d1sPrivates`／`d1sDenials`、好感 `world.d1sFavInspector`／`d1sFavMrsHyde`。規則與章 101 相同（企劃沒有另外指定分段結果怎麼對到舊畫面）。
- **測試**：`tests/check_d1s_chapter.py`（`tests/README.md`）；截圖 `tests/shots_d1s_chapter.py`。

### 4.18 章 103 的蒐證寫法：念頭、看法的新措辭、對話（`d01_investigate`、`dialogue`、`main`；ui-contracts d1inv、d1book、vn）

設計：`v2/24_investigation_talk.md`（企劃 c2f76b4；三個原則：線索之後先有 Sherefox 的念頭再有選項，和人說話進 AVG，塞德里克的弱點只給跡象）。資料：`docs/data-schema.md` §3.5。只在 `world.d1Staged`（章 103）時作用；章 101 的行為、錄影與畫面不變（新的 port 在章 101 一律是空字串／false）。產生器：`tools/gen_inv_v2.py`（`d1iSpot` 加 `talk`、`rep`、`repSpk`、`th`、`thKey`、`tth`；`d1iItem` 加 `th1..3`、`thKey1..3`、`aprTh`、`aprThKey`；`d1iClaim` 加 `labelS`；新表 `d1iThought`：`id`、`ev`、`text`、`title`＝證物名，只有調查點的念頭用調查點名）、`tools/gen_flows.py`（`dialogue` 的對話模式、`main` 的畫面切換）。狀態在 `i1`：`pst`、`talk`、`bko`、`pg`、`pgw`、`ev`、`rmMore`、`rmS`、`tback`；`i1S`：`ptk`、`plk`、`psk`、`rmTh`；集合 `i1Th`（已顯示的念頭）、`i1Pend`（等著顯示的念頭）、`i1ThNote`（等筆記的念頭，常數、資料順序）。

- **沒有對話的調查點**（19 個，每個有一句發現時的念頭）：彈窗照舊（名稱、描述、亞瑟的話、取得），`pst` 1；點一下（`dismiss`）多一步：亞瑟的話下面出現她的念頭（`d1inv.popup_line2`，名牌 Sherefox，`pst` 2），記入 `i1Th`；再點一下關掉。重看照樣兩步。只有調查點的念頭（靈柩與座椅、遺體照等 9 句）同樣處理。
- **對話**（`d1sTalk` 的 7 個調查點）：第一次點 → 寫 `world.d1TalkKey`、發 `world.d1TalkGo`（`i1.talk` 1）。`dialogue` 的對話模式（`talkMode`）：`first`／`next` 改找這個場景鍵的列，每個 `ui#vn.advance` 一行（不經 `vnOrRes`，步驟種類是 `d1investigate`），播完發 `world.d1TalkEnd`（不結束步驟；`talkMode` 留到下一個步驟開始才關，關它會讓 `over` 回授到它的 find，§1.1 第 2 條）。vn 的列就是劇本列（背景、左中右、名牌、旁白無名牌的樣式），跟劇情場景同一個畫面；`talkMode` 寫 `vn.quick_off`：對話中快捷列（自動／快轉／紀錄，整個遊戲都沒有接上）隱藏。`main`：`d1TalkGo` 的下一 tick 換到 vn（d1inv 收不到輸入），`world.d1TalkBack` 的下一 tick 換回 d1inv。`d1TalkEnd`（只在 `talk` 1 時，一次）＝調查點的「第一次」：記入看過、取得證物（`i1Have`、「新」標記 `i1New` 與按鈕的數字，同原本的調查點）、筆記與成對筆記；對話給的證物的發現時念頭（`tth`）進 `i1Pend`；給了東西時 `pgw` 1。等對話之後要顯示的一行彈窗準備好（或什麼都沒有）才發 `d1TalkBack`，所以回到蒐證畫面的第一格就是定下來的樣子（E6）。之後再點：只顯示 `repeat_line`（名牌＝那個人，一行彈窗）。
- **一行彈窗**（`pst` 3）：標題 `ptk`、沒有描述、一行台詞（名牌 `psk`、台詞 `plk`）；`pg` 1 時另顯示 `UI_V2_GOT`／`UI_V2_GOT_NOTE`（對話給了什麼，同原本的彈窗）。點一下關掉。
- **等著的念頭**：鑑定之後的念頭以外，等筆記的念頭（E02／PN3、E03／PN4、E10／PN4、E09／OBS01）在證物與筆記第一次同時在手時進 `i1Pend`（每次有東西被取得的下一拍檢查 `i1ThNote`；已顯示或已在等的不再加，所以兩種順序都只演一次）。第一個空檔（蒐證步驟、沒有彈窗、沒有對話、證物清單關著、沒有待檢查的取得）把 `i1Pend` 的第一句演成她的一行彈窗（標題＝證物名），記入 `i1Th`；對話之後的第一句以調查點為標題並帶「取得」。順序：對話給的證物的發現時念頭在前，等筆記的念頭依資料順序在後。
- **鑑定之後的念頭**（A01、A02、A04）：證物清單裡按鑑定 → 亞瑟的鑑定台詞照舊（`remark`），`remark_more` true（▶）；點一下台詞框（`remark_next`）→ 同一個框換成她的念頭（名牌 Sherefox），記入 `i1Th`。點之前換卡、重開或關掉清單：那句進 `i1Pend`，關掉清單後的第一個空檔以一行彈窗演出。
- **證物卡上的念頭**：選中的證物在 `i1Th` 裡的念頭依資料順序寫 `d1book.thought1..3`（最多三句：E02），台詞框空白時 `thoughts_on`，放在台詞框的位置（沒有鑑定列的證物上移到描述下方，`thoughts_dy` −58）。描述與人物筆記頁的文字不變。
- **私下的看法**：章 103 的選項文字用 `d1iClaim.labelS`（`INV_D01S_VIEW_*`＝`new_view_text`），兩個 `atrium.ui.list` 以 `world.d1Staged` 分開寫；解鎖規則不變。論戰的說法標題不變。核對（企劃決定 5）：30 個看法的解鎖條件與 `after_reaction` 一一相符（發現時＝無條件、鑑定 Axx＝`unlock` Axx、有筆記 PN3／PN4＝`unlock` PN3／PN4），沒有不一致；唯一的時間差：鑑定解鎖的看法（01A、01C、02A、04B）在鑑定的當下就列在清單上，她的念頭在亞瑟的鑑定台詞之後、點一下台詞框才出現（設計：「在解鎖的當下演」；這裡是同一個互動裡的下一步）。
- **未做**：場景表的 `light`（`talk_cedric` 第 10 行 `spot_r`）與 `fx`（`talk_baskerville` 第 6 行 `shake`）：vn 沒有聚光與震動。
- **測試**：`tests/check_d1s_inv.py`（`tests/README.md`）；`tests/check_d1s_chapter.py` 的錄影照新的步驟點擊（`tests/gen_d1s_inv.py` 的 `Inv`）。

## 5. 輔助表 `data/flow/`

`tools/gen_flows.py` 由 `data/*.json` 推導，`game.json` 以 `flow*` 名稱載入。

### 5.1 資料重整

| 表 | 一列 | 內容 |
|---|---|---|
| `flowCard` | 一張證物卡 | `apprLine`（＝`evidence.appraisalKey`，鑑定台詞，§4.6）；數字化的 `grade`（0 一般、1 關鍵、2 劇情、3 黃金、4 替代，＝ UI 的 grade）與 `appraise`（0～3）、`story`／`goldenCard`／`sub`／`fixed`／`hidden`／`policeFull` 旗標、`reason1..3`（＝`reason0..2Key`）、`tags`／`hiddenTags`／`grazingTags` 與拆開的 `tag0..3` |
| `flowSpot` | 一個蒐證階段的調查點 | 數字化的 `type`（0 檢視、1 證物、2 證詞）、`yield`（產出的卡，最多一張，產生器驗證）、`reqMissing`（`requires = missing:X` 的 X）、名稱與筆記鍵、`reportNote`（警方報告後的筆記鍵，§4.4）、矩形、反應台詞 `nLines` 與 `line0..`／`spk0..`（台詞鍵、說話者鍵；欄數＝各點最多的句數） |
| `flowScene` | 章 × 場景 | 鍵 `章:索引`；`bg`（`hotspots.scene` → vn 背景 id）、`nameKey`（場景名 `SCENE_CH0x_*`，`tools/gen_flows.py` 的 `SCENE_NAME`；缺鍵時產生器報錯）、該場景的點 |
| `flowCase` | 一章 | 場景數、全部點、事件中取得的卡、警方報告的卡、可上板的卡 |
| `flowTextLen` | 一個字串鍵 | E5：無圖報紙（D01 章末報紙）的導言與附加段（`SCR_D01_S09_L*`）的字數 `zh`／`en`，`paper` 圖用來決定欄數與欄高（§4.15） |

論戰 UI 與結算的表（`tools/gen_debui.py`）：`flowDebCase`（每場論戰：模式、立繪、名牌與類型鍵、類型說明 `typeDesc`、手牌、結局台詞、扣押、論戰後取得的卡）、`flowWord`、`flowNodeView`、`flowEvLine`（含尾聲出錯牌的台詞）、`flowCut`、`flowBgm`（音樂時機 → BGM id，§4.10）。

### 5.2 清單 port 的來源

`atrium.ui.list` 的 `fields` 以列鍵（list 元素／map 鍵）引用其他來源（08 §8.4，AT-046）：`table:<表>[<鍵欄>].<欄>`、`coll:<名>.contains`、`map:<名>`。每列會變的欄位各放一個以卡（或格、鏈）為鍵的 map，取代 M4c 的組合鍵表（`flowBook`、`flowDrawer`、`flowSlot`、`flowChain`、`flowChainView`，已刪）。寫清單的那串效果先清空、再依序寫好這些 map，最後才寫清單。

| port | 來源（列鍵 → 值） | 其他欄位 |
|---|---|---|
| `investigate.spots` | `spotsHere`（調查點 → 狀態） | `name`、`x`～`h`、`type` ＝ `table:flowSpot[id].*` |
| `evbook.cards` | `bookList`（卡 → 已揭露） | `name`、`grade` ＝ `table:flowCard[id].*`；`isnew` ＝ `coll:newCards.contains` |
| `evbook.notes` | `notes`（筆記鍵，在地化） | — |
| `board.drawer` | `drawerList`（卡 → 已揭露） | `reason_set`、`placed` ＝ `map:drawRset`／`map:drawPlaced`；`name`、`grade` ＝ `table:flowCard[id].*` |
| `board.slots` | `slotList`（卡 → 鏈，依格序） | `pos` ＝ `map:slotPos`；`name`、`grade` ＝ `table:flowCard[id].*` |
| `board.links` | `linkMap`（格 → kind） | `chain`、`pos` ＝ `table:flowLink[key].*`（`flowLink`：連結格 → 鏈、位置，12 列） |
| `board.chain_info` | `chainMap`（鏈 → 預估傷害，依鏈序寫入） | `chain` ＝ `index`；`cards`、`solid`、`soph` ＝ `map:chainCards`／`chainSolid`／`chainSoph` |
| `debate.nodes`、`debate.chains`、`debate.parry_cards` | §4.8 | `flowNodeView`：節點 id（含脆弱節點 F1～F12）→ `textKey`、`src`（恆空） |
| `notes.gestures` | `uiNoteG`（行動鍵 → 小動作鍵） | `act` ＝ `key`、`text` ＝ `value`，兩者在地化 |
| `notes.rules` | `uiNoteR`（規則鍵 → 次數文字） | `text` ＝ `key`（在地化）、`count` ＝ `value` |
| `notes.log` | `uiLog`（回合 → 列文字） | `mark` ＝ `map:uiLogMis`、`note` ＝ `map:uiLogNote`（在地化） |

## 6. 驗證

`tests/README.md`。跑主遊戲（或它的副本）的檢查（`check_case`、`check_playthrough`、`check_debate_play`）先執行 `xtatrium compile --game .`（在倉庫根目錄執行）（AT-036，`tests/xt_cli.py` `compile_game`），端點錯誤在重播之前就擋下。

- `uv run tests/check_playthrough.py`：story 流程（M2 的檢查），蒐證與線索板以最短路線通過（`tests/gen_case.py` 的 `MINIMAL`，第一次按「進入論戰」只顯示警告、第二次進入）；結尾卡關掉後連點同一章（值不變，經 `.emitted`）也會重新開始。
- `uv run tests/check_case.py [--frames DIR]`：Ch.1 調查全部 10 點、不鑑定、組推薦鏈 E01_01→E01_04 並選對全部理由；Ch.2 用 3 次鑑定（1 次在證物冊）、漏 E02_05、一條詭辯（E02_04 理由錯）、一次無效彈回、兩條鏈。比對刻度、彈窗種類、提示與亞瑟台詞序列、清單 port 的 JSON（點、抽屜、格、連結、銅牌）、`oppHand`、`appraised`、`golden`，以及 `debBoard*` 與 ref 對同一路線的板面（`fixtures.ch1_board`；Ch.2 為 `ch2_case` 改 E02_04 理由錯、兩條鏈）逐格相等。

- `uv run tests/check_music.py`：`game.json` 的 `audio` 與 `audio/` 的檔案、循環點一致；`bgmCues` 對設計表（每個 cue 都到得了顯示的行、曲子經 fallback 解析、淡化；重播到不了的 Ch.3 cue 在這裡檢查）；重播 `ch1_debate`（勝）、`ch2_lose`（敗兩次）與 `ch3_warmfail`（Ch.3 到蒐證），由路線與 `bgmCues`／`flowBgm` 推出預期的（曲子、淡化）順序並印出，比對 `world.bgm` 的順序、每次換曲的指令（cross 一次 play、cut 一次 stop 後 0.2 秒一次 play、靜音一次 stop）、`atrium.music.playing` 跟上、論戰結束音效各播一次（§4.8、§4.10）。
- `uv run tests/check_settings.py`：設定覆蓋層（`tests/settings.atrec`）：標題的離開遊戲與設定、遊戲中 F1／Esc 開啟、Esc／Backspace／遮罩關閉、文字語言與標題共用、大字譯名、headless 時 `res_options` 只有「自動」。

- `uv run tests/check_debate_play.py`：Ch.1／Ch.2 的推薦路線、Ch.2 敗北與重來，以及 Ch.3 的推薦路線（先打贏 Ch.2 取得 G-01，再經熱身、三個場景的蒐證、ref 的 `ch3_board`，對 `ch3_route` 逐回合比對；`tests/play_harness` 的 `debScript` 照 ref 出招）；Ch.3 熱身失誤 3 次（OBS_CH03_01、OBS_CH03_02、OBS_CH03_01：每次的反駁、F001～F004、信任度 2）與失誤 1 次（OBS_CH03_02 後 E03_05：L006～L009、信任度不加），裁決 G5；論戰前後的台詞（`script.cue`）、蒐證的反應台詞、漏證訊息與場景名也在這裡與 `check_case.py` 檢查。

## 7. 已知限制與請求

### 7.1 已知限制

1. ~~調查時不播放 `hotspots.lines`~~：M5b 反應台詞在彈窗內播放（§4.4）。~~鑑定台詞~~：M5c 在鑑定時播放（§4.6）。
2. ~~「理由未定的卡不能連結」與「未選理由的卡不參戰」~~：M4c 照設計修正（§4.5）。
3. 放卡一律接成連續的鏈；不能在同一列內直接移動（先收回再放）；拖曳與自由擺放不做（ui-contracts board 原型簡化）。
4. 刻度歸零時在關閉彈窗後結束（設計：3 秒後自動結束）；`WARN_BOARD_LOCK` 確認、閒置台詞（`ART_IDLE_*`、30 秒）沒做。（「全部調查完畢」的自動確認 M5c 已做，§4.4。）`WARN_INV_END` 與漏證／補撿訊息 M5b 已做（§4.4）。
5. 熱身的本案信任度修正已接上（§4.8）；鑑定在熱身中用掉次數（F5）沒做（熱身不開放鑑定）。
6. 每個調查點最多產出 1 張卡（Ch.1～3 成立，產生器驗證）。
7. Ch.1 板面的亞瑟台詞照用（Ch.1 沒有 SHF_ 版的線索板台詞）。（`area_name` M5b 已寫入場景名。）
8. 同 M2：`sceneKey` 只適用 Ch.1～9；`dateline`、`mast`、`stamp` 沒有資料。
9. 論戰（§4.8）：論戰場景（`steps.scene` S05／S06）中 `script.cue` 為空的台詞是推薦路線的逐字稿，不播放（開場與收尾的台詞 M5b 已在 vn 播放，§4.2）。對決表的推薦（故事模式）、首次大字必定完整播放、印章「落空的那一方」、逆・論破警告沒做；跳過時不播大字。（M5c 已做：尾聲出錯牌的結算台詞、熱身失敗的收尾台詞、對手筆記與敗北回顧、讀對預兆、`st_flags`、`preview_vs`、臨場硬接。）熱身失敗（失誤 3 次）與一次失誤由主遊戲測試（裁決 G5：手牌含兩張不破解的觀察卡，`tests/ch3_warmfail`、`tests/ch3_warmone`）。
11. 對手筆記：回合紀錄與次數文字在寫入當下的語言組好（換語言後舊列不變）；「翻閱時畫面暫停」做成節拍停住（停留時間在關閉後照原本的時刻結算）；名偵探難度不記小動作（沒有難度設定）沒做。
10. 尾聲反撲的揭示台詞用 `cornered` 組（G3 沒有指定組）；脆弱節點沒有文字（只有 `UI_NODE_FRAGILE` 小標）；`src`（來自漏證的節點）恆空（引擎未實作手牌補入，`docs/debate-engine.md` §7.4）。

### 7.2 對 XTAtrium 的請求

1. ~~**`atrium.ui.list` 的多個變動欄位**~~：AT-046 的欄位參照落地（§5.2），組合鍵表已刪。
2. ~~**字串的具名佔位**~~：AT-046 `atrium.textf` 落地。`tools/build_data.py` 不再展開 `<KEY>__<值>` 鍵，改為驗證流圖填的佔位（`TEXTF_KEYS`：每個語言的樣板只能用流圖會填的名字）；UI 專案字串表裡 M4c 留下的展開鍵在同步時刪掉（`ui/bundle/` 要重新 pack 才會跟著少）。M5b 起 `MSG_INV_MISSED`、`MSG_INV_RESCUE`、`WARN_INV_END`（§4.4）、`UI_BOARD_THRESHOLD`（§4.5）、`UI_DEB_PREVIEW`／`UI_DEB_PREVIEW_HACHIKU`（§4.8）也以 `atrium.textf` 填寫。

3. ~~**`atrium.ui.list` 寫不了基本型別的 list port**~~（AT-047 `bare` 落地，`act_enabled`／`act_reason` 已寫入，§4.8）：它一律寫物件陣列；`debate.act_enabled`（`list<bool>`）以 `xt_surface_port_set_text` 寫入時被拒（kInvalidArgument），`act_reason`（`list<string>`）收下物件但顯示不出字。請求：`ui.list` 加「值」模式（例如 `fields` 只有一個欄位且 param `bare: true` 時寫 `[v, …]`）。原型不寫這兩個 port（按鈕不會變灰；按下不可用的行動時確認列說明原因）。
4. ~~**跨圖脈衝晚一 tick**~~：AT-043 查明是派送內重算節點的髒標記錯誤並修正；值與脈衝同 tick 送達（M5a 以探針確認），`debCmd*` 的鎖住已拿掉（§4.8）。

### 7.3 對資料管線的請求（`tools/build_data.py`）

1. 把 §5.1 的欄位收進正式表：`evidence.gradeNum`（或 UI 改吃字串）、`hotspots.typeNum`、`hotspots.sceneBg`、每章的場景表。
2. ~~字串~~：在地化包 2026-11-06 補上 `UI_TAG_SEP`、`SCENE_CH0x_*`、`UI_STAGE_*`、`HS_CH03_01_NOTE_REPORT`、`G-01_DESC`／`G-01_REASON`／`S-01_DESC`、`UI_DEB_NOSOPH_REASON`、`UI_DEB_PREVIEW_HACHIKU`，M5b 已接上。
