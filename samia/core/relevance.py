"""Optional query-to-memory cosine filtering before coactivation."""

from pathlib import Path
import os
import numpy as np


def minimum_cosine(value: float | None) -> float | None:
    """Resolve the optional caller or environment threshold."""
    if value is None:
        raw = os.environ.get("ASTHENOS_RECALL_MIN_COSINE", "").strip()
        if not raw:
            return None
        value = float(raw)
    value = float(value)
    if not -1.0 <= value <= 1.0:
        raise ValueError("min_relevance must be between -1 and 1")
    return value


def filter_candidates(nodes_dir: Path, query: str, hits: list[dict],
                      minimum: float) -> list[dict]:
    """Score readable node content in the active embedding space.

    Tier scores can include recency or graph weights, so they cannot be used
    interchangeably with cosine. Missing backing nodes are excluded.
    """
    from . import vector

    candidates, texts, seen = [], [], set()
    for hit in hits:
        name = hit.get("node")
        if not isinstance(name, str) or Path(name).name != name or name in seen:
            continue
        path = nodes_dir / name
        if not path.suffix:
            path = path.with_suffix(".md")
        if path.is_symlink():
            continue
        try:
            _, content = vector._load_node_text(path)
        except (OSError, UnicodeError):
            continue
        seen.add(name)
        candidates.append(hit)
        texts.append(content)
    if not candidates:
        return []
    query_embedding = vector._embed_batch([query])[0]
    scores = np.concatenate([
        vector._embed_batch(texts[i:i + 16]) @ query_embedding
        for i in range(0, len(texts), 16)
    ])
    accepted = [{**hit, "relevance_cosine": float(score)}
                for hit, score in zip(candidates, scores) if float(score) >= minimum]
    return sorted(accepted, key=lambda h: -h["relevance_cosine"])
