# DalamudPlugins home repo

The home for FFXIV Dalamud plugin work: run agents here. Each plugin is its own git repository cloned into a top-level folder and ignored by this repo. Plugin code changes and commits belong to the plugin's repository; this repo holds what spans plugins: this file, the Dalamud skills, and plans or findings under `docs/` that concern more than one plugin.

## Skills

The `dalamud-*` skills install here, not globally: `skills-lock.json` pins them and `pnpm dlx skills@latest experimental_install` restores them into `.agents/skills` and `.claude/skills`. Their source is `dalamud/` in EnderWolf50/skills; change them there, then rerun the install.

Two skills are written here instead: edit them in `.agents/skills/`, which `.claude/skills` links to. `ffxiv-mmd-dance` turns an MMD dance into a Penumbra emote mod. `anomech-scenario` covers writing and correcting AnoMech scenarios and strats.

A plugin is its own git repository, so a session started inside one loads none of these skills. `scripts/link-plugins.ps1` junctions them (and `anomech-scenario` into `AnoMech`) into every plugin's `.claude/skills` and `.agents/skills` and hides the links through the plugin's `info/exclude`; rerun it after cloning a plugin or reinstalling the skills. This repo keeps no `CLAUDE.md`: Claude Code reads this `AGENTS.md` directly, from plugin sessions too, while a `CLAUDE.md` importing it is skipped there as an external import.

## Machine-local config

`.local/dalamud.json` (gitignored) holds `deployRoot`, this machine's plugin collection. `dalamud-plugin-build` reads it through its `find_home.py` and asks for the value when it is missing; `Ices-Cosmic-Exploration/api13/build_deploy.py` reads it too.

## Repositories

Each plugin folder is a clone of its fork under EnderWolf50, remote `origin`, with the original repository as remote `upstream`; work is pushed to `origin` only. Add a missing one from this repo's root with `git clone --recurse-submodules https://github.com/<fork> '<folder>'` and `git -C '<folder>' remote add upstream https://github.com/<upstream>`, then run `scripts/link-plugins.ps1`. A new plugin gets an entry in `plugins.json`, a fork (`gh repo fork <upstream> --clone=false --default-branch-only`; a fork carries only `api13`, plus ICE's `api13-latest` and AnoMech's `tea-scenarios`, since upstream's branches stay on `upstream`), and the two docs described in `docs/plugin-fork-docs.md`.

`plugins.json` lists every plugin: its folder, the packaging `project`, the `internalName` players see, the `fork` (remote `origin`), the `upstream` (remote `upstream`) and the `deployFolder` under the deploy root. The deploy folder and InternalName can each differ from the folder name, so read them from there.

