# 資料表規格（Ch.1～3 原型）

狀態：場景 BGM 2026-11-07（`bgmCues`，§14；`--import-staging`，§0.1）。M5b 2026-11-06（`script.cue`；G-01／S-01 的說明與 G-01 的固定理由）。M2 草案 2026-11-06（`papers` 欄位重整、`script.sceneKey`／`playable`）。產生器：`tools/build_data.py`（`uv run tools/build_data.py`）。本文件說明 `data/*.json` 與 `strings/*.csv` 的每一張表、每一欄的型別與意義，以及從哪一份來源、哪一節推導而來。遊戲規則以設計文件為準；本文只描述資料。

## 0. 總則

### 0.1 指令

| 指令 | 作用 |
|---|---|
| `uv run tools/build_data.py` | 重新產生全部表格與字串表，並執行驗證（錯誤 → 結束碼 1，不寫檔） |
| `uv run tools/build_data.py --check` | 只驗證，不寫檔 |
| `uv run tools/build_data.py --import-localization <dir>` | 先把新的在地化包複製進 `source/localization/`，再建置 |
| `uv run tools/build_data.py --import-staging <dir>` | 先把設計 repo 的 `staging/`（`<dir>`）中的 cue 表 `bgm_cues_ch01-03.csv` 複製進 `source/staging/`，再建置（§14） |

只用標準函式庫；腳本帶 PEP 723 標頭，`tools/pyproject.toml` 供 `cd tools && uv run build_data.py` 使用。

### 0.2 來源（全部在專案內）

| 來源 | 內容 |
|---|---|
| `source/localization/` | 在地化包（2026-11-06 第六批：1696 個鍵，加上場景名 `SCENE_CH0x_*`、`UI_TAG_SEP`、`UI_STAGE_*`、`HS_CH03_01_NOTE_REPORT`、`G-01_DESC`／`G-01_REASON`／`S-01_DESC`、`UI_DEB_NOSOPH_REASON`、`UI_DEB_PREVIEW_HACHIKU`；第五批起含 Ch.4 開場報紙、45 個調查點名稱 `HS_*`、`UI_PAPER_*`、標題畫面 `UI_TITLE_*`／`UI_CHAP_NO`；報紙 `_SUB` 文字已去掉「第二版：」「內文：」標籤）原樣複製：`strings.json`、`ui_strings.csv`、`tutorial.csv`、`evidence_ch01-03.csv`、`script_ch01-03.csv`、`glossary.csv`、`README.md` |
| `source/staging/staging_ch01-03.csv` | 每一行劇本的 VN 演出（背景、立繪站位、說話焦點、文字樣式）；見 §3.1 |
| `source/staging/bgm_cues_ch01-03.csv` | 設計的逐場景 BGM cue 表（設計 repo `staging/`，設計總覽 §十一；原樣複製，`--import-staging`）；見 §14 |
| `source/tags/tags_ch01-03.csv` | 每張證物卡與每個節點的「類別：值」標籤（§0.4），抄自 10-cases 各章「標籤值」表 |
| `docs/design/01-systems.md` | §1.2、§1.3（以程式解析表格）、§1.5（解析鑑定揭露的類別）、§1.8、§2.8、§3.1、§3.3、§6.1、附錄 A |
| `docs/design/02-numbers.md` | §一（前期欄，解析）、§四（類型權重，解析）、§五（各案主導權／節點上限／主張傷害，解析；說明文字中的「Ch.n 鑑定 k 次」覆寫 01-systems §1.3 的鑑定次數） |
| `docs/design/10-cases-ch01-04.md` | 各章「場景與登場人物」「證物表」「對手行為表」「調查點」（解析；調查點表是 `hotspots` 的唯一來源，§5）；其餘條目以常數寫在腳本內並註明出處 |
| `docs/rulings.md` | 設計裁決 B15、B16、B20、A4、C1～C4，以常數寫在腳本內（以裁決編號註記） |

來源優先序（不一致時）：數值總表 ＞ 系統規格 ＞ 各章設計 ＞ 完整劇本 ＞ 設計總覽；裁決紀錄優先於尚未同步的快照。

### 0.3 格式

- 表格：XTAtrium 08 §8.2 的 JSON 表。每檔是平面物件陣列，值只有 number／bool／string，沒有 null、沒有巢狀；每一列的欄位與順序相同，同一欄的型別相同（產生器驗證）。表名合 `[a-z][A-Za-z0-9]*`，欄名合 `[A-Za-z_][A-Za-z0-9_]*`。
- 列順序固定（各表註明排序依據），LF 換行，UTF-8 無 BOM。沒有值的字串欄寫 `""`，沒有值的數字欄寫 `0`（另有說明者除外，例如 `-1`）。
- 文字格只放**字串鍵**，不放顯示文字。多值格以 `,` 分隔、無空白（適用 `atrium.table.has` 與 `atrium.coll.addAll`）。
- 字串表：`strings/zh-TW.csv`、`strings/en.csv`，RFC 4180 兩欄 `key,text`、首列為標頭 `key,text`，依鍵的字元序排序。兩檔的鍵集合完全相同。

### 0.4 標籤（裁決 C4、D8、D11、D13）

機器形式：`<類別>:<slug>`（例 `place:boiler_room`）。類別 id：

| 設計用語 | id |
|---|---|
| 時間 | `time` |
| 地點 | `place` |
| 人物 | `person` |
| 物理、物理特性 | `phys` |
| 醜聞 | `scandal` |

標籤來源是 `source/tags/tags_ch01-03.csv`（UTF-8，標頭列 `owner,category,value,slug,grazing,hidden,police,note`），一列一個標籤，內容抄自 10-cases 各章「標籤值」表（證物表與節點表）：

| 欄 | 意義 |
|---|---|
| owner | 證物 id（`E01_01`、`G-01`、`S-01`）或節點 id（`CH01_N1`、`CH02_T1`、`CH03_W1`） |
| category | 類別的設計用語（上表左欄） |
| value | 值的設計用語（例：鍋爐室），必填 |
| slug | 值的機器形式，`[a-z0-9_]+`，必填；＝在地化包 `TAG_<類別>_<SLUG>` 鍵的 slug 小寫（例 `boiler_room`、`0530`、`2200_2230`）。同一個 `category:slug` 在所有列必須是同一個 value |
| grazing | `擦邊`（表中 ※）→ 此標籤列入 `grazingTags`；空白＝非擦邊 |
| hidden | 表中「需鑑定」欄：`medical`（醫療）／`mech`（機械）／`no`（—，一開始就揭露）。只有證物可隱藏，且證物的鑑定類型必須能揭露它（醫療 → medical／dual，機械 → mechanical／dual） |
| police | `yes`：信任度 ≥ 3 時警方驗屍報告直接揭露此隱藏標籤（01-systems §3.1；目前只有 E03_01 的時間與蒸汽窒息）；必須是 hidden 標籤 |
| note | 備註（不進資料） |

S-01 依裁決 D11 用 G-01 的值，全部標擦邊。設計的「需鑑定」欄覆寫 01-systems §1.5 的類別預設（裁決 D8），所以建置不再依類別推導隱藏標籤。

標籤顯示鍵（裁決 D13）：`TAG_<TIME|PLACE|PERSON|PHYSICAL|SCANDAL>_<slug 大寫>`（類別名與 `UI_TAG_<類別>` 相同），例 `TAG_PLACE_BOILER_ROOM`、`TAG_PHYSICAL_BOILER_PRESSURE`；slug 與在地化包的鍵一致。表 `tags`（§13）列出每個標籤與它的鍵；46 個鍵都由在地化包提供（2026-11-06 第二批）。在地化包缺某個鍵時，建置以 zh-TW＝表中的值、en 暫同 zh-TW 補上，並以一則警告列出。

### 0.5 驗證（建置時執行）

錯誤（建置失敗）：標籤檔標頭不符、標籤缺 value 或 slug、同一 slug 對應兩個值、`hidden` 不是 medical／mech／no 或與證物的鑑定類型不符、非證物標籤被隱藏、`police=yes` 但標籤沒隱藏、`policeTags` 不是 `hiddenTags` 的子集、沒有鑑定類型的證物有隱藏標籤、節點或證物沒有標籤；表名／欄名不合法；值為 null 或巢狀；同欄型別混用；id 重複；任何表引用的字串鍵不在兩份字串表中（含多值的 `lines`）；引用不存在的證物（`hotspots.yields`、`nodes.refutedBy`、`opponents.hand`、`script.evidence`、`evidence.golden`）、節點（`evidence.refutes`、`script.node`、`opponents.tailNode`）、調查點、對手、報紙群組；標籤類別未知、slug 不合法、`hiddenTags`／`grazingTags` 不是 `tags` 的子集；在地化備註或劇本行無法分類；調查點（§5）的 id 格式錯誤、區域沒有 slug（`ZONE_SLUGS`）、一個點產出超過 2 張卡、`HOTSPOT_*` 常數與設計表的文字（「論戰後」「只在缺少 G-01 時出現」「事件中已取得」）不一致、`_NAME` 鍵缺少、檢視點沒有 `_NOTE`、產出證物的點有 `_NOTE`、設計表有／沒有提示但 `_HINT` 鍵沒有／有、各章列數與表頭句「共 n 個調查點，m 個產出證物、k 個只寫進案件筆記」不符（條件點不計入 n）、同一張證物由兩個點產出、佔位矩形超出 1280×720 或同一場景內重疊、`phase` 不在 `investigate`／`postDebate`、`requires` 格式錯誤；演出檔的驗證項（§3.1）；必需證物（`REQUIRED`）不在證物表、不是一般／關鍵、不由調查點或事件取得（`obtain` 必須是 `hotspot` 或 `event`）、`required` 與 `obtainable` 不符，或非一般／關鍵證物 `obtainable=true`（裁決 D2、D3）；章節步驟不符裁決 D5（每章必須以恰好一個 S01 paper 步驟開頭，除 Ch.3 末尾的最終報紙外沒有其他 paper 步驟，S01 不得是非 paper 步驟）；章首報紙沒有導言 `bodyKey`、`pictureId` 不是板子已知的鋼版畫 id（`PAPER_PICTURES`）、`page2HeadKey` 與 `page2BodyKey` 只有一個有值。

警告（照常輸出）：各章數量與 01-systems §1.3 不符（場景、調查點、一般／關鍵／劇情證物；調查點數不含條件點）；調查點名稱／案件筆記／提示的 zh-TW 與設計表文字不同；刻度÷調查點不在 0.65～0.75；純情報調查點比例偏離 40% 超過 10 個百分點；主張節點少於節點上限；在地化與 10-cases 證物表的等級／鑑定／類別不同；證物的非擦邊標籤類別與 10-cases 證物表的類別不同（擦邊值可以落在類別欄以外；全為擦邊的 S-01 比對全部標籤）；`TAG_` 顯示鍵不在在地化包（en 暫用 zh-TW）；對手小動作的在地化 zh 與 10-cases 對手行為表不同。

## 1. `chapters`：章節（每章一列，依章號）

