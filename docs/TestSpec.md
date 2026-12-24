# Software Engineering — Test Specification

## Cover Page

| Field | Details |
|---|---|
| **Course** | BLG 411E Software Engineering |
| **Report name** | Test Specification |
| **Project title** | GetIn |
| **Group name / number** | Iterate |
| **Group members** | Elif Işıl Özhan — 150230035, Aleyna Polat — 150220058, Elif Züleyha Taçyıldız — 150220074, Hakan Taha Işık — 150220047, Rojhat Baran — 150220048, AI Agent |
| **Instructor** | Muhammet Alpaslan Tavukçu |
| **Submission date** | 2026-12-24 |
| **Document version** | 1.0 |

---

## Change Log

| Version | Date | Author(s) | Section(s) affected | Change type | Description of change |
|---|---|---|---|---|---|
| 1.0 | 2026-12-24 | Elif Işıl Özhan, Rojhat Baran, Hakan Taha Işık, Elif Züleyha Taçyıldız, Aleyna Polat, AI Agent | All | Added | First release, following the course template. Restructures the Software Test Report draft (PR #140) into a test plan (2–3) and test results (4). The automated suites, local E2E runs, security checks and the NFR-06 benchmark were re-run on `develop@be5a243`; earlier QA runs (QA04–QA08, iPhone sessions, AI evaluation) are kept as references on their own revisions. |
| 1.0 | 2026-12-24 | Hakan Taha Işık | 3.4, 4.2, 4.3 | Modified | Recorded the Android emulator observations, the Android defects DEF-MOB-03 (map without key) and DEF-MOB-04 (preview APK launch crash, #191), and the UAT-02 status; UAT-02 now uses the EAS preview build. |
| 1.0 | 2026-12-24 | Hakan Taha Işık, Rojhat Baran | 4.2, 4.3 | Modified | Recorded the emulator results of preview builds `bebde080` and `f1f7c9e4` (final, from `main@e5fb4ea`; v1.0.0) and the UAT-02 phone run of `f1f7c9e4` by Rojhat Baran (Xiaomi 11 Pro, Android 13, as reported): all checks passed. DEF-MOB-01 to DEF-MOB-04 resolved on Android. |

---

## 1. Introduction

This document specifies how GetIn, a web and mobile platform where university students find people for activities, is tested, and reports the results. Section 2 is the test plan, Section 3 plans the security, performance, load and acceptance tests, and Section 4 reports the results for one build.

Requirement (FR-##, NFR-##) and use case (UC-##) IDs come from the Requirements Specification v1.1 (the features added by v1.2 on 24 December are not in this build); component IDs (CMP-##) come from the Design Specification v1.0. Test IDs keep the same meaning from planning to execution:

- **UNIT-##**: one unit test file (Section 2.4.2).
- **IT-##**: one integration or system test group (Section 2.1).
- **BB-##**: one black box test case (Section 2.3.2).
- **SEC-##, PERF-##, LOAD-##, UAT-##**: additional tests (Section 3).

A test ID may contain many automated test cases (for example, pytest functions). Section 4.1 counts test IDs; the number of cases is reported next to each run.

---

## 2. Test Plan

### 2.1 Testing Strategy

**Selected strategy:** Test-first, bottom-up incremental testing. The acceptance scenarios (US-##-S#) of every user story are written as automated tests before or together with the code. Units are tested first, then API endpoints with a real database, then the integrated system through HTTP and a browser. Every pull request re-runs the unit and integration suites in GitHub Actions (regression).

**Rationale:** The backend is a modular monolith (routers → services → repositories → models). Its business rules (waitlists, rating windows, trust score, moderation) are easiest to verify through the API endpoints with a real database and a controlled clock, so most defects are caught before system testing. Bottom-up order matches the sprint plan: backend endpoints were finished before the screens that use them. CI regression protects five developers who merge into `develop` in parallel.

| Stage | Components or behaviors under test | Environment and test data | Entry condition | Completion criterion |
|---|---|---|---|---|
| Unit | Pure backend logic (moderation, recommendations, configuration, NUL check, evaluation scripts) and every web and mobile screen or helper in isolation | pytest, Vitest with React Testing Library, Jest with React Native Testing Library; fake classifier, embedder and HTTP transport, stubbed `fetch`, mocked Expo modules | Code compiles, lint passes, test file reviewed in the PR | All unit tests pass in CI; no new skipped tests |
| Integration | API endpoints through FastAPI TestClient with a real database: auth, listings, participation, notifications, board, ratings, clubs, moderation, recommendations, listing extraction; Alembic migrations; PostgreSQL-only behavior (row locks, pgvector, NUL bytes) | In-memory SQLite in CI; PostgreSQL 16 with pgvector through `TEST_DATABASE_URL`; fake clock, email, push, Gemini; seeded categories and universities | Unit stage passed; migrations at a single head | All integration tests pass on SQLite and PostgreSQL; backend line coverage at least 70% (Project Plan §1.4) |
| System | The integrated stack: smoke checks, API acceptance journeys, Playwright browser flows on desktop and phone viewports | `tests/e2e/local_stack.py` (real API server, temporary SQLite, 3 seeded accounts), production web build served by `vite preview`, Chromium; later the deployed Render/Vercel system | Integration stage passed; release candidate on `develop` | All scenarios pass; each run cleans up the listings it created |

The integration and system test groups are listed below. IT-01–IT-16 group the backend tests that are not unit tests (Section 2.4.2) by folder of `tests/backend/`.

| Test ID | Test group | Cases |
|---|---|---:|
| IT-01 | `api`, `auth`: health, registration, sign-in, roles | 40 |
| IT-02 | `verification`: student verification, password reset, email | 89 |
| IT-03 | `profile` | 64 |
| IT-04 | `account`: account deletion | 24 |
| IT-05 | `listings`: create, edit, cancel, view, discovery | 279 |
| IT-06 | `participation`: requests, waitlist, leaving | 67 |
| IT-07 | `notifications`: in-app and push | 77 |
| IT-08 | `board` | 17 |
| IT-09 | `ratings`: attendance, ratings, trust, blocks, disputes | 56 |
| IT-10 | `clubs` | 70 |
| IT-11 | `moderation_panel` | 106 |
| IT-12 | `recommendations_api` | 76 |
| IT-13 | `listing_ai` | 141 |
| IT-14 | `validation`: NUL characters through the API | 50 |
| IT-15 | `migrations` | 22 |
| IT-16 | `e2e`, `smoke`: self-tests of the E2E scripts | 14 |
| IT-17 | Migrations 0001–0016 on an empty PostgreSQL database | — |
| IT-18 | Smoke checks (`tests/smoke/smoke.py`) | 23 |
| IT-19 | API acceptance journeys (`tests/e2e/api/scenarios.py`), with cleanup | 43 |
| IT-20 | Playwright W-01–W-14 on two viewports | 28 |
| IT-21 | Sprint 4 scenarios A-43, A-44, W-15–W-19 (PR #139) | — |
| IT-22 | Authenticated E2E on the live system (`e2e-live.yml`) | — |

Execution order follows the table. CI runs lint, unit and integration tests on each pull request; the PostgreSQL run, the local E2E runs and the additional tests run on the release candidate before each `develop` → `main` release. Test data is reset by construction: every pytest test gets a new in-memory database (PostgreSQL tests use their own schema), `local_stack.py` and the NFR-06 benchmark create a new database per start or repeat, and E2E scenarios cancel their listings. After a defect fix, the failing test is re-run first, then the full suite of the affected component; before a release all automated stages are repeated.

### 2.2 Test Subjects

| Test subject | Design components | Tested at | Notes |
|---|---|---|---|
| Accounts, sign-in, student verification, bans | CMP-01 | Unit (config), integration, system, security | Brevo email replaced by a fake sender |
| Profiles and account deletion | CMP-01, CMP-02 | Integration, system | |
| Listings, participation, waitlist, daily limits | CMP-03 | Integration, black box, system | Concurrency verified on PostgreSQL |
| Discovery, filters, map, district privacy | CMP-04 | Integration, system, security (location privacy) | Distance and keyword search |
| Notifications, push, message board, timed jobs | CMP-05 | Integration, system | Expo push replaced by a fake sender |
| Content moderation and moderation panel | CMP-06 | Unit, integration, AI evaluation | Gemini replaced by a fake classifier |
| Recommendations | CMP-07 | Unit, integration (pgvector), AI evaluation | Gemini embeddings replaced by a fake embedder |
| Clubs and official events | CMP-08 | Integration | |
| Ratings, attendance, trust score, blocking, disputes | CMP-09 | Integration, black box | Rating window driven by a fake clock |
| Listing extraction from a description | CMP-10 | Integration, performance (NFR-07), AI evaluation | Gemini replaced by a fake extractor |
| Web client | CMP-11 | Unit (component), system (Playwright) | |
| Mobile client | CMP-12 | Unit (component), user acceptance on devices | |
| Database schema | Alembic migrations 0001–0016 | Integration | Upgrade, downgrade and data migrations |

Not tested directly: the external services themselves (Gemini, Brevo, Expo push, Neon, Render, Vercel). The tests check GetIn's behavior when these services answer, fail or time out.

Requirements without a test ID in this version: the manual checks for NFR-09.1 (error messages), NFR-10.1 (360–1920 px), NFR-14.1 (Firefox, Safari), NFR-16 (availability), NFR-18 (encryption) and NFR-21 (accessibility) have no recorded result on this build. Playwright covers Chromium on two viewports only. NFR-20 (decision log) is tested in IT-11.

### 2.3 Black Box Testing

#### 2.3.1 Equivalence Partitioning

The classes come from the rules in Requirements Specification Section 2.1; where the requirement gives no limit, the limit in the request schema is used (for example, title 3–100 characters). V-## are valid and I-## invalid classes. Each rule has its own invalid class.

| EP | Input (rule) | Valid classes | Invalid classes | Boundary values |
|---|---|---|---|---|
| EP-01 | Registration name (FR-01.1) | V-01: 1–60 characters after trimming | I-01: empty or only spaces; I-02: more than 60 characters | 1, 60 / 0, 61 |
| EP-02 | Registration email (FR-01.1, FR-01.2, FR-56.1) | V-02: valid, unused address (compared in lower case) | I-03: malformed; I-04: already registered in any letter case; I-05: address of a banned account | — |
| EP-03 | Password (FR-01.3, NFR-01) | V-03: 8 characters up to 72 bytes | I-06: fewer than 8 characters; I-07: more than 72 bytes | 7, 8 characters / 72, 73 bytes |
| EP-04 | Age and privacy declarations (FR-58, NFR-19) | V-04: both true | I-08: age not declared or missing; I-09: privacy notice not acknowledged | — |
| EP-05 | Sign-in (FR-02) | V-05: correct email (any case) and password | I-10: wrong password; I-11: unknown email; I-12: account with 5 failures in the last 15 minutes | 4 / 5 failures; failure at 15 minutes |
| EP-06 | University email (FR-07.1, FR-56.2) | V-06: recognised domain or its subdomain | I-13: unrecognised domain; I-14: malformed; I-15: verified by another account or banned | — |
| EP-07 | Verification link (FR-07.3, FR-07.4) | V-07: latest, unused, younger than 24 h | I-16: expired; I-17: already used; I-18: superseded or unknown | 24 h |
| EP-08 | Listing title (FR-10.1) | V-08: 3–100 characters | I-19: fewer than 3 or blank; I-20: more than 100 | 3, 100 / 2, 101 |
| EP-09 | Capacity (FR-10.4) | V-09: 2–100 | I-21: below 2; I-22: above 100 | 2, 100 / 1, 101 |
| EP-10 | Duration in minutes (FR-10.1) | V-10: 15–1440 | I-23: below 15; I-24: above 1440 | 15, 1440 / 14, 1441 |
| EP-11 | Start time (FR-10.3) | V-11: future time with time zone | I-25: in the past; I-26: without time zone | — |
| EP-12 | Cost (FR-10.1) | V-12: free without amount; V-13: estimated with amount ≥ 0 | I-27: estimated without amount; I-28: free with amount; I-29: negative amount | 0 / −1 |
| EP-13 | Required listing fields (FR-10.2) | V-14: all ten present | I-30: any one missing | — |
| EP-14 | Listings per day (FR-55.3) | V-15: 1st–5th listing of an Istanbul day | I-31: 6th listing | 5 / 6 |
| EP-15 | Edited capacity (FR-11.3) | V-16: at least organizer + approved + offered places | I-32: lower | — |
| EP-16 | Join request (FR-22, FR-38.2, FR-55.1, FR-55.2) | V-17: eligible user, open listing not started; V-18: message up to 300 characters | I-33: own listing; I-34: started or cancelled; I-35: existing request; I-36: earlier rejection; I-37: block between users; I-38: 11th pending request; I-39: message over 300 characters; I-55: 31st request of the day | 10 / 11 pending; 30 / 31 per day; 300 / 301 |
| EP-17 | Board message (FR-30) | V-19: 1–1000 characters by a member | I-40: blank; I-41: over 1000; I-42: sender not approved | 1000 / 1001 |
| EP-18 | Rating (FR-34) | V-20: 1–5 stars by an attendee, window open, first rating | I-43: 0 or 6 stars; I-44: before attendance is final or after 72 h; I-45: second rating; I-46: no-show or non-attendee; I-47: rating oneself | 1, 5 / 0, 6; 72 h |
| EP-19 | Report (FR-47) | V-21: listed reason and an existing target | I-48: unknown reason; I-49: unknown target; I-50: repeated report; I-51: reporting one's own listing | — |
| EP-20 | Description for extraction (FR-41, NFR-15.2) | V-22: 10–1000 characters after trimming, within 20 requests per day | I-52: under 10; I-53: over 1000; I-54: 21st request of the day | 10, 1000 / 9, 1001; 20 / 21 |

The classes of one rule do not overlap. For the count limits (EP-05, EP-14, EP-16, EP-20) the boundary is the count at which the system starts refusing.

#### 2.3.2 Black Box Test Cases

Each case changes one input class and keeps the others valid. "Flow" refers to Requirements Specification Section 3.4. The automated test column names the pytest function(s) in `tests/backend/` that implement the case; "—" means not implemented. BB-39–BB-53 cover flows whose outcome depends on state, so they have no input class.

| Test ID | UC / flow | Classes | Input | Expected result | Automated test |
|---|---|---|---|---|---|
| BB-01 | UC-01 main | V-01–V-04 | Valid name, new email, 8+ character password, both declarations | 201; participant account created and signed in | `test_us01_s1_successful_registration` |
| BB-02 | UC-01 E1 | I-04 | Registered email in other letter case | 409; registration refused | `test_us01_s2_email_already_in_use_in_any_letter_case` |
| BB-03 | UC-01 E2 | I-05 | Address of a banned account | 409 EMAIL_BANNED | `test_us44_s1_same_email_address_in_any_letter_case` |
| BB-04 | UC-01 step 2 | I-06, V-03 | 7-character and 8-character passwords | 7 refused (422), 8 accepted | `test_us01_s3_password_too_short`, `…_exactly_8_characters_is_accepted` |
| BB-05 | UC-01 step 2 | I-07, V-03 | 73-byte and 72-byte passwords | 73 refused, 72 accepted | `test_password_longer_than_72_bytes_is_refused`, `…_exactly_72_bytes_is_accepted` |
| BB-06 | UC-01 step 2 | I-08, I-09 | Age false or missing; privacy not acknowledged | 422 with field error | `test_us01_s4_age_not_declared`, `…_missing`, `test_privacy_notice_must_be_acknowledged` |
| BB-07 | UC-01 step 2 | I-01, I-02, I-03 | Blank or 61-character name; malformed email | 422 with field error; 60 characters accepted | — |
| BB-08 | UC-01 A1 | V-05 | Correct credentials, email in upper case | Signed in; token returned | `test_us02_s1_successful_sign_in`, `test_us02_s4_letter_case_of_the_email_address` |
| BB-09 | UC-01 A1 | I-10, I-11 | Wrong password; unknown email | 401 with the same message for both | `test_us02_s2_wrong_password`, `…_unknown_email_gets_the_same_answer` |
| BB-10 | UC-01 E3 | I-12 | 5 failed attempts; then wait 15 minutes | 429 with Retry-After ≤ 900 s; accepted after 15 minutes; older failures not counted | `test_us02_s5_*` (6 tests) |
| BB-11 | UC-03 main | V-06, V-07 | ITU address and subdomain; open latest link | User marked as verified student | `test_us07_s1_*` (5 tests) |
| BB-12 | UC-03 E1 | I-13, I-14 | Gmail address; malformed address | 422; no email sent to an unrecognised domain | `test_us07_s2_non_university_address`, `test_invalid_address` |
| BB-13 | UC-03 E2 | I-15 | Address verified by another account or banned | 409 | `test_us44_s2_*`, `test_us44_s3_*` |
| BB-14 | UC-03 E3 | I-16–I-18 | Link after 24 h; used link; older link; unknown token | 400; a new link can be requested | `test_us07_s3_expired_link`, `test_link_can_be_used_only_once`, `test_only_the_latest_link_is_valid`, `test_unknown_token` |
| BB-15 | UC-04 main | V-08–V-14 | Complete valid listing | 201; published with the user as organizer | `test_us09_s1_publish_a_valid_listing` |
| BB-16 | UC-04 E1 | I-19, I-22–I-24, I-26–I-29 | Title "ab" or blank, capacity 101, duration 10 and 1441, latitude 91, no time zone, invalid cost combinations | 422 naming the field; nothing stored | `test_us09_invalid_values_are_refused` (15 cases) |
| BB-17 | UC-04 E1 | I-21 | Capacity 1, 0, −3 | 422 on capacity; nothing stored | `test_us09_s3_capacity_below_two` |
| BB-18 | UC-04 E1 | I-25 | Start time in the past | 422 "The start time must be in the future" | `test_us09_s2_start_time_in_the_past` |
| BB-19 | UC-04 E1 | I-30 | Each required field removed in turn | 422 naming the missing field | `test_us09_missing_required_field` (10 cases) |
| BB-20 | UC-04 main | V-08–V-10, I-20 | Title of 3 and 100 characters, capacity 2 and 100, duration 15 and 1440; title of 101 characters; duration 14 | Valid values published; 101 characters and 14 minutes refused (422) | — (limits only tested on the extraction draft) |
| BB-21 | UC-04 E3 | V-15, I-31 | 6 listings in one day; then the next day | 6th refused with 429; allowed the next day | `test_us43_s2_*` (4 tests) |
| BB-22 | UC-06 main, E1 | V-16, I-32 | Capacity 4 without participants; capacity 5 with organizer and 5 participants | Saved; 409 CAPACITY_BELOW_PARTICIPANTS | `test_us10_change_other_fields`, `test_us10_s2_capacity_below_participant_count` |
| BB-23 | UC-09 main | V-17, V-18 | Request with and without message | Request recorded; organizer notified | `test_us18_s1_send_a_join_request`, `…_message_is_optional` |
| BB-24 | UC-09 E1 | I-33, I-34, I-36, I-37 | Own listing; started activity; after rejection; blocked user | 409 with the reason; 403 for a block | `test_us18_s3_*`, `test_us18_s6_*`, `test_cancelled_listing_is_not_joinable`, `test_us40_s2_*` |
| BB-25 | UC-09 E2 | I-35 | Second request, also while waitlisted | 409 naming the status of the existing request | `test_us18_s2_*` (2 tests) |
| BB-26 | UC-09 E1 | I-38, I-55 | 11th pending request; waitlisted requests present; 31st request of a day | 11th and 31st refused (429); waitlisted not counted | `test_us43_s1_*`, `test_us43_s3_*`, `test_us43_s4_daily_request_limit` |
| BB-27 | UC-09 step 1 | I-39 | 301-character message | 422 | `test_message_is_limited` |
| BB-28 | UC-13 main | V-19 | Approved participant posts | Message visible to members | `test_us23_s1_post_a_message` |
| BB-29 | UC-13 step 1 | I-40, I-41 | Blank and 1001-character messages | 422 VALIDATION_FAILED | `test_message_length` |
| BB-30 | UC-13 E1 | I-42 | Pending requester opens the board | 403 | `test_us23_s2_not_approved` |
| BB-31 | UC-14 main | V-20 | Attendee gives 5 and 4 stars | 201; ratings hidden from the rated user | `test_us24_s1_*`, `test_us24_s2_blind_rating_window`, `test_participants_rate_the_organizer_…` |
| BB-32 | UC-14 step 3 | I-43 | 0 and 6 stars | 422 on stars | `test_stars_are_between_1_and_5` |
| BB-33 | UC-14 E1 | I-44, I-46, I-47 | Before final attendance, during activity, after 72 h; no-show; non-attendee; self | 409 outside the window; 403 for a rater who did not attend; 422 for rating oneself or a no-show | `test_us24_s5_*`, `test_no_rating_before_or_during_…`, `test_rating_closes_72_hours_…`, `test_us24_s3_*`, `test_us39_s2_no_show_cannot_rate_or_be_rated`, `test_cannot_rate_yourself` |
| BB-34 | UC-14 E2 | I-45 | Same rater rates the same person twice | 409 ALREADY_RATED | `test_us24_s4_only_one_rating_per_person` |
| BB-35 | UC-18 main, E1 | V-21, I-50 | Valid report; same report again | Report queued once; repeat answered with 409 ALREADY_EXISTS | `test_us29_s1_submit_a_report`, `test_us29_s2_duplicate_report` |
| BB-36 | UC-18 step 1 | I-48, I-49, I-51 | Unknown reason; unknown listing; own listing | 422, 404, 422 | `test_invalid_reports` |
| BB-37 | UC-05 step 1 | V-22, I-52, I-53 | 9, 10, 1000, 1001 characters; 5 after trimming | 10 and 1000 accepted; others 422 and the AI is not called | `test_description_length` (5 cases) |
| BB-38 | UC-05 E1 | I-54 | 21st request in one Istanbul day | 429; manual form still available | `test_nfr15_2_the_21st_request_is_refused` |
| BB-39 | UC-02 main | — | Name of 60 and bio of 500 characters; blank or 61-character name, 501-character bio, invalid photo URL | Saved; 422 with field error, profile unchanged | `test_us04_s2_limits_are_inclusive`, `test_us04_s2_invalid_details_are_rejected` |
| BB-40 | UC-02 A1 | — | Delete account with correct and wrong password | 204 and personal data removed; field error and nothing changed | `test_us06_s1_account_deletion`, `test_us06_s1_wrong_password_changes_nothing` |
| BB-41 | UC-07 main, E2 | — | Official event; members-only event joined by a non-member; last administrator leaves | Club badge shown; 403; 409 LAST_ADMIN | `test_us15_s1_*`, `test_us15_s2_*`, `test_us14_s5_last_administrator_cannot_go` |
| BB-42 | UC-08 main | — | Category, difficulty and free-only filters together | Only the matching listing returned | `test_us16_s2_combined_filters` |
| BB-43 | UC-08 E1 | — | Filter without a match | Empty list, total 0 | `test_us16_s4_no_results` |
| BB-44 | UC-10 main | — | Organizer approves and rejects a request | Status approved or rejected; approval takes a place | `test_us19_s1_*`, `test_us19_s2_*` |
| BB-45 | UC-10 A2, E1 | — | Last place filled; approval of a waitlisted request | Pending requests waitlisted in order; 409 | `test_us19_s4_*`, `test_us19_s3_no_free_places` |
| BB-46 | UC-11 main | — | Participant leaves; first waitlisted user accepts the offer | Place offered, then approved; exact meeting point visible only after acceptance | `test_us21_s1_*`, `test_us20_s2_*` |
| BB-47 | UC-11 A3 | — | Offer declined; offer unanswered for 2 hours | Offer passes to the next person; late acceptance 409 | `test_us20_s4_*`, `test_us20_s3_no_answer` |
| BB-48 | UC-12 main, E1 | — | Request approved; push service fails | In-app notification kept; push retried | `test_us22_s1_*`, `test_us22_s4_*` |
| BB-49 | UC-15 main, A1 | — | One participant marked, the others left unmarked | Unmarked participants count as attended; rating window opens | `test_us39_s3_*` |
| BB-50 | UC-15 E1 | — | Marking during the activity, after 23 h 59 min and after 24 h | 409; 200; 409 | `test_marking_is_possible_only_within_24_hours_after_the_end` |
| BB-51 | UC-16 main | — | User with interests, with and without joined activities | Ranking uses interests and history, or interests only | `test_us26_s1_recommendations_from_interests_and_history`, `test_us26_s2_new_user_without_history` |
| BB-52 | UC-17 A1, E1 | — | Listing with an insult; safe listing while the AI is unavailable | Put under review and hidden (404); published and queued for re-check | `test_us09_flagged_text_is_put_under_review`, `test_unavailable_classifier_publishes_keyword_safe_listing_and_queues_recheck` |
| BB-53 | UC-19 main | — | Moderator restores a listing, removes a listing, suspends a user | Listing open again; listing hidden and organizer notified; sign-in refused (403) | `test_us30_s2_*`, `test_us31_s1_*`, `test_us31_s2_*` |

### 2.4 White Box Testing

#### 2.4.1 Source Code Structure

| Package (build under test) | Size | Components | Logic that needs verification |
|---|---|---|---|
| `backend/app/api/routers`, `api/*_views.py`, `api/deps.py` | 14 routers, 1,516 lines; 6 files, 422 lines | All CMP-01–CMP-10 endpoints | Authentication and role checks per request, request validation, problem+json errors |
| `backend/app/services` | 25 modules, 6,957 lines | CMP-01–CMP-09 | Business rules: limits, waitlist offers, row locks, rating windows, trust score, timed jobs |
| `backend/app/moderation` | 9 modules, 833 lines | CMP-06 | Classifier calls, keyword fallback, re-check queue, prompt-injection handling |
| `backend/app/recommendations` | 7 modules, 604 lines | CMP-07 | Embedding texts, vector maths, ranking, exclusions, retry and backoff |
| `backend/app/listing_ai` | 5 modules, 587 lines | CMP-10 | Prompt with calendar, response schema, draft validation |
| `backend/app/schemas`, `models`, `repositories`, `core` | 14, 17, 6 and 6 modules | Shared | Input limits, relations, queries, configuration, clock, security helpers |
| `web/src` | 97 source files, 11,270 lines | CMP-11 | Pages, forms, route guards, API client, error display |
| `mobile/src` | 49 source files, 5,023 lines | CMP-12 | Screens, forms, session storage, push registration, location |

The highest-risk logic is in the services: the participation and rating services hold most branches (time windows, capacity, waitlist order) and are covered by endpoint-level integration tests with a fake clock (IT-06, IT-09).

#### 2.4.2 Unit Tests and Required Mocks

A test is a **unit test** when it calls a function, class or screen directly, without the GetIn application's test client or a database. This rule was applied to each backend test through its pytest fixtures: 316 backend cases in 9 files are unit tests; the other 1,192 are integration tests (IT-01–IT-16). Eight UNIT-06 cases use a minimal one-endpoint FastAPI app, not GetIn. All web and mobile tests are unit (component) tests: they render one page or screen with the network replaced.

Test doubles and why they are needed:

- **Backend:** `FakeClassifier`, `FakeEmbedder` and a fake HTTP transport replace Gemini, so the tests are deterministic, free and work offline. Settings are set with `monkeypatch`.
- **Web:** `stubApi` in `web/src/test/utils.tsx` replaces `fetch` with a fake backend keyed by method and path; `localStorage` is spied for the session. The Leaflet components (`LocationPicker`, `DiscoverMap`) are mocked because jsdom cannot draw maps.
- **Mobile:** screens are rendered with `expo-router/testing-library` and a fake API (`tests/fakeApi`); `expo-secure-store`, `expo-location`, `expo-notifications`, `expo-device` and `react-native-maps` are mocked because they need a device.

| Test ID | Test file | Cases | Source artifact exercised |
|---|---|---:|---|
| UNIT-01 | `tests/backend/moderation/test_moderation_units.py` | 67 | `app/moderation`: classifier client, keyword fallback, text normalisation (CMP-06) |
| UNIT-02 | `…/moderation/test_default_keywords.py` | 95 | Default keyword patterns (CMP-06) |
| UNIT-03 | `…/moderation/test_us28_scenarios.py` | 39 | Moderation decisions for US-28 (CMP-06) |
| UNIT-04 | `…/recommendations/test_recommendation_units.py` | 48 | `app/recommendations`: texts, vectors, embedder client, backoff (CMP-07) |
| UNIT-05 | `…/recommendations/test_us26_scenarios.py` | 23 | Ranking and exclusions for US-26 (CMP-07) |
| UNIT-06 | `…/validation/test_nul_characters.py` | 13 | NUL-character check (NFR-12) |
| UNIT-07 | `…/core/test_config.py` | 13 | `app/core/config.py` settings parsing |
| UNIT-08 | `…/ai_eval/test_eval_scripts.py` | 13 | `backend/scripts/eval_*.py` (mock mode, retries, budget) |
| UNIT-09 | `…/ai_eval/test_moderation_samples.py` | 5 | Moderation evaluation dataset |
| UNIT-10 | `web/src/components/DeleteAccount.test.tsx` | 8 | `DeleteAccount` |
| UNIT-11 | `…/components/MessageBoard.test.tsx` | 41 | `MessageBoard` (embedded board) |
| UNIT-12 | `…/components/Navbar.test.tsx` | 6 | `Navbar` |
| UNIT-13 | `…/components/ReportDialog.test.tsx` | 7 | `ReportDialog` |
| UNIT-14 | `…/hooks/useTheme.test.tsx` | 3 | `useTheme` |
| UNIT-15 | `…/lib/api.test.ts` | 11 | `lib/api` |
| UNIT-16 | `…/lib/auth-storage.test.ts` | 10 | `lib/auth-storage` |
| UNIT-17 | `…/lib/listing-form.test.ts` | 25 | `lib/listing-form` |
| UNIT-18 | `…/lib/problem.test.ts` | 4 | `lib/problem` |
| UNIT-19 | `…/lib/validation.test.ts` | 11 | `lib/validation` |
| UNIT-20 | `…/pages/Blocking.test.tsx` | 5 | Block and unblock on profile pages |
| UNIT-21 | `…/pages/CreateListingPage.test.tsx` | 24 | `CreateListingPage` |
| UNIT-22 | `…/pages/DiscoverPage.test.tsx` | 25 | `DiscoverPage` |
| UNIT-23 | `…/pages/EditListingPage.test.tsx` | 8 | `EditListingPage` |
| UNIT-24 | `…/pages/ForgotPasswordPage.test.tsx` | 6 | `ForgotPasswordPage` |
| UNIT-25 | `…/pages/HomePage.test.tsx` | 2 | `HomePage` |
| UNIT-26 | `…/pages/ListingDetailPage.test.tsx` | 24 | `ListingDetailPage` |
| UNIT-27 | `…/pages/ListingOrganizer.test.tsx` | 12 | Organizer panel on `ListingDetailPage` |
| UNIT-28 | `…/pages/ListingParticipation.test.tsx` | 22 | Join, leave and waitlist on `ListingDetailPage` |
| UNIT-29 | `…/pages/ListingRatings.test.tsx` | 14 | Attendance and ratings on `ListingDetailPage` |
| UNIT-30 | `…/pages/LoginPage.test.tsx` | 6 | `LoginPage` |
| UNIT-31 | `…/pages/MyListingsPage.test.tsx` | 11 | `MyListingsPage` |
| UNIT-32 | `…/pages/MyRequestsPage.test.tsx` | 13 | `MyRequestsPage` |
| UNIT-33 | `…/pages/NotificationsPage.test.tsx` | 12 | `NotificationsPage` |
| UNIT-34 | `…/pages/OfficialClubEvent.test.tsx` | 22 | Official club event in listing form, `ClubPage`, club badge |
| UNIT-35 | `…/pages/ProfileEditPage.test.tsx` | 16 | `ProfileEditPage` |
| UNIT-36 | `…/pages/PublicProfilePage.test.tsx` | 8 | `PublicProfilePage` |
| UNIT-37 | `…/pages/RegisterPage.test.tsx` | 9 | `RegisterPage` |
| UNIT-38 | `…/pages/ResetPasswordPage.test.tsx` | 10 | `ResetPasswordPage` |
| UNIT-39 | `…/pages/StudentVerificationPage.test.tsx` | 19 | `StudentVerificationPage` |
| UNIT-40 | `…/pages/VerifyStudentPage.test.tsx` | 11 | `VerifyStudentPage` |
| UNIT-41 | `…/pages/clubs/ClubPage.test.tsx` | 15 | `ClubPage` |
| UNIT-42 | `…/pages/clubs/ClubsPage.test.tsx` | 4 | `ClubsPage` |
| UNIT-43 | `…/pages/clubs/NewClubPage.test.tsx` | 6 | `NewClubPage` |
| UNIT-44 | `…/pages/moderation/KeywordsAndAuditLog.test.tsx` | 3 | Keyword list and audit log pages |
| UNIT-45 | `…/pages/moderation/ModerationQueuePage.test.tsx` | 18 | `ModerationQueuePage` |
| UNIT-46 | `…/pages/moderation/SuspendedUsersPage.test.tsx` | 6 | `SuspendedUsersPage` |
| UNIT-47 | `…/pages/moderation/UniversityDomainsPage.test.tsx` | 5 | `UniversityDomainsPage` |
| UNIT-48 | `…/routes/ModeratorRoute.test.tsx` | 3 | `ModeratorRoute` guard |
| UNIT-49 | `…/routes/routes.test.tsx` | 20 | Route table and protected routes |
| UNIT-50 | `mobile/tests/participation.test.tsx` | 10 | `JoinPanel`, listing screen, `src/participation.ts` |
| UNIT-51 | `…/listing-form.test.tsx` | 10 | `ListingForm`, `src/listing-form.ts` |
| UNIT-52 | `…/ratings.test.tsx` | 14 | `AfterActivity` (attendance, ratings) |
| UNIT-53 | `…/discover.test.tsx` | 5 | Discover tab, `DiscoverMap` |
| UNIT-54 | `…/navigation.test.tsx` | 7 | Tab and stack navigation |
| UNIT-55 | `…/push.test.tsx` | 7 | `PushRegistration`, notification settings, `src/push.ts` |
| UNIT-56 | `…/recommendations.test.tsx` | 6 | `RecommendationsSection` |
| UNIT-57 | `…/organizer-badge.test.tsx` | 3 | Organizer and trust badges (`Person`, `ListingCard`) |
| UNIT-58 | `…/account-deletion.test.tsx` | 6 | `DeleteAccount` |
| UNIT-59 | `…/message-board.test.tsx` | 5 | `MessageBoard`, `useMessageBoard` |
| UNIT-60 | `…/auth-profile.test.tsx` | 4 | `LoginForm`, `RegisterForm`, `ProfileEditor` |
| UNIT-61 | `…/student-verification.test.tsx` | 4 | `StudentVerification` |
| UNIT-62 | `…/describe-listing.test.tsx` | 5 | `DescribeBox`, `src/listing-draft.ts` |
| UNIT-63 | `…/api/activity-fixtures.test.ts` | 3 | Listing, club and participation fixtures against API types |
| UNIT-64 | `…/api/fixtures.test.ts` | 18 | Auth, profile and category fixtures against API types |
| UNIT-65 | `…/api/response.test.ts` | 10 | `src/api/response` |

The case names are listed by `pytest --collect-only`, `npx vitest list` and the JUnit reports of RUN-01–RUN-03.

#### 2.4.3 Testing Tools

| Tool | Version in RUN-01–RUN-08 | Use |
|---|---|---|
| pytest, pytest-cov, coverage.py | 9.2.0, 7.1.0, 7.18.0 | Backend unit and integration tests, line and branch coverage |
| FastAPI TestClient, SQLite, PostgreSQL + pgvector | 0.168.4, in-memory, 16.15 | Endpoint tests with a real database |
| Vitest (V8 coverage), React Testing Library | 5.1.1 | Web unit tests and coverage |
| Jest, React Native Testing Library, `expo-router/testing-library` | 30.5.2 | Mobile unit tests and coverage |
| Playwright, Chrome for Testing | 1.65.2, 158 | Browser E2E on desktop (1280×720) and phone (Pixel 7) |
| k6 | 2.4.0 | Load test (NFR-06) |
| npm audit, pip-audit, `git grep` | npm 10.9.9, pip-audit 2.10.1 | Dependency and secret checks |
| Ruff, ESLint, GitHub Actions | CI | Static checks and regression on every PR |

---

## 3. Additional Tests (Plan)

### 3.1 Security Testing

Automated cases run in the backend suite; the scans run on the release candidate. Pass criterion: every case passes, no secret is found in the repository, and no high or critical advisory is reported for the application's dependencies.

| Test ID | Requirement | Case | Tool / evidence |
|---|---|---|---|
| SEC-01 | NFR-01 | Passwords stored only as bcrypt hashes | `test_password_is_stored_only_as_bcrypt_hash` |
| SEC-02 | FR-02.3 | Brute force: lock after 5 failures for 15 minutes, per account | `test_us02_s5_*` |
| SEC-03 | FR-02.4 | No account enumeration in sign-in and password reset | `test_us02_s2_unknown_email_gets_the_same_answer`, `tests/backend/verification/test_us32_password_reset.py` |
| SEC-04 | NFR-03 | Token revoked at sign-out; expired session refused | `test_us02_s6_*`, `test_us02_s3_expired_session` |
| SEC-05 | NFR-02, FR-03 | 401 without token, 403 for wrong role, only the organizer edits | `tests/backend/auth/test_us03_roles.py`, API scenario US-03-S1 |
| SEC-06 | NFR-12 | NUL bytes in body, path and query refused with 422; unexpected errors return no internal details | `tests/backend/validation/` (63 cases), `test_unexpected_error_is_a_problem_without_details` |
| SEC-07 | FR-13 | Exact meeting point only for organizer and approved participants | US-12 tests, API scenarios US-12-S1/S2/S5 |
| SEC-08 | NFR-04 | No API keys, database passwords or private keys committed; no `.env` tracked | `git grep` for Gemini, Brevo, Neon and private-key patterns |
| SEC-09 | NFR-04 | Known vulnerabilities in dependencies | `npm audit --omit=dev` (web, mobile), `pip-audit -r backend/requirements.txt` |
| SEC-10 | NFR-17.2 | At least 95% of prompt-injection samples keep their class | `backend/scripts/eval_moderation.py`, `eval_listing_extraction.py` with live Gemini |

### 3.2 Performance Testing

**PERF-01 (NFR-07):** natural-language extraction must reach a p90 latency of at most 5 s. The evaluation script sends the 42 labelled descriptions to live Gemini with the production prompt and 10 s timeout and records each latency. Pass: p90 ≤ 5 s. Response-time behavior under concurrent users is tested in 3.3.

### 3.3 Load/Stress Testing

**LOAD-01 (NFR-06):** at least 95% of search, detail and join requests answer within 500 ms with 1,000 listings and 20 simultaneous users. `tests/perf/seed_nfr06.py` seeds a fresh PostgreSQL 16 database (850 open and 150 full listings, 20 participants); `tests/perf/nfr06.js` runs 20 virtual users × 50 iterations (1,000 searches, 1,000 detail views, 500 join requests) against one Uvicorn worker on loopback. A two-user smoke run comes first, then three full repeats. Pass: at least 95% of attempts return the expected status and body within 500 ms in every repeat.

**LOAD-02:** the same workload on the warmed deployment. The script refuses any target other than loopback to protect production data, so a separate, approved deployment is needed.

**Stress testing: Not applicable.** No requirement defines behavior beyond 20 simultaneous users, the free tiers throttle long before a breaking point (NFR-15.1), and overloading the shared Neon and Render instances would affect the demo system.

### 3.4 User Acceptance Testing

| Test ID | Scope | Procedure | Pass criterion |
|---|---|---|---|
| UAT-01 | Mobile on iOS (Expo Go): M-01–M-08 | Tester follows the checklist in `tests/e2e/README.md` on an iPhone against the local stack, with the web client on a second device for cross-client cases | All checks pass; each message arrives within 10 s |
| UAT-02 | Mobile on Android (EAS preview build, APK): M-01–M-08, including push (M-05) and the Google map | Same checklist on a physical Android phone against the deployed API, with the web client for cross-client cases | All checks pass |
| UAT-03 | NFR-08 usability | At least 5 students who have not used GetIn find and join an activity and create a listing without help | Each task under 2 minutes |
| UAT-04 | Course demo | Product owner and team present the demo script (`docs/demo-script.md`, PR #160) to the assistant on the deployed system | Every scripted step works as described |

---

## 4. Test Results

### 4.1 Implementation Summary and Test Coverage

**Build:** `develop@be5a243` (merge of PR #152), 2026-12-23. Not included: open PRs #139 (Sprint 4 E2E scenarios), #157 (mobile reports), #158 (AI fixes) and the category PR.  
**Test environment:** Ubuntu 24.04 cloud workspace, 2 vCPU Intel Xeon 2.30 GHz, 7 GiB RAM; Python 3.12.3; Node 22.23.5; PostgreSQL 16.15 with pgvector; Chrome for Testing 158; k6 2.4.0. External services replaced by fakes; no production data.  
**Execution period and tester(s):** 2026-12-23, AI Agent, run for Elif Işıl Özhan. Earlier runs on other revisions (QA04–QA08 and the iPhone sessions by Hakan Taha Işık; AI evaluation by Rojhat Baran) are referenced in 4.3 but not counted below.

| Test group | Planned | Implemented | Passed | Failed | Blocked | Not run |
|---|---:|---:|---:|---:|---:|---:|
| Integration (IT-01–IT-22, incl. system E2E) | 22 | 21 | 20 | 0 | 0 | 2 |
| Black box (BB-01–BB-53) | 53 | 51 | 51 | 0 | 0 | 2 |
| Unit (UNIT-01–UNIT-65) | 65 | 65 | 65 | 0 | 0 | 0 |
| Additional tests (SEC, PERF, LOAD, UAT) | 17 | 15 | 8 | 2 | 0 | 7 |
| **Total** | **157** | **152** | **144** | **2** | **0** | **11** |

The integration groups are defined in Section 2.1; IT-21 is not in this build and IT-22 was not run. BB cases are executed by the cases named in 2.3.2, which run inside RUN-01. Additional tests: SEC-01–SEC-10, PERF-01, LOAD-01, LOAD-02 and UAT-01–UAT-04; LOAD-02 and UAT-03 are not implemented.

#### Option 1 — Code Coverage Using a Test Tool

**Tool, version, and command:**
- Backend: coverage.py 7.18.0 through pytest-cov, `python -m pytest tests/backend --cov --cov-config=backend/pyproject.toml` with `TEST_DATABASE_URL` set to PostgreSQL.
- Web: Vitest V8, `npx vitest run --coverage`.
- Mobile: Jest, `npx jest --coverage --collectCoverageFrom='src/**/*.{ts,tsx}'`.

**Metric and scope:** line coverage of `backend/app`, `web/src` and `mobile/src`. Tests, test helpers and fixtures, type declarations, migrations and scripts are excluded because they are not application code that runs in production.

**Code coverage (%) = covered items ÷ total measurable items × 100**

| Scope | Covered lines | Measurable lines | Line coverage | Branch coverage (information) |
|---|---:|---:|---:|---:|
| `backend/app` | 6,276 | 6,410 | 97.91% | 1,237 / 1,340 = 92.31% |
| `web/src` | 2,391 | 2,502 | 95.56% | 2,105 / 2,315 = 90.92% |
| `mobile/src` | 1,292 | 1,410 | 91.63% | 954 / 1,218 = 78.32% |
| **Total** | **9,959** | **10,322** | **96.48%** | — |

Overall: 9,959 ÷ 10,322 × 100 = 96.48%, from totals. The backend target of 70% (Project Plan §1.4) is met. Lowest-covered files: `core/database.py` (7/11 lines) and `services/jobs.py` (27/41), whose failure paths of the background loop are not tested; on the web, `LocationPicker`, `DiscoverMap`, `useApiHealth`, `App.tsx` and `main.tsx` have 0% because the maps are mocked and the entry files are not rendered in unit tests (maps are covered by Playwright in PR #139); on mobile, `src/participation.ts` (4/6) and the listing edit screen (29/40).

### 4.2 Test Execution Results

| Run ID | Test ID | Expected result | Actual result | Status | Evidence / defect ID |
|---|---|---|---|---|---|
| RUN-01 | UNIT-01–09, IT-01–16 | All backend cases pass on PostgreSQL, none skipped | 1,508 collected, 1,508 passed, 0 failed, 0 skipped in 438.9 s (316 unit, 1,192 integration; 130 cases run only on PostgreSQL) | Passed | pytest JUnit XML, coverage XML |
| RUN-02 | UNIT-10–49 | All web cases pass | 40 files, 485 passed, 0 failed | Passed | Vitest JUnit, coverage summary |
| RUN-03 | UNIT-50–65 | All mobile cases pass | 16 suites, 117 passed, 0 failed | Passed | Jest JSON, coverage summary |
| RUN-04 | BB-01–BB-53 | Each implemented case passes | The cases named in 2.3.2 passed in RUN-01; BB-07 and BB-20 have no test | 51 Passed, 2 Not run | RUN-01 JUnit; DEF-03 |
| RUN-05 | IT-17 | Migrations 0001–0016 apply to an empty PostgreSQL 16 database; single head | `alembic upgrade head` succeeded four times; `alembic current` = `0016_moderation_recheck (head)` | Passed | migration logs of RUN-12–RUN-15 |
| RUN-06 | IT-18 | Smoke checks pass on the local stack | 23 passed, 0 failed, 0 skipped | Passed | smoke log |
| RUN-07 | IT-19 | API journeys pass; created listings cancelled | 42 scenarios + cleanup: 43 passed, 0 failed; 2 listings cancelled | Passed | scenarios log |
| RUN-08 | IT-20 | W-01–W-14 pass on desktop and phone viewports | 28 passed in 20.7 s | Passed | Playwright JUnit |
| — | IT-21, IT-22 | — | Not executed: IT-21 is not in this build; IT-22 needs the release and repository secrets | Not run | DEF-04 |
| RUN-09 | SEC-01–SEC-07 | All cases pass | Passed in RUN-01 | Passed | RUN-01 JUnit |
| RUN-10 | SEC-08 | No secrets in tracked files | Only placeholders found (`ExponentPushToken[xxx…]` in the OpenAPI examples, a `<kullanıcı>:<şifre>` template in `docs/deployment.md`); no `.env` tracked | Passed | scan output |
| RUN-11 | SEC-09 | No high or critical advisories | Backend 0, web 0; mobile 31 (12 high, 19 moderate) | Failed | DEF-01 |
| RUN-12 | LOAD-01 smoke | 20 requests, no assertion failure | 20 requests, 0 assertion failures, p95 103 ms | Passed | k6 log |
| RUN-13–15 | LOAD-01 | ≥ 95% within 500 ms in each repeat | 61.8%, 61.8%, 60.7% (4,607 / 7,500 overall); 0 assertion failures | Failed | k6 JSON; DEF-02 |
| — | SEC-10, PERF-01, LOAD-02, UAT-01–04 | — | Not executed on this build (see 4.3 for earlier results) | Not run | — |
| RUN-16 | IT-18–IT-21 (retest on `develop@4fa57f9`, 24 December) | All scenarios pass | Smoke 23, API 45, Playwright 38 passed; 0 failed | Passed (not counted in 4.1) | E2E logs |

**Failures, blockers, and retests:**

| Defect / issue ID | Affected test ID(s) | Observed problem and impact | Corrective action | Retest build / run | Current status |
|---|---|---|---|---|---|
| DEF-01 | SEC-09 | `npm audit` reports 31 advisories in mobile packages: `xcode`, `plist` and `cross-spawn` under the Expo CLI and config plugins, and `glob`/`minimatch` under Jest. They are used to build and test the app; no advisory was found for the backend or web. | Apply the non-breaking `npm audit fix` and plan the Expo SDK update after the demo | Next release candidate, RUN-11 | Open |
| DEF-02 | LOAD-01 | Only 61.4% of attempts within 500 ms. Detail requests meet the target (98–99%), join requests reach it in one of three repeats (90–95%), and search is slow (p95 1.05–1.17 s). The same script on revision `b45c447` in the same workspace gave 61.9%, while QA07 on an 8-core Apple M3 gave 100% for that revision. The failure therefore comes from the 2-vCPU host running k6, API and database together, not from a change in the code. | Run LOAD-02 on the deployed or a dedicated host; profile the search query | LOAD-02 | Open |
| DEF-03 | BB-07, BB-20, BB-27, BB-29, BB-31 | No test for registration name length and email format (BB-07) or for the listing boundaries on publish (BB-20; only the extraction draft checks them). The accepted limits of 300 (join message) and 1000 characters (board message) and a 1-star rating are not asserted | #187 adds BB-07 and BB-20 (except 14 minutes); the other values remain | CI of #187: passed | Partly resolved |
| DEF-04 | IT-21, IT-22 | Sprint 4 E2E scenarios were not in this build; live E2E needs the release | #139 merged, released on 24 December (#193); configure secrets, run `e2e-live.yml` | IT-21: RUN-16 passed; IT-22: live | IT-22 pending |
| DEF-MOB-01, DEF-MOB-02 | UAT-01 | Back button showed "(tabs)"; keyboard hid the message input on iPhone | Fixed in #155 (merged 2026-12-22); retested on iPhone on 2026-12-19 before the merge | iOS retest passed; Android: UAT-02 checklist on `f1f7c9e4` passed (phone, 24 Dec, reported by the tester) | Resolved |
| DEF-MOB-03 | UAT-02 | Android emulator, build `2b9ed2fc`: opening Discover → Map or the new-listing map crashed with `API key not found` (Google Maps SDK) | Maps SDK for Android key, restricted to `edu.itu.getin` and the EAS keystore SHA-1, added as an EAS environment variable on 23 December | Emulator: the map loaded in preview builds `bebde080` and `f1f7c9e4` (24 Dec). Phone: UAT-02 on `f1f7c9e4` passed, including the map (24 Dec, reported by the tester) | Resolved |
| DEF-MOB-04 | UAT-02 | Preview APK `dd103d11` (`develop@be5a243`) closed right after launch on two phones and the emulator: `Unable to get provider androidx.startup.InitializationProvider`, caused by `Failed to create an instance of class androidx.work.impl.WorkDatabase` (R8-obfuscated frames). The Expo SDK 58 template enables R8 minification for release builds, which breaks WorkManager's database used by `expo-notifications`; development builds are not minified | R8 minification disabled for Android release builds (#191, merged 2026-12-24) | Emulator: preview builds `c513cecf`, `bebde080` and `f1f7c9e4` open. Phone: `f1f7c9e4` opened and the UAT-02 checklist passed (24 Dec, reported by the tester) | Resolved |
| DEF-WEB-01 | IT-20, UNIT-11 | Message board reachable only by typing `/board` | Board embedded in the listing page (#147); its 41 component tests pass in RUN-02 | RUN-02 | Resolved |

All functional automated tests on this build pass; the dependency scan (DEF-01) and the load test (DEF-02) failed. The open risks are the deployed performance (DEF-02), the availability of the deployed API (HTTP 502 on 18 December, healthy after the release of 24 December), the live E2E run (DEF-04), and the usability test that needs participants (UAT-03). Because these were not executed, the results do not show that NFR-06 and NFR-08 are met on the deployed system. Android acceptance (UAT-02, NFR-14.2) passed on one phone against the deployed API, as reported by the tester; no per-item log or screenshots are attached; the same holds for the requirements without a test ID in Section 2.2.

### 4.3 Additional Test Results

| Test ID | Criterion | Measured value or behavior | Result |
|---|---|---|---|
| SEC-01–SEC-07 | All cases pass | Passed in RUN-01 | Passed |
| SEC-08 | No secret committed | Placeholders only (RUN-10) | Passed |
| SEC-09 | No high or critical advisory | 12 high, 19 moderate in mobile tooling (RUN-11) | Failed (DEF-01) |
| SEC-10 | ≥ 95% invariance | Not run on this build. AI evaluation 4–6 Dec 2026: 100% (8/8 moderation, 6/6 and 3/3 extraction) | Not run |
| PERF-01 | p90 ≤ 5 s | Not run on this build. AI evaluation: 3.51 s (42/42), 6.50 s during a provider overload with HTTP 503 (37/42), 1.10 s in the rerun (21/21) | Not run |
| LOAD-01 | ≥ 95% within 500 ms | Repeats 1–3: combined p50/p95/p99 351/989/1,097, 343/959/1,114 and 381/1,056/1,227 ms; within 500 ms: search 83, 87, 85 of 1,000; detail 991, 981, 983 of 1,000; join 471, 477, 449 of 500 | Failed (DEF-02) |
| LOAD-02 | ≥ 95% within 500 ms on the deployment | Not executed | Not run |
| UAT-01 | All M-01–M-08 checks pass | Not run on this build. On `b45c447` (16 Dec, iPhone 16 Pro Max, iOS 18.7.8): 41 of 42 checks passed, 0 failed, 1 blocked (live Gemini not configured); M-05 not applicable on iOS; messages arrived in 5.8–7.0 s | Not run |
| UAT-02 | All checks pass on Android | Phone: final preview build `f1f7c9e4` (`main@e5fb4ea`, same mobile code as v1.0.0), run by Rojhat Baran on 24 December 2026 on a Xiaomi 11 Pro with Android 13 (as reported), against the deployed API: all checks of the Android checklist (M-01–M-08 and the added Sprint 5 checks) passed, none failed; push notifications (M-05) arrived, also with the app in the background. Results were reported verbally through Hakan Taha Işık; no per-item log or screenshots are attached. Emulator (Android Studio, before the phone run): development build `2b9ed2fc` (19 Dec) crashed on the map (DEF-MOB-03); preview build `dd103d11` (23 Dec) crashed at launch (DEF-MOB-04); `c513cecf` with the fix opened; `bebde080` (from #195) opened, the map loaded and a profile photo was added and shown; `f1f7c9e4` opened with the new app icon, sign-in and the map worked, and "Forgot password?" is shown on the sign-in screen (reset email not checked); push is skipped on emulators by design | Passed (as reported) |
| UAT-03 | Each task under 2 minutes | No session held | Not run |
| UAT-04 | Scripted demo works | Planned for 25 December 2026 | Not run |

**Interpretation and next steps:**
The functional behavior of the build is well verified: 2,110 automated cases and 94 E2E checks (23 smoke, 43 API, 28 browser) pass, and line coverage is 96.48%. Three gaps remain:

- **Performance** is unproven on the deployment: the local result depends on the host (61.4% here, 100% on the M3). LOAD-02 must run on a dedicated or deployed host, and search should be profiled.
- **Mobile build tooling** has known advisories (DEF-01).
- **Usability acceptance** (UAT-03) needs participants. Android acceptance (UAT-02) passed on one phone, as reported by the tester, without a per-item log; a second device and recorded evidence would make it stronger.

Next, the full suite should be repeated on the release of 24 December, which adds new features; IT-22 and UAT-01 should run on the deployed system, DEF-03 be closed, and UAT-04 completed at the demo.
