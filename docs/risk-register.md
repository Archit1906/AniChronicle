# Phase 3.6 risk register

| ID | Severity | Status | Finding / evidence | Action or owner gate |
|---|---|---|---|---|
| R01 | High | Fixed | PostCSS 8.5.6 audit returned two high and two moderate advisories | Lock and override 8.5.35; audit now zero. |
| R02 | High | Fixed | Managed Auth FK appeared as Alembic proposed removal | Filter only exact external FK; real linked DB check clean. |
| R03 | Medium | Fixed | Unbounded auth request/response reads | 16 KiB bootstrap/form, bounded time/response handling; tests. |
| R04 | Medium | Fixed | DB URL/log exposure and readiness role checks | Redacted settings, parameter hiding, safe correlation logger and restricted role verification. |
| R05 | Medium | Fixed | Migration credentials could use alternate owner; local host-port configuration lacked a safe override | Verify ani_migrator identity; configurable host-only binding. |
| R06 | Low | Fixed | Runtime pin drift and inherited login status lookup | Exact runtime pins, safe own-property lookup. |
| R07 | Medium | Open, hosted gate | Runtime deployment, managed Auth confirmation/recovery, hosted pooler, production CSP/observability/backup not verified | Preview/production fail closed; complete hosted validation before deployment. |
| R08 | Medium | Open, provider gate | MAL permission PENDING; no approved production discovery provider | Owner obtains written rights and verifies scopes; fixture UI can proceed only with owner approval. |
| R09 | Medium | Open, owner gate | No supplied high-fidelity Phase 2 approval record | Owner reviews/approves mockups before Phase 4. |
| R10 | Medium | Open, architecture decision | Original spec describes two Git repositories; actual previously accepted ADR-001 is one Git repo with independent workspaces | Owner confirms current layout or separately authorizes split. |
| R11 | Low | Open | Heuristic secret scan cannot prove absence of all possible credentials; Starlette/httpx and Node module warning | Maintain scans and review dependency upgrades. |
| R12 | Medium | Open, future scope | Full domain transactions, account deletion/export, offline cache and recovery not implemented | Keep capabilities disabled; future phase gates and data recovery design. |

No unresolved local Critical security or data-integrity finding after the fixes and two-user/database proofs. Hosted restrictions remain active.
