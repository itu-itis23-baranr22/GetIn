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
| **Submission date** | 2026-12-20 |
| **Document version** | 1.0 |

---

## Change Log

| Version | Date | Author(s) | Section(s) affected | Change type | Description of change |
|---|----|-----|---|---|----------------|
| 1.0 | 2026-12-20 | Elif Işıl Özhan, Rojhat Baran, Elif Züleyha Taçyıldız, Aleyna Polat, Hakan Taha Işık, AI Agent | All | Added | First release, following the course template: system architecture and components with CMP IDs (2), one class diagram per component (3.1), a sequence diagram for each of the 19 use cases (3.2), and DFDs revised from the Requirements Analysis (3.3). Detailed schemas, endpoints and deployment steps are kept in the OpenAPI contract, the Alembic migrations and `docs/deployment.md`. Describes `develop` on 2026-12-20. |

---

## 1. Introduction

This document describes how GetIn, a platform where university students find people for activities, is built. Section 2 gives the system architecture and its components, Section 3 the low-level design: class diagrams, a sequence diagram for every use case, and data flow diagrams.

What the system does is defined in the Requirements Specification (v1.1) and the Requirements Analysis (v1.0); this document reuses their FR, NFR, UC and UT identifiers and the task IDs (T-##, WBS-#.#) of the Project Plan (v1.2). The design describes the `develop` branch on 2026-12-20. Details that change often are kept in the repository: request and response schemas in the OpenAPI contract (`docs/api/openapi.yaml`, merged with PR #62; `node docs/api/mock.mjs` serves it as a mock under `/api/v1`), the schema history in the Alembic migrations (`backend/alembic/versions/`, 0001–0016), and hosting in `docs/deployment.md`. AI evaluation results are in `docs/ai-evaluation.md` and the Software Test Report.

Diagram sources are Mermaid files in `docs/diagrams/ds-*.mmd`; the images are in `docs/images/`.

---

## 2. System Architecture

### 2.1 System Architecture Diagram

![System architecture](images/ds-architecture.png)

- **Internal components:** web client, mobile client, backend API, database.
- **External components:** Google Gemini API, Brevo email API, Expo Push Service, OpenStreetMap tiles.

#### Internal Components

| Component | Technology and hosting | Role |
|---|---|---|
| Web client (CMP-11) | React, TypeScript, Vite; static files on Vercel | All screens for students, organizers, club administrators and moderators. |
| Mobile client (CMP-12) | React Native, Expo; runs in Expo Go, Android builds with EAS planned | Participant and organizer flows, device location, push token registration. |
| Backend API (CMP-01–CMP-10) | Python 3.12, FastAPI, SQLAlchemy, Alembic; one Docker container on Render | REST API under `/api/v1`, business rules, authentication, background jobs, calls to external services. |
| Database | PostgreSQL 16 with pgvector on Neon | All persistent data and listing embeddings. |

#### External Components

| Service | Used by | Purpose | Failure behaviour (NFR-11) |
|---|---|---|---|
| Google Gemini API | CMP-06, CMP-07, CMP-10 | Content classification (FR-44), embeddings for recommendations (FR-39), listing extraction (FR-41). | Moderation falls back to a keyword list and the content is checked again by Gemini when it is reachable; recommendations use stored vectors; extraction returns 503 and the form is filled by hand. |
| Brevo email API | CMP-01 | School verification and password reset links (FR-05, FR-07). | Emails are sent after the response, so a slow provider does not delay the user. |
| Expo Push Service | CMP-05 | Push notifications to Android (FCM) and iOS (APNs) (FR-28). | Deliveries are retried; in-app notifications are always kept. |
| OpenStreetMap | CMP-11, CMP-12 | Map tiles in discovery and the listing form. | Lists work without the map. |

**System architecture notes:**
Users act only through the two clients. Both clients send HTTPS requests with a JSON body and a bearer JWT to the same backend, which answers with JSON or, for errors, `application/problem+json` (RFC 9457) with a machine-readable `code`. Only the backend talks to the database (over TLS) and to Gemini, Brevo and Expo; API keys never reach the clients. The clients load map tiles directly from OpenStreetMap; the backend never geocodes: it derives the public district of a listing from its coordinates with a local table of district centres. The database runs on Neon, separate from the API container, so the API is stateless and any instance can serve any request.

**Architectural decisions and constraints:**

| Decision | Reason | Requirements |
|---|---|---|
| Modular layered monolith instead of event-driven microservices | A place must never be given to two people: capacity changes run in one database transaction that locks the listing row (`SELECT … FOR UPDATE`). Microservices would only be eventually consistent. One container also fits a five-person team, nine weeks and free hosting. Module boundaries keep the option to extract a module later. | FR-24, NFR-12, NFR-06 |
| Layers: routers → services → repositories → models | Routers handle HTTP only; services hold rules and transactions, so web and mobile share one rule and tests call services without HTTP. AI packages sit behind interfaces. | NFR-16 |
| JWT with user ID and `jti`, role read on every request | A role change or suspension takes effect at once. Sign-out puts the `jti` on a denylist; password reset and suspension move `sessions_valid_from`, which invalidates older tokens on every device. | FR-03, FR-50, NFR-03 |
| bcrypt, login throttling, single-use hashed links | Passwords are never stored in clear text; 5 failures in 15 minutes return 429; reset and verification tokens are stored as SHA-256 hashes. | FR-02, FR-05, NFR-01 |
| Public area instead of the meeting point | Discovery shows the district centre and whole-kilometre distances from it; the exact point is returned only to the organizer and approved participants. | FR-13 |
| Time in UTC, read through `core/clock.py` | Stored in UTC, returned in Istanbul time; tests can move the clock to check offers, reminders and rating windows. | FR-25, FR-29, FR-33 |
| Background jobs in the API process | One loop every 30 s refreshes offers, sends reminders and pushes, closes attendance and computes embeddings. Free hosting has no separate worker or queue; with several instances a lock would be needed. | FR-25, FR-28, FR-33 |
| AI only behind interfaces, never on the critical path without a fallback | See the external components table. | NFR-11, NFR-17 |

Assumptions and limits: the free Render instance has 512 MB and sleeps after 15 minutes without traffic, so the first request can take about a minute; Gemini has per-minute quotas, which is why extraction is limited to 20 requests per user per day (NFR-15.2). Deployment status on 2026-12-20: the CI runs on every pull request; Brevo e-mail and Expo push have been enabled on production since 16 December; Android builds with EAS and the FCM credentials are not set up yet (#37, #42).

### 2.2 Component (Package) Diagram

![Component diagram](images/ds-components.png)

**Component diagram notes:**
Every backend component is a group of routers and services in `backend/app/`. Solid arrows are in-process calls; dashed arrows are calls to external services. The clients call the components only through the REST API. CMP-06 is used by every component that saves user text; CMP-05 is called by every component that informs users, and its background job drives time-based work in CMP-03 and CMP-09.

#### Component and Service Responsibilities

| ID | Component | Packages | Inputs | Outputs | Requirements |
|---|---|---|---|---|---|
| CMP-01 | Accounts and verification | `auth_service`, `password_reset`, `bans`, `verification_service`, `account_service`, `email` | Registration, credentials, reset and verification requests | Tokens, verified-student status, emails | FR-01–FR-03, FR-05–FR-08, FR-56, FR-58 |
| CMP-02 | Profiles | `profile_service` | Profile changes, profile requests | Own and public profiles | FR-04, FR-53 |
| CMP-03 | Listings and participation | `listing_service`, `participation_service` | Listing data, join actions, organizer decisions | Listings, request statuses, waitlist offers | FR-09–FR-13, FR-22–FR-26, FR-55 |
| CMP-04 | Discovery and search | `listing_search`, `geo` | Filters, keyword, point and radius | Listing pages with district and distance | FR-13, FR-18–FR-21 |
| CMP-05 | Notifications, message board, jobs | `notification_service`, `push`, `expo_delivery`, `board_service`, `jobs` | Events from other components, messages, push tokens | Notifications, pushes, board messages, timed actions | FR-27–FR-32 |
| CMP-06 | Content moderation | `moderation/`, `moderation_admin` | Text to check, reports, moderator decisions | Visibility, cases, suspensions, audit log | FR-44–FR-52, NFR-17.2, NFR-20 |
| CMP-07 | Recommendations | `recommendations/`, `recommendations.py`, `listing_embeddings` | Interests, history, eligible listings | Up to 10 ranked listings | FR-39, FR-40 |
| CMP-08 | Clubs | `club_service` | Club and membership requests, member changes | Clubs, members, publishing rights | FR-14–FR-17, FR-51 |
| CMP-09 | Ratings, trust and blocking | `rating_service`, `trust_service` | Attendance, ratings, blocks, disputes | Trust score, rating tasks, blocks | FR-33–FR-38, FR-54, FR-57 |
| CMP-10 | Listing extraction | `listing_ai/` | Free-text description | Listing draft with unfilled fields | FR-41–FR-43, NFR-15.2 |
| CMP-11 | Web client | `web/src/` | User actions | API requests, screens | All UI requirements |
| CMP-12 | Mobile client | `mobile/src/` | User actions, device location, push permission | API requests, screens, push token | All UI requirements |

---

## 3. Low Level Design

### 3.1 Class Diagrams

Each diagram shows the models (SQLAlchemy entities), services and interfaces of one component, with attributes, operations and relationships. Services are Python modules of functions; they are drawn as classes whose operations are those functions. `db` is the SQLAlchemy session.

#### 3.1.1 CMP-01 Accounts and verification

![CMP-01 class diagram](images/ds-class-cmp01.png)

`User` holds the account, role, suspension fields and verified university. `AuthService` registers and signs in; `RevokedToken` and `LoginAttempt` support sign-out and throttling. `VerificationService` checks the address against `UniversityDomain` and stores only token hashes; `Bans` keeps HMACs of banned addresses (FR-56). `EmailSender` is an interface with a Brevo and a console implementation.

#### 3.1.2 CMP-02 Profiles

![CMP-02 class diagram](images/ds-class-cmp02.png)

`ProfileService` updates name, photo, bio and `UserInterest` rows (categories with an experience level). A changed bio is checked by CMP-06; `BioStatus` hides a flagged bio from others.

#### 3.1.3 CMP-03 Listings and participation

![CMP-03 class diagram](images/ds-class-cmp03.png)

A `Listing` has one organizer and many `JoinRequest`s (one per user). `ListingService` validates and saves listings; `effective_status` derives *started* and *completed* from the time. `ParticipationService` changes requests while the listing row is locked; `refresh` turns freed places into offers and expires old ones.

#### 3.1.4 CMP-04 Discovery and search

![CMP-04 class diagram](images/ds-class-cmp04.png)

The router turns query parameters into `ListingFilters`. `listing_search.search` combines the discoverability conditions, the filters, a folded keyword match and, for a point and radius, a bounding-box pre-filter followed by a haversine check on the district centre (`geo`).

#### 3.1.5 CMP-05 Notifications, message board, jobs

![CMP-05 class diagram](images/ds-class-cmp05.png)

`NotificationService.notify` writes a `Notification` and, if the user has a `PushToken` and has not disabled the type, a pending `PushDelivery`. `ExpoPushSender` implements `PushSender`; `Jobs.run_once` runs the timed steps. `BoardService` serves `BoardMessage`s to the organizer and approved participants.

#### 3.1.6 CMP-06 Content moderation

![CMP-06 class diagram](images/ds-class-cmp06.png)

`ModerationService.check` uses a `TextClassifier` (Gemini) or the `KeywordStore` and flags unsafe content in the `ModerationQueue`. Content passed only by the keyword list is queued for a Gemini re-check (`moderation_recheck`, run by the background job in batches of 50 with a 120-second claim lease, so two workers never take the same item); each case records its `source` (Gemini, keyword or re-check). `ModerationAdmin` serves moderators: reports, queue, decisions, suspensions, reinstatement with a reason, keyword and domain lists; every action is stored in `ModeratorAction`.

#### 3.1.7 CMP-07 Recommendations

![CMP-07 class diagram](images/ds-class-cmp07.png)

`ListingEmbeddings.refresh` (background job) stores vectors per listing and category. `RecommendationService` builds the user vector (interests plus 0.2 × history) and ranks eligible listings; on PostgreSQL the ranking is one pgvector query.

#### 3.1.8 CMP-08 Clubs

![CMP-08 class diagram](images/ds-class-cmp08.png)

A `Club` belongs to a university and has `ClubMember`s with the role admin or member and `MembershipRequest`s. `ClubService.check_can_publish` lets only administrators of an active club post official events; the last administrator cannot leave.

#### 3.1.9 CMP-09 Ratings, trust and blocking

![CMP-09 class diagram](images/ds-class-cmp09.png)

`Attendance`, `Rating`, `Block` and `NoShowDispute` belong to a completed listing or a pair of users. `TrustService.trust_of` computes the score when read (mean rating minus 0.5 per no-show and 0.25 per late cancellation; "new member" below 3 ratings), so no stored value can go stale.

#### 3.1.10 CMP-10 Listing extraction

![CMP-10 class diagram](images/ds-class-cmp10.png)

`parse_description` counts the daily limit, calls a `ListingExtractor` (Gemini implementation) and turns the answer into a `ListingDraft` with `build_draft`, which keeps only values that pass the manual form's rules.

#### 3.1.11 CMP-11 Web client

![CMP-11 class diagram](images/ds-class-cmp11.png)

Pages call feature API modules, which all use `apiFetch` (base URL, bearer token, problem+json parsing). `AuthProvider` keeps the session; a 401 handler signs the user out. Route guards protect signed-in and moderator pages.

#### 3.1.12 CMP-12 Mobile client

![CMP-12 class diagram](images/ds-class-cmp12.png)

Expo Router screens use hooks (`useLoad`, `useMessageBoard`) that call `endpoints.ts` over the shared `apiFetch`. `push.ts` asks for permission and registers the Expo token with the API.

### 3.2 Sequence or Collaboration Diagrams

Each diagram shows the actor, the client, the router, the services of Section 3.1 and the database or external services for one use case of the Requirements Analysis. `alt` blocks are the alternative and exception flows; error answers carry the code shown.

#### 3.2.1 Use Case Design Coverage Matrix

| Use case ID | Use case name | Related functional requirement ID(s) | Participating component ID(s) | Diagram reference |
|---|---|---|---|---|
| UC-01 | Register and Sign In | FR-01, FR-02, FR-05, FR-56, FR-58 | CMP-01, CMP-11, CMP-12 | 3.2.2 |
| UC-02 | Manage Profile and Account | FR-04, FR-06, FR-44, FR-53 | CMP-01, CMP-02, CMP-06 | 3.2.3 |
| UC-03 | Verify School Email | FR-07, FR-08, FR-56 | CMP-01 | 3.2.4 |
| UC-04 | Create Activity Listing | FR-09, FR-10, FR-13, FR-44, FR-55 | CMP-03, CMP-06, CMP-05 | 3.2.5 |
| UC-05 | Create Listing from a Description | FR-41–FR-43 | CMP-10 | 3.2.6 |
| UC-06 | Edit or Cancel Listing | FR-03, FR-11, FR-12, FR-37, FR-44 | CMP-03, CMP-06, CMP-05 | 3.2.7 |
| UC-07 | Manage Club and Publish Official Event | FR-14–FR-17 | CMP-08, CMP-06, CMP-03 | 3.2.8 |
| UC-08 | Discover Activities | FR-13, FR-18–FR-21, FR-53 | CMP-04, CMP-03 | 3.2.9 |
| UC-09 | Request to Join Activity | FR-09, FR-16, FR-22–FR-24, FR-38, FR-55 | CMP-03, CMP-09, CMP-05 | 3.2.10 |
| UC-10 | Review Join Requests | FR-23, FR-24, FR-53, FR-54 | CMP-03, CMP-05 | 3.2.11 |
| UC-11 | Leave Activity and Promote from Waitlist | FR-23, FR-25, FR-26 | CMP-03, CMP-05 | 3.2.12 |
| UC-12 | Receive Notifications | FR-27–FR-29 | CMP-05 | 3.2.13 |
| UC-13 | Use Activity Message Board | FR-30–FR-32, FR-44 | CMP-05, CMP-06 | 3.2.14 |
| UC-14 | Rate Participants after Activity | FR-34, FR-35, FR-38, FR-57 | CMP-09 | 3.2.15 |
| UC-15 | Mark Attendance | FR-33, FR-36, FR-37, FR-54, FR-57 | CMP-09, CMP-05 | 3.2.16 |
| UC-16 | Get Activity Recommendations | FR-39, FR-40 | CMP-07, CMP-03 | 3.2.17 |
| UC-17 | Check Content Automatically | FR-44–FR-46 | CMP-06 | 3.2.18 |
| UC-18 | Report Content or User | FR-47 | CMP-06 | 3.2.19 |
| UC-19 | Review Reports and Flagged Content | FR-03, FR-46, FR-48–FR-52, FR-56, FR-57 | CMP-06, CMP-08, CMP-09, CMP-05 | 3.2.20 |

#### 3.2.2 UC-01 — Register and Sign In

| Field | Description |
|---|---|
| **Use case ID** | UC-01 |
| **Related Project Plan task(s)** | T-04, T-05, T-15 (WBS-4.1, WBS-4.3, WBS-4.4) |
| **Related functional requirement(s)** | FR-01, FR-02, FR-05, FR-56, FR-58 |
| **Actor(s)** | UT-01 Visitor; UT-07 Email Service |
| **Participating components** | CMP-01, CMP-11, CMP-12 |
| **Pre-condition(s)** | Not signed in. |
| **Post-condition(s)** | Signed in with a 24-hour token. |

![UC-01 sequence](images/ds-seq-uc01.png)

**Main success flow:** The client posts the form; `RegisterRequest` validates it; `AuthService.register` checks `Bans`, stores the bcrypt hash and returns a token. Sign-in calls `login`, which checks throttling, verifies the password, records the attempt and returns a JWT.

**Alternative / exception flows:** A banned or registered address gets 409. Five failures in 15 minutes give 429 with `Retry-After` (E2). Wrong credentials give 401, a suspended account 403. Password reset (A2) follows the same pattern through `PasswordResetService`.

#### 3.2.3 UC-02 — Manage Profile and Account

| Field | Description |
|---|---|
| **Use case ID** | UC-02 |
| **Related Project Plan task(s)** | T-04, T-14 (WBS-4.2, WBS-4.3) |
| **Related functional requirement(s)** | FR-04, FR-06, FR-44, FR-53 |
| **Actor(s)** | UT-02 Participant |
| **Participating components** | CMP-02, CMP-06, CMP-01 |
| **Pre-condition(s)** | Signed in. |
| **Post-condition(s)** | Profile updated, or account deleted. |

![UC-02 sequence](images/ds-seq-uc02.png)

**Main success flow:** `PATCH /users/me` reaches `update_profile`, which validates and saves the fields; a changed bio is checked by `ModerationService.check`. The response is the current user.

**Alternative / exception flows:** Invalid values return 422 and keep the old profile (E1). A flagged bio is saved as *under review* and hidden (E2). Account deletion (A1) needs the password; `delete_account` cancels upcoming own listings, withdraws requests, clears personal data and anonymises the account so that other users' history stays intact.

#### 3.2.4 UC-03 — Verify School Email

| Field | Description |
|---|---|
| **Use case ID** | UC-03 |
| **Related Project Plan task(s)** | T-04, T-05, T-15 (WBS-5.1, WBS-5.2) |
| **Related functional requirement(s)** | FR-07, FR-08, FR-56 |
| **Actor(s)** | UT-02 Participant; UT-07 Email Service |
| **Participating components** | CMP-01 |
| **Pre-condition(s)** | Signed in, not verified. |
| **Post-condition(s)** | Verified student with university badge. |

![UC-03 sequence](images/ds-seq-uc03.png)

**Main success flow:** `request_verification` finds the university by domain, deletes older open requests, stores a hashed token valid for 24 hours and returns 202; the email is sent in the background. Opening the link calls `confirm_verification`, which marks the user verified and clears the stored address.

**Alternative / exception flows:** An unknown domain returns 422; a banned or already used address is refused (E1). Resending (A1) invalidates the old link. An unknown, used or expired link returns 400 (E2).

#### 3.2.5 UC-04 — Create Activity Listing

| Field | Description |
|---|---|
| **Use case ID** | UC-04 |
| **Related Project Plan task(s)** | T-05, T-06, T-08, T-09, T-14 (WBS-6.1, WBS-6.2, WBS-6.3) |
| **Related functional requirement(s)** | FR-09, FR-10, FR-13, FR-44, FR-55 |
| **Actor(s)** | UT-02 Participant (becomes UT-03 Organizer); UT-10 Map Service |
| **Participating components** | CMP-03, CMP-06, CMP-05 |
| **Pre-condition(s)** | Signed in, not suspended. |
| **Post-condition(s)** | The listing is published or held for review. |

![UC-04 sequence](images/ds-seq-uc04.png)

**Main success flow:** `ListingCreateRequest` validates the fields; `create_listing` checks the future start, the daily limit of five and the audience rules, saves the listing and its public district, and has the text checked. The response is 201.

**Alternative / exception flows:** Invalid fields return 422 (E1). Flagged text leaves the listing *under review* and notifies the organizer (E2). The daily limit returns 429 (E3). A1 is UC-05; A2 only changes the point sent by the client.

#### 3.2.6 UC-05 — Create Listing from a Description

| Field | Description |
|---|---|
| **Use case ID** | UC-05 |
| **Related Project Plan task(s)** | T-13 (WBS-13.1, WBS-13.2) |
| **Related functional requirement(s)** | FR-41, FR-42, FR-43 |
| **Actor(s)** | UT-02 Participant; UT-09 AI Language Service |
| **Participating components** | CMP-10 |
| **Pre-condition(s)** | The UC-04 form is open. |
| **Post-condition(s)** | Nothing is published without confirmation. |

![UC-05 sequence](images/ds-seq-uc05.png)

**Main success flow:** `parse_description` counts the request, calls `GeminiListingExtractor.extract` with the text as data and a calendar of the next 14 days, and `build_draft` returns only stated, valid values. The organizer reviews the form and publishes it through UC-04.

**Alternative / exception flows:** Without an extractor or on an error the answer is 503 and the form stays manual (E1); the 21st request in a day returns 429. Instructions inside the text are treated as data and every value is validated (E2).

#### 3.2.7 UC-06 — Edit or Cancel Listing

| Field | Description |
|---|---|
| **Use case ID** | UC-06 |
| **Related Project Plan task(s)** | T-04, T-06, T-11, T-14 (WBS-6.1, WBS-6.2) |
| **Related functional requirement(s)** | FR-03, FR-11, FR-12, FR-37, FR-44 |
| **Actor(s)** | UT-03 Organizer |
| **Participating components** | CMP-03, CMP-06, CMP-05 |
| **Pre-condition(s)** | Own listing, not started. |
| **Post-condition(s)** | Listing updated or cancelled; participants informed. |

![UC-06 sequence](images/ds-seq-uc06.png)

**Main success flow:** `update_listing` accepts only the organizer before the start, saves the changed fields, checks changed text and notifies participants about schedule changes.

**Alternative / exception flows:** A capacity below the approved participants returns 409 (E1); flagged text is held (E2). Cancelling (A1) calls `cancel_listing`, which marks a late cancellation inside 24 hours (FR-37.2) and notifies every approved and waiting user.

#### 3.2.8 UC-07 — Manage Club and Publish Official Event

| Field | Description |
|---|---|
| **Use case ID** | UC-07 |
| **Related Project Plan task(s)** | T-07 (WBS-7.1, WBS-7.2) |
| **Related functional requirement(s)** | FR-14–FR-17 |
| **Actor(s)** | UT-04 Verified Student, UT-05 Club Administrator, UT-06 Moderator |
| **Participating components** | CMP-08, CMP-06, CMP-03 |
| **Pre-condition(s)** | Verified student, or club administrator. |
| **Post-condition(s)** | Active club; official events carry its badge. |

![UC-07 sequence](images/ds-seq-uc07.png)

**Main success flow:** `request_club` creates a pending club and a queue case; the moderator's approval makes the requester the first administrator. Administrators decide membership requests while the club row is locked. An official event is a listing with `clubId`; `check_can_publish` allows only administrators of an active club, optionally for members only.

**Alternative / exception flows:** A non-verified requester gets 403 (precondition). A rejected request notifies the requester (E1). Membership requests (A1) and removing members (A2) use `request_membership` and `remove_member`; the last administrator cannot leave (409 `LAST_ADMIN`, E2).

#### 3.2.9 UC-08 — Discover Activities

| Field | Description |
|---|---|
| **Use case ID** | UC-08 |
| **Related Project Plan task(s)** | T-04, T-06, T-08 (WBS-8.1, WBS-8.2, WBS-8.3) |
| **Related functional requirement(s)** | FR-13, FR-18–FR-21, FR-53 |
| **Actor(s)** | UT-02 Participant, UT-01 Visitor; UT-10 Map Service |
| **Participating components** | CMP-04, CMP-03, CMP-11, CMP-12 |
| **Pre-condition(s)** | None. |
| **Post-condition(s)** | A matching listing is shown. |

![UC-08 sequence](images/ds-seq-uc08.png)

**Main success flow:** `search` applies the discoverability conditions (open or full, not started, visible, organizer not blocked), the filters, a folded keyword match and the distance check, and returns a page ordered by start time. The client draws circles around district centres. The detail comes from `get_visible_listing`.

**Alternative / exception flows:** Without device location the user picks a point (A1). A visitor is asked to sign in before joining (A2). No results show the empty state with "clear filters" (E1); invalid filters return 422.

#### 3.2.10 UC-09 — Request to Join Activity

| Field | Description |
|---|---|
| **Use case ID** | UC-09 |
| **Related Project Plan task(s)** | T-05, T-06, T-07, T-09, T-11 (WBS-9.1, WBS-9.3) |
| **Related functional requirement(s)** | FR-09, FR-16, FR-22–FR-24, FR-38, FR-55 |
| **Actor(s)** | UT-02 Participant |
| **Participating components** | CMP-03, CMP-09, CMP-05 |
| **Pre-condition(s)** | Signed in, listing not started. |
| **Post-condition(s)** | One request per user and listing; capacity never exceeded. |

![UC-09 sequence](images/ds-seq-uc09.png)

**Main success flow:** `create_request` locks the listing row, refreshes offers, checks ownership, audience, blocking and limits, and stores the request as approved (open mode with a free place) or pending; the organizer or applicant is notified.

**Alternative / exception flows:** A full listing waitlists the request with its position (A1); approval mode leads to UC-10 (A2). Restrictions return 403 or 409 with a reason (E1); an existing request returns `ALREADY_REQUESTED` (E2); limits return 429.

#### 3.2.11 UC-10 — Review Join Requests

| Field | Description |
|---|---|
| **Use case ID** | UC-10 |
| **Related Project Plan task(s)** | T-04, T-09, T-11 (WBS-9.1, WBS-9.3) |
| **Related functional requirement(s)** | FR-23, FR-24, FR-53, FR-54 |
| **Actor(s)** | UT-03 Organizer |
| **Participating components** | CMP-03, CMP-09, CMP-05 |
| **Pre-condition(s)** | Own listing with pending requests. |
| **Post-condition(s)** | Capacity never exceeded. |

![UC-10 sequence](images/ds-seq-uc10.png)

**Main success flow:** `requests_for_listing` returns messages, profiles, badges and trust. `approve` locks the listing, approves the request, notifies the applicant and, if the listing is now full, moves remaining pending requests to the waitlist.

**Alternative / exception flows:** Switching to open mode (A1) approves pending requests in order. If the last place was taken meanwhile, the request is waitlisted and 409 `LISTING_FULL` is returned (A2, E1). `reject` stores an optional reason and notifies the applicant.

#### 3.2.12 UC-11 — Leave Activity and Promote from Waitlist

| Field | Description |
|---|---|
| **Use case ID** | UC-11 |
| **Related Project Plan task(s)** | T-09 (WBS-9.1, WBS-9.3) |
| **Related functional requirement(s)** | FR-23, FR-25, FR-26 |
| **Actor(s)** | UT-02 Participant; UT-03 Organizer |
| **Participating components** | CMP-03, CMP-05 |
| **Pre-condition(s)** | Approved or waiting; not started. |
| **Post-condition(s)** | The place is taken by someone who confirmed, or free. |

![UC-11 sequence](images/ds-seq-uc11.png)

**Main success flow:** `withdraw` frees the place, records a late cancellation inside 24 hours and `refresh` offers the place to the first waitlisted user with a deadline (2 hours; 30 minutes close to the start). `accept_offer` approves them.

**Alternative / exception flows:** Withdrawing a pending request has no penalty (A1). Removal by the organizer (A2) frees the place the same way. Declining or expiry (A3, processed by `refresh_due_listings`) offers the place to the next person. At the start time open offers end (E1).

#### 3.2.13 UC-12 — Receive Notifications

| Field | Description |
|---|---|
| **Use case ID** | UC-12 |
| **Related Project Plan task(s)** | T-09 (WBS-9.2, WBS-9.3) |
| **Related functional requirement(s)** | FR-27–FR-29 |
| **Actor(s)** | UT-02 Participant; UT-08 Push Notification Service |
| **Participating components** | CMP-05 |
| **Pre-condition(s)** | An FR-27 event, or a start in 24 or 2 hours. |
| **Post-condition(s)** | Every affected user has an in-app notification. |

![UC-12 sequence](images/ds-seq-uc12.png)

**Main success flow:** `notify` writes the in-app notification and, if allowed, a pending push delivery. The background job sends reminders and delivers pending pushes through `ExpoPushSender`. The user lists and opens notifications, which marks them read.

**Alternative / exception flows:** If push is off for the type (A1) only the in-app notification exists. If Expo fails (E1) the delivery is retried five times with growing delays; invalid tokens are removed.

#### 3.2.14 UC-13 — Use Activity Message Board

| Field | Description |
|---|---|
| **Use case ID** | UC-13 |
| **Related Project Plan task(s)** | T-10, T-14 (WBS-10.1, WBS-10.2) |
| **Related functional requirement(s)** | FR-30–FR-32, FR-44 |
| **Actor(s)** | UT-02 Participant (approved), UT-03 Organizer |
| **Participating components** | CMP-05, CMP-06 |
| **Pre-condition(s)** | Organizer or approved participant. |
| **Post-condition(s)** | The message is visible or held for review. |

![UC-13 sequence](images/ds-seq-uc13.png)

**Main success flow:** `post_message` stores the message, has it checked and notifies the other members. Clients poll every 8 seconds with `after` for new messages and `changedSince` for deletions and re-moderated messages.

**Alternative / exception flows:** Deleting a message (A1) uses `delete_message`. Users who are not approved get 403 `BOARD_ACCESS_DENIED` (E1). A flagged message is hidden until reviewed (E2).

#### 3.2.15 UC-14 — Rate Participants after Activity

| Field | Description |
|---|---|
| **Use case ID** | UC-14 |
| **Related Project Plan task(s)** | T-11, T-15 (WBS-11.1, WBS-11.2) |
| **Related functional requirement(s)** | FR-34, FR-35, FR-38, FR-57 |
| **Actor(s)** | UT-02 Participant, UT-03 Organizer as attendees |
| **Participating components** | CMP-09 |
| **Pre-condition(s)** | Attendance final, rating window open. |
| **Post-condition(s)** | Ratings stored and hidden from the ratee. |

![UC-14 sequence](images/ds-seq-uc14.png)

**Main success flow:** `rating_tasks` lists the attendees still to rate; each `rate` call stores one hidden 1–5 rating. The trust score is computed from the ratings when read.

**Alternative / exception flows:** Blocking an attendee (A1) calls `TrustService.block`. A no-show cannot rate but can dispute (A2, `dispute_no_show`, reviewed in UC-19). Outside the window or for non-attendees the answer is 409 or 403 (E1); a second rating returns `ALREADY_RATED` (E2).

#### 3.2.16 UC-15 — Mark Attendance

| Field | Description |
|---|---|
| **Use case ID** | UC-15 |
| **Related Project Plan task(s)** | T-11, T-15 (WBS-11.1, WBS-11.2) |
| **Related functional requirement(s)** | FR-33, FR-36, FR-37, FR-54, FR-57 |
| **Actor(s)** | UT-03 Organizer |
| **Participating components** | CMP-09, CMP-05 |
| **Pre-condition(s)** | The activity has ended and is completed. |
| **Post-condition(s)** | Attendance final. |

![UC-15 sequence](images/ds-seq-uc15.png)

**Main success flow:** The job's `process_due` completes ended listings and reminds the organizer. `mark_attendance` saves the marks and notifies new no-shows. After 24 hours the job finalises attendance and opens the rating window.

**Alternative / exception flows:** Unmarked participants count as attended (A1). Marking after 24 hours returns 409 `ATTENDANCE_WINDOW_CLOSED` (E1).

#### 3.2.17 UC-16 — Get Activity Recommendations

| Field | Description |
|---|---|
| **Use case ID** | UC-16 |
| **Related Project Plan task(s)** | T-12 (WBS-12.1) |
| **Related functional requirement(s)** | FR-39, FR-40 |
| **Actor(s)** | UT-02 Participant |
| **Participating components** | CMP-07, CMP-03 |
| **Pre-condition(s)** | Signed in. |
| **Post-condition(s)** | No excluded listing is shown. |

![UC-16 sequence](images/ds-seq-uc16.png)

**Main success flow:** `recommend_for` builds the user vector from interests and history, restricts candidates with the same `joinable_conditions` as a join request and ranks them by vector distance, returning up to ten.

**Alternative / exception flows:** Without interests the list is empty and the client asks for interests (E1); without eligible listings it is empty and links to Discover (E2). No Gemini call is made per request.

#### 3.2.18 UC-17 — Check Content Automatically

| Field | Description |
|---|---|
| **Use case ID** | UC-17 |
| **Related Project Plan task(s)** | T-14 (WBS-14.1) |
| **Related functional requirement(s)** | FR-44–FR-46 |
| **Actor(s)** | UT-09 AI Language Service; started from UC-02, UC-04, UC-06, UC-13 |
| **Participating components** | CMP-06 |
| **Pre-condition(s)** | A listing, message or bio was saved. |
| **Post-condition(s)** | Content published or held; nothing deleted. |

![UC-17 sequence](images/ds-seq-uc17.png)

**Main success flow:** `check` sends the text as data to the classifier, receives one of five categories and returns *public* visibility for safe content.

**Alternative / exception flows:** Unsafe content opens a case and is hidden (A1). Without a classifier, on errors or invalid answers the keyword list decides (E1); such content is checked again by Gemini later and hidden if it is then flagged. Instruction-like text is only logged; it cannot change the result (NFR-17.2).

#### 3.2.19 UC-18 — Report Content or User

| Field | Description |
|---|---|
| **Use case ID** | UC-18 |
| **Related Project Plan task(s)** | T-15 (WBS-15.1) |
| **Related functional requirement(s)** | FR-47 |
| **Actor(s)** | UT-02 Participant |
| **Participating components** | CMP-06 |
| **Pre-condition(s)** | Signed in. |
| **Post-condition(s)** | The report is queued. |

![UC-18 sequence](images/ds-seq-uc18.png)

**Main success flow:** `create_report` checks the target, joins an open report case for the same content or opens one, and stores the report with its reason.

**Alternative / exception flows:** A second report by the same user returns 409 `ALREADY_EXISTS` (E1).

#### 3.2.20 UC-19 — Review Reports and Flagged Content

| Field | Description |
|---|---|
| **Use case ID** | UC-19 |
| **Related Project Plan task(s)** | T-04, T-05, T-07, T-11, T-14, T-15 (WBS-15.1, WBS-15.2) |
| **Related functional requirement(s)** | FR-03, FR-46, FR-48–FR-52, FR-56, FR-57 |
| **Actor(s)** | UT-06 Moderator |
| **Participating components** | CMP-06, CMP-08, CMP-09, CMP-05, CMP-11 |
| **Pre-condition(s)** | Moderator role. |
| **Post-condition(s)** | Decision recorded and logged, users notified. |

![UC-19 sequence](images/ds-seq-uc19.png)

**Main success flow:** `queue` lists cases with content, source and reporters. `decide` restores or removes the content, closes all open cases of it, records the action (NFR-20) and notifies the author. `suspend` sets the suspension or ban, ends all sessions and bans the addresses.

**Alternative / exception flows:** Reinstatement (A1) requires a reason. Club requests (A2) and no-show disputes (A4) have their own decision endpoints. Keywords and university domains (A3) are managed from list pages. A case already decided returns 409 (E1).

### 3.3 Data Flow Diagram

#### 3.3.1 Level 0 — Context Diagram

![DFD Level 0](images/ds-dfd-level-0.png)

**Diagram notes:**
GetIn (process 0) receives account data, listings, filters, join actions, messages, ratings, reports and club requests from users, and decisions, suspensions and list changes from moderators. It returns statuses, listings, recommendations, notifications and the moderation queue. It sends text to the AI service and receives classes, draft fields and embeddings; it sends links to the email service and push messages to the push service, which returns receipts; it requests map tiles. Changes from the Requirements Analysis are listed at the end of this section.

#### 3.3.2 Level 1 — Main System Processes

![DFD Level 1](images/ds-dfd-level-1.png)

| Process ID | Process name | Input data flows | Output data flows | Related data store(s) | Related FR / UC ID(s) |
|---|---|---|---|---|---|
| 1.0 | Manage accounts | Registration, profile, trust score | Links, bio text | D1, D6 | FR-01–FR-08 / UC-01–UC-03 |
| 2.0 | Manage listings | Listing data, description, club rights, map tiles | Listing text, changes | D2, D8 | FR-09–FR-13, FR-41 / UC-04–UC-06 |
| 3.0 | Discover and recommend | Filters, listings, interests, history, vectors, map tiles | Listings, recommendations, listing text | D1–D3, D9 | FR-18–FR-21, FR-39 / UC-08, UC-16 |
| 4.0 | Manage participation | Join actions, capacity, mode, blocks, memberships | Request status, events | D1–D3, D8 | FR-22–FR-26 / UC-09–UC-11 |
| 5.0 | Notify and communicate | Events, changes, messages, receipts | Notifications, push, message text | D4, D5 | FR-27–FR-32 / UC-12, UC-13 |
| 6.0 | Moderate content | Listing, message and bio text, reports, club requests, disputes, decisions | Classes, queue, suspension, bio status | D1, D7 | FR-44–FR-52 / UC-17–UC-19 |
| 7.0 | Rate and score | Attendance, ratings, attendees | Trust data, disputes | D3, D6 | FR-33–FR-38 / UC-14, UC-15 |
| 8.0 | Manage clubs | Club and membership requests | Club rights, club requests | D8 | FR-14–FR-17 / UC-07 |

**Diagram notes:**
Each process owns its stores: 1.0 users (D1), 2.0 listings (D2), 4.0 join requests (D3), 5.0 messages and notifications with push deliveries (D4, D5), 6.0 moderation cases (D7), 7.0 attendance and ratings (D6), 8.0 clubs (D8). D9 holds embeddings written from the AI service by the background job and read by 3.0. Every process also returns its result to the user; only the main flows are drawn. The external flows balance with Level 0: user and moderator inputs enter 1.0–8.0, AI flows touch 2.0, 3.0 and 6.0, email leaves 1.0, push flows 5.0, and map tiles reach 2.0 and 3.0.

#### 3.3.3 Level 2 — 4.0 Manage participation

| Field | Description |
|---|---|
| **Parent process ID and name** | 4.0 — Manage participation |
| **Related Project Plan subtask** | T-09 / WBS-9.1 |
| **Related use case(s)** | UC-09, UC-10, UC-11 |
| **Related functional requirement(s)** | FR-22–FR-26, FR-55 |
| **Reason for decomposition** | It has the most rules and the only concurrency risk: capacity must hold when several users act at once. |

![DFD Level 2](images/ds-dfd-level-2.png)

| Subprocess ID | Subprocess name | Input data | Output data | Purpose |
|---|---|---|---|---|
| 4.1 | Check eligibility | Join request; verification, blocks, suspension, limits (D1); memberships (D8); audience, start (D2); existing requests and counts (D3) | Eligible request or refusal with code | Applies FR-09, FR-16, FR-22, FR-38 and FR-55 while the listing row is locked. |
| 4.2 | Place request | Eligible request; capacity, join mode (D2); approved count, active offers (D3) | Pending, approved or waitlisted request; listing open/full; events | Decides the initial status (FR-22, FR-24). |
| 4.3 | Decide request | Organizer's approve, reject or remove; capacity; pending request | New status; listing open/full; events | Applies the organizer's decision without exceeding capacity (FR-23, FR-24). |
| 4.4 | Manage offers | Withdraw, accept or decline; capacity, start; waitlist order | Offer, approval, expiry or withdrawal; listing open/full; events | Offers freed places in waitlist order and expires them (FR-25, FR-26). |

**Diagram notes:**
4.1 refuses ineligible requests with a code; eligible ones go to 4.2. 4.2, 4.3 and 4.4 write D3, set the listing to open or full in D2, return the status to the user and send events to 5.0. All four run inside one transaction with the listing row locked, so two subprocesses cannot give the same place twice. The boundary flows match process 4.0 in Level 1: join actions from the user, D1, D2, D3 and D8 as inputs, request statuses, D2 and D3 updates and events to 5.0 as outputs.

#### DFD Updates from Requirements Analysis

| Diagram / process affected | Change from Requirements Specification | Reason for change | Related requirement or design component |
|---|---|---|---|
| Level 0, Level 1 2.0 | Removed "address queries" and "positions" to the map service; only tile requests and tiles remain. | The backend derives the district locally (`geo`); no geocoder is called. | FR-13 / CMP-04 |
| Level 0, Level 1 5.0 | Added receipts from the push service; D5 also holds push deliveries. | Expo returns tickets and receipts that the job checks for retries. | FR-28, NFR-11 / CMP-05 |
| Level 0 | Moderator inputs extended to club and dispute decisions, suspensions, keywords and domains; output adds the audit log. | These moderator functions were designed in CMP-06. | FR-46, FR-50–FR-52, FR-57, NFR-20 |
| Level 1 | Added D9 Embeddings and the flow AI → D9 → 3.0; 3.0 sends listing text. | Recommendations rank by stored vectors computed in the background. | FR-39 / CMP-07 |
| Level 1 | Added bio text 1.0 → 6.0, club requests 8.0 → 6.0 and disputes 7.0 → 6.0. | These are checked or decided in the moderation queue. | FR-44, FR-51, FR-57 / CMP-06 |
| Level 1 | Added D1 and D8 → 4.0 and trust D6 → 1.0. | Balances Level 2 inputs; trust is computed when profiles are read. | FR-38, FR-54 / CMP-09 |
| Level 2 | Added suspension and counts to 4.1; named the organizer and offer actions. | Matches the implemented checks and the row lock. | FR-55 / CMP-03 |
