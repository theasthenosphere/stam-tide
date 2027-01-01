"""Read-only node and index coverage for explicitly supplied project markers."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re

from .core import vector


def inspect_store(root: Path, markers: list[str]) -> dict:
    nodes = root / "nodes"
    if not nodes.is_dir():
        raise ValueError("Expected a STAM/TIDE root containing nodes/")
    patterns = {}
    for m in markers:
        if not m.strip():
            continue
        compact = re.fullmatch(r"(CAP|PR|R)[ \t]*#?(\d+[A-Z]?)", m.strip(), re.I)
        expr = compact[1] + r"[ \t]*#?" + compact[2] if compact else re.escape(m)
        patterns[m] = re.compile(r"(?<!\w)" + expr + r"(?!\w)", re.I)
    entries = vector._load_manifest(root).get("entries", {})
    live = {k: v for k, v in entries.items() if not v.get("tombstoned")}
    counts = {m: {"present": 0, "indexed_current": 0} for m in patterns}
    seen = set()
    stale = unreadable = retired = 0
    newest = None
    for path in nodes.glob("*.md"):
        if path.is_symlink() or not path.is_file():
            continue
        if entries.get(path.name, {}).get("tombstoned"):
            retired += 1
            continue
        try:
            _, text = vector._load_node_text(path)
            raw = path.read_text(encoding="utf-8")
            if not raw.strip():
                unreadable += 1
                continue
        except (OSError, UnicodeError):
            unreadable += 1
            continue
        seen.add(path.name)
        current = live.get(path.name, {}).get("sha256") == vector._sha256(text)
        stale += int(path.name in live and not current)
        header = raw.partition("\n---")[0] if raw.startswith("---\n") else ""
        stamp = re.search(r"(?m)^written_at: *(\d+(?:\.\d+)?) *$", header)
        if stamp:
            try:
                date = datetime.fromtimestamp(float(stamp[1]), timezone.utc)
                newest = max(date, newest or date)
            except (ValueError, OverflowError, OSError):
                pass
        for key, pattern in patterns.items():
            if pattern.search(text):
                counts[key]["present"] += 1
                counts[key]["indexed_current"] += int(current)
    return dict(nodes=len(seen), retired=retired, unreadable=unreadable,
                unindexed=len(seen-live.keys()), missing_or_unreadable=len(live.keys()-seen),
                stale=stale, latest_written_at=newest.isoformat() if newest else None,
                markers=counts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("markers", nargs="+")
    args = parser.parse_args()
    result = inspect_store(args.root, args.markers)
    print(json.dumps(result, indent=2))
    if any(not x["indexed_current"] for x in result["markers"].values()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
