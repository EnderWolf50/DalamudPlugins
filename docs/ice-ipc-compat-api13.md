# 修正 ICE 與 Artisan、AutoHook 的 IPC 落差（API 13）

> 2026-11-30 起，registry 改從 `api13` 分支發布 ICE 0.0.73.39，`api13-latest` 不再發布。這份計畫只在要恢復 1.0.0.7 回移植版時才適用，而且還缺 `AH6_` 預設格式的支援（AutoHook `api13` 讀不了）。

目標：讓 `api13-latest` 分支的 ICE 1.0.0.7 在台服 7.3 上正確驅動你安裝的 Artisan 和 AutoHook。
目前 ICE 會載入、會跑任務，但有三組 IPC 呼叫靜默失敗。ICE 用 `SafeWrapper.AnyException` 包住這些呼叫，所以不會報錯，只會沒有效果。

路徑以 home repo 為根。`api13/`、`ICE/` 開頭的路徑和 `python api13/...` 指令都在 `Ices-Cosmic-Exploration/` 底下，指令從那裡執行。單元 3 的 AutoHook 路徑在 `AutoHook/` 底下。

## 回來時先確認狀態

1. 確認分支和未提交的變更：

	```bash
	git -C Ices-Cosmic-Exploration status --short --branch
	```

	預期在 `api13-latest`，追蹤你的 fork `origin/api13-latest`，沒有未 commit 的變更。`Ices-Cosmic-Exploration/docs/TW_API13_CHANGES.md` 記錄移植內容和 7.3 的證據。

2. 確認建置環境還能編譯：

	```bash
	python api13/build_deploy.py --dry-run
	```

	預期 `Build succeeded.`、`DalamudApiLevel 13`。`ICE.dll` 每次重新建置都會顯示 differs，因為 `ICE.csproj` 把建置時間寫進 `InformationalVersion`。

3. 在遊戲裡跑一次 IPC 探測，作為修改前的基準：`/ice d` → **API13** → **IPC Probe** → **Run IPC probe**。結果寫在 ICE 設定目錄的 `api13-ipc-probe-<時間>.txt`。2026-11-27 的基準是 60 Ok、1 Mismatch、25 NotRegistered。

## 已確認的事實

這些都在 2026-11-27 查過，修改時直接採用。

- **AutoHook 換餌型別不符。** 探測結果是 `Mismatch AutoHook.SwapBaitById (UInt32) -> Task<Boolean>` 對上提供方的 `(UInt32) -> Boolean`。提供方原始碼在 `AutoHook/AutoHook/IPC/AutoHookIPC.cs:123`，分支 `api13`。
- **Artisan 沒有 ICE 用的設定介面。** 你安裝的 Artisan 是 `%APPDATA%\FFXIVSimpleLauncher\Dalamud\Config\installedPlugins\Artisan\4.0.4.26`。它沒有註冊 `ChangeSolver`、`ChangeFood`、`ChangePotion`、`ChangeManual`、`ChangeSquadronManual`、`ChangeExpert*`、`ChangeStandard*`，以及全部的 `SetTemp*BackToNormal`。它在 `Artisan.IPC.IPC` 類別提供的是：
	- `SetTemporarySolver(uint recipeId, string solverName) -> bool`
	- `SetTemporaryFood(uint recipeId, uint itemId, bool hq) -> bool`
	- `SetTemporaryPotion(uint recipeId, uint itemId, bool hq) -> bool`
	- `ClearTemporaryRecipeSettings(uint recipeId)`
	- `ClearAllTemporarySettings()`
	- `GetAvailableSolvers(uint recipeId) -> string[]`
	- `GetRaphaelStatus(ushort recipeId) -> int`
	- `GetRaphaelFailure(ushort recipeId) -> string`

	這份清單是從 DLL metadata 讀出來的。閘門名稱（應為 `Artisan.<方法名>`）還沒在執行時確認。
- **AutoHook 沒有資料夾匯入的 IPC。** `CreateAndSelectAnonymousFolder` 沒有註冊。ICE 內建的釣魚預設裡，Sinus 有 2 個、Phaenna 有 11 個是 `AHFOLDER_` 格式（`ICE/Utilities/GatheringHelper/Fishing_Sinus.cs`、`Fishing_Phaenna.cs`）。這個格式是 base64 編碼的 gzip JSON，內容是 `{FolderName, Presets[], ChildFolders}`，每個資料夾有 2 到 3 個會互相切換的預設。你的 AutoHook `api13` 分支已經會解析這個格式（`Configuration.ImportFolder`，`Configuration.cs:217`），只是沒有開放成 IPC。上游 AutoHook 在 `3afbc0b`（2026-06-22）加入這個 IPC，`api13` 分支落後上游 310 個提交，沒有包含它。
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

## 單元 2：Artisan 改用 SetTemporary* 介面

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

## 單元 3：AutoHook 加上資料夾匯入的 IPC

這個單元改的是 AutoHook，不是 ICE。根本原因在提供方，你的 AutoHook 已經有解析器，只缺 IPC 入口。

1. 在 `AutoHook` 的 `api13` 分支，參考上游 `3afbc0b` 的 `AutoHook/IPC/AutoHookIPC.cs`，加入 `[EzIPC] public void CreateAndSelectAnonymousFolder(string folder)`：
	- 用 `Configuration.ImportFolder(folder)` 解析。
	- 把每個預設改名成 `anon_<原名>`，和 `api13` 的 `CreateAndSelectAnonymousPreset`（`AutoHookIPC.cs:66-77`）一致。這樣 `DeleteAllAnonymousPresets` 之後能一併清掉。
	- 同一個資料夾裡的預設會互相切換，改名時要同步改掉彼此的引用。先在 `api13` 找出存預設切換目標的欄位，再參考上游的 `CustomPresetConfig.RemapPresetSwapReferences`。
	- 選取第一個預設。
2. 用 `dalamud-plugin-build` 技能建置、部署 AutoHook。
3. 在遊戲裡跑 ICE 的 IPC 探測。`AutoHook.CreateAndSelectAnonymousFolder` 應該變成 `Ok`。

完成條件：接一個使用資料夾預設的 Phaenna 釣魚任務，例如 `[972] West Beaconveil Distribution Survey`。AutoHook 出現兩個 `anon_` 預設，第一個被選取。釣魚途中能切換到第二個預設。

如果不想改 AutoHook，退而求其次的做法是在 ICE 裡解開 `AHFOLDER_`，只匯入第一個預設。這樣會失去預設之間的切換，任務可能拿不到需要的魚。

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
