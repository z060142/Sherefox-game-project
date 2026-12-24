# UI port 合約

狀態：草案 2026-11-06（M0）。本文件是 UI（`ui/boards/` → `ui/project/`）與流圖（`flows/`）之間的合約；改合約先改本文件，再改板子與流圖。依據：`docs/architecture.md` §1、§2；XTAtrium docs 04 §4.2（端點位址）。

## 共同規則

- 方向以 UI 文件為準：`out` 由 UI 送出，流圖以 `ui#<surface>.<port>` 讀取；`in` 由流圖寫入（`ui#<surface>.<port>` 當邊的終點），UI 以 `bind:` 顯示。
- 流圖不得讀 `in` port、不得寫 `out` port（XTFrame 53 §53.5.4）。
- 值型（number／string／bool）`out` port 只用 `set(<port>, <值>)`：每次 `set` 都會儲存並發出一次 emit（同值也會發），這是 XTFrame 27 §27.13 的設計。event 型 `out` port 只用 `emit(<port>)`。兩者不混用（主線 2026-11-06 裁定；lint `trigger.setThenEmit` 將檢查）。
- 用 `xtframe-view` 量測或截圖時一律加 `--lang zh-TW`（或 `en`）：未指定語言時目前顯示原始鍵名，版面寬度會不同（T-623 修正前）。
- 已知轉換器問題（下一版轉換器修正）：重新 import 時未經編輯器修改的觸發器不會更新（T-618，暫用 `--force`）；置中的 dock 被錨成 `left top`（T-619）。
- 介面上的固定文字一律是字串鍵（`@key`），字串表在 `ui/project/shared/strings/<lang>.csv`（RFC 4180，`key,text`，有標頭列）。
- 板子的行內 `style` 不寫 `var(--token)`，改寫色碼（token 的值）：import 會把兩個以上元素相同的行內樣式合併成 `shared/base.xts` 的共用 class，而 `base.xts` 沒有宣告 token，編譯時警告「var(--x) is undefined」且顏色落回初始值；`<helmet>` 裡的 class 規則照常用 `var()`。另外，UI 的 `.xts` 只宣告它整值用到的 token，若別的 UI 的共用 class 用到某個 token，該 UI 也要至少整值用一次（例如 cutin 為此用了一次 `var(--copper)`）。

## title（標題畫面，1280×720）

| port | 型別 | 方向 | 意義 |
|---|---|---|---|
| `chapter` | number | out | 玩家在目錄欄選了章節：值為章節編號 1、2、3（預設 0 = 尚未選擇）。每次點擊送出一次，同一章重複點擊也會送出。 |
| `lang_toggle` | event | out | 玩家按了語言切換（中文／English）。UI 不自己切換語言，只送出事件。 |
| `lang_en` | bool | in | 目前語言是否為英文：`true` 時切換鈕的「English」反白，`false` 時「中文」反白（預設 `false`）。 |
| `ended` | bool | in | 「待續」結尾卡：`true` 時整個標題畫面被結尾卡蓋住（流圖在 Ch.4 預告報紙之後顯示 title 並設為 `true`）；預設 `false`。 |
| `end_dismiss` | event | out | 玩家在結尾卡上點一下或按 Enter／Space：要求關掉結尾卡。UI 不自己關，流圖把 `ended` 設回 `false`。 |

流圖側（`flows/main.xtflow`）：

| 來源 | 去向 | 說明 |
|---|---|---|
| `ui#title.chapter` | 步驟執行器 | 跳到該章 `steps` 的第一列（idx 0）。`world.chapter`（number，`game.json` 宣告，初始 0）＝**目前步驟所屬的章**（`steps.chapter`），由 `main` 寫入；開始時與所選章相同，之後隨步驟前進（Ch.3 末尾的最終報紙與 `end` 仍是 3）。見 `docs/flows.md` §2、§4.1。 |
| `ui#title.lang_toggle` | 語言切換 | 翻轉 `main` 的 `lang` 狀態，寫入 `world.language`（zh-TW ↔ en）；`lang_en` 由 `lang` 推出。`world.language` 被外部寫入（`--lang`）時狀態跟著它。 |
| `ui#title.end_dismiss` | 結尾卡 | `main` 把 `ui#title.ended` 設回 `false`（步驟仍是 `end`，標題與目錄照常顯示，選章即重新開始）；再次進入 `end` 步驟時結尾卡重新出現。 |

UI 側實作（板子 `ui/boards/project/Title.dc.html`）：

- **目錄欄**：每章一個可聚焦的 `<div class="entry">`（`btn-ch1`～`btn-ch3`，`tabindex="0"`，Enter／Space 由預設的鍵盤啟用觸發點擊），內含兩個元素：`Ch.n`（純文字、兩種語言相同，銅色小字）與 `@CHAP_0n_TITLE`（章名）。字串表沒有 `UI_CHAP_NO`（只有含 `{n}`／`{chapterTitle}` 佔位的 `UI_CHAPTER_CARD`），UI 無法填佔位，所以章號寫成字面。不用 `<button>`：按鈕裡放兩個子元素會被折成一段 rich text，子元素上的 `@key` 不會解析。點擊 → `set(chapter, n)`。
- **結尾卡（`ended`）**：`#end-card` 以 `bind:display="ended"` 蓋住整個畫面（報頭圖、粗細雙線、大字 `UI_TO_BE_CONTINUED`、下方小字 `UI_TITLE_LOGO`），吃掉所有點擊（目錄與語言切換都按不到）；`ended` 變更時播 `end-in`（500 ms 淡入，大字由 1.12 倍縮入）並取得焦點（`tabindex="0"`、`focus()`）。在卡上點一下（`click:emit(end_dismiss)`；Enter／Space 由預設的鍵盤啟用觸發同一個點擊）→ `end_dismiss`；卡片本身不關，等流圖把 `ended` 設回 `false`。

字串鍵：`UI_PAPER_MAST`、`UI_TITLE_KICKER`、`UI_TITLE_LANG`、`UI_TITLE_LANG_ZH`、`UI_TITLE_LANG_EN`、`UI_TITLE_LEAD`、`UI_TITLE_LOGO`、`UI_TITLE_SUB`、`UI_TITLE_CONTENTS`、`CHAP_01_TITLE`、`CHAP_02_TITLE`、`CHAP_03_TITLE`、`UI_TO_BE_CONTINUED`。`UI_TITLE_CH1`～`UI_TITLE_CH3` 已退役，並自 `ui/project/shared/strings/<lang>.csv` 移除。

## vn（日常、事件、劇情對白，1280×720）

依據：系統規格 §4.2「SCR_DAILY／SCR_EVENT」、美術風格 §五「日常與事件」。顯示文字全部由流圖以 `atrium.text` 解好後寫入 string port；UI 只負責排版與演出。

| port | 型別 | 方向 | 意義 |
|---|---|---|---|
| `bg` | string | in | 背景 id（`office_night`、`office_day`、`kitchen_morning`、`clockshop`、`dock_fog`、`barge_deck`、`boiler_room`…；空字串＝純色新聞紙底）。未知 id 顯示純色底。 |
| `slot_l`、`slot_c`、`slot_r` | string | in | 三個立繪位置的角色 id（`sherefox`、`arthur`、`baskerville`、`victor`、`wolfhart`、`valet`、`partner`…；空字串＝無人）。 |
| `focus` | number | in | 正在說話的位置：0 無（旁白）、1 左、2 中、3 右；說話者亮、其餘變暗。 |
| `speaker` | string | in | 名牌文字（已在地化）；空字串時隱藏名牌。 |
| `line` | string | in | 對白內文（已在地化，含舞台指示的括號）。 |
| `line_seq` | number | in | 每換一行 +1；UI 以它重播文字出現的演出（同一句重送也會重播）。 |
| `style` | number | in | 0 一般對白、1 亞瑟筆記旁白（手寫筆記字體）、2 系統訊息。 |
| `choice_count` | number | in | 0～4，目前顯示的選項數；> 0 時對白框下方豎排顯示選項，且 `advance` 不送出。 |
| `choice1`～`choice4` | string | in | 選項文字（已在地化）。 |
| `choice_locked1`～`choice_locked4` | bool | in | 該選項是劇情證物解鎖的隱藏選項（帶銅製鑰匙圖示）。 |
| `trust` | number | in | 警督信任度 0～5；−1 隱藏警徽列（Ch.3 前）。 |
| `chapter_title` | string | in | 右上角章節名稱（已在地化）。 |
| `advance` | event | out | 推進到下一句（點擊對白區、Enter／空白）。選項顯示中不送出。 |
| `choose` | number | out | 玩家選了第幾個選項（1～4）。 |
| `auto` | event | out | 切換自動播放。 |
| `skip` | event | out | 切換快轉。 |
| `log` | event | out | 開啟對話紀錄（原型可先不實作畫面，只送事件）。 |

UI 側實作（板子 `ui/boards/project/Vn.dc.html`）：

- **背景切換**：每個已知背景 id 各有一張 `<img id="bg-<id>">`，以 `bind:display="bg | eq('<id>')"` 只顯示相符的那一張；其他值（含空字串、未知 id）全部隱藏，露出新聞紙底色（下方墨色漸層也一併隱藏）。`bg` 變更時播 `bg-in`（360 ms 淡入）。已知 id：`office_night`、`office_day`、`kitchen_morning`、`clockshop`、`dock_fog`、`barge_deck`、`boiler_room`、`debate`；圖檔 `ui/boards/_blob/bg_<id>.jpg`（2560×1440 JPEG，品質 90，由 1672×941 原圖以 Lanczos 放大，供 2× 渲染；版面仍以 `.bg-art` 的 100%／`cover` 畫在 1280×720 邏輯框；來源見 `_blob/bg_README.md`）。
- **立繪切換**：三個位置（`slot-l`、`slot-c`、`slot-r`）各有一組 `<img id="ch-<位置>-<id>">`，每個已知角色 id 一張去背圖，以 `bind:display="slot_x | eq('<id>')"` 只顯示相符的一張，未知或空 id 什麼都不畫（三組引用同一批圖檔，打包時去重）。位置元素綁 `class.dim = focus | ne(n)`（左 1、中 2、右 3）與 `class.narr = focus | eq(0)`：`.dim` 且非 `.narr` 時套色彩調整（亮度 −0.14、飽和度 −0.5，220 ms 過渡）；`focus` 0 時三人都不變暗。`slot_x` 變更時播 `ink-in-<位置>`（420 ms 淡入）。疊放順序：中在最下，左、右在上。不用符號：XTAtrium 會把符號實例內的每個元素（路徑 id 帶 `/`）登記成 `ui.vn.<id>.<事件>` 訊號而對每個發出「not a valid signal name」警告（一個 vn 畫面 225 行）。已知 id：`sherefox`、`arthur`、`baskerville`、`victor`、`wolfhart`、`valet`（Ch.2 費奇）、`partner`（Ch.3 皮爾斯）；圖檔 `ui/boards/_blob/char_<id>.png`（1024×1536 原圖，畫在 `.ch-art` 的 440×660 邏輯框，`contain`；來源見 `_blob/char_README.md`）。
- v2 示範關卡 D01（4.3）：背景 `d01_parlour`（`bg_d01_parlour.jpg`，靈堂，S07 的前後）。
- v2 示範關卡 D01（M4a）：背景 `d01_hall`（`bg_d01_hall.jpg`，與 d1inv／d1carry 共用）；角色 `landlady`（`char_landlady.png`，設計 repo `images/d01/landlady.png`）、`mrs_hyde`、`briggs`、`cedric_composed`（與 d1inv／d1debate 共用的圖檔）。
- 新增背景或角色：在板子多加一張 `<img>`（同樣的 `eq` 綁定）並重新 import；流圖與合約不變。圖檔一律平放在 `_blob/` 下，因為 `xtframe-import` 的 blob id 只能是單一檔名（`/_blob/<file>`），不能有子目錄。
- **文字演出**：`line_seq` 每次變更（及畫面顯示時）播 `reveal`：整句 260 ms 淡入並上移 6 px。逐字顯示（`text-reveal`）目前寫不進板子：轉換器把 `text-reveal` 當成樣式子集外的屬性丟掉。
- **style**：0 一般（新聞紙底、雙線頂線）；1 亞瑟筆記（`.note`：舊紙底、銅色頂線、橫格線、銅色左邊線；只有 NotoSansTC Regular 一種中文字面，所以用 `skewX(-6deg)` 模擬手寫斜度，英文同樣斜排）；2 系統訊息（`.sys`：深墨底、新聞紙色字、置中）。
- **選項**：`choice_count` > 0 時選項豎排在對白下方，對白框以底邊錨定、向上長高；第 n 個選項在 `choice_count` ≥ n 時顯示，`choice_lockedn` 為真時帶銅製鑰匙圖示並改銅色框字。
- **輸入**：左鍵點場景或對白框、Enter、Space → `advance`（只在 `choice_count` = 0 時）；點選項或數字鍵 1～4 → `set(choose, n)`（n ≤ `choice_count`）；快捷列（對白框右上的三個頁籤）點擊 → `auto`／`skip`／`log`；A → `auto`，Backspace → `log`。鍵盤觸發需要 UI 根元素持有焦點：根元素有 `tabindex="0" autofocus`，`key-activation="none"`。
- **其他**：`speaker` 空字串時隱藏名牌；`chapter_title` 空字串時隱藏章節頁籤；`trust` −1 時隱藏警徽列，0～5 時五枚警徽中前 `trust` 枚填銅色。
- 未做（合約沒有對應 port 或屬宿主行為）：獸耳族名牌角落小圖示、右鍵隱藏介面、Ctrl 長按快轉、滾輪開紀錄。

字串鍵：`BTN_AUTO`、`BTN_FAST`、`BTN_LOG`。

## paper（報紙：開場頭版、轉場報紙，1280×720）

依據：系統規格 §3.3、§4.2「SCR_PAPER」、美術風格 §四、§五。

| port | 型別 | 方向 | 意義 |
|---|---|---|---|
| `page` | number | in | 1 頭版、2 第二版與側欄。 |
| `mast` | number | in | 報頭版本：0 平常版、1 號外版、2 滲透版（Ch.8 後；原型只用 0）。 |
| `dateline` | string | in | 日期線（例「1887 年 10 月 14 日・濃霧　每份一便士」）。v1 的報紙空白；D01 的兩份報紙是 `NEWS_D01_DATELINE`（E5）。 |
| `headline` | string | in | 頭條。 |
| `subhead` | string | in | 副標。 |
| `body` | string | in | 頭版內文。 |
| `page2_head`、`page2_body` | string | in | 第二版標題與內文（下一案的引子）。 |
| `side` | string | in | 側欄短訊（城市短訊）。 |
| `ad` | string | in | 廣告欄。 |
| `stamp` | number | in | 頁面印章：0 無、1 結案、2 更正（敗北）。 |
| `picture` | string | in | 頭版鋼版畫 id（`ch01`～`ch04` → `paper_ch0x.jpg`；空字串＝無圖，內文改排五欄）。版面（設計 session 2026-11-06 核准）：頭條 → 鋼版畫橫跨 3 欄 ＋ 導言 2 欄 → 「側欄・上一案結果」條。 |
| `result_head`、`result_sub` | string | in | 「側欄・上一案結果」條的標題與副標（NEWS_xx_WIN／NOTO／LOSE）；空字串隱藏該條（Ch.1）。 |
| `next` | event | out | 翻頁／看完（左鍵、Enter、→）。 |
| `prev` | event | out | 回上一頁（←）。 |

UI 側實作（板子 `ui/boards/project/Paper.dc.html`）：

- **page**：1 顯示頭版（`#p1`），2 顯示第二版（`#p2`），其他值兩頁都不顯示；變更時播 `flip`（280 ms 淡入並右移收回）。頁尾中央的頁碼直接顯示 `page`。
- **頭版**：報頭圖（與 title 共用同一檔）居中，左右耳框；雙線；`dateline` 置中；`headline` 大標最多兩行（中文 52 px、英文 40 px，以 `:lang(en)` 切換），放在 124 px 高的 flex 框裡垂直置中（一行的頭條不會在下方留白），顯示與變更時播 `intro`（活字落下）。
- **有圖（`picture` 非空）**：頭條下一列：左側鋼版畫框橫跨 3 欄（700 px 寬，`object-fit: cover`，1536×1024 原圖上下會裁掉一些），右側 2 欄先放 `subhead`（斜體，最多三行，在 72 px 高的框裡垂直置中），細線下是導言兩欄（下述位移法）。已知 id：`ch01`～`ch04` → `_blob/paper_ch0x.jpg`（每個 id 一張 `<img>`，`bind:display="picture | eq('ch0x')"`）；未知 id 只畫空框。
- **無圖（`picture` 空字串）**：`subhead` 置中橫跨全頁（兩行），其下內文五欄。
- **多欄內文的做法**：每欄各放一份同樣綁 `body` 的文字，欄寬相同所以斷行相同；第 k 欄把文字往上位移 (k−1) × 欄高，外層 `overflow: hidden`，看起來就是同一段文字逐欄接下去。欄寬 216 px（約 14 個中文字），欄高在有「上一案結果」條時 198 px（9 行）、沒有時 264 px（12 行）。有圖時只有兩欄（中文約 250 字），無圖時五欄。英文的有圖導言用較小的內文字（設計 session 2026-11-06 核准）：`:lang(en) #lead-col-1-text`／`#lead-col-2-text` 13 px、行高 16.5 px（198 px＝12 行、264 px＝16 行，位移量不變），Ch.1～4 開場內文（473～677 字元）都排得下；中文維持 15／22 px。超出的部分被截掉。第二版內文三欄同法（250 px 寬、462 px 高）。
- **側欄・上一案結果（`result_head`、`result_sub`）**：頁尾線上方一條舊紙底、上粗下細框線的橫條：左端深墨底標籤 `UI_PAPER_PREV_CASE`（UI-only 鍵「上一案結果」），右側 `result_head`（粗體一行）與 `result_sub`（斜體一行，空字串隱藏；兩行在條內垂直置中）。`result_head` 空字串時整條隱藏，同時 `#p1` 帶上 `class.tall`（`bind:class.tall="result_head | eq('')"`）：鋼版畫框與各欄改用較高的尺寸，位移量跟著換（`<helmet>` 的 `.tall #…` 規則，進 `<layout>`），頁面一直排到頁尾。
- **mast**：0 平常版（左耳「倫敦提燈報」、右耳「頭版」；英文的耳框字 `:lang(en) .ear-text` 改 17 px、字距 1 px、不換行，「The London Lantern」排成一行）；1 號外（兩耳改為銅底「號外」）；2 滲透版（報頭粗線改狼影紫 `#3b2a4a`；token 表尚無此色）。
- **第二版**：頁眉（左「第二版」、中報名、右 `dateline`）；`page2_head` 非空時是標題與三欄 `page2_body`，右側欄「城市短訊」（`side`）與「廣告」雙框（`ad`）。`page2_head` 空字串時（原型的轉場報紙都沒有第二版文章：`papers.page2HeadKey` 全空白）`#p2` 帶上 `class.wide`：文章區隱藏，城市短訊（左 680 px，頭條字體 30 px 粗體）與廣告（右 456 px，28 px）展開占滿整頁，中間一道直線。
- **stamp**：1 結案、2 更正；朱紅印章（雙框、旋轉 −9°）疊在畫面左下（有圖時蓋在鋼版畫上），兩頁都顯示；變更時播 `stamp-in`（180 ms 蓋印）。
- **輸入**：左鍵（畫面任一處）、Enter、Space、→、PageDown → `next`；←、PageUp → `prev`。鍵盤同 vn，根元素持有焦點。
- **預設值**（截圖用）：Ch.2 開場（`CH02_OPEN`：`HEAD_CH02`、`HEAD_CH02_SUB`、`SCR_CH02_S01_L003`、`NEWS_SIDE_01`），`picture` = `ch02`，上一案結果條是 Ch.1 的 `NEWS_01_END`（板子預設沒有副標；在地化包 2026-11-06 起 `NEWS_01_END_SUB` 是它的副標，流圖會送出），第二版沒有文章（展開版）。
- 已知落差：「收入剪報簿」提示（系統規格 §4.2）沒有對應 port，未做。

