# The public repository starts from a single commit

**Problem.** The repository was private. Its history carried an internal strategy document and
a hostname from a private network, neither of which belongs in public.

**Decision.** The public repository starts from one commit: the state of 2 December 2026,
without the two internal business documents (go-to-market, product spec). The earlier history
(181 commits) stays in a private archive.

**Why.** Deleting files leaves them readable in history, and rewriting history breaks every
earlier reference. A fresh start is the only version that cannot leak.

**Where.** Licensing: `LICENSE` (Apache 2.0), `LICENSE-COMMERCIAL.md`, `LICENSING.md`.
