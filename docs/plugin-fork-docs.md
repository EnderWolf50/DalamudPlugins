# Plugin fork docs

Every plugin fork carries the same two files, so a session started in any plugin finds its Taiwan API 13 record the same way. Write them in English, with repository-relative paths only. `<Plugin>` is the plugin's InternalName, the name players see, which can differ from the repository name.

## `AGENTS.md`

```markdown
# <Plugin> Taiwan API 13 branch

`<branch>` keeps <upstream owner/repo> at its last Dalamud API 13 revision for the Taiwan client (game 7.3), plus the changes in `docs/TW_API13_CHANGES.md`. Read that record before changing this branch.

## Invariants

- <a rule this plugin needs that the record does not make obvious>
```

The opening sentence names the base truthfully: a branch pinned before its last API 13 revision says "an earlier Dalamud API 13 revision than its last one", and a branch built from a newer upstream says it is backported to Dalamud API 13. Keep `## Invariants` only for a plugin with rules of its own; drop the heading when there are none.

## `docs/TW_API13_CHANGES.md`

These sections, in this order. A section with nothing to say reads `None.` or `Not recorded.` instead of disappearing, so a missing fact stays visible.

1. `# <Plugin> Taiwan API 13 maintenance`
2. `## Lineage`: the upstream repository; the base revision as a full SHA plus its tag or commit date; the evidence for where the base sits on API 13 (usually the next upstream commit moving `Dalamud.NET.Sdk`, `DalamudApiLevel` or `DalamudPackager`, since some projects switch API through the packager alone); any other remote compared against.
3. `## Changes`: one bullet per change from the base, ``- `path`: what changed and why``, covering committed and uncommitted work alike. A plugin with none reads `None. The branch is the upstream base unchanged.`
4. `## Build and package`: the build command and the package facts last verified (`DalamudApiLevel`, the DLL's upstream `AssemblyVersion` and the published one that `scripts/build_plugins.py` stamps into the manifest, date).
5. `## Runtime verification`: what was confirmed in game and when, then what is still pending.
6. `## Rebase policy`: how to take a newer upstream revision without leaving API 13.

After changing either file or the checkout's remotes, run `python scripts/check_lineage.py <folder>` from the home repo. It flags a repository written next to the wrong remote name, a `<remote>/<branch>` ref that does not resolve, uncommitted or untracked work the clean tree does not have, and "Local commits: none" on a branch with code commits.

Material that is not a maintenance record (a localization inventory, a build script's notes) stays in its own file under `docs/`, linked from the record.