字串鍵：`UI_PAPER_MAST`、`UI_PAPER_PAGE1`、`UI_PAPER_PAGE2`、`UI_PAPER_SIDE`、`UI_PAPER_ADS`、`UI_PAPER_EXTRA`、`UI_PAPER_STAMP_CLOSED`、`UI_PAPER_STAMP_FIX`、`UI_PAPER_PREV_CASE`（新增，UI-only）。

## investigate（蒐證，1280×720）

依據：系統規格 §1、§4.2「SCR_INV」、美術風格 §五「蒐證」。調查點清單由流圖以 `atrium.ui.list` 寫入（XTAtrium 08 §8.4：來源為集合 `spotsHere`〔map：調查點 id → 狀態〕，其他欄位以欄位參照 `table:flowSpot[id].*` 取得，AT-046；`docs/flows.md` §5.2）。

| port | 型別 | 方向 | 意義 |
|---|---|---|---|
| `bg` | string | in | 目前區域的背景 id（同 vn）。 |
| `area_name` | string | in | 區域／場景名稱（已在地化；`SCENE_CH0x_*`）。 |
| `nav_prev`、`nav_next` | bool | in | 左右箭頭是否可用（Ch.3 的三個場景以此切換）。 |
| `spots` | list<struct{id: string, name: string, x: number, y: number, w: number, h: number, type: number, state: number}> | in | 本區調查點。`type`：0 檢視、1 證物、2 證詞、3 機關、4 鎖定；`state`：0 未調查、1 已調查（灰色）、2 不可用（鎖定）。座標為 1280×720 畫面上的矩形。 |
| `ticks`、`ticks_max` | number | in | 懷錶刻度（剩餘／總數）；`ticks_max` 0 表示不限（Ch.1）。剩 3 格以下時懷錶轉紅（UI 自行判斷）。 |
| `appraise_left` | number | in | 鑑定剩餘次數；−1 隱藏鑑定箱（Ch.1）。 |
| `trust` | number | in | 警徽信任度 0～5；−1 隱藏。 |
| `book_new` | number | in | 證物冊新取得數（紅點）；0 不顯示。 |
| `can_end` | bool | in | 「結束蒐證」可按（必需證物已齊）。 |
| `hint` | string | in | 亞瑟（Ch.1 為 Sherefox 自言自語）的提示氣泡文字；空字串隱藏。 |
| `hint_seq` | number | in | 每換一則提示 +1，重播氣泡。 |
| `popup_kind` | number | in | 0 無、1 情報文字、2 取得證物卡、3 取得證詞卡、4 訊息（結束蒐證時的漏證張數、亞瑟補撿；只有內文）。 |
| `popup_title`、`popup_body` | string | in | 彈窗標題（卡名）與內文（情報、證物說明或訊息）。 |
| `popup_speaker`、`popup_line` | string | in | 內文下方的一句台詞（調查點的反應台詞、補撿時亞瑟的 `ART_RESCUE`）與說話者名牌（已在地化）；`popup_line` 空字串時隱藏台詞列，`popup_speaker` 空字串時（旁白）隱藏名牌。 |
| `popup_line_seq` | number | in | 每換一句台詞（含新彈窗的第一句）+1，重播台詞列的淡入。 |
| `popup_more` | bool | in | 這一句之後還有台詞：點一下（`dismiss`）由流圖換下一句、彈窗不關；false 時那一下關閉彈窗（卡片先飛向證物冊）。 |
| `popup_grade` | number | in | 取得卡片時的等級框：0 一般、1 關鍵、2 劇情、3 黃金、4 替代。 |
| `popup_seq` | number | in | 每開一次彈窗 +1。 |
| `spot` | string | out | 玩家點了哪個調查點（id）；彈窗開著時不送出。 |
| `nav` | number | out | −1 往左、+1 往右切換區域。 |
| `dismiss` | event | out | 點彈窗：還有台詞時換下一句，否則關閉（流圖判斷）。 |
| `book` | event | out | 開證物冊。 |
| `ask_hint` | event | out | 點亞瑟頭像要一句提示。 |
| `end` | event | out | 結束蒐證（只在 `can_end` 為 true 時送出）。第一次按下時流圖只在 `hint` 顯示確認（`WARN_INV_END`），再按一次才結束（`docs/flows.md` §4.4）。 |

UI 側實作（板子 `ui/boards/project/Investigate.dc.html`）：

- **場景與調查點同一個框**：背景（同 vn 的 `bg-<id>` 圖組與 `eq` 綁定、`bg-in` 淡入）與調查點清單放在同一個 1280×720 的 `#scene` 裡，以 `left: calc(50% - 640px); top: calc(50% - 360px)` 置中、不滿版；寬螢幕兩側露出深墨底。這樣 `spots` 的矩形永遠對得上畫面（滿版 `cover` 會依螢幕比例縮放裁切背景，矩形就偏了）。用 `calc` 而不用 `data-xt-anchor="center"`：後者被錨成 `left top`（T-619）。
- **調查點**：`<repeat port="spots">`，每筆一個 `#spot`，以 `translate-x／-y = item(x)／item(y)`、`width／height = item(w)／item(h) | range(0, 1280／720, 0px, 1280px／720px)` 放到矩形上；本身透明。滑鼠移上去才出現：鉛筆圈（兩道略錯開的橢圓框線＋燈火金微光）、類型圖示圓章（`type` 0～4：放大鏡、齒輪、對話框、鑰匙、封條）與名稱條（`item(name)`）。`state` 1（已調查）：常駐淡灰圈與去色圖示，右下角加勾；`state` 2（不可用）：常駐朱紅框的圖示。點擊 → `set(spot, item(id))`，`popup_kind` ≠ 0 時不送。
- **圖示一律是 PNG**（`_blob/ico_*.png`，44×44，由 SVG 轉出，見 `_blob/bg_README.md`）：XTFrame 0.15.0 不畫 `<repeat>` 範本裡的行內 `<svg>`（圖片照常）。範本裡的 `@key` 文字也不會在地化（顯示鍵名），所以清單項目內不放固定文字（「已調查」改用勾號表示）。
- **左上**：小標 `UI_INV_KICKER`；蒸汽懷錶（`ticks_max` > 0：指針轉到 `ticks／ticks_max` 的比例、右側「剩餘／總數」；`ticks_max` 0：不畫指針，顯示 `UI_INV_TICKS_FREE`）；`ticks` ≤ 3 且 `ticks_max` > 0 時錶殼與數字換朱紅（兩組 SVG 以 class 切換）。下一行鑑定箱＋`UI_INV_APPR`＋「×`appraise_left`」，−1 時整行隱藏。
- **上方中央**：區域名稱牌，左右箭頭；`nav_prev／nav_next` 為 false 時箭頭變淡且點擊不送。點擊或 Q／E → `set(nav, -1／1)`。
- **右上**：警徽列，同 vn（`trust` −1 隱藏）。
- **左下**：亞瑟頭像（`char_arthur.png` 裁頭部）點擊 → `emit(ask_hint)`；提示氣泡 `hint` 空字串隱藏，`hint_seq` 變更時播 `hint-in`。
- **右下**：`BTN_MENU_EVIDENCE`（`book_new` > 0 時右上角紅點顯示數字）→ `emit(book)`；`BTN_INV_END`，`can_end` 為 false 時灰色且點擊不送。
- **彈窗**：`popup_kind` > 0 時全畫面墨色遮罩（吃掉所有點擊）。1：新聞紙情報卡（小標 `UI_POINT_LOOK`、`popup_title`、`popup_body`），點任一處 → `emit(dismiss)`。2／3（`popup_kind | between(2, 3)`）：剪報卡，等級框色依 `popup_grade`（0 黃銅、1 銀、2 舊紙＋深墨框＋朱紅「私人收藏」印 `UI_EVBOOK_TAB_PLOT`、3 金框＋金光、4 破損黃銅＝虛線框舊紙），小標為等級名 `UI_GRADE_*`（3 證詞卡改 `UI_POINT_TALK`）；點任一處：`popup_more` 為 true 時直接 `emit(dismiss)`（換下一句），false 時先播 `fly`（420 ms，卡片縮小飛向證物冊按鈕）再 `emit(dismiss)`。4：訊息紙條（上下雙線之間置中的粗體 `popup_body`），點任一處 → `emit(dismiss)`。三種卡的內文下方都有台詞列（舊紙底、銅色左線：銅色小字 `popup_speaker`＋`popup_line`；`popup_line` 空字串隱藏），`popup_line_seq` 變更時播 `*-line-in`（260 ms 淡入上移）。`popup_seq` 與 `popup_kind` 變更時各卡播 `pop-in`／`msg-in`（剪報卡先 `stop(fly)`：流圖在 `popup_seq` 之後一 tick 才開窗，卡片原本會停在上一張飛走的終點而看不見，M5b 修正）。Esc／Enter／Space → `emit(dismiss)`（不播飛入）。
- **鍵盤**（根元素持有焦點，同 vn）：Q／E 切區域、Tab 證物冊、F 結束蒐證（`can_end` 時）、Esc／Enter／Space 關彈窗。
- **預設值**（截圖用）：Ch.1 事務所廚房、6 個調查點（布丁盤已調查）、刻度不限、鑑定 2、證物冊紅點 1、Sherefox 自言自語 `SHF_C1_IDLE`；彈窗內容預設為「空空的布丁盤」，但 `popup_kind` 預設 0（不開窗）。
- 未做（合約沒有對應 port）：區域箭頭的封條狀態圖示、「調查點常亮」輔助選項與 Shift 顯示全部調查點、案件筆記按鈕、外地章「無警方支援」灰色徽章（合約以 `trust` −1 隱藏）、亞瑟／Sherefox 頭像切換（Ch.1 提示是 Sherefox 自言自語，頭像仍是亞瑟）、場景平移、刻度剩 3 格的提示音。

字串鍵：`UI_INV_KICKER`（新增）、`UI_INV_TICKS_FREE`、`UI_INV_APPR`（新增）、`UI_POINT_LOOK`、`UI_POINT_TALK`、`UI_GRADE_NORMAL`、`UI_GRADE_KEY`、`UI_GRADE_PLOT`、`UI_GRADE_GOLDEN`、`UI_GRADE_SUB`、`UI_EVBOOK_TAB_PLOT`、`BTN_MENU_EVIDENCE`、`BTN_INV_END`、`BTN_CLOSE`。新增的鍵只在 `ui/project/shared/strings/<lang>.csv`，尚未進根目錄 `strings/`。

## board（線索板，1280×720）

依據：系統規格 §2、§4.2「SCR_BOARD」、美術風格 §五「線索板」。

**原型簡化**：推理鏈本來就是一直線、最多 5 張、最多 3 條、板上最多 15 張，所以板面直接做成「3 條鏈 × 5 格」的軟木板：卡片放進某條鏈的某一格，與同鏈左右相鄰的卡自動相連，連結的類型（實證／詭辯／無效）由流圖判定後寫回。不做自由擺放與任意拉線；規則與設計文件相同。

| port | 型別 | 方向 | 意義 |
|---|---|---|---|
| `drawer` | list<struct{id: string, name: string, grade: number, appraised: bool, reason_set: bool, placed: bool}> | in | 證物抽屜：本案可參戰的卡（含本章可用的黃金線索、替代證物）。 |
| `slots` | list<struct{chain: number, pos: number, id: string, name: string, grade: number}> | in | 板面 15 格（chain 0～2、pos 0～4）；`id` 空字串＝空格。 |
| `links` | list<struct{chain: number, pos: number, kind: number}> | in | 每條鏈第 pos 與 pos+1 格之間的連結：0 無、1 實證、2 詭辯、3 無效（紅色火花，該卡會被彈回）、4 含黃金線索的實證。 |
| `chain_info` | list<struct{chain: number, cards: number, solid: number, soph: number, dmg: number}> | in | 推理鏈列表的銅牌：張數、實證數、詭辯數、預估傷害。 |
| `sel_id` | string | in | 詳情面板顯示的卡；空字串隱藏面板。 |
| `sel_name`、`sel_desc` | string | in | 卡名、說明（已在地化）。 |
| `sel_tags` | string | in | 已揭露標籤的顯示文字（以 `UI_TAG_SEP` 連接：「・」／「, 」）；未鑑定的顯示「？」。 |
| `sel_grade` | number | in | 等級（同 investigate）。 |
| `sel_reason1`～`sel_reason3` | string | in | 三個歸類理由（已在地化）；黃金線索時只有 1。 |
| `sel_reason` | number | in | 已選的理由 0（未定）～3。 |
| `sel_fixed` | bool | in | 理由已固定（黃金線索）。 |
| `sel_can_appraise` | bool | in | 「交給亞瑟」可按。 |
| `appraise_left` | number | in | 鑑定剩餘次數。 |
| `opponent_name`、`threshold_text` | string | in | 左上對手與類型、上方論破門檻提示（已在地化；`UI_BOARD_THRESHOLD`「{stage}論破：{condition}」）。 |
| `remark` | string | in | 亞瑟的一句話（拉出詭辯時皺眉、首次實證、無效連結等）；空字串隱藏。 |
| `remark_seq` | number | in | 每換一句 +1。 |
| `select` | string | out | 點了抽屜或板上的某張卡（id）。 |
| `place` | number | out | 把選中的卡放進格子：值 = chain × 5 + pos（0～14）。 |
| `unplace` | string | out | 把板上的卡收回抽屜（id）。 |
| `reason` | number | out | 為選中的卡選理由 1～3。 |
| `appraise` | event | out | 把選中的卡交給亞瑟鑑定。 |
| `to_debate` | event | out | 進入論戰（確認流程由流圖以 vn 系統訊息或彈窗處理）。 |

UI 側實作（板子 `ui/boards/project/Board.dc.html`）：

