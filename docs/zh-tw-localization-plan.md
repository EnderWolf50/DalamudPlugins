# 繁中介面計畫

把 `plugins.json` 列的 49 個插件介面做成繁中。規則在 `docs/zh-tw-localization.md`，本檔只記順序、分工和進度。

## 已定的事（2026-12-01）

- 不搬 cycleapple 的譯文。遊戲術語取自台服資料，查不到的玩家用語由 agent 先挑、記進 `docs/zh-tw-glossary.tsv`，使用者事後再改。
- 一般說明文字由 agent 直翻，不加字。manifest 的 description 只譯原文。
- 保留英文原文：用翻譯檔，Dalamud 介面語言是 `tw` 時顯示中文。翻譯檔做不到的地方（attribute 參數）才寫死。
- AutoLeve 本身已是中文（`AutoLeve/AutoLeve/MainWindow.cs:25`），只做術語核對。

## 步驟

1. 工具：`scripts/zh_tw/` 的 `glossary.py`、`cs_strings/`、`inventory.py`、`lint.py`，以及 `template/Loc.cs`。
2. 試做：NoClippy（翻譯檔路線）和 Hunty（上游 resx 路線，含 `tw` 對到 `zh-TW`）。走完盤點、翻譯、lint、build、部署，等使用者在遊戲內用中英兩種介面各看一次。
3. 第一批，`.cs` 15 個以內：AdventurerInNeed、Skippy、vfaux、MultiHit、ARealmRecorded、JustBackup、TiltedPlugin、PriceInsight（`ffxiv-priceinsight`）、Marketbuddy、MarketBoardPlugin。
4. 第二批，16 到 45 個：Honorific、Gearsetter、DeathRecap（`ffxiv-deathrecap`）、NecroLens、SimpleHeels、EurekaTrackerAutoPopper、NotificationMaster、SortaKinda、TextAdvance、ChilledLeves。
5. 第三批，46 到 150 個：visland（`ffxiv_visland`）、PocketRecorder、Saucy、AutoDuty、YesAlready、vnavmesh（`ffxiv_navmesh`）、Artisan、AutoHook、CustomizePlus、AllaganItemSearch、Lifestream、AllaganMarket。
6. 大插件，先翻 P0/P1（主要介面、錯誤、通知、指令說明），P2 視情況：BOCCHI、ICE、Glamourer、AutoRetainer、GatherBuddyReborn、RotationSolverReborn、SimpleTweaksPlugin、Questionable、Brio、Penumbra、InventoryTools、VFXEditor、ffxiv_bossmod、BossModReborn。
7. AutoLeve 術語核對。

每個插件一個單位：盤點、翻譯、`lint.py` 零錯誤、`scripts/build_plugins.py` 通過、提交推送到 fork、調高 `twPatch`。每批部署後交使用者遊戲內確認，確認後才走 `scripts/publish.py`。

## 分工

2026-12-01 的用量：Codex 五小時已用 19%、每週已用 3%（`~/.codex/sessions` 最新紀錄的 `rate_limits`）。Antigravity 的 Gemini 每週剩 78%、五小時剩 99%，Claude 與 GPT 群組兩者都剩 100%（`agy -p /usage --output-format json`）。Claude 本身的訂閱額度沒有查詢管道，依使用者指示多保留。

- Codex `gpt-6.2-sol` high：工具與程式碼改動（套 `Loc`、改 resx 對應）。
- Antigravity `claude-opus-5-5` high：翻譯文字。用的是 Antigravity 的 Claude 群組額度，不吃本機 Claude 訂閱。
- Antigravity `gemini-4-neon` high：翻譯與程式碼的第二意見審查，跟實作者不同廠商。
- 本機 Claude：協調、驗收、寫紀錄。
- 同時最多 5 個子任務。某家額度用完就停掉那條，改由另一家接手並註明。

2026-12-01 修正：Antigravity 的 Claude 群組額度很小，兩個試做任務就用掉五小時的全部與每週的一半，試做因此中斷。Codex 的提取工具任務也用掉五小時額度約 42%（19% 到 61%）。之後翻譯改由 Gemini 4 Neon 和 Codex 輪流承擔，Antigravity 的 Opus 只留給審查，並在每批開始前用 `agy -p /usage --output-format json` 和 Codex 最新 session 的 `rate_limits` 重新分配。

## 進度

