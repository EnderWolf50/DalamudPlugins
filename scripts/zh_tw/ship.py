#!/usr/bin/env python
"""Raise twPatch, build and deploy localized plugins as dev plugins.

Usage: python scripts/zh_tw/ship.py <folder> [<folder> ...] [--no-bump]

Each plugin must be committed and pushed first. Publishing stays a separate step
(scripts/publish.py), after the in-game check.

A plugin whose plugins.json entry has "devConfiguration" (Penumbra: "Debug") is also built in that
configuration and deployed from it: a Release Penumbra refuses to load outside installedPlugins.
The Release package from build_plugins.py stays what publishing uses.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

HOME = Path(__file__).resolve().parents[2]
DEPLOY = HOME / ".claude" / "skills" / "dalamud-plugin-build" / "scripts" / "deploy_release.py"


def bump(text: str, folder: str) -> tuple[str, int]:
    start = text.index(f'"folder": "{folder}"')
    match = re.compile(r'"twPatch":\s*(\d+)').search(text, start)
    patch = int(match.group(1)) + 1
    return text[: match.start(1)] + str(patch) + text[match.end(1):], patch


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folders", nargs="+")
    parser.add_argument("--no-bump", action="store_true", help="keep twPatch, for a rebuild of the same release")
    args = parser.parse_args()

    plugins = {p["folder"]: p for p in json.loads((HOME / "plugins.json").read_text(encoding="utf-8"))}
    for folder in args.folders:
        repo = HOME / folder
        if subprocess.run(["git", "-C", str(repo), "status", "--porcelain"], capture_output=True, text=True).stdout.strip():
            sys.exit(f"{folder}: uncommitted changes")
        if subprocess.run(["git", "-C", str(repo), "log", "--oneline", "HEAD", "--not", "--remotes"],
                          capture_output=True, text=True).stdout.strip():
            sys.exit(f"{folder}: unpushed commits")

    if not args.no_bump:
        path = HOME / "plugins.json"
        text = path.read_text(encoding="utf-8")
        for folder in args.folders:
            text, patch = bump(text, folder)
            print(f"{folder}: twPatch {patch}")
        path.write_text(text, encoding="utf-8", newline="")

    subprocess.run([sys.executable, str(HOME / "scripts" / "build_plugins.py"), *args.folders], cwd=HOME, check=True)

    for folder in args.folders:
        plugin = plugins[folder]
        project = HOME / folder / plugin["project"]
        # A relative OutputPath (Gearsetter's dist/) is where Release lands; an absolute one is an
        # upstream author's machine (SimpleTweaks' \\steamdeck share) behind a condition that is off here.
        outputs = [path.strip() for path in re.findall(r"<OutputPath>([^<$]+)</OutputPath>", project.read_text(encoding="utf-8-sig"))]
        relative = [path for path in outputs if not re.match(r"^(?:[\\/]|[A-Za-z]:)", path)]
        release = project.parent / (relative[0] if relative else "bin/Release")
        configuration = plugin.get("devConfiguration")
        if configuration:
            dalamud = os.environ["DALAMUD_HOME"].rstrip("\\/") + os.sep
            subprocess.run(["dotnet", "build", str(project), "-c", configuration, f"-p:DalamudLibPath={dalamud}", "--nologo"],
                           cwd=HOME / folder, check=True)
            release = project.parent / "bin" / configuration
        subprocess.run([sys.executable, str(DEPLOY), "--release-dir", str(release),
                        "--plugin-name", plugin["deployFolder"], "--destination-root", deploy_root()],
                       cwd=HOME, check=True)
    return 0


def deploy_root() -> str:
    return json.loads((HOME / ".local" / "dalamud.json").read_text(encoding="utf-8"))["deployRoot"]


if __name__ == "__main__":
    sys.exit(main())