- **整張板是一個 1280×720 的 `#sheet`**，以 `calc(50% - 640px)` 置中，不同比例時整體不散開。
- **頂列**：小標 `UI_BOARD_TITLE`、`UI_BOARD_OPPONENT`＋`opponent_name`；`threshold_text`（舊紙底、朱紅左線，最多兩行）；鑑定箱＋「×`appraise_left`」；`BTN_TO_DEBATE` → `emit(to_debate)`（Enter 同）。
- **左：證物抽屜**：`<repeat port="drawer">`，每筆一條剪報：左緣等級色條、卡名（兩行）、`appraised` 為 false 時朱紅「?」、`reason_set` 時打勾、`placed` 時釘針圖示並變淡；`item(id) | eq(sel_id)` 時反白。點擊 → `set(select, item(id))`。列表 476 px 高、可捲動（約 8 筆可見）。下方圖例：`UI_BOARD_LINK_SOLID`、`UI_BOARD_LINK_SOPH`、`UI_BOARD_LINK_INVALID`（新增）。
- **中：軟木板**（`_blob/ui_cork.jpg` 平鋪、銅框）3 列 × 5 格，列首 I／II／III。15 個空格框是固定元素，點擊 → `set(place, chain × 5 + pos)`（常數 0～14）。剪報卡是 `<repeat port="slots">`，以 `translate = item(pos) × 132 + 40、item(chain) × 140 + 18` 放到格上，`id` 空字串不畫；卡頂朱紅圖釘、等級色條（一般黃銅、關鍵銀、黃金金框＋金光、替代虛線框舊紙）、卡名四行；選中時朱紅外框。左鍵 → `set(select, item(id))`，右鍵 → `set(unplace, item(id))`；Delete → `set(unplace, sel_id)`（`sel_id` 非空時）。
- **連結**：`<repeat port="links">`，每筆畫在第 pos 與 pos+1 格的圖釘之間（畫在卡片之上、不吃點擊）：1 朱紅線（紅線）、2 鉛筆虛線＋中點裂紋齒輪（弱點）、3 剪刀（無效）、4 金線＋中點星（鏈外事實）、0 不畫。
- **下：推理鏈銅牌**：三塊固定的牌子，第 k 塊讀 `chain_info | item(k)`（**假設流圖依 chain 0、1、2 的順序送三筆**），顯示 `UI_BOARD_CHAIN_NO`＋I／II／III、`UI_BOARD_DMG`＋`dmg`（四捨五入）、`cards`＋`UI_BOARD_CARDS`、`UI_BOARD_SOLID`＋`solid`、`UI_BOARD_SOPH`＋`soph`；`cards` < 2 時改顯示 `UI_BOARD_CHAIN_EMPTY` 並變淡。用固定牌子而不用清單，是因為清單範本內的 `@key` 不會在地化。
- **右：詳情面板**（`sel_id` 空字串隱藏）：等級小標 `UI_GRADE_*`（依 `sel_grade`）、頂端等級色條、`sel_name`、`sel_tags`、`sel_desc`（四行）、`UI_BOARD_REASON`；`sel_reason` 0 時顯示 `UI_BOARD_REASON_NONE`，`sel_fixed` 時顯示 `UI_BOARD_REASON_FIXED`；三個理由列（`sel_reasonN` 空字串時該列隱藏，所以黃金線索只剩一列），選中的列深墨底、朱紅圓點；點擊 → `set(reason, n)`，`sel_fixed` 時不送。`BTN_APPRAISE` → `emit(appraise)`，`sel_can_appraise` 為 false 時灰色且不送。
- **亞瑟的一句話**：軟木板底部，頭像＋氣泡（兩行），`remark` 空字串隱藏，`remark_seq` 變更時播 `remark-in`。
- **預設值**（截圖用）：Ch.2，抽屜 7 張（E02_01～E02_07，其中 6 張已上板；任務單寫「抽屜 5 張」與兩條鏈共 6 張衝突，取「抽屜列出全部可參戰卡」），鏈 I：E02_03→E02_02→E02_04→E02_05（三條實證），鏈 II：E02_06→E02_01（詭辯：E02_01 選了錯誤理由「老闆私藏的稀有零件」），詳情面板為 E02_01，亞瑟台詞 `ART_SOPH_2`。
- 未做（合約沒有對應 port 或屬拖曳）：拖曳放卡與拖曳拉線、平移縮放、抽屜分頁、對手類型圖示與 `UI_TYPE_*` 滑鼠提示、五大標籤圖示、強攻／醜聞／動機圖示、已鑑定鋼印、推理輔助金齒輪、無效連結的火花動畫與卡片彈回演出、改理由時連結閃爍、1～3 選鏈。

字串鍵：`UI_BOARD_TITLE`、`UI_BOARD_OPPONENT`（新增）、`UI_BOARD_DRAWER`、`UI_BOARD_LINK_SOLID`、`UI_BOARD_LINK_SOPH`、`UI_BOARD_LINK_INVALID`（新增）、`UI_BOARD_CHAIN_NO`（新增）、`UI_BOARD_CARDS`（新增）、`UI_BOARD_SOLID`（新增）、`UI_BOARD_SOPH`（新增）、`UI_BOARD_DMG`（新增）、`UI_BOARD_CHAIN_EMPTY`、`UI_BOARD_REASON`、`UI_BOARD_REASON_NONE`、`UI_BOARD_REASON_FIXED`、`UI_GRADE_*`、`BTN_APPRAISE`、`BTN_TO_DEBATE`。

## debate（熱身、布丁論戰、主論戰，1280×720）

依據：系統規格 §4.4、附錄 A、美術風格 §五「論戰」（號外版型：對手主張以頭條字體排成節點，四個行動是鉛字塊，主導權是蒸汽壓力錶，預兆在「小道消息」欄）。規則全部在流圖；UI 只顯示狀態、收集選擇、播放揭示演出。數字與文字都由流圖算好、在地化後寫入。

**模式與對手**

| port | 型別 | 方向 | 意義 |
|---|---|---|---|
| `mode` | number | in | 0 主論戰、1 熱身（只開放反駁，無壓力錶）、2 Ch.1 布丁論戰（無壓力錶，顯示矛盾計數）。 |
| `opp_char` | string | in | 對手立繪 id（同 vn）；`me_char` 固定 `sherefox`。 |
| `opp_name`、`opp_type` | string | in | 對手名牌與類型（犯人／庇護者…，已在地化）。 |
| `hp_me`、`hp_me_max`、`hp_opp`、`hp_opp_max` | number | in | 壓力錶（主導權）；`mode` ≠ 0 時隱藏。數值可含小數，顯示時 UI 去掉多餘的 0（例 52.5）。 |
| `counter_text` | string | in | Ch.1 的「矛盾 n／2　剩 r 回合」或熱身的「失誤 n／3」；空字串隱藏。 |
| `round_text` | string | in | 「第 n 回合」。 |

**對手主張鏈與預兆**

| port | 型別 | 方向 | 意義 |
|---|---|---|---|
| `nodes` | list<struct{id: string, text: string, state: number, src: string}> | in | 主張節點（上方一排，最多 5）。`state`：0 一般、1 亮起、2 脆弱、3 第二說詞（紫框）、4 粉碎中（播放碎裂後由流圖移除）；`src` 非空時角落顯示「來自：你漏掉的證物」。 |
| `claim_preview` | string | in | 節點旁的主張傷害預告（例「主張 26＋4×3＝38」）。 |
| `tell_line` | string | in | 預兆台詞（對手立繪旁的泡泡）。 |
| `tell_gesture` | string | in | 小動作的文字描述（原型以字幕代替動畫，例「拉袖口、鞠躬」）。 |
| `tell_clarity` | number | in | 0 明示、1 模糊、2 劇本（鎖上的齒輪）。偽裝在 UI 上與無依據的明示相同（Ch.1～3 不會出現）。 |
| `tell_basis` | string | in | 依據小銅牌文字（觀察／規則 3／教學／狐耳直覺／困獸）；空字串不顯示。 |
| `tell_a`、`tell_b` | number | in | 候選行動圖示：0 主張、1 猛攻、2 補強、3 設陷；`tell_b` −1 表示只有一個（明示）。 |
| `tell_star` | number | in | 標 ★ 的候選：−1 無、0 = a、1 = b。 |
| `tell_star_text` | string | in | ★ 的說明（「較可能（規則 1）」）。 |
| `hand` | number | in | 對手手牌數（卡背剪影）；0 隱藏。 |

**我方推理鏈與行動**

| port | 型別 | 方向 | 意義 |
|---|---|---|---|
| `chains` | list<struct{chain: number, pos: number, id: string, name: string, link: number, sel: bool}> | in | 下方的推理鏈（同 board 的 3×5；`link` 為與右鄰的連結，含 5＝已援護、6＝本回合斷開；`sel` 為目前選中的鏈段）。 |
| `act_enabled` | list<bool> | in | 四個行動按鈕可按與否，依序 實證連鎖／詭辯／反駁／觀察。 |
| `act_reason` | list<string> | in | 不可按時按鈕下的小字（例「失守：這一回合不能反駁」）。 |
| `sel_act` | number | in | 目前選的行動 0 無、1～4。 |
| `parry_cards` | list<struct{id: string, name: string}> | in | 反駁時下方滑出的破解證物；空清單＝不顯示選擇器。 |
| `summary` | string | in | 鎖定確認列文字（例「反駁　對準：…　出示：E02_04」）；空字串隱藏確認列。 |
| `preview`、`preview_vs` | string | in | 預估列（攻擊：`UI_DEB_PREVIEW`「傷害 {dmg}　倍率 ×{mult}　{shaken}」＋破竹 `UI_DEB_PREVIEW_HACHIKU`＋「可以論破」；反駁：`UI_DEB_PREVIEW_PARRY`）與依候選行動的小字（`UI_DEB_PREVIEW_VS`「若{action}：{result}」，每個候選一段，全形空白隔開；M5c）。 |
| `improv_ok` | bool | in | 「臨場硬接」（`BTN_DEB_SOPH_NEW`）可按：選了詭辯、鏈段沒有虛線、鏈段終點是該鏈最後一張且鏈未滿 5 張、本回合還沒硬接過、有散卡（M5c，`docs/flows.md` §4.8）。 |
| `improv` | event | out | 按了「臨場硬接」：流圖把可硬接的散卡列進 `parry_cards`（選擇器標題換成 `picker_title`），選一張（`card`）即接上。 |
| `picker_title` | string | in | 選擇器的標題；空字串＝`MSG_DEB_SELECT_PARRY`（反駁），臨場硬接時為 `BTN_DEB_SOPH_NEW` 的文字。 |
| `notes` | event | out | 開對手筆記（`BTN_DEB_NOTES` 或 N；M5c）。UI 不自己開，流圖決定（主論戰中）。 |
| `can_lock` | bool | in | 「鎖定」可按。 |
| `instinct_left`、`assist_left` | number | in | 狐耳直覺燈、援護燈（亮燈數）。 |
| `instinct_ok` | bool | in | 狐耳直覺目前可用。 |
| `assist_armed` | bool | in | 援護已預先啟動（確認列多一行提示）。 |
| `act` | number | out | 選行動 1～4。 |
| `seg` | number | out | 點我方鏈上的卡：chain × 5 + pos（第一次＝鏈段起點，第二次＝終點；流圖判斷）。 |
| `target` | string | out | 點對手節點改選攻擊目標。 |
| `card` | string | out | 在反駁選擇器中選卡。 |
| `lock` | event | out | 鎖定。 |
| `back` | event | out | 返回上一步（鎖定前）。 |
| `instinct` | event | out | 使用狐耳直覺。 |
| `assist` | event | out | 啟動／取消援護。 |

**狀態**

| port | 型別 | 方向 | 意義 |
|---|---|---|---|
| `st_shaken` | number | in | 動搖剩餘回合（0 無；顯示「動搖」銅牌與 ×1.5 燈）。 |
| `st_break` | bool | in | 論破回合（「現在是論破的時機」）。 |
| `st_tail` | number | in | 尾聲剩餘回合（0 無；兩錶之間的「尾聲」銅牌）。 |
| `st_hachiku` | number | in | 破竹層數 0～3（Ch.1 為預覽，UI 以淡色顯示：`st_hachiku_preview`）。 |
| `st_hachiku_preview` | bool | in | 破竹只作預覽（Ch.1）。 |
| `st_konju`、`st_shisshu` | number | in | 困獸、失守剩餘回合（0 無）。 |
| `st_flags` | string | in | 狀態列其他項目（不能補強／必定攻擊／聽眾不耐…），已在地化、以「・」連接。 |

**揭示與結算演出**

| port | 型別 | 方向 | 意義 |
|---|---|---|---|
| `phase` | number | in | 0 選擇中、1 揭示中（行動牌翻開與演出）、2 結算數字、3 論戰結束。選擇中以外，行動按鈕不可按。 |
| `reveal_me`、`reveal_opp` | number | in | 翻開的行動牌：我方 1～4、對手 0～3（另 4＝垂死反撲）。 |
| `reveal_seq` | number | in | 每回合揭示 +1，重播翻牌演出（3～6 秒，依 `reveal_combo` 的演出順序）。 |
| `reveal_combo` | number | in | 0 我攻對手守、1 我守對手攻、2 交鋒、3 僵持。 |
| `reveal_line` | string | in | 揭示時的台詞（對手陳述或 Sherefox 的「等一下！」）。 |
| `float_opp`、`float_me` | string | in | 從錶上彈出的數字（例「−35」「+10」）；空字串不彈。 |
| `result_line` | string | in | 本回合結算的一句話（MSG_DEB_*）。 |
| `skip` | event | out | 快轉揭示（按住／點一下跳到結算數字）。 |
| `next` | event | out | 揭示播完後繼續（自動播放時由流圖計時）。 |

UI 側實作（板子 `ui/boards/project/Debate.dc.html`）：

- **整體**：背景 `_blob/bg_debate.jpg` 滿版；其餘全部放在一張 1280×720 的 `#sheet`（`calc(50% - 640px)` 置中），寬螢幕兩側露出背景。號外版型：左上報頭條（`UI_PAPER_MAST`＋朱紅「號外」`UI_PAPER_EXTRA`＋`round_text`），其下雙線；對手立繪在右（`opp_char` 用與 vn 相同的 `eq` 圖組，`char_<id>.png`，300×450），Sherefox 立繪固定在左。`show` 時播 `intro`（印刷滾筒由左往右刷過，600 ms，播完自隱）。立繪在 `phase` 0 時循環播 `fidget`（1.5 秒一輪的輕微起伏，代替小動作動畫），`phase` ≠ 0 時暫停；`opp_char` 變更時播 `ink-in`。
- **對手主張鏈（`nodes`）**：上方五個**固定欄位**，第 k 欄讀 `nodes | item(k)`（`id` 空字串不顯示，所以清單照順序最多 5 筆），欄間以銅管相連。不用 `<repeat>`：清單範本裡的 `@key` 不會在地化，而節點的小標（`UI_NODE_NORMAL`／`UI_NODE_LIT`／`UI_NODE_FRAGILE`／`UI_NODE_SECOND`）與 `UI_NODE_STURDY_SRC` 都是固定文字。每欄是一塊頭條鉛字（頭條字體三行，英文四行）。`state` 1 亮起：朱紅外框＋燈火金光暈（呼吸）＋朱紅小標與 ▼；2 脆弱：右下裂紋、閃爍；3 第二說詞：狼影紫小標、淡紫底；4 粉碎中：朱筆一劃劃掉頭條（320 ms）後下墜淡出（`.node.s4` 的透明與位移以 0.3 秒延遲、900 ms 的 transition 進入，停在透明，等流圖移除）。粉碎不是 `forwards` 的 animation：那樣欄位換成下一個節點（例如尾聲的第二說詞 T1 補進剛粉碎的欄位）時仍停在透明；transition 只屬於 `.s4`，所以欄位一拿到別的 state 就立刻回到不透明（M5b 修正）。`src` 非空時角落顯示 `UI_NODE_STURDY_SRC`（UI 不顯示 `src` 的內容）。點擊 → `set(target, nodes[k].id)`（`phase` 0 時）。`claim_preview` 在主張列右下（朱紅小字，空字串隱藏）。
- **小道消息欄（預兆）**：欄頭 `UI_DEB_GOSSIP`（新增）＋右側狐耳直覺鈕（`BTN_DEB_INSTINCT`，兩顆燈依 `instinct_left`；`instinct_ok` 為 false 時灰且不送；點擊或 F → `emit(instinct)`，同時畫面邊緣暗下 0.5 秒）；台詞泡泡（`tell_line`，中文加「」、英文加“”，以 `:lang(en)` 切換；泡泡尾巴指向立繪；空字串隱藏）；小動作字幕（`tell_gesture`，手形小圖示）；黃銅眼睛（`tell_clarity` 0 全睜＋`UI_DEB_TELL_CLEAR`、1 半睜＋`UI_DEB_TELL_FUZZY`、2 鎖頭＋`UI_DEB_TELL_SCRIPT`）與依據小銅牌（`tell_basis`，空字串隱藏）；候選行動牌 A／B（圖示＋`UI_ACT_*`；`tell_b` −1 時只有一張；`tell_star` 0／1 的那張金框加星）；`tell_star_text` 在最下方。
- **壓力錶**：兩個 SVG 圓錶（銅框、新聞紙錶面），指針 `rotate = hp | range(0, hp_max, -120, 120)`（右滿左零，240° 行程），錶環三段：50% 以上白、20～50% 琥珀、20% 以下鏽紅；中央數字 `format('{0}／{1}')`（數字以 %.6g 印出，52.5 不會多 0）。數字依區段變色，鏽紅區錶面抖動。對手錶在右上（`st_shaken` > 0：錶下掛 `UI_DEB_PREVIEW_SHAKEN`「動搖 ×1.5」銅牌與燈、洩壓閥冒汽；`st_break`：錶外一圈朱紅呼吸光環），我方錶在左下。`mode` ≠ 0 時兩錶都隱藏，右上改為報框顯示 `counter_text`。`float_opp`／`float_me` 變更時數字從錶旁彈出並淡出（1.4 秒），同時錶側噴一團白汽。
- **對手名牌與手牌**：右側 `opp_name`＋`opp_type`；`hand` > 0 時顯示 1～3 張卡背剪影＋「×n」。
- **狀態圖示**（常駐，失效時淡到 22%）：困獸（朱紅爪痕，對手錶左下，兩顆燈＝`st_konju`，滑鼠移上顯示 `UI_STATE_KONJU_TIP`）；失守（淡墨裂開的方印，我方錶左上，一顆燈，移上顯示 `UI_STATE_SHISSHU_TIP`）；破竹（綠竹節，我方錶右上，依 `st_hachiku` 亮起裂痕＋「×n」，3 層金框；`st_hachiku_preview` 時 50% 淡色）。`UI_STATE_HACHIKU_TIP` 含 `{dmg}`／`{ctr}` 佔位，UI 無法填值，破竹沒有滑鼠提示。
- **我方推理鏈（`chains`）**：同 board 的 3×5，`<repeat>` 剪報小卡依 `item(chain)`、`item(pos)` 定位（`id` 空字串不畫），與右鄰的連結畫在卡右側的間隙：1 紅線、2 鉛筆虛線＋弱點齒輪、3 剪刀、4 金線＋星、5 已援護（虛線＋銅色繃帶圈裡的弱點齒輪）、6 本回合斷開（兩段斷線＋朱紅斜劃）。`sel` 為 true 的卡朱紅框、淡黃底。卡上方疊 15 個**固定透明格**，點擊 → `set(seg, chain × 5 + pos)`（常數 0～14，`phase` 0 時），所以空格也會送出，由流圖判斷。
- **反駁選擇器（`parry_cards`）**：第一筆 `id` 非空時，預估框上方滑出一塊（`picker-in`，220 ms），小標 `MSG_DEB_SELECT_PARRY`，卡片兩欄（證物 id＋卡名兩行），可捲動；點擊 → `set(card, item(id))`。與設計「從畫面下方滑出」不同：放在推理鏈上方，鏈保持可見（論破回合仍可點鏈段，由流圖判斷是否改出示推理鏈），所以沒有做 `BTN_DEB_PARRY_CHAIN` 分頁。合約沒有「已選的卡」port，選中的卡只在確認列文字中看得到。
- **預估框**：`UI_DEB_PREVIEW_LABEL`（新增）＋`preview`（兩行）＋`preview_vs`（兩行小字）；`preview` 空字串時整框隱藏。
- **確認列**：`summary` 空字串隱藏；`assist_armed` 時多一行 `UI_DEB_ASSIST_ARMED`（燈火金）。右側 `BTN_BACK`（→ `emit(back)`）與 `BTN_DEB_LOCK`（`can_lock` 為 false 時灰且不送；→ `emit(lock)`）；`phase` ≠ 0 時兩鈕換成 `UI_DEB_LOCKED` 框。
- **四個行動（鉛字塊）**：`UI_ACT_GROUP_ATK`「攻」＋實證連鎖、詭辯 │ 黃銅隔條 │ `UI_ACT_GROUP_DEF`「守」＋反駁、觀察；左上角小字 1～4。`sel_act` 選中的塊反白（新聞紙底、朱紅底線與光暈）；`act_enabled | item(i)` 為 false 時灰，`act_reason | item(i)` 印在塊內下方；`st_shisshu` > 0 時反駁塊蓋一道裂紋；`phase` ≠ 0 時整列變淡。**灰色的塊仍會送出 `act`**（`phase` 0 時）：系統規格 §4.4 要求失守時按下反駁要跳 MSG_DEB_NOPARRY_SHISSHU，所以由流圖判斷是否接受並顯示原因；流圖不得因此選取不可按的行動。
- **援護**：左下亞瑟頭像（`char_arthur.png` 裁頭部）＋`BTN_DEB_ASSIST`＋燈（`assist_left`；2 時才出現第二顆）；`assist_armed` 時燈火金框光；`assist_left` 0 且未待命時頭像去色。點擊或 V → `emit(assist)`（`phase` 0 時）。
- **狀態列**（右下）：`UI_DEB_STATUS_LABEL`（新增）；`st_break` → 朱紅 `UI_DEB_STATUS_BREAK_TURN`；`st_shaken` > 0 → 燈＋`UI_DEB_PREVIEW_SHAKEN`＋剩餘回合圓點；`st_tail` > 0 → `UI_TAIL`＋圓點；`st_flags`（最多三行）。全都沒有時顯示淡色「—」。其下 `BTN_DEB_NOTES`：點擊或 N → `emit(notes)`（M5c）。`st_tail` > 0 時報頭列右端另掛「尾聲」大銅牌（設計說在兩錶之間）。
- **對決表**：右緣銅把手 `BTN_DEB_TABLE ▸`，點擊或 T 切換 `#table` 的 `Open` 狀態（UI 自己的狀態，不經 port）；展開為 4×3 的表（列 `BTN_DEB_*`、欄 `UI_TABLE_COL_*`、格 `UI_TABLE_*`，每格最多六行），疊在畫面中央之上；`tell_a`／`tell_b` 指到的欄（0／1 → 主張／猛攻、2 → 補強、3 → 設陷）表頭朱紅、格子淡黃；`st_shisshu` > 0 時反駁列淡出。不記住展開狀態。
- **揭示（`phase` 1～3）**：中段蓋上一條深墨帶；`reveal_seq` 變更時播 `reveal`：雙方黃銅邊大卡從兩側飛入（300 ms）、翻面（420～540 ms），我方卡顯示 `BTN_DEB_*`（`reveal_me` 1～4），對手卡顯示 `UI_ACT_*`（`reveal_opp` 0～3；4 垂死反撲顯示 `UI_TAIL` 與爪痕）；卡頂是 `SPK_SHEREFOX` 與 `opp_name`。`reveal_combo` 2：兩卡之間金色爆光＋`MSG_DEB_CLASH`；3：兩卡變淡（僵持）；0／1 外觀相同（演出順序由流圖計時）。`phase` 1 時帶子下緣顯示 `reveal_line`（760 ms 淡入），`phase` ≥ 2 時改顯示 `result_line`（朱筆底線）。揭示期間全畫面點擊、Enter、Space：`phase` 1 → `emit(skip)`，`phase` ≥ 2 → `emit(next)`。
- **鍵盤**（根元素持有焦點，同 vn）：1～4 行動、F 狐耳直覺、V 援護、T 對決表、N 對手筆記（M5c）、Enter 鎖定（`can_lock`）／快轉／繼續、Space 快轉／繼續、Backspace 與右鍵 → `back`（`phase` 0 時）。
- **預設值**（截圖用）：Ch.2 主論戰第 3 回合：費奇（`valet`）70／100、我方 81／100，N1 亮起＋N2、N3，模糊預兆「主張／猛攻」與小動作「拉袖口、鞠躬」，推理鏈同 board 的樣本，破竹 1，已選反駁、選擇器兩張（E02_02、E02_04），確認列與預估列有字，手牌 1。
- 未做（合約沒有對應 port，或需要動畫素材）：立繪的小動作動畫（以字幕代替）、管線蒸汽流向亮起節點、論破時版面撕裂與齒輪撞擊主張鏈、鎖在 1 的「瀕死底線」紅燈、壓力錶玻璃碎裂、故事模式的推薦格與小動作標註、偽裝對手的常駐說明 `UI_DEB_DISGUISER`、看穿時台詞泡泡上的裂開面具、援護確認、方向鍵選節點／證物／鏈、滾輪捲動選擇器、Ctrl 長按快轉、對決表展開狀態的記憶。
- **臨場硬接**（M5c）：預估框右上角的小鈕 `#btn-improv`（`BTN_DEB_SOPH_NEW`，`display=improv_ok`），點擊 → `emit(improv)`（`phase` 0 時）。選擇器的標題：`picker_title` 空字串時顯示 `MSG_DEB_SELECT_PARRY`，否則顯示 `picker_title`（朱紅）；選擇器的卡片照舊 `set(card, item(id))`。

