# 修正 ICE 與 Artisan、AutoHook 的 IPC 落差（API 13）

> 2026-11-30 起，registry 改從 `api13` 分支發布 ICE 0.0.73.39，`api13-latest` 不再發布。這份計畫只在要恢復 1.0.0.7 回移植版時才適用。`AH6_` 預設的問題已在 ICE 端處理（單元 3），AutoHook 不用改。

目標：讓 `api13-latest` 分支的 ICE 1.0.0.7 在台服 7.3 上正確驅動你安裝的 Artisan 和 AutoHook。
目前 ICE 會載入、會跑任務，但有三組 IPC 呼叫靜默失敗。ICE 用 `SafeWrapper.AnyException` 包住這些呼叫，所以不會報錯，只會沒有效果。

路徑以 home repo 為根。`api13/`、`ICE/` 開頭的路徑和 `python api13/...` 指令都在 `api13-latest` 的 checkout 底下，指令從那裡執行。2026-11-30 起它是 worktree `Ices-Cosmic-Exploration-latest/`，`Ices-Cosmic-Exploration/` 本身留在發布用的 `api13`。

## 回來時先確認狀態

1. 確認分支和未提交的變更：

	```bash
	git -C Ices-Cosmic-Exploration-latest status --short --branch
	```

	預期在 `api13-latest`，追蹤你的 fork `origin/api13-latest`，沒有未 commit 的變更。`Ices-Cosmic-Exploration/docs/TW_API13_CHANGES.md` 記錄移植內容和 7.3 的證據。

2. 確認建置環境還能編譯：

	```bash
	python api13/build_deploy.py --dry-run
	```

	預期 `Build succeeded.`、`DalamudApiLevel 13`。`ICE.dll` 每次重新建置都會顯示 differs，因為 `ICE.csproj` 把建置時間寫進 `InformationalVersion`。

3. 在遊戲裡跑一次 IPC 探測，作為修改前的基準：`/ice d` → **API13** → **IPC Probe** → **Run IPC probe**。結果寫在 ICE 設定目錄的 `api13-ipc-probe-<時間>.txt`。2026-11-27 的基準是 60 Ok、1 Mismatch、25 NotRegistered。那次量的時候裝的是 cycleapple 的 Artisan 4.0.4.26，不是我們的 Artisan（見「已確認的事實」）。其他提供方當時裝的是哪一版沒有紀錄。所以這組數字不能當成我們這套插件的基準，改裝我們的版本後要重跑一次。

## 已確認的事實

這些都在 2026-11-27 查過，Artisan 的三點在 2026-11-30 依 git 歷史更正。修改時直接採用。