| 欄 | 型別 | 意義 | 來源 |
|---|---|---|---|
| id | number | 章號 1～3 | — |
| key | string | `CH01`… | — |
| titleKey | string | 章名字串鍵 `CHAP_0n_TITLE` | 在地化包；缺鍵時才由結案筆記行（`SCR_CH0n_S0x_L002`）的「案件名稱：…。」擷取 |
| phase | string | `early`（前期） | 02-numbers §一 |
| scenes | number | 設計的場景數 | 01-systems §1.3（解析） |
| hotspotsDesign | number | 設計的調查點數 | 同上 |
| commonDesign／keyDesign／storyDesign | number | 設計的一般／關鍵／劇情證物數 | 同上 |
| ticks | number | 懷錶刻度；`-1`＝不限 | 同上（Ch.1「不限（教學）」） |
| appraisals | number | 鑑定次數 | 同上；02-numbers §五「Ch.2 鑑定 3 次」覆寫（Ch.2＝3） |
| appraisalUnlocked | bool | 可鑑定（Ch.2 起） | 01-systems §1.5 |
| assistUnlocked | bool | 援護可用（Ch.2 起） | 10-cases Ch.1 結算、TUT_01_19 |
| sophistry | bool | 論戰可出詭辯 | Ch.1：劇本「本章教學尚未解鎖」；Ch.2～3：裁決 B20 |
| sophistryReads | bool | 詭辯對補強算破竹「讀對」 | 裁決 B20（Ch.4 前不算）、01-systems A-15 |
| states | string | 本章生效的狀態，多值：`hachiku`（破竹）、`konju`（困獸）、`shisshu`（失守） | 01-systems A-15 共通：Ch.1 僅預覽、Ch.2 只有破竹、Ch.3 起全部 |
| trustShown | bool | 顯示警督信任度 | 01-systems §3.1（Ch.3 起） |
| trustDebate | bool | 主論戰勝 +1／敗 −1 | 01-systems §3.1 變動表（警督參與案件） |
| trustNotoriety | bool | 結算惡名 ≥ 3 → −1 | 01-systems §3.1（全部案件） |
| trustDeferred | bool | 本章的信任度變動暫存到下一章開始才套用 | 01-systems §3.1（Ch.2） |
| police | bool | 警察參與案件 | 01-systems §3.1 |
| warmup | bool | 有熱身小論戰 | 01-systems §4.1（SCR_WARMUP：Ch.3 起） |
| missToHand | bool | 漏證進對手手牌 | 01-systems A-13（Ch.1 不進） |
| playerHp | number | 我方主導權 | 02-numbers §一 |
| breakPct | number | 論破扣對手最大主導權的百分比 | 02-numbers §一 |
| breakLine | number | 破防線（百分比）；`0`＝無限制 | 02-numbers §一 |
| breakStrong | number | 論破門檻：強攻證物張數 | 01-systems A-8（前期：1 件強攻） |
| breakChain | number | 論破門檻：實證連鎖張數 | 01-systems A-8（前期：2 張以上） |
| tailPenalty | number | 尾聲答錯扣血 | 02-numbers §一 |
| tailRounds | number | 尾聲回合數 | 02-numbers §一 |
| debate | string | 主論戰對手 id（`opponents.id`） | — |
| openPaper | string | 章首報紙群組（`papers.group`）；即章節交界的合併報紙（§9） | 裁決 D5 |
| endPaper | string | 章末報紙群組（`papers.group`）；只有最後一章（Ch.3）有值＝`CH04_OPEN`（原型結尾，裁決 E1），Ch.1～2 為空白（章節交界只有一份報紙，在下一章開頭，見 §9） | 裁決 D5、E1 |
| next | number | 下一章章號 | — |

## 2. `steps`：章節步驟（依章號、idx）

| 欄 | 型別 | 意義 |
|---|---|---|
| id | string | `CH0n_ii` |
| chapter | number | 章號 |
| idx | number | 章內順序，0 起 |
| kind | string | `paper`／`vn`／`warmup`／`investigate`／`board`／`debate`／`result`／`end`（原型結尾「待續」卡，只出現在最後一步，裁決 E1） |
| sub | string | `paper`：`open`（章首合併報紙）或 `transition`（Ch.3 之後的最終報紙 `CH04_OPEN`）；`vn`：`daily`／`event`／`notes`（結案筆記）；其他空白 |
| scene | string | 該步驟對應的劇本場景（`script.scene`，例 `S02`）；章首報紙為 `S01`；`board`、最終報紙與 `end` 空白 |
| arg | string | `paper` → `papers.group`（D01 章末報紙是 `D01_CLOSE`：依版本換成 `D01_CLOSE_<d1Paper>`）；`warmup`／`debate` → `opponents.id`；`investigate`／`board` → 章 key（`CH0n`，查 `hotspots.chapter`、`evidence.usable`）；`end` → 卡片文字的字串鍵 `UI_TO_BE_CONTINUED`；其他空白 |

推導：依劇本每個場景的標題（`L001`）判定種類——含「報紙頭版」→ paper/open、「熱身小論戰」→ warmup、「主論戰」→ debate、「蒐證」→ investigate、「結算」→ result、「結案筆記」→ vn/notes、「日常」→ vn/daily、「事件」→ vn/event（依此順序比對）。`investigate` 之後插入 `board`（線索板沒有劇本場景，01-systems §4.1）。裁決 D5：每章開頭只有**一個** paper 步驟（`sub=open`、`scene=S01`、`arg=CH0n_OPEN`），它是章節交界的合併報紙，不再有獨立的 S01 vn 步驟，章末也不再有轉場報紙步驟；只有最後一章（Ch.3）末尾保留一個 paper 步驟（`sub=transition`、`arg=CH04_OPEN`：Ch.4 的開場合併報紙，側欄刊 Ch.3 結果），之後是 `end` 步驟（「待續」卡，`arg=UI_TO_BE_CONTINUED`）；Ch.4 本身不在範圍內（裁決 E1）。裁決 D6：`result` 步驟播放劇本的結算台詞；`NEWS_*` 結果頭條只出現在下一份報紙的側欄（§9），不在結算步驟播放。論戰台詞庫 `S90` 不是步驟。

每章步驟序列（Ch.1～3）：

| 章 | 序列 |
|---|---|
| Ch.1 | paper(S01) → vn daily(S02) → vn event(S03) → investigate(S04) → board → debate(S05) → result(S06) → vn notes(S07) |
| Ch.2 | paper(S01) → vn daily(S02) → vn event(S03) → investigate(S04) → board → debate(S05) → result(S06) → vn notes(S07) |
| Ch.3 | paper(S01) → vn daily(S02) → vn event(S03) → warmup(S04) → investigate(S05) → board → debate(S06) → result(S07) → vn notes(S08) → paper transition(`CH04_OPEN`) → end(`UI_TO_BE_CONTINUED`) |

## 3. `script`：劇本行（每行一列，依章、場景號、行號）

v2 示範關卡 D01（M4a）：`localization/d01/script_d01.csv` 中步驟表會播的場景 S01～S04（`tools/build_data.py` `D01_SCRIPT_SCENES`）也是這張表的列，排在 v1 之後：`chapter` 101、`sceneKey` `D01_Sxx`、場景標題 `SCR_D01_Sxx_TITLE`（`seq` 0、`kind` heading、不播放），其後是 L 列（`seq` ＝ 行號；文本重寫後插入的行在行號後加一個字母，例如 `L002A`，`seq` ＝ 行號 ＋ 字母序／10，排在該行號之後）；說話者鍵為 `SPK_D01_<slug>`（在地化包有時）或 `SPK_<slug>`（沒有時由 CSV 的說話者兩欄產生，同 v1）。演出在 `source/staging/staging_d01.csv`（同欄位，本倉庫撰寫）。S04 的列由熱身畫面讀說話者，不經 vn。4.3 加入 S07：L001～L003 的 `cue` 為 `pre`、L012～L015 `postWin`、L017～L019 `postLose`（`D01_S07_CUES`，由 `dialogue` 播放）；其他 S07 行（L004～L011、L016）沒有 cue，由論戰畫面播（`dialogue` 在論戰步驟只找有 cue 的列，同 v1 論戰場景的逐字稿）。`BEAT_D01_*`／`REACT_D01_*`／`TELL_D01_*` 的說話者沒有字串時同樣產生（`SPK_MARTHA`、`SPK_IRENE`）。

| 欄 | 型別 | 意義 |
|---|---|---|
| id | string | 劇本行 id，`SCR_CH0n_Sss_Lnnn`；`SCR_CH0n_Sss_Fnnn` 是取代該場景某些 L 列播放的另一支（目前只有 Ch.3 S04 F001～F004：熱身失敗的收尾，在地化包 2026-11-06），排在該場景的 L 列之後；`SCR_CH0n_Sss_Wnnn` 是熱身出示錯卡時警督的反駁（裁決 G5：Ch.3 S04 W001＝OBS_CH03_01、W002＝OBS_CH03_02；在地化備註「when OBS_… is presented」指名對應的觀察卡），排在 F 列之後 |
| chapter | number | 章號 |
| scene | string | `S01`…；`S90`＝論戰台詞庫 |
| sceneKey | string | 章與場景的複合鍵 `CH0n_Sss`（例 `CH01_S02`）；流圖以單欄 `atrium.table.find` 找場景（`scene` 只在章內唯一） |
| seq | number | 場景內行號（`L` 的數字；`1` 是場景標題；`F` 列為 1000 ＋ 數字，`tools/build_data.py` `VARIANT_SEQ`；`W` 列為 2000 ＋ 數字，`RETORT_SEQ`） |
| kind | string | `heading`（場景標題，L001）、`subheading`（場景中的小標，例 Ch.3 S07 L009「（尾聲：碼頭）」）、`evidence`（證物描述）、`staging`（純演出行）、`branch`（分支標記）、`note`（備註，不播放）、`line`（有說話者的一般行；含旁白、系統、報紙） |
| speaker | string | 說話者字串鍵 `SPK_*`；`line` 以外為空白 |
| text | string | 顯示文字的字串鍵（＝id） |
| branch | string | 這行所在的分支：`win`／`lose`；分支標記本身也帶值；沒有分支時空白 |
| round | number | 論戰／熱身場景中所在回合（由系統行「（第 n 回合…」起算，延續到下一個回合標記）；其他場景 0 |
| act | string | 論戰／熱身場景中，行首括號註記的行動：`tell`（預兆）、`assert`、`rush`、`reinforce`、`trap`、`rebut`、`rebutBreak`（反駁論破）、`solid`（實證連鎖）、`solidBreak`、`sophistry`、`observe`、`cutin`（截斷）、`shaken`（動搖）、`hint`（亞瑟提示）、`misjudge`（警督誤判）、`appraised`（鑑定後）、`tail`（尾聲・玉石俱焚）、`present`（出示）；沒有則空白 |
| node | string | 這行指向的主張節點（行首括號的 `N1`，或系統行的「亮起節點：N1」）→ `nodes.id` |
| evidence | string | 這行涉及的證物，多值：蒐證場景取自在地化備註 `evidence Exx_nn`；論戰行取自行首括號（「出示 A＋B」「實證連鎖，A→B」） |
| appraisal | bool | 此行是鑑定台詞（在地化備註含 `appraisal`） |
| banner | string | 演出行中的書法大字／印章：`【大字：X】`→ `CUT_*`、`【印：X】`→ `STAMP_*`（以 ui_strings 中 zh-TW 文字對應；`破竹×n` 取 `STAMP_HACHIKU`），多值依出現順序 |
| inactive | bool | 在地化備註寫「Not triggered in this chapter」或「not yet unlocked」（本章不會觸發，保留供重玩） |
| playable | bool | 對白播放器會顯示的行：`kind = line` 且 `inactive = false` 且不在 `S90`（論戰台詞庫由 `tells` 表供論戰使用，不逐行播放）。規則見下 |
| cue | string | 論戰／熱身場景中在 vn 播放的時機（`docs/flows.md` §4.2）：`pre` 論戰畫面開啟之前；`wrong:<證物 id>` 熱身中出示該觀察卡、`MSG_WARMUP_WRONG` 之後（裁決 G5，只有 W 列）；`postWin`／`postLose` 論戰結束後、結算之前，只在勝利（熱身：通過）／其他結果（含 Ch.1 未達成；熱身：失敗）時（`post`〔不論結果〕目前沒有列使用）；空白＝不在 vn 播放（推薦路線的逐字稿）。其他場景一律空白。規則見下 |
| bg | string | 這行的背景 id（`vn.bg`）：`office_night`、`office_day`、`kitchen_morning`、`clockshop`、`dock_fog`、`barge_deck`、`boiler_room`、`debate`，空字串＝新聞紙底。來自演出檔（§3.1） |
| slot_l、slot_c、slot_r | string | 左／中／右立繪的角色 id（`vn.slot_*`），空字串＝無人。來自演出檔 |
| focus | number | 說話位置：0 無（旁白、系統、報紙）、1 左、2 中、3 右；指向的位置一定有人。來自演出檔 |
| style | number | 文字樣式（`vn.style`）：0 對白、1 亞瑟筆記旁白、2 系統／報紙／證物描述等非人物文字。來自演出檔 |