字串鍵：`UI_PAPER_MAST`、`UI_PAPER_EXTRA`、`UI_NODE_NORMAL`、`UI_NODE_LIT`、`UI_NODE_FRAGILE`、`UI_NODE_SECOND`、`UI_NODE_STURDY_SRC`、`UI_DEB_GOSSIP`（新增）、`BTN_DEB_INSTINCT`、`UI_DEB_TELL_CLEAR`、`UI_DEB_TELL_FUZZY`、`UI_DEB_TELL_SCRIPT`、`UI_ACT_CLAIM`、`UI_ACT_RUSH`、`UI_ACT_REINFORCE`、`UI_ACT_TRAP`、`UI_ACT_GROUP_ATK`、`UI_ACT_GROUP_DEF`、`MSG_DEB_SELECT_PARRY`、`UI_DEB_PREVIEW_LABEL`（新增）、`UI_DEB_PREVIEW_SHAKEN`、`UI_STATE_KONJU_TIP`、`UI_STATE_SHISSHU_TIP`、`BTN_BACK`、`BTN_DEB_LOCK`、`UI_DEB_LOCKED`、`UI_DEB_ASSIST_ARMED`、`BTN_DEB_SOLID`、`BTN_DEB_SOPH`、`BTN_DEB_PARRY`、`BTN_DEB_OBSERVE`、`BTN_DEB_ASSIST`、`UI_DEB_STATUS_LABEL`（新增）、`UI_DEB_STATUS_BREAK_TURN`、`UI_TAIL`、`BTN_DEB_NOTES`、`BTN_DEB_TABLE`、`UI_TABLE_TITLE`、`UI_TABLE_COL_*`、`UI_TABLE_*`、`SPK_SHEREFOX`、`MSG_DEB_CLASH`。新增的三個鍵只在 `ui/project/shared/strings/<lang>.csv`（`tools/build_data.py` 會保留並列為 UI-only），尚未進根目錄 `strings/`。

流圖側（`flows/debate_ui.xtflow`，`docs/flows.md` §4.8）：全部 port 寫入（M5c 起含 `preview_vs`、`st_flags`、`improv_ok`、`picker_title`）。`act_enabled`／`act_reason` 以 `atrium.ui.list` 的 `bare` 寫成值陣列（AT-047；詭辯鈕的原因 `UI_DEB_NOSOPH_REASON`）；按了不可按的行動時確認列（`summary`）也顯示原因。`summary`、`preview`、`round_text`、`counter_text`、`tell_star_text`、`claim_preview` 以 `atrium.textf` 填具名佔位（AT-046）。`skip`／`next` 在揭示中都是快轉，結算數字停留時 `next` 進下一回合（或結束）。論戰畫面在場景的開場台詞（vn）之後才出現，收尾台詞在論戰結束後回到 vn 播放（`docs/flows.md` §4.1、§4.2）。

## cutin（書法大字與印章，覆蓋層，最上層，非 modal）

依據：系統規格 §4.7、§8.14；美術風格 §七。大字在兩種語言都是中文；英文模式下，若「大字譯名」開啟，字下方加小字譯名。

| port | 型別 | 方向 | 意義 |
|---|---|---|---|
| `big` | string | in | 全幕大書 id（`CUT_RONPA`、`CUT_SHAKEN`、`CUT_HACHIKU3`、`CUT_KONJU`、`CUT_SHISSHU`、`CUT_BRINK`、`CUT_REVERSE`、`CUT_DOUBLE`、`CUT_COUNTER`）。 |
| `big_seq` | number | in | 每播一次 +1（約 1.5 秒；論破約 4 秒）。 |
| `stamp` | string | in | 角落印章 id（`STAMP_PARRY`、`STAMP_TRAP`、`STAMP_WHIFF`、`STAMP_CLASH`、`STAMP_SEEN`、`STAMP_ASSIST`、`STAMP_HACHIKU`、`STAMP_HACHIKU_LOST`）。 |
| `stamp_seq` | number | in | 每蓋一次 +1（約 0.5 秒）。 |
| `stamp_n` | number | in | 破竹印章的層數（×n）。 |
| `subtitle` | string | in | 譯名小字（流圖依語言與設定決定；空字串不顯示）。 |
| `done` | event | out | 大字播完。 |

UI 側實作（板子 `ui/boards/project/Cutin.dc.html`）：

- **整個畫面透明、不吃輸入**（根元素 `pointer-events: none`，沒有背景），所以它在 `game.json` 是最後一個 surface、保持可見、非 modal；平時什麼都不畫，鍵盤輸入照常送到下層（宿主把輸入排給每個可見的 surface）。
- **全幕大書**：`big_seq` 變更時，`big` 為 `CUT_RONPA` 播 `ronpa`（4.0 秒），其他播 `big`（1.5 秒）：畫面變暗 70%（深墨）、中央一條新聞紙帶（雙線上下框，由中線展開 160 ms；黑墨大字在暗底上看不見，所以寫在紙帶上），大字由 1.3 倍縮入並由模糊轉清晰（420 ms；論破 1.45 倍、520 ms），落定時抖動四下（約 130 ms），停留到 1.1 秒（論破 3.5 秒），再放大、模糊、淡出（墨散）。圖檔：`CUT_RONPA`→`cut_ronpa.png`、`CUT_SHAKEN`→`cut_shaken.png`、`CUT_HACHIKU3`→`cut_hachiku.png`、`CUT_KONJU`→`cut_konju.png`、`CUT_SHISSHU`→`cut_shisshu.png`（900×430 contain）；沒有圖的 `CUT_BRINK`、`CUT_REVERSE`、`CUT_DOUBLE`、`CUT_COUNTER` 以 `@CUT_*`（兩種語言都是中文）朱紅大字代替。timeline 播完 → `emit(done)`（1.5／4.0 秒）。跳過、縮短、首播規則、震動強度由流圖決定（合約沒有對應 port）。
- **譯名**：`subtitle` 非空時，大字下方（紙帶外、暗底上）以新聞紙色大寫字距小字淡入（約 0.62 秒，論破 0.72 秒）；印章則在印章旁（右上的在印章下方、左下的在右側）顯示同一個 `subtitle`（0.15～0.68 秒）。只有一個 `subtitle` port：大字與印章同時播放時兩處顯示同一句。
- **角落印章**：`stamp_seq` 變更時播 `stamp`（168×168）：1.9 倍斜壓蓋下（150 ms）、回彈，停留到 0.5 秒，再縮成 0.55 倍留在角落到 2.7 秒，3.1 秒淡出。右上（對手側）：`STAMP_PARRY`、`STAMP_CLASH`、`STAMP_SEEN`；左下（我方側）：`STAMP_TRAP`、`STAMP_WHIFF`、`STAMP_ASSIST`、`STAMP_HACHIKU_LOST`（`stamp_lost.png`）、`STAMP_HACHIKU`（沒有圖：綠墨方框 `@STAMP_HACHIKU`「破竹」＋`format('×{0}', stamp_n)`）。
- 已知落差：系統規格 §4.7 規定落空印章蓋在「落空的那一方」，合約沒有方向 port，UI 一律蓋在左下（玩家反駁空過）；同一角落最多 3 枚並存、第 4 枚擠掉最舊一枚做不到（只有一個 `stamp` port，新印章直接重播）；大字的筆順寫入需要分筆素材，現為整張縮入。

字串鍵：`CUT_BRINK`、`CUT_REVERSE`、`CUT_DOUBLE`、`CUT_COUNTER`、`STAMP_HACHIKU`。

## result（結算，1280×720）

依據：系統規格 §4.2「SCR_RESULT」、§8.8。

| port | 型別 | 方向 | 意義 |
|---|---|---|---|
| `win` | number | in | 1 勝利、0 敗北、2 未達成（Ch.1）。 |
| `opp_line` | string | in | 對手的結局台詞。 |
| `stats` | list<struct{label: string, value: string}> | in | 統計列（回合數、讀對預兆、截斷次數…；已在地化與格式化）。 |
| `trust_from`、`trust_to` | number | in | 警督信任度變動；−1 隱藏。 |
| `comment` | string | in | 亞瑟評語（ART_RES_*）。 |
| `costs` | list<struct{text: string}> | in | 敗北時的「本案的代價」。 |
| `can_retry` | bool | in | 顯示「重新論戰」。 |
| `continue` | event | out | 繼續（進入報紙）。 |
| `retry` | event | out | 重新論戰。 |

UI 側實作（板子 `ui/boards/project/Result.dc.html`）：

- **整體**：桌面色（舊紙徑向漸層）上一張 1040×664 的剪報（新聞紙底、硬陰影、左右上角兩條斜貼的膠帶），放在以 `calc(50% - 640px)` 置中的 1280×720 `#sheet` 裡。剪報頂端是報名 `UI_PAPER_MAST` 與粗細雙線。
- **勝敗大字**（`win`）：三個元素依 `win | eq(1／0／2)` 只顯示一個：1 `UI_RES_WIN` 燈火金字＋深墨 3 px 硬陰影、0 `UI_RES_LOSE` 銅鏽色、2 `UI_RES_UNACHIEVED`（UI-only 鍵「未達成」）灰墨。中文 112 px、英文 84 px。顯示時與 `win` 變更時播 `verdict-in`（1.35 倍蓋下、回彈），`opp_line`（斜體置中，兩行，空字串隱藏）在 0.42 秒後淡入。勝利時剪報右下另蓋一枚 `UI_PAPER_STAMP_CLOSED` 朱紅印章（同 paper 的印章樣式，0.7 秒後蓋下）。
- **統計**（`stats`）：左欄 `<repeat>`，每筆一列「`item(label)` ⋯⋯ `item(value)`」（虛線導引、數值粗體右對齊、等寬數字）；列高 30 px，最多 9 列（超出截掉）。文字全由流圖在地化與格式化（`UI_RES_READS` 等含佔位的鍵由流圖代入後寫入）。
- **信任度**（`trust_from`、`trust_to`）：右欄頂端，`trust_from` < 0 時整列隱藏（Ch.2 沒有警督）。小標 `UI_RES_TRUST_LABEL`（UI-only 鍵「警督信任度」；`UI_RES_TRUST` 含 `{from}`／`{to}` 佔位，UI 無法填值），五枚警徽（同 vn 的 `.badge`）分兩層重疊：`trust_from` 層與 `trust_to` 層；顯示時與 `trust_to` 變更時播 `trust-in`：0.5～0.9 秒舊層淡出、新層淡入並由 1.18 倍縮回。右側 `format('{0} → {1}', trust_from, trust_to)`。
- **亞瑟評語**（`comment`）：亞瑟筆記本樣式（同 vn style 1：舊紙底、銅色頂線、`ui_ruled.png` 橫格線、銅色左邊線、`skewX(-6deg)` 斜體），頭像（`char_arthur.png` 裁頭部）＋`SPK_ARTHUR`；兩行，空字串隱藏。
- **本案的代價**（`costs`）：`win` = 0 時顯示，朱紅上下框、小標 `UI_RES_COST`，`<repeat>` 每筆一列（朱紅小方塊＋`item(text)`），可見 2～3 列。
- **按鈕**：右下 `BTN_RES_RETRY`（`can_retry` 為 false 時隱藏）→ `emit(retry)`；`BTN_RES_CONTINUE` → `emit(continue)`。鍵盤（根元素持有焦點，同 vn）：Enter／Space → `continue`，R → `retry`（`can_retry` 時）。
- **預設值**（截圖用）：Ch.2 勝利、費奇的結局台詞 `SCR_CH02_S05_L046`、9 列統計樣本、`trust_from`／`trust_to` = −1、`ART_RES_CLEAN`、沒有代價、不能重來。
- 敗北時先開對手筆記的回合紀錄：由流圖在論戰結束、結算之前打開 notes 覆蓋層（notes 一節，M5c），結算畫面本身不變。
- 未做（合約沒有對應 port）：故事模式風評（`UI_RES_REPUTE`）、`BTN_RES_ACCEPT`。

字串鍵：`UI_PAPER_MAST`、`UI_RES_WIN`、`UI_RES_LOSE`、`UI_RES_UNACHIEVED`（新增，UI-only）、`UI_RES_TRUST_LABEL`（新增，UI-only）、`SPK_ARTHUR`、`UI_RES_COST`、`UI_PAPER_STAMP_CLOSED`、`BTN_RES_CONTINUE`、`BTN_RES_RETRY`。