- **AutoHook 換餌型別不符。** 探測結果是 `Mismatch AutoHook.SwapBaitById (UInt32) -> Task<Boolean>` 對上提供方的 `(UInt32) -> Boolean`。提供方原始碼在 `AutoHook/AutoHook/IPC/AutoHookIPC.cs:123`，分支 `api13`。
- **2026-11-27 裝的 Artisan 是 cycleapple 的 build。** 當時的 `%APPDATA%\FFXIVSimpleLauncher\Dalamud\Config\installedPlugins\Artisan\4.0.4.26` 來自 cycleapple 的 `api13-tw`。那邊的 4.0.4.26 從 `68fc306`（2026-08-25）用到 `00cfbe6`（2026-11-18）。上游的 4.0.4.26 是 2026-01-09 的 API 14 版本，台服載不進去。這個 build 沒有註冊 `ChangeSolver`、`ChangeFood`、`ChangePotion`、`ChangeManual`、`ChangeSquadronManual`、`ChangeExpert*`、`ChangeStandard*`，以及全部的 `SetTemp*BackToNormal`。
- **我們的 Artisan 只有 solver 的介面。** `Artisan/` 的 `api13`（上游 PunishXIV `feff539`）原本一個 ICE 用的設定介面都沒有。`58bd261` 移植了上游 `ec34db6` 的 `ChangeSolver(uint, string, bool)` 和 `SetTempSolverBackToNormal(uint)`（`Artisan/Artisan/IPC/IPC.cs:55-56`），型別和 ICE 的訂閱一致（`ICE/IPC/ArtisanIPC.cs:26-27`）。其他介面都是上游在 7.4（`9af5d3a`）之後才加的，沒有移植：`ChangeFood`、`ChangePotion`、`ChangeManual`、`ChangeSquadronManual` 在 `c95b319`（2026-02-23），`ChangeExpert*` 在 `eb9c9e6`（2026-03-04），`ChangeStandard*` 在 `f48c269`（2026-04-22）。
- **`SetTemporary*` 只有 cycleapple 有。** cycleapple 的 build 在 `Artisan.IPC.IPC` 類別提供下列方法。它們來自 cycleapple 的 `13eaa83`，上游沒有，我們的 Artisan 也沒有採用（`Artisan/docs/TW_API13_CHANGES.md`，Reference fork changes not taken）。單元 2 留作紀錄的舊步驟用的就是這份清單：
	- `SetTemporarySolver(uint recipeId, string solverName) -> bool`
	- `SetTemporaryFood(uint recipeId, uint itemId, bool hq) -> bool`
	- `SetTemporaryPotion(uint recipeId, uint itemId, bool hq) -> bool`
	- `ClearTemporaryRecipeSettings(uint recipeId)`
	- `ClearAllTemporarySettings()`
	- `GetAvailableSolvers(uint recipeId) -> string[]`
	- `GetRaphaelStatus(ushort recipeId) -> int`
	- `GetRaphaelFailure(ushort recipeId) -> string`

	這份清單是從 DLL metadata 讀出來的。閘門名稱（應為 `Artisan.<方法名>`）還沒在執行時確認。
- **AutoHook 沒有資料夾匯入的 IPC。** `CreateAndSelectAnonymousFolder` 沒有註冊。ICE 內建的釣魚預設裡，Sinus 有 2 個、Phaenna 有 11 個是 `AHFOLDER_` 格式（`ICE/Utilities/GatheringHelper/Fishing_Sinus.cs`、`Fishing_Phaenna.cs`）。這個格式是 base64 編碼的 gzip JSON，內容是 `{FolderName, Presets[], ChildFolders}`，每個資料夾有 2 到 3 個會互相切換的預設。上游 AutoHook 在 `3afbc0b`（2026-06-22）加入這個 IPC，`api13` 分支落後上游 310 個提交，沒有包含它。
- **資料夾裡的預設是新結構。** 2026-11-30 解碼後，13 個 `AHFOLDER_` 共 37 個預設都是 `AH6_` 結構，其中 34 個用到條件系統。AutoHook `api13` 的 `Configuration.ImportFolder`（`Configuration.cs:217`）讀得到資料夾，但會丟掉這些條件 (※，推論舊解析器忽略不認得的欄位，沒有實測)。所以只補 IPC 入口不夠。
- 探測裡其餘的 NotRegistered 都不影響功能。你沒有安裝 PandorasBox。ICE 主要流程沒有呼叫 `NotificationMasterAPI.IsGameWindowActivated`、`visland.VIsMoveTo`、`Artisan.AssignRecipie`、`Artisan.ReturnMacroInfo`。`vnavmesh.Query.Mesh.NearestPointReachable` 只在除錯介面使用。

## 修改規則

- ICE 的修改都包在 `#if API13` 裡。`api13/Api13.BeforeSdk.targets` 會替 ICE 定義 `API13` 這個符號。
- 修改既有檔案時，保留原本的 BOM 和 CRLF。之前用 Python 一次只換一段，並檢查要替換的字串剛好出現一次。
- 在 `ICE.Utilities` 底下的檔案，`ICE` 會被解析成 `ICE.ICE` 類別。要用 `global::ICE.…` 才能指到命名空間。
- 每個單元做完就跑 `python api13/build_deploy.py`，編譯通過才進下一個單元。

## 單元 1：AutoHook 換餌改用 bool

