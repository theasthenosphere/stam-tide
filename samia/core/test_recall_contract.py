"""Offline regression tests for bounded and literal recall."""
import json
import pytest
from .exact_lookup import exact_node
from .mcp_server import search
from . import relevance


@pytest.fixture
def nodes(tmp_path):
    d = tmp_path / "nodes"
    d.mkdir()
    (d / "one.md").write_text("CAP537 PR13 R41 CAP528B MK-090 " + "0a1e827" + "a"*33)
    (d / "two.md").write_text("CAP5371 PR130 R410 CAP528B-1 MK-090")
    return d


@pytest.mark.parametrize("token", ["CAP537", "PR #13", "PR 13", "PR13", "R41", "CAP528B", "0a1e827", "one.md"])
def test_literal(nodes, token):
    assert exact_node(nodes, token) == "one.md"


@pytest.mark.parametrize("token", ["MK-090", "PR1", "41", "one.md/..", "CAP528", "a"*33])
def test_skip(nodes, token):
    assert exact_node(nodes, token) is None


def test_retired(nodes):
    index = nodes.parent / "vector_index"
    index.mkdir()
    (index / "manifest.json").write_text(json.dumps({"entries": {"one.md": {"tombstoned": True}}}))
    assert exact_node(nodes, "CAP537") is None


def test_budget_and_filter(nodes, monkeypatch):
    edges = [{"node": "two.md", "score": .7, "via": "coactivation"}]
    monkeypatch.setattr(search, "_coactivation_neighbors", lambda *a: edges)
    def lookup(**kw):
        return [h["node"] for h in search.memory_search(
            nodes.parent, "CAP537", top_k=1, record_coactivation=False,
            promote=False, repair_integrity=False, **kw)]
    assert lookup() == ["one.md", "two.md"]
    assert lookup(association_k=0) == ["one.md"]
    assert lookup(max_results=1) == ["one.md"]
    assert lookup(max_results=0) == []
    monkeypatch.setattr(relevance, "filter_candidates", lambda *a: [])
    assert lookup(min_relevance=.9) == ["one.md"]
    for key in ("association_k", "max_results"):
        with pytest.raises(ValueError):
            lookup(**{key: -1})


def test_coverage(nodes):
    from samia.recall_health import inspect_store
    from . import vector
    index = nodes.parent / "vector_index"
    index.mkdir()
    _, text = vector._load_node_text(nodes / "one.md")
    data = {"entries": {"one.md": {"sha256": vector._sha256(text)},
                        "two.md": {"tombstoned": True}}}
    (index / "manifest.json").write_text(json.dumps(data))
    report = inspect_store(nodes.parent, ["CAP537", "PR130"])
    assert report["retired"] == 1
    assert report["markers"]["CAP537"]["indexed_current"] == 1
    assert report["markers"]["PR130"]["present"] == 0
    (nodes / "one.md").write_text("CAP537 changed")
    report = inspect_store(nodes.parent, ["CAP537"])
    assert report["stale"] == 1
    assert report["markers"]["CAP537"] == {"present": 1, "indexed_current": 0}