流圖側（`flows/result.xtflow`，`docs/flows.md` §4.9，M4c）：全部 port 寫入；`stats` 的 `value` 是字串（數字以 `%.6g`）；`label` 是已在地化的文字（寫入當下的語言）；「讀對預兆」（M5c）一列的 `label` 是代入後的 `UI_RES_READS`（「讀對預兆 {hit}／{total}」），`value` 空字串；`continue` 之後畫面換成 vn 播結算場景的台詞，`retry` 回到論戰步驟。cutin 由 `debate_ui` 寫（`big`／`big_seq`、`stamp`／`stamp_seq`／`stamp_n`、英文時的 `subtitle`）；`done` 不讀。

## evbook（證物冊，覆蓋層，modal）

依據：系統規格 §4.2、§8.4（UI_EVBOOK_*）。

| port | 型別 | 方向 | 意義 |
|---|---|---|---|
| `tab` | number | in | 0 本案證物、1 黃金線索、2 私人收藏。 |
| `cards` | list<struct{id: string, name: string, grade: number, appraised: bool, isnew: bool}> | in | 目前分頁的卡。 |
| `sel_id`、`sel_name`、`sel_desc`、`sel_tags` | string | in | 詳情（同 board）。 |
| `sel_grade` | number | in | 等級。 |
| `sel_can_appraise` | bool | in | 「交給亞瑟」可按（蒐證中與線索板上）。 |
| `appraise_left` | number | in | 鑑定剩餘次數。 |
| `notes` | list<struct{text: string}> | in | 案件筆記（情報文字）。 |
| `select_tab` | number | out | 切換分頁。 |
| `select` | string | out | 選卡。 |
| `appraise` | event | out | 交給亞瑟。 |
| `close` | event | out | 關閉。 |
| `remark`、`remark_seq` | string、number | in | 鑑定後亞瑟的一句話（卡片的鑑定台詞 `evidence.appraisalKey`，沒有時 `ART_APPR_*`；空字串隱藏）與每換一句 +1（M5c）。 |

UI 側實作（板子 `ui/boards/project/Evbook.dc.html`）：

- **整體**：`game.json` 裡 `"modal": true` 的覆蓋層。全畫面深墨半透明遮罩（點一下 → `emit(close)`），中央一本攤開的剪貼簿（1120×640，以 `calc` 置中的 dock）：上方書名 `UI_EVBOOK_TITLE`、三個分頁、`BTN_CLOSE`、粗細雙線；左頁是卡片與案件筆記，中間書脊陰影，右頁是詳情。顯示時播 `open`（遮罩淡入、書本上移淡入）。
- **分頁**（`tab`、`select_tab`）：`UI_EVBOOK_TAB_CASE`／`UI_EVBOOK_TAB_GOLD`／`UI_EVBOOK_TAB_PLOT`，`tab | eq(n)` 的那一頁深墨底；點擊 → `set(select_tab, n)`。UI 不自己換頁，等流圖寫回 `tab` 與 `cards`。黃金線索分頁且 `cards` 第一筆 `id` 為空時顯示 `UI_EVBOOK_GOLD_EMPTY`。
- **卡片**（`cards`）：`<repeat>` 換行排列（每列 4 張、116×140）的剪報卡：頂端等級色條、膠帶、`item(id)`（小字編號）、卡名四行、`appraised` 為 false 時朱紅「?」、`isnew` 時右上朱紅圓點；等級框同 board／investigate（1 銀框、2 舊紙＋深墨 2 px 框、3 金框＋金光、4 虛線框舊紙）；`item(id) | eq(sel_id)` 時朱紅外框。點擊 → `set(select, item(id))`。卡片區 318 px 高、可捲動（約 2 列可見）。範本內沒有固定文字（範本裡的 `@key` 不會在地化）。
- **案件筆記**（`notes`）：左頁下方舊紙底、銅色頂線的框，小標 `UI_NOTES_TITLE`，`<repeat>` 每筆一段（銅色菱形＋`item(text)`，自動換行），可捲動。
- **詳情**（`sel_*`；`sel_id` 空字串隱藏）：同 board 的詳情面板：等級小標 `UI_GRADE_*`、頂端等級色條、右上 `sel_id`、`sel_name`、`sel_tags`、雙線、`sel_desc`（最多 9 行）；底部鑑定箱圖示＋`UI_INV_APPR`＋`format('×{0}', appraise_left)`，`BTN_APPRAISE`（`sel_can_appraise` 為 false 時灰色且不送）→ `emit(appraise)`。
- **鍵盤**（根元素持有焦點，同 vn）：Esc、Tab、Backspace → `close`；1／2／3 → `set(select_tab, 0／1／2)`；Q／E → `set(select_tab, tab ∓ 1)`（`offset` 後 `clamp(0, 2)`）。
- **預設值**（截圖用）：Ch.2 本案證物分頁 6 張（E02_01～E02_06；E02_01 為未鑑定的關鍵證物並選中，E02_05、E02_06 為新取得），案件筆記 2 則（`HS_CH02_09_NOTE`、`HS_CH02_11_NOTE`），鑑定 2 次。
- **亞瑟的一句話**（`remark`，M5c）：詳情面板的鑑定列上方，舊紙底、銅色左線的框：`SPK_ARTHUR` 小標＋`remark`（三行，斜體）；`remark` 空字串隱藏，`remark_seq` 變更時播 `remark-in`（260 ms 淡入上移）。內文 `sel_desc` 因此改為最多 6 行。
- 未做（合約沒有對應 port）：卡片上的五大標籤圖示與已鑑定鋼印、方向鍵選卡、筆記分類。

字串鍵：`SPK_ARTHUR`、`UI_EVBOOK_TITLE`、`UI_EVBOOK_TAB_CASE`、`UI_EVBOOK_TAB_GOLD`、`UI_EVBOOK_TAB_PLOT`、`UI_EVBOOK_GOLD_EMPTY`、`UI_NOTES_TITLE`、`BTN_CLOSE`、`UI_GRADE_*`、`UI_INV_APPR`、`BTN_APPRAISE`。

## notes（亞瑟的對手筆記，覆蓋層，modal；M5c）

依據：系統規格 §4.4「亞瑟的對手筆記」、§4.2 SCR_RESULT（敗北時先開回合紀錄）、§8.6（`UI_NOTES_*`、`ART_REVIEW_*`）。`game.json` 裡 `"modal": true` 的覆蓋層（在 cutin 之前）；可見性由 `main` 決定（`world.notesOpen` 開、`close` 關、步驟開始時關，`docs/flows.md` §4.1），內容由 `debate_ui` 寫（§4.8）。開著時論戰暫停（流圖不推進揭示）。

| port | 型別 | 方向 | 意義 |
|---|---|---|---|
| `tab` | number | in | 0 這位對手、1 行為規則、2 回合紀錄。 |
| `opp_name`、`opp_type`、`opp_desc` | string | in | 對手名牌、類型（`UI_TYPE_*`）、類型與基本傾向的說明（`UI_TYPE_*_DESC`），已在地化。 |
| `gestures` | list<struct{act: string, text: string}> | in | 對手會用的行動（權重 > 0，依主張、猛攻、補強、設陷）與它的小動作：第一次看到對手以該行動翻牌後是小動作文字，之前是 `UI_NOTES_GESTURE_EMPTY`；兩欄都已在地化。 |
| `rules` | list<struct{text: string, count: string}> | in | 已記下的行為規則（`UI_NOTES_RULE_1`～`5`，第一次看到觸發時記下，跨章保留）與本場的次數（`UI_NOTES_RULE_COUNT`）；空清單＝還沒記下任何規則。 |
| `log` | list<struct{text: string, mark: bool, note: string}> | in | 每回合一列：`UI_NOTES_LOG_ROW`（回合、預兆、我方、對方、該回合第一句結算台詞）；`mark` ＝讀錯的回合；`note` ＝讀錯時亞瑟的評語（`ART_REVIEW_*`，沒有合適的句子時空字串）。文字是寫入當下的語言。 |
| `review` | bool | in | 敗北回顧：true 時 `mark` 的列加朱紅框並顯示 `note`，頁首顯示圖例 `UI_NOTES_LOG_MISREAD`。 |
| `select_tab` | number | out | 切換分頁。 |
| `close` | event | out | 關閉。 |

UI 側實作（板子 `ui/boards/project/Notes.dc.html`）：

- **整體**：同證物冊的做法：全畫面深墨半透明遮罩（點一下 → `emit(close)`），中央一本筆記（1040×600，以 `calc` 置中的 dock）：書名 `UI_NOTES_TITLE_DUP2`（「亞瑟的對手筆記」；設計的 `UI_NOTES_TITLE` 鍵被案件筆記用掉，在地化包另給 `_DUP2`）、三個分頁 `UI_NOTES_TAB_OPP`／`RULES`／`LOG`（`tab | eq(n)` 深墨底；點擊 → `set(select_tab, n)`）、`BTN_CLOSE`、雙線；其下一頁新聞紙（銅色左邊線）。顯示時播 `open`。
- **這位對手**（`tab` 0）：`opp_type` 小標、`opp_name` 大字、`opp_desc`（斜體四行），細雙線下 `<repeat port="gestures">` 每列「`item(act)`（銅色粗體）＋`item(text)`（斜體）」，虛線分隔。
- **行為規則**（`tab` 1）：`<repeat port="rules">` 每列舊紙底、銅色左線：`item(text)`（斜體兩行）＋`item(count)`（銅色小字）；清單空時顯示 `UI_NOTES_GESTURE_EMPTY`。
- **回合紀錄**（`tab` 2）：`<repeat port="log">` 每列 `item(text)`（兩行）；`review` 為 true 時列上疊一層（`display=review`，範本裡讀頂層 port，每列相同，lint 的 `tag.repeatBinding` 提醒是預期的），其中 `display=item(mark)` 的朱紅 3 px 框與 `item(note)`（朱紅斜體）；頁首圖例（朱紅框小方塊＋`UI_NOTES_LOG_MISREAD`）同樣只在 `review` 時顯示。範本裡沒有固定文字（範本內的 `@key` 不會在地化）。
- **鍵盤**（根元素持有焦點）：Esc、N、Backspace → `close`；1／2／3 → `set(select_tab, 0／1／2)`；Q／E → 前後分頁。
- **預設值**（截圖用）：Ch.2 費奇的回合紀錄分頁、敗北回顧（三回合，兩回合讀錯）。

字串鍵：`UI_NOTES_TITLE_DUP2`、`UI_NOTES_TAB_OPP`、`UI_NOTES_TAB_RULES`、`UI_NOTES_TAB_LOG`、`UI_NOTES_GESTURE_EMPTY`、`UI_NOTES_LOG_MISREAD`、`BTN_CLOSE`。

## settings（設定，覆蓋層，modal）

依據：系統規格 §4.6、§8.12（UI_SET_*）；XTAtrium docs 09（AT-052 顯示設定）。原型只做：解析度、視窗模式、文字語言、大字譯名。從標題的「設定」入口與遊戲中按 F1（或快捷列的齒輪）開啟。

| port | 型別 | 方向 | 意義 |
|---|---|---|---|
| `res_options` | list<struct{label: string, sel: bool}> | in | 解析度選項（流圖依 `display.nativeWidth/Height` 產生：自動、1280×720、1600×900、1920×1080、2560×1440、3840×2160，不超過原生解析度）；`label` 已組好（例「1920 × 1080」「自動（跟隨視窗）」）。 |
| `mode_sel` | number | in | 視窗模式：0 視窗、1 無邊框全螢幕、2 全螢幕。 |
| `lang_sel` | number | in | 文字語言：0 繁體中文、1 English。 |
| `sub_on` | bool | in | 大字譯名（英文模式下書法大字下方的譯名小字）。 |
| `current` | string | in | 目前實際的渲染解析度文字（例「目前：1920 × 1080」），`display.changed` 時更新。 |
| `pick_res` | number | out | 選了第幾個解析度選項（0 起）。 |
| `pick_mode` | number | out | 選了視窗模式 0～2。 |
| `pick_lang` | number | out | 選了語言 0／1。 |
| `toggle_sub` | event | out | 切換大字譯名。 |
| `close` | event | out | 關閉設定。 |

### title 追加（AT-052 後）

| port | 型別 | 方向 | 意義 |
|---|---|---|---|
| `open_settings` | event | out | 目錄欄的「設定」（UI_TITLE_SETTINGS 或既有 UI_SET_* 標題鍵）。 |
| `quit` | event | out | 目錄欄的「離開遊戲」；流圖接 `atrium.app.quit`。 |

Esc 不再結束程式（AT-052）：遊戲中 Esc＝關閉目前的覆蓋層（證物冊、對手筆記、設定）；沒有覆蓋層時開啟設定。

### 開啟設定（各畫面追加，實作時加的 port）

「遊戲中 Esc／F1」沒有遊戲層的按鍵訊號可用（SDL 宿主的鍵位表不含 Esc／F1，按鍵只送到 UI），所以由各畫面的根元素（持有焦點）送出：

| surface | port | 型別 | 方向 | 鍵 |
|---|---|---|---|---|
| `vn`、`paper`、`board`、`debate`、`result` | `settings` | event | out | Esc、F1 → `emit(settings)` |
| `investigate` | `settings` | event | out | F1；Esc 在彈窗開著時仍是 `dismiss`，否則 `settings` |
| `evbook`、`notes` | `settings` | event | out | F1（Esc 照舊關閉自己） |

覆蓋層是 modal，開著時下層畫面收不到按鍵，所以「沒有覆蓋層時 Esc 開設定」不需要流圖判斷；設定畫在證物冊與對手筆記之上（`game.json` 的 `ui.surfaces` 在 cutin 之前），Esc 永遠先關最上層。

UI 側實作（板子 `ui/boards/project/Settings.dc.html`）：

- **整體**：同證物冊的做法：全畫面深墨半透明遮罩（點一下 → `emit(close)`），中央一張新聞紙（760×440，以 `calc` 置中的 dock）：標題 `BTN_SETTINGS`、`BTN_CLOSE`、粗細雙線；其下一頁新聞紙（銅色左邊線），四列設定，列與列之間虛線。顯示時播 `open`。
- **解析度**（`res_options`、`current`、`pick_res`）：`<repeat port="res_options">` 換行排列的選項（156×34，每列 3 個），`item(sel)` 深墨底；點擊 → `set(pick_res, repeat.index)`。選項下方 `current`（銅色小字）。
- **顯示模式**（`mode_sel`、`pick_mode`）：`UI_SET_WINDOW_WIN`／`UI_SET_WINDOW_BORDERLESS`／`UI_SET_WINDOW_FULL`，`mode_sel | eq(n)` 深墨底；點擊 → `set(pick_mode, n)`。
- **文字語言**（`lang_sel`、`pick_lang`）：`UI_TITLE_LANG_ZH`／`UI_TITLE_LANG_EN`；點擊 → `set(pick_lang, 0／1)`。
- **大字譯名**（`sub_on`、`toggle_sub`）：`UI_SET_ON`／`UI_SET_OFF`；點不是目前狀態的那一個 → `emit(toggle_sub)`（點目前狀態的不送）。
- **鍵盤**（根元素持有焦點）：Esc、Backspace → `close`。方向鍵與 Enter 不做（滑鼠操作）。
- **預設值**（截圖用）：自動＋三個預設解析度、視窗、繁體中文、譯名開。

流圖側：`main` 決定可見性（`settings` 狀態）並處理 `pick_lang`（與標題的語言切換共用 `lang` 狀態）；`flows/settings.xtflow` 寫其餘的 port（`docs/flows.md` §4.1、§4.11）。`res_options` 的「自動」是 `UI_SET_RES_AUTO`，預設解析度是不分語言的數字「1920 × 1080」；`current` 是代入 `{w}`、`{h}` 的 `UI_SET_RES_CURRENT`。

title 的「設定」「離開遊戲」：目錄欄三章之下一列兩個小按鈕（`BTN_SETTINGS`、`BTN_QUIT`，各 200×44）；章節項目因此改為 100 px 高。

字串鍵：`BTN_SETTINGS`、`BTN_CLOSE`、`BTN_QUIT`、`UI_SET_RES`、`UI_SET_RES_AUTO`、`UI_SET_RES_CURRENT`、`UI_SET_WINDOW`、`UI_SET_WINDOW_WIN`、`UI_SET_WINDOW_BORDERLESS`、`UI_SET_WINDOW_FULL`、`UI_SET_LANG_TEXT`、`UI_TITLE_LANG_ZH`、`UI_TITLE_LANG_EN`、`UI_SET_CUTIN_SUB`、`UI_SET_ON`、`UI_SET_OFF`。

## d1debate（v2 示範關卡 D01 的論戰畫面，1280×720；v2 demo M2）

依據：設計 `v2/11_demo_chapter.md` §13（說法選擇器、行動選擇列、對手的預兆面板、雙方的推理鏈、論破進度提示、三條心理量表、公開紀錄、抓住他的話、玩家的最後一張牌、殘局提示、態勢大字與小印）、§12.0（系統台詞樣板）；`docs/debate-engine-v2.md` §2。流圖 `flows/d01_debate_ui.xtflow`（`docs/flows.md` §4.12）寫全部 `in` port；書法大字與印章沿用 `cutin`。板子 `ui/boards/project/D1Debate.dc.html`。