1. 在 `ICE/IPC/AutoHookIPC.cs`，用 `#if API13` 把 `SwapBaitById` 宣告成 `Func<uint, bool>`，其他情況保留 `Func<uint, Task<bool>>`。
2. 正式流程的三個呼叫點不使用回傳值，不用改：`Task_DualClass.cs:383`、`Task_Fishing.cs:199`、`Task_Fishing.cs:294`。
3. 除錯介面 `ICE/Ui/Debug_Tabs/Debug_Ui/Ui_IPCTesting.cs:245`、`:251` 會 `await` 這個呼叫。在 API13 底下改成同步呼叫。
4. 建置後，在遊戲裡跑 IPC 探測。`AutoHook.SwapBaitById` 應該變成 `Ok`。

完成條件：探測顯示 `Ok`，而且一個需要換餌的 Sinus 或 Phaenna 釣魚任務實際換了餌。

狀態：程式已改並建置通過（`api13-latest` 的 `ba1232f`，2026-11-30），還沒在遊戲裡確認完成條件。

## 單元 2：Artisan 接受 ICE 指定的 solver

2026-11-30 更正：底下原本的步驟以 `SetTemporary*` 為前提，那是 cycleapple 的 Artisan 4.0.4.26（`13eaa83`）才有的介面。現在安裝的是我們自己的 Artisan 4.0.4.801（`Artisan/` 的 `api13`），它沒有 `SetTemporary*`，也沒有 ICE 呼叫的 `Change*`。所以改成在 Artisan 移植上游 `ec34db6` 的 `ChangeSolver` 和 `SetTempSolverBackToNormal`（`Artisan` 的 `58bd261`），ICE 不用改。

其他 `Change*` 都不移植。ICE 1.0.0.7 判斷 Artisan 低於 4.0.4.45 就藏起食物、藥水、手冊的設定（`ArtisanIPC.cs:247-257`），我們的 DLL 是 4.0.4.8，所以只會送出沒有作用的「恢復預設」。Material Miracle 和 Steady 次數預設是 -1，同樣只送「恢復預設」。

完成條件：重跑 IPC 探測，`Artisan.ChangeSolver`、`Artisan.SetTempSolverBackToNormal` 是 `Ok`。ICE 指定 Raphael 的宇宙探索配方，製作時用的是 Raphael 的解法。

以下是原本的步驟，留作紀錄，不要照做。

先確認名稱，再改程式。

1. 在 `ICE/IPC/ArtisanIPC.cs` 加上 API13 才有的訂閱欄位：`SetTemporarySolver`、`SetTemporaryFood`、`SetTemporaryPotion`、`ClearTemporaryRecipeSettings`、`ClearAllTemporarySettings`、`GetAvailableSolvers`。型別照「已確認的事實」那一段。
2. 擴充 `ICE/Api13/IpcProbe.cs`。對目前選定的一個製作任務配方呼叫 `GetAvailableSolvers`，把回傳的 solver 名稱寫進探測檔。這是唯讀呼叫。
3. 建置後在遊戲裡跑探測。確認：
	- 六個新欄位都是 `Ok`。
	- ICE 用的 solver 名稱都在 `GetAvailableSolvers` 的結果裡。這些名稱是 `ArtisanIPC.cs:66-73` 的 `Standard Recipe Solver`、`Progress Only Solver`、`Raphael Recipe Solver`、`Expert Recipe Solver`，以及 `Macro: <名稱>`。名稱不一樣就在 API13 分支裡改對應表。
4. 改寫 `AssignArtisanRecipe`（`ArtisanIPC.cs:61-139`）的 API13 分支：
	- solver、食物、藥水改呼叫 `SetTemporary*`。回傳 false 時記一行錯誤，不要靜默忽略。
	- 原本「恢復預設」的呼叫（`SetTempSolverBackToNormal`、`SetTempFoodBackToNormal`、`SetTempPotionBackToNormal`）改成 `ClearTemporaryRecipeSettings(recipeId)`。這個介面一次清掉該配方的所有暫時設定，所以要確認它不會把同一次呼叫剛設好的 solver 一起清掉。
	- 手冊、軍票手冊、專家參數、奇蹟次數在這個 Artisan 沒有對應的介面。略過這些設定，每個配方只記一次日誌。
