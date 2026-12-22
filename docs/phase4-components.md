# Phase 4 shared components and state contract

Owner-approved visual direction: Midnight Violet, balanced density, Japanese editorial hierarchy, top navigation, compact mobile overlay, Light/Dark/System. Core semantic values follow UI/UX specification §3.3. Locally self-hosted `@fontsource-variable/noto-sans-jp` and `@fontsource-variable/noto-serif-jp` are pinned at 5.3.2 (OFL-1.1), `lucide-react` is pinned at 1.94.0 (ISC). No external artwork is used. Neutral 2:3 cover placeholders include the title and media icon.

| Component / module | Variants and behaviors |
|---|---|
| Brand, Shell | Editorial wordmark and open-book glyph, sticky header, desktop primary nav/overflow, active route, account menu, accessible mobile overlay with Escape and focus return, skip link |
| ThemeSwitcher | Light/Dark/System, browser preference before paint, system updates, keyboard labels |
| ButtonLink, native buttons, icon buttons | Primary, secondary, danger, selected, disabled, focus and 44px mobile targets where applicable |
| PageHeading, SectionHeading, Cover, Poster | Shared page and section hierarchy, neutral 2:3 placeholders, title links separate from actions |
| SearchField, SelectField, StatusTabs | Accessible labels, clear, submit, text search, option filters, selected buttons, horizontally scrollable compact tabs |
| ProgressDisplay, StatusLabel, QuickLog | Separate episode/chapter/volume summaries, unknown/no bar, extras, canonical resume unit; status icon and text; explicit next unit |
| Dialog | Native modal with keyboard focus trap, Escape, close and focus restoration; mobile-safe dimensions. Removal and completion review require confirmation |
| Unavailable/EmptyState/ErrorState/Skeleton | Clearly scoped development error, empty, loading and connected-disabled experiences; retry and useful recovery |
| WorkspaceState | Explicit local seed passed from verified server layout; memory only; no server business endpoints, no automatic fallback. Fixture changes, toast feedback and reset on reload |
| ProgressEditor / EntryEditor | Explicit label, sequential known ordered range, corrections and confirmation, historical date or unknown, distinct unit kinds, status and optional half-step rating |
| Settings, AuthForm | Real form submission and account bootstrap, pending/disabled feedback, client preference appearance, account sign-out, unavailable hosted recovery/sync/deletion |

The current fixture service remains the data source, with typed, clearly fictional UI variants derived from its examples. Format/genre examples are fixture-specific and date/season filters represent null source dates honestly. Draft backend endpoints are absent from the gateway allowlist. Local fixture state is serialized only when the existing explicit development guard permits it and the account is verified. Theme preferences are device-local; display-name/genre/media preference onboarding is illustrative because server preference updates remain draft.

Keyboard acceptance targets WCAG 2.2 AA; the browser proof verifies key protected routes and mobile Escape/focus return, and screenshot evidence covers supported widths. This is not a comprehensive screen-reader, contrast or accessibility certification. Phase 5 owns actual catalogue, manual-title, library, progress and account-preference transaction services.

