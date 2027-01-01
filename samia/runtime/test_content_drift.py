import numpy as np
import pytest
from samia.core import vector
from samia.runtime.rem_subscribers.due import _vector_index_drift as due
from samia.core.integrity.erosion import _erode_body
from samia.recall_health import inspect_store


@pytest.fixture
def store(tmp_path, monkeypatch):
    nodes = tmp_path / 'nodes'
    nodes.mkdir()
    calls = []
    def embed(texts):
        calls.extend(texts)
        return np.ones((len(texts), 3))
    monkeypatch.setattr(vector, '_embed_batch', embed)
    for name in ('a', 'b'):
        (nodes / (name + '.md')).write_text('---\nname: ' + name + '\n---\noriginal')
    vector.build(tmp_path)
    calls.clear()
    return tmp_path, nodes / 'a.md', calls


def test_decay_and_repair(store):
    root, node, calls = store
    original = node.read_text()
    for body in (_erode_body('original', 2, 1)[0], 'original'):
        node.write_text(original.replace('original', body))
        assert inspect_store(root, [])['stale'] == 1
        assert due(root)
        vector.build(root)
        assert len(calls) == 1
        calls.clear()
        assert not due(root)


def test_metadata_then_rename(store):
    root, node, _ = store
    node.write_text(node.read_text().replace('name:', 'tier: active\nname:'))
    assert not due(root)
    node.rename(node.with_name('c.md'))
    assert due(root)


def test_interrupted_commit(store, monkeypatch):
    root, node, calls = store
    original = vector._embed_batch
    monkeypatch.setattr(vector, '_embed_batch', lambda texts: np.zeros((len(texts), 3)))
    with monkeypatch.context() as patch:
        def fail(*args):
            raise OSError('interrupted')
        patch.setattr(vector, '_save_manifest', fail)
        with pytest.raises(OSError):
            vector.build(root, rebuild=True)
    assert due(root)
    monkeypatch.setattr(vector, '_embed_batch', original)
    with pytest.raises(ValueError, match='generation mismatch'):
        vector.query(root, 'question')
    vector.build(root)
    assert not due(root)


def test_retirement_during_build(store, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event
    root, node, calls = store
    started, resume = Event(), Event()
    def embed(texts):
        started.set()
        assert resume.wait(5)
        return np.ones((len(texts), 3))
    monkeypatch.setattr(vector, '_embed_batch', embed)
    node.write_text('changed')
    with ThreadPoolExecutor(2) as pool:
        building = pool.submit(vector.build, root)
        assert started.wait(5)
        retiring = pool.submit(vector.tombstone_node, root, 'a')
        resume.set()
        building.result()
        retiring.result()
    assert vector._load_manifest(root)['entries']['a.md']['tombstoned']


def test_readonly_search(store):
    from samia.readonly import search
    root, node, _ = store
    vector.tombstone_node(root, 'b')
    def snapshot():
        return {p: (p.stat().st_mtime_ns, p.read_bytes())
                for p in root.rglob('*') if p.is_file()}
    before = snapshot()
    assert [h['node'] for h in search(root, 'original')] == ['a.md']
    assert snapshot() == before
    node.write_text('original amended')
    assert not search(root, 'original')
    vector._manifest_path(root).write_text('{')
    with pytest.raises(ValueError):
        search(root, 'original')


def test_blank_and_last_deletion(store):
    root, node, _ = store
    node.write_text('')
    vector.build(root)
    assert not due(root)
    assert [r['node'] for r in vector.query(root, 'x')] == ['b.md']
    assert inspect_store(root, [])['unreadable'] == 1
    node.unlink()
    node.with_name('b.md').unlink()
    assert due(root)
    vector.build(root)
    assert not due(root)
    assert vector.query(root, 'x') == []


@pytest.mark.parametrize('mode', ['recall_repair', 'partial_repair'])
def test_repair_preserves_newer_edit(store, mode):
    from samia.core.integrity import repair, anchors
    root, node, _ = store
    anchors.write_anchor(root, 'a', 'previous')
    before = node.read_bytes()
    result = getattr(repair, mode)(root, 'a')
    assert result['skipped'] == 'anchor-conflict'
    assert node.read_bytes() == before
    assert anchors.read_anchor(root, 'a') == 'previous'


def test_erosion_skips_divergent_anchor(store):
    from samia.core.integrity import erosion, anchors
    root, node, _ = store
    body = 'revised ' * 1000
    anchors.write_anchor(root, 'a', 'earlier ' * 1000)
    assert erosion.erode(root, 'a', {}, [], body, days_since_recall=100) == (body, 1.0, 0)
