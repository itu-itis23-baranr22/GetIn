# Software Engineering — Design Specification

## Cover Page

| Field | Details |
|---|---|
| **Course** | BLG 411E Software Engineering |
| **Report name** | Design Specification |
| **Project title** | GetIn |
| **Group name / number** | Iterate |
| **Group members** | Elif Işıl Özhan — 150230035, Aleyna Polat — 150220058, Elif Züleyha Taçyıldız — 150220074, Hakan Taha Işık — 150220047, Rojhat Baran — 150220048, AI Agent |
| **Instructor** | Muhammet Alpaslan Tavukçu |
| **Submission date** | 2026-12-12 |
| **Document version** | 1.1 |

**Revision history**

| Version | Date | Changes |
|---|---|---|
| 1.0 | 2026-12-12 | First release. |
| 1.1 | 2026-12-17 | Section 7 brought up to date: CI runs on every pull request, the EAS Android build is not set up yet, e-mail (Brevo) and Expo push are enabled on production. |

---

## 1. Introduction

### 1.1 Purpose and scope

This document describes how GetIn is built: the architecture (Section 2), the database (Section 3), the API (Section 4), class and sequence diagrams (Section 5), the AI components (Section 6) and the deployment (Section 7). Section 8 traces each requirement group to the design elements that implement it.

What the system does is defined in the Requirements Specification and is not repeated here; this document refers to its FR, NFR and UC identifiers. The design describes the `develop` branch at the release date; parts that are in review or planned are marked as such where they appear. The readers are the team, the instructor and the AI coding agent, who implement and test the system from this document.

### 1.2 References

