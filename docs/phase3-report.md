# Final Phase 3 implementation report — AniChronicles

**Decision: CONDITIONALLY READY for owner-approved fixture-based Phase 4.** Local technical foundation was verified against PostgreSQL and a genuine isolated Supabase Auth stack. Hosted preview/production remain disabled. Owner approval of the Phase 2 high-fidelity UI and confirmation of the existing independent workspace arrangement remain outstanding. Automatic catalogue discovery is unavailable for production and MAL permission remains PENDING. Phase 4 has not begun.

## Phase history and architecture

| Phase | Status and evidence |
|---|---|
| 3.1 | Independent Next/TypeScript and FastAPI/Python workspaces, separate lockfiles, Docker and CI; fresh clone installed and started. |
| 3.2 | Four PostgreSQL migrations, 12 core tables, separate roles, forced RLS, operation/entry/session constraints, nullable totals; migration and synthetic backup restore verified. |
| 3.3 | Disabled default, local-only Wikidata proof and synthetic adapter; previously verified bounded live coverage. |
| 3.3.1 | MyAnimeList permission PENDING; offline test-only adapter; no live requests. |
| 3.4 | Real Supabase Auth locally, server-side JWT validation, scoped profile access, protected gateway; two-account test passed. |
| 3.5 | OpenAPI foundation and draft inventory, snapshot, generated TypeScript and fixtures. |
| 3.6 | Security patches, reproducible checks, restored DB suite and two-user integration verification; complete handoff documentation. |

Existing Git architecture follows ADR-001 (one repository, independently installable workspaces). Original specification envisaged separate Git repositories; owner confirmation remains a gate. The audit preserves the accepted layout and records the discrepancy. No business routes or Phase 4 UI were added. Foundation endpoints are /health/live, /health/ready, /v1/version, /v1/capabilities, GET /v1/me and POST /v1/me/bootstrap. Draft business schemas are isolated.

## Audit findings and corrections

- High: dependency advisories in PostCSS 8.5.6. Pinned effective PostCSS 8.5.35 throughout dependency tree; audit zero after fix. High: linked Auth FK falsely flagged for deletion by Alembic; scoped schema/exact FK exclusion, verified zero proposed migration operations.
- Medium: bounded bootstrap/form/upstream reads and deadlines, standardized timeout and oversize errors, runtime readiness/role validation, migration role enforcement, safe logging and credential redaction, configurable local DB host port.
- Low: exact runtime version declarations, safe login status lookup, stale documentation and missing audit procedures.
- Critical: no remaining local critical issue observed in the verified scope. Residual hosting and future-domain gaps listed in [risk register](risk-register.md).

## Security, database and contract evidence

104 backend tests passed with zero failures/skips on fresh PostgreSQL and again on restored PostgreSQL; 16 frontend tests passed with zero failures/skips. Backend lint, format, mypy; both locked installs and dependency audits; frontend ESLint, type check, contract generation/check and production build passed. Real two-account Auth proof passed registration, login, refresh, logout, protected routes, bootstrap idempotency, CSRF/redirect/allowlist rejection, Auth FK, cross-account read/write denial and pool isolation. Offline JWT tests cover issuer, audience, invalid subject, signature, expiry and unknown/rotated keys. API smoke returned live/ready, v1 contract 1.0.1, authentication true, all future capabilities false. Synthetic recovery verified row digests, RLS/ACL, 69 constraints by identity/type (exact non-CHECK definitions), 34 index structures and 12 tables; restored behavioral tests passed. PostgreSQL expression deparsing changed on restoration and was explicitly investigated. No original data was modified.

Secret scan reports only categories and file paths; no values. Private responses enforce no-store, client and gateway validate bounded data, route/origin and redirect rules. Preview/production refuse insecure configurations and remain gated pending hosted checks. Actual commands and sanitized evidence: [verification report](verification-report.md). Database recovery: [runbook](database-and-backup.md).

Contract patch 1.0.1 introduces documented 408/413 responses for bounded bootstrap requests, with consistent backend and frontend artifact checksum and generated types. Existing api-contract-v1.0.0 reference is historical. Draft business contracts remain unavailable over HTTP.

## Provider, hosting and UI

MAL PENDING, no live network requests. Wikidata only authorized local development search/detail; fixture synthetic local/test only, default none. Manual catalogue architecture exists, connected commands pending. No unapproved imagery, production fixture fallback or paid resources. Official free-tier constraints and hosted gates documented in [deployment readiness](deployment-readiness.md). UI/UX readiness reviewed from original specification and actual minimal screens; high-fidelity mockup approval missing. Midnight Violet, theme and responsive navigation remain Phase 4 design requirements. Full feature UI and accessible visual acceptance remain outstanding.

## Acceptance checklist

- [x] Install/run both workspaces from clean GitHub clone; lockfiles and pinned runtime versions.
- [x] Local/test fixture isolation; preview/production fail closed.
- [x] Real PostgreSQL migration, constraints, RLS, role/pool and synthetic recovery proofs.
- [x] Real two-user authentication and authenticated typed gateway smoke.
- [x] Versioned OpenAPI and exact frontend snapshot/types; draft business inventory separate.
- [x] Provider policy and limitations; MAL disabled/PENDING.
- [x] Exact local test counts; regression and dependency checks.
- [x] Hosting review with official references, no paid/public provisioning.
- [x] 77-ID traceability, architecture, security, operations and handoff documentation.
- [ ] Separate Git repository arrangement in original spec requires owner confirmation of ADR-001.
- [ ] Owner Phase 2 high-fidelity UI review and Phase 4 authorization.
- [ ] Hosted environment acceptance prior to deployment.

Baseline Git SHA: 59573ca82cfd4d72e2ab69b00c646cbe4ca16cc4. Audited contract reference: api-contract-v1.0.1. Phase 3.6 commits are on phase-3.6-readiness; the release tag and branch identify the immutable published contract revision. See [verification](verification-report.md), [traceability](requirements-traceability.md), [risk register](risk-register.md) and [handoff](phase4-handoff.md).

**Stop at Phase 3.6.** Phase 4 requires explicit owner approval.

## Publication and CI acceptance

The final audited contract commit is 671482c739128d49b55b35dd6308d891a1172f89 (`api-contract-v1.0.1`). Backend CI passed at 089b30662ce4338873908d102d81ccb7e76d840f ([run 50798219083](https://github.com/Archit1906/AniChronicle/actions/runs/50798219083)), and frontend CI passed at 3b3bacdd826e7f6094ce2116db1e9bc444b5ea59 ([run 50798227938](https://github.com/Archit1906/AniChronicle/actions/runs/50798227938)). Both CI jobs used complete audited source and independently reproduced their required checks. The original local database container remained running after disposable audit containers and synthetic volumes were removed. The owner-gated readiness decision above is unchanged.
