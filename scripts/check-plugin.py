#!/usr/bin/env python3
"""Check that the Claude Code plugin lists every skill in the repo, and nothing else.

    python3 scripts/check-plugin.py           # exit 1 if plugin.json and the skill dirs disagree

The plugin loads only the paths in `.claude-plugin/plugin.json` -> `skills`, so a skill
directory missing from that list is silently absent from the plugin.
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    manifest = json.load(open(os.path.join(ROOT, ".claude-plugin", "plugin.json"), encoding="utf-8"))
    listed = {os.path.normpath(p) for p in manifest.get("skills", [])}
    on_disk = {
        os.path.normpath(os.path.relpath(d, ROOT))
        for d in (os.path.join(ROOT, x) for x in os.listdir(ROOT))
        if os.path.isfile(os.path.join(d, "SKILL.md"))
    }
    bad = [f"not in plugin.json skills: ./{p}" for p in sorted(on_disk - listed)]
    bad += [f"listed in plugin.json but has no SKILL.md: ./{p}" for p in sorted(listed - on_disk)]
    print("\n".join(bad) if bad else f"plugin.json lists all {len(on_disk)} skills")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
