"""Exact node lookup for identifier-only queries, independent of embeddings."""

from pathlib import Path
import re


def _entries(nodes_dir: Path) -> dict:
    from . import vector
    return vector._load_manifest(nodes_dir.parent).get("entries", {})


def exact_node(nodes_dir: Path, query: str) -> str | None:
    """Return an existing node filename for a literal stem or .md filename.

    Only accept a single filename; never interpret queries as paths. Matching is
    case sensitive, as node filenames are the canonical identifiers.
    """
    name = query.strip()
    if not name or name in (".", "..") or any(c in name for c in ("/", "\\", "\0")):
        return None
    if not name.endswith(".md"):
        name += ".md"
    path = nodes_dir / name
    try:
        if path.is_file() and not path.is_symlink() and path.stat().st_size:
            # Respect the same recall tombstones as the vector index.
            if not _entries(nodes_dir).get(name, {}).get("tombstoned"):
                return name
    except OSError:
        pass
    # A record can also be identified by a literal reference in its body.
    # Restrict this scan to identifier-shaped queries and require a unique
    # match so ordinary sentences and ambiguous references use normal recall.
    token = query.strip()
    # Keep normal words and bare decimal numbers off the scan path.
    compact = re.fullmatch(r"(CAP|PR|R)[ \t]*#?([0-9]+[A-Z]?)", token)
    if compact:
        prefix, number = compact.groups()
        expr = prefix + r"[ \t]*#?" + number
    elif (re.fullmatch(r"[a-f0-9]{7,40}", token)
          and not token.isdigit() and not token.isalpha()):
        # Accept a literal abbreviation or its full SHA-1, not arbitrary suffixes.
        expr = token + rf"(?:[a-f0-9]{{{40 - len(token)}}})?"
    elif (re.fullmatch(r"[A-Za-z0-9_]+(?:-[A-Za-z0-9_]+)*", token)
          and any(c.isdigit() for c in token) and any(c in "-_" for c in token)):
        expr = re.escape(token)
    else:
        return None
    pattern = re.compile(r"(?<![\w-])" + expr + r"(?![\w-])")
    matches = []
    entries = _entries(nodes_dir)
    try:
        for p in sorted(nodes_dir.glob("*.md")):
            if p.is_symlink() or not p.is_file() or entries.get(p.name, {}).get("tombstoned"):
                continue
            try:
                content = p.read_text(encoding="utf-8")
                # A literal prefix check avoids running the expression on unrelated nodes.
                if (compact[1] if compact else token) not in content:
                    continue
                if pattern.search(content):
                    matches.append(p.name)
                    if len(matches) > 1:
                        return None
            except (OSError, UnicodeError):
                continue
    except OSError:
        return None
    return matches[0] if matches else None