| port | 型別 | 方向 | 意義 |
|---|---|---|---|
| `round_text` | string | in | `UI_V2_ROUND`（第 n 回合／20） |
| `opp_name`、`opp_cred`、`ochain_title` | string | in | 名牌（`SPK_D01_CEDRIC`）、`UI_V2_CRED_OPP`、`UI_V2_CHAIN_OPP` |
| `hp_me`、`hp_me_max`、`hp_opp`、`hp_opp_max` | number | in | 兩邊可信度（播放時逐筆跟著事件紀錄） |
| `face` | number | in | 塞德里克的表情 0 平常、1 不安、2 困獸、3 憤怒、4 罪惡感（`char_cedric_*.png`） |
| `band_p`、`band_g`、`band_a` | number | in | 壓力、罪惡感、怒氣的段：0 平常、1 浮動、2 失常（沒有數字） |
| `combo_text`、`hachiku`、`guard_down`、`shisshu` | string、number、bool、bool | in | `UI_V2_COMBO`、破竹層數、他破防中（一般回合）、我方失守（`UI_V2_SHISHOU_HINT`） |
| `hachiku_text` | string | in | 破竹的文字 `UI_STATE_HACHIKU`（`{n}` ＝ 層數；`hachiku` > 0 時顯示，E3／R7） |
| `ronpa_text`、`show_ronpa`、`ronpa_ready` | string、bool、bool | in | `UI_V2_RONPA_PROGRESS`（鏈長／4、爭點／2）；一般回合才顯示；他破防且鏈長 ≥ 3、爭點 ≥ 2 時亮 `UI_V2_RONPA_READY` |
| `tell_on`、`tell_head`、`tell_card`、`tell_partial`、`tell_clear`、`tell_a`、`tell_b`、`tell_star`、`tell_gesture` | | in | 預兆：一般回合與終局才顯示；論點框的標題文字（`UI_V2_TELL_HEAD`，模糊而有牌時 `UI_V2_TELL_IF_SPEAKS`「他若開口，會說」；終局時不顯示）；他要說的牌（模糊時是他若開口會說的牌，不論實際行動；口誤時是前半句，前面加 `UI_V2_TELL_HESITATE`）；明示／模糊；候選行動 0 立論、1 強辯、2 反駁、3 周旋、4 最後一張牌（`tell_b` −1 ＝ 只有一個）；★ 的候選（−1 無，該格加 `UI_V2_TELL_LIKELY`）；明示時的小動作 |
| `dying`、`dying_text` | bool、string | in | 垂死反撲（`UI_V2_DEATH_THROE`，{n} ＝ 10） |
| `ochain` | list<struct{id, label, issue: string, sel: bool}> | in | 他的鏈（`d1OChain`），`sel` ＝ 選中的拆台／§7.5 目標 |
| `pchain` | list<struct{id, label, issue: string, crack: number}> | in | 我方的鏈（`d1PChain`），`crack` ＝ 裂紋 |
| `ev_list` | list<struct{id, name: string, sel: bool}> | in | 說法選擇器的證物欄（有說法可用的證物；抓住他的話在最前） |
| `claims` | list<struct{id, label, issue, kind: string, soph: number, crack, stand, extra: string, ok: number, sel: bool}> | in | 選中證物的說法：`kind` 正論／詭辯、`crack` 紅色裂紋、`stand` 已在鏈上、`extra` 心理牌／私事（皆已在地化）；`ok` 0 ＝ 目前的行動不能用（灰、點了不收） |
| `record` | list<struct{n, label, use, soph, crack, state: string}> | in | 公開紀錄：回合（`UI_DEB_ROUND` 組好的文字，E3／R7）、說法、反駁、詭辯、裂紋、站著／被打掉 |
| `mode`、`phase`、`act` | number | in | 0 一般、1 終局、2 §7.5、3 結束；0 選擇中、1 播放中、2 結束；選中的行動 1～7 |
| `picker_on`、`can_dismantle`、`guard_ok`、`guard_armed`、`guard_left`、`can_lock`、`need_target` | bool | in | 說法選擇器、拆台可按、援護可按／已佈置／還有、鎖定可按、拆台還沒選目標（`UI_V2_REBUT_PICK_LINK`） |
| `sel_claim_text`、`sel_target_text` | string | in | 確認列 |
| `speech_who`、`speech`、`sys_line`、`line_seq` | string、string、string、number | in | 播放帶：說話者、台詞、系統台詞；`line_seq` 每換一步 +1（一步同時寫三者，沒有的為空字串） |
| `hint_who`、`hint` | string、string | in | 預兆的第一句台詞（E5：明示時他的預兆台詞，或亞瑟的提示、P05 的串場）：預兆面板右側、心理量表下方的氣泡（#hint-wrap，選擇中才顯示；空字串隱藏） |
| `hint2_who`、`hint2` | string、string | in | 預兆的第二句（E5：接在他的預兆台詞或 P05 串場之後的亞瑟提示、垂死反撲時塞德里克的 S07 L010）：第一個氣泡下方 8 px 的第二個氣泡（同尺寸 168×132；空字串隱藏） |
| `float_opp`、`float_me`、`float_opp_seq`、`float_me_seq` | string、string、number、number | in | 浮動數字（序號變更時重播） |
| `shatter_seq` | number | in | 論破：他的鏈碎掉 |
| `pick_act`、`pick_ev`、`pick_claim`、`pick_target` | number、string、string、string | out | 選行動（1 議論、2 截斷、3 拆台、4 打迷糊仗、5 終局截斷、6 承受／放棄、7 §7.5 反駁）、證物、說法、他鏈上的一節 |
| `guard`、`lock`、`skip`、`settings` | event | out | 援護開關、鎖定、播放的下一筆、設定（Esc／F1） |

4.4：論戰結束後的暫時結果框（`grade_text`、`rounds_text`、`outcome_win`、`back_title`）已拿掉；S07 收尾台詞之後步驟結束，由 `d1result` 接手。`hp_me`／`hp_opp` 一律最多兩位小數、不小於 0（章節 §12 表格的寫法）。

UI 側：背景 `bg_d01_parlour.jpg`；左上報頭（`UI_PAPER_MAST`、`UI_PAPER_EXTRA`、`round_text`）與公開紀錄鈕（`UI_V2_RECORD`，或 R：UI 自己的 `Open` 狀態，面板列出 `record`，`BTN_CLOSE` 關閉）；右側塞德里克立繪（五張依 `face`）、名牌、可信度條、破防銅牌、三條量表（三格依段點亮，旁邊 `UI_V2_GAUGE_CALM`／`FLOAT`／`BROKEN`）；上方他的鏈（可點的剪報卡）、中段說法選擇器（左證物、右說法）與預兆欄、我方可信度列、我方的鏈與論破進度、確認列；下方行動列（一般：`UI_V2_ACT_ARGUE`、`UI_V2_ACT_REBUT` 之下的 `UI_V2_REBUT_CUT`／`UI_V2_REBUT_TOPPLE`、`UI_V2_ACT_STALL`、`UI_V2_SUPPORT`；終局：`UI_V2_LAST_CARD_PROMPT`、`UI_V2_ENDGAME_CUT`、`UI_V2_ENDGAME_TAKE`；§7.5：`UI_V2_MY_LAST_CARD`、`UI_V2_ACT_REBUT`、`UI_V2_GIVE_UP_BTN`）與 `UI_V2_LOCK_IN`。播放中整個畫面可點（下一筆），播放帶蓋在中段。鍵盤：1～4、V（援護）、R、Enter（鎖定／下一筆）、Space、Esc／F1。

字串鍵：上述 `UI_V2_*`、`UI_PAPER_MAST`、`UI_PAPER_EXTRA`、`BTN_CLOSE`（`SPK_D01_CEDRIC`、`UI_V2_GIVE_UP_BTN`、`UI_V2_RESULT_ROUNDS` 已由設計的 ui_strings_d01.csv 補上）。

title 追加（v2 demo M2）：`v2demo`（event，out）＝ 主標題下方的「v2 示範關卡」項目（`UI_V2_TITLE_ENTRY`、`CHAP_D01_TITLE`、`UI_V2_DEMO_NOTE`）；`main` 切到 `d1debate`，`d01_debate_ui` 開始 D01 論戰。

## d1warm（v2 示範關卡 D01 的熱身論戰，1280×720；v2 demo M4a）

依據：`v2/11_demo_chapter.md` §2 S04、§3.2；流圖 `flows/d01_warmup.xtflow`（`docs/flows.md` §4.14）。沒有沿用 v1 的 debate 板：v1 熱身是整套論戰畫面的模式 1（行動鈕、反駁、鎖定、揭示），D01 的熱身只有「一個論點、三選一、台詞」，所以做一張小板，沿用 v1 的號外風格（`bg_debate.jpg`、朱紅「號外」、亮起節點的朱紅框、v1 的「失誤 n／3」）。

| port | 型別 | 方向 | 意義 |
|---|---|---|---|
| `title` | string | in | 場景標題（`SCR_D01_S04_TITLE`）。 |
| `miss_text` | string | in | 「失誤 n／3」（`UI_WARMUP_MISS`）。 |
| `point` | string | in | 目前的論點（警督的台詞全文）；空字串隱藏論點框。 |
| `speaker`、`line` | string | in | 正在說的那一行與名牌；名牌空字串隱藏。 |
| `line_seq` | number | in | 每換一行 +1，重播文字出現的演出。 |
| `focus` | number | in | 1 Sherefox 說話（警督變暗）、3 警督說話（Sherefox 變暗）、0 都不變暗。 |
| `choosing` | bool | in | 論點等待選擇：觀察卡可點、提示列顯示、`advance` 不送出。 |
| `obs1`～`obs3` | string | in | 三條觀察（`OBS_D01_W1`～`W3`）。 |
| `pick` | number | out | 選了第幾條觀察（1～3，`set`）；只在 `choosing` 時送出。 |
| `advance` | event | out | 下一行（點畫面或對白框、Enter、Space）；`choosing` 時不送出。 |
| `settings` | event | out | 開設定（Esc、F1）。 |

UI 側實作（板子 `ui/boards/project/D1Warm.dc.html`）：上方號外條（`UI_PAPER_EXTRA`、`title`、右側 `miss_text` 報框）；Sherefox 立繪在左、警督在右（340×510，`focus` 決定誰變暗）；中央論點框（朱紅框，`point` 改變時落下）；其下提示列（`UI_V2_WARMUP_PICK`，`choosing` 時）與三張觀察剪報（`UI_V2_TYPE_OBS`＋編號＋全文；`choosing` 時不透明、可點，滑過變黃）；下方對白框（名牌、台詞、`choosing` 以外顯示「下一行」三角）。鍵盤：1～3 選觀察、Enter／Space 下一行、Esc／F1 設定。

字串鍵：`UI_PAPER_EXTRA`、`UI_V2_WARMUP_PICK`（設計 a853521 已補）、`UI_V2_TYPE_OBS`。

4.4（企劃 a853521）：論點等待選擇時（`choosing`）下方對白框整個隱藏，警督的論點只在上方的論點框；對白框只在其他行出現（Sherefox 的反駁、警督的回應，以及開場、答錯、結果的台詞）。沒有新 port（`#dlg` 綁 `display=choosing | eq(false)`）。

## d1result（v2 示範關卡 D01 的結算畫面，1280×720；v2 demo 4.4）

依據：`v2/11_demo_chapter.md` §13「結算畫面」與 v2 demo 計畫 §2.4 隱藏數值裁定（等級五選一、聲譽的增減明細、好感變化；不顯示聲譽總和、真相度與它的段）。流圖 `flows/d01_end.xtflow`（`docs/flows.md` §4.15）。板子 `ui/boards/project/D1Result.dc.html`（沿用 v1 result 的桌上剪報）。

| port | 型別 | 方向 | 意義 |
|---|---|---|---|
| `win` | number | in | 1 勝、0 敗（等級文字的顏色、勝利時的「結案」印） |
| `grade_text` | string | in | `UI_V2_GRADE_<n>`（只有名稱，沒有數字） |
| `rounds_text` | string | in | `UI_V2_RESULT_ROUNDS`（章 103：這一欄與其他各欄都讀分段引擎的同名輸出，`docs/flows.md` §4.17） |
| `rep` | list<struct{label: string, up: number}> | in | 聲譽的每一項（`UI_V2_REP_*`，有次數的帶 ×n）與方向（1 `UI_V2_REP_UP` ↑、0 `UI_V2_REP_DOWN` ↓；設計字串註明只給方向、不給數字） |
| `fav`、`fav_on` | list<struct{text: string}>、bool | in | 好感變化（`UI_V2_FAVOR_LINE`：名牌＋「+1」／「−1」）；沒有變化時 `fav_on` false，顯示「—」 |
| `next` | event | out | 繼續（按鈕、Enter、Space） |
| `settings` | event | out | 設定（Esc、F1） |

固定文字：`SCR_D01_S08_TITLE`（報頭位置）、`UI_V2_GRADE_LABEL`、`UI_V2_REP_HEAD`、`UI_V2_FAVOR_HEAD`、`UI_PAPER_STAMP_CLOSED`、`BTN_RES_CONTINUE`。

## d1end（v2 示範關卡 D01 的下一章預告佔位，1280×720；v2 demo 4.4）

依據：`v2/11_demo_chapter.md` S11、§13「下一章預告佔位」。沒有流圖：文字是板上的字串鍵（`SCR_D01_S11_L001` 標題、`L002` 佔位文字、`L003` 按鈕），黑底與報紙剪影（純色塊）。`back`（event，out；按鈕、Enter）→ `main` 回到標題（`docs/flows.md` §4.15）；`settings`（Esc、F1）。

paper 追加（4.4）：已知圖 id 加 `d01_wake`（`_blob/paper_d01_wake.jpg`，設計 `images/d01/news_d01_wake.png` 1813×868 轉成 JPEG；在 v1 的鋼版畫框裡 `object-fit: cover`，700×346 的框比原圖略窄，左右各裁一點）。有圖而 `subhead` 空字串時（D01 的開場報紙）`#lead-pic` 帶 `class.nodeck`：不留副標的空位，導言兩欄從頂端排到底（223 px 寬、338 px 高、中文 17／26 px 十三行、英文 15／21.125 px 十六行）；v1 的報紙都有副標，版面不變。無圖（D01 章末報紙）：不再有副標列與空白，內文三欄緊接頭條下方（每欄 378 px；中文 22／34 px 六行、英文 16／29 px 七行，欄高 204／203 px，同樣的位移法）；v1 沒有無圖的報紙。

paper 追加（E5）：無副標的有圖版面（S01）改為一欄：導言 458 px 寬、346 px 高，占滿版畫右側（中文 22／40 px、英文 17／28 px），沒有第二欄與直線（原本的兩欄只排滿一欄，右側留下空欄與一道直線）。無圖版面（S09）新增 `cols`（number，in：1／2）與 `col_h`（number，in：欄高 px），由 `paper` 圖依字數算（`docs/flows.md` §4.15）：`cols` 1 → `#wcols` 帶 `class.one`，一欄 640 px 置中（中文 24／38 px、英文 18／30 px）；2 → 兩欄各 560 px（中文 22／34 px、英文 16／29 px），中間直線，`#wcol-1`／`#wcol-2`／直線的高度綁 `col_h`，第二欄文字 `translate-y` ＝ −`col_h`（位移法）。原本的第三欄拿掉。v1 的報紙不受影響（截圖逐位元組相同）。

vn 追加（4.4）：角色 `irene`（`char_irene.png`，三個位置），S08 L003 用。

## d1inv（v2 示範關卡 D01 的蒐證，1280×720；v2 demo M3）

依據：`v2/11_demo_chapter.md` S05、§13。流圖 `flows/d01_investigate.xtflow`（`docs/flows.md` §4.13）。板子 `ui/boards/project/D1Inv.dc.html`。

| port | 型別 | 方向 | 意義 |
|---|---|---|---|
| `bg` | string | in | 地點的背景 `parlour`／`study`／`basement`／`attic`／`bedroom`／`hall`（`bg_d01_*.jpg`；靈堂、書房、門廳畫上可問話的人：塞德里克、海德太太、艾琳、布里格斯） |
| `hud_title`、`appr_text` | string | in | `SCR_D01_S05_TITLE`；`UI_V2_APPRAISE_LEFT`／`UI_V2_APPRAISE_NONE` |
| `locs` | list<struct{id, name: string, sel, done: bool}> | in | 六個地點分頁（`SCENE_D01_*`）；`done` ＝ 該地點都調查過（銅點） |
| `spots` | list<struct{id, name: string, x, y, w, h, type, state: number}> | in | 目前地點的調查點（矩形，`type` 0 檢視、1 物品、2 人物；`state` 1 ＝ 看過） |
| `book_new` | number | in | 證物清單鈕的紅點（新取得的件數） |
| `popup_on`、`popup_seq`、`popup_title`、`popup_body`、`popup_speaker`、`popup_line`、`popup_got`、`popup_note` | | in | 調查點的彈窗：名稱、描述、亞瑟、評語、`UI_V2_GOT`、`UI_V2_GOT_NOTE`（空字串＝不顯示） |
| `spot`、`pick_loc` | string | out | 點了調查點（彈窗關著時）、地點分頁 |
| `dismiss`、`book`、`notes`、`end`、`settings` | event | out | 關彈窗（點任何地方、Enter／Space／Esc）、證物清單（Tab）、人物筆記（N）、結束蒐證、設定（Esc／F1） |

字串鍵：`UI_V2_EVLIST`（預留列）、`UI_V2_NOTES_PAGE`、`BTN_INV_END`、`BTN_CLOSE`。

## d1book（v2 示範關卡 D01 的證物清單與人物筆記頁，覆蓋層，modal；v2 demo M3）

依據：`v2/11_demo_chapter.md` §3.1～§3.3、§13（證物清單的「私下的看法」、鑑定入口與剩餘次數、人物筆記頁）。可見性由 `main` 決定（§4.1）；內容由 `d01_investigate` 寫。板子 `ui/boards/project/D1Book.dc.html`。

