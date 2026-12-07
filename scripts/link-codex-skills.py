#!/usr/bin/env python3
"""Make the skills of this marketplace available to Codex.

Codex loads skills from $CODEX_HOME/skills (default ~/.codex/skills), one folder
per skill, in the same SKILL.md format that Claude Code uses. This script links
each skill folder of each plugin in .claude-plugin/marketplace.json into that
directory, so an edit in this repo reaches Codex at once.

- A plugin with "defaultEnabled": false is skipped. Name it with --plugin to
  include it.
- A folder or link in the target directory that this script did not make is
  never changed. The script reports it and goes on.
- A link that this script made earlier, and whose skill no longer exists in the
  repo, is removed.
- With --copy, the script copies each skill instead of linking it. Use it only
  if Codex does not follow symlinks. Run the script again after each edit.

Usage:
  python3 scripts/link-codex-skills.py [--dry-run] [--copy] [--plugin NAME ...]
"""

import argparse
import json
import os
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
MARKER = ".from-claude-skills"  # put in each copied folder, so --copy can manage it


def skills_to_install(only_plugins):
    manifest = json.loads((REPO / ".claude-plugin" / "marketplace.json").read_text())
    found = {}
    for plugin in manifest["plugins"]:
        name = plugin["name"]
        if only_plugins:
            if name not in only_plugins:
                continue
        elif plugin.get("defaultEnabled") is False:
            continue
        skills_dir = (REPO / plugin["source"]).resolve() / "skills"
        if not skills_dir.is_dir():
            continue
        for skill in sorted(skills_dir.iterdir()):
            if not (skill / "SKILL.md").is_file():
                continue
            if skill.name in found:
                sys.exit(f"Two plugins have a skill named {skill.name}: "
                         f"{found[skill.name]} and {skill}. Rename one.")
            found[skill.name] = skill
    return found


def made_by_us(path):
    """True if this script made the entry at path, as a link or as a copy."""
    if path.is_symlink():
        target = Path(os.readlink(path))
        if not target.is_absolute():
            target = (path.parent / target).resolve()
        return str(target).startswith(str(REPO) + os.sep)
    return path.is_dir() and (path / MARKER).is_file()


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dry-run", action="store_true", help="print the changes, make none")
    parser.add_argument("--copy", action="store_true", help="copy the skills instead of linking them")
    parser.add_argument("--plugin", action="append", default=[],
                        help="install only this plugin (repeat it for more)")
    args = parser.parse_args()

    codex_home = Path(os.environ.get("CODEX_HOME", Path.home() / ".codex")).expanduser()
    target_dir = codex_home / "skills"
    skills = skills_to_install(set(args.plugin))
    if args.plugin:
        unknown = set(args.plugin) - {p.parent.parent.name for p in skills.values()}
        if unknown:
            sys.exit(f"No skills found in plugin(s): {', '.join(sorted(unknown))}")

    def act(message, fn):
        print(("would " if args.dry_run else "") + message)
        if not args.dry_run:
            fn()

    if not args.dry_run:
        target_dir.mkdir(parents=True, exist_ok=True)

    for name, source in skills.items():
        dest = target_dir / name
        if dest.exists() or dest.is_symlink():
            if not made_by_us(dest):
                print(f"skip    {name}: {dest} exists and this script did not make it")
                continue
            if not args.copy and dest.is_symlink() and dest.resolve() == source:
                print(f"ok      {name}")
                continue
            act(f"replace {name}", lambda d=dest: d.unlink() if d.is_symlink() else shutil.rmtree(d))
        if args.copy:
            def copy(s=source, d=dest):
                shutil.copytree(s, d, symlinks=True)
                (d / MARKER).write_text(f"{s}\n")
            act(f"copy    {name} <- {source.relative_to(REPO)}", copy)
        else:
            act(f"link    {name} -> {source.relative_to(REPO)}", lambda s=source, d=dest: d.symlink_to(s))

    # Remove what this script made earlier for a skill that is gone from the repo.
    if target_dir.is_dir():
        for entry in sorted(target_dir.iterdir()):
            if entry.name.startswith(".") or entry.name in skills or not made_by_us(entry):
                continue
            source = (Path(os.readlink(entry)) if entry.is_symlink()
                      else Path((entry / MARKER).read_text().strip()))
            if (source / "SKILL.md").is_file():
                continue  # still in the repo, only left out of this run by --plugin
            act(f"remove  {entry.name}: no longer in the repo",
                lambda e=entry: e.unlink() if e.is_symlink() else shutil.rmtree(e))


if __name__ == "__main__":
    main()