`playable` 的規則只看 `kind`、`inactive` 與場景：`line`（含旁白、系統、報紙行；`style` 2 的非人物文字也照樣顯示，所以 `style` 不影響可播放）為 true；`heading`、`subheading`、`evidence`、`staging`、`branch`、`note` 為 false。分支行（`branch` 有值）仍是 true，由播放器依結果另行篩選；`S90` 一律 false（其中的 `inactive` 行都在 `S90`）。哪一種畫面播放某行由它所屬場景的步驟種類決定（`steps.kind`：vn、result、debate…），不由本欄決定。

`cue` 的規則（`tools/build_data.py` `script_cues`）：論戰與熱身場景的可播放列，從場景開頭到第一列「回合數 ≥ 1 或玩家行動（`act` 為 present、rebut、rebutBreak、solid、solidBreak、sophistry、observe）」之前是 `pre`（Ch.1 S05 L002、Ch.2 S05 L002、Ch.3 S06 L002；Ch.3 S04 L002～L004：系統行、警督的誤判、亞瑟的鑑定後說明）。結束後的台詞依 20-script 以常數 `DEBATE_POST` 列出：Ch.1 S05 L027～L035 `postWin`（論破後亞瑟招認；敗北的另一支由 S06 的 lose 分支敘述）；Ch.2 S05 L041～L042 `postWin`（尾聲裡 Wolfhart 以咖啡杯擋下配重，只發生在尾聲反駁成功時；出錯牌是 L047 的另一句）；Ch.3 S04 L006～L009 `postWin`（熱身通過時警督收場）與 F001～F004 `postLose`（熱身失敗：失誤 3 次、本案信任度 2 時取代 L006～L009，在地化備註）。常數（每個場景一串 (cue, seq 起, seq 迄)）指到的列必須全是可播放列、不能同時有兩個 cue，否則是錯誤。

不產生 `expr`（立繪表情）、`cmd`、`next`：劇本沒有寫明，不自行設計。`bg`、立繪與焦點、樣式由演出檔（§3.1）補上，劇本行文字與數量不因此改變。

### 3.1 演出檔 `source/staging/staging_ch01-03.csv`

UTF-8，LF，有標頭：`id,bg,slot_l,slot_c,slot_r,focus,style,note`。每個 `script.id` 恰好一列（含場景標題 L001 與論戰台詞庫 S90）；`note` 只供人讀，不進資料表。建置時逐欄併入 `script`，缺列、多列、重複、未知 id 都是錯誤。

驗證（錯誤）：`bg` 必須在背景集合內；`slot_*` 必須是角色 id 或空字串，同一列不得重複；`focus` 0～3 且不為 0 時對應的位置必須有人；`style` 0～2。允許的角色 id：`sherefox`、`arthur`、`baskerville`、`victor`、`wolfhart`、`valet`（Ch.2 費奇）、`partner`（Ch.3 皮爾斯），以及尚無立繪的佔位 id（英文名的小寫 slug，之後 UI 補立繪）：`holloway`、`gresham`、`tommy`、`old_tom`。新增背景或角色要同時改 `docs/ui-contracts.md`（vn 一節）與 `build_data.py` 的 `STAGING_*` 常數。

撰寫規則：
- 背景依場景標題與 10-cases 的場景表；場景換地點時，在劇本寫明的那一行換。報紙場景與純筆記場景用空字串。論戰場景（含熱身）用 `debate`；論戰結束後回到現實對話的行換回原地點（備註註明）。蒐證場景 Ch.3 S05 依調查點所在地（§5.1）逐行換背景。
- 站位：Sherefox 在她出場的場景一律站左；場景的主要對手站右；第三人站中。角色在自己第一句台詞（或舞台指示寫明出場／被點名在場）時上場，留到場景結束或劇本寫明離開；場景內位置不跳動。同場超過三人時，沉默最久的人下場讓位（備註註明）。論戰場景從第一列起雙方都在場。
- `focus`＝該行說話者的位置；旁白、系統、報紙、證物描述、演出行、分支標記為 0。場景標題與論戰台詞庫（S90）不會當作對白播放：背景取所屬場景、三個位置空、`focus` 0、`style` 2。
- `style`：說話者是人物 0；`旁白（亞瑟筆記）` 1；其餘（系統、報紙、證物描述、演出、備註、分支、場景標題）2。

### 3.2 論戰的舞台（v2 舞台試作）：`d1Stage`、`d1StageLine`

分支 `v2-stage`。論戰畫面在播放時變成舞台（`docs/flows.md` §4.12 舞台、`docs/ui-contracts.md` d1debate 舞台）。`tools/build_data.py` `build_stage` 產生兩張表；未知的人名、表情或演出詞彙都讓建置失敗並指出那一列。

- **`source/staging/d1_scenes/*.csv`**：企劃交付的全部戲段表（設計 repo `v2/demo/*_scenes.csv`，原樣複製，UTF-8 帶 BOM；本分支用的是 `origin/v2` dda6c30：`entry_scenes.csv`、`method_scenes.csv`、`act1_scenes.csv`、`act3_scenes.csv`、`ending_scenes.csv`）。每個檔案同欄：`scene, condition, line, speaker, zh-TW, existing_id, left, center, right, cedric_face, light, fx, line_condition`；場景 id 跨檔唯一（重複＝錯誤）。`condition`／`line_condition` 目前只是說明，原樣進表，不執行。`act3_scenes.csv`、`ending_scenes.csv`（`D1_SCENES_LENIENT`）裡用到建置不認得的人名或詞彙的戲段，以警告跳過；其他檔案必須整個建得起來。
- **`source/staging/d1_scenes_local.csv`**：企劃還沒寫、試作要用的戲段（本倉庫寫，欄位同上；企劃的檔案維持原樣副本）。目前 `method_noted_E11`（一列：Sherefox 說 `CLM_D01_11A_LINE`，左 Sherefox、中空、右塞德里克鎮定）。
- **`source/staging/d1_show.csv`**：試作的播放清單，`scene,skip_lines`（`skip_lines` ＝ 不播的行號，空白分隔）。字卡就是戲段表中 `fx` 為 `card` 的列（`zh-TW` 以全形空白分成小字與大字），不另加。`END` 列不是戲段：`show_before_scene` 為 `END` 的操作卡放在這裡（下述）。
- **`source/staging/d1_trial_ops.csv`**：試作的操作卡（設計 repo `v2/demo/trial_ops.csv`，`origin/v2` 8aa87fc，原樣複製）：`step, show_before_scene, stage, title, table, bag, host_note, tell, player_op, result`。每張卡放在播放清單中 `show_before_scene` 那個戲段之前（`END` ＝ `d1_show.csv` 的 `END` 列）。第 1～3 列以摘要稱呼三張觀察卡；建置以明確的對照（`D1_OPS_ENTRY`：「搜身沒找到附錄」→ ENT1、「海德太太親自來接」→ ENT2、「囚車還沒到」→ ENT3）在 `table` 與 `player_op` 裡換成 **`source/staging/d1_debate_data_acts.json`**（設計 repo `v2/demo/debate_data_acts.json`，原樣副本）`acts.entry.cards` 的正式文字。文字成為佔位字串 `OPS_D01_<step>_<STAGE|TITLE|TABLE_n|TABLE|BAG_n|BAG|HOST|TELL|OP|RESULT>`（zh-TW 必須與換字後的檔案一致，英文是草稿）；區段標題 `UI_STG_OPS_TABLE`／`_BAG`／`_HOST`／`_TELL`／`_OP`／`_RESULT`。
- **`source/staging/d1_debate_staging.csv`**：`key,center,light,fx,note`，真正論戰的播放台詞（字串鍵）逐句的演出覆寫；可以是空表。`card` 不允許（會改變播放的等待）。
- **`source/localization/stage_placeholders.csv`**：沒有既有字串鍵的戲段台詞的佔位鍵 `STG_D01_<scene>_<line>`（字卡：`_NO`、`_TITLE`）、操作卡的 `OPS_D01_*` 與區段標題、開發入口與試作章名；zh-TW 是戲段表（操作卡表）的副本（不一致時建置失敗），英文是本倉庫的草稿翻譯。台詞含 `{claim}` 的列另有試作專用字串 `<鍵>_SHOW`（建置以 `CLM_D01_11A` 的文字填入，兩種語言；不在 CSV 裡）。

**`d1Stage`**（每個戲段的每一列，依檔案順序）：`id`（`<scene>:<line>`）、`scene`、`seq`、`who`（說話者鍵；旁白與字卡空白）、`text`（`existing_id`，否則佔位鍵；字卡空白）、`textShow`（試作播放的文字鍵：同 `text`，台詞含 `{claim}` 時是 `_SHOW` 鍵；目前只有 `recall:1`）、`style`（0 對白、1 旁白：無名牌、筆記樣式）、`slot_l`／`slot_c`／`slot_r`（立繪 id：`sherefox`、`cedric`、`arthur`、`baskerville`、`irene`、`martha`、`mrs_hyde`、`briggs`）、`face`（塞德里克：鎮定 0、不安 1、被逼到角落 2、動怒 3、罪惡感 4）、`focus`（說話者所站的位置 1～3；旁白、字卡或說話者不在台上 0）、`light`／`fx`（原文）與拆開的 `spot`（`spot_l|c|r` → 1～3）、`grade`（`cold` 1、`warm` 2）、`zoom`（`zoom_l|c|r` → 1～3）、`flash`、`shake`、`speed`、`card`（0／1）、`cardNo`／`cardTitle`（字卡的小字與大字鍵，由「第一幕　翻案」以全形空白拆開）、`condition`、`lineCondition`、`showcase`（試作播放清單 `d1_show.csv` 的 `skip_lines` 之外的列；目前 `method_win` 跳過第 2 列，它是第 1 列的另一個版本）。

**`d1StageLine`**：`key`、`center`（立繪 id 或空白）、`spot`、`grade`、`zoom`、`flash`、`shake`、`speed`（同上）。

**`d1Ops`**（每張操作卡一列）：`id`（`ops_<step>`，即播放清單裡的項目）、`step`、`before`（`show_before_scene`）、`stage`、`title`、`t1`～`t4`（`table` 以「／」拆開的各段，每段一個籌碼；最多 4 段，超過＝錯誤）、`tNote`（`table` 整個在全形括號裡時，例「（同上）」：以淡色文字顯示）、`b1`～`b4`／`bNote`（`bag`，同上）、`host`、`tell`、`op`、`result`（字串鍵；空白＝該區段不顯示）。

章 102 「演出試作」：`steps` 一列 `STG_00`，種類 `d1show`，`arg` ＝ `d1_show.csv` 的場景依序以逗號連接，每張操作卡 `ops_<step>` 插在它的戲段之前（`build_data.stage_playlist`）：`entry_open`、`ops_1`、`entry_reason_1`、`entry_answer_1`、`ops_2` …、`entry_win`、`ops_4`、`method_open`、`ops_5`、`method_land_W1A`、`ops_6`、`method_noted_E11`、`deflect_method`、`ops_7`、`method_cut_06A`、`ops_8`、`method_win`、`ops_9`、`recall`、`act1_land_11`（跳過第 1 列：說法台詞在 `method_noted_E11` 已說過）；最多 48 項（`gen_debui_v2.PLAYLIST_MAX`）。真正的遊戲裡三個 `entry_reason_*` 之後要等玩家選觀察卡，試作直接接著播答案的戲段。

### 3.3 標題的版本選單：`versions`

分支 `v2-stage`。標題 v2 項目的「選擇版本」面板（`docs/ui-contracts.md`「title：版本選單」、`docs/flows.md` §4.1）的列。來源 `source/staging/versions.csv`（本倉庫寫），`tools/build_data.py` `build_versions` 依 `order` 排序寫成 `data/versions.json`，`game.json` 的 `tables.versions`。面板的列號就是表的列號（`title.version`）。

| CSV 欄 | 表欄 | 型別 | 意義 |
|---|---|---|---|
| `id` | `id` | string | 列的代號（`[a-z][a-z0-9_]*`，不重複；測試以它找列） |
| `order` | `order` | number | 面板上的順序（整數，不重複；表依它排序） |
| `title_key` | `titleKey` | string | 列的標題字串鍵 |
| `note_key` | `noteKey` | string | 一行說明的字串鍵 |
| `chapter` | `chapter` | number | 要開始的章（`steps.chapter`） |
| `debate_only` | `debateOnly` | number | 0：從該章 idx 0 的列開始（整章）；1：從該章 kind 為 `d1debate` 的列開始，`world.d1Dev` true（固定攜帶組） |
| `enabled` | `enabled` | bool（CSV 0／1） | false：面板上淡色、標「製作中」，點了什麼都不做 |