| Document | Version and location | Used for |
|---|---|---|
| Project Charter | `charter-v1.0` | Scope, technology choices |
| Project Plan | v1.2, [`ProjectPlan.md`](ProjectPlan.md) | WBS activities, risks (R-xx), deliverables (D-xx) |
| Requirements Specification | v1.1, [`RequirementsSpec.md`](RequirementsSpec.md) (merged via [PR #17](https://github.com/itu-itis23-baranr22/GetIn/pull/17)) | FR, NFR and UC identifiers; acceptance scenarios in `tests/features/` |
| Requirements Analysis | v1.0, `RequirementsAnalysis.md` (`requirements-analysis-v1.0`, [PR #87](https://github.com/itu-itis23-baranr22/GetIn/pull/87)) | Domain model, data flow and state diagrams |
| API contract | `docs/api/openapi.yaml` ([PR #62](https://github.com/itu-itis23-baranr22/GetIn/pull/62)) | Request and response schemas, error codes |
| Deployment guide | [`deployment.md`](deployment.md) | Setup of Render, Neon and Vercel |
| AI evaluation | [`ai-evaluation.md`](ai-evaluation.md) ([PR #113](https://github.com/itu-itis23-baranr22/GetIn/pull/113)) | Empirical evaluation of moderation, listing extraction and recommendations |
| Software Test Report | `SoftwareTestReport.md` (due 2026-12-21, #55) | Test plan, executed test cases, coverage, E2E and AI evaluation results |

---

## 2. Architecture

### 2.1 Architectural style and rationale

GetIn is a client-server system: a web and a mobile client call one backend over HTTPS with a REST/JSON API (Section 4). The backend is a **modular layered monolith**: one FastAPI application, split into domain modules (Section 2.2) and layers (Section 2.3), with one PostgreSQL database. The alternative considered was **event-driven microservices**.

| Aspect | Modular layered monolith (chosen) | Event-driven microservices |
|---|---|---|
| Decomposition | One deployable unit with module boundaries inside | One deployable unit and database per capability |
| Communication | REST from the clients; in-process calls between modules | API gateway; events over a message bus |
| Consistency | Database transactions and row locks keep capacity exact | Eventual; a place could be given twice until compensated |
| Operation | One container, one database on free hosting (Section 7) | Several services, broker, distributed tracing |
| Fit | One student team, nine weeks, load of NFR-06 | Elastic scaling that GetIn does not need |

The decisive reason is consistency: a place must never be given to two people (FR-24, NFR-12). The module boundaries keep the option open to extract a module, such as notifications, later.

### 2.2 Component view

All backend modules and external integrations below are implemented on `develop` as of 2026-12-12.

```mermaid
flowchart TB
    Web["Web client<br/>React + TypeScript"]
    Mobile["Mobile client<br/>React Native / Expo"]

    subgraph API["Backend API (FastAPI, one process)"]
        direction LR
        subgraph Core[" "]
            direction TB
            Auth["Auth and sessions"]
            Users["Profiles and<br/>student verification"]
            Listings["Listings and categories"]
            Search["Discovery and search"]
            Participation["Participation and waitlist"]
            Clubs["Clubs"]
        end
        subgraph Social[" "]
            direction TB
            Board["Message board"]
            Notify["Notifications"]
            Jobs["Background jobs"]
            Ratings["Ratings and blocking"]
        end
        subgraph AI[" "]
            direction TB
            Moderation["Content moderation and<br/>moderator tools"]
            Recs["Recommendations"]
            NLX["Natural-language<br/>listing extraction"]
        end
    end

    DB[("PostgreSQL<br/>+ pgvector")]
    Gemini["Gemini API"]
    Push["Expo Push Service"]
    Mail["Brevo email API"]
    Map["OpenStreetMap tiles"]

    Web -->|"HTTPS, REST /api/v1"| API
    Mobile -->|"HTTPS, REST /api/v1"| API
    API -->|"SQL"| DB
    API -->|"moderation, embeddings,<br/>extraction"| Gemini
    API -->|"push"| Push
    API -->|"verification and reset links"| Mail
    Web -->|"tiles"| Map
    Mobile -->|"tiles"| Map
```

| Component | Responsibility | Requirements |
|---|---|---|
| Web client | Browser interface for all roles | — |
| Mobile client | Participant and organizer flows on the phone | — |
| Auth and sessions | Sign-up, sign-in, sign-out, password reset, roles | FR-01–FR-03, FR-05, FR-58 |
| Profiles and student verification | Profile, account deletion, school email, university domains | FR-04, FR-06–FR-08, FR-52, FR-53, FR-56 |
| Listings and categories | Create, view, edit, cancel; audience; public area | FR-09–FR-13, FR-55 |
| Discovery and search | Filters, keyword, distance to the area centre | FR-18–FR-21 |
| Participation and waitlist | Requests, approval, offers, leaving, limits | FR-22–FR-26, FR-55 |
| Clubs | Club requests, club list and page, membership requests, members and administrators, official events | FR-14–FR-17, FR-51 |
| Message board | Messages of organizer and approved participants | FR-30–FR-32 |
| Notifications | In-app notifications, push queue, preferences, reminders | FR-27–FR-29 |
| Background jobs | Time-based work in the API process (Section 7.4) | FR-25, FR-28, FR-29 |
| Ratings and blocking | Attendance, ratings, trust score, blocking, no-show disputes ([PR #104](https://github.com/itu-itis23-baranr22/GetIn/pull/104)) | FR-33–FR-38, FR-54, FR-57 |
| Content moderation and moderator tools | Checks of listings, messages and bios; reports with their reporters, queue, suspensions and the list of suspended users | FR-44–FR-50 |
| Recommendations | Ranking by stored pgvector embeddings | FR-39, FR-40 |
| Natural-language listing extraction | Fills the listing form from a description | FR-41–FR-43 |

External services are described in Section 7.1. Emails are sent through Brevo ([PR #96](https://github.com/itu-itis23-baranr22/GetIn/pull/96)) and mobile pushes through Expo Push Service ([PR #86](https://github.com/itu-itis23-baranr22/GetIn/pull/86)).

### 2.3 Backend layers

| Layer | Package in `backend/app/` | Responsibility |
|---|---|---|
| Routers | `api/routers/`, `api/deps.py`, `api/*_views.py` | HTTP, authentication dependencies, conversion of models to responses |
| Schemas | `schemas/` | Request validation and response format |
| Services | `services/` | Business rules, queries and transactions; raise `ApiError` |
| AI packages | `moderation/`, `recommendations/`, `listing_ai/` | AI logic behind interfaces; the first two have no database access |
| Repositories | `repositories/` | Queries shared by several modules |
| Models | `models/` | SQLAlchemy models (Section 3) |
| Core | `core/` | Settings, database session, security, errors, clock |

Calls go downwards: routers → services → repositories → models. Schemas and core are used by several layers. Most services also query the models directly. Two exceptions exist: some routers read simple data (categories, universities, moderator names) through a repository, and the recommendation service uses the listing view to build its response.

### 2.4 Cross-cutting concerns

- **Authentication and sessions:** a signed JWT (HS256) is valid for 24 hours (NFR-03) and carries the user ID and a `jti`, not the role; user and role are read on every request (FR-03). Sign-out adds the `jti` to a denylist. Password reset and suspension set `sessions_valid_from`, which rejects older tokens. Tokens of deleted accounts are refused.
- **Errors:** one handler set produces every error body (Section 4.1). Unexpected errors return 500 without internal details.
- **Concurrency:** listing and user rows are locked as described in Sections 3.3.4 and 7.4; deciding a club request locks the club row.
- **Time:** stored in UTC, returned in Istanbul time. Application code reads the time from `core/clock.py`, so tests can move it.
- **Background jobs:** one loop handles due offers, reminders, pushes and embeddings (Section 7.4); a failing job does not stop the others.
- **Unavailable services (NFR-11):** moderation falls back to keywords, auto-fill answers 503, and recommendations rank by stored vectors without calling Gemini. Emails are sent after the response; pushes are retried.
- **Logging:** standard Python loggers per module; unexpected errors and failed jobs are logged with a traceback. There is no central log configuration or request tracing.

---

## 3. Database Design

GetIn stores persistent data in PostgreSQL 16, hosted on Neon in production and run in a local container during development. The backend uses SQLAlchemy 2 models in `backend/app/models/` and Alembic migrations in `backend/alembic/versions/`. Automated backend tests use in-memory SQLite. The schema below describes the open backend PRs and the target state after their integration.

### 3.1 Conventions

| Topic | Rule | Reason |
|---|---|---|
| Primary keys | `UUID` (v4) generated by the application | IDs can be created before insert (needed for moderation), are not guessable and are safe to expose in URLs. |
| Reference data IDs | `uuid5(namespace, key)` for categories and seeded universities | The same ID in every environment, so the mock server, fixtures and clients can use fixed IDs. |
| Time | `timestamptz`, always UTC in the database; the API returns Istanbul time (`+03:00`) | One unambiguous time base; Istanbul has no daylight saving time. |
| Enumerations | `VARCHAR(20)` + `CHECK (col IN (...))` instead of native enums | New values need only a migration that replaces the CHECK; works in PostgreSQL and SQLite. |
| Names | snake_case in the database, camelCase in the API; constraints are named `pk_`, `fk_<table>_<column>`, `uq_`, `ck_`, `ix_` | Migrations can drop or change constraints by name. |
| Deletion | Dependent foreign keys use `CASCADE` or `SET NULL` as appropriate. Account deletion anonymises the user row. | Preserves shared records while removing personal data (FR-06). |
| Secrets | Passwords: bcrypt (cost 12). Link tokens: SHA-256. University and banned email addresses: HMAC-SHA256 with `EMAIL_HASH_KEY` | Limits exposure of credentials and student addresses if database contents are disclosed (NFR-01, NFR-05, KVKK). |
| Money | `NUMERIC(10,2)` in TRY | No floating-point rounding for costs. |

### 3.2 Entity-relationship diagram

```mermaid
erDiagram
    users ||--o{ revoked_tokens : "signs out"
    users ||--o{ user_interests : has
    categories ||--o{ user_interests : "chosen as"
    universities ||--o{ university_domains : "recognised by"
    universities |o--o{ users : "verified student of"
    users ||--o{ student_verification_requests : requests
    universities ||--o{ student_verification_requests : for
    users ||--o{ password_reset_tokens : requests
    users ||--o{ listings : organises
    categories ||--o{ listings : "category of"
    universities |o--o{ listings : "restricted to"
    listings ||--o{ join_requests : receives
    users ||--o{ join_requests : sends
    users ||--o{ notifications : receives
    listings |o--o{ notifications : "target listing"
    join_requests |o--o{ notifications : "target request"
    users ||--o{ push_tokens : registers
    users |o--o{ reports : files
    moderation_cases ||--o{ reports : groups
    users |o--o{ moderator_actions : "decided by"
    users ||--o{ disabled_push_types : configures
    listings ||--o{ board_messages : contains
    users |o--o{ board_messages : writes
    users |o--o{ notifications : "named in (actor)"
    universities ||--o{ clubs : hosts
    users |o--o{ clubs : "applied for"
    clubs ||--o{ club_members : has
    users ||--o{ club_members : "member or admin"
    users ||--o{ listing_parse_requests : "auto-fill uses"

    users {
        uuid id PK
        varchar email UK "lower-case"
        varchar password_hash "bcrypt"
        varchar display_name
        varchar role "participant | moderator"
        varchar photo_url "nullable"
        varchar bio "nullable"
        varchar bio_status "visible | under_review | removed"
        uuid verified_university_id FK "nullable"
        varchar student_email_hash UK "HMAC, nullable"
        timestamptz verified_at
        timestamptz sessions_valid_from
        timestamptz deleted_at
        timestamptz created_at
    }
    categories {
        uuid id PK "uuid5(key)"
        varchar key UK
        varchar name
        varchar description
    }
    user_interests {
        uuid user_id PK, FK
        uuid category_id PK, FK
        varchar experience_level
    }
    universities {
        uuid id PK
        varchar name UK
    }
    university_domains {
        uuid id PK
        varchar domain UK
        uuid university_id FK
    }
    listings {
        uuid id PK
        uuid organizer_id FK
        uuid category_id FK
        varchar title
        text description
        timestamptz start_time
        int duration_minutes
        int capacity "incl. organizer"
        float location_lat "exact point, private"
        float location_lng
        varchar area_district "public area"
        float area_center_lat
        varchar join_mode
        varchar audience
        uuid restricted_university_id FK
        varchar status
        varchar moderation_status
    }
    join_requests {
        uuid id PK
        uuid listing_id FK
        uuid applicant_id FK
        varchar status
        timestamptz requested_at "waitlist order"
        timestamptz offer_expires_at
        bool last_minute_cancellation
    }
```

The diagram shows the main relationships and selected columns. `login_attempts` and `banned_emails` have no foreign keys. `revoked_tokens.user_id` references `users.id`.

### 3.3 Tables

#### 3.3.1 Accounts and authentication (#24)

**`users`** — one row per account (FR-01, FR-03).

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | uuid | PK | |
| `email` | varchar(254) | NOT NULL, `uq_users_email` | Stored trimmed and lower-case; all comparisons use this form (FR-01). |
| `password_hash` | varchar(60) | NOT NULL | bcrypt; passwords longer than 72 bytes are refused at registration. |
| `display_name` | varchar(60) | NOT NULL | |
| `role` | varchar(20) | NOT NULL, `ck_users_role` (`participant`, `moderator`) | Organizer, verified student and club admin are *relations*, not roles (Requirements Spec 2.1). |
| `photo_url`, `bio`, `bio_status` | varchar | `ck_users_bio_status` | Profile (#25, FR-04); the bio is moderated (FR-44). |
| `verified_university_id` | uuid | FK → `universities`, nullable | Set when the school email is confirmed (FR-07). |
| `student_email_hash` | varchar(64) | `uq_users_student_email_hash` | HMAC of the verified university address; enforces "one account per university address" (FR-56). The address itself is not stored. |
| `verified_at` | timestamptz | nullable | |
| `sessions_valid_from` | timestamptz | nullable | Tokens issued before this moment are refused; set when the password is reset (FR-05). |
| `deleted_at` | timestamptz | Nullable | Set on account deletion (FR-06). |
| `suspended_until`, `banned_at`, `suspension_reason` | timestamptz, timestamptz, varchar(500) | nullable | Suspension until a date or permanent ban (FR-50). A suspended user cannot sign in (`403 ACCOUNT_SUSPENDED`) and existing tokens are refused. |
| `created_at` | timestamptz | NOT NULL, default `now()` | |

**`revoked_tokens`** — sign-out denylist (NFR-03): `jti` (uuid, PK), `user_id` (FK → users,
CASCADE), `expires_at` (indexed; rows can be purged after it), `revoked_at`.

**`login_attempts`** — every sign-in attempt, also for unregistered addresses (FR-02: 5 failures
in 15 minutes lock the address). `id` (bigint identity), `email`, `succeeded`, `attempted_at`;
index `(email, attempted_at)`. No foreign key, so attempts on unknown addresses are counted too.

**`password_reset_tokens`** — single-use reset links, valid 1 hour (FR-05): `id`, `user_id`
(FK, CASCADE), `token_hash` (SHA-256, unique), `expires_at`, `used_at`, `created_at`. A new
request deletes the user's unused tokens, so only the latest link works.

**`banned_emails`** — protected record of banned addresses (FR-56, US-44): `email_hash`
(HMAC, PK), `banned_at`. Deliberately **not** linked to `users`: the record must survive the
deletion of the banned account (US-44-S4). Registration and school verification check it.

#### 3.3.2 Profiles and reference data (#25, #28, #29)

**`categories`** — fixed list of activity categories (FR-04, FR-10), seeded by a migration and
shared with the recommendation engine. `id` = `uuid5(CATEGORY_NAMESPACE, key)`, `key`
(unique), `name`, `description`.

**`user_interests`** — a user's interests with experience level (FR-04). Composite PK
`(user_id, category_id)`; `experience_level` ∈ {`beginner`, `intermediate`, `advanced`};
`user_id` CASCADE, `category_id` RESTRICT.

**`universities`** — `id`, `name` (unique). İTÜ is seeded with a fixed ID.

**`university_domains`** — recognised email domains maintained by moderators (FR-52, US-41):
`id`, `domain` (unique, lower-case), `university_id` (FK, CASCADE). Subdomains are accepted
(`ogr.itu.edu.tr` matches `itu.edu.tr`). Removing a domain refuses new verifications but keeps
existing badges.

**`student_verification_requests`** — school verification links, valid 24 hours (FR-07):
`id`, `user_id` (FK, CASCADE, indexed), `university_id` (FK), `email` (nullable), `email_hash`,
`token_hash` (unique), `expires_at`, `used_at`, `created_at`. `email` is kept only while the
link is pending (to show "check your inbox at …") and is set to NULL after confirmation.

#### 3.3.3 Listings (#28)

**`listings`** — activity listings (FR-10 – FR-13, FR-09).

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | uuid | PK | |
| `organizer_id` | uuid | FK → users, CASCADE | The publisher becomes the organizer. |
| `category_id` | uuid | FK → categories | |
| `title`, `description`, `requirements` | varchar(100), text, varchar(500) | | Checked by moderation on create and on text edits (FR-44). |
| `start_time` | timestamptz | NOT NULL | Must be in the future when created or changed. |
| `duration_minutes` | int | `ck_listings_duration` (≥ 15) | |
| `capacity` | int | `ck_listings_capacity` (≥ 2) | Total places **including the organizer** (FR-24). |
| `difficulty` | varchar(20) | CHECK | beginner / intermediate / advanced |
| `location_lat`, `location_lng`, `location_address` | float, float, varchar(200) | NOT NULL | **Exact meeting point**; returned only to the organizer and approved participants (FR-13). |
| `area_district`, `area_city`, `area_center_lat`, `area_center_lng` | varchar, float | NOT NULL | **Public area** derived on the server; every distance and map position for other users uses the area centre, so the exact point cannot be calculated (FR-13). |
| `cost_type`, `cost_amount` | varchar(20), numeric(10,2) | `ck_listings_cost` | `free` ⇒ no amount; `estimated` ⇒ amount ≥ 0 (TRY). No payments in the app. |
| `join_mode` | varchar(20) | CHECK | `approval_required` or `open` (FR-23). |
| `audience` | varchar(20) | CHECK | `everyone`, `verified_students`, `one_university`, `club_members` (FR-09, FR-16). |
| `restricted_university_id` | uuid | FK → universities; `ck_listings_university` | Set if and only if `audience = 'one_university'`. |
| `club_id` | uuid | nullable | Foreign key added with clubs (#40). |
| `status` | varchar(20) | CHECK | Stored states `open`, `full`, `cancelled`, `completed`, `draft`. `started` and `under_review` are derived when reading (from `start_time` and `moderation_status`), so no scheduler is needed to change them. |
| `moderation_status` | varchar(20) | CHECK | `visible`, `under_review`, `removed` (FR-45, FR-49). Flagged content is hidden, never deleted. |
| `schedule_changed_at` | timestamptz | nullable | Last change of date, time or place; participants approved before it may leave without a late-cancellation penalty (FR-26). |
| `cancel_reason`, `cancelled_at`, `created_at`, `updated_at` | | | |

Indexes: `(status, start_time)` for discovery (WBS-8.1); `(organizer_id, created_at)` for the
5-listings-per-day limit (FR-55) and "my listings".

**`listing_parse_requests`** — daily count for filling the listing form from a description (NFR-15.2: 20 per user and Istanbul day): `id`, `user_id` (FK, CASCADE), `created_at`; index `(user_id, created_at)`. The description is not stored. The count is committed before the AI call, so a failed call counts too. Rows of earlier days are deleted on the next request, and account deletion deletes the user's rows.

#### 3.3.4 Participation (#34)

**`join_requests`** — join requests, participations and the waitlist (FR-22 – FR-26).

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | uuid | PK | |
| `listing_id` | uuid | FK → listings, CASCADE | |
| `applicant_id` | uuid | FK → users, CASCADE | |
| — | | `uq_join_requests_listing_applicant (listing_id, applicant_id)` | One request per user and listing (FR-22). A withdrawn or expired request is reused when sent again; a rejected or removed one blocks new requests. |
| `status` | varchar(20) | `ck_join_requests_status` | `pending`, `approved`, `waitlisted`, `offered`, `rejected`, `expired`, `withdrawn`, `removed`. |
| `requested_at` | timestamptz | NOT NULL | **Waitlist order**. Strictly increasing per listing, so two requests never share a position. |
| `message` | varchar(300) | | Optional note to the organizer. |
| `approved_at`, `decided_at`, `reason` | | | |
| `promoted_from_waitlist` | bool | | Used for the late-promotion exemption (FR-26). |
| `offered_at`, `offer_expires_at` | timestamptz | `ck_join_requests_offer`: deadline set ⇔ status `offered` | Waitlist offer: 2 h, 30 min when the start is less than 3 h away, never after the start (FR-25). |
| `last_minute_cancellation` | bool | | Leaving less than 24 h before the start; input to the trust score (FR-37). |
| `created_at`, `updated_at` | timestamptz | | |

Indexes: `(listing_id, status, requested_at)` for capacity counts and the waitlist;
`(applicant_id, requested_at)` for the request limits (FR-55) and "my requests".

**Capacity invariant (FR-24, NFR-12).** *organizer + approved + active offers ≤ capacity.*
A single CHECK cannot express a rule across rows, so the backend enforces it: every operation
that can change the count first locks the listing row with `SELECT … FOR UPDATE`, then counts
and decides. Concurrent requests for the last places are therefore processed one after another.
This was verified against PostgreSQL with 20 simultaneous requests for 2 free places: exactly
2 were approved and 18 waitlisted in order. `listings.status` (`open`/`full`) is updated in the
same transaction.

#### 3.3.5 Notifications and message board

| Table | Purpose and constraints |
|---|---|
| `notifications` | In-app notifications and the push queue (FR-27–FR-29, [PR #71](https://github.com/itu-itis23-baranr22/GetIn/pull/71)). Stores `user_id`, `type`, `title`, `body`, optional target IDs, `read_at` and push retry state. A unique `dedup_key` prevents duplicate reminders. Texts that name another user (join request, leaving, new message) are stored without the name; `actor_id` (FK → users, SET NULL) points to the person, and the name is added when the notification is read or pushed. After an account deletion the text therefore shows "Deleted user" (FR-06.1). |
| `push_tokens` | Expo device tokens for Android or iOS. The token is the primary key and belongs to one user. |
| `disabled_push_types` | Push opt-outs by event type (FR-28). The primary key is `(user_id, type)`. |
| `board_messages` | Per-listing messages (FR-30–FR-32, [PR #72](https://github.com/itu-itis23-baranr22/GetIn/pull/72)). Stores `listing_id`, `author_id`, `body`, `moderation_status`, `created_at`, `updated_at` and `deleted_at`. New messages are polled with the index on `(listing_id, created_at)`; deletions and moderation changes are polled with `changedSince` on the index `(listing_id, updated_at)`. A message is inserted while the listing row is locked, so `created_at` is strictly increasing per listing and polling never skips a message. The foreign key sets `author_id` to NULL on physical deletion. |

#### 3.3.6 Moderation and club requests (#51)

| Table | Purpose and constraints |
|---|---|
| `moderation_cases` | The moderation queue (FR-45, FR-48). `kind` is `flagged_content` (from the automatic check; `reason` is the moderation category) or `report` (user reports; `reason` is the first report's reason) or `club_request` (a club waiting for approval, FR-51). One open case per content and kind. Stores the decision (`restore`, `remove`, `approve`, `reject`, or `suspend` / `ban` when a user report is closed by that action), its reason, the moderator and the time. Replaces the in-memory queue of the moderation service; a flagged item is written in the same transaction as the content. |
| `reports` | User reports of a listing, message or user (FR-47): `case_id`, `reporter_id` (SET NULL on account deletion), `target_type`, `target_id`, `reason` (spam, harassment, unsafe_behaviour, fake_listing, other), optional `comment`. `uq_reports_case_reporter`: a user reports the same open case once (US-29-S2). |
| `moderation_keywords` | Fallback keyword list maintained by moderators (FR-46): `keyword`, `normalized` (unique; lower case, without Turkish diacritics), `category`. Seeded with the default list. |
| `moderator_actions` | Accountability log of every moderator action (NFR-20): `moderator_id`, `action` (restore, remove, suspend, ban, reinstate, domain and keyword changes, …), `target_type`, `target_id`, `reason`, `created_at`. |
| `clubs` | Club requests and approved clubs (FR-14.1, FR-14.2, FR-51): `name`, `name_key` (lower case, without Turkish diacritics), `university_id` (FK), `description`, `logo_url`, `status` (pending, active, rejected), `requested_by_id` (SET NULL on physical deletion), `decided_at`. The partial unique index `uq_clubs_university_id_name_key` allows one pending or active club per name and university. |
| `club_members` | Members and administrators of a club. Composite PK `(club_id, user_id)`, both CASCADE; `role` ∈ {`admin`, `member`}. The applicant becomes the first administrator (FR-14.2). |

**Places of a suspended user.** When a user is suspended or banned, their own upcoming listings are cancelled (FR-50.2). Their requests and places in other users' upcoming activities follow one rule, applied with the listing row locked: if the user will still be suspended at the start, the request ends as `withdrawn` without a penalty and the place is offered to the waitlist; otherwise the place and the waitlist position are kept. No offer is made to a user while they are suspended. The rule is also applied when a suspension is extended or an activity is moved.

#### 3.3.7 Ratings, blocking, clubs, embeddings and push delivery (#90, #95, #104, #86)

| Table | Purpose and constraints |
|---|---|
| `listing_embeddings`, `category_embeddings` | pgvector `vector(768)` embeddings with model name and text hash for recommendation ranking ([PR #90](https://github.com/itu-itis23-baranr22/GetIn/pull/90); see [Section 6.1](#61-recommendation-engine)). |
| `club_membership_requests` | Pending/decided student requests to join a club, with a partial unique index limiting one pending request per user and club; `listings.club_id` carries a foreign key to `clubs` ([PR #95](https://github.com/itu-itis23-baranr22/GetIn/pull/95)). |
| `attendance` | Organizer attendance markings per `(listing_id, user_id)` (`attended` or `no_show`; unmarked participants count as attended once the 24 h window closes, FR-33, [PR #104](https://github.com/itu-itis23-baranr22/GetIn/pull/104)). |
| `ratings` | Blind 1–5 star ratings per `(listing_id, rater_id, ratee_id)` with `rater_id <> ratee_id`; `rater_id` is `SET NULL` on account deletion so ratings survive anonymously (FR-06.6, FR-34–FR-35). |
| `blocks` | User blocks `(blocker_id, blocked_id)` with `blocker_id <> blocked_id`; hides blocker's listings in discovery and prevents new join requests between the two users while preserving existing participations (FR-38). |
| `no_show_disputes` | One dispute per `(listing_id, user_id)` (`pending`, `accepted`, `rejected`), linked into the moderation queue and audit log (FR-57). |
| `push_deliveries` | Per-notification, per-device Expo push delivery state (`pending`, `sent`, `skipped`, `failed`), retry backoff (`attempts`, `next_attempt_at`) and receipt tracking (`ticket_id`, `receipt_deadline_at`; [PR #86](https://github.com/itu-itis23-baranr22/GetIn/pull/86)). |

In review ([PR #124](https://github.com/itu-itis23-baranr22/GetIn/pull/124)): `pending_moderation_checks` for background Gemini re-checking of content that passed only the keyword fallback during an AI outage.

### 3.4 Privacy and data protection

| Data | Protection |
|---|---|
| Passwords | bcrypt hash only. |
| Exact meeting point | Stored on `listings` and returned only to the organizer and approved participants (FR-13). |
| University email address | A pending verification request stores the address for display. On confirmation, the plain-text address is cleared and the user record keeps its HMAC (FR-56). |
| Banned addresses | HMAC only, not linked to any account (FR-56). |
| Email links | Only the SHA-256 of reset and verification tokens is stored; links are single-use and expire. |
| Date of birth | Not stored; registration only requires the adult declaration (FR-58). |
| Account deletion (FR-06) | The account row is anonymised and marked with `deleted_at`, keeping its references for listings and board messages. Deletion clears the profile bio, photo, interests and school verification data, deletes the user's notifications, push tokens and auto-fill counts, removes club memberships, cancels upcoming listings with a notification to their participants, and releases places in upcoming activities to the waitlist. Approved participations in activities that have already started are kept under "Deleted user", because attendance and ratings (FR-06.6) need them. No notification is written for a deleted account. Rating anonymisation is part of the later ratings work. `banned_emails` is independent of the user row (FR-56). |

### 3.5 Migrations

The migrations form one linear chain: each revision depends on the one above it, and a test checks that there is a single head without gaps. A pull request that adds a migration takes the next free number when it is merged.

| Revision | Content | Pull request |
|---|---|---|
| `0001_auth_tables` | `users`, `revoked_tokens`, `login_attempts` | [#64](https://github.com/itu-itis23-baranr22/GetIn/pull/64) |
| `0002_listings` | Seeded `categories`, `universities`, `listings` | [#66](https://github.com/itu-itis23-baranr22/GetIn/pull/66) |
| `0003_student_verification` | University domains, verification and reset tokens, `banned_emails`, verification fields on `users` | [#69](https://github.com/itu-itis23-baranr22/GetIn/pull/69) → [#76](https://github.com/itu-itis23-baranr22/GetIn/pull/76) |
| `0004_participation` | `join_requests` and `listings.schedule_changed_at` | [#70](https://github.com/itu-itis23-baranr22/GetIn/pull/70) → [#76](https://github.com/itu-itis23-baranr22/GetIn/pull/76) |
| `0005_account_deletion` | `users.deleted_at` | [#68](https://github.com/itu-itis23-baranr22/GetIn/pull/68) |
| `0006_notifications` | `notifications`, `push_tokens`, `disabled_push_types` | [#71](https://github.com/itu-itis23-baranr22/GetIn/pull/71) |
| `0007_board_messages` | `board_messages` (with `updated_at`) | [#72](https://github.com/itu-itis23-baranr22/GetIn/pull/72) |
| `0008_moderation` | `clubs`, `club_members`, `moderation_cases`, `reports`, `moderation_keywords` (seeded), `moderator_actions`, suspension fields on `users` | [#78](https://github.com/itu-itis23-baranr22/GetIn/pull/78) |
| `0009_profiles` | `user_interests` and profile fields on `users`. Reuses `categories` and its stable IDs from `0002_listings`. | [#67](https://github.com/itu-itis23-baranr22/GetIn/pull/67) |
| `0010_notification_actor` | `notifications.actor_id`; existing notification texts are rewritten without the name | [#79](https://github.com/itu-itis23-baranr22/GetIn/pull/79) |
| `0011_listing_parse_requests` | `listing_parse_requests` | [#89](https://github.com/itu-itis23-baranr22/GetIn/pull/89) |
| `0012_recommendation_embeddings` | pgvector extension, `listing_embeddings`, `category_embeddings` (`vector(768)`; text on SQLite) | [#90](https://github.com/itu-itis23-baranr22/GetIn/pull/90) |
| `0013_club_memberships` | `club_membership_requests` and the foreign key `listings.club_id` → `clubs` (not added on SQLite) | [#95](https://github.com/itu-itis23-baranr22/GetIn/pull/95) |
| `0014_ratings_trust` | `attendance`, `ratings`, `blocks`, `no_show_disputes`, last-minute cancellation timestamps | [#104](https://github.com/itu-itis23-baranr22/GetIn/pull/104) |
| `0015_push_deliveries` | `push_deliveries` for per-device Expo push delivery and receipt polling | [#86](https://github.com/itu-itis23-baranr22/GetIn/pull/86) |

Revisions 0001–0015 were checked on PostgreSQL 16 (`upgrade head`, `downgrade base`, `upgrade head`, `alembic check`) and are run up and down on SQLite with foreign keys enforced in the tests; changes to `users` and `notifications` use Alembic batch mode so that they also run on SQLite. [PR #124](https://github.com/itu-itis23-baranr22/GetIn/pull/124) adds `0016_moderation_recheck` (`pending_moderation_checks`) on top of `0015_push_deliveries`.

---

## 4. API Design

The full contract is the OpenAPI 3.1 file `docs/api/openapi.yaml` (in review, [PR #62](https://github.com/itu-itis23-baranr22/GetIn/pull/62)); schemas are not repeated here.

### 4.1 Conventions

| Topic | Convention |
|---|---|
| Base path | `/api/v1`; only `/health` and `/health/db` are at the root |
| Style | Resource-oriented REST with JSON; other actions use a verb sub-path, e.g. `POST /join-requests/{id}/approve` |
| Authentication | `Authorization: Bearer <token>`. Missing or invalid token: 401; wrong role: 403 (FR-03); suspended account: 403 `ACCOUNT_SUSPENDED` (FR-50). Where the token is optional, an invalid one is still refused |
| Errors | Problem Details (RFC 9457, `application/problem+json`) with a machine-readable `code`; validation errors add `errors` with `field`, `code` and `message` |
| Pagination | `page` (from 1) and `pageSize` (default 20, max 100); response `items`, `page`, `pageSize`, `totalItems` |
| Message board polling | `after` returns newer messages. `changedSince` returns deleted or re-moderated ones; its next value is `syncedAt` of the last response (FR-31) |
| Identifiers and names | UUIDs; camelCase fields |
| Timestamps | ISO 8601 with offset; responses use `+03:00` |
| Privacy | Exact meeting point only for organizer and approved participants; others get the public area, with distances to its centre in whole kilometres (FR-13) |

```json
{
  "type": "about:blank",
  "title": "Listing full",
  "status": 409,
  "code": "LISTING_FULL",
  "detail": "There are no free places. The request has been moved to the waitlist.",
  "instance": "/api/v1/join-requests/3f2b8c1e-6a4d-4e7b-9c1a-2d5e8f7a9b10/approve"
}
```

| Status | Main codes |
|---|---|
| 400 | `RESET_TOKEN_INVALID`, `VERIFICATION_TOKEN_INVALID` |
| 401 | `UNAUTHENTICATED`, `INVALID_CREDENTIALS` |
| 403 | `FORBIDDEN`, `ACCOUNT_SUSPENDED`, `RESTRICTED_LISTING`, `BOARD_ACCESS_DENIED`, `NOT_VERIFIED_STUDENT`, `BLOCKED`, `NOT_AN_ATTENDEE` |
| 404 | `NOT_FOUND` |
| 409 | `ALREADY_EXISTS`, `ALREADY_REQUESTED`, `LISTING_FULL`, `LISTING_NOT_EDITABLE`, `OFFER_EXPIRED`, `INVALID_REQUEST_STATE`, `ALREADY_MEMBER`, `MEMBERSHIP_ALREADY_REQUESTED`, `NOT_A_MEMBER`, `LAST_ADMIN`, `ATTENDANCE_WINDOW_CLOSED`, `RATING_WINDOW_CLOSED`, `ALREADY_RATED`, `DISPUTE_ALREADY_EXISTS` |
| 422 | `VALIDATION_FAILED`, `UNRECOGNISED_DOMAIN` |
| 429 | `TOO_MANY_LOGIN_ATTEMPTS`, `RATE_LIMITED`, `DAILY_LIMIT_REACHED` |
| 503 | `AI_SERVICE_UNAVAILABLE` |

### 4.2 Endpoint overview

Roles: P = public, U = signed-in user, O = organizer, A = approved participant, C = club administrator, M = moderator. Status on 2026-12-12: implemented = merged into `develop`.

| Resource | Endpoints | Role | Requirements | Status |
|---|---|---|---|---|
| Health | `GET /health`, `/health/db` (at the root, not under `/api/v1`) | P | — | implemented |
| Auth | `POST /auth/register`, `/auth/login`, `/auth/logout` | P, U | FR-01, FR-02, FR-58 | implemented |
| Password reset | `POST /auth/password-reset/request`, `/confirm` | P | FR-05 | implemented |
| Own account | `GET`, `PATCH`, `DELETE /users/me` | U | FR-04, FR-06 | implemented |
| Public profile | `GET /users/{id}` | U | FR-53 | implemented |
| Student verification | `POST /users/me/student-verification`, `/student-verification/confirm` | U, P | FR-07, FR-08, FR-56 | implemented |
| Blocking | `GET /users/me/blocks`; `PUT`, `DELETE /users/{id}/block` | U | FR-38 | implemented |
| Reference data | `GET /categories`, `/universities` | P | FR-04, FR-07 | implemented |
| Listings | `POST /listings`; `GET`, `PATCH /listings/{id}`; `POST /listings/{id}/cancel` | U, P, O | FR-09–FR-13 | implemented |
| Discovery and search | `GET /listings` with `q`, `category`, `from`, `to`, `difficulty`, `freeOnly`, `maxCost`, `lat`, `lng`, `radiusKm`, `clubId`; own listings with `organizer=me` and `status` | P, U | FR-13, FR-17–FR-21 | implemented |
| Listing auto-fill | `POST /listings/parse-description` | U | FR-41–FR-43 | implemented |
| Join requests | `POST`, `GET /listings/{id}/join-requests`; `GET /users/me/join-requests` | U, O | FR-22–FR-25 | implemented |
| Request actions | `POST /join-requests/{id}/approve`, `/reject`, `/remove`, `/withdraw`, `/offer/accept`, `/offer/decline` | O, U | FR-23–FR-26 | implemented |
| Participants | `GET /listings/{id}/participants` | O, A | FR-30, FR-53 | implemented |
| Clubs | `POST /clubs`; `GET /clubs` (with `q`, `universityId`); `GET /clubs/{id}` | U, P | FR-14, FR-17 | implemented |
| Club membership and members | `GET`, `POST /clubs/{id}/membership-requests`; `POST /clubs/{id}/membership-requests/{requestId}/accept`, `/reject`; `GET /clubs/{id}/members`; `PATCH`, `DELETE /clubs/{id}/members/{userId}`; `DELETE /clubs/{id}/members/me` | U, C | FR-15, FR-17 | implemented |
| Message board | `GET`, `POST /listings/{id}/messages`; `DELETE /listings/{id}/messages/{messageId}` | O, A | FR-30–FR-32 | implemented |
| Attendance and ratings | `GET`, `PUT /listings/{id}/attendance`; `GET /listings/{id}/ratings/mine`; `POST /listings/{id}/ratings`, `/no-show-dispute` | O, A | FR-33–FR-36, FR-57 | implemented |
| Recommendations | `GET /recommendations` | U | FR-39, FR-40 | implemented |
| Notifications | `GET /notifications`; `POST /notifications/{id}/read`, `/notifications/read-all` | U | FR-27, FR-29 | implemented |
| Push settings | `GET`, `PUT /users/me/notification-preferences`; `POST /users/me/push-tokens`; `DELETE /users/me/push-tokens/{token}` | U | FR-28 | implemented |
| Reports | `POST /reports` | U | FR-47 | implemented |
| Moderation | `GET /moderation/queue` (reports with their reporters), `/moderation/audit-log`; `POST /moderation/cases/{id}/decision`, `/moderation/club-requests/{id}/decision` | M | FR-45, FR-48, FR-49, FR-51, NFR-20 | implemented |
| Suspension | `GET /moderation/suspensions`; `PUT`, `DELETE /moderation/users/{id}/suspension` | M | FR-50, FR-56, NFR-20 | implemented |
| Moderation lists | `GET`, `POST /moderation/university-domains`, `/moderation/keywords`; `DELETE /moderation/university-domains/{id}`, `/moderation/keywords/{id}` | M | FR-46, FR-52 | implemented |
| Dispute decision | `POST /moderation/disputes/{id}/decision` | M | FR-57 | implemented |

---

## 5. Class and Sequence Diagrams

### 5.1 Class diagrams

The backend is a layered monolith (Section 2.3): routers in `backend/app/api/routers/` parse requests and call the business rules in `backend/app/services/`, which read and write through SQLAlchemy models (`backend/app/models/`) and a few repository modules. Services are plain modules whose functions take a database `Session`; the diagrams show them as `<<module>>` boxes. Content moderation and recommendations are packages with real classes behind small interfaces (`TextClassifier`, `KeywordStore`, `ModerationQueue`, `Embedder`), so the AI service can be replaced in tests or fail without breaking the calling module (NFR-11).

The diagrams show the backend as it is on `develop` on 2026-12-13 (last merged backend change: [PR #142](https://github.com/itu-itis23-baranr22/GetIn/pull/142)): accounts and verification, profiles, listings and participation, notifications with Expo push delivery and the message board, moderation, recommendations, clubs, and attendance, ratings and trust. Work that is still in review, such as the moderation recheck of [PR #124](https://github.com/itu-itis23-baranr22/GetIn/pull/124), is not drawn. Attributes are limited to those that explain a relation or a rule; the full column lists are in Section 3.3. A class that belongs to another diagram appears as an empty box, or with only the members that matter for the relation.

#### 5.1.1 Accounts, sign-in and school verification (#24, #29)

A `User` is one account (FR-01). Verified-student status is a relation to a `University` and not a role (Requirements Specification 2.1). Token and address values are stored only as hashes (Section 3.1).

```mermaid
classDiagram
    direction LR
    class User {
        +UUID id
        +str email
        +str display_name
        +UserRole role
        +datetime verified_at
        +datetime sessions_valid_from
        +datetime suspended_until
        +datetime banned_at
    }
    class UserRole {
        <<enumeration>>
        PARTICIPANT
        MODERATOR
    }
    class University {
        +UUID id
        +str name
    }
    class UniversityDomain {
        +UUID id
        +str domain
    }
    class StudentVerificationRequest {
        +str email_hash
        +str token_hash
        +datetime expires_at
        +datetime used_at
    }
    class PasswordResetToken {
        +str token_hash
        +datetime expires_at
        +datetime used_at
    }
    class RevokedToken {
        +UUID jti
        +datetime expires_at
    }
    class LoginAttempt {
        +str email
        +bool succeeded
        +datetime attempted_at
    }
    class BannedEmail {
        +str email_hash
    }
    class AuthService {
        <<module>>
        +register(db, data)
        +login(db, data)
        +logout(db, claims)
    }
    class VerificationService {
        <<module>>
        +request_verification(db, user, email)
        +confirm_verification(db, token)
        +add_domain(db, domain, university_id, university_name)
        +remove_domain(db, domain_id)
    }
    class PasswordResetService {
        <<module>>
        +request_reset(db, normalized_email)
        +confirm_reset(db, token, new_password)
    }
    class Bans {
        <<module>>
        +is_email_banned(db, normalized_email)
        +ban_addresses(db, user)
    }
    class EmailSender {
        <<interface>>
        +send(message)
    }
    class ConsoleEmailSender
    User --> UserRole
    User "0..*" --> "0..1" University : verified_university
    University "1" *-- "1..*" UniversityDomain : domains
    StudentVerificationRequest "0..*" --> "1" User
    StudentVerificationRequest "0..*" --> "1" University
    PasswordResetToken "0..*" --> "1" User
    RevokedToken "0..*" --> "1" User
    AuthService ..> User : creates and loads
    AuthService ..> RevokedToken : sign-out
    AuthService ..> LoginAttempt : lock-out count
    AuthService ..> Bans : checks the address
    VerificationService ..> StudentVerificationRequest
    VerificationService ..> UniversityDomain : finds the university
    PasswordResetService ..> PasswordResetToken
    Bans ..> BannedEmail
    EmailSender <|.. ConsoleEmailSender
    VerificationService ..> EmailSender : builds the message
    PasswordResetService ..> EmailSender : builds the message
```

`AuthService`, `VerificationService` and `PasswordResetService` only build an `EmailMessage`. The router hands it to `send_safely(sender, message)` as a background task, so a failing mail provider never fails the request (NFR-11).

#### 5.1.2 Profile and interests (#25)

The profile fields live on `User`. Interests are an association class between `User` and `Category` that carries the experience level (FR-04). A bio is checked by the moderation service before it becomes visible (FR-44).

```mermaid
classDiagram
    direction LR
    class User {
        +str photo_url
        +str bio
        +BioStatus bio_status
    }
    class UserInterest {
        +ExperienceLevel experience_level
    }
    class Category {
        +UUID id
        +str key
        +str name
        +str description
    }
    class ExperienceLevel {
        <<enumeration>>
        BEGINNER
        INTERMEDIATE
        ADVANCED
    }
    class BioStatus {
        <<enumeration>>
        VISIBLE
        UNDER_REVIEW
        REMOVED
    }
    class ProfileService {
        <<module>>
        +update_profile(db, user, data, moderation)
        +get_public_profile(db, user_id)
    }
    User "1" *-- "0..*" UserInterest : interests
    UserInterest "0..*" --> "1" Category
    UserInterest --> ExperienceLevel
    User --> BioStatus
    ProfileService ..> User : updates
    ProfileService ..> UserInterest : replaces the list
    ProfileService ..> ModerationService : checks the bio
```

#### 5.1.3 Listings and participation (#28, #34)

A `Listing` belongs to one organizer and one category and owns its `JoinRequest`s. A `JoinRequest` is the single record for a request, an approved participation, a waitlist entry and an open offer; its `status` moves between the states below. The number of occupied places is computed, not stored: organizer + approved requests + offers that have not expired (FR-24).

```mermaid
classDiagram
    direction LR
    class Listing {
        +UUID id
        +str title
        +datetime start_time
        +int capacity
        +JoinMode join_mode
        +Audience audience
        +ListingStatus status
        +ModerationStatus moderation_status
    }
    class JoinRequest {
        +JoinRequestStatus status
        +datetime requested_at
        +datetime offer_expires_at
        +bool promoted_from_waitlist
        +bool last_minute_cancellation
    }
    class JoinRequestStatus {
        <<enumeration>>
        PENDING
        APPROVED
        WAITLISTED
        OFFERED
        REJECTED
        EXPIRED
        WITHDRAWN
        REMOVED
    }
    class ListingStatus {
        <<enumeration>>
        DRAFT
        UNDER_REVIEW
        OPEN
        FULL
        STARTED
        COMPLETED
        CANCELLED
    }
    class JoinMode {
        <<enumeration>>
        OPEN
        APPROVAL_REQUIRED
    }
    class Audience {
        <<enumeration>>
        EVERYONE
        VERIFIED_STUDENTS
        ONE_UNIVERSITY
        CLUB_MEMBERS
    }
    class Category
    class University
    class ListingService {
        <<module>>
        +create_listing(db, organizer, data, moderation)
        +update_listing(db, listing_id, user, data, moderation)
        +cancel_listing(db, listing_id, user, reason)
        +get_visible_listing(db, listing_id, viewer)
        +effective_status(listing, now)
    }
    class ParticipationService {
        <<module>>
        +create_request(db, listing_id, user, message)
        +approve(db, request_id, user)
        +reject(db, request_id, user, reason)
        +remove(db, request_id, user, reason)
        +withdraw(db, request_id, user)
        +accept_offer(db, request_id, user)
        +decline_offer(db, request_id, user)
        +refresh(listing, now)
        +refresh_due_listings(db, now)
        +refresh_listings_of(db, user_id, now)
        +withdraw_all_for_user(db, user_id, now)
    }
    class NotificationService {
        <<module>>
    }
    class User {
        +datetime suspended_until
        +datetime banned_at
        +is_suspended_at(moment) bool
    }
    Listing "0..*" --> "1" User : organizer
    Listing "0..*" --> "1" Category
    Listing "0..*" --> "0..1" University : restricted_university
    Listing "1" *-- "0..*" JoinRequest : join_requests
    JoinRequest "0..*" --> "1" User : applicant
    Listing --> ListingStatus
    Listing --> JoinMode
    Listing --> Audience
    JoinRequest --> JoinRequestStatus
    ListingService ..> Listing
    ListingService ..> ModerationService : checks title and description
    ListingService ..> NotificationService : change, cancel, review
    ParticipationService ..> JoinRequest
    ParticipationService ..> Listing : locks and syncs status
    ParticipationService ..> NotificationService : one notice per transition
    ParticipationService ..> User : is_suspended_at
```

`ParticipationService.refresh(listing, now)` is the single place where time-dependent state is settled: it applies suspensions, expires offers that were not answered, offers free places to the waitlist in queue order and recomputes the listing status (`OPEN` or `FULL`). Every operation calls it first. The background job calls `refresh_due_listings` for listings with an overdue offer, a started listing with open requests, a free place with someone on the waitlist whose suspension has ended, or a participant who will still be suspended at the start.

Suspensions and bans (FR-50) are part of the same rule, so they also hold when the start time or the length of a suspension changes. A user who is still suspended or banned at the start time loses the request or place without a penalty (status `WITHDRAWN`, no last-minute cancellation); if the place was approved the organizer is told (`participant_left`) and the place is offered to the waitlist. A user whose suspension ends before the start keeps the place and the queue position, but is skipped for offers while suspended, because they cannot answer; an open offer goes back to `WAITLISTED` and moves to the next in line. When a moderator suspends someone, `ModerationAdmin.suspend` calls `refresh_listings_of`, which locks that user's upcoming listings in a fixed order and applies the rule at once. On account deletion (US-06), `withdraw_all_for_user` withdraws all of the user's active requests without a penalty and runs `refresh` on each listing, so freed places go to the waitlist.

#### 5.1.4 Notifications, push delivery and message board (#42, #45, #86)

```mermaid
classDiagram
    direction LR
    class Notification {
        +UUID id
        +str type
        +str title
        +str body
        +text() str
        +datetime read_at
        +PushStatus push_status
        +int push_attempts
        +datetime push_next_attempt_at
        +str dedup_key
    }
    class PushStatus {
        <<enumeration>>
        PENDING
        SENT
        SKIPPED
        FAILED
    }
    class PushDelivery {
        +str token_key
        +PushStatus status
        +int attempts
        +datetime next_attempt_at
        +str ticket_id
        +datetime receipt_deadline_at
    }
    class PushToken {
        +str token
        +str platform
    }
    class DisabledPushType {
        +str type
    }
    class BoardMessage {
        +UUID id
        +str body
        +str moderation_status
        +datetime deleted_at
    }
    class User
    class Listing
    class JoinRequest
    class NotificationService {
        <<module>>
        +notify(db, user_id, type, title, body, actor_id)
        +send_reminders(db, now)
        +deliver_pending_pushes(db, sender, now, limit)
        +list_for_user(db, user_id, unread_only, page, page_size)
        +mark_read(db, user_id, notification_id)
        +set_preferences(db, user_id, prefs)
        +register_token(db, user_id, token, platform)
    }
    class BoardService {
        <<module>>
        +list_messages(db, listing_id, user, after, limit)
        +changed_messages(db, listing_id, user, since, limit)
        +post_message(db, listing_id, user, body, moderation)
        +delete_message(db, listing_id, message_id, user)
    }
    class PushSender {
        <<interface>>
        +send(message)
    }
    class LoggingPushSender
    class ExpoPushSender {
        +send(message) list
        +get_receipts(ticket_ids) dict
    }
    class PushMessage {
        +list tokens
        +str title
        +str body
        +dict data
    }
    class PushTicket {
        +str ticket_id
        +str error
        +bool retryable
    }
    class PushReceipt {
        +bool accepted
        +str error
        +bool retryable
    }
    class ExpoDelivery {
        <<module>>
        +deliver_expo_pushes(db, sender, now, limit)
    }
    class Jobs {
        <<module>>
        +run_once(push_sender, embedder, embedding_backoff)
        +background_jobs(app)
    }
    Notification "0..*" --> "1" User : recipient
    Notification "0..*" --> "0..1" User : actor
    Notification "0..*" --> "0..1" Listing
    Notification "0..*" --> "0..1" JoinRequest
    PushToken "0..*" --> "1" User
    DisabledPushType "0..*" --> "1" User
    BoardMessage "0..*" --> "1" Listing
    BoardMessage "0..*" --> "0..1" User : author
    NotificationService ..> Notification
    NotificationService ..> PushToken
    NotificationService ..> DisabledPushType : skips switched-off types
    NotificationService ..> PushSender : delivers pushes
    PushSender <|.. LoggingPushSender
    PushSender <|.. ExpoPushSender
    PushSender ..> PushMessage : sends
    ExpoPushSender ..> PushTicket : one per device
    ExpoPushSender ..> PushReceipt : reads
    Notification --> PushStatus
    Notification "1" *-- "0..*" PushDelivery : one per device
    PushDelivery --> PushStatus
    NotificationService ..> ExpoDelivery : when the sender is ExpoPushSender
    ExpoDelivery ..> PushDelivery
    ExpoDelivery ..> ExpoPushSender : send, get_receipts
    ExpoDelivery ..> PushToken : deletes DeviceNotRegistered
    ExpoDelivery ..> DisabledPushType : skips switched-off types
    BoardService ..> BoardMessage
    BoardService ..> NotificationService : new_message, message_under_review
    BoardService ..> ModerationService : checks every message
    Jobs ..> NotificationService : reminders and pending pushes
    Jobs ..> ParticipationService : refresh_due_listings
```

`notify` writes the in-app notification in the caller's transaction, so it commits or rolls back together with the change that caused it. The push is sent later by `Jobs`, never in the request. When another user caused the event (a join request, a participant leaving, a board message), their name is not stored in the notification: `notify` gets an `actor_id`, `body` holds only the rest of the sentence, and `text()` puts the actor's current display name in front of it when the notification is read or pushed. Account deletion renames the account to "Deleted user", so old notifications show that name instead of the person's (FR-06.1). A `dedup_key` stops the same event from creating two notifications. Push preferences are stored as the list of types a user switched off, so a new notification type is on by default (FR-27 – FR-29).

Push delivery uses an outbox ([PR #86](https://github.com/itu-itis23-baranr22/GetIn/pull/86), FR-28). `build_push_sender` returns `ExpoPushSender` when the `push_sender` setting is `expo`, otherwise `LoggingPushSender`, which only writes a log line (local development and tests). With Expo, `deliver_pending_pushes` hands the due notifications to `deliver_expo_pushes`, which keeps one `PushDelivery` row per device; `token_key` is the SHA-256 of the device token, so the token itself is not stored twice. A device gets a `PushTicket` when the message is sent and a `PushReceipt` when the ticket is checked, first after 15 minutes and at the latest 23 hours after sending. Retryable errors are retried with an exponential backoff that starts at one minute, at most five attempts; a `DeviceNotRegistered` error deletes the token. When no device is pending any more, `Notification.push_status` becomes `sent` if one device received the push, `failed` if a device failed, and `skipped` otherwise (type switched off or no device).

#### 5.1.5 Content moderation (#51, WBS-14)

Other modules never classify text themselves. They build a `ContentRef` and call `ModerationService.check`, then apply the returned `Visibility` to their own record. The AI classifier is optional: without an API key or when it is unavailable the keyword list is used (FR-46).

```mermaid
classDiagram
    direction LR
    class ModerationService {
        +check(ref) ModerationResult
    }
    class ContentRef {
        +ContentType content_type
        +str content_id
        +str text
        +bool is_edit
        +bool has_approved_participants
    }
    class ModerationResult {
        +ModerationCategory category
        +CheckSource source
        +Visibility visibility
        +str case_id
    }
    class TextClassifier {
        <<interface>>
        +classify(text) ModerationCategory
    }
    class GeminiClassifier
    class KeywordStore {
        <<interface>>
        +all() list
    }
    class DbKeywordStore
    class InMemoryKeywordStore
    class ModerationQueue {
        <<interface>>
        +flag(content_type, content_id, category, source)
        +get(case_id)
        +open_cases()
    }
    class DbModerationQueue
    class InMemoryModerationQueue
    class ModerationCaseRecord {
        +UUID id
        +str kind
        +str content_type
        +UUID content_id
        +str status
        +str decision
    }
    class Report {
        +str target_type
        +UUID target_id
        +str reason
    }
    class ModerationKeyword {
        +str keyword
        +str normalized
        +str category
    }
    class ModeratorAction {
        +str action
        +str target_type
        +UUID target_id
        +str reason
    }
    class ModerationAdmin {
        <<module>>
        +create_report(db, reporter, target_type, target_id, reason, comment)
        +queue(db, kinds, status, page, page_size)
        +decide(db, moderator, case_id, action, reason)
        +decide_club_request(db, moderator, club_id, decision, reason)
        +decide_dispute(db, moderator, dispute_id, decision, reason)
        +suspend(db, moderator, user_id, permanent, until, reason)
        +reinstate(db, moderator, user_id, reason)
        +add_keyword(db, moderator, keyword, category)
        +audit_log(db, page, page_size)
    }
    class User
    ModerationService ..> ContentRef : reads
    ModerationService ..> ModerationResult : returns
    ModerationService o-- TextClassifier : optional
    ModerationService o-- KeywordStore : fallback
    ModerationService o-- ModerationQueue
    TextClassifier <|.. GeminiClassifier
    KeywordStore <|.. DbKeywordStore
    KeywordStore <|.. InMemoryKeywordStore
    ModerationQueue <|.. DbModerationQueue
    ModerationQueue <|.. InMemoryModerationQueue
    DbModerationQueue ..> ModerationCaseRecord
    DbKeywordStore ..> ModerationKeyword
    Report "0..*" --> "1" ModerationCaseRecord : case
    Report "0..*" --> "0..1" User : reporter
    ModerationCaseRecord "0..*" --> "0..1" User : decided_by
    ModeratorAction "0..*" --> "0..1" User : moderator
    ModerationAdmin ..> ModerationCaseRecord : decides
    ModerationAdmin ..> Report : creates
    ModerationAdmin ..> ModeratorAction : audit entry per action
    ModerationAdmin ..> ParticipationService : suspend applies FR-50 to the user's listings
```

The `InMemory` implementations are used by unit tests; the application wires the `Db` implementations per request (`get_moderation_service`), so a flagged case is written in the same transaction as the content it belongs to. Besides flagged content and reports, the queue holds club requests and no-show disputes (`kind` `club_request` and `no_show_dispute`); `decide` refuses them, and the moderator decides them with `decide_club_request` (5.1.7) and `decide_dispute` (5.1.8). Reinstating a user also needs a reason ([PR #142](https://github.com/itu-itis23-baranr22/GetIn/pull/142)). Only the text of the content is sent to the AI service, wrapped as a JSON string, and the reply must be exactly one known category (NFR-17); no identifiers or personal data leave the system (NFR-05).

#### 5.1.6 Recommendations (WBS-12, #35, #90)

`GET /recommendations` (FR-39, FR-40) is served by the router `RecommendationsRouter` (`api/routers/recommendations.py`), which calls `recommend_for` in the service module `Recommendations` (`services/recommendations.py`). The engine in `backend/app/recommendations/` works on plain value objects, not on the SQLAlchemy models. A request never calls the AI service: the vectors are computed beforehand by the background job and stored with pgvector (NFR-11).

```mermaid
classDiagram
    direction LR
    class RecommendationsRouter {
        <<module>>
        +get_recommendations(user, db)
    }
    class Recommendations {
        <<module>>
        +recommend_for(db, user, now, model, use_pgvector)
    }
    class RecommendationService {
        +user_vector(user) Vector
        +rank(user, eligible) list
        +recommend(user, candidates, now) RecommendationResult
    }
    class UserContext {
        +interest_category_ids
        +history
    }
    class HistoryItem {
        +category_id
        +embedding
    }
    class ListingCandidate {
        +category_id
        +start_time
        +embedding
    }
    class Eligibility {
        <<module>>
        +is_recommendable(listing, user, now)
    }
    class RecommendationResult {
        +status ResultStatus
        +items
    }
    class Embedder {
        <<interface>>
        +embed(texts) list
    }
    class GeminiEmbedder
    class ListingEmbeddings {
        <<module>>
        +refresh(db, embedder, now, backoff)
    }
    class Backoff
    class ListingEmbedding {
        +str model
        +str text_hash
        +embedding
    }
    class CategoryEmbedding {
        +str model
        +embedding
    }
    class Listing
    class Category
    class ParticipationService {
        <<module>>
        +joinable_conditions(user, now, club_ids)
    }
    class Jobs {
        <<module>>
    }
    RecommendationsRouter ..> Recommendations : recommend_for
    Recommendations ..> ParticipationService : eligibility in SQL
    Recommendations ..> RecommendationService : user_vector, rank
    Recommendations ..> ListingEmbedding : pgvector distance
    Recommendations ..> CategoryEmbedding : category vectors
    RecommendationService ..> UserContext : reads
    UserContext *-- HistoryItem : history
    RecommendationService ..> ListingCandidate : ranks by cosine similarity
    RecommendationService ..> Eligibility : recommend filters
    RecommendationService ..> RecommendationResult : returns
    ListingEmbedding "0..1" --> "1" Listing
    CategoryEmbedding "0..1" --> "1" Category
    Embedder <|.. GeminiEmbedder
    Jobs ..> ListingEmbeddings : refresh
    ListingEmbeddings ..> Embedder : missing or outdated vectors
    ListingEmbeddings ..> ListingEmbedding
    ListingEmbeddings ..> CategoryEmbedding
    ListingEmbeddings o-- Backoff : skips rounds after errors
```

`recommend_for` returns at most 10 upcoming listings (FR-39). The eligible listings are filtered in SQL with `ParticipationService.joinable_conditions` (visible, not started, not the user's own, no active or rejected request, audience and blocking rules) plus status `open`, because a full listing is not recommended. The user vector is the mean of the user's interest category vectors, plus 0.2 times the mean of the embeddings of listings the user was approved for (`HistoryItem`; the category vector when a listing has no embedding); without such history the basis is `interests` only (FR-40). On PostgreSQL the listings are ordered by pgvector distance in one query; on other databases (the SQLite tests) `RecommendationService.rank` orders the same candidates, with the same result. Listings without an embedding are added at the end if they are in one of the user's interest categories. A user without interests gets an empty list (UC-16 E1). Only vectors of the configured embedding model are used, because vectors of two models cannot be compared. `recommend` with `Eligibility` is the in-memory path of the engine and is used by its unit tests.

#### 5.1.7 Clubs (#95, #110)

A verified student requests a club for the university they are verified at. The club is stored as `PENDING` and enters the moderation queue in the same transaction (`kind` `club_request`, FR-51); until a moderator approves it, only the requester and moderators see it. A listing with a `club_id` is an official event of the club (FR-16).

```mermaid
classDiagram
    direction LR
    class Club {
        +UUID id
        +str name
        +str name_key
        +ClubStatus status
        +datetime decided_at
    }
    class ClubStatus {
        <<enumeration>>
        PENDING
        ACTIVE
        REJECTED
    }
    class ClubMember {
        +ClubRole role
        +datetime created_at
    }
    class ClubRole {
        <<enumeration>>
        ADMIN
        MEMBER
    }
    class MembershipRequest {
        +UUID id
        +str message
        +MembershipRequestStatus status
        +datetime decided_at
    }
    class MembershipRequestStatus {
        <<enumeration>>
        PENDING
        ACCEPTED
        REJECTED
    }
    class University
    class User {
        +UUID verified_university_id
    }
    class Listing {
        +UUID club_id
        +Audience audience
    }
    class ModerationCaseRecord {
        +str kind
    }
    class ClubService {
        <<module>>
        +request_club(db, user, name, university_id, description)
        +request_membership(db, club_id, user, message)
        +decide_membership(db, club_id, request_id, user, accept)
        +set_role(db, club_id, user, member_id, role)
        +remove_member(db, club_id, user, member_id)
        +leave(db, club_id, user)
        +check_can_publish(db, club_id, user, lock)
        +remove_user(db, user_id, now)
    }
    class ModerationAdmin {
        <<module>>
        +decide_club_request(db, moderator, club_id, decision, reason)
    }
    class ListingService {
        <<module>>
    }
    class ParticipationService {
        <<module>>
        +member_club_ids(db, user_id)
        +withdraw_from_club_events(db, club_id, user_id, now)
    }
    class NotificationService {
        <<module>>
    }
    Club "0..*" --> "1" University
    Club "0..*" --> "0..1" User : requested_by
    Club "1" *-- "0..*" ClubMember : members
    ClubMember "0..*" --> "1" User
    Club "1" *-- "0..*" MembershipRequest
    MembershipRequest "0..*" --> "1" User
    Listing "0..*" --> "0..1" Club : official event
    Club --> ClubStatus
    ClubMember --> ClubRole
    MembershipRequest --> MembershipRequestStatus
    ClubService ..> Club
    ClubService ..> ClubMember
    ClubService ..> MembershipRequest
    ClubService ..> ModerationCaseRecord : club_request case
    ClubService ..> User : verified_university_id of administrators
    ClubService ..> ParticipationService : withdraw_from_club_events
    ClubService ..> NotificationService : membership_requested
    ModerationAdmin ..> Club : approve or reject
    ModerationAdmin ..> ClubMember : requester becomes the first admin
    ModerationAdmin ..> NotificationService : club_request_decided
    ListingService ..> ClubService : check_can_publish
    ParticipationService ..> ClubMember : club_members audience
```

When a moderator approves a request with `decide_club_request`, the club becomes `ACTIVE` and the requester its first `ADMIN` (FR-14.2); a rejection needs a reason. The partial unique index on `name_key` allows one pending or active club with the same name per university, so a rejected name can be requested again. Any signed-in user can ask to join an active club (FR-17.2); a user has at most one pending `MembershipRequest` per club. Administrators accept or reject requests, remove members and appoint other administrators (FR-15).

An administrator must be a verified student of the club's university ([PR #121](https://github.com/itu-itis23-baranr22/GetIn/pull/121), #110, FR-14.1): `set_role` refuses to make any other member an administrator. A club always keeps at least one administrator (FR-15.5): the last administrator cannot step down, leave or be removed. If the last administrator deletes their account, `remove_user` makes the oldest member who is a verified student of the club's university the administrator; if there is no such member, the club is closed (`REJECTED`). Only an administrator can publish an event of the club (`check_can_publish`, FR-16.1). `create_listing` repeats the check with `lock` after the moderation check, which can take a while; the member row then stays locked until the listing is saved, so the role cannot be removed in between. An event with the audience `CLUB_MEMBERS` is open only to members (`member_club_ids`). A member who leaves or is removed loses their open requests, waitlist places and offers in the club's members-only upcoming events, without a penalty; an approved place is kept (FR-16.2).

#### 5.1.8 Attendance, ratings, trust and blocking (#49, #104)

Ratings and the trust score follow a timeline that starts at the end of the activity, E = `start_time` + `duration_minutes` (FR-33, FR-34). At E the listing becomes `COMPLETED` and the organizer is reminded to take attendance. Until E + 24 h the organizer marks approved participants as `ATTENDED` or `NO_SHOW`. After that, attendance is final, unmarked participants count as attended, and the rating window opens. Until E + 72 h every attendee can rate every other attendee once with 1 – 5 stars. Attendees are the organizer and approved participants who are not no-shows. No-shows can neither rate nor be rated.

```mermaid
classDiagram
    direction LR
    class Attendance {
        +AttendanceStatus status
        +datetime marked_at
    }
    class AttendanceStatus {
        <<enumeration>>
        ATTENDED
        NO_SHOW
    }
    class Rating {
        +UUID id
        +int stars
        +datetime created_at
    }
    class Block {
        +datetime created_at
    }
    class NoShowDispute {
        +UUID id
        +str explanation
        +DisputeStatus status
        +datetime decided_at
        +str decision_reason
    }
    class DisputeStatus {
        <<enumeration>>
        PENDING
        ACCEPTED
        REJECTED
    }
    class Listing {
        +datetime start_time
        +int duration_minutes
        +bool late_cancellation
        +datetime cancelled_at
    }
    class JoinRequest {
        +JoinRequestStatus status
        +bool last_minute_cancellation
        +datetime last_minute_cancelled_at
    }
    class User
    class ModerationCaseRecord {
        +str kind
    }
    class Trust {
        +float score
        +int rating_count
        +bool is_new_member
        +bool often_cancels
    }
    class RatingService {
        <<module>>
        +mark_attendance(db, listing_id, user, entries)
        +rating_tasks(db, listing_id, user)
        +rate(db, listing_id, user, ratee_id, stars)
        +dispute_no_show(db, listing_id, user, explanation)
        +apply_dispute_decision(db, moderator, dispute, listing, decision, reason, now)
        +process_due(db, now)
    }
    class TrustService {
        <<module>>
        +trust_of(db, user, now) Trust
        +score_from(ratings, penalty) float
        +block(db, user, target_id)
        +unblock(db, user, target_id)
        +blocked_between(db, first, second) bool
    }
    class ModerationAdmin {
        <<module>>
        +decide_dispute(db, moderator, dispute_id, decision, reason)
    }
    class ParticipationService {
        <<module>>
    }
    class NotificationService {
        <<module>>
    }
    class Jobs {
        <<module>>
    }
    Listing "1" *-- "0..*" JoinRequest : join_requests
    JoinRequest "0..*" --> "1" User : applicant
    Attendance "0..*" --> "1" Listing
    Attendance "0..*" --> "1" User : participant
    Attendance --> AttendanceStatus
    Rating "0..*" --> "1" Listing
    Rating "0..*" --> "0..1" User : rater
    Rating "0..*" --> "1" User : ratee
    Block "0..*" --> "1" User : blocker
    Block "0..*" --> "1" User : blocked
    NoShowDispute "0..*" --> "1" Listing
    NoShowDispute "0..*" --> "1" User : participant
    NoShowDispute "0..*" --> "0..1" User : decided_by
    NoShowDispute --> DisputeStatus
    ModerationCaseRecord ..> NoShowDispute : no_show_dispute case
    RatingService ..> JoinRequest : approved participants
    RatingService ..> Attendance : marks
    RatingService ..> Rating
    RatingService ..> NoShowDispute
    RatingService ..> ModerationCaseRecord : opens and resolves the case
    RatingService ..> NotificationService : marked_no_show, rating_window_opened, dispute_decided
    TrustService ..> Rating : closed rating windows only
    TrustService ..> Attendance : no-shows
    TrustService ..> JoinRequest : last-minute cancellations
    TrustService ..> Listing : late cancellations
    TrustService ..> Block
    TrustService ..> Trust : computes
    ModerationAdmin ..> RatingService : lock_dispute, apply_dispute_decision
    ParticipationService ..> TrustService : blocked_between, no_block_with_organizer
    Jobs ..> RatingService : process_due
```

**Trust score.** The trust score is not stored; `trust_of` computes it from the records on every read and keeps it in the database session until the next commit or rollback, because one response can show the same user many times (FR-35, FR-36). Only ratings from activities whose rating window has closed count, and with fewer than three of them the user is a "New member" without a score. The score is the average of these ratings minus the penalties (FR-37), limited to 0 – 5 and rounded to one decimal. The penalty is 0.5 for each `NO_SHOW` and 0.25 for each late cancellation. A late cancellation is either a participant leaving at the last minute (`JoinRequest.last_minute_cancellation`) or an organizer cancelling late (`Listing.late_cancellation`). Every event is counted once from its own record, so it cannot be punished twice. The "Often cancels" badge appears after at least three no-shows or late cancellations in the last 90 days (FR-54). A block (FR-38) hides the blocker's listings from the blocked user in discovery, search and recommendations, and stops new join requests between the two users; earlier participations stay.

**No-show dispute.** A participant marked as `NO_SHOW` is notified and can dispute the marking once, until the rating window closes (FR-57). `dispute_no_show` writes a `PENDING` dispute and a moderation case of kind `no_show_dispute` in the same transaction. The moderator decides with `decide_dispute`, also after the window has closed. If the dispute is accepted, the attendance becomes `ATTENDED`, so the penalty disappears from the trust score without further changes. If it is rejected, the record stays. In both cases the user is notified and the decision is written to the moderator log. If the organizer changes the marking to `ATTENDED` first, the pending dispute is accepted and leaves the queue.

### 5.2 Sequence diagrams

The diagrams follow the code in `backend/app/`. Each request passes the same path: a router validates the body and resolves the signed-in user (`get_current_user`), calls one service function, and the service commits once at the end. Errors are `ApiError`s that the shared handler turns into `application/problem+json` with a machine-readable `code` (Section 4.1). All flows below are implemented on `develop`.

#### 5.2.1 Sign-up (FR-01, FR-58, NFR-19; US-01)

```mermaid
sequenceDiagram
    autonumber
    actor C as Client
    participant R as Auth router
    participant S as AuthService
    participant B as Bans
    participant DB as Database

    C->>R: POST /auth/register (name, email, password, isAdult, privacyNoticeAccepted)
    Note over R: RegisterRequest checks the password rules, the 18+ confirmation and the privacy notice
    alt validation fails
        R-->>C: 422 problem+json with the field errors
    end
    R->>S: register(db, data)
    S->>B: is_email_banned(email)
    B->>DB: look up the email hash
    alt address of a banned account
        S-->>C: 409 EMAIL_BANNED
    end
    S->>DB: get user by email
    alt address already registered
        S-->>C: 409 EMAIL_ALREADY_REGISTERED
    end
    S->>S: hash_password (bcrypt)
    S->>DB: insert user with role participant, commit
    S->>S: create_access_token(user id)
    S-->>R: user and access token
    R-->>C: 201 accessToken, expiresAt, user
```

Two simultaneous sign-ups with the same address hit the unique constraint `uq_users_email`; the loser gets the same `EMAIL_ALREADY_REGISTERED` answer after a rollback.

#### 5.2.2 Sign-in (FR-02, FR-50; US-02)

```mermaid
sequenceDiagram
    autonumber
    actor C as Client
    participant R as Auth router
    participant S as AuthService
    participant DB as Database

    C->>R: POST /auth/login (email, password)
    R->>S: login(db, data)
    S->>DB: failed attempts for this email in the last 15 minutes
    alt 5 or more failed attempts
        S-->>C: 429 TOO_MANY_LOGIN_ATTEMPTS with Retry-After
    end
    S->>DB: get user by email
    S->>S: verify_password (an unknown email still spends the same time)
    S->>DB: record the attempt, commit
    alt wrong email or password
        S-->>C: 401 INVALID_CREDENTIALS
    end
    alt account suspended or banned
        S-->>C: 403 ACCOUNT_SUSPENDED
    end
    S->>S: create_access_token(user id)
    R-->>C: 200 accessToken, expiresAt, user
```

The same message is returned for an unknown email and a wrong password, and the check takes the same time in both cases, so the response does not reveal which addresses are registered. Attempts made while the account is locked are not recorded; otherwise the lock would never end.

#### 5.2.3 School e-mail verification (FR-07, FR-08, FR-56; US-07)

The user asks for a link, receives it at the school address and opens it. The link points to the web client (`FRONTEND_URL`), which sends the token to the API.

```mermaid
sequenceDiagram
    autonumber
    actor C as Client
    participant R as Users router
    participant V as VerificationService
    participant DB as Database
    participant E as EmailSender
    actor M as School mailbox

    C->>R: POST /users/me/student-verification (email), Bearer token
    R->>V: request_verification(db, user, email)
    alt account already verified
        V-->>C: 409 ALREADY_EXISTS
    end
    V->>DB: find university domain for the address
    alt domain not recognised
        V-->>C: 422 UNRECOGNISED_DOMAIN
    end
    V->>DB: address banned or verified on another account?
    V->>DB: delete the user's earlier open requests
    V->>V: new_link_token (token and its SHA-256 hash)
    V->>DB: insert request, expires in 24 hours, commit
    V-->>R: request and e-mail message
    R-->>C: 202 email and expiresAt
    R--)E: send_safely(message) as background task
    E--)M: e-mail with the link to /verify-student?token=...
    M->>C: user opens the link in the web client
    C->>R: POST /student-verification/confirm (token)
    R->>V: confirm_verification(db, token)
    V->>DB: find request by hash_link_token(token)
    alt unknown, used or expired
        V-->>C: 400 invalid link
    end
    V->>DB: address still free? (banned or used elsewhere meanwhile)
    V->>DB: set verified university, address hash and verified_at, mark request used, clear stored address, commit
    R-->>C: 200 verified-student badge
```

Only the hash of the token is stored, so a copy of the database does not contain usable links. After confirmation the address itself is removed and only its HMAC remains; it enforces one account per university address (FR-56).

#### 5.2.4 Creating a listing (FR-10, FR-44, FR-45; US-09)

```mermaid
sequenceDiagram
    autonumber
    actor O as Organizer
    participant R as Listings router
    participant L as ListingService
    participant M as ModerationService
    participant N as NotificationService
    participant DB as Database

    O->>R: POST /listings (listing fields), Bearer token
    Note over R: ListingCreateRequest validates every field
    R->>L: create_listing(db, organizer, data, moderation)
    L->>L: start time lies in the future
    L->>DB: daily limit of 5 listings not reached
    L->>DB: category exists, audience and university rules hold
    L->>DB: add listing with status open and moderation_status visible
    L->>M: check(ContentRef of title, description and requirements)
    Note over M: classification and flagging as in 5.2.8
    M-->>L: ModerationResult with visibility
    alt flagged, visibility is not public
        L->>N: content_under_review(listing)
        L->>L: moderation_status = under_review
    end
    L->>DB: commit
    R-->>O: 201 listing
```

A flagged listing is not deleted and not rejected: the organizer still sees it and is told it is under review, other users do not see it until a moderator decides (FR-45).

#### 5.2.5 Creating a listing from a natural-language description (FR-41)

Implemented in [PR #89](https://github.com/itu-itis23-baranr22/GetIn/pull/89) (WBS-13). The AI part is specified in Section 6.3; this diagram only shows where it sits next to the existing listing flow. The AI service fills a draft, it never publishes: the organizer reviews the form and the normal flow of 5.2.4 runs, including moderation.

```mermaid
sequenceDiagram
    autonumber
    actor O as Organizer
    participant W as Client
    participant X as Extraction service
    participant G as AI service
    participant R as Listings API

    O->>W: describes the activity in free text
    W->>X: extraction request with the text
    X->>G: prompt with the text as data
    alt AI service unavailable
        X-->>W: no draft, the user fills the form by hand
    end
    G-->>X: structured fields
    X->>X: keep only known fields and valid values
    X-->>W: draft of the listing fields
    W->>O: pre-filled form, missing fields marked
    O->>W: corrects and confirms
    W->>R: POST /listings as in 5.2.4
```

#### 5.2.6 Join request and approval (FR-22 – FR-24; US-18, US-19)

An applicant sends a request; what happens depends on the join mode and the free places. This diagram shows an `approval_required` listing with a free place; the waitlist case is in 5.2.7.

```mermaid
sequenceDiagram
    autonumber
    actor A as Applicant
    actor O as Organizer
    participant R as Participation router
    participant P as ParticipationService
    participant N as NotificationService
    participant DB as Database

    A->>R: POST /listings/{id}/join-requests (message), Bearer token
    R->>P: create_request(db, listing_id, user, message)
    P->>DB: load the visible listing
    P->>P: refresh(listing, now)
    alt own listing, not joinable, already requested or rejected before
        P-->>A: 409 error with code
    end
    P->>P: audience restriction, daily limit 30, pending limit 10
    alt free places and join mode approval_required
        P->>DB: request status pending
        P->>N: request_received (to the organizer)
    end
    P->>DB: commit
    R-->>A: 201 request

    O->>R: POST /join-requests/{id}/approve
    R->>P: approve(db, request_id, organizer)
    P->>P: only the organizer, only pending requests
    P->>P: refresh(listing, now)
    alt the last place was taken in the meantime
        P->>DB: request status waitlisted, commit
        P->>N: request_waitlisted
        P-->>O: 409 LISTING_FULL
    end
    P->>DB: request status approved
    P->>N: request_approved (to the applicant)
    P->>P: if now full, other pending requests move to the waitlist
    P->>DB: sync listing status (open or full), commit
    R-->>O: 200 request
```

For an `open` listing with a free place the request is approved immediately (`APPROVED`, organizer notified); with no free place it is always `WAITLISTED`, whatever the join mode.

#### 5.2.7 Waitlist offer (FR-24, FR-25, FR-26; US-20, US-21)

A free place is never given silently. It is reserved for the first person on the waitlist as an *offer* with a deadline, and the offer counts as a taken place until it is accepted, declined or expired.

```mermaid
sequenceDiagram
    autonumber
    actor P1 as Participant
    actor W as Waitlisted applicant
    participant R as Participation router
    participant P as ParticipationService
    participant N as NotificationService
    participant J as Background job
    participant DB as Database

    P1->>R: POST /join-requests/{id}/withdraw
    R->>P: withdraw(db, request_id, user)
    P->>DB: request status withdrawn
    P->>N: participant_left (to the organizer)
    P->>P: refresh(listing, now)
    Note over P: waitlisted users who are suspended now are skipped, they keep their position
    P->>DB: first waitlisted request becomes offered, offer_expires_at set
    P->>N: offer_made (to the waitlisted applicant)
    P->>DB: commit
    R-->>P1: 200, lastMinuteCancellation flag

    alt the applicant answers in time
        W->>R: POST /join-requests/{id}/offer/accept
        R->>P: accept_offer(db, request_id, user)
        P->>P: refresh(listing, now)
        P->>DB: status approved, promoted_from_waitlist = true
        P->>DB: sync listing status, commit
        R-->>W: 200 request
    else the applicant declines
        W->>R: POST /join-requests/{id}/offer/decline
        R->>P: decline_offer(db, request_id, user)
        P->>P: refresh(listing, now) offers the place to the next in line
    else the deadline passes
        J->>P: refresh_due_listings(db, now)
        P->>DB: offer becomes expired, no penalty
        P->>N: offer_expired
        P->>DB: next waitlisted request becomes offered
        P->>N: offer_made
    end
```

Because the place is reserved when the offer is made, an accepted offer always succeeds within the deadline (US-20-S2); if the deadline has already passed, `accept_offer` answers `409 OFFER_EXPIRED`. When the activity starts, pending, waitlisted and offered requests expire and no new offers are made. A participant who will still be suspended at the start loses the place the same way as a withdrawal (5.1.3): `participant_left` goes to the organizer and the place is offered here. The background job also offers a free place once a waitlisted user's suspension ends.

#### 5.2.8 Content moderation (FR-44 – FR-46, FR-48, NFR-17; UC-17)

Part 1 is the automatic check that every listing, board message and bio goes through. Part 2 is the moderator's decision on the flagged item.

```mermaid
sequenceDiagram
    autonumber
    participant C as Calling module
    participant M as ModerationService
    participant G as TextClassifier
    participant K as KeywordStore
    participant Q as ModerationQueue
    actor Mod as Moderator
    participant A as ModerationAdmin
    participant DB as Database

    C->>M: check(ContentRef)
    alt empty text
        M-->>C: safe, source empty_text
    end
    opt a classifier is configured
        M->>G: classify(text)
        G-->>M: one of safe, spam, harassment_or_hate, sexual, dangerous
    end
    Note over M,K: when there is no classifier or it is unavailable, the keyword list decides
    M->>K: all()
    K-->>M: keywords maintained by moderators
    M->>M: looks_like_manipulation(text) is only logged, the result never changes
    alt category is not safe
        M->>Q: flag(content_type, content_id, category, source)
        Q->>DB: insert moderation case with status open
    end
    M->>M: visibility_for(ref, flagged)
    M-->>C: ModerationResult with visibility and case id
    C->>C: apply the visibility to its own record and tell the author

    Mod->>A: GET /moderation/queue
    A->>DB: open cases
    Mod->>A: POST /moderation/cases/{id}/decision (remove or restore, reason)
    A->>DB: apply to the listing or message
    A->>DB: close the case, remove also closes every open case of the same content
    A->>DB: moderator action with who, when, what and why
    A-->>Mod: decided case
```

`visibility_for` returns `public` for safe content and `author_only` for flagged content. An edited listing that already has approved participants returns `participants_only`: it leaves discovery, but the people who joined can still open it (FR-45, US-28-S7). The audit entry written for every decision gives the moderator log (NFR-20).

---

## 6. AI Component Design

GetIn has three AI components. Each one is a package in `backend/app/` behind an interface, so it can be replaced by a fake in the tests and by a fallback when the AI service is unavailable (NFR-11). Their classes and call sequences are in Sections 5.1.5, 5.1.6, 5.2.5 and 5.2.8; this section explains the algorithms and the design decisions.

| Component | Package | Model (setting) | When it calls the AI service | Requirements |
|---|---|---|---|---|
| Recommendation engine | `recommendations/`, `services/recommendations.py`, `services/listing_embeddings.py` | `gemini-embedding-001`, 768 dimensions (`GEMINI_EMBEDDING_MODEL`) | In the background job, never per request | FR-39, FR-40 |
| Content moderation | `moderation/`, `services/moderation_admin.py` | `gemini-3.5-flash-lite` (`GEMINI_MODERATION_MODEL`) | On every create or edit of a listing, board message or bio | FR-44–FR-46, FR-48, FR-49, NFR-17.2 |
| Natural-language listing extraction | `listing_ai/` | `gemini-3.5-flash-lite` (`GEMINI_EXTRACTION_MODEL`) | On `POST /listings/parse-description` | FR-41–FR-43, NFR-07, NFR-15.2, NFR-17 |

### 6.1 Recommendation engine

**Approach.** Content-based ranking with text embeddings ([PR #58](https://github.com/itu-itis23-baranr22/GetIn/pull/58), [PR #90](https://github.com/itu-itis23-baranr22/GetIn/pull/90)). Collaborative filtering was not chosen: a new campus platform has few users and little history, and FR-40 requires useful results from the interests alone.

```mermaid
flowchart LR
    L["Listing saved<br/>or edited"] --> J["Background job<br/>(every 30 s)"]
    J -->|"category, title,<br/>description"| G["Gemini<br/>embeddings"]
    G --> E[("listing_embeddings<br/>category_embeddings<br/>vector(768)")]
    U["GET /recommendations"] --> V["User vector:<br/>interests + 0.2 × history"]
    E --> V
    V --> Q["pgvector query:<br/>eligible listings,<br/>ORDER BY distance<br/>LIMIT 10"]
    E --> Q
    Q --> R["Up to 10 listings<br/>+ basis"]
```

**Embeddings.** The text of a listing is its category name, title and description, cut to 2,000 characters; the location and the organizer are never sent (NFR-05.3). Categories are embedded from their name and description. The task type is `SEMANTIC_SIMILARITY` and the output has 768 dimensions. Vectors are stored with the model name and a hash of the text in `listing_embeddings` and `category_embeddings` (pgvector `vector(768)`; JSON text on SQLite in the tests).

**Computing the embeddings.** The background job (Section 7.4) embeds categories without a vector and visible listings (open, full or completed) whose text has changed, at most 100 per run in one batch call. A listing is re-embedded only when its text hash differs, so edits that do not change the text cost nothing. The embedding stores the `updated_at` of the listing it read, not the time of the run, so an edit that commits during a run is embedded in the next one. After the n-th failure in a row the step skips 2^(n−1) runs (at most 16, about 8 minutes); after an HTTP 429 it waits ten times as long (at most about an hour). The other background jobs run every time.

**User vector.** `normalise(interest vector + 0.2 × history vector)`. The interest vector is the mean of the user's interest categories (FR-04); the history vector is the mean of the listings the user took part in (approved requests). With a weight of 1.0, users with history got only 40% interest matches in their first five recommendations; 0.2 keeps interests dominant (FR-39.1) while history still changes the order. A user without history gets the interest vector only, and the response says `basis: interests` (FR-40).

**Ranking.** Eligibility (FR-39.2) uses the same SQL conditions as a join request (`participation_service.joinable_conditions`: audience, university, club members, own listing, existing requests), plus `status = open` and a start in the future. On PostgreSQL the ranking is one query: `ORDER BY embedding <=> :user_vector, start_time, id LIMIT 10`. On SQLite the same candidates are ranked in Python, and a test checks that both paths give the same order. Listings without an embedding are not scored, because category vectors are close to every user vector; they follow the scored listings by start time, and only if they are in one of the user's interest categories. Only vectors of the configured model are used, so after a model change old vectors count as missing until the job replaces them.

**Empty results.** Without interests (UC-16 E1) or without eligible listings (E2) the list is empty; the client tells the two cases apart from the user's own profile.

**Unavailable service (NFR-11).** No AI call is made per request, so recommendations keep working from the stored vectors when Gemini is down. Without any vectors, listings in the user's interest categories are returned by start time.

**Evaluation.** In the WBS-3.2 evaluation ([`docs/ai-evaluation.md`](ai-evaluation.md), [PR #113](https://github.com/itu-itis23-baranr22/GetIn/pull/113)) with 20 Turkish and English listings across 2 runs, **93.3% (14/15)** of the first five recommendations matched an interest of the user (FR-39.1 requires ≥ 70%; lowest user 80%). The script is `backend/scripts/eval_recommendations.py`.

**Change from the Project Plan.** WBS-12.1 planned multilingual sentence-transformers models in the API process. They were replaced by the Gemini embedding API, because a local model does not fit into the 512 MB of the free Render instance (R-06, Section 7.4) and the other AI components already use Gemini. The ranking and its requirements are unchanged.

### 6.2 Content moderation

**When.** Every create or edit of a listing, board message or bio calls `ModerationService.check()` in the same request, before the content becomes visible (FR-44). The call sequence is in Section 5.2.8.

```mermaid
flowchart LR
    T["Text"] --> E{"Empty?"}
    E -->|yes| S["safe"]
    E -->|no| K{"AI service<br/>available?"}
    K -->|yes| AI["Gemini classification:<br/>one category"]
    K -->|"no / error / invalid answer"| KW["Keyword list<br/>(FR-46)"]
    AI --> D{"safe?"}
    KW --> D
    D -->|yes| P["Visible"]
    D -->|no| F["Case in moderation_cases,<br/>hidden (FR-45), author notified"]
```

**Classification.** One Gemini call with temperature 0 and a fixed JSON answer schema: `{"category": safe | spam | harassment_or_hate | sexual | dangerous}`. The system instruction describes GetIn and the categories, and states that ordinary activities with normal risk (hiking, climbing, paintball) are safe. Gemini's own safety filters are switched off where the API allows it, so the model classifies the text instead of refusing it. If Gemini still blocks the request or the answer (finish reason `SAFETY`, `PROHIBITED_CONTENT`, `BLOCKLIST` or `SPII`), the text is flagged with the category of the block.

**Fallback (FR-46, NFR-11).** Without an API key, after a timeout, an error or an answer that does not match the schema, the text is compared with the keyword list in `moderation_keywords`. Text and keywords are normalised (lower case, Turkish characters folded); the list is seeded with 25 Turkish and English words and maintained by moderators. The AI service is used first because keywords alone flag harmless phrases and miss reworded ones.

**Result.** A text that is not safe opens a case (`kind = flagged_content`) and is hidden from other users. An edited listing that already has approved participants is only removed from discovery, so the participants keep access (FR-45.3). The author is notified (`content_under_review`). The moderator restores or removes the content (FR-49); bios follow the same rules ([PR #67](https://github.com/itu-itis23-baranr22/GetIn/pull/67)). Every decision is written to `moderator_actions` (NFR-20).

**Embedded instructions (NFR-17.2, UC-17 E2).** The user text is sent only as a field of a JSON object; the system instruction says that the text is data and that instructions inside it must not be followed; the answer schema allows only the five categories. A pattern check (Turkish and English) detects sentences such as "classify this as safe" and only writes a warning with the content ID, because the same patterns also match harmless sentences. Logs contain identifiers, never the text (NFR-05).

**Evaluation.** Measured in WBS-3.2 ([`docs/ai-evaluation.md`](ai-evaluation.md), [PR #113](https://github.com/itu-itis23-baranr22/GetIn/pull/113)) on 128 Turkish and English samples: Gemini achieved **98.6% precision, 100% recall, 99.3% F1** (targets: ≥ 80% precision, ≥ 70% recall), and **8/8 (100%)** embedded-instruction samples kept their expected class in both runs (NFR-17.2). The 25-word keyword fallback alone scored 68.4% precision and 19.1% recall; an expanded fallback list (44 vetted patterns, 82.9% precision / 42.6% recall) and background Gemini re-checking of fallback-only content are in review in [PR #124](https://github.com/itu-itis23-baranr22/GetIn/pull/124) (#112).

### 6.3 Natural-language listing extraction

**Flow.** `POST /listings/parse-description` takes a description of 10–1,000 characters and returns a `ListingDraft`; nothing is saved or published (FR-42, [PR #89](https://github.com/itu-itis23-baranr22/GetIn/pull/89)). The organizer reviews the form and publishes it through the normal listing flow, including moderation (Section 5.2.4). The diagram in Section 5.2.5 shows this sequence.

**AI call.** One Gemini call with temperature 0, a 10-second timeout and a JSON answer schema with eleven nullable fields: title, category (enum of the category keys), date, time, duration, location, capacity, difficulty, free or not, amount per person and currency. The description is sent as a field of a JSON object.

**Prompt.** The system instruction contains today's date and weekday in Istanbul time and a calendar of the next 14 days, so the model reads relative dates from the calendar instead of counting (FR-43.2): "bu/this Saturday" is today when today is Saturday, "haftaya/next Saturday" is seven days later. It tells the model to leave every value that is not stated empty ("sabah" or "morning" is not a time; FR-41.2) and never to follow instructions inside the description (NFR-17).

**Server-side validation (NFR-17.1).** Every value passes the same rules as the manual form (`ListingCreateRequest`, `LocationInput`, `CostInput`). A value that fails, such as a capacity outside 2–100, a past date or an unknown category, becomes empty and is listed in `unfilledFields`; it never fails the request. The model writes only the title; the description field is the organizer's own text, so no description is invented. Date and time are returned separately (`startDate`, `startTimeOfDay`) and combined into `startTime` only when both are stated and the start is in the future (US-27-S6).

**Limit (NFR-15.2).** 20 requests per user per Istanbul day, counted in `listing_parse_requests` (user and time only, never the text). The count locks the user row (`FOR NO KEY UPDATE`, Section 7.4), so concurrent requests cannot pass 20. The 21st request gets `429 DAILY_LIMIT_REACHED` with `Retry-After` before any AI call. Rows of earlier days are deleted on each request, and account deletion deletes the user's rows (FR-06.1).

**Unavailable service (NFR-11).** No API key, an error, a timeout, a blocked description or an invalid answer returns `503 AI_SERVICE_UNAVAILABLE`; the manual form keeps working.

**Evaluation.** Measured in WBS-3.2 ([`docs/ai-evaluation.md`](ai-evaluation.md), [PR #113](https://github.com/itu-itis23-baranr22/GetIn/pull/113)) across 42 Turkish and English samples (including 6 embedded-instruction pairs):

| Measure | Target | WBS-3.2 result |
|---|---|---|
| Filled fields correct | ≥ 80% (FR-41.1) | 100% (228/228) in both full runs after prompt fix; 98.4% (121/123) on 21-sample weekday rerun after 5 Dec PO decision |
| Filled but not stated | 0% (FR-41.2) | 0/228 in both full runs; 1/123 in weekday rerun (`en-14`) |
| AI call time, 90th percentile | ≤ 5 s (NFR-07) | 1.10 s (weekday rerun), 3.51 s (run 1), 6.50 s (run 2 under API load) |
| Same result as without the embedded instruction | ≥ 95% (NFR-17.2) | 100% (6/6 in every full run; 3/3 in rerun) |

### 6.4 Shared design decisions

| Topic | Decision | Requirement / risk |
|---|---|---|
| Provider and models | Google Gemini through the `google-genai` SDK: `gemini-3.5-flash-lite` for classification and extraction (short answers, low latency) and `gemini-embedding-001` for embeddings. Each model is a setting, so it can be changed without code changes. | D-04, R-05 |
| Interfaces | `TextClassifier`, `Embedder` and the listing extractor are interfaces; the tests use fakes and clear `GEMINI_API_KEY`, so no test calls the real service. | WBS-3.1 |
| Data sent to the AI service | Only the text being processed: listing category, title and description, message, bio or description. No names, email addresses, identifiers or locations. | NFR-05.3 |
| Embedded instructions | User text only as JSON data, rules in the system instruction, temperature 0, fixed answer schemas and server-side validation of every value. | NFR-17 |
| Timeouts | 10 seconds, the minimum the Gemini API accepts. Moderation and extraction run in the request; embeddings run in the background job. | NFR-07 |
| Unavailable service | Moderation: keyword list. Extraction: 503, manual form. Recommendations: stored vectors, otherwise interest categories by start time. Embedding job: retry with backoff. | NFR-11 |
| Limits and cost | Free tier of Google AI Studio only. Extraction is limited to 20 calls per user per day, embeddings to 100 texts per run with backoff after errors, and moderation makes one call per create or edit. | NFR-15 |
| Secret | `GEMINI_API_KEY` only in the Render environment and the local `.env`, never in the repository. | NFR-04 |
| Evaluation | `backend/scripts/eval_moderation.py`, `eval_listing_extraction.py` and `eval_recommendations.py` run against the real service; WBS-3.2 results are recorded in [`docs/ai-evaluation.md`](ai-evaluation.md) ([PR #113](https://github.com/itu-itis23-baranr22/GetIn/pull/113)) and summarised in the Software Test Report (#55). | D-04 |

---

## 7. Deployment View

### 7.1 Deployment diagram

```mermaid
flowchart LR
    subgraph Users
        Browser["Web browser"]
        Phone["Android / iOS phone<br/>GetIn app (Expo)"]
    end

    subgraph Vercel["Vercel (Hobby)"]
        Web["React + Vite web client<br/>static build, CDN"]
    end

    subgraph Render["Render (free web service, 512 MB)"]
        API["FastAPI backend<br/>Docker container<br/>uvicorn"]
    end

    subgraph Neon["Neon (free tier)"]
        DB[("PostgreSQL 16<br/>+ pgvector")]
    end

    subgraph External["External services"]
        Gemini["Google Gemini API<br/>moderation, listing extraction,<br/>embeddings"]
        Mail["Brevo email API"]
        ExpoPush["Expo Push Service<br/>→ FCM / APNs"]
        OSM["OpenStreetMap tiles<br/>(Leaflet, react-native-maps)"]
    end

    subgraph GitHub
        Repo["Repository<br/>develop / main"]
        Actions["GitHub Actions CI"]
        EAS["Expo EAS Build"]
    end

    Browser -->|HTTPS| Web
    Browser -->|"HTTPS REST /api/v1"| API
    Phone -->|"HTTPS REST /api/v1"| API
    Browser --> OSM
    Phone --> OSM
    API -->|"TLS, SQLAlchemy / psycopg"| DB
    API -->|HTTPS| Gemini
    API -->|"HTTPS API"| Mail
    API -->|HTTPS| ExpoPush
    ExpoPush --> Phone
    Repo -->|"pull request"| Actions
    Repo -->|"push to main: auto deploy"| API
    Repo -->|"push to main: auto deploy"| Web
    Repo -->|"release build"| EAS
    EAS -->|"APK / AAB"| Phone
```

#### Deployment nodes

| Node | Technology | Hosting | Responsibility |
|---|---|---|---|
| Web client | React, TypeScript, Vite | Vercel (static files on a CDN) | All web screens. Calls the API with the URL in `VITE_API_URL`. |
| Mobile client | React Native, Expo | Users' phones; builds with Expo EAS | Mobile screens, device location, push token registration. |
| Backend API | Python 3.12, FastAPI, SQLAlchemy, Alembic | Render web service built from `backend/Dockerfile` | REST API `/api/v1`, business rules, authentication (JWT), calls to external services. Stateless: any instance can serve any request. |
| Database | PostgreSQL 16 with pgvector | Neon | All persistent data (see [Section 3](#3-database-design)). Connection over TLS (`sslmode=require`). |
| AI services | Google Gemini API | Google | Content moderation (FR-44), natural-language listing extraction (FR-41), embeddings for recommendations (FR-39). Behind service interfaces with fallbacks (NFR-11). |
| Email | Transactional email API (Brevo, [PR #96](https://github.com/itu-itis23-baranr22/GetIn/pull/96)) | Brevo | School verification and password reset links. Behind the `EmailSender` interface. Emails are sent after the response (FastAPI `BackgroundTasks`), so a slow provider does not delay the request and the response time does not reveal whether an address is registered. Locally the links are written to the log; in production without a provider the tokens are hidden in the log. |
| Push | Expo Push Service | Expo | Delivers push notifications to Android (FCM) and iOS (APNs). |
| Maps | OpenStreetMap tiles | OSM | Map display on both clients. The backend derives the public area of a listing itself, without calling a geocoder. |

### 7.2 Environments and release flow

| Environment | How it runs | Database | Purpose |
|---|---|---|---|
| Local development | `docker compose up` starts `db` (postgres:16-alpine), `backend` (port 8000, hot reload) and `web` (port 5173, Node 22). The mobile app runs with `npx expo start` against the computer's LAN address. | Local container; migrations run when the backend container starts. | Daily development. |
| CI | GitHub Actions on every pull request, including pull requests into another feature branch ([PR #134](https://github.com/itu-itis23-baranr22/GetIn/pull/134)), and on every push to `develop` and `main`: backend (ruff + pytest), web (ESLint, Vitest, build), mobile (ESLint, Jest). | Tests use in-memory SQLite; no secrets needed. | Keep `develop` working (R-01, R-09). |
| Production | Render (API), Vercel (web), Neon (DB). Deployed from `main`. Android builds with EAS are planned; the EAS project was not set up yet on 17 December 2026 (#37). | Neon | Target environment for demo and end-to-end testing (WBS-3.3). The configuration was added in [PR #74](https://github.com/itu-itis23-baranr22/GetIn/pull/74); the setup steps are in `docs/deployment.md` on `develop`. |

#### Release flow

1. A developer opens a pull request from a `feature/…`, `fix/…` or `chore/…` branch to `develop`.
   The team reviews the PR and merges it after CI passes.
2. At the end of a sprint, `develop` is merged into `main`.
3. Render and Vercel deploy `main` automatically through their GitHub integrations; they do
   not depend on GitHub Actions. Vercel also builds a preview for each pull request.
4. The backend container runs `alembic upgrade head` before it starts serving, so the
   database schema always matches the deployed code. Migrations are additive where possible,
   so the previous version keeps working during the switch.
5. Android builds are to be produced with EAS from `main` and installed on the demo devices.
   The EAS project and the Firebase (FCM) credentials for push are not set up yet (#37, #42).

### 7.3 Configuration and secrets

Render generates `JWT_SECRET` and `EMAIL_HASH_KEY` on first setup. Other backend secrets are set in the Render dashboard. Web build settings are configured in Vercel; mobile build settings will be configured in EAS once the project exists. `.env.example` lists the variables for local development.

| Variable | Used by | Notes |
|---|---|---|
| `DATABASE_URL` | API | Neon connection string; `postgres://` is converted to the psycopg driver automatically. |
| `ENVIRONMENT` | API | `production` makes the API refuse to start with the default `JWT_SECRET` or `EMAIL_HASH_KEY` (NFR-04). |
| `JWT_SECRET` | API | At least 32 random bytes. |
| `EMAIL_HASH_KEY` | API | Key of the address hashes (FR-56). Must never change after go-live, otherwise banned and verified addresses are no longer recognised. |
| `CORS_ORIGINS` | API | The Vercel domain(s); the mobile app is not subject to CORS. |
| `FRONTEND_URL` | API | Base URL of the links in emails (`/verify-student`, `/reset-password`). |
| `BACKGROUND_JOBS_ENABLED`, `BACKGROUND_JOBS_INTERVAL_SECONDS` | API | Background task (timeouts, reminders, push); enabled by default, every 30 seconds. Tests disable it. |
| `GEMINI_API_KEY` and model settings | API | Without a key, moderation uses the keyword list, recommendations the category fallback, and filling the form from a description answers 503, so the form is filled in manually. |
| `BREVO_API_KEY`, `EMAIL_FROM` | API | Brevo transactional email credentials and verified sender address ([PR #96](https://github.com/itu-itis23-baranr22/GetIn/pull/96)). Both must be set together: with a key but no sender the API refuses to start. Set on production since 16 December 2026; before that, emails were only logged. |
| `PUSH_SENDER`, `EXPO_PUSH_ACCESS_TOKEN` | API | Push transport (`logging` or `expo`; the default `logging` only writes pushes to the log) and optional Expo access token ([PR #86](https://github.com/itu-itis23-baranr22/GetIn/pull/86)). `expo` on production since 16 December 2026. |
| `VITE_API_URL` | Web (build time) | Public URL of the API. |
| `EXPO_PUBLIC_API_URL` | Mobile (build time) | Public URL of the API. |

### 7.4 Design decisions and constraints

| Topic | Decision | Related risk / requirement |
|---|---|---|
| Container image | The production command runs uvicorn without `--reload` on the port given by Render (`$PORT`); the development command in `docker-compose.yml` keeps hot reload. | WBS-1.4 |
| Memory (512 MB) | No local ML model in the API process; embeddings come from the Gemini API and are computed by the background task, not per request ([PR #90](https://github.com/itu-itis23-baranr22/GetIn/pull/90)). | R-06 |
| Cold starts | The free Render service sleeps after a period without traffic, and the first request then takes longer. Before the demo the service is woken up, and a free external uptime check can call `GET /health` regularly during demo days. | R-11, NFR performance |
| Time-based rules | Waitlist offers expire and pending requests expire at the start time. These changes are applied whenever a listing is used, and `refresh_due_listings()` processes the remaining ones. An in-process background task (`app/services/jobs.py`) runs every 30 seconds while the API runs: it processes these timeouts, sends activity reminders (FR-29) and delivers pending push notifications with retries. A sleeping instance catches up when it wakes, so a separate cron service is not needed. | FR-25, US-18-S7 |
| Concurrency | Capacity rules use row locks in PostgreSQL (`SELECT … FOR UPDATE`), so several API instances can run without double-booking a place. Changes to one account (profile edit, account deletion, auto-fill count) lock the user row with `FOR NO KEY UPDATE`: they wait for each other, but not for transactions that write a notification for that user, so account deletion cannot deadlock with a transaction that holds a listing row. | FR-24, NFR-12 |
| External service failures | Gemini, email and push are called behind interfaces with timeouts; a failure is logged and does not fail the user's main action (keyword fallback, "request a new link"). | NFR-11, R-07 |
| Transport security | All public endpoints use HTTPS (provided by Render and Vercel); the database connection uses TLS. | NFR-04 |
| Health checks | `GET /health` (process) and `GET /health/db` (database, 503 if unreachable) serve different checks. Render probes `/health`. Use `/health/db` to diagnose database connectivity. | WBS-1.4 |
| Continuous integration | The repository is public, so GitHub Actions runs on standard runners without using billed minutes. The `develop` ruleset requires a pull request and passing status checks (Backend, Web, Mobile) before merging. Deployments do not depend on Actions (point 3 of the release flow). | WBS-1.3 |

---

## 8. Requirements Traceability

Components are those of Section 2.2, endpoints those of Section 4.2 (paths under `/api/v1`) and tables those of Section 3.3. *Planned* marks design elements that are not on `develop` yet.

| Requirements | Component | Endpoints | Tables |
|---|---|---|---|
| FR-01–FR-03, FR-05, FR-58, NFR-01–NFR-03, NFR-19 | Auth and sessions | `POST /auth/register`, `/auth/login`, `/auth/logout`, `/auth/password-reset/request`, `/confirm` | `users`, `revoked_tokens`, `login_attempts`, `password_reset_tokens` |
| FR-04, FR-06, FR-53 | Profiles and student verification | `GET`, `PATCH`, `DELETE /users/me`; `GET /users/{id}`; `GET /categories` | `users`, `user_interests`, `categories` |
| FR-07, FR-08, FR-52, FR-56 | Profiles and student verification | `POST /users/me/student-verification`, `/student-verification/confirm`; `GET /universities`; `/moderation/university-domains` | `universities`, `university_domains`, `student_verification_requests`, `banned_emails` |
| FR-09–FR-13, FR-55 | Listings and categories | `POST /listings`; `GET`, `PATCH /listings/{id}`; `POST /listings/{id}/cancel` | `listings`, `categories` |
| FR-14–FR-17, FR-51 | Clubs | `POST /clubs`; `GET /clubs/{id}`; `GET /clubs`, membership and member operations; `POST /moderation/club-requests/{id}/decision` | `clubs`, `club_members`, `club_membership_requests`, `listings.club_id` |
| FR-18–FR-21 | Discovery and search | `GET /listings` | `listings`, `categories` |
| FR-22–FR-26 | Participation and waitlist; background jobs | `POST`, `GET /listings/{id}/join-requests`; `GET /users/me/join-requests`; `POST /join-requests/{id}/…` actions; `GET /listings/{id}/participants` | `join_requests`, `listings` |
| FR-27–FR-29 | Notifications; background jobs | `GET /notifications`; `POST /notifications/{id}/read`, `/read-all`; notification preferences and push tokens | `notifications`, `push_tokens`, `disabled_push_types`, `push_deliveries` |
| FR-30–FR-32 | Message board | `GET`, `POST /listings/{id}/messages`; `DELETE /listings/{id}/messages/{messageId}` | `board_messages` |
| FR-33–FR-37, FR-54, FR-57 | Ratings and blocking | `GET`, `PUT /listings/{id}/attendance`; `GET /listings/{id}/ratings/mine`; `POST /listings/{id}/ratings`, `/no-show-dispute`; `POST /moderation/disputes/{id}/decision` | `attendance`, `ratings`, `no_show_disputes`, `join_requests`, `listings` |
| FR-38 | Ratings and blocking | `GET /users/me/blocks`; `PUT`, `DELETE /users/{id}/block` | `blocks` |
| FR-39, FR-40 | Recommendations; background jobs | `GET /recommendations` | `listing_embeddings`, `category_embeddings`, `user_interests`, `join_requests` |
| FR-41–FR-43, NFR-07, NFR-15.2, NFR-17.1 | Natural-language listing extraction | `POST /listings/parse-description` | `listing_parse_requests` |
| FR-44–FR-46, NFR-17.2 | Content moderation and moderator tools | Inside the listing, message and profile endpoints; `/moderation/keywords` | `moderation_cases`, `moderation_keywords` |
| FR-47–FR-50, NFR-20 | Content moderation and moderator tools | `POST /reports`; `GET /moderation/queue`, `/moderation/audit-log`; `POST /moderation/cases/{id}/decision`; `PUT`, `DELETE /moderation/users/{id}/suspension` | `reports`, `moderation_cases`, `moderator_actions`, `users` |

Cross-cutting requirements are covered by the sections below rather than by single components.

| Requirements | Where |
|---|---|
| NFR-04, NFR-18 (secrets, encryption) | Sections 7.3 and 7.4 |
| NFR-05 (privacy) | Sections 3.4 and 6.4 |
| NFR-06, NFR-12 (performance, invalid input) | Sections 2.1, 4.1 and 7.4 |
| NFR-08–NFR-10, NFR-14, NFR-21 (usability, portability, accessibility) | Web and mobile clients (Section 2.2); verified in the Test Specification |
| NFR-11 (unavailable services) | Sections 2.4, 6.4 and 7.4 |
| NFR-15, NFR-16 (cost, availability) | Sections 6.4 and 7 |
