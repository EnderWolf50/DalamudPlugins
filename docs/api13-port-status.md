# Taiwan API 13 port status

The plugins installed from cycleapple's DalamudPlugins-TW and DalamudPlugins-TW-API13-Extended repositories, moved onto EnderWolf50 forks of their original upstreams. Each fork's `api13` branch (its default branch) is the last upstream Dalamud API 13 revision plus only what the Taiwan client needs, recorded in that plugin's `docs/TW_API13_CHANGES.md`. The procedure is `docs/api13-port-procedure.md`; targets are `scripts/api13_port_targets.json`.

Excluded by the user: Craftimizer, FPSPlugin, Fungah, Hyperborea, ICECandidate, MissFisher, PingPlugin, Umbra, WrathCombo, ExplorersIcebox, TriadBuddy, VFXEditor, WaymarkPresetPlugin, XivTreasureParty, MiniCactpotSolver. PocketRecorder's upstream never had an API 13 revision (its first manifest already declares API 15), so its `api13` branch is a backport of upstream `v1.0.5.25` rather than a historical pin; see its `docs/TW_API13_CHANGES.md`.

No plugin has been verified in game yet. Every one builds through `scripts/build_plugins.py` and packages as `DalamudApiLevel` 13 (2026-11-27).

## Plugins

Versions are the packaged `AssemblyVersion` and, after the slash, the version cycleapple ships.

| InternalName | Folder | Taiwan changes on top of the base | Version |
|---|---|---|---|
| Artisan | Artisan | Expedience read as present or absent; Taiwan say-quest phrases; workshop part names with a full-width colon | 4.0.4.8 / 4.0.4.28 |
| AutoRetainer | AutoRetainer | 6 Taiwan game-text matches | 4.5.4.13 / 4.5.1.30 |
| BOCCHI | BOCCHI | Taiwan EXP chat pattern | 1.0.1.0 / 1.0.1.2 |
| Brio | Brio | None | 0.6.1.1 / 0.5.2.3 |
| ChilledLeves | ChilledLeves | None (base stepped back past a net10 ECommons bump) | 1.0.1.18 / 1.0.1.22 |
| CustomizePlus | CustomizePlus | Penumbra.GameData on `api13-customizeplus` | 2.0.9.1 / 2.0.7.31 |
| DeathRecap | ffxiv-deathrecap | None | 1.13.2.1 / 1.13.2.3 |
| DeepDungeonDex | MonsterDex | None | 2.13.6.0 / 2.13.6.2 |
| EurekaTrackerAutoPopper | EurekaTrackerAutoPopper | None | 1.5.9.5 / 1.5.9.5 |
| Gearsetter | Gearsetter | LLib submodule URL moved to a GitHub mirror | 4.0 / 4.0.0.1 |
| Glamourer | Glamourer | Penumbra.GameData on `api13` | 1.5.1.5 / 1.5.0.18 |
| Lifestream | Lifestream | Taiwan worlds public, Bahamut row, no Oceania, 3 menu texts | 2.5.3.6 / 2.5.3.9 |
| MarketBoardPlugin | MarketBoardPlugin | Taiwan worlds and region, Bahamut by world id | 1.11.0.0 / 1.11.0.0 |
| Marketbuddy | Marketbuddy | None | 0.2.4.0 / 0.2.4.1 |
| MultiHit | MultiHit | None | 0.0.4.0 / 0.0.4.1 |
| NecroLens | NecroLens | Pomander lookup falls back to `Name` | 1.0.8.10 / 1.0.8.13 |
| NoClippy | NoClippy | None | 0.5.0.19 / 0.5.0.20 |
| NotificationMaster | NotificationMaster | None | 2.1.1.11 / 2.1.1.13 |
| Penumbra | Penumbra | Penumbra.GameData on `api13`, Taiwan shader fix, trusted registry, packager on | 1.5.1.8 / 1.5.1.26 |
| PocketRecorder | PocketRecorder | Backport from API 15: .NET 9 and API 13 project, OmenTools removed (4 of its signatures miss on the Taiwan client) with its uses replaced by Dalamud and ClientStructs services. Rebuilding on a clean machine first needs `scripts/Prepare-NativeRecorderDeps.ps1` and the native MSBuild step in that doc | 1.0.5.25 / 1.0.5.23 |
| PriceInsight | ffxiv-priceinsight | Universalis overview fallback for items the aggregated endpoint drops (consolidated dyes), 繁中服 region label | 2.11.3.0 / 2.11.3.5 |
| Questionable | Questionable | None | 13.68.129.2 / 13.68.129.8 |
| Saucy | Saucy | Taiwan Out on a Limb payout pattern | 1.4.2.7 / 1.4.2.9 |
| SimpleHeels | SimpleHeels | Taiwan worlds in the world pickers | 0.11.0.19 / 0.10.7.5 |
| SimpleTweaksPlugin | SimpleTweaksPlugin | 2 Taiwan chat patterns | 1.10.12.6 / 1.10.11.2 |
| Skippy | Skippy | Build references `DalamudLibPath` | 1.2.2.6 / 1.2.2.9 |
| TextAdvance | TextAdvance | None | 3.2.4.7 / 3.2.4.8 |
| vfaux | vfaux | None | 0.0.0.10 / 0.0.0.11 |
| vnavmesh | ffxiv_navmesh | None | 1.1.2.1 / 1.1.2.5 |
| YesAlready | YesAlready | Taiwan collect and party-join dialogs | 1.13.4.0 / 0.0.0.1 |