- `AutoLeve` is EnderWolf50's own plugin, a rewrite of a Daily Routines module, not a fork: its `upstream` in `plugins.json` is `null` and its checkout has no `upstream` remote.
- `WheresMyItem` (shown as Where's My Item, `/wmi`) is EnderWolf50's own plugin too, written from scratch, with the same `null` upstream.
- `ffxiv_bossmod` is a standalone repository, not a GitHub fork: `BossmodReborn` is itself a fork of `awgil/ffxiv_bossmod`, and an account holds one fork per fork network.
- `SortaKinda`'s `KamiToolKit` submodule points at the fork `EnderWolf50/KamiToolKit`, branch `api13`, which carries the API 13 `ushort` fix, and `InventoryTools`' `CriticalCommonLib` submodule points at the fork `EnderWolf50/CriticalCommonLib`, branch `api13`, which reads Taiwan retainer market listings from live inventory, and `VanillaPlus`' `KamiToolKit` submodule points at the fork `EnderWolf50/KamiToolKit`, branch `api13-vanillaplus`, which carries the colour picker's UI scale fix; every other submodule points at its upstream.
- `Ices-Cosmic-Exploration` publishes ICE 1.0.0.7 from its branch `api13-latest`, the ICE 1.0.0.7 backport, which the checkout has checked out instead of the default branch `api13`; `api13` keeps ICE 0.0.73.39 unpublished. The user had it published unchecked on 2026-11-30 (Registry, step 3); the in-game checks in `docs/ice-ipc-compat-api13.md` are still open. Under `API13` it registers ICE 0.78.25's `AH4_` fishing presets, because AutoHook's `api13` cannot import 1.0.0.7's own.
- `AnoMech` publishes from its branch `tea-scenarios`, `api13` plus our own TEA scenarios (P1.5 1211, P4 Final Word, P4 Fate Calibration α and β), from 0.5.2.3 on, and a `TW` strat region in FRU (0.5.2.9) and TEA (0.5.2.10); `api13` stays at 0.5.2.2 without them. Check `tea-scenarios` out before building, or the release drops the scenarios. The user had 0.5.2.3 (2026-12-23), 0.5.2.4 (2026-12-24) and 0.5.2.6 (2026-12-25) published unchecked (Registry, step 3); the open in-game checks are in its `docs/TW_API13_CHANGES.md`. 0.5.2.11 (2026-12-30) carries the FRU work alone, at the user's word: the UCOB, UWU, TEA, DSR and TOP work done since 0.5.2.10 is only in the local `tea-scenarios`, so pushing that branch waits until the user releases it.
- Most plugins ported from cycleapple's Taiwan repositories also have remote `reference`, the cycleapple Traditional Chinese fork the port compared against (`docs/api13-port-procedure.md`). `Ices-Cosmic-Exploration` names it `cycleapple`, and `Dalamud-VFXEditor` names it `tw` (`cycleapple/Dalamud-VFXEditor-API13`). It is only there to compare against, and Fixes, below, covers any third-party code: what its branch or a build installed from cycleapple's repositories has or lacks says nothing about our fork until the fork's own source confirms it.

## Branches

The Traditional Chinese client runs game 7.3 on Dalamud API 13, behind the global client, so each plugin is on an `api13` branch, the fork's default branch, tracking `origin`. Where it starts on upstream, its base, and why is in the plugin's own `docs/TW_API13_CHANGES.md`: usually the last API 13 revision or an earlier pin. A few branches backport a newer upstream release whole (ICE 1.0.0.7, AnoMech, PocketRecorder; `docs/api13-port-status.md`), which brings that release's features along, so such a base is the user's decision, plugin by plugin. Commit each change locally, and push it to `origin` only once it is verified (in game, for anything a plugin build carries) or the user says to push; `git log --oneline HEAD --not --remotes` lists what still waits.

Newer upstream versions also write files and share strings our builds may not read (Penumbra's v4 `meta.json`, Glamourer's v3 designs). `python scripts/format_drift.py [folder ...]` lists every `*Version` constant that changed between each fork's base and upstream's default branch, into `.local/format_drift.json`; a changed file, preset or share-string version there is a lead to check, while configuration versions stay local to each machine. Formats versioned without such a constant do not show up.

## Fixes

On top of its base, a fix repairs a bug or a compatibility problem with the least change, and adds no user-facing feature the base lacks. A file that a newer upstream version writes and our build mis-reads is a compatibility problem: read it without failing, skip what the base has no feature for, and keep the current value where the file records none. A feature the base lacks or disables stays out, even when a newer file uses it.

Code comes only from the plugin's official upstream or from ourselves. The official upstream is the original author's repository, the `upstream` in `plugins.json`, not a fork of it. Taking anything else from a third party (a commit, a hunk, a signature, an offset, a string, a submodule) waits for the user's yes to that item, asked before it is used: name the repository, the commit, what it changes and what writing it ourselves would take. Reporting it afterwards is not asking. When upstream has no API 13 revision, say so and ask for the base; the backport is then written here.

Take the fix from the first source that has one:

1. Port from upstream revisions still on API 13 and newer than the base (`dalamud-plugin-build`, step 3). A whole-release backport has none.
2. Backport upstream's own fix from its newer line, copied as written: keep only the parts of its commit that fix this problem, and adapt only what the base lacks, game data changed after 7.3 included.
3. Write the smallest fix yourself, from upstream's source, the official Dalamud and FFXIVClientStructs history, and the Taiwan client's own executable and sheets.

The plugin's `docs/TW_API13_CHANGES.md` names the route, the source commit, and what was left out and why.

## Registry

`repo.json` is a Dalamud custom plugin repository, served from `https://raw.githubusercontent.com/EnderWolf50/DalamudPlugins/main/repo.json`. Each entry is the plugin's packaged manifest with `RepoUrl` and the download links pointing at its fork's release `api13-v<AssemblyVersion>`, asset `latest.zip`. To publish a change:

1. `python scripts/build_plugins.py [folder ...]` builds against `DALAMUD_HOME` and checks each package is API 13; results go to `.local/builds.json`.
2. Commit each rebuilt plugin; it stays unpushed until step 4.
3. Deploy the same commit (Deploy, below) and ask the user to check it in game as a dev plugin. Go on only once they report it works, or tell you to publish it unchecked; a clean build, or a check of an earlier build, does not count.
4. Push each checked plugin to `origin`, then run `python scripts/publish.py [folder ...]`, which creates or refreshes each release and rewrites `repo.json`, then checks every download link. Named folders limit it to those plugins: every other plugin keeps its current `repo.json` entry, so builds that were never released stay out of the registry.
5. Commit and push `repo.json` here. The commit message names each plugin and version and what changed; it says nothing about the in-game check.

Versions and bases follow upstream only; another repository's numbering for the same plugin, such as cycleapple's Taiwan repositories, is never matched. Dalamud keeps only the highest version folder of a plugin at startup, so while a higher version installed from such a repository is still on disk, ours is deleted on every restart: uninstall that copy and restart the game once before installing ours.

`external_plugins.json` lists plugins listed as another repository publishes them, neither forked nor built here: `publish.py` copies each one's API 13 entry unchanged from that repository's listing, download links included; the API level picks among entries sharing an InternalName, for a repository that lists one per API level. `python scripts/publish.py --registry-only` rewrites `repo.json` without touching any release.

A published `AssemblyVersion` is the upstream version with its last component times 100 plus the plugin's `twPatch` in `plugins.json` (upstream 4.0.4.8 at patch 1 publishes as 4.0.4.801). `build_plugins.py` writes it into the packaged manifest only: Dalamud compares and installs by the manifest and never reads the DLL's version, so the DLL and the plugin's own code keep the upstream version. Dalamud offers an update only when `AssemblyVersion` rises, so raise `twPatch` before republishing the same upstream version, and set it back to 1 on moving to a newer upstream release. Where upstream sets its version only in CI from a release tag, `buildProperties` passes the tag at or before the base as `Version`, `AssemblyVersion` and `FileVersion`; ffxiv_bossmod has no release tag at its base, so it stays at upstream's `0.0.0.0`. AutoLeve follows the same rule from its own source version, since it has no upstream.

## Deploy

Builds deploy to `<deployRoot>\<deploy folder>` through `dalamud-plugin-build`; the deploy folder is each plugin's `deployFolder` in `plugins.json`. A plugin whose entry has `devConfiguration` is deployed from that build configuration instead of Release: Penumbra's is `Debug`, because a Release Penumbra disables itself when loaded from outside `installedPlugins` (`Penumbra/Services/ValidityChecker.cs`); `scripts/zh_tw/ship.py` follows it, and publishing still packages Release. In the deploy root, `.api12\` holds archived API 12 builds and `Loporrit\` is LoporritSync's file cache; neither is a deploy target. LoporritSync itself installs from the official Traditional Chinese listing, `https://raw.githubusercontent.com/loporrit/LoporritSync/master/repo_TC.json`, not from a checkout here.
