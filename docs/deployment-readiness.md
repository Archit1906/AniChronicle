# Deployment readiness

Official free-tier review, 21 December 2026. Proposed topology: Next.js on Vercel Hobby, FastAPI on Render Free, Supabase Free for PostgreSQL/Auth. GitHub Actions standard public repository runners for CI. No hosting resources were provisioned.

| Service | Official free allowances and eligibility | Operational implication |
|---|---|---|
| Vercel Hobby | Personal/noncommercial use; 100 GB fast data transfer, 10 GB fast origin transfer, 1 million function invocations, 4 CPU hours, 360 GB-hours provisioned memory | Monitor usage and personal eligibility; avoid unbounded proxy requests and preview secret exposure. |
| Render Free | 750 free instance hours/workspace/month; idle Web Service sleeps after 15 minutes and can take about one minute to start; ephemeral disk, build/bandwidth allowances | Cold starts can exceed the gateway timeout. Show unavailable state, preserve database externally. |
| Supabase Free | Two active projects, 500 MB DB/project, 50k MAU, 5 GB uncached and 5 GB cached egress, 1 GB storage; shared compute with 500 MB RAM; projects can pause after a week of inactivity | Budget connection slots, DB and auth limits. No automatic backup/PITR entitlement; manual logical exports. Default email provider has restrictive rate limits; review current limits before enabling signup. |
| GitHub Actions | Standard GitHub-hosted runners for public repositories are free; larger runners can incur cost | Use standard runners and limited permissions; review dependency and CI changes. |

Official sources: [Vercel Hobby](https://vercel.com/docs/plans/hobby), [Render Free](https://render.com/docs/free), [Supabase pricing](https://supabase.com/pricing), [backups](https://supabase.com/docs/guides/platform/backups), [Auth rate limits](https://supabase.com/docs/guides/auth/rate-limits), [database connections](https://supabase.com/docs/guides/database/connecting-to-postgres), [GitHub Actions billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions).

## Hosted prerequisite gates

- Owner approves provider terms, spend limits, domain and deployment. Select free plans without activating billable add-ons. Measure limits before public signup and revisit the official pages before rollout.
- Configure isolated preview and production App origins, Supabase project URL/issuer/audience/JWKS, publishable browser key, restricted DB runtime URL, separately controlled migration URL, fixed backend origin. Use TLS. Disable fixtures, test auth, MAL and metadata live mode. Current preview/production settings deliberately refuse startup pending hosted acceptance.
- Review Supabase direct IPv6 versus session pooler IPv4 connectivity. Validate TLS, pool limits and role isolation on the selected pooler; transaction pooler/prepared statement compatibility needs separate proof.
- Provision managed Auth FK and schema via reviewed SQL/migrations. Test two users, logout/refresh, real confirmation/recovery/SMTP, key rotation, redirect allowlist, proxy limits, CSP, private cache headers, logs and alerts. Verify cold-start and failure behavior. Run backup/restore rehearsal and retention plan for hosted Auth and database.
- No uptime guarantee. Track quotas, rate limits, cold starts, pause recovery, backup and monitoring. Hosted gate stays closed until owner-approved validation.
