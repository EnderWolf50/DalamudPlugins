#!/usr/bin/env python
"""Publish each built plugin as a GitHub release on its fork, then write repo.json.

Usage: python scripts/publish.py [--dry-run] [--registry-only] [folder ...]

Reads plugins.json and .local/builds.json (from build_plugins.py). Each plugin whose build is OK
gets release `api13-v<AssemblyVersion>` on its fork, targeting the commit its branch has on the
fork, with the package as asset `latest.zip`; an existing release of that tag has the asset
replaced. repo.json then lists every published plugin for Dalamud's custom plugin repositories,
from the packaged manifest with RepoUrl and the download links pointing at the fork.

external_plugins.json lists plugins taken as they are from another repository: each entry's
InternalName is copied unchanged from the `repo` URL's repo.json, download links included, so it
is neither forked nor built here. Only the API 13 entry counts, since one listing can carry the
same InternalName once per API level. --registry-only skips the releases and only rewrites repo.json.
Folders named on the command line limit both steps to those plugins: only they get a release, and only
their repo.json entries are rebuilt, while every other plugin keeps the entry repo.json already has, so
an OK build in .local/builds.json that was never released does not reach the registry. Without folders,
repo.json lists every plugin whose build is OK.
"""

from __future__ import annotations

import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILDS = ROOT / ".local" / "builds.json"
REGISTRY = ROOT / "repo.json"
EXTERNAL = ROOT / "external_plugins.json"
if {"-h", "--help"} & set(sys.argv[1:]):
    print(__doc__)
    raise SystemExit(0)
# Any other unknown option stops here: without a recognised flag the script publishes every plugin.
UNKNOWN_OPTIONS = [a for a in sys.argv[1:] if a.startswith("-") and a not in ("--dry-run", "--registry-only")]
if UNKNOWN_OPTIONS:
    raise SystemExit(f"Unknown option(s): {UNKNOWN_OPTIONS}\n{__doc__}")
DRY_RUN = "--dry-run" in sys.argv
REGISTRY_ONLY = "--registry-only" in sys.argv
ONLY = {a for a in sys.argv[1:] if not a.startswith("--")}
API_LEVEL = 13


def sh(cmd: list[str], cwd: Path = ROOT, check: bool = True) -> subprocess.CompletedProcess:
    result = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if check and result.returncode != 0:
        raise SystemExit(f"{' '.join(cmd)} failed: {result.stderr.strip() or result.stdout.strip()}")
    return result


def tag_of(build: dict) -> str:
    return f"api13-v{build['assemblyVersion']}"


def download_url(plugin: dict, build: dict) -> str:
    return f"https://github.com/{plugin['fork']}/releases/download/{tag_of(build)}/latest.zip"


def pushed_commit(plugin: dict) -> str:
    repo = ROOT / plugin["folder"]
    branch = sh(["git", "branch", "--show-current"], repo).stdout.strip()
    remote = sh(["git", "ls-remote", "origin", f"refs/heads/{branch}"], repo).stdout.split()
    if not remote:
        raise SystemExit(f"{plugin['folder']}: branch {branch} is not on origin; push it first")
    return remote[0]


def release(plugin: dict, build: dict) -> None:
    repo, tag = plugin["fork"], tag_of(build)
    package = ROOT / build["package"]
    asset = f"{package}#latest.zip"
    exists = sh(["gh", "release", "view", tag, "--repo", repo], check=False).returncode == 0
    if DRY_RUN:
        print(f"would {'replace asset on' if exists else 'create'} {repo} {tag}")
        return
    if exists:
        sh(["gh", "release", "upload", tag, str(package), "--repo", repo, "--clobber"])
    else:
        upstream = build.get("upstreamVersion", build["assemblyVersion"])
        origin = f" (upstream {upstream}, Taiwan patch {plugin['twPatch']})" if plugin.get("twPatch") is not None else ""
        notes = (f"Taiwan client build of {build['manifest'].get('Name', plugin['internalName'])} {build['assemblyVersion']}{origin} "
                 f"for Dalamud API {build['dalamudApiLevel']}. See docs/TW_API13_CHANGES.md for the changes from upstream.\n\n"
                 f"latest.zip SHA-256: {build['sha256']}")
        sh(["gh", "release", "create", tag, str(package), "--repo", repo, "--target", pushed_commit(plugin),
            "--title", f"{plugin['internalName']} {build['assemblyVersion']} (API {build['dalamudApiLevel']})", "--notes", notes])
    print(f"released {repo} {tag}")


