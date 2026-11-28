#!/usr/bin/env python
"""Build every plugin in plugins.json against DALAMUD_HOME and verify its packaged manifest.

Usage: python scripts/build_plugins.py [folder ...]

Each plugin's packaging project is restored and built in Release, both with any `buildProperties` the
plugin lists in plugins.json. Restore is locked when the project has packages.lock.json, unless the
plugin sets `"lockedRestore": false`. The newest latest.zip (or <InternalName>-<version>.zip, staged as .local/packages/<folder>/latest.zip) under the project folder must come from this run and carry
DalamudApiLevel 13. Results land in .local/builds.json (machine-local), keyed by folder, for the
release and registry scripts.

A plugin with `twPatch` N in plugins.json is published as the upstream version with its last component
multiplied by 100 plus N (upstream 4.0.4.8, patch 1: 4.0.4.801). Only the manifest inside the package
carries that version: Dalamud compares and installs by manifest AssemblyVersion and never reads the
plugin DLL's version, so the DLL and the plugin's own code keep the upstream version. The stamped package
is staged as .local/packages/<folder>/latest.zip. Raise `twPatch` to republish the same upstream version.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / ".local" / "builds.json"
API_LEVEL = 13


def run(cmd: list[str], cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")


def errors_of(output: str) -> list[str]:
    return sorted({line.strip() for line in output.splitlines() if ": error " in line})[:10]


def patched_version(upstream: str, patch: int) -> str:
    if not 1 <= patch <= 99:
        raise SystemExit(f"twPatch {patch} is outside 1-99")
    parts = [int(x) for x in upstream.split(".")]
    parts += [0] * (4 - len(parts))
    parts[3] = parts[3] * 100 + patch
    return ".".join(map(str, parts))


def stamp(package: Path, staged: Path, entry_name: str, manifest: dict) -> None:
    staged.parent.mkdir(parents=True, exist_ok=True)
    temp = staged.with_suffix(".tmp")
    with zipfile.ZipFile(package) as source, zipfile.ZipFile(temp, "w", zipfile.ZIP_DEFLATED) as target:
        for info in source.infolist():
            data = source.read(info)
            if info.filename == entry_name:
                data = (json.dumps(manifest, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
            target.writestr(info, data, zipfile.ZIP_DEFLATED)
    temp.replace(staged)


def build(plugin: dict, lib_path: str) -> dict:
    repo = ROOT / plugin["folder"]
    project = repo / plugin["project"]
    result = {"commit": run(["git", "rev-parse", "HEAD"], repo).stdout.strip(), "ok": False}
    started = time.time()
    prop = f"-p:DalamudLibPath={lib_path}"

    extra = [f"-p:{p}" for p in plugin.get("buildProperties", [])]
    restore = ["dotnet", "restore", str(project), prop, "-p:Configuration=Release", *extra, "--nologo"]
    if plugin.get("lockedRestore", True) and (project.parent / "packages.lock.json").is_file():
        restore.insert(3, "--locked-mode")
    step = run(restore, repo)
    if step.returncode != 0:
        return result | {"failed": "restore", "errors": errors_of(step.stdout + step.stderr)}
    step = run(["dotnet", "build", str(project), "-c", "Release", "--no-restore", prop, *extra, "--nologo"], repo)
    if step.returncode != 0:
        return result | {"failed": "build", "errors": errors_of(step.stdout)}

    name = plugin["internalName"].casefold()
    packages = [p for p in project.parent.rglob("*.zip")
                if p.parent.name.casefold() == name and (p.name == "latest.zip" or p.name.casefold().startswith(f"{name}-"))
                and "obj" not in p.relative_to(project.parent).parts]
    fresh = [p for p in packages if p.stat().st_mtime >= started]
    if not fresh:
        return result | {"failed": "package", "errors": [f"no latest.zip or {plugin['internalName']}-<version>.zip under {project.parent.name} from this build"]}
    package = max(fresh, key=lambda p: p.stat().st_mtime)
    staged = ROOT / ".local" / "packages" / plugin["folder"] / "latest.zip"
    with zipfile.ZipFile(package) as archive:
        name = next(n for n in archive.namelist() if n.casefold() == f"{plugin['internalName']}.json".casefold())
        manifest = json.loads(archive.read(name).decode("utf-8-sig"))
    upstream_version = manifest.get("AssemblyVersion")
    if plugin.get("twPatch") is not None:
        version = patched_version(upstream_version, plugin["twPatch"])
        for key in ("AssemblyVersion", "TestingAssemblyVersion"):
            if manifest.get(key) == upstream_version:
                manifest[key] = version
        stamp(package, staged, name, manifest)
        package = staged
    elif package.name != "latest.zip":
        staged.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(package, staged)
        package = staged
    result |= {
        "upstreamVersion": upstream_version,
        "package": package.relative_to(ROOT).as_posix(),
        "releaseDir": package.parent.parent.relative_to(ROOT).as_posix(),
        "sha256": hashlib.sha256(package.read_bytes()).hexdigest(),
        "assemblyVersion": manifest.get("AssemblyVersion"),
        "dalamudApiLevel": manifest.get("DalamudApiLevel"),
        "builtAt": time.strftime("%Y-%m-%d", time.localtime(package.stat().st_mtime)),
        "manifest": manifest,
    }
    if manifest.get("DalamudApiLevel") != API_LEVEL:
        return result | {"failed": "api-level"}
    return result | {"ok": True}


def main() -> int:
    home = os.environ.get("DALAMUD_HOME")
    if not home:
        raise SystemExit("DALAMUD_HOME is not set.")
    lib_path = home.rstrip("\\/") + os.sep
    plugins = json.loads((ROOT / "plugins.json").read_text(encoding="utf-8"))
    wanted = set(sys.argv[1:])
    if wanted - {p["folder"] for p in plugins}:
        raise SystemExit(f"Unknown folder(s): {sorted(wanted - {p['folder'] for p in plugins})}")

    results = json.loads(RESULTS.read_text(encoding="utf-8")) if RESULTS.is_file() else {}
    for plugin in plugins:
        if wanted and plugin["folder"] not in wanted:
            continue
        outcome = build(plugin, lib_path)
        results[plugin["folder"]] = outcome
        RESULTS.parent.mkdir(exist_ok=True)
        RESULTS.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
        if outcome["ok"]:
            print(f"OK    {plugin['folder']:24} {outcome['assemblyVersion']:12} API{outcome['dalamudApiLevel']} {outcome['package']}")
        else:
            print(f"FAIL  {plugin['folder']:24} {outcome['failed']}: {'; '.join(outcome.get('errors', []))[:300]}")
    return 0 if all(results[p["folder"]]["ok"] for p in plugins if not wanted or p["folder"] in wanted) else 1


if __name__ == "__main__":
    raise SystemExit(main())
