# Backend engineering instructions

Follow ../AGENTS.md, ../docs/architecture.md and ../docs/implementation-status.md. Maintain the independent workspace lockfile and CI. Use scoped account transactions after verified identity; never use a privileged DB URL at runtime. Preserve immutable migrations. Live MAL remains PENDING; fixture mode only local/test. Run Ruff, mypy, real PostgreSQL tests, contract export checks and dependency audit.
