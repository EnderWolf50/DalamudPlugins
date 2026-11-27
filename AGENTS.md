# DalamudPlugins home repo

The home for FFXIV Dalamud plugin work: run agents here. Each plugin is its own git repository cloned into a top-level folder and ignored by this repo. Plugin code changes and commits belong to the plugin's repository; this repo holds what spans plugins: this file, the Dalamud skills, and plans or findings under `docs/` that concern more than one plugin.

## Skills

The `dalamud-*` skills install here, not globally: `skills-lock.json` pins them and `pnpm dlx skills@latest experimental_install` restores them into `.agents/skills` and `.claude/skills`. Their source is `dalamud/` in EnderWolf50/skills; change them there, then rerun the install.

A plugin is its own git repository, so a session started inside one loads none of these skills. `scripts/link-plugins.ps1` junctions them into every plugin's `.claude/skills` and `.agents/skills` and hides the links through the plugin's `info/exclude`; rerun it after cloning a plugin or reinstalling the skills. This repo keeps no `CLAUDE.md`: Claude Code reads this `AGENTS.md` directly, from plugin sessions too, while a `CLAUDE.md` importing it is skipped there as an external import.

## Machine-local config

`.local/dalamud.json` (gitignored) holds `deployRoot`, this machine's plugin collection. `dalamud-plugin-build` reads it through its `find_home.py` and asks for the value when it is missing; `Ices-Cosmic-Exploration/api13/build_deploy.py` reads it too.

## Repositories

Each plugin folder is a clone of its fork under EnderWolf50, remote `origin`, with the original repository as remote `upstream`; work is pushed to `origin` only. Add a missing one from this repo's root with `git clone --recurse-submodules https://github.com/<fork> '<folder>'` and `git -C '<folder>' remote add upstream https://github.com/<upstream>`, then run `scripts/link-plugins.ps1`. A new plugin gets a row here, a fork (`gh repo fork <upstream> --clone=false`), and the two docs described in `docs/plugin-fork-docs.md`.

| Folder | Fork (`origin`) | Upstream (`upstream`) | InternalName | Deploy folder |
| --- | --- | --- | --- | --- |
| AdventurerInNeed | EnderWolf50/AdventurerInNeed | Caraxi/AdventurerInNeed | AdventurerInNeed | AdvanturerInNeed |
| ARealmRecorded | EnderWolf50/ARealmRecorded | UnknownX7/ARealmRecorded | ARealmRecorded | ARealmRecorded |
| AutoDuty | EnderWolf50/AutoDuty | erdelf/AutoDuty | AutoDuty | AutoDuty |
| AutoHook | EnderWolf50/AutoHook | PunishXIV/AutoHook | AutoHook | AutoHook |
| BossModReborn | EnderWolf50/BossmodReborn | FFXIV-CombatReborn/BossmodReborn | BossModReborn | BossModReborn |
| Dalamud-VFXEditor | EnderWolf50/Dalamud-VFXEditor | 0ceal0t/Dalamud-VFXEditor | VFXEditor | VFXEditor |
| ffxiv_bossmod | EnderWolf50/ffxiv_bossmod | awgil/ffxiv_bossmod | BossMod | BossMod |
| ffxiv_visland | EnderWolf50/ffxiv_visland | awgil/ffxiv_visland | visland | visland |
| GatherBuddyReborn | EnderWolf50/GatherBuddyReborn | FFXIV-CombatReborn/GatherBuddyReborn | GatherBuddyReborn | GatherBuddyReborn |
| Honorific | EnderWolf50/Honorific | Caraxi/Honorific | Honorific | Honorific |
| Hunty | EnderWolf50/Hunty | Infiziert90/Hunty | Hunty | Hunty |
| Ices-Cosmic-Exploration | EnderWolf50/Ices-Cosmic-Exploration | LeontopodiumNivale14/Ices-Cosmic-Exploration | ICE | ICE |
| JustBackup | EnderWolf50/JustBackup | NightmareXIV/JustBackup | JustBackup | JustBackup |
| RotationSolverReborn | EnderWolf50/RotationSolverReborn | FFXIV-CombatReborn/RotationSolverReborn | RotationSolver | RotationSolver |
| SortaKinda | EnderWolf50/SortaKinda | MidoriKami/SortaKinda | SortaKinda | SortaKinda |
| TiltedPlugin | EnderWolf50/TiltedPlugin | meoiswa/TiltedPlugin | Tilted | Tilted |

- `ffxiv_bossmod` is a standalone repository, not a GitHub fork: `BossmodReborn` is itself a fork of `awgil/ffxiv_bossmod`, and an account holds one fork per fork network.
- `SortaKinda`'s `KamiToolKit` submodule points at the fork `EnderWolf50/KamiToolKit`, branch `api13`, which carries the API 13 `ushort` fix; every other submodule points at its upstream.
- `Ices-Cosmic-Exploration` also has remote `cycleapple`, and `Dalamud-VFXEditor` has remote `tw` (`cycleapple/Dalamud-VFXEditor-API13`): Traditional Chinese forks to compare against before porting a fix yourself.

## Branches

The Traditional Chinese client runs game 7.3 on Dalamud API 13, behind the global client, so each plugin is on an `api13` branch (`api13-latest` in `Ices-Cosmic-Exploration`), the fork's default branch, tracking `origin`. Where it starts on upstream and why (usually the last API 13 revision, sometimes an earlier pin or a backport) is in the plugin's own `docs/TW_API13_CHANGES.md`. Commit and push to `origin` so no work exists only on this machine; `git log --oneline HEAD --not --remotes` lists anything unpushed. Upstream's default branch targets a newer API, so take updates from upstream revisions still on API 13 (`dalamud-plugin-build`, step 3).

## Deploy

Builds deploy to `<deployRoot>\<deploy folder>` through `dalamud-plugin-build`; the deploy folder is the name in the table, which can differ from both the repository and the InternalName. In the deploy root, `.api12\` holds archived API 12 builds and `Loporrit\` is LoporritSync's file cache; neither is a deploy target. LoporritSync itself installs from the official Traditional Chinese listing, `https://raw.githubusercontent.com/loporrit/LoporritSync/master/repo_TC.json`, not from a checkout here.
