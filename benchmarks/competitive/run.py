"""Offline evidence retrieval benchmark. Only checksummed public inputs."""

import argparse
import hashlib
import json
import os
import platform
import sqlite3
import tempfile
import time
from importlib.metadata import version
from pathlib import Path

MODEL = "sentence-transformers/all-MiniLM-L6-v2"
REV = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
A1 = "472709908c182064a2e450c7d5339a9d8e61673ee9d34a2c2234cd2444b756cf"
LOCOMO = "79fa87e90f04081343b8c8debecb80a9a6842b76a7aa537dc9fdf651ea698ff4"
SYSTEMS = ("mem0", "langchain", "stam", "vector", "sqlite", "hybrid")


def checked(path, digest):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError("Dataset checksum mismatch")
    return json.loads(raw)


def batches(path):
    items = checked(
        Path(__file__).resolve().parents[1] / "data/a1_retrieval/dataset.json", A1
    )["items"]
    ids = [x["id"] for x in items]
    yield (
        "a1",
        [x["text"] for x in items],
        [(i, 0, x["query"], {ids.index(x["gold"])}) for i, x in enumerate(items)],
    )
    if not path:
        return
    for n, conv in enumerate(checked(path, LOCOMO)):
        turns = [
            turn
            for session in conv["conversation"].values()
            if isinstance(session, list)
            for turn in session
        ]
        idx = {x["dia_id"]: i for i, x in enumerate(turns)}
        if len(idx) != len(turns):
            raise ValueError("duplicate dialogue id")
        docs = [x["speaker"] + ": " + x["text"] for x in turns]
        questions = []
        for i, q in enumerate(conv["qa"]):
            gold = set(q["evidence"])
            if q["category"] != 5 and gold and gold <= idx.keys():
                questions.append(
                    (i, q["category"], q["question"], {idx[g] for g in gold})
                )
        yield f"locomo-{n}", docs, questions


def score(hits, gold, n):
    if (
        not gold
        or len(hits) > 10
        or len(set(hits)) != len(hits)
        or any(not 0 <= i < n for i in hits)
    ):
        raise ValueError("Invalid result IDs or evidence")
    ranks = [i + 1 for i, x in enumerate(hits) if x in gold]
    return [int(bool(ranks) and ranks[0] <= k) for k in (1, 5, 10)] + [
        len(ranks) / len(gold),
        int(len(ranks) == len(gold)),
        1 / ranks[0] if ranks else 0,
    ]


def offline():
    os.environ.update(
        MEM0_TELEMETRY="False",
        HF_HUB_OFFLINE="1",
        TRANSFORMERS_OFFLINE="1",
        TOKENIZERS_PARALLELISM="false",
        OPENBLAS_NUM_THREADS="1",
        OMP_NUM_THREADS="2",
        MKL_NUM_THREADS="2",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--locomo", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--systems", choices=SYSTEMS, nargs="+", default=SYSTEMS)
    args = parser.parse_args()
    args.output.mkdir(exist_ok=True, parents=True)
    offline()
    import numpy as np

    from .backends import SYSTEMS as engines

    config = {
        "python": platform.python_version(),
        "sqlite": sqlite3.sqlite_version,
        "numpy": np.__version__,
        "a1": A1,
        "locomo": LOCOMO if args.locomo else None,
    }
    if set(args.systems) - {"sqlite"}:
        from huggingface_hub import snapshot_download

        os.environ["ASTHENOS_EMBED_MODEL"] = snapshot_download(
            MODEL, revision=REV, local_files_only=True
        )
        from samia.core import vector

        config.update(
            model=MODEL,
            revision=REV,
            torch=version("torch"),
            transformers=version("transformers"),
        )
        vector._embed_batch(["benchmark warmup"])
    for key in args.systems:
        packages = {
            "mem0": ["mem0ai", "qdrant-client", "spacy", "en-core-web-sm", "langchain"],
            "langchain": ["langchain-community", "scikit-learn"],
        }.get(key, [])
        with tempfile.TemporaryDirectory() as tmp:
            os.environ["MEM0_DIR"] = str(Path(tmp) / "settings")
            with (args.output / (key + ".jsonl")).open("x", encoding="utf8") as out:
                for label, docs, queries in batches(args.locomo):
                    root = Path(tmp) / label
                    root.mkdir()
                    start = time.perf_counter()
                    query = engines[key](root, docs)
                    build = time.perf_counter() - start
                    query("warm up search")
                    rows = []
                    for i, cat, text, gold in queries:
                        start = time.perf_counter()
                        hits = query(text)
                        elapsed = (time.perf_counter() - start) * 1000
                        metrics = score(hits, gold, len(docs))
                        rows.append([i, cat, metrics, round(elapsed, 4)])
                    result = {
                        "system": key,
                        "dataset": label,
                        "documents": len(docs),
                        "build_s": build,
                        "config": config | {x: version(x) for x in packages},
                        "rows": rows,
                    }
                    print(json.dumps(result, allow_nan=False), file=out, flush=True)
                    print(
                        key,
                        label,
                        len(docs),
                        len(rows),
                        round(build, 2),
                        np.mean([x[2] for x in rows], axis=0).round(3),
                        flush=True,
                    )
                    del query


if __name__ == "__main__":
    main()
