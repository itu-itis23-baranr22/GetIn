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
| **Submission date** | 2026-12-21 (draft updated 2026-12-24) |
| **Document version** | 0.1 |

**Revision history**

| Version | Date | Changes |
|---|---|---|
| 0.1 | 2026-12-12 | Initial draft on `docs/test-report` (WBS-3.4, #55): report structure, test environment summary, automated test inventory, Sprint 4 local E2E results (Smoke, API, Playwright), full AI component evaluation summary (WBS-3.2, #113 + #124), verified Sprint 4 defects log, and FR/NFR verification traceability. Sections owned by Hakan and Züleyha marked for completion before v1.0. |
| 0.1 | 2026-12-15 | Hakan Taha Işık documented the test strategy, QA04 coverage, QA05 PostgreSQL and migration results, and PR #139 QA review findings. |
| 0.1 | 2026-12-16 | Hakan Taha Işık added the QA07 local NFR-06 benchmark results, diagnostic findings, and deployment limitations. |
| 0.1 | 2026-12-16 | Hakan Taha Işık recorded both local iOS acceptance sessions, the cross-client outcomes, and three provisional UI defects. |
| 0.1 | 2026-12-18 | Hakan Taha Işık recorded the QA08 integration regression, PostgreSQL 16 migration verification, deployment smoke observations, and remaining acceptance work. |
| 0.1 | 2026-12-19 | Hakan Taha Işık recorded the live E2E and live email verification status, the post-QA08 `develop` changes, and the prepared mobile UI fixes. |
| 0.1 | 2026-12-19 | Hakan Taha Işık recorded the iPhone retest of the two mobile UI fixes (PR #155) and the first Android EAS development build (PR #154). |
| 0.1 | 2026-12-24 | Rojhat Baran updated document references to Requirements Specification v1.2 (PR #182, `requirements-spec-v1.2`), added the Sprint 5 release CI inventory (`main@55b28d6`, run `51604923177`), recorded the Sprint 5 production release verification (PR #193, migrations `0017`–`0020`, Render/Vercel recovery) and live `#163` login timing results, and refreshed defect/PR statuses (`#139`, `#150`, `#154`–`#162`, `#172`–`#195`). |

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

This report documents the test strategy, test execution results, code coverage, AI component evaluation, non-functional verification, and defect tracking for **GetIn** (WBS-3.4, `#55`). It verifies the system deliverables defined in the [Project Plan v1.2](ProjectPlan.md) (`D-01` Backend REST API, `D-02` Web Application, `D-03` Mobile Application, `D-04` AI Services, `D-05` API Contract & Cloud Infrastructure, `D-06` Automated Test Suite & CI Pipeline) against the functional requirements (`FR-01`–`FR-60`, 144 numbered requirements: 116 Must, 28 Should) and non-functional requirements (`NFR-01`–`NFR-21`) in the [Requirements Specification v1.2](RequirementsSpec.md) (updated from v1.1 on 24 December 2026 via PR `#182`).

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
| Requirements Specification | 1.2 (PR #182, `requirements-spec-v1.2`) | [docs/RequirementsSpec.md](RequirementsSpec.md) |
| Requirements Analysis | 1.0 (PR #87, merged to `main`, #22 closed) | [docs/RequirementsAnalysis.md](RequirementsAnalysis.md) (`requirements-analysis-v1.0`) |
| Software Design Specification | 1.0 (PR #75, merged to `main`, #38 closed) | [docs/DesignSpec.md](DesignSpec.md) (`design-spec-v1.0`) |
| AI Component Evaluation Report | Final (PR #113) | [docs/ai-evaluation.md](ai-evaluation.md) and `docs/ai-evaluation/*.json` |
| End-to-End Test Catalog & Runbook | Merged (PR #139, updated PR #190) | [tests/e2e/README.md](../tests/e2e/README.md) |
| Cloud Deployment Guide | Current | [docs/deployment.md](deployment.md) |
| CI & Live E2E Workflows | Current | [.github/workflows/ci.yml](../.github/workflows/ci.yml), [.github/workflows/e2e-live.yml](../.github/workflows/e2e-live.yml) |

---

<!-- Owner: Hakan Taha Işık -->
## 2. Test Strategy, Levels, and Environments

### 2.1 Test-First Methodology

The test design for [WBS-3.1 (#23)](https://github.com/itu-itis23-baranr22/GetIn/issues/23) starts with [Requirements Specification v1.1, §3.2](https://github.com/itu-itis23-baranr22/GetIn/blob/13d7782/docs/RequirementsSpec.md#L414) and its [Gherkin appendix](https://github.com/itu-itis23-baranr22/GetIn/tree/13d7782/tests/features). The WBS-3.1 working draft (`docs/test-strategy.md` in the local `GetIn-test-strategy` worktree, reviewed against `develop@50c6944`) records a working Sprint 2 scope of 30 stories and 124 scenarios. The matrix records the assertions found in tests and the gaps in acceptance evidence. Scenario IDs in test names serve as references.

1. **RED.** Before implementing new behavior, add a failing test derived from the expected outcome. Record the requirement or scenario ID, the source revision, the test identifier, and the expected assertion failure.
2. **GREEN.** Implement the behavior and record the passing targeted test on the resulting revision. Verify the relevant negative cases and boundary conditions.
3. **Regression.** After refactoring or integrating related changes, run the affected suite and the release regression set. Cases added to existing behavior provide regression evidence. Historical RED runs without a retained record remain unverified.

### 2.2 Test Levels and Tooling

| Level | Scope and evidence | Tools and execution |
|---|---|---|
| Static and build checks | Syntax, coding rules, formatting, type errors and production build | Ruff, ESLint and Vite in standard CI. The QA04 mobile run also included TypeScript type checking. |
| Unit and component | Business rules, validation, API clients, UI state and error handling | pytest, Vitest with React Testing Library, and Jest with React Native Testing Library. |
| Integration | Request and response contracts, authorization, persisted state, migrations and database-specific behavior | FastAPI TestClient with SQLite in standard CI. Run PostgreSQL 16 row-lock, pgvector, and migration verification separately as described in §3.3. |
| System and E2E | HTTP journeys across the integrated stack and Chromium flows at desktop and phone viewports | Smoke and API runners, Playwright, the local stack, and the manual live E2E workflow. Record revision and environment for each run. |
| Acceptance and non-functional | User-visible outcomes, physical-device behavior, portability, reliability, and latency | Requirements-based scenario checklist and reproducible evidence. AI evaluation and live performance use their own datasets and execution records. |

### 2.3 Test Environments and Data Isolation

| Environment | Use and boundaries |
|---|---|
| GitHub Actions CI | Standard backend checks use SQLite. Web and mobile use their own locked npm dependencies. The standard workflow runs tests without collecting the manual coverage reports in §3. |
| Local QA04 snapshot | Archived develop source, disposable Python environment, npm lockfiles, SQLite and fixture-backed dependencies. No live service was required for the reported automated suite. |
| Local PostgreSQL 16 | A disposable pgvector container bound to loopback, with independent databases for pytest and the empty-schema migration check. PostgreSQL fixtures may create and drop their own schemas. |
| Local E2E stack | Seeded organizer and participant accounts, unique fixture data and test-owned cleanup. The historical #139 stack and its run are documented in §4.1. |
| Local mobile device and cross-client acceptance | On 16 December 2026, Hakan Taha Işık manually tested source `b45c447` on an iPhone 16 Pro Max with iOS 18.7.8 and Expo Go. The second session also used the GetIn web client on a Mac. Both sessions used isolated local Docker, FastAPI, and PostgreSQL 16. The execution record consists of the tester’s manual checks and reported message timings (§4.4). |
| Cloud and Android acceptance | Use designated accounts and record the environment, build, device and OS for each authorized run. Android build and device evidence and cloud integration acceptance remain pending. Use a separate test environment for load verification. |

Use synthetic identities and data, deterministic clocks and service doubles for Gemini, email and push in automated runs. Keep test data and credentials out of reports and source control. Suites that mutate shared account state require separate test accounts or coordinated execution, and cleanup must report failures.

### 2.4 Review, Acceptance, and Coverage Criteria

- **Entry and review.** Identify the acceptance scenario, changed behavior, responsible reviewer and test environment. The reviewer verifies explicit assertions, test data and cleanup. The active [develop ruleset](https://github.com/itu-itis23-baranr22/GetIn/rules/25894843) requires the backend, web and mobile CI checks. PostgreSQL verification is separate from these checks.
- **Automated coverage.** The Project Plan (§1.4) specifies at least **70% backend coverage**. This report evaluates the target using line coverage and reports branches separately. No numeric target is specified for web or mobile. Coverage supports regression analysis and acceptance is assessed through scenario outcomes.
- **Exit and acceptance.** Critical tests and the relevant acceptance assertions must pass on the stated revision and environment. Record failures, skips, unexecuted cases and outstanding defect severity. Device, live E2E and performance outcomes require evidence from those environments before being marked as passed.

---

<!-- Owner: Hakan Taha Işık -->
## 3. Automated Test Execution and Code Coverage

### 3.1 Automated Test Suite Summary

The historical coverage baseline is **QA04, 15 December 2026**, run locally on the isolated `develop` snapshot `b45c4478e52b8210ab645f0b6864ab1c0ee96f62`. The host was macOS on Apple Silicon with Python 3.12.0 and Node 22.23.5. Backend Ruff lint and format checks passed. Web clean installation, lint, coverage tests and build passed. Mobile clean installation, lint, type checking and coverage tests passed.

| Component | Modules / suites | Collected | Passed | Skipped | Failed | Line coverage | Branch coverage |
|---|---:|---:|---:|---:|---:|---:|---:|
| Backend, pytest + pytest-cov | 22 | 1,411 | 1,286 | 125 | 0 | 97.98% | 92.45% |
| Web, Vitest + V8 | 37 | 416 | 416 | 0 | 0 | 95.45% | 90.15% |
| Mobile, Jest, source-only | 13 | 100 | 100 | 0 | 0 | 91.19% | 77.71% |
| **Total** | **72** | **1,927** | **1,802** | **125** | **0** | — | — |

The 125 skips were PostgreSQL-dependent cases. See §3.3 for the separate PostgreSQL result. The default Jest run also passed 100 tests and measured **91.61% line and 77.96% branch coverage**. Both mobile runs exercised the same suites, so the total counts them once. Coverage percentages use platform-specific denominators.

**Historical CI baseline, 12 December 2026.** The `develop` + PR #139 [CI run](https://github.com/itu-itis23-baranr22/GetIn/actions/runs/48991650040) recorded backend 1,281 passed and 125 skipped (1,406 collected), web 390 passed (37 files) and mobile 95 passed (13 suites), for 1,766 passed and 125 skipped (1,891 collected), with zero failures. The historical local E2E results are retained in §4.1.

### 3.2 Backend Test Breakdown by Domain Module

The 15 December QA04 run collected 1,411 tests across 22 backend modules. The table maps the collected inventory to its primary requirements and stories.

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
| `moderation_panel` | 70 | `FR-47`–`FR-51`, `NFR-20` reports, queue, suspensions, audit logs (`US-29`–`US-31`, `US-33`) |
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
| **Total** | **1,411** | Coverage of specific acceptance scenarios is reported in §4 and §7. |

### 3.3 PostgreSQL 16 Concurrency and Migration Run

On **15 December 2026**, QA05 ran the complete backend suite from archived `develop` revision `b45c4478e52b8210ab645f0b6864ab1c0ee96f62`. The `pgvector/pgvector:pg16` container ran PostgreSQL **16.16** on a loopback-only port. The run verified the server version and database identity. The archived environment record lists Docker version `29.4.1`. A local check on 16 December identified Docker Desktop **4.71.0**, Docker CLI **29.4.1**, and Docker Engine **29.4.1**. The suite pointed `TEST_DATABASE_URL` to the dedicated `qa05_tests` database. Tests that normally use SQLite retained their SQLite fixtures. Both databases were confined to the disposable container.

| Verification | Passed | Failed / errors | Skipped | Result |
|---|---:|---:|---:|---|
| Full backend pytest suite with PostgreSQL enabled | **1,411** | **0** | **0** | 93.20 s |
| Cases skipped in QA04, matched by JUnit case identity | **125** | **0** | **0** | Account 3, clubs 9, listings 95, recommendations API 3, validation 15 |
| Alembic upgrade in the separate, initially empty `qa05_migrations` database | **15 upgrade steps** | **0** | — | `alembic heads`, `alembic current --verbose` and `alembic_version` agreed on the single head `0015_push_deliveries`. The database also reported pgvector 1.0.0. |

The PostgreSQL test command was `python -m pytest tests/backend -q -rs --junitxml=pg16-results.xml`. The PostgreSQL suite and migration check are separate observations from the QA04 coverage baseline. The disposable container was stopped after verification. The local QA05 evidence archive retains the PostgreSQL environment record, JUnit output, pytest log, and Alembic history, upgrade and current-revision logs.

**Combined automated test inventory for `b45c447` (15 December 2026).** This inventory combines the QA05 backend result with the QA04 web and mobile results from the same source commit. The QA05 backend result replaces the QA04 backend count in this inventory, including the 125 previously skipped cases matched by JUnit case identity. It summarizes separate executions. The coverage figures in §§3.1 and 3.4 remain those measured by QA04.

| Component | Passed | Failed | Outstanding skipped |
|---|---:|---:|---:|
| Backend (QA05) | 1,411 | 0 | 0 |
| Web (QA04) | 416 | 0 | 0 |
| Mobile (QA04) | 100 | 0 | 0 |
| **Total** | **1,927** | **0** | **0** |

### 3.4 Code Coverage Analysis

- **Backend.** The QA04 command was `python -m pytest tests/backend -q --cov --cov-config=backend/pyproject.toml --cov-report=term-missing --cov-report=xml --cov-report=html`. Pytest-cov measured `backend/app` with branch tracking enabled and emitted terminal, XML and HTML reports. Coverage XML records **5,958/6,081 lines (97.98%)** and **1,139/1,232 branches (92.45%)**. The run exceeded the **70% backend line-coverage target**. Lower-coverage modules include `core/database.py` (63.64% lines) and `services/jobs.py` (68.42% lines, 66.67% branches), where connection lifecycle and background-job failure paths warrant further tests.
- **Web.** Running `npm run test:coverage` with the checked-in Vitest V8 configuration recorded **95.45% lines and 90.15% branches**. `LocationPicker.tsx` and `DiscoverMap.tsx` had zero line coverage in this run. Browser coverage for map interactions is tracked separately.
- **Mobile.** The default `npm test -- --coverage` instrumented set includes test helpers and fixtures. The additional source-only run used `--collectCoverageFrom='src/**/*.{ts,tsx}'` and recorded **91.19% lines and 77.71% branches**. The privacy route had zero line coverage in the source-only report. A Jest run does not establish physical-device or operating-system acceptance.
- **Evidence.** The local QA04 archive `qa04-b45c447` retains pytest JUnit and coverage XML, terminal logs, backend HTML, web LCOV/HTML, and both Jest LCOV, Clover XML and HTML reports. `SHA256SUMS.txt` records their verified hashes. Coverage figures above come from QA04. The PostgreSQL run in §3.3 is a separate execution.

### 3.5 Final integration regression on develop (QA08, 18 December 2026)

The regression ran on the isolated source snapshot `dff88a365cb4ea077a62a27c8ea293d2196311da`. Backend pytest ran under Python 3.12 with `TEST_DATABASE_URL` pointing to a disposable loopback PostgreSQL **16.16** test database. Tests with SQLite fixtures retained them. Web and mobile used clean npm lockfile installs and Node **22.23.5**. The following results are from QA08. The QA04 coverage and QA05 PostgreSQL results above retain their original revisions and dates.

| Suite | Collected | Passed | Failed | Skipped | Line coverage | Branch coverage |
|---|---:|---:|---:|---:|---:|---:|
| Backend pytest with PostgreSQL enabled | 1,497 | 1,497 | 0 | 0 | 97.91% | 92.31% |
| Web Vitest / V8 (38 files) | 462 | 462 | 0 | 0 | 95.50% | 90.78% |
| Mobile Jest, source-only (14 suites) | 106 | 106 | 0 | 0 | 91.26% | 77.95% |
| **Total across suites** | **2,065** | **2,065** | **0** | **0** | — | — |

Backend coverage tracked `backend/app` with branch measurement enabled. Coverage XML recorded 6,272/6,406 lines and 1,237/1,340 branches. Line coverage exceeded the 70% backend target. The second Jest run used default instrumentation and measured 91.68% lines and 78.19% branches. Both Jest runs exercised the same 106 tests and the total counts them once. Backend Ruff, web lint and production build, and mobile lint and TypeScript checks passed.

**PostgreSQL migration verification.** On an empty database, all 16 migration steps applied and Alembic and the database reported `0016_moderation_recheck` as the single head. A second database upgraded from `0015_push_deliveries` to `0016_moderation_recheck` with synthetic legacy moderation records. The check verified the pending moderation table, legacy-source normalization to `gemini` and `keyword_fallback`, preservation of the report source, and retention of a custom keyword. Both migration databases were separate from the pytest database. The local evidence archive `GetIn-QA-evidence/2026-12-18/qa08-dff88a3` retains the test, coverage, migration and smoke records.

### 3.6 Sprint 5 Release CI Inventory (`main@55b28d6`, 24 December 2026)

Following Sprint 5 backend, web, and mobile additions (`#150`–`#162`, `#163`–`#171`, `#172`–`#192`), release [PR #193](https://github.com/itu-itis23-baranr22/GetIn/pull/193) merged `develop@4fa57f9` into `main@55b28d6`. GitHub Actions [CI run `51604923177`](https://github.com/itu-itis23-baranr22/GetIn/actions/runs/51604923177) passed all checks on `main@55b28d6`:

| Suite (CI run `51604923177`) | Suites / files | Collected | Passed | Skipped | Failed | Notes |
|---|---:|---:|---:|---:|---:|---|
| Backend (`ruff + pytest`, SQLite CI) | 23 modules | 1,753 | 1,595 | 158 | 0 | 158 PostgreSQL-gated tests; Ruff clean |
| Web (`lint + test + build`, Vitest) | 44 files | 571 | 571 | 0 | 0 | ESLint + Vite production build clean |
| Mobile (`lint + test`, Jest) | 17 suites | 125 | 125 | 0 | 0 | ESLint clean; Sprint 5 mobile [PR #195](https://github.com/itu-itis23-baranr22/GetIn/pull/195) (merged to `develop@9206f96`) raises this to 147 passing tests (`CI run 51606908772`) |
| **Total on `main@55b28d6`** | **84** | **2,449** | **2,291** | **158** | **0** | Coverage measurements remain anchored to QA04/QA08 above |

Before merging [PR #193](https://github.com/itu-itis23-baranr22/GetIn/pull/193), local verification on `develop@4fa57f9` upgraded a PostgreSQL 16 database seeded from `main` cleanly from migration `0016` through `0020_user_photos` (`0017_more_categories`, `0018_min_participants`, `0019_moderator_board_access`, `0020_user_photos`) with unchanged row counts and clean `alembic check`, and passed local E2E (Smoke 23/23, API scenarios 45/45, Playwright desktop and phone 38/38).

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
| **Total local E2E run** | **Full Sprint 4 web + API stack** | **106** | **106** | **0** | **0** | **Total 5 listings/run (uses the organiser’s full FR-55 daily quota)** |

The pass counts below are the recorded runner outcomes for this local execution. See §6.4 for the outstanding PR #139 assertions, isolation and cleanup findings.

#### API E2E Scenario Coverage Summary (`A-01`–`A-44`)

| Group | Scenarios | Behavior exercised | Local runner result |
|---|---|---|---|
| Auth, RBAC & Profile | `A-01`–`A-11` | Registration rules (`US-01-S2/S3/S4`), case-insensitive sign-in & token revocation on sign-out (`US-02-S1/S2/S4/S6`), unauthenticated & non-moderator 401/403 (`US-03-S2/S3`), profile/interests validation & public profile privacy (`US-04-S1/S2/S3`, `US-05-S1`) | 11/11 Pass |
| Listing Validation | `A-12`–`A-14` | Past start time (`US-09-S2`), capacity < 2 (`US-09-S3`), missing required fields (`US-09-S4`) | 3/3 Pass |
| Journey A — Approval-Required Lifecycle | `A-15`–`A-29` | Publish (`US-09-S1`, `US-28-S2`), discover/filter/distance/keyword (`US-16-S1/S2/S3`, `US-35-S1/S2`), self-join/edit authorization (`US-18-S3`, `US-03-S1`), join request & exact-location privacy before/after approval (`US-18-S1/S2`, `US-12-S1/S2`, `US-19-S1`), edit notification (`US-10-S1`), message board access & delete (`US-23-S1/S2`, `US-37-S1`), rejection (`US-19-S2`, `US-18-S6`), cancellation notification (`US-11-S1`) | 15/15 Pass |
| Journey B — Open Listing & Waitlist | `A-30`–`A-36` | Open instant approval (`US-36-S2`), full waitlist (`US-36-S3`, `US-20-S1`), leave & exact-location re-hiding (`US-21-S1`, `US-12-S5`), waitlist offer & accept (`US-20-S2`), organizer message delete (`US-37-S2/S3`), remove participant & re-offer (`US-19-S5`), penalty-free offer decline (`US-20-S4`) | 7/7 Pass |
| Notifications, Clubs, AI & Blocking | `A-37`–`A-44` | Push preferences & token register/delete (`US-38`, `US-22`), mark notifications read (`FR-27`), unverified club guard (`US-13-S3`), recommendations endpoint (`US-26-S2`), NL extraction fallback/response (`US-27-S1/S4`), user block/unblock with visibility & join enforcement (`US-40`), club list response shape and search HTTP success (`FR-17`, filtered results unverified) | 8/8 Pass |

#### Web Playwright Scenario Coverage Summary (`W-01`–`W-19`, Desktop & Phone)

| Group | Scenarios | Flows exercised in Chromium | Desktop runner result | Phone runner result |
|---|---|---|---|---|
| Public auth, guards & theme | `W-01`–`W-09` | Landing navigation, protected-route redirect (`US-03-S3`), client-side register validation (`US-01-S3/S4`), sign-in error (`US-02-S2`), forgot/reset password (`US-32`), privacy notice & 404, theme persistence, SPA deep-link reload | 9/9 Pass | 9/9 Pass |
| Authenticated profile & privacy | `W-10`–`W-14` | Sign-in return-to-protected-route & sign-out (`US-02-S1/S6`), uppercase email sign-in (`US-02-S4`), profile edit & restore (`US-04-S2`), public profile without email (`US-05-S1`), unknown profile error | 5/5 Pass | 5/5 Pass |
| Sprint 4 Discovery, Clubs, Guards & Blocking | `W-15`–`W-18` | Discover filters + Leaflet map interaction (`US-16`, `US-17`, `US-35`), clubs list/search & unknown-club 404 (`FR-17`), account-dependent `/moderation` and `/clubs/new` guard checks (`US-03-S2`, `US-13-S3`, see §6.4), block & unblock user via UI (`US-40`) | 4/4 Pass | 4/4 Pass |
| Full 2-User Activity Lifecycle | `W-19` | Organizer creates listing with Leaflet map click (`US-09`) → participant discovers & sees district-only privacy (`US-12-S1`) → sends join request (`US-18`) → checks `My requests` (`Waiting for approval`) → blocked from message board (`US-23-S2`) → organizer gets notification & approves (`US-19`, `US-22`) → participant unlocks exact meeting point (`US-12-S2`), posts/deletes on message board and verifies report trigger visibility (`US-23`, `US-29`, `US-37`) → organizer edits title and cancels listing (`US-10`, `US-11`) → marks all notifications read (`FR-27`). Report submission and the `US-10-S1` time/location change and notification are outside W-19’s assertions. | 1/1 Pass | 1/1 Pass |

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
- **Full authenticated live run (pending):** Once the PR #139 findings in §6.4 are addressed, the relevant Sprint 4 changes are released to `main`, and repository secrets (`SMOKE_EMAIL`, `SMOKE_PASSWORD`, `SMOKE_EMAIL_2`, `SMOKE_PASSWORD_2`, `SMOKE_EMAIL_3`, `SMOKE_PASSWORD_3`) are configured, run **Actions → E2E (canlı)** and record results below:
  - **Status on 19 December 2026: not executed.** The most recent `e2e-live.yml` run in GitHub Actions dates from 9 December and failed. No authenticated live run has been recorded since. Two preconditions block a new run: the Render API returned HTTP 502 in QA08 (below), and PR #139 still has merge conflicts with `develop` and open review findings (§6.4). This report claims no live Smoke, API or Playwright result beyond the 4 December baseline above.

#### QA08 release health observations and authenticated acceptance plan

[Release #149](https://github.com/itu-itis23-baranr22/GetIn/pull/149) merged to `main@366da83` on 16 December. It includes the recommendations UI, club fixes, OpenAPI contract and moderation recheck migration. The message-board fix [#147](https://github.com/itu-itis23-baranr22/GetIn/pull/147) is present on `develop@dff88a3`, after that release. The repository commits identify release content. Confirmation of the actual Render and Vercel deployment revisions is pending.

On 18 December 2026 at 19:03 UTC, the public web root returned HTTP 200 to HEAD. The Render API returned HTTP 502 for GET `/health` and GET `/health/db`, including one recheck. Deployed backend health therefore remains unresolved. These requests tested public reachability. Authenticated live E2E and production migration execution remain unverified.

1. Confirm that the backend health endpoints recover and that the Render service and Vercel production alias point to the intended deployment IDs and source SHAs. Verify the release contents, the expected API origin and CORS configuration, and the backend migration revision using provider metadata and existing logs.
2. Reconcile and merge PR #139, run its revised tests locally on the integrated revision, and verify a deployment that contains the required web and API changes. Fix the shared-account, cleanup, quota, and assertion findings in §6.4 before an authenticated run.
3. Provision dedicated synthetic organizer and participant accounts. Use disjoint account sets for concurrent jobs or serialize the jobs and workflow runs. Validate roles, verification state, current block state and required seeded catalog data. Confirm spare listing capacity before retrying. Smoke, API, desktop and phone scenarios can consume all five organizer creation slots per Istanbul day, including cancelled listings.
4. Limit mutations to run-owned fixtures. Record created resource IDs and verify status and final state after each cleanup. Record the workflow SHA, separate API and web deployment SHAs, failures and skips by scenario, and cleanup failures. Count critical cases as accepted when their assertions pass. Record physical-device and deployed performance evidence independently.

The workflow's `read_only` option still allows authentication-related POSTs through Smoke and public browser scenarios. The QA08 public checks used only the two health GETs and the web-root HEAD.

#### Sprint 5 production deployment verification (24 December 2026, PR #193)

On **24 December 2026**, after creating Neon production backup branch `backup-pre-sprint5-2026-12-24` and setting `PUBLIC_API_URL=https://getin-api.onrender.com` on Render, [PR #193](https://github.com/itu-itis23-baranr22/GetIn/pull/193) merged `develop@4fa57f9` into `main@55b28d6` (merge commit).

- **Render (`main - getin-api`):** Auto-deploy `dep-dcmioh7b9u1s73cvlie0` completed at `14:30:46Z`, resolving the 18 December HTTP 502 observation.
- **Vercel:** Production deployment for `55b28d6` completed (`https://get-in-orpin.vercel.app` HTTP 200).
- **Live API & schema verification (`https://getin-api.onrender.com`):** `GET /health/db` returned `200 {"status":"ok","database":"reachable"}`, `GET /api/v1/categories` returned **18** categories (up from 10; migration `0017`), `GET /api/v1/listings` returned `200` with `minParticipants` present (migration `0018`), and `/openapi.json` exposed 66 paths including `/api/v1/users/me/photo` (`0020`) and `/api/v1/moderation/cases/{case_id}/board` (`0019`).
- **Live web manual smoke:** Verified 18 categories, *My activities*, notification tabs, embedded message board, and profile photo upload on `https://get-in-orpin.vercel.app`.
- **Authenticated `e2e-live.yml` status:** Still not executed as a GitHub Actions workflow run; remains open in §7.2.

### 4.4 Mobile Real-Device Acceptance Checklist (`M-01`–`M-08`)

Mobile screens were implemented across PRs `#125`–`#133` (merged to `develop` on 2026-12-12, passing 13 Jest suites / 95 unit tests).

On **16 December 2026**, **Hakan Taha Işık** manually tested source `b45c447` on an **iPhone 16 Pro Max** running **iOS 18.7.8** with **Expo Go**, against isolated local Docker, FastAPI, and PostgreSQL 16. The tester reported **12/12 checks passed** across `M-01`, `M-02`, and `M-08`, with zero reported failures.

In the second session, the tester used the same iPhone and a Mac web client for `M-03`, `M-04`, `M-06`, and `M-07`. The cross-client results apply to this iPhone/Mac pairing on the local stack. Android EAS acceptance (`M-01`–`M-08`, `#37` and `#42`), mobile cloud integration, and flows between two physical mobile devices remain pending. `M-05` is N/A for the required iOS scope.

**Android build status (19 December 2026).** The EAS configuration in [#154](https://github.com/itu-itis23-baranr22/GetIn/pull/154) (Expo project `@getin-itu/getin`, Android application ID `edu.itu.getin`, FCM V1 credentials and Firebase app config stored in EAS) produced Android development build `2b9ed2fc-540f-4670-b426-5a5958831fb4` from commit `a4c2c83`. The build completed. It has not yet been installed on an emulator or a physical Android device, so no Android result is recorded in the table below. The Google Maps Android key is not configured in this build.

| ID | Acceptance scenario(s) | Steps | Android (EAS APK) | iOS (Expo Go) | Tester & Date |
|---|---|---|---|---|---|
| `M-01` | `US-01-S1`, `US-02-S1` | Register, sign out, and sign in again | Pending | **PASS (5/5)**. Registration screen, registration, authenticated session, sign-out, and sign-in. | Hakan Taha Işık, 2026-12-16 |
| `M-02` | `US-16-S1`, `US-17-S1/S2` | Discover results and use map and location controls | Pending | **PASS (5/5)**. Listing search, map with location permission, 10 km distance filter, list access with permission denied, and manual map point selection. | Hakan Taha Işık, 2026-12-16 |
| `M-03` | `US-09-S1`, `US-27-S1` | Create a listing manually and exercise AI-assisted input | Pending | **PARTIAL PASS (7 pass, 1 blocked)**. The form, map pin and meeting point, publish action, details, published listing on Mac web, and manual fallback passed. Live Gemini extraction was blocked because the local key was not configured. | Hakan Taha Işık, 2026-12-16 |
| `M-04` | `US-18-S1`, `US-19-S1` | Submit and approve join requests in both iPhone/Mac directions | Pending | **PASS (8/8)**. Mac-to-iPhone request and message visibility, approval, status, and in-app notification passed. The reverse request, approval status, and in-app notification also passed. | Hakan Taha Işık, 2026-12-16 |
| `M-05` | `US-22`, `US-38`, `#42` | Receive Expo push notification on Android after approval; tap opens notifications | Pending | N/A (Android push scenario) | — |
| `M-06` | `US-23-S1` | Exchange messages between the iPhone and Mac web clients | Pending | **PASS (4/4) for delivery**. All four manually timed messages arrived within 10 s. The separate UI and navigation defects remain open (§6.5). | Hakan Taha Işık, 2026-12-16 |
| `M-07` | `US-24-S1`, `US-39` | Record attendance and submit blind ratings across iPhone and Mac | Pending | **PASS (10/10)**. Attendance and rated status persisted, duplicate rating was prevented, and the received individual score and rater identity stayed hidden in the tested client interfaces. | Hakan Taha Işık, 2026-12-16 |
| `M-08` | Session persistence | Resume or relaunch the app and verify the session | Pending | **PASS (2/2)**. Session restored after background/resume and after a full close and relaunch. | Hakan Taha Işık, 2026-12-16 |

#### Manual session inventory and timing notes

| Session | Planned checks | Pass | Fail | Blocked |
|---|---:|---:|---:|---:|
| Session 1 (`M-01`, `M-02`, `M-08`) | 12 | 12 | 0 | 0 |
| Session 2 (`M-03`, `M-04`, `M-06`, `M-07`) | 30 | 29 | 0 | 1 |
| **Combined** | **42** | **41** | **0** | **1** |

Six iOS scenarios fully passed, one partially passed, and `M-05` was N/A. The separate UI observations in §6.5 remain open. The Gemini configuration gap is recorded as an environment prerequisite. The `M-04` notification checks cover in-app notifications. Android remote push delivery remains pending.

For `M-06`, the tester manually reported Mac-to-iPhone delivery times of **7.00 s**, **5.80 s**, and **6.70 s**, and an iPhone-to-Mac reply time of **6.00 s**. All four samples met the 10-second target. The minimum was **5.80 s**, the maximum **7.00 s**, the mean **6.375 s** (**6.38 s** rounded), and the Mac-to-iPhone mean **6.50 s**. The protocol specified no manual refresh. These timings come from the tester’s manual observations.

The local evidence directory `GetIn-mobile-acceptance-evidence/` retains the first session record and the second session checklist and observations.

### 4.5 Non-Functional Verification Results (Performance, Usability, Portability, Accessibility)

| Requirement | Target | Method | Result | Status |
|---|---|---|---|---|
| `NFR-01`, `NFR-02`, `NFR-03` | Bcrypt hashes (OWASP minimum cost ≥ 10), RBAC on every endpoint, 24 h JWT expiry, server-side sign-out invalidation | Automated `auth` & `verification` tests + E2E `A-04`–`A-08` + live `#163` login timing | Verified in automated suite (`auth`, `A-06` token revocation). Lowering `BCRYPT_ROUNDS` 12→10 (`#163`, PR `#173`) reduced warm live wrong-password latency on Render from **1.9–3.6 s** to **0.49–0.98 s** sequential (4/5 at 0.49–0.50 s) and from **5.6–7.5 s** to **1.10–2.70 s** for 4 parallel attempts while preserving `FR-02.3` lockout and `FR-02.4` timing parity (`#163` closed 24 Dec). | Pass |
| `NFR-04`, `NFR-18` | No secrets in repository; HTTPS/TLS for all public traffic | Repo inspection + Render/Vercel/Neon TLS enforcement (`deployment.md`) | No keys committed; `.env` gitignored; Render/Vercel/Neon HTTPS enforced | Pass |
| `NFR-05.1`–`NFR-05.3`, `NFR-19` | Data minimization (no DOB), permission-gated location, no PII sent to AI, KVKK notice before registration | Schema & AI prompt inspection + `A-03` / `W-03` / `tests/backend/auth` | Verified in schema, AI service payloads, and registration tests | Pass |
| `NFR-06` | At least 95% of search, detail, and join requests respond within 500 ms with 1,000 listings and 20 simultaneous users on a warmed deployment | k6 local baseline. Warmed deployed environment acceptance test pending | **7,500/7,500** expected responses within 500 ms across three local repeats. See the QA07 results below. | Local benchmark: **PASS**. Deployed environment acceptance: **Pending**. |
| `NFR-07` | NL listing extraction p90 ≤ 5 s | Timed in AI evaluation (`WBS-3.2`) | Run 1: **3.51 s** (42/42 ≤ 5 s); Run 2 (provider load): **6.50 s** (37/42); Rerun: **1.10 s** (21/21 ≤ 5 s) | Conditional Pass¹ |
| `NFR-08` | First-time user finds & joins activity and creates listing each in < 2 min without help | Hallway usability test with ≥ 5 external students | `[TBD — Züleyha: record participant count, median/max completion times for Task 1 & Task 2, key observations]` | `[TBD]` |
| `NFR-09`, `NFR-10.2` | Actionable errors, confirmation dialogs for destructive actions, English UI | Component tests + Playwright `W-19` (cancel confirmation) + full UI review | Confirmed in web/mobile tests (`W-19`, account delete/leave/cancel dialogs); `[TBD — Züleyha: final UI string audit]` | In Progress |
| `NFR-10.1` | Web usable from 360 px to 1920 px | Playwright phone (390 px) & desktop (1280 px) + manual check at 360, 768, 1920 px | Automated 390 px & 1280 px pass (38/38); `[TBD — Züleyha: manual check at 360, 768, 1920 px]` | In Progress |
| `NFR-11`, `NFR-12` | Graceful fallback on external service failure; invalid input rejected | Backend failure-injection tests (`moderation`, `listing_ai`, `notifications`, `validation`) | Verified (`63` validation + fallback tests pass) | Pass |
| `NFR-14.1` | Web works on current Chrome, Firefox, Safari | Manual cross-browser check of main flows | Chromium automated (38/38); `[TBD — Züleyha: manual Firefox & Safari verification]` | In Progress |
| `NFR-14.2` | Mobile runs on Android and iOS | Physical-device checks on Android (EAS) and iOS (Expo Go) | Partial local iOS evidence on iPhone 16 Pro Max with iOS 18.7.8. Two sessions recorded 41/42 planned checks passed, zero failures, and one blocked live Gemini check. Six scenarios fully passed and one partially passed (§4.4). | Overall acceptance pending. Android and mobile cloud integration remain pending. |
| `NFR-15.1`, `NFR-15.2` | Zero budget (free tiers); 20 NL extraction calls/user/day limit | Service dashboard review + `tests/backend/listing_ai` 21st-call test | $0 spent (Render/Neon/Vercel/Brevo/Gemini free tiers); 20/day limit verified in unit tests | Pass |
| `NFR-16` | Deployed system reachable during integration week & demo | Health checks (`/health`, `/health/db`) during test week | QA08 on 18 Dec observed HTTP 502 on Render API (§4.3). Recovered and verified on 24 Dec after PR `#193` (`main@55b28d6`): Render `/health` (0.08–0.12 s), `/health/db` (`200 OK`), and Vercel web root (`200 OK`) all healthy. Continuous multi-day uptime log remains pending. | Live healthy (24 Dec); continuous uptime log pending |
| `NFR-17.1`, `NFR-17.2` | Extracted fields pass manual validation; ≥ 95% prompt-injection invariance | `tests/backend/listing_ai` + `WBS-3.2` AI evaluation | `build_draft` validation passes; **100%** invariance (8/8 moderation, 6/6 & 3/3 extraction) | Pass |
| `NFR-20` | Moderator decisions logged with moderator, timestamp, and reason | `tests/backend/moderation_panel` | The moderation tests cover decision logging. [PR #142](https://github.com/itu-itis23-baranr22/GetIn/pull/142) requires and records a reinstatement reason. | Merged to `develop` on 13 December. [Issue #118](https://github.com/itu-itis23-baranr22/GetIn/issues/118) closed. |
| `NFR-21` | Main web flows meet WCAG 2.1 AA (contrast, alt text, keyboard) | Automated accessibility audit (Lighthouse / axe) + keyboard-only walkthrough | `[TBD — Züleyha: record Lighthouse/axe scores & keyboard walkthrough results]` | `[TBD]` |

¹ `NFR-07` holds under normal Gemini API responsiveness (3.51 s and 1.10 s p90) but exceeded 5 s (6.50 s p90) during a provider load spike when 8/42 requests returned HTTP 503.

#### NFR-06 local performance baseline (QA07)

**Local benchmark: PASS.** Final NFR-06 acceptance remains pending a warmed deployment test.

Executed on 16 December 2026 UTC from source `b45c4478e52b8210ab645f0b6864ab1c0ee96f62`. The host was macOS 15.7.4 on Apple M3 with 8 logical CPUs and 16 GiB RAM. Docker Desktop allocated 8 CPUs and 7.65 GiB RAM to its Linux VM. PostgreSQL 16.16 with pgvector 1.0.0 ran in a disposable loopback-only container at migration `0015_push_deliveries`. FastAPI ran with one Uvicorn worker and k6 v2.4.0 ran on the same host.

Each independent repeat recreated the same dataset in a fresh database. It contained 850 open and 150 full, discoverable listings across eight categories and five Istanbul districts, with 20 benchmark participants. Seed 2106 used the UTC anchor 2026-12-16T00:00:00. Login and read warm-up occurred before the timed window. The warm-up included successful requests in the minute preceding the workload. Each repeat observed 20 overlapping VU lifetimes.

Latency uses client wall time over completed workload attempts. Error rate includes wrong status, body assertion failures and transport failures. The on-time column counts expected status and expected body within 500 ms over all attempts. Throughput uses each repeat’s workload window.

| Repeat | Operation | Attempts | Successful | p50 / p95 / p99 (ms) | Requests/s | Error rate | HTTP statuses | Timeouts / network errors | Expected within 500 ms |
|---|---|---:|---:|---:|---:|---:|---|---:|---:|
| 1 | Listing search | 1,000 | 1,000 | 193.00 / 296.15 / 343.02 | 47.23 | 0.00% | 200 × 1,000 | 0 / 0 | 1,000 (100.00%) |
| 1 | Listing detail | 1,000 | 1,000 | 50.00 / 110.00 / 154.00 | 47.23 | 0.00% | 200 × 1,000 | 0 / 0 | 1,000 (100.00%) |
| 1 | Join request | 500 | 500 | 66.50 / 130.00 / 219.01 | 23.62 | 0.00% | 201 × 500 | 0 / 0 | 500 (100.00%) |
| 1 | Combined | 2,500 | 2,500 | 76.00 / 259.00 / 321.02 | 118.08 | 0.00% | 200 × 2,000, 201 × 500 | 0 / 0 | 2,500 (100.00%) |
| 2 | Listing search | 1,000 | 1,000 | 194.50 / 289.10 / 357.02 | 46.99 | 0.00% | 200 × 1,000 | 0 / 0 | 1,000 (100.00%) |
| 2 | Listing detail | 1,000 | 1,000 | 49.00 / 113.05 / 175.00 | 46.99 | 0.00% | 200 × 1,000 | 0 / 0 | 1,000 (100.00%) |
| 2 | Join request | 500 | 500 | 70.00 / 136.00 / 178.01 | 23.49 | 0.00% | 201 × 500 | 0 / 0 | 500 (100.00%) |
| 2 | Combined | 2,500 | 2,500 | 77.00 / 256.00 / 325.01 | 117.47 | 0.00% | 200 × 2,000, 201 × 500 | 0 / 0 | 2,500 (100.00%) |
| 3 | Listing search | 1,000 | 1,000 | 179.00 / 263.05 / 306.03 | 50.02 | 0.00% | 200 × 1,000 | 0 / 0 | 1,000 (100.00%) |
| 3 | Listing detail | 1,000 | 1,000 | 45.00 / 97.00 / 127.09 | 50.02 | 0.00% | 200 × 1,000 | 0 / 0 | 1,000 (100.00%) |
| 3 | Join request | 500 | 500 | 65.00 / 123.05 / 144.07 | 25.01 | 0.00% | 201 × 500 | 0 / 0 | 500 (100.00%) |
| 3 | Combined | 2,500 | 2,500 | 70.00 / 238.00 / 284.00 | 125.05 | 0.00% | 200 × 2,000, 201 × 500 | 0 / 0 | 2,500 (100.00%) |

The k6 active VU gauge reached 20 in every repeat. Peak concurrent workload intervals also reached 20 based on request-start and post-response samples, which include assertion and metric emission overhead.

Limitations include loopback HTTP, a shared load-generator and application host, one worker, disabled background jobs and a synthetic workload with disjoint join targets. The setup does not reproduce deployment TLS, hosted database latency or contention from multiple users joining the same listing.

The diagnostic series recorded 11 detail assertion failures per repeat because its initial check expected exact location to be hidden after approval. The API correctly disclosed the location to approved participants. The final script checks both privacy states against the fixture. The corrected smoke run passed 20/20. The three diagnostic runs and three valid repeats are recorded separately. The local archive `2026-12-16/qa07-b45c447-nfr06` retains the raw outputs and a verified `SHA256SUMS.txt` manifest.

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

### 6.1 Sprint 4 Defects and Fix Status

| ID / PR | Area | Severity | Summary of defect | Resolution | Status |
|---|---|---|---|---|---|
| `#88` / PR `#102`, `#123` | Backend validation | High | NUL bytes (`\x00`) in request bodies, path parameters, or query strings could trigger unhandled PostgreSQL `DataError` (HTTP 500) instead of validation errors (`NFR-12`). | Added middleware/schema validation rejecting NUL characters with HTTP 422 + regression tests (`validation`). | Closed / Merged |
| `#110` / PR `#121` | Backend clubs | High | Club administrator assignment did not enforce that the target user was a verified student (`FR-15`). | Added verified-student guard on club admin promotion + unit tests. | Closed / Merged |
| PR `#111` | Backend deps | Medium | `opentelemetry-api >= 1.46` broke FastAPI compatibility in CI installs. | Pinned `opentelemetry-api < 1.46` in backend dependencies. | Closed / Merged |
| `#21` / PR `#134` | CI pipeline | Medium | CI workflow only filtered PRs targeting `develop`/`main`, skipping checks on stacked feature-branch PRs (`#126` → `#133`). | Removed base-branch filter on `pull_request` trigger in `ci.yml`. | Closed / Merged |
| `#54` / PR `#108` → `#136` | Deployment / Live Web | High | Live E2E (4 Dec) revealed production (`main`) was 17 commits behind `develop`, breaking `/privacy` (required by KVKK checkbox `NFR-19`), `/forgot-password`, and `/profile/edit`. | Released `develop` → `main` via PR `#136` (12 Dec). | Resolved (`#136`) |
| `#54` / PR `#139` | Web integration | High | `ListingDetailPage` lacked navigation to `/listings/:id/board` and `<ReportDialog>` trigger; `MessageBoard` lacked back-navigation and message-level report trigger (`US-23`, `US-29`). | Wired `Message board` link (for organizer & approved participants on active listings), back link, and `<ReportDialog>` for listings/messages + 7 unit tests + `W-19` Playwright test. | Board navigation fixed in develop by #147. Browser regression pending. Report actions remain in review in #139. |
| `#54` / PR `#139` | Web test suite | Medium | Parallel Vitest runs under Node 22 intermittently failed with `TypeError: Response.clone: Body has already been consumed` in `VerifyStudentPage.test.tsx` and `ReportDialog.test.tsx` due to shared module-level `Response` singletons. | Replaced shared `Response` constants with per-call factory functions (`ok()`, `created()`); the PR reports 390 tests passed across 37 files on its own revision. | In Review (PR #139) |
| `#126`–`#131` / PR `#138` | Mobile UI | Medium | Code-review findings across Sprint 4 mobile feature PRs (`#126`–`#131`). | Addressed in PR `#138` (`fix/mobile-review-findings`). | Merged on 13 December ([#138](https://github.com/itu-itis23-baranr22/GetIn/pull/138)) |
| PR `#137` (`#50`) | Web NL listing input | Medium (P2) | Review identified form remounts on autofill and a coupled date/time comparison. | Follow-up changes were merged in #137. | Merged on 14 December ([#137](https://github.com/itu-itis23-baranr22/GetIn/pull/137)) |
| `#118` / PR `#142` | Backend and web admin | Low (`Should`) | Reinstatement did not require or record a reason (`NFR-20`). | Added the reinstatement endpoint and form with a required reason. | [#118](https://github.com/itu-itis23-baranr22/GetIn/issues/118) closed. [#142](https://github.com/itu-itis23-baranr22/GetIn/pull/142) merged on 13 December. |

### 6.2 Open Defects (15 December 2026)

| ID / Ref | Severity | Verified symptom | Status |
|---|---|---|---|
| [#54 / #139](https://github.com/itu-itis23-baranr22/GetIn/pull/139) | High | Board and report actions are missing from the web listing flow on `develop`. | Fix in review in #139. |
| [#54 / #139](https://github.com/itu-itis23-baranr22/GetIn/pull/139) | Medium | Web test mocks reused `Response` objects, producing intermittent clone errors in parallel runs. | Per-call response factories are in review in #139. |
| [#112 / #124](https://github.com/itu-itis23-baranr22/GetIn/issues/112) | Medium | Moderation decisions made with keyword fallback are not rechecked after the classifier becomes available. | Issue open. The proposed fix in #124 remains in review. The keyword-only baseline recall was 19.1% (§5). |

The open defect inventory above contains one high and two medium entries. A passing local suite can coexist with a defect established by prior evidence or a test that fails intermittently.

**18 December status update.** The table above records the 15 December snapshot. The moderation recheck fix in [#124](https://github.com/itu-itis23-baranr22/GetIn/pull/124) merged, [#112](https://github.com/itu-itis23-baranr22/GetIn/issues/112) closed, and QA08 verified its migration locally. The board navigation status is updated in §6.5. The open #139 report-action and response-mock work remains subject to review.

**19 December status update.** After the QA08 source snapshot, [#151](https://github.com/itu-itis23-baranr22/GetIn/pull/151) (web account deletion, US-06) merged to `develop@3cb9f00` on 18 December. QA08 does not cover that change. GitHub CI on the `develop` push for `3cb9f00` passed. [#150](https://github.com/itu-itis23-baranr22/GetIn/pull/150) (English notification texts, NFR-10.2) remains open and is not part of any result in this report. [#154](https://github.com/itu-itis23-baranr22/GetIn/pull/154) (Android EAS build configuration) and [#155](https://github.com/itu-itis23-baranr22/GetIn/pull/155) (mobile UI fixes for DEF-MOB-01 and DEF-MOB-02) are open against `develop` with passing CI.

**24 December status update (Sprint 5 release).** All Sprint 4 carry-over PRs listed above have since merged into `develop` and shipped to `main@55b28d6` in [PR #193](https://github.com/itu-itis23-baranr22/GetIn/pull/193): [#150](https://github.com/itu-itis23-baranr22/GetIn/pull/150) (19 Dec), [#152](https://github.com/itu-itis23-baranr22/GetIn/pull/152)–[#156](https://github.com/itu-itis23-baranr22/GetIn/pull/156) (22 Dec), [#139](https://github.com/itu-itis23-baranr22/GetIn/pull/139) and [#158](https://github.com/itu-itis23-baranr22/GetIn/pull/158) (23 Dec), [#157](https://github.com/itu-itis23-baranr22/GetIn/pull/157) (mobile reporting, US-29), [#187](https://github.com/itu-itis23-baranr22/GetIn/pull/187) & [#190](https://github.com/itu-itis23-baranr22/GetIn/pull/190) (boundary and E2E updates), and [#191](https://github.com/itu-itis23-baranr22/GetIn/pull/191) (Android release build R8 minify fix, `#37`), along with Sprint 5 backend/web features [#172](https://github.com/itu-itis23-baranr22/GetIn/pull/172)–[#189](https://github.com/itu-itis23-baranr22/GetIn/pull/189). Sprint 5 mobile features (`#164`, `#165`, `#167`, `#168`, `#171`) merged into `develop@9206f96` via [PR #195](https://github.com/itu-itis23-baranr22/GetIn/pull/195) (147 Jest tests passing; requires a new native EAS preview build and device verification). Issues `#22`, `#38`, `#163`–`#167`, `#169`–`#171` are closed; `#168` remains open pending device verification.

### 6.3 Pending Feature and Verification Evidence

| Item | Evidence still needed |
|---|---|
| [US-26 / #141](https://github.com/itu-itis23-baranr22/GetIn/pull/141) | Recommendations UI merged and was included in #149. The API was evaluated separately (93.3% precision@5 and local E2E A-41). Deployed client acceptance remains pending. |
| [#37](https://github.com/itu-itis23-baranr22/GetIn/issues/37) / [#42](https://github.com/itu-itis23-baranr22/GetIn/issues/42) | Android development build `2b9ed2fc` completed on 19 December (§4.4). Physical-device evidence for M-01–M-08, including actual push delivery, and the Google Maps Android key remain pending. |
| [#54](https://github.com/itu-itis23-baranr22/GetIn/issues/54) | Full authenticated live E2E and acceptance evidence. Render health returned HTTP 502 in QA08. Verify service health, deployment revisions and the #139 merge before starting authenticated acceptance (§4.3). |
| [#20 / #62](https://github.com/itu-itis23-baranr22/GetIn/pull/62) | OpenAPI 3.1 contract merged and was included in #149. Keep deployed behavior checks in the remaining integration scope. |
| Discovery distance UX (#54) | FR-13.2 measures distance from the public district centre. The proposed UI explanation is a design follow-up. |
| Mobile device and AI acceptance | Android EAS `M-01`–`M-08` and actual push delivery, mobile cloud integration, and the blocked live Gemini extraction case `M-03` remain pending (§4.4). |
| `NFR-06` deployed performance | The QA07 local baseline remains on record. Acceptance requires the specified workload on an approved, warmed deployment (§4.5). |

### 6.4 PR #139 QA Review Findings

These findings come from the [PR #139 review](https://github.com/itu-itis23-baranr22/GetIn/pull/139#pullrequestreview-6350052332) of `0d5673e`. The 12 December local counts in §4.1 record the runner outcomes. The outstanding assertions below still require acceptance evidence.

| Finding | Impact and evidence required |
|---|---|
| Shared account state across jobs | [API A-43](https://github.com/itu-itis23-baranr22/GetIn/blob/0d5673e/tests/e2e/api/scenarios.py#L759) and [web W-18](https://github.com/itu-itis23-baranr22/GetIn/blob/0d5673e/tests/e2e/web/specs/activities.spec.ts#L98) change the same block relation. The [live workflow](https://github.com/itu-itis23-baranr22/GetIn/blob/b45c447/.github/workflows/e2e-live.yml#L44) can start both jobs after Smoke. Separate test accounts or serialize the jobs to remove the interference risk. |
| Cleanup and listing budget | [Web cleanup](https://github.com/itu-itis23-baranr22/GetIn/blob/0d5673e/tests/e2e/web/specs/helpers.ts#L60) can silently skip after failed authentication. Its cancellation and unblock calls do not assert the HTTP result. A full run consumes the organiser's five daily creation slots. Cancelled listings count toward the quota, so reruns may skip W-19. Record cleanup outcomes and distinguish `DAILY_LIMIT_REACHED` from unrelated HTTP 429 responses. |
| Acceptance assertions | [W-17](https://github.com/itu-itis23-baranr22/GetIn/blob/0d5673e/tests/e2e/web/specs/activities.spec.ts#L72) can bypass both access checks depending on the account. A-44 does not assert the filtered result. W-19 observes the report control and changes only a title. Those steps leave report submission and the US-10-S1 time/location notification unverified. |

**QA08 review status.** PR #139 remains open at the reviewed head `0d5673e`. Reinspection found the original gaps still present. The current live workflow still starts API and Playwright independently after Smoke and supplies the same account pair. Cleanup can still return silently on failed authentication, and W-19 still treats any 429 as a quota skip. W-17 uses account-dependent guards, A-44 asserts no filtered result content, and W-19's report check is limited to control visibility.

A read-only three-way comparison against current develop identified textual conflicts in `MessageBoard.tsx` and `ListingDetailPage.test.tsx`. Both PRs also change `ListingDetailPage.tsx` and `MessageBoard.test.tsx`. Preserve #147's embedded board and its access checks, integrate #139's report actions with that structure, and revise W-19 to use the embedded section in both Chromium viewports. Regression should cover the original Activities-to-detail path, organizer and approved access, pending and unauthenticated denial, cancellation, legacy direct URL, message write/delete and report submission. The QA08 component suite passed. This browser regression remains pending.

### 6.5 UI defects observed during local iPhone and Mac acceptance (16 December 2026)

These are tester-reported observations from source `b45c447`. IDs are provisional local references. These observations are separate from the functional check totals in §4.4.

| Local ID | Component | Provisional severity / suggested priority | Observed behavior | Expected behavior | Status and investigation |
|---|---|---|---|---|---|
| `DEF-MOB-01` | Mobile navigation | Low / P3 | After navigating to another screen, the top-left back arrow displays `(tabs)`. | A user-friendly back label or icon without internal route names. | Fix merged in [#155](https://github.com/itu-itis23-baranr22/GetIn/pull/155) (22 Dec) and released in `#193`. Retested on 19 December 2026 by Hakan Taha Işık on the iPhone 16 Pro Max (iOS 18.7.8, Expo Go) against the isolated local backend: no `(tabs)` label appeared next to the back arrow, and back returned to the originating tab from both My Activities and Discover. **Fixed, verified on iOS.** Android retest pending. |
| `DEF-MOB-02` | Mobile message board | Medium / P2 | On iPhone, open My Activities, select an upcoming activity, scroll to Message board, and tap the input. The keyboard obscures the message-board area. | The input and Send action remain visible and accessible with the keyboard open. | Fix merged in [#155](https://github.com/itu-itis23-baranr22/GetIn/pull/155) (22 Dec) and released in `#193`. Retested on 19 December 2026 by Hakan Taha Işık on the iPhone 16 Pro Max (iOS 18.7.8, Expo Go) against the isolated local backend: with the keyboard open, the input and Send remained reachable, the first tap sent the message, and scrolling recovered after the keyboard closed. **Fixed, verified on iOS.** Android retest pending. |
| `DEF-WEB-01` | Web navigation / message board | Medium / P2 | From the tested Activities flow, the tester reached the message board by manually opening the `/board` URL. | An authorized organizer or participant can reach the message board through the UI. | Fixed in [#147](https://github.com/itu-itis23-baranr22/GetIn/pull/147) (embedded board on listing detail page), reconciled with [#139](https://github.com/itu-itis23-baranr22/GetIn/pull/139) (merged 23 Dec), updated in [#190](https://github.com/itu-itis23-baranr22/GetIn/pull/190), and released in `#193` (24 Dec). Passed local Playwright desktop/phone (38/38) and manual live web smoke check. |

---

<!-- Owner: Rojhat Baran & Elif Züleyha Taçyıldız -->
## 7. Requirements Traceability and Release Readiness

### 7.1 Deliverable & Functional Requirement Verification Matrix

| Task / Area | Requirement IDs | User Stories | Backend Automated | Client Automated (Web / Mobile) | E2E / Evaluation | Current Status |
|---|---|---|---|---|---|---|
| T-04 Auth, RBAC, Profile, Account Deletion | `FR-01`–`FR-06`, `FR-53`, `FR-58` | `US-01`–`US-06`, `US-32` | `auth` (36), `profile` (64), `account` (24), `verification` (reset) | Web & Mobile auth/profile suites | `A-01`–`A-11`, `W-01`–`W-14`, local iOS `M-01` and `M-08` (§4.4) | Verified (Web & API). Local iOS registration, sign-in, sign-out, and session restoration verified. Android acceptance for [#27](https://github.com/itu-itis23-baranr22/GetIn/issues/27) remains pending. |
| T-05 School Email Verification | `FR-07`–`FR-09`, `FR-52`, `FR-56` | `US-07`, `US-08`, `US-41`, `US-44` | `verification` (89) | Web `VerifyStudentPage`, Mobile `student-verification` | Brevo manual check (`deployment.md`) | Verified (Unit & API). The live inbox check through Brevo has not been executed for this report. Pending. |
| T-06 Activity Listings & Privacy | `FR-10`–`FR-13`, `FR-55` | `US-09`–`US-12`, `US-36`, `US-43` | `listings` (279) | Web listing form/detail, Mobile `listing-form` | `A-12`–`A-25`, `A-29`, `W-19`, local iOS `M-03` (§4.4) | Local Web and API evidence. W-19 covers title editing. The API run separately checks the time-change notification. Local iOS manual listing creation and Mac visibility passed. Android acceptance remains pending. |
| T-07 Clubs & Official Events | `FR-14`–`FR-17`, `FR-51` | `US-13`–`US-15`, `US-33`, `US-34` | `clubs` (64) | Web club pages | `A-40`, `A-44`, `W-16`, `W-17` | Partial local E2E evidence. A-44 filtered results and W-17 guard preconditions remain open (§6.4). |
| T-08 Discovery, Filters & Map | `FR-18`–`FR-21` | `US-16`, `US-17`, `US-35` | `listings` (search/filter/distance) | Web discover/map, Mobile `discover` | `A-16`–`A-19`, `W-15`, `W-19`, local iOS `M-02` (§4.4) | Verified (Web & API). Local iOS search, distance filter, and location permission workflows verified. Android acceptance remains pending. |
| T-09 Participation, Waitlist & Notifications | `FR-22`–`FR-29` | `US-18`–`US-22`, `US-36`, `US-38` | `participation` (67), `notifications` (66) | Web participation/notifications, Mobile `participation` & `push` | `A-20`–`A-39`, `W-19`, local iPhone/Mac `M-04` (§4.4) | Verified (Web & API). Cross-client join approval and in-app notification checks passed in both directions. Android remote push remains pending. |
| T-10 Message Board | `FR-30`–`FR-32` | `US-23`, `US-37` | `board` (17) | Web `MessageBoard`, Mobile `message-board` | `A-26`, `A-27`, `A-34`, `W-19`, local iPhone/Mac `M-06` (§4.4) | Verified (Web & API). Local delivery met the 10-second target for all four manually timed samples. The mobile keyboard defect remains open. The web navigation fix is in develop and browser regression remains pending (§6.5). |
| T-11 Ratings, Trust Score, Blocking & Disputes | `FR-33`–`FR-38`, `FR-54`, `FR-57` | `US-24`, `US-25`, `US-39`, `US-40`, `US-42`, `US-45` | `ratings` (56) | Web rating/attendance/block, Mobile `ratings` | `A-43`, `W-18`, local iPhone/Mac `M-07` (§4.4) | Verified (Unit, API & Block UI). Local attendance and blind rating checks passed, including privacy behavior in the tested client interfaces. Android acceptance remains pending. |
| T-12 Personalized Recommendations (AI) | `FR-39`, `FR-40` | `US-26` | `recommendations` (71), `recommendations_api` (76) | Web & Mobile `RecommendationsSection` (merged in `#141`, +13 tests) | `A-41`, `WBS-3.2` (93.3% P@5) | Backend & AI Pass. Client UI included in #149. Deployed client acceptance remains pending. |
| T-13 NL Listing Creation (AI) | `FR-41`–`FR-43` | `US-27` | `listing_ai` (141) | Mobile `describe-listing` (merged). Web follow-up [#137](https://github.com/itu-itis23-baranr22/GetIn/pull/137) merged to `develop` on 14 December. | `A-42`, `WBS-3.2` (100% / 98.4%), local iOS `M-03` (§4.4) | Backend, AI & Mobile Pass in prior verification. Web follow-up merged. Live Gemini extraction was blocked in this local iOS session. |
| T-14 Content Moderation (AI) | `FR-44`–`FR-46` | `US-28` | `moderation` (162) | Author notice / hidden state in Web & Mobile | `A-15`, `WBS-3.2` (98.6% P / 100% R) | Prior AI evaluation passed. Follow-up #124 merged. QA08 verified migration 0016 locally (§3.5). |
| T-15 Admin & Moderation Panel | `FR-47`–`FR-52`, `FR-56`, `NFR-20` | `US-29`–`US-31`, `US-33`, `US-41`, `US-44` | `moderation_panel` (70+) | Web moderation panel, case board (#188) & `ReportDialog`, Mobile reports (#157) | `A-08`, `W-17`, `W-19` | [#142](https://github.com/itu-itis23-baranr22/GetIn/pull/142), [#157](https://github.com/itu-itis23-baranr22/GetIn/pull/157), [#176](https://github.com/itu-itis23-baranr22/GetIn/pull/176), [#184](https://github.com/itu-itis23-baranr22/GetIn/pull/184), and [#188](https://github.com/itu-itis23-baranr22/GetIn/pull/188) merged and released in `#193` (`#118` and `#170` closed). |
| Sprint 5 Enhancements (`v1.2`) | `FR-04.1`–`04.2`, `FR-27.4`, `FR-32`, `FR-59`, `FR-60`, `NFR-01`, `NFR-05.2` | `US-04`, `US-09`–`US-11`, `US-16`, `US-22`, `US-37` | `test_164_delete_window`, `test_165_groups`, `test_167_photo_upload`, `test_170_case_board`, `test_171_min_participants*`, `test_us02_login` | Web PRs `#178`–`#181`, `#188`–`#189` (merged & live); Mobile PR `#195` (merged `develop@9206f96`, 147 tests) | Local PG16 upgrade `0016`→`0020`, live web smoke & `#163` live login timings (`#193`) | Backend & Web released to production in `#193` (24 Dec). Mobile PR `#195` merged to `develop`; EAS build & device verification pending. |

### 7.2 Pre-Submission Checklist (Target: 2026-12-21)

- [x] Record release PR #149 merged to `main@366da83` and the QA08 local integration regression (§3.5).
- [x] Restore and verify deployed API health, reconcile and merge #139 with #147, and deploy Sprint 5 release #193 to `main@55b28d6` (Render `dep-dcmioh7b9u1s73cvlie0` and Vercel verified on 24 December, §4.3).
- [x] Run local browser regression (`develop@4fa57f9`, Playwright 38/38) and live web smoke check for the embedded message board, My activities, notification tabs, and photo upload after #147/#139/#190/#193 (§3.6, §4.3, §6.5).
- [x] Run the full backend suite with PostgreSQL 16 enabled, including the 125 cases skipped in QA04, and record backend, web, and mobile coverage in Section 3 (`@itu-itis23-isikha22`).
- [ ] Execute live `E2E (canlı)` workflow with configured `SMOKE_EMAIL*` secrets and record results in Section 4.3 (`@itu-itis23-isikha22`, `@aleyna-polat`).
- [x] Record the local iOS Expo Go results for `M-01`, `M-02`, and `M-08` (12/12 checks, §4.4, `@itu-itis23-isikha22`).
- [x] Build the Android EAS development APK (build `2b9ed2fc`, 19 December, §4.4).
- [ ] Complete the Android physical-device checklist `M-01`–`M-08`, including the Android acceptance criterion for [#27](https://github.com/itu-itis23-baranr22/GetIn/issues/27) (§4.4, `@itu-itis23-isikha22`).
- [x] Record the second local iPhone/Mac acceptance session (29 passed, one blocked) and the three UI observations (§4.4 and §6.5, `@itu-itis23-isikha22`).
- [ ] Verify live Gemini extraction for `M-03` in a suitably configured acceptance environment and record mobile cloud integration evidence (§4.4, `@itu-itis23-isikha22`).
- [ ] Complete the approved deployed `NFR-06` performance test and `NFR-16` uptime checks (§4.5, `@itu-itis23-isikha22`).
- [ ] Complete `NFR-08` hallway usability test (≥ 5 external students), `NFR-10.1` responsive check, `NFR-14.1` Firefox/Safari check, and `NFR-21` WCAG 2.1 AA audit in Section 4.5 (`@itu-itis23-tacyildiz22`).
- [ ] Publish the release by 21 December 23:59 with `docs/test-report` as the target (release name per the course submission guide, `test-spec-v1.0`, unless the TA confirms otherwise), check that the report appears in the release, obtain one teammate approval on PR #140, then add the TA as reviewer.
- [ ] Update Section 6 open defects status, delete working notes & `<!-- Owner: ... -->` comments, bump version to `1.0`, and submit final report PR (`#55`) (`@itu-itis23-tacyildiz22`).
