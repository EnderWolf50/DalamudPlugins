# Localization batch brief

The brief every batch agent follows. Its task names the plugins and the commit trailer.

Goal of the user: give the Dalamud plugins in this workspace a Traditional Chinese (Taiwan) interface. Game terms must come from the Taiwan client's own data, never from your own translation. Everything else you translate literally into natural Taiwan Traditional Chinese (台灣用語, not Mainland terms): keep the meaning in context, add nothing (no explanations, no extra information, no marketing; the manifest Description and Punchline say exactly what the English says). The English interface must stay available: the catalog shows Chinese only while Dalamud's language is `tw`. Two pilots (NoClippy, Hunty) are done; this is batch 1.

Your plugins are the ones your task names, in its order. Each is a separate git repository at `D:\Dev\DalamudPlugins\<folder>`, branch `api13`, clean. Other agents work on other plugins at the same time.

Read first, in full: `D:\Dev\DalamudPlugins\AGENTS.md`, `docs/zh-tw-localization.md`, `docs/zh-tw-localization-formats.md`, `docs/zh-tw-glossary.tsv`, and each plugin's `AGENTS.md` and `docs/TW_API13_CHANGES.md`. A finished example of the catalog route: `NoClippy` commit `2003a48` (`git -C NoClippy show 2003a48`): copy its patterns.

Fences. Edit only inside your plugins' folders. Do not edit anything in the home repo: not `scripts/`, not `docs/zh-tw-glossary.tsv`, not `plugins.json`. If a tool misbehaves, work around it by editing the inventory TSV by hand and report the bug. Do not run `scripts/build_plugins.py`, deploy, or push.

Per plugin:
1. Find out whether the plugin already has a localization mechanism (resx, locale JSON, a Loc class). If it does, stop on that plugin and report it; do not translate it.
2. `python scripts/zh_tw/inventory.py <folder>` then `python scripts/zh_tw/glossary.py scan <folder>/docs/zh-TW-inventory.tsv`, from `D:\Dev\DalamudPlugins`.
3. Review every row's state, `review` rows first; edit `state` where the classifier is wrong (it survives reruns). Logs and exception text are `log`; commands, IPC names, config keys and matchers are never translated.
4. For each term match decide whether it is the game's sense in that sentence; reject a false match by prefixing its English with `!`. Look up game terms the scan missed with `python scripts/zh_tw/glossary.py lookup "<English>"` and add them to `terms` as `English=台服#Sheet:row:col`. A term in `docs/zh-tw-glossary.tsv` must use that rendering. A player term the game data lacks gets a rendering you choose: note it in `note` as `glossary: <en>=<tw>` and list it in your report. The plugin's own name and the names of its windows or modes stay in English (state `preserve`).
5. Fill `zh` for every `translate` and `hardcoded` row. Keep placeholders exactly, keep `\n` escapes.
6. Code. Copy `scripts/zh_tw/template/Loc.cs` into the project (plugin namespace; add `#nullable enable` at the top if the project disables nullable), embed `Localization/zh-TW.json` in the csproj, call `Loc.Init` where the plugin interface becomes available and `Loc.Dispose` on dispose. Wrap each `translate` literal: `Loc.T("...")`, or for an interpolated string `Loc.F("<inventory en template>", <holes in order>)`; a `##id` label keeps the full literal inside `Loc.T`. A literal that must be a compile-time constant (attribute argument, const) and the manifest Description/Punchline become `hardcoded`: write `zh` in place. A window title set once in a constructor still goes through `Loc.T`. Change nothing else: no refactors, no formatting churn.
7. `python scripts/zh_tw/lint.py <folder> --write-catalog` until exit 0; justify each remaining warning. Rerun step 2 and confirm every `zh`, `!` mark and priority survives (rerun lint).
8. `dotnet build -c Release` in the project must succeed with no new warnings (DALAMUD_HOME is set).
9. Add one bullet to `## Changes` in the plugin's `docs/TW_API13_CHANGES.md` (files, catalog, `tw` switch, hardcoded items) and the pending in-game check under `## Runtime verification` (Chinese with Dalamud language `tw`, English after switching).
10. Commit in that plugin's repository on `api13` (do not push), imperative subject, last line the `Co-Authored-By` trailer your task names.

Final report, per plugin: commit SHA or the reason you stopped; state counts; glossary proposals (`en`, `tw`, why); every `!` rejection with reason; lint summary line; build result; anything undecided. Then the tool bugs you met.
