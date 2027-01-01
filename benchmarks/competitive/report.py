"""Validate complete, matched runs before producing a public summary."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from .run import A1, LOCOMO, MODEL, REV, SYSTEMS

COUNTS = [
    (100, 100),
    (419, 149),
    (369, 81),
    (663, 152),
    (629, 197),
    (680, 177),
    (675, 123),
    (689, 149),
    (681, 191),
    (509, 153),
    (568, 155),
]
METRICS = ["hit1", "hit5", "hit10", "recall10", "complete10", "mrr10"]


def load(path):
    if path.stem not in SYSTEMS:
        raise ValueError("Unknown system")
    batches = [json.loads(line) for line in path.read_text().splitlines()]
    if not batches:
        raise ValueError("Empty run")
    cfg = batches[0]["config"]
    if cfg["a1"] != A1 or cfg["locomo"] not in (LOCOMO, None):
        raise ValueError("Unknown data")
    if path.stem != "sqlite" and (cfg["model"], cfg["revision"]) != (MODEL, REV):
        raise ValueError("Unexpected encoder")
    expected = COUNTS if cfg["locomo"] else COUNTS[:1]
    if len(batches) != len(expected):
        raise ValueError("Incomplete run")
    for i, (b, (n, q)) in enumerate(zip(batches, expected)):
        tag = "a1" if not i else f"locomo-{i - 1}"
        if (
            b["dataset"] != tag
            or b["config"] != cfg
            or b["system"] != path.stem
            or b["documents"] != n
            or len(b["rows"]) != q
        ):
            raise ValueError("Mismatched run")
        if len({row[0] for row in b["rows"]}) != q:
            raise ValueError("Repeated question")
        for _, cat, s, ms in b["rows"]:
            if (
                cat not in ((1, 2, 3, 4) if i else (0,))
                or len(s) != 6
                or not all(0 <= x <= 1 for x in s)
                or not (0 <= ms < np.inf)
            ):
                raise ValueError("Invalid score")
    return batches


def summarize(rows):
    scores = np.array([row[2] for row in rows])
    latency = [row[3] for row in rows]
    return dict(
        n=len(rows),
        **dict(zip(METRICS, scores.mean(axis=0).round(6).tolist())),
        ms_p50_p95=np.percentile(latency, [50, 95]).round(3).tolist(),
    )


def report(paths):
    result = {}
    reference = None
    clusters = {}
    for path in paths:
        batches = load(path)
        identity = [
            (b["dataset"], [(i, c) for i, c, _, _ in b["rows"]]) for b in batches
        ]
        if reference is not None and reference != identity:
            raise ValueError("Unpaired questions")
        reference = identity
        outcomes = [(i, c, s) for b in batches for i, c, s, _ in b["rows"]]
        digest = hashlib.sha256(json.dumps(outcomes).encode()).hexdigest()
        rec = {
            "config": batches[0]["config"],
            "quality_sha256": digest,
            "a1": summarize(batches[0]["rows"]),
        }
        if len(batches) > 1:
            rows = [row for b in batches[1:] for row in b["rows"]]
            rec["locomo"] = summarize(rows)
            rec["build_s"] = round(sum(b["build_s"] for b in batches[1:]), 3)
            rec["categories"] = {
                str(c): summarize([r for r in rows if r[1] == c]) for c in range(1, 5)
            }
            clusters[path.stem] = [
                np.array([r[2][1] for r in b["rows"]]) for b in batches[1:]
            ]
        result[path.stem] = rec
    if "stam" in clusters:
        rng = np.random.default_rng(1337)
        sample = rng.integers(0, 10, (10000, 10))
        for key, values in clusters.items():
            diff = [x - y for x, y in zip(clusters["stam"], values)]
            draws = np.array([x.sum() for x in diff])[sample].sum(1) / np.array(
                [len(x) for x in diff]
            )[sample].sum(1)
            result[key]["stam_minus_system_hit5_ci95"] = (
                np.percentile(draws, [2.5, 97.5]).round(6).tolist()
            )
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    paths = sorted(args.directory.glob("*.jsonl"))
    if not paths:
        parser.error("No result files")
    print(json.dumps(report(paths), indent=2, allow_nan=False))
