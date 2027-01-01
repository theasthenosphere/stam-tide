"""Equal-input local adapters. Each store lives for one conversation."""

import contextlib
import io
import sqlite3

from samia.core import vector
from samia.core.mcp_server.search import memory_search


def lexical(root, docs):
    db = sqlite3.connect(":memory:")
    db.execute("CREATE VIRTUAL TABLE docs USING fts5(body)")
    db.executemany("INSERT INTO docs(body) VALUES(?)", ((text,) for text in docs))

    def search(query):
        import re

        terms = dict.fromkeys(re.findall(r"\w+", query.lower()))
        match = " OR ".join(f'"{word}"' for word in terms)
        if not match:
            return []
        return [
            n - 1
            for (n,) in db.execute(
                "SELECT rowid FROM docs WHERE docs MATCH ? ORDER BY rank,rowid LIMIT 10",
                (match,),
            )
        ]

    return search


def stam(root, docs, raw=False):
    nodes = root / "nodes"
    nodes.mkdir()
    indices = {}
    for i, text in enumerate(docs):
        name = f"row_{i:06d}.md"
        indices[name] = i
        (nodes / name).write_text(
            "---\nname: \ndescription: \n---\n" + text, encoding="utf-8"
        )
    with contextlib.redirect_stdout(io.StringIO()):
        vector.build(root)

    def search(query):
        if raw:
            hits = vector.query(root, query, top_k=10)
        else:
            hits = memory_search(
                root,
                query,
                top_k=10,
                record_coactivation=False,
                include_coactivation_neighbors=False,
                include_ring=False,
                include_engram=False,
                promote=False,
                repair_integrity=False,
            )
        return [indices[x["node"]] for x in hits]

    return search


def encoder():
    from langchain_core.embeddings import Embeddings

    class Local(Embeddings):
        def embed_documents(self, texts):
            return [
                v
                for i in range(0, len(texts), 16)
                for v in vector._embed_batch(texts[i : i + 16]).tolist()
            ]

        def embed_query(self, text):
            return vector._embed_batch([text])[0].tolist()

    return Local()


def langchain(root, docs):
    from langchain_community.vectorstores import SKLearnVectorStore

    db = SKLearnVectorStore.from_texts(
        docs, encoder(), metadatas=[{"row": i} for i in range(len(docs))]
    )
    return lambda query: [
        item.metadata["row"] for item in db.similarity_search(query, k=10)
    ]


def open_mem0(root):
    from importlib.metadata import version

    version("en-core-web-sm")
    from langchain_community.chat_models.fake import FakeListChatModel
    from mem0 import Memory

    db = Memory.from_config(
        {
            "llm": {
                "provider": "langchain",
                "config": {"model": FakeListChatModel(responses=[])},
            },
            "embedder": {
                "provider": "langchain",
                "config": {"model": encoder(), "embedding_dims": 384},
            },
            "history_db_path": str(root / "history.db"),
            "vector_store": {
                "provider": "qdrant",
                "config": {
                    "path": str(root / "vectors"),
                    "collection_name": "benchmark",
                    "embedding_model_dims": 384,
                },
            },
        }
    )
    return db


def mem0(root, docs):
    db = open_mem0(root)
    mapping = {}
    for i, text in enumerate(docs):
        [item] = db.add(text, user_id="benchmark", infer=False)["results"]
        mapping[item["id"]] = i
    if len(mapping) != len(docs):
        raise ValueError("Mem0 ingestion count mismatch")

    def search(query):
        hits = db.search(
            query, filters={"user_id": "benchmark"}, top_k=10, threshold=0.0
        )["results"]
        return [mapping[h["id"]] for h in hits]

    return search


def fuse(*rankings):
    """Equal reciprocal rank fusion. Resolve ties by input document order."""
    totals = {}
    for ranking in rankings:
        for position, row in enumerate(ranking, 1):
            totals[row] = totals.get(row, 0) + 1 / (60 + position)
    return sorted(totals, key=lambda row: (-totals[row], row))[:10]


def hybrid(root, docs):
    dense = stam(root, docs)
    sparse = lexical(root, docs)
    return lambda query: fuse(dense(query), sparse(query))


SYSTEMS = {
    "hybrid": hybrid,
    "sqlite": lexical,
    "vector": lambda root, docs: stam(root, docs, True),
    "stam": stam,
    "langchain": langchain,
    "mem0": mem0,
}