目前五列，全部啟用：`staged`（章 103 整章：步驟 `D01S_00` 起，`docs/flows.md` §4.17）、`staged_debate`（章 103 只玩論戰，啟用：步驟 `D01S_06`，kind `d1sdebate`，`docs/flows.md` §4.16）、`old`（章 101 整章）、`old_debate`（章 101 只玩論戰：原本的開發入口 `v2dev`）、`trial`（章 102：原本的 `stagedev`）。

章 103「分段論戰」的步驟（`tools/build_data.py` `STAGED_STEPS`，由 D01 的 `D01_STEPS` 推出；`docs/flows.md` §4.17）：`D01S_00` `paper`（S01，`D01_OPEN`）→ `D01S_01` `vn`（S02）→ `D01S_02` `vn`（S03）→ `D01S_03` `vn`（scene `search_permit`，取代 D01 的熱身 S04）→ `D01S_04` `d1investigate`（S05）→ `D01S_05` `d1carry`（S06）→ `D01S_06` `d1sdebate`（S07，`flows/d01s_debate_ui.xtflow`）→ `D01S_07` `d1result`（S08）→ `D01S_08` `paper`（S09，`D01_CLOSE`）→ `D01S_09` `d1notes`（S10）→ `D01S_10` `d1end`（S11）。`build_versions` 的規則不變：`debate_only` 1 要該章有 `d1debate` 或 `d1sdebate` 的列，`debate_only` 0 要該章有 idx 0 的列。分段畫面的五個字串 `UI_V2_SEG_ENTRY_WRONG`、`UI_V2_SEG_ENTRY_PROMPT`、`UI_V2_SEG_NO_EVIDENCE`、`UI_V2_SEG_RES_WIN`／`_LOSE` 原本是遊戲側的草稿，企劃 c403928 起由他們的 `localization/d01/ui_strings_d01.csv` 提供（文字與草稿相同），已從 `source/localization/stage_placeholders.csv` 拿掉。

章 103 的劇本列：S02、S03 與結局的場景用 D01 的列（場景鍵 `D01_Sxx`，`tools/gen_flows.py` `scene_key` 對章 101 與 103 相同）；只有過場 `search_permit` 是新的列（`build_staged_script`）：chapter 103、場景 `search_permit`、場景鍵 `D01_search_permit`、`id` 與 `text` ＝該行的字串鍵 `SCN_D01S_search_permit_<行>`（`tools/d1s_strings.py` `scene_text_key`，經 oracle 的讀表讀 `ref/data/d01s_drama/bridge_scenes.csv`）、`seq` ＝行號、`speaker` ＝場景檔的說話者鍵；演出不在演出檔，直接由場景檔的 left／center／right 換成 vn 的立繪（塞德里克 `cedric_composed`），`focus` ＝說話者所在的格，背景 `d01_hall`（接在 S03 的門廳之後）。`bgmCues` 給這六行 S03 最後一行生效的 cue（設計表 README 規則 1：cue 一直生效到下一個 cue；場景沒有自己的 cue）。

**開一列**：把該列的 `enabled` 改成 1，`uv run tools/build_data.py`（再 `xtatrium pack` 不需要：表是遊戲資料，不在 UI 包裡）。`build_data` 檢查：字串鍵存在、數字欄是整數、`debate_only`／`enabled` 為 0 或 1；`enabled` 的列其章要有步驟列，`debate_only` 的還要有 `d1debate` 或 `d1sdebate` 列、整章的要有 idx 0 的列，否則建置失敗。新增一列：CSV 加一行與它的兩個字串（遊戲側字串放 `source/localization/stage_placeholders.csv`），不必改流圖或板子。


### 3.4 分段論戰的戲（`d01s`）：`d1sScene`、`d1sSceneRow`、`d1sSceneCond`、`d1sSceneFlag`、`d1sSceneReplace`、`d1sSceneEntry*`

給分段論戰畫面的表（播放規格 `docs/debate-drama-v2.md`；引擎 `docs/debate-engine-v2.md` §10）。`tools/build_data.py` `build_staged` 產生，**直接用 oracle 自己的讀表**：`ref/src/sherefox_ref/v2/drama.py` 的 `load()`（讀 `ref/data/d01s_drama/` 的設計表複本，表外的值一律 `DramaDataError`）與 `flow_tables()`，跟引擎表（`tools/gen_debate_v2.py` 透過 `load_chapter`）同一個原則：畫面與 oracle 不會把 CSV 讀成兩種樣子。更新程序：換掉 `ref/data/d01s_drama/` 的複本（與 `ref/data/d01s_debate.json`）→ `uv run tools/build_data.py`。檢查：`uv run tests/check_d1s_data.py`。

表名用分段引擎的前綴 `d1s`（§10.1：兩個引擎不共用名稱；另外 `world.d1Scene` 已是舞台播放器的訊號），播放規格 §3 的 `d1Scene`／`d1SceneRow`／`d1SceneCond` 就是這裡的 `d1sScene`／`d1sSceneRow`／`d1sSceneCond`。

**字串**（`tools/d1s_strings.py`，以後每個產生器都用它）：

- `source/localization/d01s/strings_d01s.csv`（`ID, zh-TW, en, source, note`）由建置從複本產生（`--check` 時比對，過期＝錯誤），不要手改。`source`：
  - `ui`：`ui_strings_d01.csv` 裡遊戲還沒有的 `UI_V2_SEG_*`、`SYS_D01_SEG_*`；
  - `acts`：`acts_strings.csv` 裡遊戲還沒有的 ID，用原 ID；
  - `override`：`acts_strings.csv` 裡遊戲已有、文字不同的 ID（播放規格 §1「同名字串」），以 **`D1S_<ID>`** 加入，原鍵不動（不分段的章照舊用原文字）；
  - `scene`：戲段檔（含 `bridge_scenes.csv`）`existing_id` 空白的每一行 `SCN_D01S_<scene>_<line>`（zh-TW 取戲段檔，英文取 `scenes_en.csv`；沒有英文時用 zh-TW，建置警告列出）；
  - `card`：字卡行（`fx` `card`）另拆 `SCN_D01S_<scene>_<line>_NO`／`_TITLE`（zh-TW 以全形空白、英文以 `": "` 拆開；給 `d1Stage` 同樣的 `cardNo`／`cardTitle`）。
- 只加不改：已有的字串一個字都不變；鍵撞到已有的鍵＝錯誤。
- `staged_key(id)`：有覆寫時 `D1S_<id>`，否則 `id`。`scene_text_key(scene, line)`：該行的 `existing_id` 經 `staged_key`，或 `SCN_D01S_…`。分段畫面顯示的鍵一律經過這兩個函式；條件與旗標比對用的是**原 ID**（下表的 `key`、`swap_key`、`lines`）。

**`d1sScene`**（`flow_tables()["scene"]` 原樣，索引一列，順序＝`scene_index.csv`）：`no`、`scene`、`kind`（1 scene／2 prefix）、`stage`（0 進入事態、1..N 段、N＋1 決勝、−1 any）、`events`（位元：`1 << 事件代碼`，播放規格 §1.1）、`claims`（`|` 分隔，空＝任何）、`card`（空＝任何）、`cond`（`d1sSceneCond` 的條件號，0＝恆真）、`next`（0 無、1 scene、2 line、3 do）、`next_scene`（索引列號，−1）、`next_line`（字串 ID）、`next_do`（1 land_noted_claim、2 break）、`once`；另加 `nextKey`（`staged_key(next_line)`）。

**`d1sSceneRow`**（`flow_tables()["row"]` 原樣，依索引順序、每段戲依行號；不在索引裡的 `search_permit` 不列）：`scene`（索引列號）、`line`、`who`（`SPK_*`；旁白、字卡空白）、`key`（`existing_id`，空＝新台詞）、`ident`（`<scene>:<line>`）、`left`／`center`／`right`／`face`／`light`／`fx`（原文）、`cond`（逐行條件）、`swap_claim`／`swap_key`（換詞，同序 `|` 分隔）、`claim_fill`（1＝台詞有 `{claim}`）；另加：

- `sceneName`、`text`（`scene_text_key`）、`swapText`（`swap_key` 各自經 `staged_key`）；
- `d1Stage` 的演出編碼（§3.2，同一個函式 `stage_codes`，所以舞台元件照舊能顯示）：`style`、`slot_l`／`slot_c`／`slot_r`、`faceCode`（＝`d1Stage.face` 的數字；`face` 欄是 `flow_tables()` 的原文）、`focus`、`spot`、`grade`、`flash`、`shake`、`speed`、`zoom`、`card`、`cardNo`／`cardTitle`（字卡行；`text` 仍是整句的鍵）。戲段用到編碼不認得的人名、表情、燈光或 fx 詞＝建置錯誤（列出全部）。

**`d1sSceneCond`**（`flow_tables()["cond"]` 原樣）：條件的 DNF 一個詞一列：`cond`（1..）、`clause`（1..）、`code`（詞代碼 1～14，播放規格 §2.2）、`op`（0 無、1 `=`、2 `>=`、3 `<=`、4 `>`、5 `<`）、`arg`、`neg`（1＝要不成立）、`text`（詞的原文，給人看）。條件成立＝某個子句的全部列成立。

**`d1sSceneFlag`**（藉口旗標，播放規格 §2.3，`drama.FLAGS` 順序＝`dF<idx>`）：`idx`、`flag`、`lines`（播出這些字串之一時設，原 ID `|` 分隔；戲段行的 `key`／換詞後的鍵也算）、`scenes`／`sceneNos`（這些戲段播完時設：名稱／索引列號）、`readConds`（讀它的條件號：詞代碼 12 `arg`＝`idx`，或 13 `arg`＝`idx`／−1）、`readScenes`（`requires` 是那些條件的戲段）、`readRows`（逐行條件是那些條件的行，`<索引列號>:<line>`）、`readBy`（章節資料 `drama.excuse_flags.read_by` 原文，給人看）。

**`d1sSceneReplace`**（主戲段除了自己各行的 `key` 之外取代的預設台詞，播放規格 §5.1 第 3 條、§7）：`scene`（索引列號；依事件的是 −1）、`sceneName`、`event`（事件代碼；依戲段的是 0）、`key`（原 ID）、`text`（`staged_key`）。`drama.EXTRA_REPLACED`（`any_07` → `BEAT_D01_07A_1`）與 `drama.EVENT_REPLACED`（`round_limit` → `UI_V2_TIME_UP`）。

**進入事態**（`load_chapter("d01s").acts.entry`；引擎的 `d1sEntryCard`／`d1sEntryReason` 沒有字串鍵）：

- `d1sSceneEntry`（一列）：`failAt`（累計答錯幾次失敗）、`limitWon`／`limitLost`（第 1 段的回合上限）、`reasons`、`cards`（個數）。
- `d1sSceneEntryReason`：`idx`（0 起）、`reason`（理由 id）、`answer`（正確的卡）、`answerKey`。
- `d1sSceneEntryCard`：`idx`、`id`（`ENT1`…）、`key`（`ENT_D01_<n>`，`lines.entry_card_key` 經 `staged_key`）。

### 3.5 章 103 的蒐證寫法：`d1sInvThought`、`d1sInvView`、`d1sTalk` 與對話的劇本列

設計：`v2/24_investigation_talk.md`（企劃 c2f76b4）。來源是設計表的位元組複本 `source/staging/d1s_inv/`（`investigation_reactions.csv`、`investigation_views.csv`、`talk_scenes.csv`、`talk_index.csv`；README 記設計 commit），`tools/d1s_inv.py` 讀取，`tools/build_data.py` 在分段論戰的字串之後呼叫。更新程序：換掉複本 → `uv run tools/build_data.py`。流圖的用法見 `docs/flows.md` §4.18。

**字串**：`source/localization/d01s/strings_d01s_inv.csv`（`ID, zh-TW, en, source, note`）由建置產生（`--check` 比對，過期＝錯誤），不要手改。zh-TW 取設計表；設計沒有英文，英文取本倉庫手寫的 `source/localization/d01s/inv_en_drafts.csv`（`ID, en, note`；**每一列都是草稿**，note `DRAFT`，等企劃重寫）。沒有草稿的鍵、草稿多出的鍵、撞到已有字串的鍵＝建置錯誤。`source`：

