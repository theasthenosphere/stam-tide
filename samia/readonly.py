"""Local literal search for a trusted operator, with no learning or repair."""
import json
import os
from pathlib import Path
from .core import vector


def search(root: Path, query: str, limit: int = 8) -> list[dict]:
    """Search only current, indexed files. Fail closed on manifest changes."""
    term = query.strip().casefold()
    if not term or not 1 <= limit <= 50:
        raise ValueError("Supply a nonempty query and a limit between 1 and 50")
    manifest = vector._manifest_path(root)
    nodes = root / "nodes"
    if nodes.is_symlink() or manifest.parent.is_symlink() or manifest.is_symlink():
        raise ValueError("Expected local store directories")
    before = manifest.read_bytes()
    entries = json.loads(before)["entries"]
    hits = []
    for path in sorted(nodes.glob("*.md")):
        entry = entries.get(path.name)
        if not entry or entry.get("tombstoned") or path.is_symlink() or not path.is_file():
            continue
        try:
            if not path.stat().st_size:
                continue
            title, text = vector._load_node_text(path)
        except (OSError, UnicodeError):
            continue
        if vector._sha256(text) != entry.get("sha256"):
            continue
        count = text.casefold().count(term)
        if count:
            hits.append(dict(node=path.name, title=title, matches=count))
    if manifest.read_bytes() != before:
        raise RuntimeError("Store changed during search. Retry.")
    return sorted(hits, key=lambda hit: -hit["matches"])[:limit]


def main():
    from mcp.server.fastmcp import FastMCP
    root = Path(os.environ["ASTHENOS_MEMORY_DIR"]).expanduser().resolve(strict=True)
    server = FastMCP("stam-readonly")

    @server.tool()
    def search_current(query: str, limit: int = 8) -> list[dict]:
        """Literal search of current indexed memory titles and bodies. Returns metadata."""
        return search(root, query, limit)

    server.run()


if __name__ == "__main__":
    main()
