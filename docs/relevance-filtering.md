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