- `thought`：`INV_D01S_<目標>_<時機>`；目標＝證物（`E01`…`E12`、`P1`），只有調查點的列（target 是「案件筆記」「PN3 前半」「PN2」）用調查點 `HSnn`；時機＝`FOUND`（發現時）、`A01`／`A02`／`A04`（鑑定之後）、`PN3`／`PN4`（有筆記時）、`OBS01`（有觀察 OBS_D01_01 時）。29 列。
- `view`：`INV_D01S_VIEW_<說法>`（`new_view_text`），30 列。
- `talk`：`TLK_D01S_<場景>_<行>`（`existing_id` 有值時用它，不另建；目前七段都沒有），80 列；`repeat`：`TLK_D01S_<場景>_REPEAT`（`repeat_line`），7 列。

建置同時驗證：每列念頭的 `original`／`arthur` 等於該調查點現有的 `HS_D01_nn_DESC`／`_ART`（zh-TW），看法的 `current_label` 等於 `CLM_D01_<說法>`、`text_id` 是 `CLM_D01_<說法>`；對話的 `gives` 等於該調查點在 `data/d01/d1Hotspot.json` 給的東西（證物、筆記、成對筆記的後半；「案件筆記（…）」＝什麼都不給）；對話的人站在右邊。

**`d1sInvThought`**（設計表順序）：`id`（鍵去掉 `INV_D01S_`）、`ev`（證物；只有調查點的列空白）、`spot`（`HSnn`）、`when`（`found`／`appr`／`note`）、`need`（`appr` 的鑑定 id、`note` 的筆記 id `PN3`／`PN4`／`OBS01`）、`text`（字串鍵）。

**`d1sInvView`**：`claim`、`evidence`、`label`（字串鍵）、`after`（設計表的 `after_reaction` 原文）。

**`d1sTalk`**（`talk_index.csv` 順序）：`scene`、`spot`、`sceneKey`（`D01_<scene>`，劇本列的場景鍵）、`bg`（地點 → vn 背景：靈堂 `d01_parlour`、書房門口 `d01_study`、地下室・廚房 `d01_basement`、門廳 `d01_hall`）、`who`（對話的人的名牌鍵）、`rep`（重複台詞的鍵）、`gives`（原文，給人看）。

**劇本列**（`script`，§3）：每段對話的每一行一列：`id` ＝ `TLK_D01S_<scene>_<line>`、`chapter` 103、`scene` ＝ 場景名、`sceneKey` ＝ `D01_<scene>`、`seq` ＝ 行號、`kind` `line`、`playable` true、`cue` 空；`speaker`＝`STAGE_PEOPLE` 的名牌鍵（旁白空白）；演出直接從場景檔來（不經演出檔）：`bg`＝地點的背景，`slot_l`／`slot_c`／`slot_r`＝左中右的人物（`STAGE_PEOPLE` 的立繪；塞德里克依 `cedric_face`：鎮定 `cedric_composed`、不安 `cedric_uneasy`），`focus`＝說話者所在的格，旁白 `focus` 0（無名牌）、`style` 1（劇情的旁白樣式），其他 `style` 0。`condition` 只能是第一行的「第一次調查這個點時」，`line_condition` 必須空白。`light`／`fx`（`talk_cedric` 第 10 行 `spot_r`、`talk_baskerville` 第 6 行 `shake`）vn 沒有對應的演出，不顯示。vn 的人物與背景詞彙（`STAGING_CHARS`、`STAGING_BGS`）加上 `martha`、`cedric_uneasy`、`d01_study`、`d01_basement`。

`game.json` 的 `tables` 手寫登錄這三張表（不是流圖擁有的條目）。流圖的輔助表 `d1iSpot`／`d1iItem`／`d1iClaim`／`d1iThought`（`tools/gen_inv_v2.py`）由它們推導（`docs/flows.md` §4.18）。

## 4. `evidence`：證物卡（依 id；G-01、S-01、熱身觀察卡在最後）

| 欄 | 型別 | 意義 | 來源 |
|---|---|---|---|
| id | string | `E0n_nn`、`G-01`（黃金線索）、`S-01`（G-01 的次級替代證物）、`OBS_CH0n_nn`（熱身觀察卡，裁決 G5） | 在地化包；S-01 命名依 01-systems §2.8 |
| chapter | number | 來源章 | id |
| usable | string | 會出現在線索板／可參戰的章，多值 | 一般卡＝本章；G-01＝`3,12`（00-overview 黃金線索表）；觀察卡空白（不上線索板、不進主論戰的卡表 `debCard`） |
| grade | string | `common`／`key`／`story`／`golden`／`substitute`／`observation`（熱身觀察卡：只在熱身中持有，見下） | 在地化 `_NAME` 備註的 grade；與 10-cases 證物表交叉檢查；觀察卡由 id 決定 |
| nameKey | string | 卡名 | `E.._NAME`；G-01 → `G-01`；S-01 → `G-01_SUB` |
| descKey | string | 說明文字 | `E.._DESC`；黃金線索 `G-01_DESC`、替代證物 `S-01_DESC`（S-01 的名稱沿用 `G-01_SUB`） |
| tagsKey | string | 標籤類別的顯示字串（例「物理・時間」） | `E.._TAGS` |
| tags | string | 機器標籤，多值 | §0.4；觀察卡只有類別 id（`OBS_*_TAGS` 的類別經 `TAG_CATEGORIES`：OBS_CH03_01 `person,phys`〔人物・物理〕、OBS_CH03_02 `place,phys`〔地點・物理〕），沒有值：設計只給類別，而觀察卡不上線索板、不做標籤比對 |
| hiddenTags | string | 要鑑定後才揭露的標籤（`tags` 的子集）；用 `appraise` 的鑑定揭露 | §0.4：標籤檔 `hidden`（10-cases 標籤值「需鑑定」欄，裁決 D8） |
| grazingTags | string | 擦邊標籤（`tags` 的子集） | §0.4：標籤檔 `grazing` |
| policeTags | string | 信任度 ≥ 3 時由警方驗屍報告直接揭露的隱藏標籤（`hiddenTags` 的子集；只有 E03_01） | §0.4：標籤檔 `police`；01-systems §3.1；10-cases Ch.3 標籤值 |
| appraise | string | `none`／`medical`／`mechanical`／`dual` | 在地化 `_NAME` 備註 appraisal |
| appraiseCost | number | 鑑定消耗次數 0／1／1／2 | 01-systems §1.5 |
| appraisalKey | string | 鑑定後亞瑟的說明行（§2.8 appraisalText） | 劇本中備註含 `appraisal` 的行 |
| reason0Key／reason1Key／reason2Key | string | 三個歸類理由的**顯示順序** | 見下；G-01 只有 `reason0Key` ＝ `G-01_REASON`（固定理由，`correct` 仍是 −1）；S-01 沒有 |
| correct | number | 正確理由在顯示順序中的位置 0～2；`-1`＝理由固定（黃金／替代，01-systems §2.3） | 見下 |
| onBoard | bool | 會出現在線索板（劇情證物不會，§2.1） | grade |
| strong | bool | 強攻 | 10-cases 明寫（E01_03 N3「強攻」、E03_04「強攻」）＋裁決 C1（E02_01）、C2（G-01） |
| scandal | bool | 醜聞旗標＝帶醜聞類標籤 | 01-systems §2.8 |
| motive | bool | 動機 | 設計未指定任何一張 → 全部 false |
| offChain | bool | 鏈外事實 | 01-systems §2.8（黃金線索都帶）；裁決 C2 |
| required | bool | 必需證物 | 裁決 D2：Ch.1 E01_03；Ch.2 E02_02、E02_06；Ch.3 E03_02、E03_07；其餘 false（建置常數 `REQUIRED`）。E03_02 在事件中已取得（`obtain=event`），所以自動滿足 |
| obtainable | bool | 對手可取得（漏撿時進對手手牌） | 裁決 D3：一般與關鍵可取得；劇情、黃金線索（G-*）、替代證物（S-*）不可；再套用 D2：必需證物一律不可取得。Ch.1 另由 `chapters.missToHand=false` 關掉 |
| refutes | string | 這張卡能破解的節點，多值 | `nodes.refutedBy` 反查 |
| golden | string | 推理正確時產出的黃金線索 id | 10-cases Ch.2 結算（E02_01 → G-01） |
| obtain | string | 取得方式：`hotspot`（蒐證時由調查點取得）／`event`（事件中已取得，調查點只供重看與鑑定：E03_02、E03_05）／`afterDebate`（論戰後的調查點 `phase=postDebate`：E02_08）／`golden`／`warmup`（熱身手牌 `opponents.hand`，只有觀察卡） | 由產出它的調查點的 `phase`、`revisit` 推導；G-01：E02_01 理由正確 |
| hotspot | string | 產出它的調查點 id（`HS_CH0n_nn`；`golden` 為空白） | `hotspots.yields` 反查 |
| lines | string | 調查時播放的劇本行（證物描述＋反應，不含鑑定行），多值 | 劇本蒐證場景，依在地化備註 `evidence Exx_nn` 分組 |

觀察卡（裁決 G5；在地化 `OBS_CH0n_nn_NAME`／`_TAGS`／`_DESC`）：熱身的手牌裡不破解熱身說法的卡，出示＝失誤 1 次，接著播放它的反駁（`script.cue` ＝ `wrong:<id>`）。列在 S-01 之後；`usable` 空白、`onBoard` false、`refutes` 空白、`obtain=warmup`、`hotspot` 與 `lines` 空白、三個理由空白（`correct` −1）、不可鑑定、不可被對手取得。它們不進 `held`（流圖在熱身中直接用 `opponents.hand`，蒐證開始時 `held` 重設），所以蒐證、線索板、證物冊與主論戰都看不到。建置驗證：觀察卡必須在某個熱身的 `hand` 裡、不破解任何節點、有且只有一句反駁；`obtain=warmup` 只能是觀察卡。

理由顯示順序（固定、可重現）：令 `h` 為 id 的 UTF-8 位元組做 SHA-256 後的第一個位元組，`correct = h mod 3`；`REASON_A`（在地化包中 A 恆為正確）放在 `correct` 位置，其餘兩格依序放 `REASON_B`、`REASON_C`。劇情證物也照此計算（雖然不上線索板）。

## 5. `hotspots`：調查點（依章、設計表順序；條件點 `HS_CH03_23` 在 Ch.3 最後）

來源是設計文件各章分頁的「調查點」表（10-cases，每章一張，欄位：ID、調查點、區域、證物、案件筆記、提示），逐列轉成一列；沒有再由管線自行對應或補點。數量：Ch.1 10（證物點 7、檢視點 3）、Ch.2 12（8、4；含論戰後的 `HS_CH02_08`）、Ch.3 22（9、13；另有條件點 `HS_CH03_23`，不計入 22），與 01-systems §1.3 一致。