def entry(plugin: dict, build: dict) -> dict:
    manifest = {k: v for k, v in build["manifest"].items() if v is not None}
    link = download_url(plugin, build)
    return manifest | {
        "RepoUrl": f"https://github.com/{plugin['fork']}",
        "DownloadLinkInstall": link,
        "DownloadLinkUpdate": link,
        "DownloadLinkTesting": link,
        "LastUpdate": int(time.mktime(time.strptime(build["builtAt"], "%Y-%m-%d"))),
    }


def external_entries() -> list[dict]:
    if not EXTERNAL.is_file():
        return []
    entries = []
    for item in json.loads(EXTERNAL.read_text(encoding="utf-8")):
        request = urllib.request.Request(item["repo"], headers={"User-Agent": "dalamud-registry-check"})
        with urllib.request.urlopen(request, timeout=30) as response:
            listing = json.loads(response.read().decode("utf-8-sig"))
        match = [e for e in listing if e.get("InternalName") == item["internalName"] and e.get("DalamudApiLevel") == API_LEVEL]
        if len(match) != 1:
            raise SystemExit(f"{item['repo']}: expected one API {API_LEVEL} {item['internalName']}, found {len(match)}")
        entries.append(match[0])
    return entries


def reachable(url: str) -> bool:
    request = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "dalamud-registry-check"})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.status == 200
    except OSError:
        return False


def main() -> int:
    plugins = json.loads((ROOT / "plugins.json").read_text(encoding="utf-8"))
    builds = json.loads(BUILDS.read_text(encoding="utf-8"))
    ready = [(p, builds[p["folder"]]) for p in plugins if builds.get(p["folder"], {}).get("ok")]
    skipped = [p["folder"] for p in plugins if not builds.get(p["folder"], {}).get("ok")]
    unknown = ONLY - {p["folder"] for p, _ in ready}
    if unknown:
        raise SystemExit(f"No OK build for: {sorted(unknown)}")
    if not REGISTRY_ONLY:
        for plugin, build in ready:
            if not ONLY or plugin["folder"] in ONLY:
                release(plugin, build)
    if DRY_RUN:
        return 0
    existing = {}
    if ONLY and REGISTRY.exists():
        existing = {e["InternalName"]: e for e in json.loads(REGISTRY.read_text(encoding="utf-8"))}
    built = []
    for plugin in plugins:
        build = builds.get(plugin["folder"], {})
        if build.get("ok") and (not ONLY or plugin["folder"] in ONLY):
            built.append(entry(plugin, build))
        elif ONLY and plugin["internalName"] in existing:
            built.append(existing[plugin["internalName"]])
    external = external_entries()
    clashes = {e["InternalName"] for e in built} & {e["InternalName"] for e in external}
    if clashes:
        raise SystemExit(f"Listed both as built and external: {sorted(clashes)}")
    entries = sorted(built + external, key=lambda e: e.get("Name", e["InternalName"]).casefold())
    REGISTRY.write_text(json.dumps(entries, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    broken = [e["InternalName"] for e in entries if not reachable(e["DownloadLinkInstall"])]
    print(f"repo.json: {len(entries)} plugins ({len(external)} external); unreachable downloads: {broken or 'none'}; not built: {skipped or 'none'}")
    return 1 if broken else 0


if __name__ == "__main__":
    raise SystemExit(main())
