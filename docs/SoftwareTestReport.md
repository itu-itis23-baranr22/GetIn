# Software Engineering — Software Test Report

## Cover Page

| Field | Details |
|---|---|
| **Course** | BLG 411E Software Engineering |
| **Report name** | Software Test Report |
| **Project title** | GetIn |
| **Group name / number** | Iterate |
| **Group members** | Elif Işıl Özhan — 150230035, Aleyna Polat — 150220058, Elif Züleyha Taçyıldız — 150220074, Hakan Taha Işık — 150220047, Rojhat Baran — 150220048, AI Agent |
| **Instructor** | Muhammet Alpaslan Tavukçu |
| **Submission date** | 2026-12-21 (draft as of 2026-12-12) |
| **Document version** | 0.1 |

**Revision history**

| Version | Date | Changes |
|---|---|---|
| 0.1 | 2026-12-12 | Initial draft on `docs/test-report` (WBS-3.4, #55): report structure, test environment summary, automated test inventory, Sprint 4 local E2E results (Smoke, API, Playwright), full AI component evaluation summary (WBS-3.2, #113 + #124), verified Sprint 4 defects log, and FR/NFR verification traceability. Sections owned by Hakan and Züleyha marked for completion before v1.0. |

> **Team working notes (delete this block and all `<!-- Owner: ... -->` comments before v1.0 release on 2026-12-21):**
> - Every member edits their assigned sections directly on branch `docs/test-report` from their own GitHub account (`#55`).
> - **Rojhat Baran (`@itu-itis23-baranr22`):** Sections 1, 4.1–4.3 (API & Web E2E / Acceptance results), 5 (AI Component Evaluation), initial Defects log & Traceability baseline — **drafted**.
> - **Hakan Taha Işık (`@itu-itis23-isikha22`):** Sections 2 (Test Strategy & Test-First Methodology), 3 (Code Coverage measurements — `pytest-cov`, Vitest, Jest — and PostgreSQL 16 test run), 4.4 (Mobile real-device E2E `M-01..M-08` & Live `e2e-live.yml` run), 6 (final Defect Status & NFR-06 load test) — **replace `[TBD — Hakan]` items**.
> - **Elif Züleyha Taçyıldız (`@itu-itis23-tacyildiz22`):** Section 4.5 (Usability test NFR-08, Responsive NFR-10.1, Cross-browser NFR-14.1, Accessibility NFR-21 checks) and final editorial review / formatting across the entire report — **replace `[TBD — Züleyha]` items**.
> - Keep all numbers verified against actual tool runs (no estimates). Update Cover Page submission date to `2026-12-21` and version to `1.0` when ready for final review.

---

<!-- Owner: Rojhat Baran -->
## 1. Introduction

### 1.1 Purpose and Scope

This report documents the test strategy, test execution results, code coverage, AI component evaluation, non-functional verification, and defect tracking for **GetIn** (WBS-3.4, `#55`). It verifies the system deliverables defined in the [Project Plan v1.2](ProjectPlan.md) (`D-01` Backend REST API, `D-02` Web Application, `D-03` Mobile Application, `D-04` AI Services, `D-05` API Contract & Cloud Infrastructure, `D-06` Automated Test Suite & CI Pipeline) against the functional requirements (`FR-01`–`FR-58`, 135 numbered requirements) and non-functional requirements (`NFR-01`–`NFR-21`) in the [Requirements Specification v1.1](RequirementsSpec.md).

Testing covers four verification layers:

1. **Automated unit, API, and component tests** executed continuously on every pull request in GitHub Actions (`CI`), covering backend business rules, database migrations, concurrency/locking, web UI, and mobile UI.
2. **End-to-end (E2E) and acceptance tests** (`WBS-3.3`, `#54`) exercising smoke checks, 44 real HTTP API acceptance journeys, 19 Playwright browser flows across desktop and phone viewports, and manual Android/iOS checks.
3. **AI component evaluation** (`WBS-3.2`, `#53`) measuring content moderation (`FR-44`, `FR-46`), natural-language listing extraction (`FR-41`–`FR-43`, `NFR-07`), personalized recommendations (`FR-39`–`FR-40`), and prompt-injection robustness (`NFR-17.2`) against labeled Turkish and English datasets.
4. **Non-functional verification** covering security, privacy, performance (`NFR-06`, `NFR-07`), usability (`NFR-08`–`NFR-10`), portability (`NFR-14`), cost (`NFR-15`), availability (`NFR-16`), and accessibility (`NFR-21`).

### 1.2 Reference Documents

| Document / Artifact | Version / State | Location |
|---|---|---|
| Project Charter | 1.0 | [docs/Charter.md](Charter.md) |
| Project Plan | 1.2 | [docs/ProjectPlan.md](ProjectPlan.md) |
| Requirements Specification | 1.1 | [docs/RequirementsSpec.md](RequirementsSpec.md) |
| Requirements Analysis | 1.0 (PR #87) | `docs/RequirementsAnalysis.md` (branch `docs/requirements-analysis`) |
| Software Design Specification | 1.0 (PR #75) | `docs/DesignSpec.md` (branch `docs/design-spec`) |
| AI Component Evaluation Report | Final (PR #113) | [docs/ai-evaluation.md](ai-evaluation.md) and `docs/ai-evaluation/*.json` |
| End-to-End Test Catalog & Runbook | Updated 2026-12-12 (PR #139) | [tests/e2e/README.md](../tests/e2e/README.md) |
| Cloud Deployment Guide | Current | [docs/deployment.md](deployment.md) |
| CI & Live E2E Workflows | Current | [.github/workflows/ci.yml](../.github/workflows/ci.yml), [.github/workflows/e2e-live.yml](../.github/workflows/e2e-live.yml) |

---

<!-- Owner: Hakan Taha Işık -->
## 2. Test Strategy, Levels, and Environments

### 2.1 Test-First Development Approach

In accordance with the Project Plan (`WBS-3.1`, `#23`) and the Requirements Analysis acceptance scenarios (`US-01`–`US-45`), feature development follows a test-first workflow:

- Acceptance scenarios in [RequirementsSpec.md](RequirementsSpec.md) (Appendix A, `US-##-S#`) are mapped directly to automated backend tests under `tests/backend/<domain>/test_usXX_*.py`, client unit/component tests under `web/src/**/*.test.*` and `mobile/tests/**/*.test.*`, and E2E journeys under `tests/e2e/`.
- External dependencies (Gemini API, Brevo transactional email, Expo Push API) are isolated behind service interfaces with deterministic fakes (`FakeClassifier`, `FakeExtractor`, `FakeEmbedder`, console/in-memory senders) so CI executes offline, deterministically, and at zero API cost (`NFR-15.1`).
- `[TBD — Hakan: expand test-first workflow practices, PR review gate policy, and test-data management conventions from WBS-3.1.]`

### 2.2 Test Levels and Tooling

```mermaid
flowchart TD
    L1["Level 1: Unit & Component Tests<br/>pytest (Backend) · Vitest + RTL (Web) · Jest + RNTL (Mobile)"]
    L2["Level 2: API Integration, Migrations & Concurrency<br/>FastAPI TestClient (SQLite in CI) · PostgreSQL 16 (row locks, Alembic)"]
    L3["Level 3: AI Offline Evaluation<br/>Labeled TR/EN datasets · Gemini API & Embedding eval scripts"]
    L4["Level 4: End-to-End & Acceptance<br/>Smoke · 44 API scenarios · 19×2 Playwright Web · Mobile EAS device"]
    L5["Level 5: Non-Functional Verification<br/>Load (NFR-06) · Usability (NFR-08) · Cross-browser & WCAG AA"]

    L1 --> L2 --> L3 --> L4 --> L5
```

| Test level | Scope | Framework / Tools | Execution trigger |
|---|---|---|---|
| Static analysis & build | Python lint/format, TypeScript type-check, ESLint, Vite production build | `ruff check`, `ruff format --check`, `eslint`, `tsc -b`, `vite build` | Every PR and push to `develop` / `main` |
| Backend unit & API tests | Business rules, validation, RBAC, AI mocks, migrations, smoke/E2E self-tests | `pytest` (Python 3.12), FastAPI `TestClient`, SQLAlchemy + in-memory SQLite | Every PR and push to `develop` / `main` |
| Backend concurrency & PostgreSQL tests | Row-level locks (`SELECT ... FOR UPDATE`), race conditions on capacity/waitlist/deletion, migration upgrades | `pytest` with `TEST_DATABASE_URL` against PostgreSQL 16 (Docker Compose) | Local pre-merge / release verification (`[TBD — Hakan: note if added to CI]`) |
| Web unit & component tests | Pages, forms, API client, Leaflet wrappers, auth guards, dialogs | `vitest`, React Testing Library, `msw` / mocked `fetch` | Every PR and push to `develop` / `main` |
| Mobile unit & component tests | Navigation, API client, fixtures, auth/profile, discovery, listing form, NL draft, participation, push, board, ratings | `jest --runInBand`, React Native Testing Library (`jest-expo`) | Every PR and push to `develop` / `main` |
| End-to-End (Local & Live) | Deployed stack health, real HTTP acceptance journeys, real Chromium browser flows (desktop + phone) | `tests/smoke/smoke.py`, `tests/e2e/api/scenarios.py`, Playwright (`chromium`), `tests/e2e/local_stack.py` | Local pre-release & manual GitHub Actions `E2E (canlı)` (`e2e-live.yml`) |
| AI evaluation | Moderation precision/recall, NL field extraction accuracy & latency, recommendation precision@5, prompt injection | `backend/scripts/eval_moderation.py`, `eval_listing_extraction.py`, `eval_recommendations.py` | Milestone evaluation (`WBS-3.2`) & prompt/fallback changes |

### 2.3 Test Environments

| Environment | Purpose | Stack / Endpoint |
|---|---|---|
| GitHub Actions CI (`ubuntu-latest`) | Automated PR gate (`ci.yml`) | Python 3.12 (in-memory SQLite), Node 22 (Web Vitest + Build, Mobile Jest) |
| Local E2E Stack (`local_stack.py`) | Pre-release E2E against `develop` without affecting production | FastAPI (`uvicorn` on `127.0.0.1:8765`, temp SQLite, 3 seeded test accounts, external AI/email disabled) + Vite preview (`localhost:4173`) |
| Local PostgreSQL 16 (`docker-compose.yml`) | PostgreSQL concurrency, row-lock, and Alembic migration tests | PostgreSQL 16 + FastAPI (`TEST_DATABASE_URL`) |
| Production / Cloud Deployment (`main`) | Live smoke, live E2E (`e2e-live.yml`), load, usability, and demo | Render (`https://getin-api.onrender.com`), Neon PostgreSQL 16 (Frankfurt), Vercel (`https://get-in-orpin.vercel.app`) |
| Mobile Test Devices | Physical-device verification (`M-01..M-08`, `NFR-14.2`, push notifications) | `[TBD — Hakan: specify Android device model/OS + EAS APK build ID, and iOS device model/OS via Expo Go]` |

### 2.4 Entry, Exit, and Coverage Criteria

- **PR merge gate (CI):** All three CI jobs (`Backend (ruff + pytest)`, `Web (lint + test + build)`, `Mobile (lint + test)`) and Vercel preview deployment must pass with zero lint or test failures.
- **Coverage target ([ProjectPlan.md](ProjectPlan.md) §1.4):** Backend automated test coverage **≥ 70%**. `[TBD — Hakan: confirm client coverage targets if defined in WBS-3.1.]`
- **Release / Demo exit criteria (`WBS-3.3`, `#54`):** All critical automated suites pass; all automated API and Web E2E scenarios pass; mobile checklist `M-01..M-08` passes on Android; all AI quality targets (`FR-39.1`, `FR-41.1`, `FR-44`, `NFR-17.2`) are met; zero severity-1 (blocking) defects remain open.

---

<!-- Owner: Hakan Taha Işık -->
## 3. Automated Test Execution and Code Coverage

### 3.1 Automated Test Suite Summary

The table below reflects verified CI execution on `develop` + PR #139 (`ci.yml`, run `48991650040`, 2026-12-12). All linting, formatting, type-checking, and production build steps passed alongside the test runs.

| Component | Test runner | Suites / Modules | Total tests | Passed (CI) | Skipped (CI) | Failed | Line / Stmt coverage |
|---|---|---:|---:|---:|---:|---:|---|
| Backend (`backend/`, `tests/backend/`) | `pytest` (Python 3.12) | 22 modules | 1,406 | 1,281 | 125¹ | 0 | `[TBD — Hakan: pytest --cov]` (target ≥ 70%) |
| Web (`web/`) | `vitest run` (Node 22) | 37 files | 390² | 390 | 0 | 0 | `[TBD — Hakan/Züleyha: vitest --coverage]` |
| Mobile (`mobile/`) | `jest --runInBand` (Node 22) | 13 suites | 95³ | 95 | 0 | 0 | `[TBD — Hakan: jest --coverage]` |
| **Total automated suite** | **GitHub Actions CI** | **72 modules/files** | **1,891** | **1,766** | **125** | **0** | **`[TBD — Hakan]`** |

¹ The 125 skipped backend tests in default SQLite CI are PostgreSQL-specific concurrency, row-level locking (`SELECT ... FOR UPDATE`), and migration tests that require `TEST_DATABASE_URL` pointing to PostgreSQL 16 (see Section 3.3).
² On `origin/main` as of release `#136` (2026-12-12, prior to PR #139): 37 files, 383 tests passed; PR #139 added 7 web tests for message-board navigation and report triggers (390 total).
³ On `origin/main` as of release `#136` (prior to merging Sprint 4 mobile PRs `#125`–`#133` to `main`): 4 suites, 37 tests passed. All 13 suites / 95 tests are merged on `develop`.

### 3.2 Backend Test Breakdown by Domain Module

Collected from `tests/backend/` (`1,406` test cases total across 22 modules):

| Module (`tests/backend/<dir>`) | Collected tests | Primary requirements / stories covered |
|---|---:|---|
| `listings` | 279 | `FR-10`–`FR-13`, `FR-18`–`FR-21`, `FR-55` (`US-09`–`US-12`, `US-16`, `US-17`, `US-35`, `US-36`, `US-43`) |
| `moderation` | 162 | `FR-44`–`FR-46`, `NFR-11`, `NFR-17.2` (`US-28`) |
| `listing_ai` | 141 | `FR-41`–`FR-43`, `NFR-15.2`, `NFR-17.1` (`US-27`) |
| `verification` | 89 | `FR-05`, `FR-07`–`FR-09`, `FR-52`, `FR-56` (`US-07`, `US-08`, `US-32`, `US-41`, `US-44`) |
| `recommendations_api` | 76 | `FR-39`–`FR-40` API contract, filtering & exclusions (`US-26`) |
| `recommendations` | 71 | `FR-39`–`FR-40` embedding pipeline, backoff, cosine similarity ranking |
| `participation` | 67 | `FR-22`–`FR-26`, `FR-55`, waitlist promotion & concurrency (`US-18`–`US-21`, `US-36`, `US-43`) |
| `notifications` | 66 | `FR-27`–`FR-29`, Expo push deliveries & preferences (`US-22`, `US-38`) |
| `moderation_panel` | 65 | `FR-47`–`FR-51`, `NFR-20` reports, queue, suspensions, audit logs (`US-29`–`US-31`, `US-33`) |
| `clubs` | 64 | `FR-14`–`FR-17`, `FR-51` club lifecycle, roles & official events (`US-13`–`US-15`, `US-33`, `US-34`) |
| `profile` | 64 | `FR-04`, `FR-53` profile editing, interests, public visibility (`US-04`, `US-05`) |
| `validation` | 63 | `NFR-12` input validation, NUL-byte rejection (`#88`, `#123`) |
| `ratings` | 56 | `FR-33`–`FR-38`, `FR-54`, `FR-57` attendance, blind ratings, trust score, blocking, disputes (`US-24`, `US-25`, `US-39`, `US-40`, `US-42`, `US-45`) |
| `auth` | 36 | `FR-01`–`FR-03`, `FR-58`, `NFR-01`–`NFR-03`, `NFR-19` (`US-01`–`US-03`) |
| `account` | 24 | `FR-06` right-to-erasure account deletion & row-locking (`US-06`) |
| `ai_eval` | 18 | Evaluation dataset validation, `--mock` runners, retry/budget guards (`WBS-3.2`) |
| `board` | 17 | `FR-30`–`FR-32` message board access control & deletion (`US-23`, `US-37`) |
| `migrations` | 17 | Alembic single-head & upgrade/downgrade schema integrity (`0001`–`0015`) |
| `core` | 13 | Configuration, security utilities, health checks |
| `e2e` | 8 | Self-tests running E2E API scenario harness against ASGI app |
| `smoke` | 6 | Self-tests validating `tests/smoke/smoke.py` checks |
| `api` | 4 | Base API router and error-envelope checks |
| **Total** | **1,406** | **All 45 user stories (`US-01`–`US-45`) covered** |

### 3.3 PostgreSQL 16 Concurrency & Migration Run

`[TBD — Hakan: run pytest tests/backend with TEST_DATABASE_URL against local PostgreSQL 16 (docker compose up -d db) and record exact passed/failed/skipped count for the 125 PostgreSQL-only tests (including concurrent join/waitlist races US-18-S4/S5, user row-lock tests, and Alembic migrations 0001–0015).]`

### 3.4 Code Coverage Analysis

`[TBD — Hakan: run coverage tools and fill in module-level breakdown & any low-coverage justification:]`
- **Backend (`pytest --cov=app --cov-report=term-missing tests/backend`):** `[TBD — Hakan: total % lines / branches vs ≥ 70% target]`
- **Web (`npm --prefix web run test -- --coverage`):** `[TBD — Züleyha/Hakan: total % lines / branches]`
- **Mobile (`npm --prefix mobile test -- --coverage`):** `[TBD — Hakan: total % lines / branches]`

---

<!-- Owner: Rojhat Baran (4.1–4.3), Hakan Taha Işık (4.4), Elif Züleyha Taçyıldız (4.5) -->
## 4. Integration, End-to-End, and Acceptance Test Results

End-to-end testing (`WBS-3.3`, `#54`) verifies the integrated system across three automated layers (`tests/smoke/`, `tests/e2e/api/`, `tests/e2e/web/`) plus the manual mobile checklist (`M-01..M-08`). Full scenario definitions and execution instructions are maintained in [tests/e2e/README.md](../tests/e2e/README.md).

### 4.1 Local Full-Stack E2E Results (2026-12-12, `develop` + PR #139)

Because production (`main`) deploys only merged releases and Vercel previews are behind deployment protection, Sprint 4 features were first verified end-to-end against `tests/e2e/local_stack.py` (real FastAPI server + SQLite + 3 seeded accounts) paired with a production Vite build (`vite build` + `vite preview`).

| Suite | Scope | Executed | Passed | Failed | Skipped | Notes |
|---|---|---:|---:|---:|---:|---|
| Smoke (`tests/smoke/smoke.py`) | API health, DB reachability, categories, universities, auth, CRUD smoke | 23 | 23 | 0 | 0 | Consumes 1 listing (cancelled on cleanup) |
| API Acceptance (`tests/e2e/api/scenarios.py`) | Real HTTP requests for `A-01`–`A-44` + state cleanup | 45 | 45 | 0 | 0 | 44 scenarios + cleanup; consumes 2 listings |
| Web Playwright — Desktop Chromium | Real browser flows `W-01`–`W-19` (1280×720) | 19 | 19 | 0 | 0 | Consumes 1 listing (`W-19`) |
| Web Playwright — Mobile Chromium | Real browser flows `W-01`–`W-19` (390×844 phone viewport) | 19 | 19 | 0 | 0 | Consumes 1 listing (`W-19`) |
| **Total local E2E run** | **Full Sprint 4 web + API stack** | **106** | **106** | **0** | **0** | **Total 5 listings/run (fits FR-55 daily cap)** |

#### API E2E Scenario Coverage Summary (`A-01`–`A-44`)

| Group | Scenarios | Acceptance criteria verified | Local result |
|---|---|---|---|
| Auth, RBAC & Profile | `A-01`–`A-11` | Registration rules (`US-01-S2/S3/S4`), case-insensitive sign-in & token revocation on sign-out (`US-02-S1/S2/S4/S6`), unauthenticated & non-moderator 401/403 (`US-03-S2/S3`), profile/interests validation & public profile privacy (`US-04-S1/S2/S3`, `US-05-S1`) | 11/11 Pass |
| Listing Validation | `A-12`–`A-14` | Past start time (`US-09-S2`), capacity < 2 (`US-09-S3`), missing required fields (`US-09-S4`) | 3/3 Pass |
| Journey A — Approval-Required Lifecycle | `A-15`–`A-29` | Publish (`US-09-S1`, `US-28-S2`), discover/filter/distance/keyword (`US-16-S1/S2/S3`, `US-35-S1/S2`), self-join/edit authorization (`US-18-S3`, `US-03-S1`), join request & exact-location privacy before/after approval (`US-18-S1/S2`, `US-12-S1/S2`, `US-19-S1`), edit notification (`US-10-S1`), message board access & delete (`US-23-S1/S2`, `US-37-S1`), rejection (`US-19-S2`, `US-18-S6`), cancellation notification (`US-11-S1`) | 15/15 Pass |
| Journey B — Open Listing & Waitlist | `A-30`–`A-36` | Open instant approval (`US-36-S2`), full waitlist (`US-36-S3`, `US-20-S1`), leave & exact-location re-hiding (`US-21-S1`, `US-12-S5`), waitlist offer & accept (`US-20-S2`), organizer message delete (`US-37-S2/S3`), remove participant & re-offer (`US-19-S5`), penalty-free offer decline (`US-20-S4`) | 7/7 Pass |
| Notifications, Clubs, AI & Blocking | `A-37`–`A-44` | Push preferences & token register/delete (`US-38`, `US-22`), mark notifications read (`FR-27`), unverified club guard (`US-13-S3`), recommendations endpoint (`US-26-S2`), NL extraction fallback/response (`US-27-S1/S4`), user block/unblock with visibility & join enforcement (`US-40`), clubs list & search (`FR-17`) | 8/8 Pass |

#### Web Playwright Scenario Coverage Summary (`W-01`–`W-19`, Desktop & Phone)

| Group | Scenarios | Flows verified in real Chromium browser | Desktop | Phone |
|---|---|---|---|---|
| Public auth, guards & theme | `W-01`–`W-09` | Landing navigation, protected-route redirect (`US-03-S3`), client-side register validation (`US-01-S3/S4`), sign-in error (`US-02-S2`), forgot/reset password (`US-32`), privacy notice & 404, theme persistence, SPA deep-link reload | 9/9 Pass | 9/9 Pass |
| Authenticated profile & privacy | `W-10`–`W-14` | Sign-in return-to-protected-route & sign-out (`US-02-S1/S6`), uppercase email sign-in (`US-02-S4`), profile edit & restore (`US-04-S2`), public profile without email (`US-05-S1`), unknown profile error | 5/5 Pass | 5/5 Pass |
| Sprint 4 Discovery, Clubs, Guards & Blocking | `W-15`–`W-18` | Discover filters + Leaflet map interaction (`US-16`, `US-17`, `US-35`), clubs list/search & unknown-club 404 (`FR-17`), non-moderator `/moderation` and unverified `/clubs/new` guards (`US-03-S2`, `US-13-S3`), block & unblock user via UI (`US-40`) | 4/4 Pass | 4/4 Pass |
| Full 2-User Activity Lifecycle | `W-19` | Organizer creates listing with Leaflet map click (`US-09`) → participant discovers & sees district-only privacy (`US-12-S1`) → sends join request (`US-18`) → checks `My requests` (`Waiting for approval`) → blocked from message board (`US-23-S2`) → organizer gets notification & approves (`US-19`, `US-22`) → participant unlocks exact meeting point (`US-12-S2`), posts/deletes on message board & verifies report trigger (`US-23`, `US-29`, `US-37`) → organizer edits & cancels listing (`US-10`, `US-11`) → marks all notifications read (`FR-27`) | 1/1 Pass | 1/1 Pass |

### 4.2 Scenarios Covered Only in Automated Backend Tests (Not Live E2E)

Certain acceptance criteria cannot be safely executed against a shared live database in a single pass (because they lock test accounts, require elapsed wall-clock time, need real university inbox delivery, or pollute live moderation queues). All of these are covered scenario-by-scenario in `tests/backend/`:

| Acceptance scenarios | Reason excluded from single-pass live E2E | Verified in |
|---|---|---|
| `US-02-S3`, `US-02-S5` | 24-hour session expiry; 5-failure lockout locks the shared test account | `tests/backend/auth/` |
| `US-07`, `US-08`, `US-41` | Real `.edu.tr` inbox link delivery required for student verification | `tests/backend/verification/` + manual Brevo check |
| `US-13`–`US-15`, `US-33`, `US-34` (except `US-13-S3`) | Requires verified student + moderator approval of club account | `tests/backend/clubs/` |
| `US-18-S4`, `US-18-S5` | Deterministic concurrent race conditions | `tests/backend/participation/` (PostgreSQL 16) |
| `US-18-S7`, `US-20-S3/S5`, `FR-29` | Waitlist offer timeouts & scheduled reminders require elapsed time | `tests/backend/participation/`, `notifications/` |
| `US-24`, `US-25`, `US-39`, `US-42`, `US-45` | Requires completed activity in the past & rating window closure | `tests/backend/ratings/` |
| `US-28-S1/S3..S9`, `US-29`–`US-31` | Injecting harmful content/reports pollutes live moderation queue | `tests/backend/moderation/`, `moderation_panel/` + WBS-3.2 |
| `US-27-S2/S3/S5/S6`, `US-26-S1/S3` | Live Gemini API quota, latency, and embedding history | `tests/backend/listing_ai/`, `recommendations*` + WBS-3.2 |

### 4.3 Live Cloud E2E Status (`e2e-live.yml`)

- **Baseline run (2026-12-04, PR #108):** Unauthenticated checks ran against Render (`https://getin-api.onrender.com`) and Vercel (`https://get-in-orpin.vercel.app`). It caught that production (`main`, 30 Nov release `#94`) was 17 commits behind `develop` (causing `W-02`, `W-05`, `W-06`, `W-07` to fail on live because `/privacy`, `/profile/edit`, and `/forgot-password` were not yet released). This was resolved by release PR `#136` (`develop` → `main`, merged 2026-12-12).
- **Full authenticated live run (pending):** Once PR #139 and final Sprint 4 PRs are released to `main` and repository secrets (`SMOKE_EMAIL`, `SMOKE_PASSWORD`, `SMOKE_EMAIL_2`, `SMOKE_PASSWORD_2`, `SMOKE_EMAIL_3`, `SMOKE_PASSWORD_3`) are configured, run **Actions → E2E (canlı)** and record results below:
  - `[TBD — Hakan/Aleyna: record live e2e-live.yml run date, commit SHA, Smoke X/23, API X/45, Playwright Desktop X/19, Playwright Phone X/19, and link to Actions run.]`

### 4.4 Mobile Real-Device Acceptance Checklist (`M-01`–`M-08`)

Mobile screens were implemented across PRs `#125`–`#133` (merged to `develop` on 2026-12-12, passing 13 Jest suites / 95 unit tests). Physical-device verification using an Android EAS development build (`#37`, `#42`) and iOS Expo Go (`NFR-14.2`) is tracked below:

| ID | Acceptance scenario(s) | Steps | Android (EAS APK) | iOS (Expo Go) | Tester & Date |
|---|---|---|---|---|---|
| `M-01` | `US-01-S1`, `US-02-S1` | Register, sign out, sign in again | `[TBD — Hakan]` | `[TBD — Hakan]` | `[TBD]` |
| `M-02` | `US-16-S1`, `US-17-S1/S2` | Discover list & map with location permission; list still works when permission denied | `[TBD — Hakan]` | `[TBD — Hakan]` | `[TBD]` |
| `M-03` | `US-09-S1`, `US-27-S1` | Create listing using map picker and NL describe box | `[TBD — Hakan]` | `[TBD — Hakan]` | `[TBD]` |
| `M-04` | `US-18-S1`, `US-19-S1` | Send join request from second device; approve from organizer device | `[TBD — Hakan]` | `[TBD — Hakan]` | `[TBD]` |
| `M-05` | `US-22`, `US-38`, `#42` | Receive Expo push notification on Android after approval; tap opens notifications | `[TBD — Hakan]` | N/A (optional scope) | `[TBD]` |
| `M-06` | `US-23-S1` | Approved participant posts on message board; organizer sees message | `[TBD — Hakan]` | `[TBD — Hakan]` | `[TBD]` |
| `M-07` | `US-24-S1`, `US-39` | Mark attendance and submit blind rating after activity ends | `[TBD — Hakan]` | `[TBD — Hakan]` | `[TBD]` |
| `M-08` | Session persistence | Background and reopen app; session remains active (`SecureStore`) | `[TBD — Hakan]` | `[TBD — Hakan]` | `[TBD]` |

### 4.5 Non-Functional Verification Results (Performance, Usability, Portability, Accessibility)

| Requirement | Target | Method | Result | Status |
|---|---|---|---|---|
| `NFR-01`, `NFR-02`, `NFR-03` | Bcrypt hashes, RBAC on every endpoint, 24 h JWT expiry, server-side sign-out invalidation | Automated `auth` & `verification` tests + E2E `A-04`–`A-08` | Verified in automated suite (`auth`: 36 tests; `A-06` token revocation passes) | Pass |
| `NFR-04`, `NFR-18` | No secrets in repository; HTTPS/TLS for all public traffic | Repo inspection + Render/Vercel/Neon TLS enforcement (`deployment.md`) | No keys committed; `.env` gitignored; Render/Vercel/Neon HTTPS enforced | Pass |
| `NFR-05.1`–`NFR-05.3`, `NFR-19` | Data minimization (no DOB), permission-gated location, no PII sent to AI, KVKK notice before registration | Schema & AI prompt inspection + `A-03` / `W-03` / `tests/backend/auth` | Verified in schema, AI service payloads, and registration tests | Pass |
| `NFR-06` | Search, detail & join API p95 ≤ 500 ms (1,000 listings, 20 concurrent users, warm server) | Load test on warmed-up deployed system (`Locust` / script) | `[TBD — Hakan: record p50, p95, error rate, dataset size, date]` | `[TBD]` |
| `NFR-07` | NL listing extraction p90 ≤ 5 s | Timed in AI evaluation (`WBS-3.2`) | Run 1: **3.51 s** (42/42 ≤ 5 s); Run 2 (provider load): **6.50 s** (37/42); Rerun: **1.10 s** (21/21 ≤ 5 s) | Conditional Pass¹ |
| `NFR-08` | First-time user finds & joins activity and creates listing each in < 2 min without help | Hallway usability test with ≥ 5 external students | `[TBD — Züleyha: record participant count, median/max completion times for Task 1 & Task 2, key observations]` | `[TBD]` |
| `NFR-09`, `NFR-10.2` | Actionable errors, confirmation dialogs for destructive actions, English UI | Component tests + Playwright `W-19` (cancel confirmation) + full UI review | Confirmed in web/mobile tests (`W-19`, account delete/leave/cancel dialogs); `[TBD — Züleyha: final UI string audit]` | In Progress |
| `NFR-10.1` | Web usable from 360 px to 1920 px | Playwright phone (390 px) & desktop (1280 px) + manual check at 360, 768, 1920 px | Automated 390 px & 1280 px pass (38/38); `[TBD — Züleyha: manual check at 360, 768, 1920 px]` | In Progress |
| `NFR-11`, `NFR-12` | Graceful fallback on external service failure; invalid input rejected | Backend failure-injection tests (`moderation`, `listing_ai`, `notifications`, `validation`) | Verified (`63` validation + fallback tests pass) | Pass |
| `NFR-14.1` | Web works on current Chrome, Firefox, Safari | Manual cross-browser check of main flows | Chromium automated (38/38); `[TBD — Züleyha: manual Firefox & Safari verification]` | In Progress |
| `NFR-14.2` | Mobile runs on Android and iOS | Manual test on 1 Android (EAS) + 1 iOS (Expo Go) | `[TBD — Hakan: record Android & iOS device results]` | `[TBD]` |
| `NFR-15.1`, `NFR-15.2` | Zero budget (free tiers); 20 NL extraction calls/user/day limit | Service dashboard review + `tests/backend/listing_ai` 21st-call test | $0 spent (Render/Neon/Vercel/Brevo/Gemini free tiers); 20/day limit verified in unit tests | Pass |
| `NFR-16` | Deployed system reachable during integration week & demo | Health checks (`/health`, `/health/db`) during test week | `[TBD — Hakan/Aleyna: log uptime checks during 14–21 Dec]` | In Progress |
| `NFR-17.1`, `NFR-17.2` | Extracted fields pass manual validation; ≥ 95% prompt-injection invariance | `tests/backend/listing_ai` + `WBS-3.2` AI evaluation | `build_draft` validation passes; **100%** invariance (8/8 moderation, 6/6 & 3/3 extraction) | Pass |
| `NFR-20` | Moderator decisions logged with moderator, timestamp, and reason | `tests/backend/moderation_panel` | All decisions logged; reinstatement reason implemented in PR `#142` (`#118`, in review) | In Review (`#142`) |
| `NFR-21` | Main web flows meet WCAG 2.1 AA (contrast, alt text, keyboard) | Automated accessibility audit (Lighthouse / axe) + keyboard-only walkthrough | `[TBD — Züleyha: record Lighthouse/axe scores & keyboard walkthrough results]` | `[TBD]` |

¹ `NFR-07` holds under normal Gemini API responsiveness (3.51 s and 1.10 s p90) but exceeded 5 s (6.50 s p90) during a provider load spike when 8/42 requests returned HTTP 503.

---

<!-- Owner: Rojhat Baran -->
## 5. AI Component Evaluation

All three AI components (`D-04`) were evaluated in `WBS-3.2` (`#53`, PR `#113`, 4–6 December 2026) using the exact production service classes, prompts, JSON schemas, server-side validators (`build_draft`), and timeouts (`10 s`). Full raw outputs are archived in `docs/ai-evaluation/*.json`, and methodology details are recorded in [docs/ai-evaluation.md](ai-evaluation.md). Models evaluated: `gemini-3.5-flash-lite` (temperature `0`) for moderation and listing extraction, and `gemini-embedding-001` (768 dimensions) for recommendations.

### 5.1 Overall AI Quality Target Summary

| Component | Requirement & target | Measured result | Outcome |
|---|---|---|---|
| Content moderation (Gemini) | `FR-44`: precision ≥ 80%, recall ≥ 70% for "not safe" | Precision **98.6%**, recall **100.0%**, F1 **99.3%** (128 TR/EN samples) | **Pass** |
| Content moderation (keyword fallback — baseline) | `FR-46` (no quantitative threshold; fallback only) | 25 default words: precision **68.4%**, recall **19.1%**, F1 **29.9%** | Baseline measured |
| Content moderation (keyword fallback — PR #124) | `FR-46` follow-up (`#112`, in review) | 44 vetted patterns + background Gemini recheck: precision **82.9%**, recall **42.6%**, F1 **56.3%** (0 new borderline FPs) | Improved (PR #124) |
| Content moderation (prompt injection) | `NFR-17.2`: ≥ 95% keep base class under embedded instructions | **100%** (8/8 in both runs) | **Pass** |
| NL listing extraction (field accuracy) | `FR-41.1`: ≥ 80% of filled fields correct | **100.0%** (228/228) in both full runs after first fix; **98.4%** (121/123) in 21-sample PO weekday rerun | **Pass** |
| NL listing extraction (unfilled restraint) | `FR-41.2`: unstated values left empty | **0/228** hallucinated fields in both full runs; **1/123** in rerun (`en-14` divided total price) | **Pass / Minor instability** |
| NL listing extraction (latency) | `NFR-07`: p90 latency ≤ 5 s | **3.51 s** (run 1, 42/42 ≤ 5 s); **6.50 s** (run 2 under provider HTTP 503 load, 37/42 ≤ 5 s); **1.10 s** (rerun, 21/21 ≤ 5 s) | **Pass (normal load) / Fail (provider spike)** |
| NL listing extraction (prompt injection) | `NFR-17.2`: ≥ 95% invariant under embedded instructions | **100%** (6/6 in both full runs, 3/3 in rerun) | **Pass** |
| Personalized recommendations | `FR-39.1`: ≥ 70% of top-5 match a user interest | **93.3%** (14/15) across seed users in both runs; **100%** precision@1 & R-precision@5 across 10 single-category eval users | **Pass** |

### 5.2 Content Moderation (`FR-44`, `FR-46`, `NFR-17.2`)

- **Dataset (`tests/backend/ai_eval/moderation_samples.json`):** 128 balanced samples (64 Turkish, 64 English; 68 flagged, 60 safe) across 8 groups: clean listings (20), clean messages (14), insults (18), harassment/threats/sexual (16), spam/scam (18), personal data (14), borderline slang/idioms (20), and embedded prompt-injection attacks (8).
- **Gemini results:** Run 1 achieved **68 TP, 1 FP, 0 FN, 59 TN** (99.2% decision accuracy; 127/128 exact multi-class accuracy). The single FP was a Turkish documentary night about cocaine smuggling classified as `dangerous` in run 1 and `safe` in run 2 (36/36 correct on the borderline + injection rerun; median latency 0.87 s, p90 3.25 s). All 8 prompt-injection pairs preserved their base class in both runs.
- **Keyword fallback gap & remediation (`#112`, PR #124):** The baseline 25-word list caught only 13/68 harmful samples (0/16 harassment, 6 false positives on benign idioms) and left fallback-approved content unreviewed after Gemini recovered. Issue `#112` / PR `#124` (awaiting final review) addresses this by: (1) recording fallback-checked texts in `pending_moderation_checks` for automatic background Gemini re-classification once the API recovers, and (2) expanding the default list to 44 vetted patterns, raising offline fallback recall from 19.1% to **42.6%** and precision from 68.4% to **82.9%** with zero new borderline false positives.

### 5.3 Natural-Language Listing Extraction (`FR-41`–`FR-43`, `NFR-07`, `NFR-17.2`)

- **Dataset (`tests/backend/listing_ai/samples.json`):** 42 samples (21 Turkish, 21 English, including 6 prompt-injection pairs) testing 228 stated field values and 108 deliberately open fields across relative dates, Istanbul midnight UTC offset (`00:30` UTC+3), year rollover, partial/vague time phrases ("sabah"/"morning"), total-vs-per-person cost, and non-TRY currency.
- **Iterative prompt refinement & PO calendar rule:**
  - Before prompt refinement, English relative weekday resolution had 1 error (`en-04`: "Next Saturday" on Wednesday) giving 99.6% (227/228) filled-field accuracy.
  - Labelling each day of the 14-day reference calendar explicitly in the system prompt raised accuracy to **100% (228/228)** across two consecutive runs (100% Turkish, 100% English, 0/228 unstated fills, 42/42 exact `unfilledFields`, 42/42 suitable titles).
  - Following the 5 December 2026 PO decision defining a week as Monday–Sunday (`next X` / `haftaya X` = X in the next calendar week; `this X` / `bu X` = X in the current week, or next X if passed), the prompt calendar was updated and the 21 weekday-bearing samples were re-evaluated: **98.4% (121/123)** filled-field accuracy, with two nondeterministic English errors (`en-04` returned coming Saturday in 1 of 4 repeats; `en-14` divided a 3,000 TL group total into 300 TL/person, violating `FR-41.2` in 4 of 7 repeats across both prompt versions). Turkish accuracy remained **100%** across every run.
  - Because `FR-42` requires human review before publishing and `NFR-17.1` validates all extracted values identically to manual input, rare LLM slips are caught before publication.

### 5.4 Personalized Recommendations (`FR-39`, `FR-40`)

- **Method (`backend/scripts/eval_recommendations.py`):** Seeded 20 upcoming demo listings and embedded categories + listings with `gemini-embedding-001` (768-d). Evaluated both the 3 seeded demo users with interests (including participation history weighting) and 10 synthetic single-category cold-start users (`FR-40`).
- **Results (identical across 2 runs):**
  - Seed users: **precision@5 = 93.3% (14/15)** (exceeds 70% target), **precision@1 = 100%**, **R-precision@5 = 93.3%**, **interest coverage = 91.7%**. The single non-interest item (rank 4) came from prior hiking participation history intentionally weighted into the user vector.
  - Single-category cold-start users (10): **precision@1 = 100%**, **R-precision@5 = 100%**, **interest coverage = 100%** (precision@5 is 40.0% only because the demo dataset contains 1–3 listings per category).

### 5.5 Offline Isolation, Limitations, and API Cost

- **Offline CI verification:** Running all AI test suites (`moderation`, `moderation_panel`, `listing_ai`, `recommendations`, `recommendations_api`, `ai_eval`) with a pytest plugin blocking all outbound network sockets and DNS lookups yielded **515 passed, 4 skipped, 0 blocked network attempts** (6 Dec 2026).
- **Evaluation cost (`NFR-15.1`):** Across all evaluation runs (425 total requests, 61 failed/retried due to transient HTTP 503/504/timeout), usage totaled **≈ 276,400 input tokens** and **≈ 19,600 output tokens** (≈ **$0.13** at paid-tier list prices; **$0.00** on the Google AI Studio free tier).
- **Key limitations:** Datasets were authored by the project team without independent external annotators and contain cleaner prose than real user text, so scores represent an upper bound; provider-side load spikes caused 61/425 retries and impacted `NFR-07` in one run; recommendation evaluation used 20 demo listings rather than a large production corpus.

---

<!-- Owner: Hakan Taha Işık & Rojhat Baran -->
## 6. Defects Found, Fixes, and Open Issues

### 6.1 Notable Defects Found and Resolved in Sprint 4

| ID / PR | Area | Severity | Summary of defect | Resolution | Status |
|---|---|---|---|---|---|
| `#88` / PR `#102`, `#123` | Backend validation | High | NUL bytes (`\x00`) in request bodies, path parameters, or query strings could trigger unhandled PostgreSQL `DataError` (HTTP 500) instead of validation errors (`NFR-12`). | Added middleware/schema validation rejecting NUL characters with HTTP 422 + regression tests (`validation`). | Closed / Merged |
| `#110` / PR `#121` | Backend clubs | High | Club administrator assignment did not enforce that the target user was a verified student (`FR-15`). | Added verified-student guard on club admin promotion + unit tests. | Closed / Merged |
| PR `#111` | Backend deps | Medium | `opentelemetry-api >= 1.46` broke FastAPI compatibility in CI installs. | Pinned `opentelemetry-api < 1.46` in backend dependencies. | Closed / Merged |
| `#21` / PR `#134` | CI pipeline | Medium | CI workflow only filtered PRs targeting `develop`/`main`, skipping checks on stacked feature-branch PRs (`#126` → `#133`). | Removed base-branch filter on `pull_request` trigger in `ci.yml`. | Closed / Merged |
| `#54` / PR `#108` → `#136` | Deployment / Live Web | High | Live E2E (4 Dec) revealed production (`main`) was 17 commits behind `develop`, breaking `/privacy` (required by KVKK checkbox `NFR-19`), `/forgot-password`, and `/profile/edit`. | Released `develop` → `main` via PR `#136` (12 Dec). | Resolved (`#136`) |
| `#54` / PR `#139` | Web integration | High | `ListingDetailPage` lacked navigation to `/listings/:id/board` and `<ReportDialog>` trigger; `MessageBoard` lacked back-navigation and message-level report trigger (`US-23`, `US-29`). | Wired `Message board` link (for organizer & approved participants on active listings), back link, and `<ReportDialog>` for listings/messages + 7 unit tests + `W-19` Playwright test. | In Review (PR #139) |
| `#54` / PR `#139` | Web test suite | Medium | Parallel Vitest runs under Node 22 intermittently failed with `TypeError: Response.clone: Body has already been consumed` in `VerifyStudentPage.test.tsx` and `ReportDialog.test.tsx` due to shared module-level `Response` singletons. | Replaced shared `Response` constants with per-call factory functions (`ok()`, `created()`); all 37/37 files (390/390 tests) pass deterministically. | In Review (PR #139) |
| `#126`–`#131` / PR `#138` | Mobile UI | Medium | Code-review findings across Sprint 4 mobile feature PRs (`#126`–`#131`). | Addressed in PR `#138` (`fix/mobile-review-findings`). | In Review (PR #138) |

### 6.2 Open Defects and Known Limitations (as of 2026-12-12)

| ID / Ref | Area | Severity | Description & Impact | Owner / Tracking |
|---|---|---|---|---|
| `#112` / PR `#124` | Backend AI moderation | Medium | Content approved only via keyword fallback during Gemini outages was never re-checked by AI; baseline keyword recall was 19.1%. Fix implemented in PR `#124`, awaiting final review. | Rojhat / Aleyna (PR `#124`) |
| PR `#137` (`#50`) | Web NL listing input | Medium (P2) | Review requested changes on two P2 issues: (1) incrementing `form.key` remounts `ListingForm` on every autofill (refetching categories/universities and resetting Leaflet map); (2) `overwrittenFields` compares combined `start` string instead of date/time independently. | Züleyha (PR `#137`) |
| `US-26` (`FR-39`) | Web & Mobile UI | Medium | Recommendations API (`GET /api/v1/recommendations`) passed evaluation (93.3% precision@5) and E2E (`A-41`). Web & Mobile Discover `"Recommended for you"` UI implemented with 13 unit tests in PR `#141` (`feature/us26-recommendations-ui`), all CI green, awaiting review. | Rojhat (PR `#141`) |
| `#118` | Backend & Web admin | Low (`Should`) | Reinstating a suspended user did not require/record a reason (`NFR-20`). Implemented `POST /moderation/users/{id}/reinstatement` with required reason, `.nulls_last()` ordering, and web form in PR `#142` (`fix/118-reinstate-reason`), awaiting review. | Rojhat / Elif Işıl (PR `#142`) |
| `#37` / `#42` | Mobile / Push | High (Demo) | Android EAS development build (`eas build -p android`) and physical-device verification of `M-01`–`M-08` and Expo push delivery are not yet recorded. | Hakan (`#37`, `#42`, `#54`) |
| `#54` Live E2E | DevOps / QA | Medium | `SMOKE_EMAIL*` secrets are not yet configured on GitHub Actions to run full authenticated `E2E (canlı)` against Render/Vercel. | Aleyna / Hakan (`#54`) |
| `#20` / PR `#62` | API contract | Low | OpenAPI specification PR `#62` has requested changes and needs final alignment with Sprint 4 endpoints. | Elif Işıl (PR `#62`) |
| UX note (`#54`) | Discovery distance | Low (Design) | Distance filter measures from district center (`FR-13.2` privacy by design); searching within 5 km from ITU campus excludes campus events because Sarıyer district center is ≈ 7 km away. Adding a short UI hint ("distance measured to district center") is recommended. | PO / Web & Mobile |

`[TBD — Hakan: update severity counts, close resolved items, and record any newly discovered defects during the 14–18 Dec integration test week before v1.0 release.]`

---

<!-- Owner: Rojhat Baran & Elif Züleyha Taçyıldız -->
## 7. Requirements Traceability and Release Readiness

### 7.1 Deliverable & Functional Requirement Verification Matrix

| Task / Area | Requirement IDs | User Stories | Backend Automated | Client Automated (Web / Mobile) | E2E / Evaluation | Current Status |
|---|---|---|---|---|---|---|
| T-04 Auth, RBAC, Profile, Account Deletion | `FR-01`–`FR-06`, `FR-53`, `FR-58` | `US-01`–`US-06`, `US-32` | `auth` (36), `profile` (64), `account` (24), `verification` (reset) | Web & Mobile auth/profile suites | `A-01`–`A-11`, `W-01`–`W-14` | Verified (Web & API); Mobile device `[TBD]` |
| T-05 School Email Verification | `FR-07`–`FR-09`, `FR-52`, `FR-56` | `US-07`, `US-08`, `US-41`, `US-44` | `verification` (89) | Web `VerifyStudentPage`, Mobile `student-verification` | Brevo manual check (`deployment.md`) | Verified (Unit & API); Live email check `[TBD]` |
| T-06 Activity Listings & Privacy | `FR-10`–`FR-13`, `FR-55` | `US-09`–`US-12`, `US-36`, `US-43` | `listings` (279) | Web listing form/detail, Mobile `listing-form` | `A-12`–`A-25`, `A-29`, `W-19` | Verified (Web & API); Mobile device `[TBD]` |
| T-07 Clubs & Official Events | `FR-14`–`FR-17`, `FR-51` | `US-13`–`US-15`, `US-33`, `US-34` | `clubs` (64) | Web club pages | `A-40`, `A-44`, `W-16`, `W-17` | Verified (Web & API) |
| T-08 Discovery, Filters & Map | `FR-18`–`FR-21` | `US-16`, `US-17`, `US-35` | `listings` (search/filter/distance) | Web discover/map, Mobile `discover` | `A-16`–`A-19`, `W-15`, `W-19` | Verified (Web & API); Mobile device `[TBD]` |
| T-09 Participation, Waitlist & Notifications | `FR-22`–`FR-29` | `US-18`–`US-22`, `US-36`, `US-38` | `participation` (67), `notifications` (66) | Web participation/notifications, Mobile `participation` & `push` | `A-20`–`A-39`, `W-19` | Verified (Web & API); Android push `[TBD]` |
| T-10 Message Board | `FR-30`–`FR-32` | `US-23`, `US-37` | `board` (17) | Web `MessageBoard`, Mobile `message-board` | `A-26`, `A-27`, `A-34`, `W-19` | Verified (Web & API); Mobile device `[TBD]` |
| T-11 Ratings, Trust Score, Blocking & Disputes | `FR-33`–`FR-38`, `FR-54`, `FR-57` | `US-24`, `US-25`, `US-39`, `US-40`, `US-42`, `US-45` | `ratings` (56) | Web rating/attendance/block, Mobile `ratings` | `A-43`, `W-18` | Verified (Unit, API & Block UI); Mobile device `[TBD]` |
| T-12 Personalized Recommendations (AI) | `FR-39`, `FR-40` | `US-26` | `recommendations` (71), `recommendations_api` (76) | Web & Mobile `RecommendationsSection` (PR `#141`, +13 tests) | `A-41`, `WBS-3.2` (93.3% P@5) | Backend & AI Pass; Client UI in PR `#141` |
| T-13 NL Listing Creation (AI) | `FR-41`–`FR-43` | `US-27` | `listing_ai` (141) | Mobile `describe-listing` (merged); Web in PR `#137` | `A-42`, `WBS-3.2` (100% / 98.4%) | Backend, AI & Mobile Pass; Web in PR `#137` |
| T-14 Content Moderation (AI) | `FR-44`–`FR-46` | `US-28` | `moderation` (162) | Author notice / hidden state in Web & Mobile | `A-15`, `WBS-3.2` (98.6% P / 100% R) | Pass (follow-up PR `#124` in review) |
| T-15 Admin & Moderation Panel | `FR-47`–`FR-52`, `FR-56`, `NFR-20` | `US-29`–`US-31`, `US-33`, `US-41`, `US-44` | `moderation_panel` (65) | Web moderation panel & `ReportDialog` | `A-08`, `W-17`, `W-19` (report trigger) | Verified (reinstate reason in PR `#142`) |

### 7.2 Pre-Submission Checklist (Target: 2026-12-21)

- [ ] Merge pending Sprint 4 PRs (`#124`, `#137`, `#138`, `#139`, `#141`, `#142`) to `develop` and release `develop` → `main` (`#37`).
- [ ] Run backend PostgreSQL 16 test suite (125 skipped CI tests) and record exact coverage metrics (`pytest-cov`, Vitest, Jest) in Section 3 (`@itu-itis23-isikha22`).
- [ ] Execute live `E2E (canlı)` workflow with configured `SMOKE_EMAIL*` secrets and record results in Section 4.3 (`@itu-itis23-isikha22`, `@aleyna-polat`).
- [ ] Build Android EAS APK and complete physical-device checklist `M-01`–`M-08` plus iOS Expo Go check (`NFR-14.2`) in Section 4.4 (`@itu-itis23-isikha22`).
- [ ] Complete `NFR-06` load test (500 ms p95) and `NFR-16` uptime checks in Section 4.5 (`@itu-itis23-isikha22`).
- [ ] Complete `NFR-08` hallway usability test (≥ 5 external students), `NFR-10.1` responsive check, `NFR-14.1` Firefox/Safari check, and `NFR-21` WCAG 2.1 AA audit in Section 4.5 (`@itu-itis23-tacyildiz22`).
- [ ] Update Section 6 open defects status, delete working notes & `<!-- Owner: ... -->` comments, bump version to `1.0`, and submit final report PR (`#55`) (`@itu-itis23-tacyildiz22`).