| 欄 | 型別 | 意義 |
|---|---|---|
| id | string | 設計表的 ID，`HS_CH0n_nn`；也是字串鍵的前綴 |
| chapter | number | 章號 |
| scene | string | 場景 slug：`kitchen`（Ch.1）、`clock_shop`（Ch.2）、`boiler_room`／`deck`／`dock`（Ch.3，由區域欄決定）。對應 `script.bg`：`kitchen_morning`、`clockshop`、`boiler_room`、`barge_deck`、`dock_fog` |
| area | number | 區域索引；每個場景一個區域，全部 0（裁決 D10；見待確認 Q24） |
| zone | string | 設計表「區域」欄的 slug（`ZONE_SLUGS`）：Ch.1 `kitchen`／`living_room`；Ch.2 `counter`／`shop_floor`／`outside`／`back_room`／`corner`／`behind_counter`；Ch.3 同場景 slug。是調查點在畫面中的位置分組，無字串鍵 |
| type | string | `inspect`（沒有證物）／`evidence`（產出證物）／`testimony`（產出的卡是證詞：卡名含「證詞」，目前只有 `HS_CH02_04` 報童小湯米）；01-systems §1.2。目前沒有 `mechanism`、`locked`（裁決 D9） |
| phase | string | 何時可調查：`investigate`（蒐證步驟，預設）／`postDebate`（主論戰之後，目前只有 `HS_CH02_08`；設計表名稱帶「（論戰後）」，字串表 `HS_CH02_08_NAME` 只有「角落咖啡座」，裁決 F4） |
| yields | string | 產出的證物 id，多值（最多 2） |
| lines | string | 首次調查播放的劇本行，多值（＝所產出證物的 `evidence.lines` 依序串接）；檢視點空白（檢視點播放 `noteKey` 文字） |
| nameKey | string | 調查點名稱 `HS_CH0n_nn_NAME`（每個點都有） |
| noteKey | string | 案件筆記句 `HS_CH0n_nn_NOTE`：只有檢視點（`type=inspect`）有；證物點空白（設計表寫「見證物描述」或一句導引，後者不是字串鍵，見下） |
| hintKey | string | 可選提示句 `HS_CH0n_nn_HINT`（設計表「提示」欄不是「—」者，共 9 個）；空白＝沒有 |
| requires | string | 出現條件：`missing:G-01`＝沒有 G-01 時才出現（01-systems §1.9，裁決 D11；只有 `HS_CH03_23`）；空白＝永遠出現 |
| revisit | bool | 產出的卡在事件中已取得（設計表案件筆記「事件中已取得…」：`HS_CH03_03`＝E03_02、`HS_CH03_07`＝E03_05）；此點只重看與鑑定，不再給卡。這兩張證物的 `evidence.obtain=event` |
| auto | bool | 自動取得（裁決 F3）：流圖在主論戰結束時直接給卡，不扣刻度、不需點選；目前只有 `HS_CH02_08`（`phase=postDebate`、產出 E02_08、`evidence.obtain=afterDebate`）。建置驗證 `auto` 必須同時是 `postDebate`、有產出卡、無 `requires`、非 `revisit`；刻度比例不計入 `auto` 點 |
| x, y, w, h | number | **佔位**版面矩形，1280×720 場景座標：同場景內第 i 個點（依設計表順序）`x=100+(i mod 4)×280`、`y=140+⌊i/4⌋×200`、`w=160`、`h=120`；同場景最多 12 點，矩形不重疊（建置驗證）。條件點與論戰後的點也占一格 |
| placeholder | bool | 版面為佔位（全部 true） |

設計表中不是字串鍵的導引句（`HS_CH03_01` 的「警督信任度 ≥ 3 時，驗屍報告已由警方提供，這裡只看得到現場」、`HS_CH03_03`、`HS_CH03_07` 的「事件中已取得…」）只在設計文件，不進資料表；`revisit` 與 E03_01 的信任度分支由流圖處理（待確認 Q13、Q14）。

調查點行為備註：
- 已調查過的點再點只重播情報，不再扣刻度（01-systems §1.2）；`phase=postDebate` 的點在蒐證步驟不出現。
- Ch.1 刻度不限；Ch.2 刻度 8、Ch.3 刻度 16。設計點數 12、22 含論戰後的點（`HS_CH02_08`）；刻度比例排除 `requires` 與 `auto` 的點：Ch.2 為 8／11＝0.73，Ch.3 為 16／22＝0.73（裁決 F1）。01-systems §1.3 刻度欄可帶註記（「8（論戰後的咖啡座自動取得，不計）」），建置只取開頭的整數。
- 調查點名稱檢查：字串表 `_NAME` 的 zh-TW 必須等於設計表名稱，或等於去掉尾端全形括號註記與「的新調查點」後的名稱（`HS_CH02_08`、`HS_CH03_23`；亞瑟（袖口）等括號屬於名稱本身者照原文相符）。

### 5.1 各章調查點一覽

| id | 區域 | 調查點 | 類型 | 產出 |
|---|---|---|---|---|
| HS_CH01_01～07 | 廚房／客廳（`kitchen` 場景） | 冰箱、空布丁盤、廚房地板（廚房）；亞瑟房門、亞瑟的外套口袋、大門門縫、亞瑟（袖口）（客廳） | evidence | E01_02、E01_01、E01_04、E01_05、E01_06、E01_07、E01_03 |
| HS_CH01_08～10 | 廚房、廚房、客廳 | 窗台、流理台上的茶杯、壁爐架上的相框 | inspect | — |
| HS_CH02_01～07 | 櫃台、店面、店面、店門外、櫃台、後室門口、店面 | 櫃台上的懷錶、報時鳥鐘、鐘擺護蓋、報童小湯米（`testimony`）、寄修收據簿、零件櫃與目錄、費奇 | evidence／testimony | E02_01～E02_07 |
| HS_CH02_08 | 角落 | 角落咖啡座（論戰後） | evidence，`phase=postDebate` | E02_08 |
| HS_CH02_09～12 | 櫃台後、櫃台、店面、店面 | 工作台、櫃台旁的糖果罐、格雷沙姆先生、牆上的掛鐘群 | inspect | — |
| HS_CH03_01～04 | 鍋爐室 | 遺體、死者的外套內袋、從內側落下的門閂（`revisit`）、洩壓閥 | evidence | E03_01、E03_07、E03_02、E03_04 |
| HS_CH03_05～06 | 甲板 | 甲板上的壓力閥門、航行日誌 | evidence | E03_03、E03_08 |
| HS_CH03_07～09 | 碼頭 | 警方臨時拘留處（老湯姆，`revisit`）、皮爾斯先生、市政公告欄 | evidence | E03_05、E03_06、E03_09 |
| HS_CH03_10～13 | 鍋爐室 | 貨箱、鍋爐本體、牆上的水痕、死者的懷錶 | inspect | — |
| HS_CH03_14～17 | 甲板 | 纜繩、欄杆邊的空酒瓶、舵輪、通往鍋爐室的小窗 | inspect | — |
| HS_CH03_18～22 | 碼頭 | 碼頭上的煤灰腳印、煤棧、「錨與燈」酒館、巴斯克維爾警督、霧中的河面 | inspect | — |
| HS_CH03_23 | 鍋爐室 | 鍋爐室角落的新調查點（`requires=missing:G-01`） | evidence | S-01 |

Ch.3 的 E03_01 與 E03_07 分屬 `HS_CH03_01`（遺體）與 `HS_CH03_02`（外套內袋）兩個點；舊版的「兩張卡同一點」對應已廢除。

## 6. `nodes`：主張節點（主張依章、編號；之後是尾聲與熱身節點）

| 欄 | 型別 | 意義 | 來源 |
|---|---|---|---|
| id | string | `CH0n_Nk`（主張）、`CH0n_T1`（尾聲第二說詞）、`CH0n_W1`（熱身的錯誤說法） | — |
| chapter | number | 章號 | — |
| case | string | 所屬論戰 `opponents.id` | — |
| kind | string | `claim`／`tail`／`warmup` | — |
| idx | number | 節點池順序（1 起；裁決 B19：回復依節點池順序） | 10-cases 主張節點表 |
| textKey | string | 主張文字 | 主張：`CLM_CH0n_Nk`；尾聲：`CLM_CH0n_T1`；熱身：`CLM_CH03_W1`（在地化包，裁決 D12） |
| tags | string | 節點自己的標籤（§0.4；裁決 C4） | `tags_ch01-03.csv`（10-cases 標籤值的節點表） |
| grazingTags | string | 節點的擦邊標籤 | 同上 |
| truth | bool | 主張為真 | `CLM` 備註 truth（真／假） |
| refutable | bool | 有破解證物（Ch.2 N2 為 false：反駁必定空過） | — |
| refutedBy | string | 破解證物，多值 | 主張：`CLM` 備註「refuted by」中的證物 id（含「或」「＋」「、」皆列入）；尾聲：裁決 C3；熱身：10-cases Ch.3 熱身＋裁決 B16（單張，任一皆可） |

## 7. `opponents`：論戰對手（每場論戰一列，依章；熱身在該章主論戰之後）

| 欄 | 型別 | 意義 | 來源 |
|---|---|---|---|
| id | string | `CH0n_MAIN`、`CH03_WARMUP` | — |
| chapter | number | 章號 | — |
| kind | string | `pudding`（Ch.1 布丁論戰）／`main`／`warmup` | 01-systems A-13 |
| speaker | string | 對手名字的字串鍵 `SPK_*` | 劇本說話者 |
| type | string | `protector`（庇護者）／`culprit`（犯人）；熱身空白 | 10-cases 各章對手 |
| hp | number | 對手主導權；不扣血者 0 | 02-numbers §五 |
| playerHp | number | 我方主導權；不扣血者 0 | 02-numbers §一 |
| noDamage | bool | 不扣血 | 01-systems A-13 |
| nodeCap | number | 節點上限（熱身＝錯誤說法數） | 02-numbers §五；熱身：10-cases 數值卡「1 回合」 |
| damageBase | number | 主張傷害基礎值（`base + damagePerNode × n`） | 02-numbers §五 |
| damagePerNode | number | 每個節點 +4 | 02-numbers §一 |
| rushMul | number | 猛攻倍率 1.25 | 02-numbers §一 |
| w_claim／w_rush／w_reinforce／w_trap | number | 性格傾向權重（主張／猛攻／補強／設陷） | Ch.2～3：02-numbers §四 犯人型＋裁決 B15；Ch.1：庇護者型，猛攻與設陷改 0（待確認 Q9）；熱身：只有主張 |
| clear／fuzzy／disguise | number | 預兆清晰度配比（%，明示／模糊／偽裝） | 02-numbers §一前期；Ch.1 與熱身 100/0/0（A-3、A-13） |
| rules | string | 適用的行為規則編號，多值 | 10-cases 對手行為表「適用行為規則」（解析） |
| ruleBias | number | 傾向規則照做機率（%） | 02-numbers §四（約 80%） |
| mirror | bool | 鏡像（維多）；Ch.1～3 皆 false | — |
| gestureAssert／gestureRush／gestureReinforce／gestureTrap | string | 各行動固定小動作的字串鍵 `GESTURE_<ARTHUR\|FITCH\|PIERCE>_<ASSERT\|ONSLAUGHT\|REINFORCE\|TRAP>`；不使用的行動空白 | 在地化包；哪些行動有小動作依 10-cases 對手行為表「小動作預兆」（zh 不同時警告） |
| playerActions | string | 玩家可用行動，多值：`solid`、`sophistry`、`rebut`、`observe` | Ch.1：劇本「詭辯本章未解鎖」；Ch.2～3：裁決 B20；熱身：A-13 只開放反駁 |
| tail | string | 尾聲反撲類型：`scorched`（玉石俱焚）；無尾聲空白 | 10-cases 論破與尾聲 |
| tailNode | string | 尾聲第二說詞節點 `nodes.id` | 01-systems A-9 |
| roundLimit | number | 回合上限（Ch.1：6，第 6 回合結束仍未論破＝未達成）；0＝無 | 裁決 A4、D15 |
| contraTarget | number | 需指出的矛盾數（Ch.1：2）；0＝不適用 | 同上 |
| contraDeadline | number | 必須在此回合結束前指出 `contraTarget` 個矛盾，否則未達成（Ch.1：3）；之後論破回合不限，錯過可在下一個矛盾後再來（裁決 B21）；0＝不適用 | 裁決 D15 |
| mistakeLimit | number | 失誤上限：熱身錯誤出示 3 次 → 對手不耐；0＝無（Ch.1 依裁決 A4 沒有失敗狀態） | 01-systems A-13、裁決 A4 |
| hand | string | 熱身的手牌（選擇器依此順序列出），多值 | 10-cases Ch.3 熱身；裁決 G5：破解卡（E03_05、E03_02）之後接該章的觀察卡（OBS_CH03_01、OBS_CH03_02） |
| handPerMissed | number | 每漏 1 件證物對手手牌 +n | 10-cases Ch.2／Ch.3 數值卡（暫定） |
| hpPerMissed | number | 每漏 1 件證物對手主導權 +n | 同上（待確認 Q10） |

## 8. `tells`：論戰台詞庫（S90 每行一列，依章、行號；不含標題與備註行）