5. `ICE/Utilities/Cosmic_Helper/CosmicHelper.cs:750-781` 也直接呼叫 `ChangeExpert*`、`ChangeStandard*` 和對應的 `BackToNormal`。在 API13 底下略過，理由同上。
6. 找出 ICE 停止或換任務時的清理點，在 API13 底下呼叫 `ClearAllTemporarySettings`，避免暫時設定留在 Artisan 裡。

完成條件：在遊戲裡跑一個製作任務。Artisan 該配方的 solver 和 ICE 設定一致。任務結束後，暫時設定已經清掉。

## 單元 3：內建釣魚預設改用 0.78.25 的 `AH4_`

原本的計畫是在 AutoHook 補上 `CreateAndSelectAnonymousFolder`。後來確認資料夾裡的預設是 `AH6_` 結構（見「已確認的事實」），所以改在 ICE 端處理，AutoHook 不用改。

已在 `api13-latest` 的 `ba1232f` 和 `c5222e9`（2026-11-30）完成，建置通過：

- `ICE/Utilities/GatheringHelper/FishingPresets.cs`：`API13` 底下改為註冊 `ICE/Api13/LegacyFishingPresets.cs`，也就是 0.78.25（`7a1a875`，2026-06-21）的 145 個 `AH4_` 預設，涵蓋 Sinus 和 Phaenna 的 97 個任務。這是上游兩顆衛星的預設全是 `AH4_` 的最後一版，隔天的 `54044df` 開始改成 `AH6_`。這個檔案由 `python api13/legacy_fishing_presets.py` 產生。
- `ICE/Scheduler/Tasks/Task_ExecuteMission.cs`：`API13` 底下依序匯入任務的每個預設，和 0.0.73.39 一樣。有 21 個任務各有 2 到 10 個預設，彼此用 `anon_` 名稱切換。清單最後一個是起始預設，匯入完會停在它上面。
- 和 0.0.73.39 的表（`9c95ac3`，94 個預設、79 個任務）相比，65 個任務相同，14 個換成上游後來的修訂，另外多了 0.0.73.39 沒有的 18 個任務：479、481、482、484、486、487、489 到 495、510、511、543、1003、1006。
- 487、1004 依咬鉤時間切換提鉤方式，1005 設了只在 Intuition 期間生效，這些設定 AutoHook `api13` 不認得，會照一般方式做 (※)。

完成條件（待遊戲內確認）：
1. 接 `[974] Multi-purpose Bait Test`。AutoHook 出現 3 個 `anon_` 預設，選取的是 1/3，釣魚途中會切到 2/3 和 3/3。
2. 接一個只有單一預設的任務，例如 `[451]`。AutoHook 選取它的 `anon_` 預設。
3. 接一個 0.0.73.39 沒有預設的任務，例如 `[491] Aetherochemical Samples II`。AutoHook 出現 10 個 `anon_` 預設，選取的是 1。
4. 從 Cosmic Agenda 排入一個釣魚任務，執行時同樣匯入預設。

## 部署和最後的驗證

1. 部署：

	```bash
	python api13/build_deploy.py --deploy
	```

	然後在 `/xlplugins` 停用再啟用 ICE。
2. 再跑一次 IPC 探測。預期剩下的 NotRegistered 只有「已確認的事實」最後一點列出的那些。
3. 更新 `Ices-Cosmic-Exploration/docs/TW_API13_CHANGES.md`：在「Changes」補上新的相容項目，並在「Runtime verification」記錄遊戲內確認的結果。

## 還沒做的其他事

這些不在本計畫範圍，記下來以免遺忘。

- 0.0.73 的 `Mission Config.yaml` 沒有匯入 1.0，舊的任務選擇沒有帶過來。原檔在 ICE 設定目錄，另有備份 `ICE.bak-20261127`。
- 繁中介面。
- `Ices-Cosmic-Exploration/docs/TW_API13_CHANGES.md`「Runtime verification」列為待驗證的項目：7.3 任務紀錄的分數和評級、兩個函式簽章的實際行為、`AtkValues[27]` 的分頁讀取、逾時判斷。