## Shared Penumbra.GameData fork

EnderWolf50/Penumbra.GameData carries two Taiwan-only commits: player and retainer names without a space (`6eb2c36`), and the eight Taiwan worlds in the world dictionary with the Taiwan Worlds DataShare raised to V10 (`36e41ee`). Branch `api13` (base `d889f9e`) serves Penumbra and Glamourer; `api13-customizeplus` (base `1bb6210`) carries the same two patches, equal by `git patch-id --stable`. The three plugins share that DataShare label, so the patch must stay identical across both branches.

## Open decisions

1. Publishing versions: settled. Every package carries its upstream release version. Where upstream sets it only in CI (Brio, BOCCHI, Customize+, DeepDungeonDex, Glamourer, NecroLens, Penumbra, vfaux, vnavmesh, YesAlready), `plugins.json` passes the release tag at or before the base as `Version`, `AssemblyVersion` and `FileVersion`. Many stay below cycleapple's numbers, so installing from this registry means removing the cycleapple build first. Dalamud reads `AssemblyVersion` as a `System.Version`, so a suffix such as `-patch.1` cannot go there.
2. Optional reference changes left out as not Taiwan-specific: Artisan hotbar null guard (`a5ba2e7`), NotificationMaster HTTP test button and basic auth, TextAdvance Taiwan coffer names, ChilledLeves vnavmesh readiness guard, PriceInsight fallback statistics, Brio cutscene-parent detach (`6d4e3bd`).
3. vnavmesh Sinus Ardorum: cycleapple's `fe561b7` gates the custom Cosmoliner links on construction phase 9 and widens the vertical tolerance for the Taiwan layout; upstream throws when a link endpoint has no nearby polygon. Test navigation there first; port `fe561b7` if the mesh fails.
4. Settled, kept: Skippy's build-reference change and Penumbra's trusted-registry and packager commits. Also settled: SimpleTweaksPlugin's one missing signature (the Addon Debug window's addon-text logging toggle, `Debugging/AddonDebug.cs`) stays unfixed.

## In-game checks

Each plugin's `docs/TW_API13_CHANGES.md` lists its pending checks under Runtime verification. Highest risk: vnavmesh in Sinus Ardorum; Penumbra, Glamourer and Customize+ applying to other Taiwan players; the dialog and chat patterns added from sheet templates (AutoRetainer, BOCCHI, Saucy, SimpleTweaksPlugin, YesAlready, Lifestream), which no real chat sample has confirmed.