| 欄 | 型別 | 意義 |
|---|---|---|
| id | string | 劇本行 id |
| chapter | number | 章號 |
| case | string | 所屬論戰 `CH0n_MAIN` |
| category | string | `tell`（預兆台詞）、`action`（行動台詞）、`endgame`（尾聲台詞）、`sfAction`（Sherefox 行動台詞）、`reaction`（反應台詞）、`tutorialHint`（系統教學提示，Ch.1）、`arthurHint`（亞瑟的預兆提示）、`cornered`（困獸台詞）、`taunt`（嘲諷失守）、`sfState`（Sherefox 狀態台詞）、`arthurState`（亞瑟狀態台詞）、`stateHint`（狀態教學提示） |
| action | string | 行動或子類：`assert`、`rush`、`reinforce`、`trap`、`scorched`、`solid`、`sophistry`、`rebut`、`observe`、`clash`、`cutin`、`standoff`、`unstoppable1`～`3`、`unstoppable`、`breached`、`cornered`、`bannerBreak`、`bannerShaken`、`bannerUnstoppable`、`unstoppablePreview`、`corneredBreached`；沒有則空白 |
| speaker | string | 說話者 `SPK_*`；純演出行空白 |
| text | string | 字串鍵（＝id） |
| gesture | string | `tell` 列的小動作字串鍵（同 `opponents.gesture*`） |
| inactive | bool | 本章不會觸發／未解鎖（同 `script.inactive`） |
| group | string | `case:category:action`，供以 `atrium.table.find`（column=`group`、filterColumn=`n`）抽句 |
| n | number | 在 group 內的序號，0 起 |
| groupSize | number | 該 group 的列數（流圖以種子亂數取 `0..groupSize-1`） |

推導：在地化備註第一段決定 category 與（若有）action，例 `Tell line: Assert (gesture: …)`、`Action line: Onslaught`、`Arthur Tell-hint line | action: Reinforce`；`Sherefox action line | Solid Chain` 這類只在一組的第一行寫子類，同章同 category 之後沒寫子類的行沿用上一個子類（來源的寫法如此）。標籤對照見 `LIBRARY_LABELS`；遇到不認得的備註，建置失敗。

## 9. `papers`：報紙（章節交界的合併報紙；依章）

v2 示範關卡 D01（M4a，`docs/flows.md` §4.14）另有一列 `D01_OPEN`（chapter 101）：S01 的 L001 是「【報名・日期】頭條」一整行，建置時去掉括號成為 `HEAD_D01`（頭條）；日期線是在地化包的 `NEWS_D01_DATELINE`（E5，設計 48be4a6；原本由括號拆出的 `HEAD_D01_DATE` 已移除）；導言 `SCR_D01_S01_L002`；無副標、一頁；4.4 起有鋼版畫 `pictureId` ＝ `d01_wake`。

章末報紙 S09（4.4，`docs/flows.md` §4.15）：三列 `D01_CLOSE_decent`／`_normal`／`_ugly`（`kind` ＝ `close`），頭條是該版本「【報名】頭條」一行去掉括號（`HEAD_D01_CLOSE_DECENT` 等，由 L001／L003／L005 推導），導言 L002／L004／L006；無圖、一頁、`addenda` true。步驟的 `arg` 是 `D01_CLOSE`，`main` 在執行時換成 `D01_CLOSE_<world.d1Paper>`（引擎選的版本）。

裁決 D5：章節交界只有**一份**報紙，放在下一章開頭。主頭條與導言（`headlineKey`、`subKey`、`bodyKey`）是該章劇本 S01 開場（`HEAD_CH0n`、`HEAD_CH0n_SUB`、`SCR_CH0n_S01_L003`）；側欄刊上一案的結果，提供勝利／惡名／敗北三個版本，由流圖在執行時依「頭條判定順序」（01-systems §3.3）選一個。共 4 列：`CH01_OPEN`、`CH02_OPEN`、`CH03_OPEN`，以及 Ch.3 之後的最終報紙 `CH04_OPEN`（原型結尾：Ch.4 的開場合併報紙，裁決 E1）。

| 欄 | 型別 | 意義 |
|---|---|---|
| id | string | 章首報紙 `CH0n_OPEN`（n＝1～4；`CH04_OPEN` 是原型結尾的最終報紙） |
| chapter | number | 它開啟的那一章（`CH04_OPEN` 為 4；這一步記在 Ch.3 的步驟序列末尾） |
| kind | string | `open`（章首合併報紙，含 `CH04_OPEN`） |
| group | string | 報紙群組（＝id）；`steps.arg` 與 `chapters.openPaper`／`endPaper` 指向群組 |
| resultChapter | number | 側欄結果所屬的案件章號；`0`＝沒有上一案（Ch.1：`side*` 結果欄全空白，「上一案結果」條隱藏） |
| mastKey | string | 刊頭 `UI_PAPER_MAST` |
| pictureId | string | 頭版鋼版畫 id（`paper.picture`）：`ch0n`（n＝`chapter`，`ch01`～`ch04`；UI 已知的 id 見 ui-contracts paper；空字串＝無圖） |
| headlineKey | string | 主頭條：`HEAD_CH0n` |
| subKey | string | 主頭條副標：`HEAD_CH0n_SUB` |
| bodyKey | string | 導言／頭版內文：劇本 `SCR_CH0n_S01_L003`（`CH04_OPEN` 用 `SCR_CH04_S01_L003`；Ch.4 的劇本行不進 `script` 表，只當這份報紙的導言） |
| datelineKey | string | 日期線（`paper.dateline`）的字串鍵；v1 的報紙空白，v2 示範關卡 D01 的 `D01_OPEN` 與 `D01_CLOSE_*` 是 `NEWS_D01_DATELINE`（E5） |
| pages | number | 頁數：v1 為 2（翻完第二版結束），`D01_OPEN` 為 1（頭版點一下就結束；沒有第二版、側欄、廣告與上一案結果） |
| addenda | bool | 4.4：true ＝ 內文之後接上引擎選的 S09 附加段（`d1EpS09` 第 3 項起，接在導言之後：英文以空格分隔，中文直接相接；不換行，因為 U+000A 會畫成缺字方塊）；只有 `D01_CLOSE_*` 為 true |
| page2HeadKey／page2BodyKey | string | 第二版文章的標題與內文（`paper.page2_head`／`page2_body`）；原型的轉場報紙都沒有第二版文章，全空白（兩欄同時有值或同時空白，建置時驗證） |
| sideKey | string | 側欄城市短訊（`paper.side`）：`NEWS_SIDE_0n`（n＝`resultChapter`）；`CH01_OPEN` 為開場城市新聞 `NEWS_00_OPEN` |
| adKey | string | 廣告欄（`paper.ad`）：只有 `CH01_OPEN` 有值（`NEWS_00_OPEN_SUB`，事務所招租）；其餘空白 |
| sideWinKey／sideWinSubKey | string | 側欄結果：勝利版的標題與副標（`NEWS_0n_WIN`、`NEWS_0n_WIN_SUB`） |
| sideNotoKey／sideNotoSubKey | string | 側欄結果：惡名版（`NEWS_0n_NOTO`、`_SUB`） |
| sideLoseKey／sideLoseSubKey | string | 側欄結果：敗北版（`NEWS_0n_LOSE`、`_SUB`） |

- 只有一個版本的結果（`NEWS_01_END`）：三組欄位填同一個鍵，流圖不需特判。
- 副標欄：`NEWS_xx_yy_SUB` 是結果的第二行（在地化 README：「second line / subhead」），寫進 `side*SubKey`；在地化包 2026-11-06 已刪掉文字裡殘留的「第二版：」「內文：」標籤，所以 `NEWS_01_END_SUB` 現在是 Ch.1 結果的副標。`NEWS_00_OPEN_SUB` 是廣告，放 `CH01_OPEN.adKey`。`NEWS_xx_NEXT` 鍵已廢除（裁決 E1）。
- 日期線：字串表只有 `UI_PAPER_DATE`（`{date}・{weather}　每份一便士`），沒有各期報紙的日期與天氣字串，所以不產生 `dateKey`／`weatherKey`（見「待確認」）。
- `CH04_OPEN` 的側欄是 Ch.3 的結果（`NEWS_03_WIN`／`NOTO`／`LOSE` 與 `_SUB`）。
- 流圖選版：敗北 → `sideLoseKey`；勝利且惡名 ≥ 3 → `sideNotoKey`；否則 `sideWinKey`（01-systems §3.3 頭條判定順序）。
- 結算場景（裁決 D6）：劇本結算台詞在 `result` 步驟播放；`NEWS_*` 結果頭條只在這張表的側欄出現。

「據稱過程頗有爭議」（`UI_PAPER_DISPUTE`）、「偵探手法亦遭質疑」（`UI_PAPER_NOTO_LOSE`）、「另有民間人士協助」（`UI_PAPER_CREDIT`）屬於 §3.3 的組版規則，不寫進表，由流圖依惡名值附加。

## 10. `difficulty`：難度（`story`、`standard`、`master`）

全部數值依 01-systems §6.1 轉錄（表格是文字敘述，未以程式解析）。流圖一律從此表讀，原型只用 `standard`。

| 欄 | 型別 | 故事／標準／名偵探 | 意義 |
|---|---|---|---|
| id | string | story／standard／master | — |
| nameKey／descKey | string | `UI_DIFF_STORY`／`UI_DIFF_NORMAL`／`UI_DIFF_MASTER`（＋`_DESC`） | 名稱與說明 |
| playerHpMul | number | 1.5／1／1 | 玩家主導權倍率 |
| playerHpEarly／Mid／Late | number | 150,180,225／100,120,150／同標準 | 各期玩家主導權 |
| oppHpMul | number | 0.8／1／1.1 | 對手主導權倍率 |
| claimMul | number | 0.5／1／1.25 | 對手主張傷害倍率 |
| rushMul | number | 1.25 | 猛攻再乘 |
| trapCrit | number | 12／25／30 | 設陷暴擊 |
| ch10PenaltyPct／ch10PenaltyMin | number | 25,12／50,25／50,30 | Ch.10 詭辯懲罰 |
| parryCounter | number | 30 | 反駁截斷反擊 |
| reinforceHealPct | number | 5／10／10 | 補強未被打中的回復（最大主導權 %） |
| breakPctEarly／Mid／Late | number | 70／75／80 | 論破傷害 |
| shakenRounds | number | 2 | 動搖持續回合 |
| tailWrongEarly／Mid／Late | number | 15,30,40／30,60,80／同標準 | 尾聲答錯 |
| tailRoundsBonus | number | 1／0／0 | 尾聲收尾回合加成 |
| assists | number | 2／1／1 | 援護次數（每場） |
| instinct | number | 3／2／1 | 狐耳直覺次數 |
| clearBonusPct | number | 20／0／0 | 明示比例加點（從模糊扣） |
| starMark | bool | true | 模糊預兆顯示 ★ |
| gestureHint | string | `portrait`／`notes`／`none` | 小動作提示：立繪旁標出／只記在對手筆記／不記錄 |
| recommendCell | bool | true／false／false | 對決表推薦格 |
| estimates | bool | true／true／false | 顯示傷害與論破預估 |
| ticksDelta | number | 4／0／−2 | 蒐證刻度增減 |
| appraisalsDelta／appraisalsMin／appraisalsUnlimited | number／number／bool | 0,0,true／0,0,false／−1,1,false | 鑑定次數（名偵探 −1、最少 1；故事模式不限） |
| hotspotGlow | string | `always`／`near`／`nearDim` | 調查點顯示 |
| remainHint | string | `exact`／`vague`／`none` | 亞瑟剩餘證物提示 |
| reputationHint | bool | true／false／false | 結算顯示「風評」 |
| retry | bool | true／true／false | 可重新論戰 |
| save | string | `normal`／`normal`／`restricted` | 存檔限制 |
| trueEnd | bool | true | 可達成 True End |
| masterAchievement | bool | false／false／true | 名偵探成就 |

## 11. 字串表

- `strings.json` 的全部 1696 個鍵原樣輸出（zh-TW 為空字串的 `*_SUB` 鍵照樣保留空字串）。
- 新增（共 12 個）：
  - `SPK_*`（12 個）：劇本說話者欄的名稱，鍵＝`SPK_`＋英文說話者名稱大寫、非英數字元換成 `_`（例 `SPK_INSPECTOR_BASKERVILLE`、`SPK_NARRATION_ARTHURS_NOTES`）。演出、證物描述、分支、備註、場景標題這些偽說話者沒有鍵。
