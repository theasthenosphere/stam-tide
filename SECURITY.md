# Security Policy

## Supported versions

| Version | Supported |
| --- | --- |
| `main` (latest public commit) | Yes |
| Older commits, forks, and unofficial builds | No |

Security fixes target the latest public `main` commit; backports to older revisions are not guaranteed.

## Reporting a vulnerability

Please report suspected vulnerabilities privately. **Do not open a public issue, discussion, or pull request containing exploit details, secrets, or personal data.**

Preferred route: open a private GitHub security advisory for this repository:

<https://github.com/theasthenosphere/stam-tide/security/advisories/new>

If private reporting is unavailable, contact the maintainer through GitHub at <https://github.com/theasthenosphere> before sharing details publicly.

Please include:

- the affected commit/version and component;
- a minimal reproduction or proof of concept (using synthetic data);
- expected versus observed behavior and the security impact;
- suggested mitigation, if known;
- whether the issue involves a dependency or upstream project.

Never include live credentials, personal memory, session logs, model weights, or third-party data. If a secret was exposed, revoke or rotate it first and say so without pasting the secret.

## Scope

This policy covers the code and repository configuration of **STAM/TIDE**: STAM/TIDE (Sparse Temporal Associative Memory / Tiered Integrity Decay Engine), a file-backed persistent memory system for AI agents.

### In scope

- The `samia` Python package, canonical CLI (`stam-tide`, `stam-tide-init`, `stam-tide-mcp-server`) and legacy CLI aliases, and MCP server behavior.
- Persistent memory store path handling, file-backed storage, maintenance/decay/consolidation, contradiction/supersession, and integrity repair.
- Optional local embedder, local LLM, vector, and shadow-link backends, plus `install.sh`.
- Security properties the project claims: local file-backed operation, explicit memory-directory boundaries, restorable mutations, and temporary-directory test isolation.

### Out of scope

- Prompt injection or memory-poisoning content supplied by users/agents is untrusted data unless it crosses a documented security boundary (for example path escape or unintended file/secret access). Report concrete boundary bypasses rather than generic model-prompt behavior.
- Third-party models, weights, upstream Python packages, and hosted GitHub services.
- Multi-user/hosted-service isolation or denial-of-service resistance not documented as a guarantee.
- GitHub platform/account issues, social engineering, and spam.
- Reports requiring a compromised local account, root access, or physical access.
- Resource-exhaustion/denial-of-service tests against shared infrastructure or accounts you do not own.

## Response and disclosure

This is a volunteer, best-effort project: there is no bug bounty or guaranteed response deadline. Maintainers will acknowledge reports when possible, investigate, and coordinate public disclosure after a fix or mitigation. Good-faith research that follows this policy and tests only your own local data/instances will not be treated as malicious. If you are unsure whether something is in scope, ask privately before posting details.
