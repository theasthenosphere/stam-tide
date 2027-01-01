import json
import pytest
from . import session_offload as so
from .atomic_file import write_text


def test_cursor_and_private_fields(tmp_path):
    p = tmp_path / "transcript"
    first = b'{"type":"user"}\n'
    tool = {
        "type": "response_item",
        "payload": {"type": "function_call", "name": "check", "arguments": "PRIVATE"},
    }
    p.write_bytes(
        first
        + (json.dumps(tool) + "\n").encode()
        + b'{"type":"response_item","payload":{"type":"reasoning","text":"PRIVATE"}}\n'
    )
    aligned = so._read_transcript_lines(p, len(first))
    assert aligned == so._read_transcript_lines(p, 2)
    assert (
        len(aligned) == 1 and "PRIVATE" not in str(aligned) and "check" in str(aligned)
    )


def test_replace_failure_preserves_original(tmp_path, monkeypatch):
    p = tmp_path / "node"
    p.write_text("original")

    def fail(*args):
        raise OSError

    monkeypatch.setattr("os.replace", fail)
    with pytest.raises(OSError):
        write_text(p, "new")
    assert p.read_text() == "original" and list(tmp_path.iterdir()) == [p]


def test_offload_identity(tmp_path, monkeypatch):
    p = tmp_path / "log"
    p.write_text(
        '{"type":"response_item","payload":{"type":"function_call","name":"probe"}}\n'
    )
    monkeypatch.setattr(so, "MIN_BYTES_FOR_OFFLOAD", 1)
    monkeypatch.setattr(so, "BLOCK_BYTES", 1)
    assert so.offload(tmp_path, p, "../unsafe")["skipped"] == "invalid-session"
    names = [so.offload(tmp_path, p, "abcdefgh" + x)["wrote"] for x in "12"]
    assert all(names) and names[0] != names[1]
    assert not so.offload(tmp_path, p, "abcdefgh1")["wrote"]


@pytest.mark.parametrize("rebuild", [False, True])
def test_rebuild_keeps_retired_and_refreshes_changed_model(
    tmp_path, monkeypatch, rebuild
):
    from . import vector
    import numpy as np

    nodes = tmp_path / "nodes"
    nodes.mkdir()
    (nodes / "one.md").write_text("example")
    calls = []

    def embed(text):
        calls.extend(text)
        return np.ones((len(text), 2))

    monkeypatch.setattr(vector, "_embed_batch", embed)
    vector.build(tmp_path)
    vector.tombstone_node(tmp_path, "one.md")
    monkeypatch.setattr(vector, "active_model_id", lambda: "different")
    vector.build(tmp_path, rebuild=rebuild)
    assert len(calls) == 2
    assert vector._load_manifest(tmp_path)["entries"]["one.md"]["tombstoned"]


def test_health_alias_and_empty_file(tmp_path):
    from samia.recall_health import inspect_store
    from .exact_lookup import exact_node
    d = tmp_path / "nodes"
    d.mkdir()
    (d / "empty.md").touch()
    (d / "receipt.md").write_text("PR 13 and PR130")
    result = inspect_store(tmp_path, ["PR #13"])
    assert result["unreadable"] == 1
    assert result["markers"]["PR #13"]["present"] == 1
    assert exact_node(d, "empty") is None
