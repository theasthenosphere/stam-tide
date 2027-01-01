# Local memory comparison

Measure retrieval over identical facts and dialogue turns, then check explicit updates and retirement. The runner builds disposable stores and accepts only the two pinned public fixtures. It never loads an operator memory directory. The [reference run](RESULTS.md) describes the tested configurations and limitations.

## Quick check

Run from the checkout root on Linux with Python 3.12 and SQLite FTS5. Use a new output directory for each run. The SQLite check needs only the project and no model weights.

```bash
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[test]'
python -m pytest benchmarks/competitive -q
python -m benchmarks.competitive.run --systems sqlite --output run-smoke
python -m benchmarks.competitive.report run-smoke
```

## All adapters

The following setup steps download packages, the English spaCy model and the pinned MiniLM snapshot. Use a fresh environment to avoid optional Mem0 plugins changing the experiment. The pins cover direct dependencies, not a full OS image. The example uses a CPU build of Torch. For just the bundled 100-question A1 fixture, omit both `--locomo` arguments.

[LoCoMo](https://github.com/snap-research/locomo/tree/3eb6f2c585f5e1699204e3c3bdf7adc5c28cb376) is distributed by Snap Research under [CC BY-NC 4.0](https://github.com/snap-research/locomo/blob/3eb6f2c585f5e1699204e3c3bdf7adc5c28cb376/LICENSE.txt). Review its terms before using this optional research dataset. This repository does not redistribute it. Credit to Maharana et al., *Evaluating Very Long-Term Conversational Memory of LLM Agents*, ACL 2024.

```bash
python -m pip install torch==2.11.0 --index-url https://download.pytorch.org/whl/cpu
python -m pip install -e '.[test]' -r benchmarks/competitive/requirements.txt
python -m pip install https://github.com/explosion/spacy-models/releases/download/en_core_web_sm-3.8.0/en_core_web_sm-3.8.0-py3-none-any.whl
python -m benchmarks.competitive.prepare --locomo locomo10.json
python -m benchmarks.competitive.run --locomo locomo10.json --output run-full
python -m benchmarks.competitive.report run-full > run-full/report.json
python -m benchmarks.competitive.lifecycle > run-full/lifecycle.json
python -m benchmarks.competitive.verify run-full/report.json
```

The last command compares a full six-system LoCoMo run with the published score fingerprints. Skip it for a subset or supply a matching prior report with `--reference`. Floating-point differences and tied scores may change exact fingerprints across machines.

The preparation command checks SHA-256 before saving the dataset. The runner checks it again. Scoring uses cached weights, disabled Mem0 telemetry, local Qdrant and no inference API. The lifecycle test requires the Mem0 extras above. For subsets use e.g. `--systems stam sqlite vector hybrid`. The report requires matching conversations and question IDs for every included system. It rejects incomplete runs. Rerun failed systems into a new directory and combine only matching complete JSONL files.

## Protocol

- Each system starts empty for every conversation. Each turn becomes one document containing the speaker and text. No gold IDs, answers, timestamps, images or previous conversations enter the embeddings. Duplicate text retains separate IDs.
- LoCoMo contains 5,882 turns in 10 conversations. Out of 1,986 questions, exclude 446 adversarial items (category 5) and 13 with empty or unresolvable evidence. Keep 1,527. Four questions require more than ten distinct turns, so complete retrieval is impossible at this cutoff. Categories 1–4 use the upstream labels. A1 is scored separately.
- Systems use the same normalized 384-dimensional MiniLM encoder with mean pooling and truncation at 256 tokens, except SQLite. Retrieval returns up to ten IDs. Each conversation gets one unscored warm-up query. Quality scores are question-weighted. No LLM judges or generated answers.
- **STAM/TIDE** uses the package memory_search with generic nodes and no user-specific metadata, coactivation, association expansion, repair, promotion, ring or engram. **Vector** calls the underlying vector query directly. These two arms can coincide without specialized metadata.
- **Mem0 OSS** uses Memory.add with infer=False and Memory.search with threshold zero, local Qdrant and no reranker. An empty fake chat model satisfies the constructor so no LLM is needed. No FastEmbed keyword plugin was installed in the reference environment. This measures direct storage and retrieval, not extraction, the hosted product or OpenMemory.
- **LangChain** uses its community SKLearnVectorStore. **SQLite** uses FTS5 BM25 over OR-connected quoted tokens. **Hybrid** is an experimental adapter combining STAM/TIDE and FTS5 top-ten lists via reciprocal rank fusion with constant 60 and input order to break ties. It does not change the production search path.
- **Lifecycle** rotates 30 facts between known IDs, retires 20 and checks 50 unaffected controls. Mem0 uses update/delete. STAM/TIDE replaces files atomically, marks vector tombstones and rebuilds incrementally. This tests search visibility, not secure erasure, automatic contradiction detection or time-based decay.

## Output and extension

Each JSONL line records an adapter, dataset, document count, build time, configuration and an array of question rows. Rows contain question index, category, six metrics and query latency in milliseconds. Metrics in order are any evidence hit at 1, 5 and 10, fraction of distinct gold turns retrieved at 10, all gold turns retrieved at 10 and reciprocal rank of the first gold turn at 10 (zero if absent). The report hashes per-question scores without timings. These are score fingerprints, not ranked-ID fingerprints.

The paired 95% interval for STAM/TIDE minus each system on hit@5 resamples entire conversations with replacement 10,000 times (seed 1337). Only ten clusters are available. Treat intervals as descriptive. Build time includes store initialization and adapter-specific imports, excluding shared encoder warm-up. Timing comparisons require the same hardware, load and dependency stack.

To extend, add a factory in backends.py accepting a temporary directory and ordered texts. Return a function mapping a query to unique zero-based row indices. Register the adapter in backends.py and run.py, record its package versions, and add its dependency pins and tests. Never use personal stores or external services as defaults.