| port | 型別 | 方向 | 意義 |
|---|---|---|---|
| `tab` | number | in | 0 證物清單、1 人物筆記 |
| `cards` | list<struct{id, name: string, psy, sel: bool, mark: string, isnew: bool}> | in | 取得的證物與心理牌；`mark` ＝ `UI_V2_APPRAISED`（已鑑定）或空 |
| `has_sel`、`sel_kind`、`sel_name`、`sel_desc` | | in | 選中的一件：種類（`UI_V2_TYPE_*`）、名稱、描述 |
| `appraisable`、`appraised`、`can_appraise`、`appr_left`、`sel_result` | | in | 可鑑定、已鑑定、鑑定鈕可按、剩餘次數文字、鑑定結果 |
| `remark_speaker`、`remark`、`remark_seq` | | in | 亞瑟的鑑定台詞（鑑定當下顯示，換卡清掉） |
| `opts` | list<struct{id, label: string, sel: bool}> | in | 私下的看法：`-`（`UI_V2_PRIVATE_VIEW_NONE`）與已解鎖的說法（`CLM_D01_*`） |
| `pnotes` | list<struct{kind, name, text: string}> | in | 人物筆記與觀察（調查點給的；熱身的 W1～W3 不列，章 103 也是，`docs/flows.md` §4.17。這一頁不能捲動：五項以上的長文字會超出面板） |
| `pick_tab`、`pick_card`、`pick_opt` | number、string、string | out | 分頁、選卡、選看法 |
| `appraise`、`close`、`settings` | event | out | 請亞瑟鑑定、關閉（×、外圍、Esc／Tab／Backspace）、設定（F1） |

## d1carry（v2 示範關卡 D01 的攜帶選擇，1280×720；v2 demo M3）

依據：`v2/11_demo_chapter.md` S06、§13（攜帶選擇畫面、問亞瑟的意見）。板子 `ui/boards/project/D1Carry.dc.html`。

| port | 型別 | 方向 | 意義 |
|---|---|---|---|
| `phase` | number | in | 0 選擇、1 確認框、2 L010 播放中（點任何地方出發） |
| `count_text`、`full`、`first_hint` | string、bool、string | in | `SCR_D01_S06_L002`；已滿 9 件（章 103：8 件，`docs/flows.md` §4.17）；第一次進入的 `SCR_D01_S06_L001`（之後空） |
| `items` | list<struct{id, name, desc, kind: string, psy, sel: bool}> | in | 取得的證物與心理牌（名稱、描述、種類）；章 103 不列主持人展示的物證 E01 |
| `who1`、`say1`、`who2`、`say2`、`say_seq` | | in | 下方對話框（亞瑟的評語；L004 時第二行是 Sherefox 的 L005；`UI_V2_CARRY_FULL`；L010） |
| `confirm_text` | string | in | `SCR_D01_S06_L009`（留下的東西） |
| `pick_item` | string | out | 拿起／放下一件 |
| `ask`、`confirm`、`back`、`yes`、`no`、`go`、`settings` | event | out | 問亞瑟的意見、確定、返回、確認框的確定／取消、出發、設定 |

字串鍵：`SCR_D01_S06_TITLE`、`UI_V2_CARRY_TITLE`、`UI_V2_CARRY_ASK_ARTHUR`、`UI_V2_CARRY_CONFIRM`、`UI_V2_CARRY_LEFT_HEAD`、`BTN_BACK`、`BTN_OK`、`BTN_CANCEL`、`BTN_CONTINUE`。

title（v2 demo M3）：「v2 示範關卡」項目改為 `set(chapter, 101)`（選 D01 章，`v2demo` 移除）；旁邊的小鈕 `v2dev`（event，out，`UI_V2_DEV_DEBATE` 預留列）＝ 開發入口，直接進入 D01 的論戰列。（已由版本選單取代：見下方「title：版本選單」。）

d1debate（v2 demo M3）：加 `ronpa_ready_text`（string，in：`UI_V2_RONPA_READY`／`UI_V2_RONPA_READY_ISSUE`）；破竹的標籤改用 `UI_V2_F_HACHIKU`（英文 Unstoppable）。cutin（v2 demo M3）：加 `stamp_text`（string，in）與 `stamp` 值 `V2_TR`／`V2_BL`：文字印（右上／左下），字由 `d01_debate_ui` 寫（`UI_V2_STAMP_*`）。

### D01 各畫面追加（E6）

- 板子的範例資料（d1debate、d1inv、d1book、d1carry、d1warm、d1result）：每個 `in` port 的預設值改成空的（清單 `[]`、字串空白、數字 0（`tell_a`／`tell_b`／`tell_star` −1）、bool false），流圖還沒寫的 port 不會露出假的鏈、數字或文字。d1debate 的兩個可信度數字與量條在 `hp_*_max` 為 0 時不顯示。
- d1debate：浮動數字 `#float-me`／`#float-opp` 加 `pointer-events: none`（淡出後仍擋住說法選擇器第 4 列的點擊，5.2 的發現；匯入後落在共用的 `pointer-events: none` 類別）。其他 D01 板子沒有蓋在可點元素上的隱形或裝飾元素（d1inv 的數字徽章、d1debate 的 `#hint-wrap`、cutin 原本就是 `pointer-events: none`）。
- d1debate（V4）：英文的說法選擇器每列標題可換兩行（12／14 px，`line-clamp: 2`，標籤列下移到 30 px；英文的標籤 10 px）；確認列：說法 290 px、目標 330 px、援護 110 px（說法與目標都顯示全名）。鏈上的節（`ochain`／`pchain` 的 `label`）與公開紀錄（`record.label`）收短標（`docs/flows.md` §4.12 E6）。

### d1debate 舞台（v2 舞台試作，分支 `v2-stage`）

| port | 型別 | 方向 | 意義 |
|---|---|---|---|
| `st_l`、`st_c`、`st_r` | string | in | 三個位置的立繪 id（`sherefox`、`cedric`、`arthur`、`baskerville`、`irene`、`martha`、`mrs_hyde`、`briggs`；空字串＝無人）；`cedric` 依 `face` 換表情 |
| `st_l_out`、`st_c_out`、`st_r_out`、`st_*_out_seq` | string、number | in | 剛離開該位置的立繪；序號變更時淡出（200 ms） |
| `st_focus` | number | in | 亮的位置 0～3（vn 的亮暗做法：其他位置變暗；0 都不暗） |
| `st_style` | number | in | 0 對白、1 旁白（筆記樣式，無名牌） |
| `st_spot`、`st_grade`、`st_zoom` | number | in | 聚光（1～3：場景暗到約 45%，該位置一圈柔光）、色調（1 冷、2 暖）、推近（1～3：1.12 倍）；換列時 250 ms 交叉淡化 |
| `st_flash_seq`、`st_shake_seq`、`st_speed_seq` | number | in | 白閃 120 ms、背景與人物震動 300 ms（對白框不動）、集中線 500 ms（在對白框之下） |
| `stage_scene` | bool | in | 戲段播放（試作）：兩邊的可信度也隱藏 |
| `opp_push_seq` | number | in | 截斷成功：塞德里克推近再回來 |
| `st_wait` | bool | in | 播放（或戲段播放器的一列）正在等玩家按下一步：▶ 只在這時顯示，而且畫面上恰好一個。有對白框時在對白框（`#st-more`）；只有系統說明時在說明帶右端（`#st-cap-more`）；操作卡開著時為 false，由卡片自己的 ▶ 表示 |
| `ops_on` | bool | in | 試作的操作卡（`#ops`）：客廳背景變暗、沒有立繪，一張奶油色面板，右下 ▶（卡片一定在等玩家） |
| `ops_stage`、`ops_title` | string | in | 卡片上方的小字（階段）與大字（標題） |
| `ops_t1`～`ops_t4`、`ops_t_note`、`ops_has_t` | string、bool | in | 「桌上」：各段一個籌碼（空字串不顯示）；整個在括號裡的值是淡色文字 `ops_t_note`；`ops_has_t` false 時整段隱藏 |
| `ops_b1`～`ops_b4`、`ops_b_note`、`ops_has_b` | string、bool | in | 「包裡」，同上 |
| `ops_host`、`ops_tell`、`ops_op`、`ops_result` | string | in | 「警督的筆記」、「他的預兆」、「玩家的操作」（最醒目：深綠底、朱紅左線、大字）、「結果」；空字串＝該段隱藏。區段標題 `UI_STG_OPS_*` |

UI 側：`#stage` 在 `#sheet` 最底層，`phase` 1 時淡入（200 ms）；HUD 面板（鏈、說法選擇器、預兆、量表、行動與鎖定、確認列、說明、公開紀錄鈕、塞德里克的頭像）加 `hudp`，`#sheet.stage` 時淡出；報頭與對手可信度留著，我方可信度在舞台上另有一條（報頭下方）。人物進場：滑入 24 px＋200 ms 淡入（`port(st_x)`）。對白框是 vn 的樣子（名牌、台詞、▶），系統台詞是框上方的字幕帶。原本的播放帶 `#band` 拿掉；整個畫面的 `#hit` 照舊（播放中點任何地方＝下一筆）。自訂 shader（v3-op 的 spotlight／speedlines）沒有用：dc 轉換器丟掉 `effect: custom()` 與 effect 參數的關鍵影格，所以聚光是 radial-gradient、集中線是 SVG 三角形。

cutin 追加：`card_no`、`card_title`（string，已在地化）、`card_seq`（number）＝幕的字卡（奶油色紙帶、深墨字、銅線，約 1.8 秒：進、停、出）；`cut_fx_seq`（number）＝集中線與白閃。title 追加：`stagedev`（event，out）＝「開發：演出試作」（`UI_STG_DEV_CHIP`）。（已由版本選單取代：見下方「title：版本選單」。）

### title：版本選單（分支 `v2-stage`）

標題的 v2 項目改成一個入口，點開「選擇版本」面板；兩顆開發小鈕（`v2dev`、`stagedev`）與它們的 port 移除。面板的列來自 `versions` 表（`docs/data-schema.md` §3.3），開關一列只改 `source/staging/versions.csv` 的一格再重建資料。

| port | 型別 | 方向 | 意義 |
|---|---|---|---|
| `menu_open` | event | out | 點了 v2 項目（或焦點在它上面按 Enter／Space）：要求打開面板。UI 不自己開，流圖設 `menu_on`。 |
| `menu_close` | event | out | 面板的「返回」（`BTN_BACK`），或面板裡按 Esc：要求關掉面板。 |
| `menu_on` | bool | in | 面板開著（預設 `false`）。`main` 寫：`menu_open` → true；`menu_close` 或開始了一個版本 → false。 |
| `versions` | `list<struct{title: string, note: string, enabled: bool}>` | in | 面板的列，依 `versions` 表的順序：`title`、`note` 已在地化（寫入當下的語言），`enabled` 為 false 的列不能選。`main` 在啟動與換語言之後各寫一次（`atrium.ui.list`，表來源、`key` 為 `id`）。 |
| `version` | number | out | 選了一列：值為該列在清單（＝`versions` 表）中的索引（預設 −1）。每次選擇送出一次。 |

流圖側（`flows/main.xtflow`，`docs/flows.md` §4.1）：`ui#title.version` → 查 `versions` 的那一列；`enabled` 且起點存在才開始（不然什麼都不做）。`debateOnly` 0：該章 `steps` 的第一列（idx 0），同時寫 `world.verChapter` 再發 `world.verStart`（章自己的流圖據此重置，同 `title.chapter`；`d01inv` 已接）；`debateOnly` 1：該章 kind 為 `d1debate` 的列，`world.d1Dev` true（論戰載入固定的攜帶組）。三列目前的去處：`old` → D01_00、`old_debate` → D01_06（原 `v2dev`）、`trial` → STG_00（原 `stagedev`）。

UI 側（板子 `ui/boards/project/Title.dc.html`）：

- **v2 項目** `#btn-v2`（712×78，`tabindex="0"`，朱紅左線）：小標 `UI_V2_TITLE_ENTRY`、章名 `CHAP_D01_TITLE`、右側深墨底的行動鈕樣字 `UI_V2_MENU_VERSIONS`（196×40）；`UI_V2_DEMO_NOTE` 不再顯示。點擊 → `emit(menu_open)`；`menu_on` 變回 false 時取回焦點。
- **面板** `#v2menu`：蓋住整個標題的深綠半透明遮罩（`bind:display="menu_on"`，吃掉所有點擊，底下的項目都按不到），中央一張 860×524 的新聞紙（奶油底、深墨框、硬陰影，同設定頁）：小標 `UI_V2_TITLE_ENTRY`、大標 `UI_V2_MENU_VERSIONS`、右上「返回」、粗細雙線，下面每列一行（`#ver-list` repeat `versions`）：796×72，章名式的標題（20 px）與一行說明（13 px，單行省略）。`enabled` false 的列：`bind:disabled`（不能點、不能聚焦），舊紙底、虛線框、淡色字，右上虛線銅框標籤 `UI_V2_MENU_WIP`（「製作中」）。打開時播 `menu-in`（遮罩淡入、紙往上 14 px）。
- **鍵盤**：標題原本的慣例只有 `tabindex` 加預設的鍵盤啟用（Tab／方向鍵移焦點，Enter／Space 觸發點擊）；面板沿用：打開時焦點在面板（`focus-trap`，Tab 只在面板裡繞），Tab／↓／↑ 在「返回」與可選的列之間移動（不能選的列跳過），Enter 選一列。Esc 關面板：key 觸發不會往上傳，所以 `key(Escape)` 寫在面板本身、「返回」與每一列上。關掉後焦點回到 v2 項目。
- 面板開著時，目錄三章、設定、離開、語言切換與 v2 項目都 `bind:disabled="menu_on"`（遮罩之外的第二道保險，鍵盤也到不了）。

字串鍵：`UI_V2_MENU_VERSIONS`、`UI_V2_MENU_STAGED`、`UI_V2_MENU_STAGED_DEBATE`、`UI_V2_MENU_OLD`、`UI_V2_MENU_TRIAL`（企劃的 `localization/d01/ui_strings_d01.csv`；設計 d5a9646 的整包匯入〔92a5761〕之後就在 `source/localization/d01/` 裡，不再手抄）、`UI_V2_MENU_OLD_DEBATE`、`UI_V2_MENU_NOTE_*`（五列的說明）、`UI_V2_MENU_WIP`（這三組是遊戲側的，在 `source/localization/stage_placeholders.csv`，英文為草稿）、`BTN_BACK`。不再使用但留著：`UI_V2_DEMO_NOTE`、`UI_V2_DEV_DEBATE`、`UI_STG_DEV_CHIP`。

### D01 各畫面追加（E8，企劃對 E7 未顯示字串的裁定）

- d1debate：新 `in` port（皆 string，預設空字串）：`preview_text`（確認列的 `UI_V2_DMG_PREVIEW`）、`crack_cost_text`（確認列的 `UI_V2_CLAIM_CRACK_COST`）、`desc_text`（一行說明）、`guard_left_text`（援護按鈕上的 `UI_V2_SUPPORT_LEFT`）、`tell_possible`（模糊預兆的 `UI_V2_TELL_POSSIBLE`）、`record_cracks`（公開紀錄標題列的 `UI_V2_RECORD_CRACKS`）；新 `out` port `hover`（string，`set`）：滑鼠進入 截斷／拆台／打迷糊仗／援護 寫 `act2`／`act3`／`act4`／`guard`，進入一列說法寫該列的 `id`，離開寫空字串。`claims` 的 struct 加 `note: string`（`UI_V2_CLAIM_RESTATE`／`UI_V2_CLAIM_VOID`，已在地化；作廢的列 `ok` 0）。算法與條件見 `docs/flows.md` §4.12 E8。
- d1debate 版面：確認列 `#confirm` 加寬到 1256 px（右側塞德里克名牌下方的地板原本空著），依序：說法 290、→、目標 330（拆台與 §7.5）、`#sum-pv` 預估（金色粗體）、`#sum-cc` 代價（560、可縮，淡紅）、援護已佈置。一行說明 `#desc-line`：行動列上方、「反駁」群組標籤右側（left 560、top 598、708×20，深色底、金色左線，`pointer-events: none`，空字串隱藏），中文 13 px、英文 12 px，單行省略。援護按鈕：燈號上移到 48 px，下方 `#guard-n`（剩餘次數）。殘局：最後一張牌提示上方的紅色小標 `#eg-head`（`UI_V2_ENDGAME`）。預兆欄：模糊預兆時在小動作的位置（top 192）顯示 `#tell-pos`。公開紀錄：標題縮為 450 px，右側 `#rec-cracks`（裂紋數，朱紅）；`UI_V2_RECORD_DESC` 在標題下（原有）。說法列：`#clm-note` 接在「已在鏈上」之後（兩者不會同時出現）。
- d1carry：確認框不加第二句問句。曾加過 `#c-ask`（`UI_V2_CARRY_LEFT_ASK`），企劃裁定移除：`SCR_D01_S06_L009` 本身已以「確定嗎？」結尾；確認框回到 `#c-k`、`#c-t`、`#c-no`、`#c-yes` 四個元素，按鈕位置不變，d1carry 沒有新增 port。
- d1end：上方加小標 `#title`（`UI_V2_NEXT_PLACEHOLDER`）；按鈕改為 `UI_V2_BACK_TITLE`（`SCR_D01_S11_L003` 不再顯示）；`SCR_D01_S11_L001`／`L002` 不變。
- d1book：人物筆記頁的 `UI_V2_NOTES_DESC` 原本就在頁首（不變）。

### 章 103 的蒐證寫法（`docs/flows.md` §4.18；在章 101 這些 port 一律空字串／false／0）

| UI | port | 型別 | 方向 | 意義 |
|---|---|---|---|---|
| d1inv | `popup_line2` | string | in | 亞瑟的話下面她的念頭（第二步）；空字串＝不顯示。名牌是固定的 `SPK_SHEREFOX`（`#pop-spk2`，朱紅色），框為朱紅左線；值變更時播 `l2-in`（220 ms 淡入上移） |
| d1inv | `popup_body` | string | in | （既有）空字串時整段隱藏：一行彈窗（重複台詞、等著的念頭、對話之後）沒有描述 |
| d1book | `remark_more`、`remark_next` | bool、event | in、out | 亞瑟的鑑定台詞之後還有她的一句：台詞框右下 ▶（`#remark-more`）；點台詞框 → `emit(remark_next)`（只在 `remark_more` 時） |
| d1book | `thoughts_on`、`thoughts_dy`、`thought1`～`thought3` | bool、number、string | in | 證物卡上她到目前的念頭（`#thoughts`，在台詞框的位置 top 224，`translate-y` ＝ `thoughts_dy`：沒有鑑定列時 −58）；名牌固定 `SPK_SHEREFOX`；空字串的列隱藏 |
| vn | `quick_off` | bool | in | true 時快捷列（自動、快轉、紀錄）隱藏（對話中，那三個鈕沒有作用） |

