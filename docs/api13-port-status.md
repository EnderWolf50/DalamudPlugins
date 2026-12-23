# Taiwan API 13 port status

The plugins installed from cycleapple's DalamudPlugins-TW and DalamudPlugins-TW-API13-Extended repositories, moved onto EnderWolf50 forks of their original upstreams. Each fork's `api13` branch (its default branch) is the last upstream Dalamud API 13 revision plus only what the Taiwan client needs, recorded in that plugin's `docs/TW_API13_CHANGES.md`. The procedure is `docs/api13-port-procedure.md`; targets are `scripts/api13_port_targets.json`.

Excluded by the user: Craftimizer, FPSPlugin, Fungah, Hyperborea, ICECandidate, MissFisher, PingPlugin, Umbra, WrathCombo, ExplorersIcebox, TriadBuddy, VFXEditor, WaymarkPresetPlugin, MiniCactpotSolver. XivTreasureParty is not ported: `repo.json` lists cycleapple's own release of it unchanged, through `external_plugins.json`. The three Allagan plugins were added on 2026-11-29. DeepDungeonDex (MonsterDex) was ported, then removed with its fork on 2026-11-29 at the user's request. PocketRecorder's upstream never had an API 13 revision (its first manifest already declares API 15), so its `api13` branch is a backport of upstream `v1.0.5.25` rather than a historical pin; see its `docs/TW_API13_CHANGES.md`. AnoMech was added on 2026-12-01 at the user's request and is likewise a backport (upstream has been on API 15 since its first commit): upstream `v0.5.2.0` plus the port commit of GMO517/AnoMech-tc, its reference; see its `docs/TW_API13_CHANGES.md`.

No plugin has been verified in game yet. Every one builds through `scripts/build_plugins.py` and packages as `DalamudApiLevel` 13 (last full build 2026-11-29).

## Plugins

Versions are the published `AssemblyVersion` (upstream version, last component times 100 plus `twPatch`; see `AGENTS.md`, Registry), the upstream version in the DLL in parentheses, and after the slash the version cycleapple ships.

