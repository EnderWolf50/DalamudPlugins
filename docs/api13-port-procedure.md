# Porting a plugin to the Taiwan API 13 line

How one plugin from `scripts/api13_port_targets.json` becomes an `api13` branch on its EnderWolf50 fork. The goal: the plugin at its last upstream revision that is still on Dalamud API 13 and still runs on the Taiwan client, with only the changes that client needs to work. No feature is added, changed or removed, and the interface is not translated: that is a separate pass, `docs/zh-tw-localization.md`.

`python scripts/api13_port.py setup <InternalName>` has already forked and cloned the plugin into `<home>/<upstream repo name>` with remotes `origin` (the fork), `upstream`, and `reference` (a known-working Traditional Chinese fork, one branch). `python scripts/api13_port.py survey <InternalName>` writes its entry in `.local/api13-survey.json`: the main project, the API transition commit and its first parent (`api13.last`), the reference fork's merge base with upstream, and the commits and files the reference changed since then.

## Read first

- `AGENTS.md` and `docs/plugin-fork-docs.md` in the home repo.
- `.claude/skills/dalamud-plugin-build/SKILL.md` for clone, build, package verification.
- `.claude/skills/dalamud-regional-client-adaptation/SKILL.md` and its `references/taiwan-api13.md` and `references/signature-drift-and-historical-pinning.md`.
- `Honorific/AGENTS.md` and `Honorific/docs/TW_API13_CHANGES.md` as a finished example.

## Steps

1. **Confirm the base.** Read the transition commit's diff (`git show <transition> -- <project>`) and confirm it is the move off API 13, and that `api13.last` still declares API 13 (SDK 13.x, `DalamudPackager` 13.x, or `net9.0-windows` with packager 2.1.x). When the survey has no `api13.last`, or the date looks wrong, find the transition by hand with `git log --first-parent -p -- <project>` and say how you found it. The global client moved to API 14 with game 7.4 in mid-December 2025, so a base dated well after that is suspect: some projects keep `DalamudPackager` 13.x long after the move (Artisan kept 13.1.0 through API 15) and take their API level from the Dalamud they build against, which leaves a commit such as "7.4" as the only marker.

2. **Branch and submodules.** `git switch -c api13 <base>` (inspect an existing `api13` before touching it), then `git -c url.https://github.com/.insteadOf=git@github.com: submodule update --init --recursive`. A submodule whose host is unreachable is a blocker to report, with what the reference fork does about it.

3. **Build against the Taiwan Dalamud.** Follow `dalamud-plugin-build` steps 5 to 8 with `DalamudLibPath` set to `$DALAMUD_HOME`. The packaged manifest must say `DalamudApiLevel` 13. A failure from FFXIVClientStructs or Dalamud API drift means upstream's later API 13 code expects a newer Dalamud than the Taiwan one: go to step 5 rather than patching around it.

4. **Scan signatures.** From the home repo, `python scripts/sigscan.py <folder>`. It matches every byte-pattern literal in the checkout against the Taiwan `ffxiv_dx11.exe`. For each pattern outside FFXIVClientStructs with zero matches, find where it is used: a mandatory hook or `ScanText` in a constructor stops the plugin loading, while a fallible or optional one only disables that feature. Missing patterns inside a bundled FFXIVClientStructs copy only matter if the plugin initializes that copy's resolver. The scan does not cover fixed memory offsets (`[FieldOffset]` structs and hard-coded offsets the plugin defines itself, outside FFXIVClientStructs): compare them with the reference fork, port any offset the reference changed, and list the rest as in-game checks.

5. **Step back when the base is not viable.** A mandatory signature missing (step 4) or a Dalamud API drift build failure (step 3) means the base is too new for the Taiwan game binary. Move the base to the newest earlier first-parent upstream revision without that problem (`git log -S'<pattern>'` finds when a signature arrived), and repeat steps 2 to 4. The reference fork's merge base runs in game on the Taiwan client, so it is a lower bound you need not go below. Record every step back and its evidence. Patching a signature or deleting the feature that needs it is a feature change: report it instead.

