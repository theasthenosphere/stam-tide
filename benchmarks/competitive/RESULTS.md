# Reference run — January 1, 2027

The strongest result on LoCoMo came from combining keyword and semantic rankings. That exploratory adapter found evidence in the first five results for 55.40% of questions, up 13.16 percentage points over the STAM/TIDE configuration tested here. On the separate paraphrase fixture, its first-place accuracy fell from 95% to 73%. Validate the tradeoff on fresh data before making it a default.

[Protocol and reproduction](README.md) · [Aggregate scores and fingerprints](reference.json) · [Update and retirement checks](lifecycle.json)

## LoCoMo evidence retrieval

One fresh store per conversation. All ten conversations and 1,527 eligible questions. Hit means at least one annotated supporting turn. Complete means all supporting turns. Recall averages the fraction of evidence recovered per question.

| Adapter | Hit@1 | Hit@5 | Hit@10 | Recall@10 | Complete@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|---:|
| STAM/TIDE | 18.99% | 42.24% | 51.74% | 45.57% | 40.73% | 0.2876 |
| Mem0 OSS | 18.99% | 42.24% | 51.74% | 45.57% | 40.73% | 0.2876 |
| LangChain SKLearn | 18.99% | 42.24% | 51.74% | 45.57% | 40.73% | 0.2876 |
| Vector only | 18.99% | 42.24% | 51.74% | 45.57% | 40.73% | 0.2876 |
| SQLite FTS5 | 26.85% | 49.38% | 57.69% | 52.00% | 47.68% | 0.3661 |
| Experimental hybrid | 27.37% | 55.40% | 65.88% | 58.62% | 52.85% | 0.3926 |

STAM/TIDE, Mem0, LangChain and vector-only search had identical per-question quality fingerprints. All four relied on the same encoder with neutral inputs. Equal evidence scores do not imply identical retrieved lists.

The paired 95% conversation bootstrap interval for the hybrid gain over STAM/TIDE at five was +9.91 to +16.34 percentage points. SQLite alone led STAM/TIDE by 7.14 points (+2.31 to +11.67). There are only ten conversations. Hybrid was added **after** inspecting the lexical baseline. Treat the comparison as exploratory, with no held-out confirmation.

Category 1 is a useful counterexample. The hybrid improved hit@5 from 38.85% to 42.09% but still recovered all supporting evidence in the top ten on only 9.71% of these 278 questions, tied with STAM/TIDE. Finding one relevant turn can conceal incomplete reasoning inputs.

## A1 and memory lifecycle

A1 has 100 paraphrased single-fact queries. STAM/TIDE, vector, Mem0 and LangChain scored 95% at one and 100% at five. SQLite scored 53% and 93%. Hybrid scored 73% and 100%. An independent rerun of the same fixture reproduced all six systems’ per-question quality scores.

Both STAM/TIDE and Mem0 returned updated content for 30/30 known IDs, recovered 30/30 reassigned targets and 50/50 unaffected controls in the top five, and returned zero retired IDs across all 100 post-change queries. All 20 retired targets had been retrievable in the top ten before retirement. This deliberately easy fixture tests index synchronization. It does not measure automatic recognition of corrections.

## Scope

These results compare direct evidence retrieval with identical text and encoder inputs. They do not establish parity between whole products, LLM answer accuracy, long-term learning, hosted service performance or the effectiveness of a full agent harness. No external LLM, hosted memory API or private conversation store was used.

Linux x86-64, Ryzen 7 8700F, CPU execution, two Torch threads, single-threaded OpenBLAS. The reference environment had a CUDA-capable Torch build. The runner used CPU tensors. Backend runs partially overlapped on a shared desktop. Timings in the JSON are diagnostic only. Re-run serially on idle hardware before drawing performance conclusions. The accuracy fingerprint excludes wall time. No proprietary inputs, embeddings or generated memory stores are distributed.