vn 新增的背景 `d01_study`、`d01_basement`（`bg_d01_study.jpg`、`bg_d01_basement.jpg`，與 d1inv 共用）與角色 `martha`、`cedric_uneasy`（`char_martha.png`、`char_cedric_uneasy.png`，與 d1inv／d1debate 共用）。重新 import 用 `xtframe-import dc ui/boards -o ui/project`（0.15.0），其他 UI 的改寫以 `git checkout` 還原。

## d1sdebate（分段論戰畫面，1280×720；分支 `v2-stage`）

依據：字串 `ref/data/d01s_drama/ui_strings_d01.csv` 的 `UI_V2_SEG_*`／`SYS_D01_SEG_*`；引擎介面 `docs/debate-engine-v2.md` §10；何時演什麼 `docs/debate-drama-v2.md`、`ref/routes_acts_lines.md`。板子 `ui/boards/project/D1sDebate.dc.html`（從 `D1Debate.dc.html` 複製）。流圖 `flows/d01s_debate_ui.xtflow`（`docs/flows.md` §4.16；d1debate 的產生器的變體 `d01s`）。

流圖實作時的修正（2026-12-24）：
- `ev_table` 的「沒有證物的那一列」：列的 `id` 是 `NOEV`，名稱 `UI_V2_SEG_NO_EVIDENCE`（「（不憑證物）」，遊戲側字串）；抓住他的話在「桌上」的最前。
- `ent_wrong_text`：「答錯 {n}／{max}」是遊戲側字串 `UI_V2_SEG_ENTRY_WRONG`，進入事態中一直顯示（含 0）。新增靜態文字 `UI_V2_SEG_ENTRY_PROMPT`（「用哪件事頂回去？」，遊戲側字串，企劃之後會加同一個鍵）：`ent_choose` 時顯示。進入事態的標頭（`#ent-head`：小標、提示、答錯次數）從舞台中央上方搬到報頭那一條（`left 222, top 8, 586×42`，段落標頭在進入事態時是空的），不再蓋住站在中間的警督的臉。
- `res_title`：遊戲側字串 `UI_V2_SEG_RES_WIN`／`_LOSE`；`res_grade` ＝ `UI_V2_GRADE_LABEL`＋全形空白（英文 `": "`）＋`UI_V2_GRADE_<n>`；`res_s<i>` ＝ `UI_V2_SEG_N`＋全形空白（英文 `": "`）＋`UI_V2_SEG_RESULT_*`。
- `ronpa_ready`／`ronpa_ready_text`：依 16.7（決勝、他破防、`all`，或 `some` 而站著的決勝節數＋1 ≥ 需要的節數；`none` 與決勝之前一律不亮），文字一律 `UI_V2_RONPA_READY`；`show_ronpa`（舊的鏈長進度）在分段畫面是 false。
- `stage_scene`：只在進入事態中為 true（兩邊的可信度隱藏）；論戰裡的戲段照常顯示可信度。
- 戲段的字卡列（`fx` `card`）只播 `ui#cutin` 的字卡，不在對白框重複標題、不等玩家（1.8 秒後自己往下）。
- 說法列：高 52 px（原 48），標籤列 `top` 32（英文 22），選中時 2 px 的框不再切到標籤；`#cls` 列距 56 px。確認列 `#sum-claim` 寬 400 px（原 290；最長的英文說法 “Clock restarted when the lights died” 36 字放得下）。英文時主張面板的狀態籤（`.thc`）10 px、`#th-chip` 從 left 100 起 126 px，“Not yet put forward” 不再壓到 “HIS POSITION”。

說法層級的戲接上時的修正（2026-12-24 之後）：
- `hp_me`／`hp_opp`：分段畫面寫整數（四捨五入、不小於 0；試玩的時限截圖是「168.78 / 230」）。系統台詞裡的數字照舊最多兩位小數。d1debate（不分段）照舊兩位小數，沒有改。
- `preview_text`：說法會被記下或擋下（`d1sClaimSource` 不是 `table`）時是空字串；警告已經說這一回合會落空。
- 段落標頭（`seg_title`、`seg_topic`、`seg_r1`／`seg_r2`、`seg_score`、`seg_round_text`）從第 1 段開場（`method_open` 的字卡）起就寫，不再空到第 1 回合；主張、目標、站住的節、筆記照舊從第 1 回合起。
- 進入事態：她出示的觀察卡不再當她的台詞播。答對不播任何東西；答錯時卡的字放在系統字幕（`sys_line`，沒有名牌）。
- 字卡（`ui#cutin` `card_no`／`card_title`）：企劃 c2f76b4 起是「第 1 段」／「翻案」、「第 2 段」／「指認」、「決勝」／「定罪」，英文 “Part 1” / “Clearing His Name”、“Part 2” / “Naming the Culprit”、“Final” / “Proving It”（中文在全形空白、英文在 `": "` 切開，同原本的規則）。

階段不對玩家明說（企劃 16.14，使用者裁定 2026-12-24；字串 1403865、戲段 0bbc7af）：
- 報頭的總回合數（`round_text`「第 n 回合／16」）也拿掉（企劃 771a88e，進入事態與論戰中都不顯示；結果框的 `res_rounds` 照舊）；`#round` 元素刪除，報頭名稱垂直置中。d1debate 照舊。
- 拿掉的 port：`seg_title`、`seg_round_text`、`seg_score`、`seg_r1`、`seg_r2`（段的編號與名稱、圓點、已贏幾段、這一段第幾回合）、`seg_goal`、`seg_links`（主張面板只留他的主張與狀態）、`res_score`。標頭只剩一行 `seg_topic`，放在原本標題的位置、用標題的字級。
- 進入事態的小標 `#ent-k`（`UI_V2_SEG_ENTRY`）拿掉；提示與答錯次數照舊。
- 字卡沒有了（企劃刪掉三張字卡列）：分段畫面不寫 `ui#cutin` 的 `card_*`。
- 筆記：每談完一件事多一行 `note_done1`／`note_done2`（`UI_V2_SEG_NOTE_DONE_WIN`／`_LOSE`，`{topic}` 填該段的事由），一直留到最後，排在待議的一筆之前；`note_text` 是待議的一筆，或兩者都沒有時的空狀態。
- 結果框 `res_s1`／`res_s2`：與筆記同一行字（事由＋誰有理），沒有段的編號。
- 亞瑟的意見：選擇中的新鈕 `#btn-ask`（`UI_V2_CARRY_ASK_ARTHUR`，提示氣泡上方；鍵盤 A）送 `ask`；他的意見（`UI_V2_SEG_GOAL`，決勝時 `UI_V2_SEG_BREAK_*`）由流圖寫進提示氣泡（`hint`／`hint2`，名牌亞瑟），到下一回合顯示為止。氣泡縮成各 176×101（中文 13／18 px 4 行、英文 11／13 px 6 行）。

本節只列與 d1debate 的差異：下面沒有提到的 port 與 d1debate（含「d1debate 舞台」與 E6／E8 追加）同名、同型別、同意義。每個 `in` port 預設為空（空字串、0、false、`[]`），流圖寫入之前不露出假的內容。

拿掉的 port：`ev_list`（由 `ev_table`＋`ev_bag` 取代），以及操作卡 `#ops` 的全部 port：`ops_on`、`ops_stage`、`ops_title`、`ops_t1`～`ops_t4`、`ops_t_note`、`ops_has_t`、`ops_b1`～`ops_b4`、`ops_b_note`、`ops_has_b`、`ops_host`、`ops_tell`、`ops_op`、`ops_result`。

| port | 型別 | 方向 | 意義與上限 |
|---|---|---|---|
| `seg_topic` | string | in | `UI_V2_SEG_TOPIC`（「現在談：…」）：標頭唯一的一行，從第 1 段的開場起；中文 22 px、英文 17 px 粗體，單行，寬 580 px（超出時省略號）。空字串時標頭與細直線隱藏 |
| `thesis_label` | string | in | 這一段他的主張卡的標籤（已在地化）；最多兩行（中文 15 px 約 14 字一行；英文 14 px 約 30 字一行）。空字串時狀態籤不顯示 |
| `thesis_state` | number | in | 0 還沒提出、1 在他的鏈上、2 被打掉、3 收回手上（`d1sThesisStatus` 的 `unsaid`／`on_chain`／`down`／`back_in_hand`）；右上的狀態籤：0 與 3 為 `UI_V2_SEG_THESIS_UNSAID`（虛線框）、1 為 `UI_V2_SEG_THESIS_ON`（朱紅底）、2 為 `UI_V2_SEG_THESIS_DOWN`（綠底，標籤加刪除線） |
| `ev_table` | list<struct{id, name: string, sel: bool, exhibit: bool}> | in | 證物欄「桌上」那一組（`d1sTable` 的順序，加上沒有證物的那一列）；`id`、`name`、`sel` 與點擊（`set(pick_ev, item(id))`，選擇中才收）同 `ev_list`；`exhibit` true＝主持人展示的物證，列右側加小籤 `UI_V2_SEG_EXHIBIT` |
| `ev_bag` | list<struct{id, name: string, sel: bool, src: number}> | in | 「包裡」那一組（`d1sBag`）；欄位與點擊同上（不灰掉，跟桌上的列一樣可點）；`src` 1＝用它會被記下（列右緣金色細線）、2＝會被擋下（朱紅細線）、0＝沒有細線 |
| `note_done1`、`note_done2` | string | in | 談完的事（第 1、2 段結束後）：`UI_V2_SEG_NOTE_DONE_WIN`／`_LOSE`（`{topic}`＝該段的 `UI_V2_SEG_D01_TOPIC_<n>`）；寬 216 px，中文 13 px 最多 2 行、英文 12 px 最多 3 行；空字串時不佔位置（直排的 flex） |
| `note_text` | string | in | 警督的筆記：待議的一筆（`UI_V2_SEG_NOTE_ITEM`，`{topic}`＝它所屬段的事由），沒有待議也沒有談完的事時是空狀態 `UI_V2_SEG_NOTE_EMPTY`，否則空字串（都由流圖寫）；寬 216 px，中文 13 px 最多 3 行（約 48 字）、英文 12 px 最多 4 行 |
| `note_on` | bool | in | 有待議的一筆：面板改金色底、金框，字改粗體正體（空狀態是淡色斜體） |
| `warn_text` | string | in | 鎖定前的警告（`UI_V2_SEG_WARN_NOTE`（`{topic}`＝說法所屬段的事由）／`WARN_NOTED`／`WARN_PAST`，可接 `UI_V2_SEG_WARN_NOTE_PSYCH`）；空字串隱藏。最多 3 行：中文 14 px 60 字、英文 11 px 190 字 |
| `warn_kind` | number | in | 1＝會被記下（金色底、深墨字）、2＝會被擋下（朱紅底、淺色字）；左側深色「!」條，整塊輕微脈動。鎖定鈕照常可按 |
| `ent_on` | bool | in | 進入事態進行中：報頭那一條的提示（`ent_choose` 時）與 `ent_wrong_text`（沒有小標，16.14） |
| `ent_wrong_text` | string | in | 「答錯 1／3」（流圖組字；空字串隱藏） |
| `ent_choose` | bool | in | 三張觀察卡出現（對白框與字幕帶之上）；同時隱藏兩個 ▶ |
| `ent_c1`、`ent_c2`、`ent_c3` | string | in | 三張卡的字（`ENT_D01_*`，已在地化）；最多中文 16 字（18 px，一行）、英文 60 字（16 px，兩行） |
| `ent_pick` | number | out | 點了第幾張卡：`set(ent_pick, 1／2／3)`（同 `pick_act` 的做法，每次都送出，同一張連點兩次也送兩次）；鍵盤 1、2、3（`ent_choose` 時） |
| `res_on` | bool | in | 論戰後的結果（同操作卡的樣子：客廳變暗、奶油色面板）；整個畫面吃掉點擊 |
| `res_title`、`res_grade`、`res_rounds` | string | in | 勝利／敗北的一行（36 px，單行，約 20 字／英文 40 字）、評價（24 px）、回合數（15 px） |
| `res_s1`、`res_s2` | string | in | 談過的事各一行，與筆記同字（`UI_V2_SEG_NOTE_DONE_WIN`／`_LOSE`＋事由，例「談過：筒子是怎麼打開的（狐狸小姐有理）」）；17 px（英文 16 px），最多兩行；沒談到的事是空字串（隱藏） |
| `res_back_text` | string | in | 結果框的鈕的文字（章 103，`docs/flows.md` §4.17）：只玩論戰的列（`world.d1Dev`）`UI_V2_BACK_TITLE`「回到標題」，整章 `BTN_RES_CONTINUE`「繼續」。板上不再有固定字串 |
| `ask` | event | out | 「問亞瑟的意見」（`#btn-ask`，選擇中；鍵盤 A）：流圖把亞瑟的意見寫進提示氣泡（`hint`／`hint2` 中亞瑟那一格，沒有就第一個空格），不是引擎的輸入、不花回合 |
| `res_back` | event | out | 結果框的鈕（文字是 `res_back_text`）：只玩論戰時回到標題（`world.d1sBack`），整章時結束步驟（接結算）；`res_on` 時 Enter、Space 也送出 |

流圖側的約定：
- 進入事態時 `phase` 寫 1（舞台淡入、HUD 淡出、`#hit` 照舊：點畫面任何地方＝`skip`，讓警督的台詞往下走）；卡片在 `#hit` 之上，點卡片只送 `ent_pick`，不送 `skip`。`ent_choose` 時 ▶ 由板子隱藏，不必改 `st_wait`。
- 結果出現時 `phase` 寫 2（不是 1），Enter／Space 才不會同時送 `skip`。
- 證物的點擊與 `pick_ev` 和 d1debate 相同；包裡的說法不改寫指令（§10.2），只在鎖定前寫 `warn_text`／`warn_kind`。

UI 側（與 d1debate 不同的版面）：
- **報頭與標頭**（12..812 × 6..52）：左側一小塊是報頭（`UI_PAPER_MAST` 15 px、`UI_PAPER_EXTRA` 小籤，沒有回合數）；細直線；`seg_topic` 一行（226..806）。報頭在舞台上也留著，所以播放時看得到現在談什麼。
- **公開紀錄鈕**從報頭旁移到右欄、心理量表下方（824..974 × 274..306，150 px 寬）。
- **塞德里克**改成半身（右欄 982..1268 × 60..306，圖縮到 286 寬、只露上半），名牌在半身下緣（1000..1250 × 272..306）。
- **預兆欄**移到右欄下方（824..1084 × 312..556，大小不變）；它右側（1092..1268）上方是「問亞瑟的意見」鈕（176×30），下面兩個提示氣泡（各 176×101，中文 13／18 px 4 行、英文 11／13 px 6 行）。
- **他的鏈** 98 px 高（56..154）。**說法選擇器** 560×262（12..572 × 158..420）：左側證物欄 240 px 寬，「桌上」標題、桌上各列、「包裡」標題、包裡各列，每列 18 px（不捲動）：任何分法的 10 列加兩個標題、加上空的那一組的「—」一行都放得下；空的一組顯示標題與「—」（不用字串）。右側說法欄 300 px（標題寬 202）。
- 說法選擇器右側（580..816）：**他的主張**面板（158..226，朱紅左線：`UI_V2_SEG_THESIS`、狀態籤、標籤）與**警督的筆記**（232..446，`UI_V2_SEG_NOTEBOOK`，一直顯示；談完的事、待議的一筆由上往下排）。
- **我方可信度**列 32 px（424..456），**我方的鏈** 460..558；浮動數字跟著下移 8 px。
- **行動列**縮短（692 px）：議論 136、截斷／拆台 各 128、打迷糊仗 150、援護 112；殘局與 §7.5 的提示 300、兩顆鈕各 180。**警告**在行動列與鎖定鈕之間（714..1104 × 622..706），**鎖定鈕** 156 px 寬（1112..1268）。確認列、一行說明位置不變。
- 舞台（`#stage` 的人物、光、一次性效果、字幕帶、對白框）與 d1debate 相同；`#st-more`、`#st-cap-mark` 各多包一層 `ent_choose | not`。
- 裝飾或隱形的覆蓋元素（警告、提示氣泡、半身、卡片的外框）都是 `pointer-events: none`；卡片本身與結果面板吃點擊。

靜態字串鍵（新）：`UI_V2_SEG_TABLE`、`UI_V2_SEG_BAG`、`UI_V2_SEG_EXHIBIT`、`UI_V2_SEG_THESIS`、`UI_V2_SEG_THESIS_UNSAID`、`UI_V2_SEG_THESIS_ON`、`UI_V2_SEG_THESIS_DOWN`、`UI_V2_SEG_NOTEBOOK`、`UI_V2_CARRY_ASK_ARTHUR`（攜帶畫面的同一個鍵）；沿用：`UI_V2_BACK_TITLE` 與 d1debate 的全部靜態鍵。流圖要組的字（不在板子上）：`UI_V2_SEG_D01_TOPIC_*`、`UI_V2_SEG_TOPIC`、`UI_V2_SEG_GOAL`、`UI_V2_SEG_BREAK_*`（亞瑟的意見）、`UI_V2_SEG_NOTE_EMPTY`、`UI_V2_SEG_NOTE_ITEM`、`UI_V2_SEG_NOTE_DONE_*`、`UI_V2_SEG_WARN_*`、`ENT_D01_*`。16.14 起不顯示：`UI_V2_SEG_N`、`_FINAL`、`_ENTRY`、`_D01_1..3`、`_ROUND`、`_LINKS`、`_SCORE`、`_RESULT_*`（`tests/check_d1_strings.py` 的不顯示清單）。
