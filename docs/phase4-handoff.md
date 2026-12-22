# Phase 4 handoff — owner approval required

Read the original Master, UI/UX and Phase 3 engineering specifications, the [traceability matrix](requirements-traceability.md), [API contract](api-contracts.md) and [provider register](providers/decision-register.md).

The existing Next.js App Router has a foundation status page, login/registration form, protected account page, same-origin gateway and typed client. The design baseline is Midnight Violet, light/dark variants, responsive desktop top navigation and mobile adaptation. The current minimal screens and CSS are foundation scaffolding. Navigation, full theme tokens/components, responsive dashboard, catalogue search/detail and library/tracking interfaces remain Phase 4 work. No approved high-fidelity mockup or owner's approval was available in the examined project materials. Obtain that approval before implementing screens.

- Build approved responsive layouts and shared primitives against the synthetic contract fixtures. Represent loading, empty, errors, disabled capabilities and unknown totals faithfully; no fabricated progress, unauthorized artwork or provider calls.
- Keep authentication on the real existing contract with same-origin gateway. Only actual foundation routes are implemented; draft business schemas guide future integration. Owner and account scope remain server-controlled.
- Dashboard, catalogue, library and tracking are fixture-led UI during Phase 4. Phase 5 enables real business endpoints and atomic persistence. Later 6A–6E features follow master scope.
- Accessibility, keyboard and focus states, contrast, light/dark, and mobile/desktop visual review require the owner-approved designs and explicit validation.
- No live MAL; it stays PENDING. Manual entry is in architectural scope and requires future connected services. Production/preview gate remains closed.

Phase 3.6 stops at handoff. Owner must approve the high-fidelity review, accept the independent workspace arrangement (ADR-001), and explicitly authorize Phase 4. No Phase 4 implementation or public deployment is included.

## Phase 4 transition decision

Owner confirmed the current single Git repository/independent workspaces and approved representative desktop/mobile light/dark visual previews on 21 December 2026. See [approval record](phase4-review.md). The Phase 4 local fixture-based implementation and evidence are in [the Phase 4 report](phase4-report.md). Hosted deployment and MAL remain gated.
