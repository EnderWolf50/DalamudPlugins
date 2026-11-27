# DalamudPlugins home repo

The home for FFXIV Dalamud plugin work: run agents here. Each plugin is its own git repository cloned into a top-level folder and ignored by this repo. Plugin code changes and commits belong to the plugin's repository; this repo holds what spans plugins: this file, the Dalamud skills, and plans or findings under `docs/` that concern more than one plugin.

## Skills

The `dalamud-*` skills install here, not globally: `skills-lock.json` pins them and `pnpm dlx skills@latest experimental_install` restores them into `.agents/skills` and `.claude/skills`. Their source is `dalamud/` in EnderWolf50/skills; change them there, then rerun the install.

A plugin is its own git repository, so a session started inside one loads none of these skills. `scripts/link-plugins.ps1` junctions them into every plugin's `.claude/skills` and `.agents/skills` and hides the links through the plugin's `info/exclude`; rerun it after cloning a plugin or reinstalling the skills. This repo keeps no `CLAUDE.md`: Claude Code reads this `AGENTS.md` directly, from plugin sessions too, while a `CLAUDE.md` importing it is skipped there as an external import.

## Machine-local config

`.local/dalamud.json` (gitignored) holds `deployRoot`, this machine's plugin collection. `dalamud-plugin-build` reads it through its `find_home.py` and asks for the value when it is missing; `Ices-Cosmic-Exploration/api13/build_deploy.py` reads it too.

## Repositories

Clone a missing one with `git clone --recurse-submodules <upstream> '<folder>'` from this repo's root, and add a row for each new one.

| Folder | Upstream | InternalName | Deploy folder |
| --- | --- | --- | --- |
| AdventurerInNeed | https://github.com/Caraxi/AdventurerInNeed | AdventurerInNeed | AdvanturerInNeed |
| ARealmRecorded | https://github.com/UnknownX7/ARealmRecorded | ARealmRecorded | ARealmRecorded |
| AutoDuty | https://github.com/erdelf/AutoDuty | AutoDuty | AutoDuty |
| AutoHook | https://github.com/PunishXIV/AutoHook | AutoHook | AutoHook |
| BossModReborn | https://github.com/FFXIV-CombatReborn/BossmodReborn | BossModReborn | BossModReborn |
| Dalamud-VFXEditor | https://github.com/0ceal0t/Dalamud-VFXEditor | VFXEditor | VFXEditor |
| ffxiv_bossmod | https://github.com/awgil/ffxiv_bossmod | BossMod | BossMod |
| ffxiv_visland | https://github.com/awgil/ffxiv_visland | visland | visland |
| GatherBuddyReborn | https://github.com/FFXIV-CombatReborn/GatherBuddyReborn | GatherBuddyReborn | GatherBuddyReborn |
| Honorific | https://github.com/Caraxi/Honorific | Honorific | Honorific |
| Hunty | https://github.com/Infiziert90/Hunty | Hunty | Hunty |
| Ices-Cosmic-Exploration | https://github.com/LeontopodiumNivale14/Ices-Cosmic-Exploration | ICE | ICE |
| JustBackup | https://github.com/NightmareXIV/JustBackup | JustBackup | JustBackup |
| RotationSolverReborn | https://github.com/FFXIV-CombatReborn/RotationSolverReborn | RotationSolver | RotationSolver |
| SortaKinda | https://github.com/MidoriKami/SortaKinda | SortaKinda | SortaKinda |
| TiltedPlugin | https://github.com/meoiswa/TiltedPlugin | Tilted | Tilted |

- `Ices-Cosmic-Exploration` also has remote `cycleapple`, and `Dalamud-VFXEditor` has remote `tw` (`cycleapple/Dalamud-VFXEditor-API13`): Traditional Chinese forks to compare against before porting a fix yourself.

## Branches

The Traditional Chinese client runs game 7.3 on Dalamud API 13, behind the global client, so each plugin is checked out on a local `api13` branch (`api13-latest` in `Ices-Cosmic-Exploration`). It starts at the last upstream revision on API 13 and may carry local commits that exist on no remote; list them with `git log --oneline HEAD --not --remotes` before replacing or rebasing a checkout. Upstream's default branch targets a newer API, so take updates from upstream revisions still on API 13 (`dalamud-plugin-build`, step 3).

## Deploy

Builds deploy to `<deployRoot>\<deploy folder>` through `dalamud-plugin-build`; the deploy folder is the name in the table, which can differ from both the repository and the InternalName. In the deploy root, `.api12\` holds archived API 12 builds and `Loporrit\` is LoporritSync's file cache; neither is a deploy target. LoporritSync itself installs from the official Traditional Chinese listing, `https://raw.githubusercontent.com/loporrit/LoporritSync/master/repo_TC.json`, not from a checkout here.
