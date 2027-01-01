import json

import pytest

from .report import report
from .run import A1, batches, checked, score


def test_multihop_and_empty():
    assert score([0, 1, 2], {1, 3}, 4) == [0, 1, 1, 0.5, 0, 0.5]
    assert score([], {1}, 4) == [0] * 6
    assert score([1, 2, 3], {1, 3}, 4) == [1, 1, 1, 1, 1, 1]


@pytest.mark.parametrize("hits", [[1, 1], [-1], [100], list(range(11))])
def test_invalid_results(hits):
    with pytest.raises(ValueError):
        score(hits, {1}, 100)


def test_private_input_rejected(tmp_path):
    path = tmp_path / "input.json"
    path.write_text("not the pinned corpus")
    with pytest.raises(ValueError, match="checksum"):
        checked(path, A1)


def test_sqlite_public_smoke(tmp_path):
    from .backends import lexical

    _, docs, queries = next(batches(None))
    search = lexical(tmp_path, docs)
    assert len(queries) == len(docs) == 100
    assert search("") == []
    assert sum(score(search(q), gold, len(docs))[1] for _, _, q, gold in queries) > 0


def test_report_alignment_and_timing_independence(tmp_path):
    path = tmp_path / "sqlite.jsonl"
    record = {
        "config": {"a1": A1, "locomo": None},
        "system": "sqlite",
        "dataset": "a1",
        "documents": 100,
        "rows": [[i, 0, [1] * 6, 2.0] for i in range(100)],
    }
    path.write_text(json.dumps(record))
    first = report([path])["sqlite"]
    record["rows"][0][-1] = 9.0
    path.write_text(json.dumps(record))
    assert first["quality_sha256"] == report([path])["sqlite"]["quality_sha256"]
    record["rows"].pop()
    path.write_text(json.dumps(record))
    with pytest.raises(ValueError):
        report([path])


def test_vector_and_stam_same_embedding_input(tmp_path, monkeypatch):
    import numpy as np

    from .backends import stam, vector

    inputs = []

    def embed(texts):
        inputs.extend(texts)
        return np.ones((len(texts), 2), dtype=np.float32)

    monkeypatch.setattr(vector, "_embed_batch", embed)
    docs = ["One original fact.", "Two original facts."]
    search = stam(tmp_path, docs)
    assert inputs == docs
    assert sorted(search("original facts?")) == [0, 1]


def test_rank_fusion():
    from .backends import fuse

    assert fuse([3, 2], [1, 2]) == [2, 1, 3]
    assert fuse([], []) == []


def test_reject_duplicate_run(tmp_path):
    from .report import load

    path = tmp_path / "sqlite.jsonl"
    record = {
        "config": {"a1": A1, "locomo": None},
        "system": "sqlite",
        "dataset": "a1",
        "documents": 100,
        "rows": [[0, 0, [1] * 6, 2.0] for _ in range(100)],
    }
    path.write_text(json.dumps(record))
    with pytest.raises(ValueError, match="Repeated"):
        load(path)


def test_fingerprint_changes():
    from .verify import verify

    ref = {"stam": {"config": {"a1": A1}, "quality_sha256": "abc"}}
    verify(ref, ref)
    with pytest.raises(ValueError, match="differ"):
        verify({"stam": {**ref["stam"], "quality_sha256": "def"}}, ref)
    with pytest.raises(ValueError, match="systems"):
        verify({}, ref)
