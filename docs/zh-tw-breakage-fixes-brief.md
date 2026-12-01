# Breakage fixes brief

The brief for fixing the places where a Traditional Chinese translation breaks behaviour. An audit (`.local/zh_tw/audit/g1.md` to `g4.md`, one per plugin group) found them; the user decided each item in the sheet 「翻譯會壞」 on 2026-12-01. The task names your plugins and items.

Read first: `docs/zh-tw-localization-batch-brief.md` and `docs/zh-tw-localization-gap-brief.md` (translation rules, `Loc.Label`, the per-plugin steps), and the audit file for your plugins, which gives each finding's `file:line` and scenario. Each plugin is its own git repository under `D:\Dev\DalamudPlugins\<folder>`.

## The rule every fix keeps

Text is translated only where it is drawn. A value that is saved (config, list or preset names, files), compared (`==`, `switch`, dictionary keys, search and filter matching, command arguments), exported (CSV, JSON, clipboard, `.pmp`, scene files, file names) or sent (IPC, HTTP, chat) is the upstream English, and its Chinese is produced at the draw site. With a Dalamud language other than `tw`, every screen must stay exactly upstream, including ImGui IDs.

If a fix cannot be made without changing behaviour beyond this, or the fix would itself break something, stop on that item, leave the code as it is, and report it with the effect: the user decides (never work around it silently).

## Items

| # | Plugin | Fix |
|---|---|---|
| 1 | Penumbra | Retainer individual collections: the lookup key (`DisplayString`/`DisplayName` of the identifier, `IndividualCollections.cs:228`) stays English; translate only where it is drawn. |
| 2 | Dalamud-VFXEditor | Select dialog: item and path names (`CommonTabVfx.cs:13`, `CommonTabPbd.cs:8`, `ActionRowVfx.cs:31`, `ItemRowWeapon.cs:41`, `ItemTabPap.cs:17,26`, `CharacterTabPap.cs:97`, `EmoteTabPap.cs:48`) stay English in the data, so Favorites, Recent and `SelectResult.CompareTo` see English; translate where drawn. |
| 3 | RotationSolverReborn | Target → Configuration options: in English show the enum name exactly as upstream (`HighHPPercent`), the description only under `tw` (`RotationConfigWindow_Config.cs:190`). |
| 5 | SimpleTweaksPlugin | TryOnCorrectItem: pass English `"Default"` to `Editor(name, ...)` and translate inside where drawn, so `name != "Default"` keeps working (`Tweaks/TryOnCorrectItem.cs:92`). |
| 6 | Questionable | The quest journal compares the comment with the English default `<Unspecified reason>` (or whatever upstream's literal is), not its translation (`QuestJournalComponent.cs:229,258`). |
| 7 | AutoRetainer | The settings-tree path `多角色模式/飛空艇/潛水艇` must not add a `/` level: give the Deployables entry a translation without `/` (for example `多角色模式/飛空艇與潛水艇` only if the first `/` is upstream's own level; match the English path's levels exactly). Translation-only fix (`MultiModeDeployables.cs:6`, `Localization/zh-TW.json:546`). |
| 8 | InventoryTools | Default list names are saved in English (`ListService.cs:977`, `Logic/SampleFilters/*.cs`); show the translation where the name is drawn only if it equals one of those defaults. |
| 9 | Artisan | Generated workshop and supply lists are saved with English names (`FCWorkshops/FCWorkshopUI.cs:348,388,392`, `UI/RecipeWindowUI.cs:454,513`); same draw-time translation as item 8. |
| 10 | GatherBuddyReborn | Fish Records TSV export writes the English sentinels `None`/`Unknown` (`Interface.RecordTab.cs:169,184,580`). |
| 11 | GatherBuddyReborn | Bait `Unknown` and aetheryte `None`: filtering and sorting work on what is shown. Prefer making the filter match both the English value and its translation; if that needs a library change (OtterGui) or more than a small local change, report it instead. |
| 12 | AutoHook | The `Auto - ` prefix of automatically named presets is shown in English, so the shown name is what `/ahpreset` accepts (`Utils/TwText.cs:39`). |
| 13 | ffxiv_visland | The default route name shows as `Unnamed Route` (English), so `/visland exec` with the shown name works (`Gathering/GatherWindow.cs:140,200`); this overrides the earlier 未命名路線. |
| 15 | BOCCHI | Chinese only when Dalamud's UI language is `tw`; the game client's language no longer selects it (`BOCCHI/Plugin.cs:60`). |
| 18 | Glamourer, SimpleHeels, Brio, Dalamud-VFXEditor | Default names of new items are saved and exported in English: Glamourer `SetSelector.cs:290`, SimpleHeels `GroupConfig.cs:16` and `ConfigWindow.cs:1051`, Brio `LibrarySourcesEditor.cs:142`, VFXEditor `PenumbraGroup.cs:9`, `PenumbraOption.cs:9`, `LibraryFolder.cs:117`. |
| 19 | InventoryTools, ffxiv-deathrecap, Brio, NotificationMaster | Exports carry English: InventoryTools CSV/JSON column values (`DesynthesisClassColumn.cs:21`, `StainColumn.cs:37`, `GatheredByColumn.cs:22`, `DestinationColumn.cs:29,42`, `SourceColumn.cs:24`, `CharacterOwnerColumn.cs:54`, used by `ExportToCsv`/`ExportToJson`); deathrecap stores `Auto-attack` in English and translates at draw (`CombatEventCapture.cs:114`); Brio's ornament/mount `FriendlyName` written to scene files and autosave file names is English (`GameObjectExtensions.cs:36`); NotificationMaster substitutes English `Duty roulette` into `$N` (`Notificators/CfPop.cs:57`). |
| 23 | EurekaTrackerAutoPopper | With Short Names on, the local pop notice and toast use the short name (the English short name, as the chat shout does) instead of the full Chinese name (`Library.cs:22`, `Plugin.cs:455`). |

## Per plugin

1. Make the fix; keep each changed statement minimal and translation-only.
2. `python scripts/zh_tw/inventory.py <folder>` (a new `.cs` file must be `git add -N` first: the inventory reads `git ls-files`), `python scripts/zh_tw/glossary.py scan <folder>/docs/zh-TW-inventory.tsv`, fill `zh` for new rows, `python scripts/zh_tw/lint.py <folder> --write-catalog` until exit 0.
3. `dotnet build -c Release` (add `-p:DalamudLibPath=$DALAMUD_HOME/` where the plain build fails with CS1705), no new warnings.
4. A `## Changes` bullet and a `## Runtime verification` item in `docs/TW_API13_CHANGES.md`.
5. Commit on the current branch (ICE: `api13-latest`), staging files by name, last line the `Co-Authored-By` trailer your task names. Do not push or deploy.

Temporary scripts go in your own scratchpad folder. Other agents work on other plugins at the same time.

Final report, at most 40 lines: per plugin the commit SHA, each item fixed (one line: what changed), each item not fixed and why, lint summary, build result.
