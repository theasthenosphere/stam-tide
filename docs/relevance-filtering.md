# Filtering memory associations

`memory_search` accepts an optional `min_relevance` cosine threshold. For example,
`memory_search(query, min_relevance=0.30)` scores each candidate against the query
using the active embedding model. Returned hits include `relevance_cosine`.
Set `ASTHENOS_RECALL_MIN_COSINE=0.30` to apply a threshold by default in a
process. Leave it unset to preserve existing behavior.

Filtering runs before coactivation is recorded. Rejected candidates do not
contribute to that recall's Hebbian reinforcement. Read-back neighbors are also
filtered. Literal ID matches bypass the filter. Filtering requires vector recall
and excludes candidates whose backing node cannot be read.

Cosine measures similarity, including some useful adjacent context. It cannot
establish whether a memory supports an inference. Shared subjects can score
high even when the requested attribute is unrelated. Calibrate the threshold
on representative direct, adjacent and irrelevant queries for your corpus and
embedding model. Higher thresholds can discard useful evidence. Filtering adds
embedding work per search, so measure latency as well as recall.

### Result budgets and identifiers

Use `association_k=0` for primary results alone. By default up to three
graph neighbors supplement the primary `top_k`. Set `max_results` to cap
the combined hit count. Primary hits have first claim on that budget and
only the retained primary set can feed reinforcement. The separate optional
injection block has its own budget. A literal hit bypasses the cosine check
for itself only. Its neighbors must still meet any requested threshold.

An identifier such as `CAP537`, `R41`, `PR13`, `PR #13` or a mixed
lowercase hexadecimal Git abbreviation (7–40 characters) can retrieve a
single matching Markdown node. Matching is case-sensitive. Multiple matching
nodes fall back to normal retrieval. Use a filename for an unambiguous lookup.
The matcher scans local files on demand. This is not a guarantee that a
referenced experiment or commit actually exists.

### Confirming ingestion

Run `python -m samia.recall_health /path/to/memory Mantle CAP537`.
The read-only check reports counts for whole markers in embedding text
and the latest available write timestamp. It exits 1 if a requested marker
has no current manifest entry. It does not contact an agent, print bodies,
refresh embeddings, or update association weights. A current content hash
shows indexing coverage only. It does not verify ranking or factual accuracy.
An isolated client has no automatic ingestion path. Keep external submissions
in the existing provenance and quarantine workflow until explicitly reviewed.