6. **Port only what the Taiwan client needs.** Go through the reference fork's commits since its merge base (`referenceCommits`, `git diff <referenceBase> reference/<branch>`) and put each change in one bucket:
   - interface translation or localization: skip;
   - version bump, repository or packaging metadata: skip unless the build needs it;
   - a fix without which a feature fails on the Taiwan client: port it, adapted to the base. These are runtime `ClientLanguage` handling (the Taiwan runtime reports `TraditionalChinese` = 7, see `taiwan-api13.md`), Lumina lookups through an English sheet the Taiwan client lacks, matching of game dialog or chat text, and signatures.
   - a feature, behaviour change or upstream backport: skip and list it.

   A reference fix made for an older Taiwan Dalamud may be unnecessary here: before porting a workaround for a missing ClientStructs member or Dalamud API, check the member exists in this machine's `$DALAMUD_HOME` assemblies; porting an unneeded workaround removes a feature. Some upstreams keep their own Taiwan branches (`git branch -r --list 'upstream/*tw*'`); compare against them as evidence, but keep the base on the API 13 line above.

   Also search the base for the same failure patterns the reference may have missed (a `switch` over `ClientLanguage` that throws, `ClientLanguage.English` sheet reads, hard-coded English game text). Fix one only when the code shows it fails on the Taiwan client; otherwise list it as a pending in-game check. Make each fix the smallest change that keeps upstream's behaviour on other clients. A dialog or chat phrase you add comes from the Taiwan client's own data (a Lumina read of its sheets, or a recorded real sample), never from a translation. `.local/tw_strings.tsv` holds every string cell of the Taiwan sheets as `sheet<TAB>row<TAB>column<TAB>text`, with payload tags stripped and line breaks written as `\r\n`; regenerate it with `dotnet run --project scripts/tw_sheet_dump -- "<gamePath>\game\sqpack" .local/tw_strings.tsv` (`gamePath` is in `.local/dalamud.json`). To find what an upstream string is, look up the same sheet and row in an English or Japanese datamining source, or the row whose upstream-language text matches, then read that row's Taiwan text. When the plugin clicks or confirms on a match, the phrase must identify only the intended dialog: search the Taiwan sheets for every row containing it, and prefer the narrowest phrase unique to that dialog, because a phrase shared with another dialog (a discard confirmation, say) can make the plugin confirm something irreversible.

7. **Record and commit.** Add `AGENTS.md` and `docs/TW_API13_CHANGES.md` per `docs/plugin-fork-docs.md`, in English, with repository-relative paths. One commit per ported fix, then one for the docs; end each message with the attribution line the session gives. Leave `bin/` and `obj/` out. "Last verified build" names the commit that was built; when only docs sit on top of it, say the source is identical to that commit.

8. **Publish the branch.** `git push -u origin api13`, then `gh repo edit EnderWolf50/<folder> --default-branch api13`.

Leave the home repo's `plugins.json`, `repo.json` and releases to the coordinator, and do not deploy to the deploy root.

## Report

- Base: full SHA, tag or date, the transition commit, and every step back with its evidence.
- Ported fixes: file and reason for each. Skipped reference changes: counts per bucket, naming each feature or behaviour change.
- Build: project path, packaged `DalamudApiLevel` and `AssemblyVersion`, `latest.zip` path and SHA-256, and the `AssemblyVersion` the reference fork ships (from its project or manifest at its branch tip). Do not change the version yourself: the source keeps upstream's version, and `scripts/build_plugins.py` stamps the published one into the packaged manifest from the plugin's `twPatch` (`AGENTS.md`, Registry). Record both, the DLL's and the published.
- Signature scan: totals, and each missing pattern with its usage and whether it is mandatory.
- The `plugins.json` fields: `folder`, `project`, `internalName`, `fork`, `upstream`, `deployFolder` (default the InternalName), and `buildProperties` if the build needed any.
- Pending in-game checks, and any decision only the user can make.
