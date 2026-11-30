#!/usr/bin/env python
"""Fork, clone and survey plugins being ported to the Taiwan API 13 line.

Usage:
  python scripts/api13_port.py setup  [internalName ...]
  python scripts/api13_port.py survey [internalName ...]

Targets come from scripts/api13_port_targets.json: the upstream repository and a known-working
Traditional Chinese reference fork with its branch.

setup forks each upstream to EnderWolf50 (skipped when the fork exists), clones the fork into
<home>/<upstream repo name> with submodules, and adds remotes `upstream` and `reference`. Rerunning
it converges on the same state.

survey reads each checkout and writes .local/api13-survey.json: the upstream commit that moved the
plugin past API 13 and its first parent (the last API 13 revision), the reference branch's merge
base with upstream, and the commits and files the reference fork changed since that base.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGETS = ROOT / "scripts" / "api13_port_targets.json"
SURVEY = ROOT / ".local" / "api13-survey.json"
OWNER = "EnderWolf50"
API_LEVEL = 13
LEVEL_PATTERNS = [
    re.compile(r"Dalamud\.NET\.Sdk/(\d+)", re.I),
    re.compile(r'"Dalamud\.NET\.Sdk"\s*:\s*"(\d+)', re.I),
    re.compile(r"<DalamudApiLevel>\s*(\d+)"),
    re.compile(r'Include="DalamudPackager"\s+Version="(\d+)'),
]
FRAMEWORK = re.compile(r"<TargetFrameworks?>\s*net(\d+)\.", re.I)
FRAMEWORK_LEVEL = {8: 10, 9: 13, 10: 14}


def run(cmd: list[str], cwd: Path | None = None, check: bool = False) -> subprocess.CompletedProcess:
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                          stdin=subprocess.DEVNULL)
    if check and proc.returncode != 0:
        raise RuntimeError(f"{' '.join(cmd)} failed: {proc.stderr.strip()[:400]}")
    return proc


def git(repo: Path, *args: str, check: bool = True) -> str:
    return run(["git", *args], cwd=repo, check=check).stdout.strip()


def folder_of(target: dict) -> str:
    return target["upstream"].split("/")[1]


def setup(target: dict) -> str:
    folder = folder_of(target)
    repo = ROOT / folder
    fork = f"{OWNER}/{folder}"
    if run(["gh", "api", f"repos/{fork}", "--jq", ".parent.full_name"]).returncode != 0:
        run(["gh", "repo", "fork", target["upstream"], "--clone=false"], check=True)
    parent = run(["gh", "api", f"repos/{fork}", "--jq", ".parent.full_name"], check=True).stdout.strip()
    if parent.casefold() != target["upstream"].casefold():
        raise RuntimeError(f"{fork} is a fork of {parent}, not {target['upstream']}")
    if not repo.exists():
        run(["git", "clone", f"https://github.com/{fork}", str(repo)], check=True)
    origin = git(repo, "remote", "get-url", "origin")
    if fork.casefold() not in origin.casefold():
        raise RuntimeError(f"{folder} origin is {origin}, expected {fork}")
    branch = target["referenceBranch"]
    remotes = git(repo, "remote").split()
    if "upstream" not in remotes:
        git(repo, "remote", "add", "upstream", f"https://github.com/{target['upstream']}")
    if "reference" not in remotes:
        git(repo, "remote", "add", "-t", branch, "reference", f"https://github.com/{target['reference']}")
    git(repo, "remote", "set-branches", "reference", branch)
    git(repo, "fetch", "upstream", "--tags", "--prune", "--no-recurse-submodules")
    git(repo, "fetch", "reference", "--prune", "--no-tags", "--no-recurse-submodules")
    return f"{folder}: ready (reference {target['reference']}@{branch})"


def build_files(project: str) -> list[str]:
    folder = project.rsplit("/", 1)[0] + "/" if "/" in project else ""
    return sorted({project, f"{folder}Directory.Build.props", "Directory.Build.props", "global.json"})


def api_level(repo: Path, rev: str, files: list[str]) -> int | None:
    """Explicit SDK/packager/manifest level, else the level implied by the target framework."""
    text = "\n".join(git(repo, "show", f"{rev}:{f}", check=False) for f in files)
    levels = [lvl for p in LEVEL_PATTERNS for m in p.finditer(text) if (lvl := int(m.group(1))) >= 9]
    if levels:
        return max(levels)
    frameworks = [FRAMEWORK_LEVEL.get(int(m.group(1))) for m in FRAMEWORK.finditer(text)]
    frameworks = [lvl for lvl in frameworks if lvl]
    return max(frameworks) if frameworks else None


def find_project(repo: Path, rev: str, target: dict) -> str:
    if target.get("project"):
        return target["project"]
    names = [n for n in git(repo, "ls-tree", "-r", "--name-only", rev).splitlines() if n.endswith(".csproj")]
    for want in (target["internalName"], folder_of(target)):
        match = [n for n in names if n.rsplit("/", 1)[-1][:-7].casefold() == want.casefold()]
        if match:
            return min(match, key=len)
    raise RuntimeError(f"no project named {target['internalName']}.csproj; set `project` in the targets file")


def describe(repo: Path, rev: str, files: list[str]) -> dict:
    return {
        "sha": git(repo, "rev-parse", rev),
        "date": git(repo, "show", "-s", "--format=%cs", rev),
        "subject": git(repo, "show", "-s", "--format=%s", rev),
        "tag": git(repo, "describe", "--tags", "--exact-match", rev, check=False) or None,
        "nearestTag": git(repo, "describe", "--tags", "--abbrev=0", rev, check=False) or None,
        "apiLevel": api_level(repo, rev, files),
    }


def last_api13(repo: Path, tip: str, files: list[str]) -> dict:
    """Newest first-parent commit at API 13, and the commit that left it, if any."""
    history = git(repo, "log", "--first-parent", "--format=%H", tip, "--", *files).split()
    tip_level = api_level(repo, tip, files)
    if tip_level is not None and tip_level <= API_LEVEL:
        return {"transition": None, "last": describe(repo, tip, files), "tipLevel": tip_level}
    for i, sha in enumerate(history):
        level = api_level(repo, sha, files)
        if level is not None and level <= API_LEVEL:
            transition = history[i - 1] if i else None
            return {"transition": describe(repo, transition, files) if transition else None,
                    "last": describe(repo, sha if transition is None else f"{transition}^1", files),
                    "tipLevel": tip_level}
    return {"transition": None, "last": None, "tipLevel": tip_level}


def survey(target: dict) -> dict:
    folder = folder_of(target)
    repo = ROOT / folder
    if not git(repo, "symbolic-ref", "-q", "refs/remotes/upstream/HEAD", check=False):
        git(repo, "remote", "set-head", "upstream", "--auto")
    up_branch = git(repo, "symbolic-ref", "--short", "refs/remotes/upstream/HEAD").split("/", 1)[1]
    up_tip = f"upstream/{up_branch}"
    ref_branch = f"reference/{target['referenceBranch']}"
    project = find_project(repo, up_tip, target)
    files = build_files(project)
    result = {"internalName": target["internalName"], "folder": folder, "upstream": target["upstream"],
              "upstreamBranch": up_branch, "reference": f"{target['reference']}@{target['referenceBranch']}",
              "project": project}
    result |= {"api13": last_api13(repo, up_tip, files)}
    base = git(repo, "merge-base", up_tip, ref_branch, check=False)
    if not base:
        alt = [b for b in git(repo, "branch", "-r", "--list", "upstream/*").split() if "->" not in b]
        base = next((b2 for b in alt if (b2 := git(repo, "merge-base", b, ref_branch, check=False))), "")
    result["referenceBase"] = describe(repo, base, files) if base else None
    result["referenceTip"] = describe(repo, ref_branch, files)
    last = (result["api13"].get("last") or {}).get("sha")
    if base and last:
        result["referenceBaseVsLastApi13"] = {
            "baseAncestorOfLast": run(["git", "merge-base", "--is-ancestor", base, last], cwd=repo).returncode == 0,
            "commitsBaseToLast": int(git(repo, "rev-list", "--count", f"{base}..{last}")),
            "commitsLastToBase": int(git(repo, "rev-list", "--count", f"{last}..{base}")),
        }
    if base:
        result["referenceCommits"] = git(repo, "log", "--no-merges", "--format=%h %cs %s", f"{base}..{ref_branch}").splitlines()
        numstat = git(repo, "diff", "--numstat", base, ref_branch).splitlines()
        result["referenceFiles"] = [line.replace("\t", " ") for line in numstat]
    result["referenceSubmodules"] = git(repo, "config", "--blob", f"{ref_branch}:.gitmodules", "--get-regexp", r"submodule\..*\.url",
                                        check=False).splitlines()
    return result


def main() -> int:
    if len(sys.argv) < 2 or sys.argv[1] not in ("setup", "survey"):
        print(__doc__)
        return 2
    targets = json.loads(TARGETS.read_text(encoding="utf-8"))
    wanted = {n.casefold() for n in sys.argv[2:]}
    targets = [t for t in targets if not wanted or t["internalName"].casefold() in wanted]
    action = setup if sys.argv[1] == "setup" else survey

    def guarded(target: dict):
        try:
            return action(target)
        except Exception as exc:
            return {"internalName": target["internalName"], "error": str(exc)} if action is survey else f"{target['internalName']}: ERROR {exc}"

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(guarded, targets))
    if action is setup:
        print("\n".join(results))
        return 0 if not any("ERROR" in r for r in results) else 1
    previous = json.loads(SURVEY.read_text(encoding="utf-8")) if SURVEY.exists() else {}
    previous.update({r["internalName"]: r for r in results})
    SURVEY.parent.mkdir(exist_ok=True)
    SURVEY.write_text(json.dumps(previous, ensure_ascii=False, indent=1), encoding="utf-8")
    for r in results:
        if "error" in r:
            print(f"{r['internalName']}: ERROR {r['error']}")
            continue
        last = r["api13"].get("last") or {}
        base = r.get("referenceBase") or {}
        rel = r.get("referenceBaseVsLastApi13", {})
        print(f"{r['internalName']}: tip API {r['api13']['tipLevel']}, last API13 {last.get('sha', '?')[:9]} {last.get('date')} "
              f"{last.get('tag') or last.get('nearestTag')} | ref base {base.get('sha', '?')[:9]} {base.get('date')} "
              f"(+{rel.get('commitsBaseToLast')} to last, -{rel.get('commitsLastToBase')}) | ref commits {len(r.get('referenceCommits', []))}, "
              f"files {len(r.get('referenceFiles', []))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
