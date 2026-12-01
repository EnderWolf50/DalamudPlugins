# Localization gap brief

The brief for the gap round: the user checked the first translation in game and found English still showing in tabs, sidebars, column headers, command help and other places the first round missed. Its task names the plugins, any plugin-specific items, and the commit trailer.

Read first, in full: `docs/zh-tw-localization-batch-brief.md` (every rule there still applies: game terms from the Taiwan client data, literal translation adding nothing, English interface unchanged, the fences, the per-plugin steps 2 to 10), then `docs/zh-tw-glossary.tsv`. Each plugin is its own git repository at `D:\Dev\DalamudPlugins\<folder>`, already localized: it has `docs/zh-TW-inventory.tsv`, a `Loc` (or `TwLoc`) class, or resx files. Other agents work on other plugins at the same time. Do not edit anything in the home repo; do not deploy or push.

## What the first round missed

1. **Labels that are not string literals.** The inventory sees literals only. A tab, sidebar entry, column or combo item drawn from an enum name (`x.ToString()`, `nameof`, `Enum.GetNames`, `ToSentence()`, `Humanize()`, `GetDescription()`), or from a property (`Name => "Free Company"`) drawn elsewhere, never reached the catalog. Run `python scripts/zh_tw/nonliteral.py <folder>` from `D:\Dev\DalamudPlugins`: it lists such call sites and label properties. It is a heuristic; check every hit in the code and decide whether players see it in normal (non-debug) UI. For each one they see:
   - An enum name: give it literals, for example a `switch` mapping each member to `Loc.T("Free Company")`, so each label becomes an inventory row. `Loc.T(x.ToString())` is not enough: no row, no catalog key.
   - A literal held in a property or field and drawn elsewhere: keep the literal (it may also be a config key, an ImGui ID or a CSV header), translate at the draw site (`Loc.T(column.Name)`, or a display-only property such as AllaganLib's `RenderName`), set the literal's row to `translate` with the note `wrapped at use: <file:line>`. Where the label is also an ImGui ID, keep the ID stable: `Loc.T(name) + "###" + name`.
2. **`u8` labels.** A `"..."u8` label whose consumer takes only `ReadOnlySpan<byte>` was preserved. The template now has `Loc.U8(string english)` (`scripts/zh_tw/template/Loc.cs`), which returns the translation as UTF-8 bytes (cached); copy that method and its `using`s into the plugin's `Loc`/`TwLoc` class and write `Loc.U8("Settings")` in place of `"Settings"u8`. Where the consumer also takes a `string` or `ImU8String`, use `Loc.T` instead. Set those rows to `translate`.
3. **Rows parked as P2, `preserve` or `internal-id` that players see.** Review every `translate` row with priority `P2` whose file is not debug, developer or changelog UI, and every `preserve` and `internal-id` row whose text is drawn: tab names, column headers, combo items, input labels (`ImGui.InputInt("hours...", ...)` was P2), default names. Raise what players see in normal UI to `P1`, fix the state, wrap and translate it. Leave genuinely debug-only text at P2.
4. **Command help.** Every command `HelpMessage` and the help text a command prints must be translated (P0), including help built in code rather than in one literal. Commands and their arguments stay English.
5. **Text owned by a library.** Text drawn by a NuGet package or a submodule this workspace does not fork (AllaganLib, ECommons, OtterGui, KamiToolKit, Ocelot, Dalamud) cannot be reached from the plugin. Do not edit it; list each such string the player sees, with the library and where it appears, in your report.

## Kept English: list, do not change

The user decides later which English to keep. For each plugin write `D:\Dev\DalamudPlugins\.local\zh_tw\kept\<folder>.tsv` (UTF-8, tab-separated, header `en	where	kind	candidate	candidate_source	reason`), one line per distinct English text players see in the `tw` interface: English left inside a `zh` (feature and mode names such as `Multi Mode`, `Cosmic Agenda`, `Autorotation`), `preserve` rows players see, and library text from item 5. `where` is one `file:line`; `kind` is one of `feature`, `mode`, `plugin`, `tab`, `term`, `library`, `other`; `candidate` is the rendering you would use: the Taiwan game data rendering when one exists (`glossary.py lookup`, and `candidate_source` = `Sheet:row:col`), otherwise yours (`candidate_source` = `agent`); `reason` says why it is English now. Skip commands, command arguments, placeholders, file names, acronyms the game itself writes in Latin letters (HP, MP, DPS, FATE, CE, NPC), and the plugin's own name. The `.local` folder is outside every repository: writing there is allowed.

## Per plugin

1. Work items 1 to 5 above, plus the plugin-specific items your task lists.
2. `python scripts/zh_tw/inventory.py <folder>`, `python scripts/zh_tw/glossary.py scan <folder>/docs/zh-TW-inventory.tsv`, fill `zh` for every new or raised row, handle the unwrapped list, `python scripts/zh_tw/lint.py <folder> --write-catalog` until exit 0.
3. `dotnet build -c Release` in the project, with no new warnings.
4. One bullet under `## Changes` in `docs/TW_API13_CHANGES.md`, and the pending in-game check under `## Runtime verification` (the places you changed, with Dalamud language `tw` and English).
5. Commit in the plugin's repository on its current branch (do not push), imperative subject, last line the `Co-Authored-By` trailer your task names. Stage files by name (`git add <path>...`), never `git add -A` or `.`.

Final report, at most 40 lines, per plugin: commit SHA or why you stopped; what you fixed per item 1 to 5 (counts and two or three examples); library strings you could not reach; the kept-English file's line count; lint summary line; build result; anything undecided.