| InternalName | Folder | Taiwan changes on top of the base | Version |
|---|---|---|---|
| AllaganItemSearch | AllaganItemSearch | None | 1.0.0.201 (1.0.0.2) / 1.0.0.4 |
| AllaganMarket | AllaganMarket | None. The reference's market price signature (`9c7a9c8`) is left out: it matches nothing in the current Taiwan executable, while upstream 1.2.0.5's pattern matches once | 1.2.0.501 (1.2.0.5) / 1.2.0.9 |
| AnoMech | AnoMech | Backport from API 15 (GMO517/AnoMech-tc's port commit): .NET 9 and API 13 project, fallible signatures, compat calls for ClientStructs members the Taiwan Dalamud lacks, Dancing Mad scenarios unlisted (7.51 content). BattleTalk lines are skipped: its signature misses on the Taiwan client | 0.5.2.3 (0.5.2.0), from branch `tea-scenarios` / none (reference ships 0.5.1.0 as AnoMech-tc) |
| Artisan | Artisan | Expedience read as present or absent; Taiwan say-quest phrases | 4.0.4.801 (4.0.4.8) / 4.0.4.28 |
| AutoRetainer | AutoRetainer | 6 Taiwan game-text matches | 4.5.4.1301 (4.5.4.13) / 4.5.1.30 |
| BOCCHI | BOCCHI | Taiwan EXP chat pattern | 1.0.1.1 (1.0.1.0) / 1.0.1.2 |
| Brio | Brio | None | 0.6.1.101 (0.6.1.1) / 0.5.2.3 |
| ChilledLeves | ChilledLeves | None (base stepped back past a net10 ECommons bump) | 1.0.1.1801 (1.0.1.18) / 1.0.1.22 |
| CustomizePlus | CustomizePlus | Penumbra.GameData on `api13-customizeplus` | 2.0.9.101 (2.0.9.1) / 2.0.7.31 |
| DeathRecap | ffxiv-deathrecap | None | 1.13.2.101 (1.13.2.1) / 1.13.2.3 |
| EurekaTrackerAutoPopper | EurekaTrackerAutoPopper | None | 1.5.9.501 (1.5.9.5) / 1.5.9.5 |
| Gearsetter | Gearsetter | LLib submodule URL moved to a GitHub mirror | 4.0.0.1 (4.0) / 4.0.0.1 |
| Glamourer | Glamourer | Penumbra.GameData on `api13` | 1.5.1.501 (1.5.1.5) / 1.5.0.18 |
| InventoryTools | InventoryTools | Retainer market listings read from live inventory on the Taiwan client (CriticalCommonLib fork `EnderWolf50/CriticalCommonLib`, branch `api13`) | 1.13.1.901 (1.13.1.9) / 1.13.1.14 |
| Lifestream | Lifestream | Taiwan worlds public, Bahamut row, no Oceania, 3 menu texts | 2.5.3.601 (2.5.3.6) / 2.5.3.9 |
| MarketBoardPlugin | MarketBoardPlugin | Taiwan worlds and region, Bahamut by world id | 1.11.0.1 (1.11.0.0) / 1.11.0.0 |
| Marketbuddy | Marketbuddy | None | 0.2.4.1 (0.2.4.0) / 0.2.4.1 |
| MultiHit | MultiHit | None | 0.0.4.1 (0.0.4.0) / 0.0.4.1 |
| NecroLens | NecroLens | Pomander lookup falls back to `Name` | 1.0.8.1001 (1.0.8.10) / 1.0.8.13 |
| NoClippy | NoClippy | None | 0.5.0.1901 (0.5.0.19) / 0.5.0.20 |
| NotificationMaster | NotificationMaster | None | 2.1.1.1101 (2.1.1.11) / 2.1.1.13 |
| Penumbra | Penumbra | Penumbra.GameData on `api13`, Taiwan shader fix, trusted registry, packager on | 1.5.1.801 (1.5.1.8) / 1.5.1.26 |
| PocketRecorder | PocketRecorder | Backport from API 15: .NET 9 and API 13 project, OmenTools removed (4 of its signatures miss on the Taiwan client) with its uses replaced by Dalamud and ClientStructs services. Rebuilding on a clean machine first needs `scripts/Prepare-NativeRecorderDeps.ps1` and the native MSBuild step in that doc | 1.0.5.2501 (1.0.5.25) / 1.0.5.23 |
| PriceInsight | ffxiv-priceinsight | Universalis overview fallback for items the aggregated endpoint drops (consolidated dyes), 繁中服 region label | 2.11.3.1 (2.11.3.0) / 2.11.3.5 |
| Questionable | Questionable | None | 13.68.129.201 (13.68.129.2) / 13.68.129.8 |
| Saucy | Saucy | Taiwan Out on a Limb payout pattern | 1.4.2.701 (1.4.2.7) / 1.4.2.9 |
| SimpleHeels | SimpleHeels | Taiwan worlds in the world pickers | 0.11.0.1901 (0.11.0.19) / 0.10.7.5 |
| SimpleTweaksPlugin | SimpleTweaksPlugin | 2 Taiwan chat patterns | 1.10.12.601 (1.10.12.6) / 1.10.11.2 |
| Skippy | Skippy | Build references `DalamudLibPath` | 1.2.2.601 (1.2.2.6) / 1.2.2.9 |
| TextAdvance | TextAdvance | None | 3.2.4.701 (3.2.4.7) / 3.2.4.8 |
| vfaux | vfaux | None | 0.0.0.1001 (0.0.0.10) / 0.0.0.11 |
| vnavmesh | ffxiv_navmesh | None | 1.1.2.101 (1.1.2.1) / 1.1.2.5 |
| YesAlready | YesAlready | Taiwan collect and party-join dialogs | 1.13.4.1 (1.13.4.0) / 0.0.0.1 |

## Shared Penumbra.GameData fork

EnderWolf50/Penumbra.GameData carries two Taiwan-only commits: player and retainer names without a space (`6eb2c36`), and the eight Taiwan worlds in the world dictionary with the Taiwan Worlds DataShare raised to V10 (`36e41ee`). Branch `api13` (base `d889f9e`) serves Penumbra and Glamourer; `api13-customizeplus` (base `1bb6210`) carries the same two patches, equal by `git patch-id --stable`. The three plugins share that DataShare label, so the patch must stay identical across both branches.

## Open decisions

1. Publishing versions: settled. Each package's manifest carries the upstream release version with a Taiwan patch number in its last component (upstream 4.0.4.8 at `twPatch` 1 publishes as 4.0.4.801); the DLL keeps the upstream version. Where upstream sets the version only in CI (Brio, BOCCHI, Customize+, Glamourer, NecroLens, Penumbra, vfaux, vnavmesh, YesAlready), `plugins.json` passes the release tag at or before the base. A suffix such as `-patch.1` is impossible: Dalamud reads `AssemblyVersion` as a `System.Version`. No manifest `Changelog` is written; the patch number and each fork's `docs/TW_API13_CHANGES.md` record the Taiwan changes.
2. Deferred until a problem shows in game (decided 2026-11-29): Artisan hotbar null guard (`a5ba2e7`), ChilledLeves vnavmesh readiness guard (`70db34a`), Brio cutscene-parent detach (`6d4e3bd`), and the other reference changes not specific to Taiwan (NotificationMaster HTTP test button and basic auth, TextAdvance Taiwan coffer names, PriceInsight fallback statistics). Artisan's FC workshop part fix was reverted (`34b22aa`) on the same terms: on the Taiwan client the workshop helper may not identify the part of a multi-part project, because Taiwan part type names contain a full-width colon; the fix stays available as `96aa37f`.
3. vnavmesh Sinus Ardorum: cycleapple's `fe561b7` gates the custom Cosmoliner links on construction phase 9 and widens the vertical tolerance for the Taiwan layout; upstream throws when a link endpoint has no nearby polygon. On 2026-11-30 the mesh loaded in game without that exception, so `fe561b7` stays unported; Cosmoliner and tunnel routes are still unchecked (see `ffxiv_navmesh/docs/TW_API13_CHANGES.md`).
4. Settled, kept: Skippy's build-reference change and Penumbra's trusted-registry and packager commits. PocketRecorder's CI change was reverted (`fffa381`), so the fork's upstream workflows fail to build there; downloads are unaffected, since releases come from `scripts/publish.py` under `api13-v*` tags and the upstream release workflow runs only on `v*` tags. Also settled: SimpleTweaksPlugin's one missing signature (the Addon Debug window's addon-text logging toggle, `Debugging/AddonDebug.cs`) stays unfixed.

## In-game checks

Each plugin's `docs/TW_API13_CHANGES.md` lists its pending checks under Runtime verification. Highest risk: vnavmesh in Sinus Ardorum; Penumbra, Glamourer and Customize+ applying to other Taiwan players; the dialog and chat patterns added from sheet templates (AutoRetainer, BOCCHI, Saucy, SimpleTweaksPlugin, YesAlready, Lifestream), which no real chat sample has confirmed.