| 步驟 | 狀態 | 紀錄 |
|---|---|---|
| 1 工具 | 完成 | `b1e2def`、`14eba93`、`7ac1dc5`、`de9505f` |
| 2 試做 | 等遊戲內確認 | NoClippy `2003a48`、`77662cb`，0.5.0.1902；Hunty `31726cd`、`d7e4502`，1.3.5.202。兩者已部署到 deploy root |
| 3 第一批 | 10/10 已部署，等遊戲內確認 | AdventurerInNeed 1.5.0.402、Skippy 1.2.2.602、vfaux 0.0.0.1002、TiltedPlugin 4.3.0.102、PriceInsight 2.11.3.7、Marketbuddy 0.2.4.3、MarketBoardPlugin 1.11.0.2、MultiHit 0.0.4.3、ARealmRecorded 1.0.1.502、JustBackup 1.1.1.202 |
| 4 第二批 | 10/10 已部署，等遊戲內確認 | Honorific 1.7.1.202、Gearsetter 4.0.0.3、DeathRecap 1.13.2.102、NecroLens 1.0.8.1002、SimpleHeels 0.11.0.1902、EurekaTrackerAutoPopper 1.5.9.502、NotificationMaster 2.1.1.1102、SortaKinda 2.1.1.502、TextAdvance 3.2.4.702、ChilledLeves 1.0.1.1802 |
| 5 第三批 | 12/12 已部署，等遊戲內確認 | visland 0.0.0.13702、PocketRecorder 1.0.5.2502（核對上游繁中檔）、Saucy 1.4.2.702、AutoDuty 0.0.0.27802、YesAlready 1.13.4.2、vnavmesh 1.1.2.102、Artisan 4.0.4.804、AutoHook 5.0.0.1102、CustomizePlus 2.0.9.102、AllaganItemSearch 1.0.0.202、Lifestream 2.5.3.602、AllaganMarket 1.2.0.502 |
| 6 大插件 | 14/14 已部署第一輪（P0 與主要 P1），等遊戲內確認 | Questionable、AutoRetainer、GatherBuddyReborn、Brio、Glamourer、BOCCHI（Ocelot I18N）、SimpleTweaks（自有 Loc 加 TwLoc）、InventoryTools、VFXEditor、BossModReborn、ffxiv_bossmod、Penumbra（P1 全完）、RotationSolverReborn 與 ICE 第二輪進行中。BossMod 的副本模組提示留到下一輪 |
| 7 AutoLeve | 已部署，等使用者確認 | `329afc0`，0.1.3.2：接取→領取、交貨→遞交、生產→製作 |

2026-12-01 第二次修正：使用者同意全部開工，並加入 Claude Sonnet 和 Haiku。翻譯主力改為 T3 `delegate_task` 的 `claude-sonnet-5-5` medium，Gemini 4 Neon 視五小時額度接一到兩個插件，Codex 恢復後加入。

2026-12-01 第三次紀錄：每個插件的 lint 都要對最新用語表重掃，`scripts/zh_tw/sweep.py` 一次跑完全部。交叉審查照 `docs/zh-tw-localization-review-brief.md`，審查結果在 `.local/zh_tw/review/`，用 `apply_review.py` 套用。

2026-12-01 交叉審查完成：每個插件都由翻譯者以外的另一家模型審過一次（Codex 審 Sonnet，Gemini 審 Sonnet，Sonnet 審 Gemini 與 Codex）。建議由協調者逐條或依規則篩選後以 `apply_review.py` 套用；沒套用的多半是加了原文沒有的內容，或台服資料查不到的名稱。之後一輪：InventoryTools 與 VFXEditor 剩餘的 P1、BOCCHI 繞過 I18N 的字串、BossMod 的副本模組提示、各插件的 P2。

2026-12-01 漏網修正輪：使用者遊戲內檢查後回報分頁、側欄、欄位標題、指令說明等仍是英文。原因是 enum 名稱、屬性、u8 字串與被暫放 P2 的介面字不在盤點表裡；`scripts/zh_tw/nonliteral.py` 掃這類位置，範本新增 `Loc.U8`、`Loc.Label`、`Loc.U8Label`（英文的 ImGui ID 與存檔值維持上游原樣）。規則寫在 `docs/zh-tw-localization-gap-brief.md`。五組由 Codex、Gemini、Sonnet 修正，各自交叉審查後修完審查問題，全部推送並部署。各插件仍保留英文的項目合併在用語表試算表的「保留英文」工作表，等使用者決定。使用者決定：zone instance＝分流，vnavmesh 基本情報列寫 vnav，AllaganLib 的文字不 fork、保留英文。

- 台服資料還沒有官方譯名的遊戲名稱（國服譯名轉繁、agent 直譯、使用者自訂、保留英文）列在 `docs/zh-tw-pending-official-names.tsv`，台服資料更新後照表改回官方譯名。