- 標籤值（`TAG_*`）、小動作（`GESTURE_*`）、章名（`CHAP_0n_TITLE`）、尾聲與熱身主張（`CLM_CH0n_T1`、`CLM_CH03_W1`）都由在地化包提供，不再由建置產生。
- 合計 1693 鍵。

## 12. `game.json` 的 tables 區塊

```json
"tables": {
  "chapters": "data/chapters.json",
  "steps": "data/steps.json",
  "script": "data/script.json",
  "evidence": "data/evidence.json",
  "tags": "data/tags.json",
  "hotspots": "data/hotspots.json",
  "nodes": "data/nodes.json",
  "opponents": "data/opponents.json",
  "tells": "data/tells.json",
  "papers": "data/papers.json",
  "difficulty": "data/difficulty.json",
  "bgmCues": "data/bgmCues.json"
}
```

## 13. `tags`：標籤（每個不同的 `category:slug` 一列，依 id 的字元序）

| 欄 | 型別 | 意義 | 來源 |
|---|---|---|---|
| id | string | 機器標籤 `category:slug`（`evidence.tags`／`nodes.tags` 中出現的值） | §0.4 |
| category | string | 類別 id（`time`／`place`／`person`／`phys`／`scandal`） | §0.4 |
| slug | string | 值的機器形式 | 標籤檔 `slug` |
| nameKey | string | 顯示鍵 `TAG_<CATEGORY>_<SLUG>`（裁決 D13） | §0.4 |

## 14. `bgmCues`：場景 BGM（每個會顯示的劇本行一列，依章、場景號、行號；Ch.4 預告報紙的導言在最後）

來源：`source/staging/bgm_cues_ch01-03.csv`（設計 repo `staging/`，規則見其 README 與設計總覽 §十一）。UTF-8（有 BOM），標頭 `cue_id,chapter,start_id,bgm,fallback,fade,note`；一列一個 cue，`start_id` 是劇本行 id，cue 在該行顯示之前生效，持續到下一個 cue；`note` 只供人讀。

| 欄 | 型別 | 意義 |
|---|---|---|
| line | string | 劇本行 id（`script.id`；Ch.4 預告報紙的導言 `SCR_CH04_S01_L003` 不是 `script` 的列，裁決 E1）。流圖以 `world.vnLine` 或報紙的 `papers.bodyKey` 查這一欄 |
| cue | string | 在這一行生效的 cue（`cue_id`） |
| scene | string | 這一行的場景 `CH0n_Sss`（＝`script.sceneKey`）；流圖以它排除上一步驟殘留的行（`docs/flows.md` §4.10） |
| bgm | string | 要播的曲子：cue 的 `bgm` 有音檔（`tools/gen_flows.py` `MUSIC`）就用它，否則用 `fallback`；空字串＝靜音（`NONE`） |
| fade | string | `cross`（交叉淡化）、`cut`（舊曲淡出後新曲全音量）、`out`（淡出到靜音） |
| secs | number | 淡化秒數：cross 1.5、cut 0.2、out 2.0（`tools/gen_flows.py` `FADE_SECONDS`，設計表 README） |

哪些行有列：`script.playable` 的列（不含 `S90`），但論戰與熱身場景只有 `cue` ＝ `pre` 的開場台詞（設計表規則 4：場景的 cue 只定開場的曲子，之後由論戰的音樂規則接手，所以收尾台詞、反駁、F 列沒有列）；加上每一份報紙的導言 `papers.bodyKey`。每一列的 cue ＝ 同場景中位置在它之前（含它自己）最近的 cue；位在分支（`script.branch`）上的 cue 只算進同一分支的列（規則 3：例 Ch.1 S06 L006「敗北」的 cue 只在 lose 分支的 L007、L008 生效），分支之前的 cue 兩支都算。cue 掛在不顯示的行（場景標題 L001、分支標記、小標）時，從其後第一個顯示的行開始生效。

v2 示範關卡 D01（M4a）：`source/staging/bgm_cues_d01.csv`（設計 repo `staging/`，19 筆，`--import-staging` 一併複製）另外產生 `D01_Sxx` 的列（`tools/build_data.py` `build_d01_cues`）：`script_d01.csv` 每一個 L 行一列（S07 的列在 `d1debate` 步驟生效，4.3；S08 以後還沒有步驟），cue ＝ 同場景中位置在它之前最近的 cue；假 ID `SCR_D01_S05_START`（「蒐證步驟開始時」）自成一列（場景 `D01_S05`）。驗證同下（cue_id 為 `BGM_D01_nn`、`chapter` 為 `D01`、`start_id` 是 D01 的行或假 ID）。

驗證（錯誤，建置失敗）：
- 標頭不符；`cue_id` 不是 `BGM_CHnn_nn` 或重複；`chapter` 與 `start_id` 的章不同。
- `start_id` 不是劇本行 id（在地化包 `script_ch01-03.csv` 中沒有）；同一行有兩個 cue。
- `bgm` 不是 `BGM01`～`BGM20` 或 `NONE`；`fallback` 不是空白、`BGM01`～`BGM20` 或 `NONE`；`fade` 不是 cross／cut／out。
- `bgm` 沒有音檔，而 `fallback` 是空白或也沒有音檔；`fade` 為 `out`（淡出到靜音）而解析後的曲子不是靜音。
- Ch.1～3 有場景的 L001 沒有 cue（規則 1：每個場景都以 cue 開頭）；某個 cue 管不到任何會顯示的行（例如掛在論戰中途或 `S90`）。
- `tools/gen_flows.py` 另檢查蒐證場景的 cue 等於蒐證時機的曲子（BGM05）：蒐證畫面沒有台詞，場景 cue 不會生效（`docs/flows.md` §4.10）。

目前（設計 repo 11c3a61，32 個 cue）：131 列。BGM18（Wolfhart 主題）未交付，兩個 cue 用 fallback：`BGM_CH02_07`（Ch.2 S06 L009）靜音、`BGM_CH03_09`（Ch.3 S07 L009 起）BGM03。

## 待確認

每一項：問題、來源、目前的選擇。裁決紀錄（`docs/rulings.md`）已回答的不再列（B15、B16、B20、A4、C1～C3、D2、D3、D5、D6 已套用；C4、D8、D11、D13 已依 10-cases 標籤值套用；D12、D13 的鍵已由在地化包第二批提供，原 Q1、Q2、Q18、Q19、Q20 刪除；原 Q3、Q4、Q5、Q11 因此刪除；調查點表（10-cases「調查點」，裁決 D1）定案後，原 Q6、Q7、Q8、Q15、Q16、Q17 刪除，新增 Q24～Q27；其餘編號不變）。

| # | 問題 | 來源 | 目前的選擇 |
|---|---|---|---|
| Q9 | Ch.1 亞瑟的性格權重未給（只說「補強居多、不用猛攻與設陷」） | 10-cases Ch.1 對手行為表；02-numbers §四 | 庇護者型 25／5／50／20 去掉猛攻與設陷 → 25／0／50／0 |
| Q10 | 「每漏 1 件 → 手牌 +1、主導權 +10」只出現在 10-cases 的暫定數值卡（Ch.2、Ch.3）；01-systems A-1 只對 Ch.4／Ch.5 寫明節點 +1 | 10-cases 數值卡；01-systems A-1；02-numbers §五 | `handPerMissed=1`、`hpPerMissed=10`（Ch.2、Ch.3） |
| Q12 | 在地化包的 E03_01_TAGS（時間・人物）、E03_03_TAGS（地點・物理）比 10-cases 證物表（時間・人物・物理、地點・物理・人物）少一類 | 10-cases Ch.3 證物表；在地化 evidence | 機器標籤照 10-cases 標籤值；顯示字串 `tagsKey` 待在地化更新（建置警告） |
| Q13 | 熱身手牌 E03_05、E03_02 依 A-13 在熱身前持有（事件中自動取得）；調查點表已把 `HS_CH03_03`、`HS_CH03_07` 寫成「事件中已取得，可重看」，建置標 `revisit=true`、`evidence.obtain=event`。未定：重看是否消耗刻度、鑑定 E03_02 在熱身中是否扣次數 | 01-systems A-13；10-cases Ch.3 調查點表、熱身；20-script Ch.3 S04 | 熱身開始時把 `hand` 加入持有；重看照一般調查點處理（首次花 1 刻度、之後免費）；熱身中的鑑定次數由流圖決定 |
| Q14 | 驗屍報告（E03_01）在信任度 ≥ 3 時由警方直接給予（已鑑定），調查點表的案件筆記寫「這裡只看得到現場」；信任度 < 3 時要在 `HS_CH03_01` 取得並醫療鑑定。信任度 ≥ 3 時這個點是否還花刻度、播放什麼，設計沒寫 | 10-cases Ch.3 調查點表、熱身；01-systems §3.1 | 表中 E03_01 `obtain=hotspot`；信任度分支由流圖處理 |
| Q21 | E02_01 的 `refutes` 同時含 N3 與尾聲 T1；E03_04（強攻）不在任何節點的破解清單，論破時靠 N2 的 E03_02 | 10-cases 主張節點表；裁決 C3 | 照列 |
| Q22 | 動機旗標：Ch.1 對手是庇護者但沒有尾聲；Ch.1～3 都沒有指定動機證物 | 01-systems §2.8；10-cases | 全部 false |
| Q23 | 進入蒐證場景時亞瑟的開場觀察台詞（§1.4「每章 1 句」）沒有指定是哪一句；Ch.1 亞瑟還不是助手 | 01-systems §1.4、§1.11 | 不寫入表，由流圖決定（ART_OPEN_GEN／ART_OPEN_BODY） |
| Q24 | 設計表「區域」欄：Ch.1 在同一場景分「廚房／客廳」，Ch.2 在同一場景分 6 個區域（櫃台、店面、店門外、後室門口、角落、櫃台後），超過 01-systems §1.2「每場景最多 3 個區域」；Ch.3 區域＝三個場景 | 10-cases 調查點表；01-systems §1.2；裁決 D10 | `area` 全部 0（每場景一個畫面）；區域欄轉成 `zone` slug 當位置分組，UI 可忽略；區域沒有字串鍵（只在在地化備註 `area: 廚房 / Kitchen`），需要顯示時再請在地化補 |
| Q25 | 論戰後的 `HS_CH02_08`（角落咖啡座）：蒐證步驟之後沒有第二個 investigate 步驟，設計沒寫它在哪個畫面、是否花刻度 | 10-cases Ch.2 調查點表；20-script Ch.2 S04「（論戰後取得）」 | `phase=postDebate`，`evidence.obtain=afterDebate`；步驟序列不加步驟，由流圖決定 |
| Q26 | 調查點數與 §1.3 一致後仍有兩項比例偏離：Ch.2 刻度 10 ÷ 12 點 ＝ 0.83（設計 0.65～0.75；蒐證階段實際可點 11 個，0.91）；Ch.3 檢視點 13／22 ＝ 59%（01-systems §1.2 約 40%，裁決 D1 原寫 11 個檢視點） | 01-systems §1.2、§1.3；裁決 D1；10-cases 調查點表 | Ch.2 已由裁決 F1 解決（刻度 8，8／11＝0.73，`hotspots.auto` 不計）；Ch.3 檢視點 59% 為接受的偏離，建置仍以警告列出 |
| Q27 | `HS_CH03_23_NAME` 的 zh-TW 文字是「鍋爐室角落的新調查點（只在缺少 G-01 時出現，不計入 22 個）」，括號是設計備註而非玩家文字；`HS_CH02_08_NAME` 帶「（論戰後）」 | 在地化包；10-cases 調查點表 | 照鍵輸出；UI 若不想顯示括號內文字需請在地化提供乾淨名稱 |
| Q28 | 報紙日期線：`UI_PAPER_DATE` 有 `{date}`、`{weather}` 佔位，但字串表沒有各期報紙（`CH01_OPEN`～`CH04_OPEN`）的日期與天氣字串；`paper.dateline` 需要時另有「每份一便士」的組版 | 在地化包；系統規格 §4.2 SCR_PAPER；ui-contracts paper | 不產生 `dateKey`／`weatherKey`；`paper.dateline` 空字串。需要時請在地化提供每期的日期、天氣鍵 |
