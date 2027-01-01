"""Known-ID replacement and retirement on isolated, disposable public fixtures."""

import contextlib
import io
import json
import os
import tempfile
from pathlib import Path

from .run import MODEL, REV, batches, offline


def exercise(system, root):
    from .backends import open_mem0, stam, vector

    _, docs, questions = next(batches(None))
    # A permutation keeps the corpus identical but changes which IDs own the facts.
    replacements = {i: docs[(i + 7) % 30] for i in range(30)}
    retired = set(range(30, 50))
    if system == "mem0":
        db = open_mem0(root)
        ids = [
            db.add(text, user_id="benchmark", infer=False)["results"][0]["id"]
            for text in docs
        ]
        by_id = {key: i for i, key in enumerate(ids)}

        def search(q):
            return [
                by_id[x["id"]]
                for x in db.search(
                    q, filters={"user_id": "benchmark"}, top_k=10, threshold=0.0
                )["results"]
            ]

        def mutate():
            for i, new in replacements.items():
                db.update(ids[i], new)
            for i in retired:
                db.delete(ids[i])
            return sum(
                db.get(ids[i])["memory"] == new for i, new in replacements.items()
            )
    else:
        search = stam(root, docs)

        def mutate():
            from samia.core.atomic_file import write_text

            def path(i):
                return root / "nodes" / f"row_{i:06d}.md"

            for i, new in replacements.items():
                write_text(path(i), "---\nname: \ndescription: \n---\n" + new)
            for i in retired:
                vector.tombstone_node(root, path(i).name)
            with contextlib.redirect_stdout(io.StringIO()):
                vector.build(root)
            return sum(
                vector._load_node_text(path(i))[1] == new
                for i, new in replacements.items()
            )

    baseline = [search(q) for _, _, q, _ in questions]
    content = mutate()
    after = [search(q) for _, _, q, _ in questions]
    return {
        "content_matches_of_30": content,
        "retired_targets_previously_in_top10_of_20": sum(
            i in baseline[i] for i in retired
        ),
        "retired_ids_returned_across_100_queries": len(set().union(*after) & retired),
        "updated_target_top5_of_30": sum(
            i in after[(i + 7) % 30][:5] for i in replacements
        ),
        "unchanged_target_top5_of_50": sum(i in after[i][:5] for i in range(50, 100)),
    }


def main():
    offline()
    from huggingface_hub import snapshot_download

    os.environ["ASTHENOS_EMBED_MODEL"] = snapshot_download(
        MODEL, revision=REV, local_files_only=True
    )
    results = {}
    for key in ["stam", "mem0"]:
        with tempfile.TemporaryDirectory() as tmp:
            os.environ["MEM0_DIR"] = str(Path(tmp) / "settings")
            results[key] = exercise(key, Path(tmp))
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
