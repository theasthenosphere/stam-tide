## Summary

<!-- What does this pull request change and why? -->

## Linked issue / context

<!-- Link an issue or explain the motivation. Never put security exploit details here; see SECURITY.md. -->

## Verification

<!-- Paste exact commands and concise results; note skipped tests/checks. -->

```text
```

- [ ] Relevant tests/checks pass (or documented skips are explained).
- [ ] `git diff --check` is clean.
- [ ] No live credentials, tokens, private logs/data, or generated local caches/artifacts are included.
- [ ] Documentation and compatibility impact considered.

## Repo-specific checklist

- [ ] `CUDA_VISIBLE_DEVICES="" pytest samia/ -q` passes (note any skipped embedder/LLM tests).
- [ ] Persistent store or migration changes are backward-compatible or documented with a temporary-store test.
- [ ] MCP tool/API changes are documented and tested with a temporary `ASTHENOS_MEMORY_DIR`.
- [ ] No personal memory data, session logs, credentials, model weights, or generated test caches are included.

## Risk, rollback, and security notes

<!-- Compatibility, behavior changes, fail-closed paths, and how to roll back. -->
