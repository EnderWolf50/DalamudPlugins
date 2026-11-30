# Traditional Chinese interface localization

How a plugin fork gets a Traditional Chinese interface. The API 13 port (`docs/api13-port-procedure.md`) leaves the interface untranslated; this is the separate pass that translates it. The plan and its progress are in `docs/zh-tw-localization-plan.md`.

## Where the text comes from

- **Game terms come from the Taiwan client's own data, never from a translation.** A job, action, status, item, place, duty, UI term or any other name the game itself shows is looked up in the term index and copied from the Taiwan sheet cell. The term index joins `.local/tw_strings.tsv` (every string cell of the Taiwan sheets) with the English sheets of game version 7.31, from `xivapi/ffxiv-datamining` commit `e0f76282a7` under `csv/`. 7.31 is the matching version: of the 19 Addon rows English 7.31 added, the Taiwan client has 18, and of the 18 that 7.35 added, it has none.
- **One English term can have several official renderings.** Free Company is 「公會」 in Addon row 646 and 「所屬公會」 in another. Pick the one whose row matches the context, and cite the sheet and row.
- **A player term the game data lacks goes to `docs/zh-tw-glossary.tsv`.** The agent picks the rendering and marks it `agent`; the user may later change it and mark it `user`. Every plugin uses the same entry. Never change a `user` entry.
- **The agent translates the rest of the prose.** Translate literally and keep the meaning in context. Add nothing: no explanation, no extra information, no marketing. The manifest `Description` and `Punchline` say what the English says and no more.
- **The cycleapple reference forks are a coverage check, not a source.** Their translations show which strings exist; their wording is not copied.

## What is never translated

Command names and their argument tokens, IPC channel names, ImGui `##id` and `###id` suffixes, addon and callback names, persisted configuration keys and default names stored in configuration, JSON, TSV or clipboard export fields, regexes and game-text matchers (those are regional compatibility code, see `docs/api13-port-procedure.md` step 6), log messages and exception text, URLs, file names and plugin InternalNames.

## How the text reaches the screen

1. **Use the plugin's own localization mechanism when it has one** (AutoHook, Hunty and EurekaTrackerAutoPopper resx files, PocketRecorder's locale JSON). Add a `zh-TW` resource. Dalamud reports the Traditional Chinese language as `UiLanguage == "tw"` (this machine's `dalamudConfig.json` has `"LanguageOverride": "tw"`), and `new CultureInfo("tw")` is Twi, so map `tw` to `zh-TW` where the plugin builds its culture.
2. **Otherwise add the catalog.** Copy `scripts/zh_tw/template/Loc.cs` into the plugin and embed `Localization/zh-TW.json`, a flat object from the English visible text to its translation. `Loc.T(english)` returns the translation while `UiLanguage` is `tw` and the English text otherwise, so switching Dalamud to English shows the original interface. `Loc.T` translates only the part before `##`, so an ImGui ID never changes. A composed message becomes one template, `Loc.F("Loaded {0} items", count)`, because Chinese word order differs.
3. **Hard-code only where the catalog cannot reach**: an attribute argument such as `[HelpMessage("...")]` must be a compile-time constant. Each hard-coded string is listed in the inventory with state `hardcoded`.
4. AutoLeve, this account's own plugin, is written in Chinese already; it only gets the term check.

## Records in each fork

- `docs/zh-TW-inventory.tsv`: every candidate string with its `file:line`, review state, priority, the English text, its game terms with their sheet and row, and the translation. `scripts/zh_tw` generates and checks it.
- `docs/TW_API13_CHANGES.md`: one `## Changes` bullet for the localization, and its in-game check under `## Runtime verification`.
- Raise the plugin's `twPatch` in `plugins.json` and publish through the Registry steps in `AGENTS.md`.

## Tools

`scripts/zh_tw/` holds the tools; each prints its own `--help`.

- `glossary.py`: builds the term index under `.local/zh_tw/`, looks up a term, and adds the terms found in each inventory string.
- `cs_strings/`: a Roslyn tool that lists every string literal of a plugin with its location and syntactic context.
- `inventory.py`: classifies those strings into review states and writes `docs/zh-TW-inventory.tsv`.
- `lint.py`: checks a plugin's catalog against its inventory, the term index and `docs/zh-tw-glossary.tsv`.
