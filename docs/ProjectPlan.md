# Software Engineering — Project Plan

## Cover Page

| Field | Details |
|---|---|
| **Course** | BLG 411E Software Engineering |
| **Report name** | Project Plan |
| **Project title** | GetIn |
| **Group name / number** | Iterate |
| **Group members** | Elif Işıl Özhan — 150230035, Aleyna Polat — 150220058, Elif Züleyha Taçyıldız — 150220074, Hakan Taha Işık — 150220047, Rojhat Baran — 150220048, AI Agent |
| **Instructor** | Muhammet Alpaslan Tavukçu |
| **Submission date** | 2026-11-07 |
| **Document version** | 1.2 |

**Revision history**

| Version | Date | Changes |
|---|---|---|
| 1.0 | 2026-10-25 | Initial plan. |
| 1.1 | 2026-11-03 | Revised after instructor feedback: project-management activities added (WBS-2.4, WBS-2.5); reports split into one activity per deliverable so each ends before its deadline (WBS-2.1–2.3, WBS-3.4); human effort re-planned by phase (analysis & design / coding / testing); API contract and mock server added so clients no longer wait for the backend (WBS-1.2); workload rebalanced so no member exceeds weekly availability; backup owners for zero-float activities; one-week buffer before code freeze; AI usage, token and cost tracking added. |
| 1.2 | 2026-11-07 | Board and effort-log statements corrected to the actual state (issues for all WBS activities and the effort/token log start with Sprint 2; first comparison at the Sprint 2 review); member allocations and weekly loads shown with three decimals so that all sums match the estimates; backups that were also owners replaced; embedding source for WBS-12.1 left to the design because of the hosting memory limit, with a new risk. |

---

## 1. Introduction

### 1.1 Scope

**Project overview:**  
Many people give up on activities such as hiking, laser tag or a weekend trip because they cannot find someone to join them. GetIn is a web and mobile platform where users post activity listings, discover nearby activities and request to join them, while organizers manage participants. Universities and student clubs can publish official club events, and school email verification creates a trusted network among students. Participants coordinate through an activity message board, receive notifications, and rate each other afterwards to build a trust score. AI features recommend relevant activities, turn natural-language descriptions into listings, and flag inappropriate content. Intended users are participants looking for activity partners, organizers, club administrators and moderators.

**In scope:**
- User management, authentication (JWT) and role-based authorization
- School email verification with a verified-student badge and university-only activities
- Organization and club management (club accounts, club administrators, official club events, member lists)
- Activity listing management (category, date/time, map location, capacity, difficulty, requirements, cost information)
- Discovery and search with filters and a map of nearby activities
- Participation management with approval, capacity control, waitlist and notifications (in-app on web and mobile, push on mobile)
- Activity message board for approved participants
- Ratings and trust score with cancellation penalties
- Mobile application (Android and iOS, React Native/Expo) for participants and organizers
- AI: personalized recommendations, natural-language listing creation, content moderation
- Admin and moderation panel (web)
- API contract with mock server, cloud deployment, CI pipeline and test-first development
- Project management (Scrum ceremonies, customer meetings, progress, effort and AI-usage tracking) and project documentation

**Optional scope:**
- Real-time group chat using WebSockets (upgrade of the message board)
- Clubs inviting other clubs to joint events
- Google sign-in (OAuth 2.0)
- Progressive Web App (PWA) support for the web client
- AI-generated weather and route risk summaries for outdoor activities
- Publishing the Android app on Google Play
- Push notifications on iOS (requires a paid Apple Developer account)

**Out of scope:**
- In-app payments, ticket sales and payment processing (paid activities can be listed; payment happens outside the app)
- Voice and video calls
- Corporate accounts for companies and commercial event organizers
- Identity verification with official government IDs

**Assumptions and constraints:**  
- **Time:** the plan runs for 9 working weeks (Monday–Friday) from 2026-10-26 to 2026-12-25, in two-week sprints. Course deadlines: Requirement Specification 2026-11-02, Requirement Analysis 2026-11-23, Software Design 2026-12-07, Software Test 2026-12-21, Codebase 2026-12-25, Demo 2026-12-26, Presentation 2026-12-28. Every report activity ends on the Friday before its deadline.
- **Freezes and buffer:** feature freeze on 2026-12-11 (end of week 7); integration testing and bug fixing in week 8; week 9 (21–25 December) is kept almost free as a stabilisation buffer before the code freeze on 2026-12-25.
- **Team:** five human members working part-time alongside other courses, planned at 0.6 FTE (about 24 hours per week); in the week of 16–20 November there are no classes, so availability rises to 1.0 FTE (about 40 hours). The AI Agent is the sixth team member and supports every activity; its output is always reviewed by a human.
- **Parallel work:** the API contract (OpenAPI) and a mock server are prepared in week 2, so the web and mobile clients are built and tested against mocks and dummy data instead of waiting for the real backend.
- **Budget:** zero budget; only free tiers are used (Render, Neon, Vercel, Expo/EAS, Google AI Studio, Brevo, OpenStreetMap, GitHub). AI API calls are capped with usage limits and budget alerts so that no unexpected bills occur.
- **AI-usage reporting:** token usage of AI agents in project sessions is logged regularly (e.g. with `ccusage`) together with the hours worked, and is reported at every sprint review.
- **Technology:** Python/FastAPI and PostgreSQL backend, React/TypeScript web client, React Native/Expo mobile client, Gemini API and sentence-transformers for AI, as defined in the Project Charter.
- **Course:** test-first development, sustained use of GitHub (Issues, Projects, Actions) and every member holding one technical and one management role are mandatory.
- **Mobile:** the demo uses an Android development build (APK); push notifications are demonstrated on Android because iOS push requires a paid Apple Developer account.

### 1.2 Deliverables

| Deliverable ID | Deliverable name | Description / contents | Acceptance criterion |
|---|---|---|---|
| D-01 | Backend REST API service | FastAPI service exposing all business functions to the web and mobile clients, PostgreSQL schema and seed data. | All in-scope endpoints implemented as specified in the OpenAPI contract and passing their automated tests in CI. |
| D-02 | Web application | React/TypeScript client for participants, organizers, club administrators and moderators, including the admin panel. | All in-scope user flows can be completed in a desktop and a mobile browser against the deployed API. |
| D-03 | Mobile application | React Native/Expo app for Android and iOS covering participant and organizer features with push notifications. | Android build installs on a physical device and completes discovery, listing, joining, messaging and rating flows; push notifications are received. |
| D-04 | AI services | Recommendation engine, natural-language listing extraction and content moderation modules integrated into the backend. | Each feature works end to end; evaluation results (extraction accuracy, moderation precision) are recorded on a labeled sample set. |
| D-05 | API contract, mock server & infrastructure | OpenAPI contract with mock server, Docker Compose setup, deployed backend (Render), database (Neon), web client (Vercel) and mobile build pipeline (EAS). | Clients run against the mock server and against the deployed API; a new member runs the full stack locally with one command. |
| D-06 | Automated test suite & CI pipeline | Unit, API, UI and end-to-end tests written test-first, executed by GitHub Actions on every pull request. | CI blocks merging on failing tests; all critical end-to-end scenarios pass before the codebase deadline. |
| D-07 | Documentation & project management records | Requirements, analysis, design and test documentation, API documentation, README, user guide, demo material, meeting minutes, effort and AI-usage logs. | All course reports submitted on time; every sprint has minutes and an effort/token log; README lets a reviewer run and use the system without help. |

### 1.3 Functional Requirements / Tasks

| Task ID | Functional requirement / task | Description | Related deliverable ID(s) |
|---|---|---|---|
| T-01 | Project setup, API contract & infrastructure | Repository, Docker Compose environment, OpenAPI contract with mock server, CI workflows and cloud deployment of all components. | D-05, D-06 |
| T-02 | Project management & documentation | Sprint ceremonies and customer meetings, progress/effort/token tracking, course reports, user documentation and demo preparation. | D-07 |
| T-03 | Testing & quality assurance | Test strategy and test-first test cases, AI evaluation, integration and end-to-end testing with bug fixing, Software Test Report. | D-06, D-04, D-07 |
| T-04 | User management, authentication & authorization | Users register, log in with JWT and manage profiles with interests and experience levels; access is controlled by role (participant, organizer, club administrator, moderator). | D-01, D-02, D-03 |
| T-05 | School email verification | Students verify a university email address, receive a verified-student badge and can join activities restricted to verified students or to one university. | D-01, D-02, D-03 |
| T-06 | Activity listing management | Organizers create, edit and cancel listings with category, time, map location, capacity, difficulty, requirements and cost information. | D-01, D-02, D-03 |
| T-07 | Organization & club management | Universities and clubs have accounts with club administrators, member lists and official club events. | D-01, D-02 |
| T-08 | Discovery & search | Users browse and filter listings by category, date, difficulty, cost and distance, in list and map views. | D-01, D-02, D-03 |
| T-09 | Participation management & notifications | Join requests, organizer approval/rejection, capacity control, waitlist with automatic promotion; in-app and mobile push notifications for these events. | D-01, D-02, D-03 |
| T-10 | Activity message board | Approved participants exchange messages on a per-activity board refreshed periodically. | D-01, D-02, D-03 |
| T-11 | Ratings & trust score | After an activity participants rate each other in a blind window; the system computes a trust score and penalizes last-minute cancellations. | D-01, D-02, D-03 |
| T-12 | Personalized recommendations (AI) | Users get activity recommendations based on their interests and participation history. | D-04, D-01 |
| T-13 | Natural-language listing creation (AI) | A free-text description is converted into a pre-filled listing form that the organizer reviews before publishing. | D-04, D-02, D-03 |
| T-14 | Content moderation (AI) | Listings and messages are classified automatically and inappropriate content is flagged for moderators. | D-04, D-01 |
| T-15 | Admin & moderation panel | Moderators review reports and flagged content, suspend users and remove listings. | D-01, D-02 |

### 1.4 Non-functional Issues

| Quality attribute | Requirement / concern | How it will be assessed |
|---|---|---|
| Security | Passwords hashed (bcrypt); JWT with expiry; role-based authorization on every endpoint; message boards and exact meeting locations visible only to approved participants; secrets kept in environment variables, never in the repository. | Automated authorization tests for each role, negative tests for unauthorized access, dependency scanning in CI. |
| Privacy | Personal data (school email, location) processed in line with KVKK/GDPR principles: minimum data collection, location shared only when the user allows it, account deletion supported. | Review of the data model against a privacy checklist; manual test of account deletion and location permissions. |
| Performance | Typical API requests (search, listing details, join) respond within 500 ms on the deployed backend once warm; AI-assisted listing creation responds within 5 s. | Response-time measurement with a simple load script (e.g. Locust) on seeded data; timing of AI calls in logs. |
| Usability | Main flows (find an activity and request to join; create a listing) completable in under 2 minutes by a first-time user; responsive web layout; clear error messages; Turkish and English text supported in AI features. | Hallway usability test with at least 5 students outside the team; task-completion time and feedback recorded. |
| Reliability | Graceful degradation when external services fail (e.g. keyword moderation fallback if the Gemini API is unavailable, retry on push delivery); input validation on all endpoints. | Tests with mocked service failures; error-rate monitoring in Render logs during the test week. |
| Maintainability & testability | Layered backend (router, service, repository), typed code (TypeScript, Python type hints), OpenAPI contract as the single source of truth, test-first development, linters. | CI runs linters, contract tests and unit tests on each pull request; backend test coverage target of at least 70%. |
| Cost | AI API usage stays within free tiers; per-user call limits and budget alerts on every API key. | Weekly review of API usage dashboards and the token log at sprint reviews. |
| Portability | Web client works on current Chrome, Firefox and Safari; mobile app works on Android and iOS from one codebase. | Manual cross-browser check and testing on at least one Android and one iOS device (via Expo Go for non-push features). |

---

## 2. Project Plan — Work Breakdown Structure (WBS)

Size scale: **T = Tiny · S = Small · M = Medium · L = Large · XL = Extra-large**

| WBS activity ID | Parent task ID | Activity / subtask | Description / completion condition | Size (T/S/M/L/XL) |
|---|---|---|---|---|
| WBS-1.1 | T-01 | Repository & project skeletons | Monorepo, branch rules and PR template; FastAPI, React and Expo skeletons running together with Docker Compose. Done when every member runs the full stack locally with one command. | S |
| WBS-1.2 | T-01 | API contract (OpenAPI) & mock server | OpenAPI specification of all main resources, agreed by backend, web and mobile; a mock server (Prism) and mock data (MSW on web, fixtures on mobile) generated from it so that clients are built and tested before the real APIs exist. Done when both clients run against the mock server. | S |
| WBS-1.3 | T-01 | CI pipeline | GitHub Actions running backend, web and mobile tests and linters on every pull request. Done when a failing test blocks merging. | S |
| WBS-1.4 | T-01 | Cloud deployment | Backend on Render, database on Neon, web on Vercel, Android build with EAS; deployed early and updated on every merge to main. Done when the deployed web and mobile apps work against the cloud API. | S |
| WBS-2.1 | T-02 | Requirement Specification Report | User stories with acceptance criteria, functional and non-functional requirements. Done when the report is submitted (due 2026-11-02). | M |
| WBS-2.2 | T-02 | Requirement Analysis Report | Use-case and activity diagrams, domain model and analysis-level sequence diagrams. Done when the report is submitted (due 2026-11-23). | L |
| WBS-2.3 | T-02 | Software Design Report | Architecture, database schema, final API specification, class and sequence diagrams. Done when the report is submitted (due 2026-12-07). | M |
| WBS-2.4 | T-02 | Sprint ceremonies & customer meetings | Sprint planning, review and retrospective every two weeks, a weekly team sync, and meetings with the customer (instructor and assistants), with minutes in docs/meetings. Done when every sprint has planning, review and retrospective minutes. | L |
| WBS-2.5 | T-02 | Progress tracking, backlog & effort/token reporting | GitHub Projects kept up to date (every WBS activity is an issue with estimate, owner and status), backlog refinement, weekly log of hours and AI-agent token usage (ccusage), AI API cost monitoring, re-estimation after each sprint. Done when the board and the plan match actual progress at each sprint review. | S |
| WBS-2.6 | T-02 | User documentation, demo & presentation preparation | README, user guide, API docs, demo script, presentation slides and rehearsal. Done when the demo runs end to end on the deployed system (by 2026-12-25). | M |
| WBS-3.1 | T-03 | Test strategy & test-first test cases | Test plan, test levels and coverage targets; test cases derived from the acceptance criteria before implementation. Done when each Sprint 2 user story has (initially failing) tests in the repository. | S |
| WBS-3.2 | T-03 | AI evaluation | Labeled sample set to measure extraction accuracy and moderation precision; LLM mocks for unit tests. Done when the results are recorded for the test report. | S |
| WBS-3.3 | T-03 | Integration, end-to-end testing & bug fixing | End-to-end scenarios on web and mobile against the deployed system, followed by bug fixing. Done when all critical scenarios pass and no blocking bugs remain. | L |
| WBS-3.4 | T-03 | Software Test Report | Test plan, executed test cases, coverage, AI evaluation results and open defects. Done when the report is submitted (due 2026-12-21); results of the end-to-end tests are recorded while they run. | S |
| WBS-4.1 | T-04 | Auth & user data model API | User and role tables, registration, login, JWT and role-based access checks. Done when the auth endpoints pass their API tests. | M |
| WBS-4.2 | T-04 | Profile & interests API | Profile, interests and experience-level endpoints. Done when the profile tests pass. | S |
| WBS-4.3 | T-04 | Web auth & profile screens | Sign-up, login and profile pages, built against the mock server. Done when the flow works with mocks and with the real API. | M |
| WBS-4.4 | T-04 | Mobile auth & profile screens | Sign-up, login and profile screens with secure token storage, built against the mock server. Done when the flow works on an Android device. | M |
| WBS-5.1 | T-05 | School email verification service | Verification token, email sending, verified-student badge and university-only restrictions. Done when a student is verified through an emailed link. | S |
| WBS-5.2 | T-05 | Verification UI (web & mobile) | Verification request/status screens and badge display. Done when the badge is shown on both clients. | T |
| WBS-6.1 | T-06 | Listing CRUD API | Create, edit, cancel and view listings with validation of all fields. Done when the listing API tests pass. | M |
| WBS-6.2 | T-06 | Web listing form with map picker | Listing form with a Leaflet location picker, built against the mock server. Done when a listing is published from the web. | M |
| WBS-6.3 | T-06 | Mobile listing form | Listing form using the device location. Done when a listing is published from the phone. | S |
| WBS-7.1 | T-07 | Club & organization API | Club accounts, club administrators, member lists and official club events. Done when the club API tests pass. | S |
| WBS-7.2 | T-07 | Club pages & management UI (web) | Club profile and administration pages. Done when a club admin publishes an official event. | S |
| WBS-8.1 | T-08 | Search, filter & distance API | Filtering by category, date, difficulty, cost and distance. Done when the search tests pass with seed data. | S |
| WBS-8.2 | T-08 | Web discovery page with map | List and map views with filters. Done when nearby listings appear on the map. | M |
| WBS-8.3 | T-08 | Mobile discovery with map & location | Map and list discovery around the user's location. Done when it works on a physical device. | M |
| WBS-9.1 | T-09 | Participation & waitlist logic | Join requests, approval/rejection, capacity, waitlist with automatic promotion. Done when all participation rules pass their unit tests. | M |
| WBS-9.2 | T-09 | Notification service (in-app & push) | In-app notifications and Expo push delivery for participation events. Done when an approval triggers a push on an Android development build. | M |
| WBS-9.3 | T-09 | Participation & notification UI | Join, approval and waitlist screens and the notification list on web and mobile, built against the mock server. Done when the full join flow works on both clients. | M |
| WBS-10.1 | T-10 | Message board API | Per-activity board restricted to approved participants, polled by the clients. Done when the access-control tests pass. | S |
| WBS-10.2 | T-10 | Message board UI | Message board on web and mobile with periodic refresh. Done when messages appear on both clients within the polling interval. | T |
| WBS-11.1 | T-11 | Ratings & trust score logic | Post-activity ratings, blind rating window, trust score and cancellation penalties. Done when the trust-score rules pass their unit tests. | M |
| WBS-11.2 | T-11 | Rating UI (web & mobile) | Rating screens and trust badge on profiles. Done when a participant rates the others on both clients. | T |
| WBS-12.1 | T-12 | Recommendation engine | Multilingual text embeddings for listings and user interests, user interest vector and cosine-similarity ranking endpoint. The embedding source (a hosted embedding API or a small local model) is decided in the Software Design Report, because a local model may not fit the 512 MB memory of the free hosting tier. Done when recommendations are returned for seeded users. | S |
| WBS-13.1 | T-13 | Natural-language listing extraction | Gemini structured-output service mapping free text to listing fields. Done when the sample descriptions are parsed into valid listing data. | S |
| WBS-13.2 | T-13 | Natural-language input UI | Free-text box that pre-fills the listing form on web and mobile. Done when the form is filled from a sentence on both clients. | T |
| WBS-14.1 | T-14 | Content moderation service | Gemini classification of listings and messages with a keyword-list fallback. Done when the inappropriate samples are flagged. | S |
| WBS-15.1 | T-15 | Admin & moderation API | Reports, flagged-content queue, user suspension and listing removal. Done when the moderator-only endpoints pass their access tests. | S |
| WBS-15.2 | T-15 | Admin panel (web) | Moderator dashboard for reports and flagged content, built against the mock server. Done when a moderator resolves a flagged listing. | S |

**WBS decomposition notes:**  
Tasks are numbered in the order in which their work starts: project setup (T-01), project management and documentation (T-02) and testing (T-03) come first, followed by the functional features (T-04–T-15). Each feature is split along the system's layers into a backend activity and web and/or mobile client activities. Every feature activity follows the same internal steps: the user story and acceptance criteria are refined and the tests are written first, the AI Agent generates an implementation from this specification, and the human owner reviews, integrates and tests it.

Three changes make the work as parallel as possible. (1) The API contract and mock server (WBS-1.2) are produced in week 2, so client activities depend only on the contract and not on the real backend; integration with the real API is verified in WBS-3.3. (2) Each course report is its own activity (WBS-2.1, 2.2, 2.3, 3.4) and ends on the Friday before its deadline. (3) Project management is planned explicitly as two level-of-effort activities that run through all nine weeks (WBS-2.4, 2.5). So far the GitHub Projects board contains only the issues of the Sprint 1 activities. Before the planning of Sprint 2 (2026-11-09), every WBS activity of this plan will be opened as an issue with its estimate, owner and planned dates, and the board will then be kept up to date during the project (WBS-2.5).

> **Course guideline note:** User stories for these subtasks will be written in the separate requirements document; this project plan defines and sizes the subtasks.

---

## 3. Estimates

| WBS activity ID | Size | Estimated effort (man-weeks) | ≈ Hours | Analysis & design / Coding / Testing (man-weeks) | AI Agent share (man-weeks equivalent) | Basis / assumptions |
|---|---|---|---|---|---|---|
| WBS-1.1 | S | 0.40 | 16 | 0.08 / 0.24 / 0.08 | 0.10 | Configuration, mostly one-time setup; baseline 0.5 − 20% AI Agent share |
| WBS-1.2 | S | 0.38 | 15 | 0.38 / 0.00 / 0.00 | 0.12 | Interface specification shared by three teams; baseline 0.5 − 25% AI Agent share |
| WBS-1.3 | S | 0.40 | 16 | 0.08 / 0.24 / 0.08 | 0.10 | Configuration, mostly one-time setup; baseline 0.5 − 20% AI Agent share |
| WBS-1.4 | S | 0.40 | 16 | 0.08 / 0.24 / 0.08 | 0.10 | Configuration, mostly one-time setup; four cloud services, Docker image already exists; baseline 0.5 − 20% AI Agent share |
| WBS-2.1 | M | 0.70 | 28 | 0.70 / 0.00 / 0.00 | 0.30 | Report writing and UML diagrams; baseline 1 − 30% AI Agent share |
| WBS-2.2 | L | 1.40 | 56 | 1.40 / 0.00 / 0.00 | 0.60 | Report writing and UML diagrams; three weeks of analysis work; baseline 2 − 30% AI Agent share |
| WBS-2.3 | M | 0.70 | 28 | 0.70 / 0.00 / 0.00 | 0.30 | Report writing and UML diagrams; baseline 1 − 30% AI Agent share |
| WBS-2.4 | L | 1.80 | 72 | — (management) | 0.20 | Recurring meetings and tracking, every week; ≈ 1.6 h per member per week; baseline 2 − 10% AI Agent share |
| WBS-2.5 | S | 0.45 | 18 | — (management) | 0.05 | Recurring meetings and tracking, every week; baseline 0.5 − 10% AI Agent share |
| WBS-2.6 | M | 0.70 | 28 | — (management) | 0.30 | Documentation and demo material; baseline 1 − 30% AI Agent share |
| WBS-3.1 | S | 0.35 | 14 | 0.00 / 0.00 / 0.35 | 0.15 | Test design, execution and reporting; baseline 0.5 − 30% AI Agent share |
| WBS-3.2 | S | 0.35 | 14 | 0.00 / 0.00 / 0.35 | 0.15 | Test design, execution and reporting; baseline 0.5 − 30% AI Agent share |
| WBS-3.3 | L | 1.40 | 56 | 0.00 / 0.42 / 0.98 | 0.60 | Test design, execution and reporting; whole system on two clients; 30% of it is bug fixing; baseline 2 − 30% AI Agent share |
| WBS-3.4 | S | 0.35 | 14 | 0.00 / 0.00 / 0.35 | 0.15 | Test design, execution and reporting; baseline 0.5 − 30% AI Agent share |
| WBS-4.1 | M | 0.75 | 30 | 0.30 / 0.15 / 0.30 | 0.25 | Endpoint group with validation and tests; baseline 1 − 25% AI Agent share |
| WBS-4.2 | S | 0.38 | 15 | 0.15 / 0.08 / 0.15 | 0.12 | Endpoint group with validation and tests; baseline 0.5 − 25% AI Agent share |
| WBS-4.3 | M | 0.70 | 28 | 0.28 / 0.14 / 0.28 | 0.30 | Screens built from shadcn/ui or React Native components; first web screens, routing and auth state; baseline 1 − 30% AI Agent share |
| WBS-4.4 | M | 0.70 | 28 | 0.28 / 0.14 / 0.28 | 0.30 | Screens built from shadcn/ui or React Native components; first mobile screens, navigation and token storage; baseline 1 − 30% AI Agent share |
| WBS-5.1 | S | 0.38 | 15 | 0.15 / 0.08 / 0.15 | 0.12 | Endpoint group with validation and tests; baseline 0.5 − 25% AI Agent share |
| WBS-5.2 | T | 0.17 | 7 | 0.07 / 0.03 / 0.07 | 0.07 | Screens built from shadcn/ui or React Native components; baseline 0.25 − 30% AI Agent share |
| WBS-6.1 | M | 0.75 | 30 | 0.30 / 0.15 / 0.30 | 0.25 | Endpoint group with validation and tests; baseline 1 − 25% AI Agent share |
| WBS-6.2 | M | 0.70 | 28 | 0.28 / 0.14 / 0.28 | 0.30 | Screens built from shadcn/ui or React Native components; baseline 1 − 30% AI Agent share |
| WBS-6.3 | S | 0.35 | 14 | 0.14 / 0.07 / 0.14 | 0.15 | Screens built from shadcn/ui or React Native components; baseline 0.5 − 30% AI Agent share |
| WBS-7.1 | S | 0.38 | 15 | 0.15 / 0.08 / 0.15 | 0.12 | Endpoint group with validation and tests; baseline 0.5 − 25% AI Agent share |
| WBS-7.2 | S | 0.35 | 14 | 0.14 / 0.07 / 0.14 | 0.15 | Screens built from shadcn/ui or React Native components; baseline 0.5 − 30% AI Agent share |
| WBS-8.1 | S | 0.38 | 15 | 0.15 / 0.08 / 0.15 | 0.12 | Endpoint group with validation and tests; baseline 0.5 − 25% AI Agent share |
| WBS-8.2 | M | 0.70 | 28 | 0.28 / 0.14 / 0.28 | 0.30 | Screens built from shadcn/ui or React Native components; map integration; baseline 1 − 30% AI Agent share |
| WBS-8.3 | M | 0.70 | 28 | 0.28 / 0.14 / 0.28 | 0.30 | Screens built from shadcn/ui or React Native components; map and location permissions; baseline 1 − 30% AI Agent share |
| WBS-9.1 | M | 0.75 | 30 | 0.30 / 0.15 / 0.30 | 0.25 | Endpoint group with validation and tests; rule-heavy (waitlist promotion, capacity); baseline 1 − 25% AI Agent share |
| WBS-9.2 | M | 0.75 | 30 | 0.30 / 0.15 / 0.30 | 0.25 | Endpoint group with validation and tests; includes Expo push credentials; baseline 1 − 25% AI Agent share |
| WBS-9.3 | M | 0.70 | 28 | 0.28 / 0.14 / 0.28 | 0.30 | Screens built from shadcn/ui or React Native components; baseline 1 − 30% AI Agent share |
| WBS-10.1 | S | 0.38 | 15 | 0.15 / 0.08 / 0.15 | 0.12 | Endpoint group with validation and tests; baseline 0.5 − 25% AI Agent share |
| WBS-10.2 | T | 0.17 | 7 | 0.07 / 0.03 / 0.07 | 0.07 | Screens built from shadcn/ui or React Native components; baseline 0.25 − 30% AI Agent share |
| WBS-11.1 | M | 0.75 | 30 | 0.30 / 0.15 / 0.30 | 0.25 | Endpoint group with validation and tests; rule-heavy (blind window, penalties); baseline 1 − 25% AI Agent share |
| WBS-11.2 | T | 0.17 | 7 | 0.07 / 0.03 / 0.07 | 0.07 | Screens built from shadcn/ui or React Native components; baseline 0.25 − 30% AI Agent share |
| WBS-12.1 | S | 0.40 | 16 | 0.16 / 0.08 / 0.16 | 0.10 | External model integration with prompt or embedding design; baseline 0.5 − 20% AI Agent share |
| WBS-13.1 | S | 0.40 | 16 | 0.16 / 0.08 / 0.16 | 0.10 | External model integration with prompt or embedding design; baseline 0.5 − 20% AI Agent share |
| WBS-13.2 | T | 0.17 | 7 | 0.07 / 0.03 / 0.07 | 0.07 | Screens built from shadcn/ui or React Native components; baseline 0.25 − 30% AI Agent share |
| WBS-14.1 | S | 0.40 | 16 | 0.16 / 0.08 / 0.16 | 0.10 | External model integration with prompt or embedding design; baseline 0.5 − 20% AI Agent share |
| WBS-15.1 | S | 0.38 | 15 | 0.15 / 0.08 / 0.15 | 0.12 | Endpoint group with validation and tests; baseline 0.5 − 25% AI Agent share |
| WBS-15.2 | S | 0.35 | 14 | 0.14 / 0.07 / 0.14 | 0.15 | Screens built from shadcn/ui or React Native components; baseline 0.5 − 30% AI Agent share |
| **Total** | — | **22.93** | **917** | **8.68 / 3.77 / 7.53** (+ 2.95 management) | **8.07** | — |

**Estimation method:**  
1. **Baseline.** Each WBS size is converted into the effort a student developer would need without AI assistance: T = 0.25, S = 0.5, M = 1, L = 2 and XL = 3 man-weeks (one man-week = one person working full time for one week, about 40 hours; the hours column is the human effort × 40). The values were calibrated against the team's earlier course and internship projects (e.g. an authenticated CRUD REST API took roughly one man-week).
2. **AI Agent share.** The AI Agent is counted as a team member. For every activity, part of the baseline is assigned to the AI Agent according to the type of work, and only the remaining part is estimated as human effort:

| Type of work | AI Agent share | What the AI Agent does |
|---|---|---|
| Web and mobile UI | 30% | Generates components and screens from wireframes and the spec, drafts client tests |
| Backend APIs and business logic | 25% | Generates endpoints, schemas and API tests; business rules are designed by humans |
| AI feature integration | 20% | Helps with prompts and code; model choice and evaluation need human judgement |
| Infrastructure and DevOps | 20% | Writes Dockerfiles, CI workflows and deployment configuration |
| API contract and mock server | 25% | Drafts the OpenAPI file and mock data from the user stories |
| Analysis and design reports | 30% | Drafts report sections and diagram code (Mermaid/PlantUML) |
| Testing and test reporting | 30% | Drafts test cases from acceptance criteria and test data |
| User documentation and demo | 30% | Drafts user guide, README and slides |
| Project management | 10% | Summarises meetings, updates the board and logs; cannot attend meetings |

3. **Human effort by phase.** When the AI Agent writes most of the code, the human work moves to specifying, reviewing and testing it. The human effort of each activity is therefore split into phases as follows:

| Type of work | Analysis & design | Coding (incl. reviewing and integrating AI-generated code) | Testing |
|---|---|---|---|
| Feature activities (backend, UI, AI) | 40% | 20% | 40% |
| Infrastructure | 20% | 60% | 20% |
| Analysis and design reports, API contract | 100% | 0% | 0% |
| Testing activities | 0% | 0% | 100% |
| Integration testing & bug fixing (WBS-3.3) | 0% | 30% | 70% |

In a feature activity, *analysis & design* is refining the user story and acceptance criteria, designing data, rules and screens, and writing the specification the AI Agent works from; *coding* is reviewing, correcting and integrating the generated code; *testing* is writing the tests first, running them and fixing what they reveal. Project management and delivery activities are counted separately.

**Resulting effort distribution (human effort, excluding management):**

| Phase | Man-weeks | Share | Course guideline (Week 3, slides 20–21) |
|---|---|---|---|
| Analysis & design | 8.68 | 43% | 40–50% |
| Coding | 3.77 | 19% | 15–20% |
| Testing | 7.53 | 38% | 30–40% |
| *Project management & delivery (separate)* | *2.95* | — | — |

**Capacity check:** the total human effort of **22.93 man-weeks (about 917 hours)** compares with an available capacity of 5 members × (8 weeks × 0.6 FTE + 1 week × 1.0 FTE) = **29 man-weeks**, leaving **6.07 man-weeks (21%)** unallocated as a buffer: 2.05 man-weeks in week 9 (stabilisation buffer before the code freeze, Section 5.2), 0.65 in week 8 next to integration testing, 1.65 in the already completed week 1, and the rest spread over weeks 2–7.

**Calibration of the AI assumptions:** the AI Agent shares above are estimates. In Sprint 1 (weeks 1–2) hours and AI-agent token usage were not yet logged systematically, so no reliable actual figures exist for it. From Sprint 2 (starting 2026-11-09), every member logs hours per WBS activity and the token usage of AI-agent sessions (e.g. with `ccusage`) in `docs/effort-log.md` (WBS-2.5), and the token figures are reported at every sprint review. The first comparison of planned and actual hours takes place at the Sprint 2 review (2026-11-20) and is repeated at every later review; if the AI Agent saves less (or more) than planned, the shares, estimates and schedule in this plan are updated and a new plan version is published. The plan is a living document.

**Effort versus duration:** If an activity requires **2 man-weeks** and **2 fully allocated team members** can work in parallel, its estimated duration is **1 week** (assuming no other constraints). Scheduling must account for actual availability and dependencies. Also, take the AI agent(s) into the account.

---

## 4. Resources

### 4.1 Team Structure and Member Roles

| Member | Student ID | Role(s) | Main responsibilities |
|---|---|---|---|
| Elif Işıl Özhan | 150230035 | Backend Developer / Project Manager & Scrum Master | Authentication, listing, rating and admin logic; architecture and API design; facilitating Scrum ceremonies, progress tracking, re-estimation and plan updates, risk monitoring. |
| Aleyna Polat | 150220058 | Backend Developer / DevOps & GitHub Workflow Manager | Email verification, participation, notification and message board APIs; repository rules, CI pipeline and cloud deployment. |
| Elif Züleyha Taçyıldız | 150220074 | Web Frontend Developer / Communication, Meeting & Documentation Coordinator | React web client; mock server for the web; meeting scheduling and minutes, hours and token log, report editing. |
| Hakan Taha Işık | 150220047 | Mobile Developer / Test Manager | React Native/Expo app and push notifications; test strategy, test-first test cases, CI test jobs, end-to-end testing and the Software Test Report. |
| Rojhat Baran | 150220048 | AI/ML Engineer / Product Owner | Recommendation, natural-language listing and moderation services and their evaluation; product backlog, user stories, acceptance criteria, customer meetings and sprint review acceptance. |
| AI Agent | — | AI Teammate & Development Assistant | Supports all members: generates code, tests and documentation drafts from specifications, helps with debugging and reviews, summarises meetings. All output is reviewed by the responsible member before merging or submission; its token usage is logged. |

### 4.2 Member-to-Activity Assignment

Allocation is the share of a member's full-time week spent on the activity while it runs (effort share ÷ duration). Allocations and weekly loads are shown with three decimals so that the sum of a member's allocations in a week equals the load in the table below, and allocation × duration summed over the members equals the estimate in Section 3. The AI Agent takes part in every activity; its rows show the work it produces in man-weeks equivalent instead of FTE, because it has no capacity limit.

| WBS activity ID | Assigned member | Responsibility | Allocation to activity (FTE) |
|---|---|---|---|
| WBS-1.1 | Aleyna Polat | Monorepo, Docker Compose, branch rules | 0.240 |
| WBS-1.1 | Elif Işıl Özhan | FastAPI skeleton and conventions | 0.160 |
| WBS-1.1 | AI Agent | Writes configuration files and workflows | assist (0.10 man-weeks eq.) |
| WBS-1.2 | Elif Züleyha Taçyıldız | Web needs, mock server and MSW setup | 0.169 |
| WBS-1.2 | Elif Işıl Özhan | Endpoint design in OpenAPI | 0.112 |
| WBS-1.2 | Hakan Taha Işık | Mobile needs and mock fixtures | 0.094 |
| WBS-1.2 | AI Agent | Drafts the OpenAPI file and mock data | assist (0.12 man-weeks eq.) |
| WBS-1.3 | Hakan Taha Işık | Test jobs and coverage report in CI | 0.240 |
| WBS-1.3 | Aleyna Polat | GitHub Actions workflows | 0.160 |
| WBS-1.3 | AI Agent | Writes configuration files and workflows | assist (0.10 man-weeks eq.) |
| WBS-1.4 | Aleyna Polat | Render, Neon and Vercel setup | 0.120 |
| WBS-1.4 | Elif Işıl Özhan | Backend configuration and migrations | 0.060 |
| WBS-1.4 | Hakan Taha Işık | EAS Android build | 0.020 |
| WBS-1.4 | AI Agent | Writes configuration files and workflows | assist (0.10 man-weeks eq.) |
| WBS-2.1 | Rojhat Baran | User stories and acceptance criteria (PO) | 0.280 |
| WBS-2.1 | Elif Züleyha Taçyıldız | Non-functional requirements, report editing | 0.210 |
| WBS-2.1 | Hakan Taha Işık | Testable acceptance criteria | 0.210 |
| WBS-2.1 | AI Agent | Drafts report text and diagram code | assist (0.30 man-weeks eq.) |
| WBS-2.2 | Rojhat Baran | Use cases and domain model (PO) | 0.257 |
| WBS-2.2 | Aleyna Polat | Sequence diagrams for backend flows | 0.070 |
| WBS-2.2 | Elif Züleyha Taçyıldız | Activity diagrams, report editing | 0.070 |
| WBS-2.2 | Hakan Taha Işık | Analysis review for testability | 0.070 |
| WBS-2.2 | AI Agent | Drafts report text and diagram code | assist (0.60 man-weeks eq.) |
| WBS-2.3 | Elif Işıl Özhan | Architecture and API design | 0.122 |
| WBS-2.3 | Rojhat Baran | AI component design | 0.105 |
| WBS-2.3 | Aleyna Polat | Database schema and deployment view | 0.070 |
| WBS-2.3 | Elif Züleyha Taçyıldız | Diagrams and report editing | 0.052 |
| WBS-2.3 | AI Agent | Drafts report text and diagram code | assist (0.30 man-weeks eq.) |
| WBS-2.4 | Elif Işıl Özhan | Scrum Master: facilitates ceremonies | 0.050 |
| WBS-2.4 | Elif Züleyha Taçyıldız | Meeting scheduling and minutes | 0.040 |
| WBS-2.4 | Rojhat Baran | Product Owner: customer meetings, sprint goals | 0.040 |
| WBS-2.4 | Aleyna Polat | Participation | 0.035 |
| WBS-2.4 | Hakan Taha Işık | Participation | 0.035 |
| WBS-2.4 | AI Agent | Meeting summaries, board and log updates | assist (0.20 man-weeks eq.) |
| WBS-2.5 | Elif Işıl Özhan | Board, re-estimation, plan updates | 0.025 |
| WBS-2.5 | Rojhat Baran | Backlog refinement and prioritisation | 0.015 |
| WBS-2.5 | Elif Züleyha Taçyıldız | Weekly hours and token log | 0.010 |
| WBS-2.5 | AI Agent | Meeting summaries, board and log updates | assist (0.05 man-weeks eq.) |
| WBS-2.6 | Elif Züleyha Taçyıldız | User guide, README, slides | 0.245 |
| WBS-2.6 | Elif Işıl Özhan | Demo script and coordination | 0.175 |
| WBS-2.6 | Rojhat Baran | Demo scenario and acceptance (PO) | 0.175 |
| WBS-2.6 | Hakan Taha Işık | Release build and demo devices | 0.105 |
| WBS-2.6 | AI Agent | Drafts user guide, README and slides | assist (0.30 man-weeks eq.) |
| WBS-3.1 | Hakan Taha Işık | Test plan and test-first cases | 0.087 |
| WBS-3.1 | Elif Züleyha Taçyıldız | Web test cases | 0.044 |
| WBS-3.1 | Rojhat Baran | Acceptance test cases (PO) | 0.044 |
| WBS-3.1 | AI Agent | Drafts test cases and test data | assist (0.15 man-weeks eq.) |
| WBS-3.2 | Rojhat Baran | Evaluation set and measurements | 0.350 |
| WBS-3.2 | AI Agent | Drafts test cases and test data | assist (0.15 man-weeks eq.) |
| WBS-3.3 | Aleyna Polat | Deployment fixes | 0.420 |
| WBS-3.3 | Hakan Taha Işık | Leads E2E scenarios and bug triage | 0.350 |
| WBS-3.3 | Elif Işıl Özhan | Backend fixes | 0.280 |
| WBS-3.3 | Elif Züleyha Taçyıldız | Web fixes | 0.280 |
| WBS-3.3 | Rojhat Baran | AI fixes and PO acceptance | 0.070 |
| WBS-3.3 | AI Agent | Drafts test cases and test data | assist (0.60 man-weeks eq.) |
| WBS-3.4 | Hakan Taha Işık | Test results, coverage, defects | 0.175 |
| WBS-3.4 | Elif Züleyha Taçyıldız | Software Test Report | 0.105 |
| WBS-3.4 | Rojhat Baran | AI evaluation and acceptance results | 0.070 |
| WBS-3.4 | AI Agent | Drafts test cases and test data | assist (0.15 man-weeks eq.) |
| WBS-4.1 | Elif Işıl Özhan | Business rules, endpoints and API tests | 0.375 |
| WBS-4.1 | Aleyna Polat | Business rules, endpoints and API tests | 0.300 |
| WBS-4.1 | Rojhat Baran | Acceptance check and tests (PO) | 0.075 |
| WBS-4.1 | AI Agent | Generates endpoints, schemas and API tests from the spec | assist (0.25 man-weeks eq.) |
| WBS-4.2 | Aleyna Polat | Business rules, endpoints and API tests | 0.188 |
| WBS-4.2 | Rojhat Baran | Business rules, endpoints and API tests | 0.188 |
| WBS-4.2 | AI Agent | Generates endpoints, schemas and API tests from the spec | assist (0.12 man-weeks eq.) |
| WBS-4.3 | Elif Züleyha Taçyıldız | Web screens | 0.350 |
| WBS-4.3 | AI Agent | Generates screens and components from the spec, drafts client tests | assist (0.30 man-weeks eq.) |
| WBS-4.4 | Hakan Taha Işık | Mobile screens | 0.350 |
| WBS-4.4 | AI Agent | Generates screens and components from the spec, drafts client tests | assist (0.30 man-weeks eq.) |
| WBS-5.1 | Aleyna Polat | Business rules, endpoints and API tests | 0.375 |
| WBS-5.1 | AI Agent | Generates endpoints, schemas and API tests from the spec | assist (0.12 man-weeks eq.) |
| WBS-5.2 | Elif Züleyha Taçyıldız | Web screens | 0.087 |
| WBS-5.2 | Hakan Taha Işık | Mobile screens | 0.087 |
| WBS-5.2 | AI Agent | Generates screens and components from the spec, drafts client tests | assist (0.07 man-weeks eq.) |
| WBS-6.1 | Elif Işıl Özhan | Business rules, endpoints and API tests | 0.450 |
| WBS-6.1 | Aleyna Polat | Business rules, endpoints and API tests | 0.300 |
| WBS-6.1 | AI Agent | Generates endpoints, schemas and API tests from the spec | assist (0.25 man-weeks eq.) |
| WBS-6.2 | Elif Züleyha Taçyıldız | Web screens | 0.350 |
| WBS-6.2 | Aleyna Polat | Web screens (support) | 0.210 |
| WBS-6.2 | Elif Işıl Özhan | Web screens (support) | 0.140 |
| WBS-6.2 | AI Agent | Generates screens and components from the spec, drafts client tests | assist (0.30 man-weeks eq.) |
| WBS-6.3 | Hakan Taha Işık | Mobile screens | 0.350 |
| WBS-6.3 | AI Agent | Generates screens and components from the spec, drafts client tests | assist (0.15 man-weeks eq.) |
| WBS-7.1 | Elif Işıl Özhan | Business rules, endpoints and API tests | 0.188 |
| WBS-7.1 | Rojhat Baran | Business rules, endpoints and API tests | 0.150 |
| WBS-7.1 | Aleyna Polat | Business rules, endpoints and API tests | 0.038 |
| WBS-7.1 | AI Agent | Generates endpoints, schemas and API tests from the spec | assist (0.12 man-weeks eq.) |
| WBS-7.2 | Elif Züleyha Taçyıldız | Web screens | 0.158 |
| WBS-7.2 | Elif Işıl Özhan | Web screens (support) | 0.017 |
| WBS-7.2 | AI Agent | Generates screens and components from the spec, drafts client tests | assist (0.15 man-weeks eq.) |
| WBS-8.1 | Elif Işıl Özhan | Business rules, endpoints and API tests | 0.375 |
| WBS-8.1 | AI Agent | Generates endpoints, schemas and API tests from the spec | assist (0.12 man-weeks eq.) |
| WBS-8.2 | Elif Züleyha Taçyıldız | Web screens | 0.245 |
| WBS-8.2 | Elif Işıl Özhan | Web screens (support) | 0.105 |
| WBS-8.2 | AI Agent | Generates screens and components from the spec, drafts client tests | assist (0.30 man-weeks eq.) |
| WBS-8.3 | Hakan Taha Işık | Mobile screens | 0.350 |
| WBS-8.3 | AI Agent | Generates screens and components from the spec, drafts client tests | assist (0.30 man-weeks eq.) |
| WBS-9.1 | Elif Işıl Özhan | Business rules, endpoints and API tests | 0.375 |
| WBS-9.1 | Aleyna Polat | Business rules, endpoints and API tests | 0.300 |
| WBS-9.1 | Rojhat Baran | Acceptance check and tests (PO) | 0.075 |
| WBS-9.1 | AI Agent | Generates endpoints, schemas and API tests from the spec | assist (0.25 man-weeks eq.) |
| WBS-9.2 | Hakan Taha Işık | Expo push integration | 0.375 |
| WBS-9.2 | Aleyna Polat | Notification records and rules | 0.300 |
| WBS-9.2 | Rojhat Baran | Acceptance check (PO) | 0.075 |
| WBS-9.2 | AI Agent | Generates endpoints, schemas and API tests from the spec | assist (0.25 man-weeks eq.) |
| WBS-9.3 | Elif Züleyha Taçyıldız | Web screens | 0.175 |
| WBS-9.3 | Hakan Taha Işık | Mobile screens | 0.175 |
| WBS-9.3 | AI Agent | Generates screens and components from the spec, drafts client tests | assist (0.30 man-weeks eq.) |
| WBS-10.1 | Aleyna Polat | Business rules, endpoints and API tests | 0.262 |
| WBS-10.1 | Elif Işıl Özhan | Business rules, endpoints and API tests | 0.075 |
| WBS-10.1 | Rojhat Baran | Acceptance check and tests (PO) | 0.038 |
| WBS-10.1 | AI Agent | Generates endpoints, schemas and API tests from the spec | assist (0.12 man-weeks eq.) |
| WBS-10.2 | Elif Işıl Özhan | Web screens (support) | 0.158 |
| WBS-10.2 | Hakan Taha Işık | Mobile screens | 0.017 |
| WBS-10.2 | AI Agent | Generates screens and components from the spec, drafts client tests | assist (0.07 man-weeks eq.) |
| WBS-11.1 | Elif Işıl Özhan | Business rules, endpoints and API tests | 0.450 |
| WBS-11.1 | Aleyna Polat | Business rules, endpoints and API tests | 0.150 |
| WBS-11.1 | Rojhat Baran | Business rules, endpoints and API tests | 0.150 |
| WBS-11.1 | AI Agent | Generates endpoints, schemas and API tests from the spec | assist (0.25 man-weeks eq.) |
| WBS-11.2 | Aleyna Polat | Web screens (support) | 0.105 |
| WBS-11.2 | Elif Züleyha Taçyıldız | Web screens | 0.070 |
| WBS-11.2 | AI Agent | Generates screens and components from the spec, drafts client tests | assist (0.07 man-weeks eq.) |
| WBS-12.1 | Rojhat Baran | Model integration, prompts/embeddings, tests | 0.200 |
| WBS-12.1 | AI Agent | Helps with prompt, embedding and integration code | assist (0.10 man-weeks eq.) |
| WBS-13.1 | Rojhat Baran | Model integration, prompts/embeddings, tests | 0.400 |
| WBS-13.1 | AI Agent | Helps with prompt, embedding and integration code | assist (0.10 man-weeks eq.) |
| WBS-13.2 | Elif Züleyha Taçyıldız | Web screens | 0.087 |
| WBS-13.2 | Rojhat Baran | AI feature in the UI | 0.052 |
| WBS-13.2 | Hakan Taha Işık | Mobile screens | 0.035 |
| WBS-13.2 | AI Agent | Generates screens and components from the spec, drafts client tests | assist (0.07 man-weeks eq.) |
| WBS-14.1 | Rojhat Baran | Model integration, prompts/embeddings, tests | 0.400 |
| WBS-14.1 | AI Agent | Helps with prompt, embedding and integration code | assist (0.10 man-weeks eq.) |
| WBS-15.1 | Aleyna Polat | Business rules, endpoints and API tests | 0.375 |
| WBS-15.1 | AI Agent | Generates endpoints, schemas and API tests from the spec | assist (0.12 man-weeks eq.) |
| WBS-15.2 | Elif Züleyha Taçyıldız | Web screens | 0.280 |
| WBS-15.2 | Elif Işıl Özhan | Web screens (support) | 0.070 |
| WBS-15.2 | AI Agent | Generates screens and components from the spec, drafts client tests | assist (0.15 man-weeks eq.) |

**Availability or allocation constraints:**  
- All human members are full-time students with other courses. The plan assumes 0.6 FTE (about 24 hours per week) per member, and 1.0 FTE (about 40 hours) in week 4 (16–20 November), when there are no classes; the listing forms, the email verification service, the content moderation service and part of the club pages were placed in that week.
- Planned load per member and week (FTE, summed over parallel activities). **No member is planned above the available capacity in any week.**

| Member | W1 (26.10) | W2 (02.11) | W3 (09.11) | W4 (16.11) — no classes | W5 (23.11) | W6 (30.11) | W7 (07.12) | W8 (14.12) | W9 (21.12) | Total (man-weeks) |
|---|---|---|---|---|---|---|---|---|---|---|
| *Available capacity* | *0.600* | *0.600* | *0.600* | *1.000* | *0.600* | *0.600* | *0.600* | *0.600* | *0.600* | *5.8* |
| Elif Işıl Özhan | 0.235 | 0.562 | 0.525 | 0.982 | 0.568 | 0.595 | 0.595 | 0.355 | 0.250 | 4.67 |
| Aleyna Polat | 0.275 | 0.565 | 0.593 | 0.990 | 0.562 | 0.592 | 0.560 | 0.455 | 0.035 | 4.63 |
| Elif Züleyha Taçyıldız | 0.260 | 0.333 | 0.514 | 0.977 | 0.593 | 0.592 | 0.593 | 0.435 | 0.295 | 4.59 |
| Hakan Taha Işık | 0.245 | 0.526 | 0.542 | 0.805 | 0.518 | 0.597 | 0.595 | 0.560 | 0.140 | 4.53 |
| Rojhat Baran | 0.335 | 0.430 | 0.543 | 0.987 | 0.585 | 0.598 | 0.258 | 0.545 | 0.230 | 4.51 |
| **Team** | **1.350** | **2.417** | **2.717** | **4.742** | **2.825** | **2.975** | **2.600** | **2.350** | **0.950** | **22.93** |

- Workload is spread evenly: every member has between 4.51 and 4.67 man-weeks in total. Backend work that was concentrated on one person in version 1.0 is now shared between Elif Işıl Özhan, Aleyna Polat and Rojhat Baran, and the mobile developer takes the push-notification part of WBS-9.2.
- Weeks 5–7 are planned close to capacity; they are protected by the stabilisation buffer in week 9, by activities that still have float (Section 5.2) and by the backup owners listed below.
- Midterm exams: each member's exam dates are collected in sprint planning; activities that fall on exam weeks are shifted within their float or handed to the backup owner.

**Backup owners for activities without float.** If a key person has a bad week, the backup takes over with the AI Agent's help. The last column shows where the backup's time comes from: spare capacity, postponing the backup's own activities that still have float, or — for week 7, where every member is planned close to capacity — finishing the remainder early in week 8, which still has unplanned team capacity next to integration testing.

| Activity (week) | Primary owner(s) | Backup | How the backup takes over |
|---|---|---|---|
| WBS-2.6 User documentation, demo & presentation preparation (W9) | Elif Züleyha Taçyıldız, Elif Işıl Özhan, Rojhat Baran, Hakan Taha Işık | Aleyna Polat | W9: spare capacity 0.56 FTE |
| WBS-3.2 AI evaluation (W8) | Rojhat Baran | Elif Işıl Özhan | W8: spare capacity 0.24 FTE |
| WBS-3.4 Software Test Report (W8) | Hakan Taha Işık, Elif Züleyha Taçyıldız, Rojhat Baran | Aleyna Polat | W8: spare capacity 0.15 FTE |
| WBS-4.3 Web auth & profile screens (W3–W4) | Elif Züleyha Taçyıldız | Elif Işıl Özhan | W3: postpones own activities with float (WBS-6.1; 0.45 FTE); W4: postpones own activities with float (WBS-6.2, WBS-7.2, WBS-8.1, WBS-9.1; 0.91 FTE) |
| WBS-4.4 Mobile auth & profile screens (W3–W4) | Hakan Taha Işık | Aleyna Polat | W3: postpones own activities with float (WBS-4.2, WBS-6.1; 0.49 FTE); W4: postpones own activities with float (WBS-5.1, WBS-6.2, WBS-9.1; 0.89 FTE) |
| WBS-8.3 Mobile discovery with map & location (W6–W7) | Hakan Taha Işık | Elif Züleyha Taçyıldız | W6: postpones own activities with float (WBS-8.2, WBS-11.2; 0.31 FTE); W7: finishes the remainder in week 8 (unplanned team capacity ≈ 0.65 man-weeks) |
| WBS-9.3 Participation & notification UI (W6–W7) | Hakan Taha Işık, Elif Züleyha Taçyıldız | Elif Işıl Özhan | W6: postpones own activities with float (WBS-1.4, WBS-8.2, WBS-10.1, WBS-10.2; 0.40 FTE); W7: finishes the remainder in week 8 (unplanned team capacity ≈ 0.65 man-weeks) |
| WBS-11.1 Ratings & trust score logic (W7) | Elif Işıl Özhan, Aleyna Polat, Rojhat Baran | Hakan Taha Işık | W7: finishes the remainder in week 8 (unplanned team capacity ≈ 0.65 man-weeks) |
| WBS-12.1 Recommendation engine (W4–W5) | Rojhat Baran | Elif Işıl Özhan | W4: postpones own activities with float (WBS-6.2, WBS-7.2, WBS-8.1, WBS-9.1; 0.91 FTE); W5: postpones own activities with float (WBS-1.4, WBS-7.1, WBS-7.2, WBS-8.2; 0.37 FTE) |
| WBS-13.1 Natural-language listing extraction (W6) | Rojhat Baran | Elif Işıl Özhan | W6: postpones own activities with float (WBS-1.4, WBS-8.2, WBS-10.1, WBS-10.2; 0.40 FTE) |
| WBS-13.2 Natural-language input UI (W7) | Elif Züleyha Taçyıldız, Rojhat Baran, Hakan Taha Işık | Elif Işıl Özhan | W7: finishes the remainder in week 8 (unplanned team capacity ≈ 0.65 man-weeks) |
| WBS-15.1 Admin & moderation API (W7) | Aleyna Polat | Rojhat Baran | W7: spare capacity 0.34 FTE |
| WBS-15.2 Admin panel (web) (W7) | Elif Züleyha Taçyıldız, Elif Işıl Özhan | Rojhat Baran | W7: spare capacity 0.34 FTE |

WBS-3.3 is shared by the whole team; if it slips, the stabilisation buffer in week 9 absorbs it.

---

## 5. Schedule

### 5.1 PERT Chart — Activity Sequence

Durations are in weeks (w). Red nodes are on the critical path; orange nodes have no float left in the planned (resource-levelled) schedule; dashed grey nodes are level-of-effort project-management activities that run through all nine weeks.

```mermaid
flowchart LR
    START((Start))
    A1_1["WBS-1.1<br/>Repository & project skeletons<br/>1w"]
    A1_2["WBS-1.2<br/>API contract (OpenAPI) & mock server<br/>1w"]
    A1_3["WBS-1.3<br/>CI pipeline<br/>1w"]
    A1_4["WBS-1.4<br/>Cloud deployment<br/>2w"]
    A2_1["WBS-2.1<br/>Requirement Specification Report<br/>1w"]
    A2_2["WBS-2.2<br/>Requirement Analysis Report<br/>3w"]
    A2_3["WBS-2.3<br/>Software Design Report<br/>2w"]
    A2_4["WBS-2.4<br/>Sprint ceremonies & customer meetings<br/>9w"]
    A2_5["WBS-2.5<br/>Progress tracking, backlog & effort/token reporting<br/>9w"]
    A2_6["WBS-2.6<br/>User documentation, demo & presentation preparation<br/>1w"]
    A3_1["WBS-3.1<br/>Test strategy & test-first test cases<br/>2w"]
    A3_2["WBS-3.2<br/>AI evaluation<br/>1w"]
    A3_3["WBS-3.3<br/>Integration, end-to-end testing & bug fixing<br/>1w"]
    A3_4["WBS-3.4<br/>Software Test Report<br/>1w"]
    A4_1["WBS-4.1<br/>Auth & user data model API<br/>1w"]
    A4_2["WBS-4.2<br/>Profile & interests API<br/>1w"]
    A4_3["WBS-4.3<br/>Web auth & profile screens<br/>2w"]
    A4_4["WBS-4.4<br/>Mobile auth & profile screens<br/>2w"]
    A5_1["WBS-5.1<br/>School email verification service<br/>1w"]
    A5_2["WBS-5.2<br/>Verification UI (web & mobile)<br/>1w"]
    A6_1["WBS-6.1<br/>Listing CRUD API<br/>1w"]
    A6_2["WBS-6.2<br/>Web listing form with map picker<br/>1w"]
    A6_3["WBS-6.3<br/>Mobile listing form<br/>1w"]
    A7_1["WBS-7.1<br/>Club & organization API<br/>1w"]
    A7_2["WBS-7.2<br/>Club pages & management UI (web)<br/>2w"]
    A8_1["WBS-8.1<br/>Search, filter & distance API<br/>1w"]
    A8_2["WBS-8.2<br/>Web discovery page with map<br/>2w"]
    A8_3["WBS-8.3<br/>Mobile discovery with map & location<br/>2w"]
    A9_1["WBS-9.1<br/>Participation & waitlist logic<br/>1w"]
    A9_2["WBS-9.2<br/>Notification service (in-app & push)<br/>1w"]
    A9_3["WBS-9.3<br/>Participation & notification UI<br/>2w"]
    A10_1["WBS-10.1<br/>Message board API<br/>1w"]
    A10_2["WBS-10.2<br/>Message board UI<br/>1w"]
    A11_1["WBS-11.1<br/>Ratings & trust score logic<br/>1w"]
    A11_2["WBS-11.2<br/>Rating UI (web & mobile)<br/>1w"]
    A12_1["WBS-12.1<br/>Recommendation engine<br/>2w"]
    A13_1["WBS-13.1<br/>Natural-language listing extraction<br/>1w"]
    A13_2["WBS-13.2<br/>Natural-language input UI<br/>1w"]
    A14_1["WBS-14.1<br/>Content moderation service<br/>1w"]
    A15_1["WBS-15.1<br/>Admin & moderation API<br/>1w"]
    A15_2["WBS-15.2<br/>Admin panel (web)<br/>1w"]
    FINISH((Finish))
    START --> A1_1
    A1_1 --> A1_2
    A2_1 --> A1_2
    A1_1 --> A1_3
    A1_3 --> A1_4
    A6_1 --> A1_4
    START --> A2_1
    A2_1 --> A2_2
    A2_2 --> A2_3
    A1_2 --> A2_3
    A2_3 --> FINISH
    START --> A2_4
    A2_4 --> FINISH
    START --> A2_5
    A2_5 --> FINISH
    A3_2 --> A2_6
    A3_3 --> A2_6
    A3_4 --> A2_6
    A2_6 --> FINISH
    A1_1 --> A3_1
    A2_1 --> A3_1
    A12_1 --> A3_2
    A13_1 --> A3_2
    A14_1 --> A3_2
    A1_4 --> A3_3
    A3_1 --> A3_3
    A5_1 --> A3_3
    A5_2 --> A3_3
    A7_1 --> A3_3
    A7_2 --> A3_3
    A8_1 --> A3_3
    A8_2 --> A3_3
    A8_3 --> A3_3
    A9_2 --> A3_3
    A9_3 --> A3_3
    A10_1 --> A3_3
    A10_2 --> A3_3
    A11_1 --> A3_3
    A11_2 --> A3_3
    A12_1 --> A3_3
    A13_2 --> A3_3
    A14_1 --> A3_3
    A15_1 --> A3_3
    A15_2 --> A3_3
    A4_2 --> A3_3
    A3_1 --> A3_4
    A1_1 --> A4_1
    A4_1 --> A4_2
    A1_2 --> A4_3
    A1_2 --> A4_4
    A4_1 --> A5_1
    A4_3 --> A5_2
    A4_4 --> A5_2
    A4_1 --> A6_1
    A1_2 --> A6_2
    A1_2 --> A6_3
    A6_1 --> A7_1
    A1_2 --> A7_2
    A6_1 --> A8_1
    A6_2 --> A8_2
    A6_3 --> A8_3
    A6_1 --> A9_1
    A9_1 --> A9_2
    A4_3 --> A9_3
    A4_4 --> A9_3
    A9_1 --> A10_1
    A1_2 --> A10_2
    A9_1 --> A11_1
    A1_2 --> A11_2
    A6_1 --> A12_1
    A4_2 --> A12_1
    A6_1 --> A13_1
    A6_2 --> A13_2
    A6_3 --> A13_2
    A6_1 --> A14_1
    A14_1 --> A15_1
    A1_2 --> A15_2
    classDef critical fill:#ffe1e1,stroke:#d33,stroke-width:3px;
    classDef nofloat fill:#fff1dc,stroke:#e8a33d,stroke-width:2px;
    classDef loe fill:#f2f2f2,stroke:#999,stroke-dasharray: 5 5;
    class A1_1,A1_2,A2_1,A2_6,A3_3,A4_3,A4_4,A9_3 critical;
    class A2_2,A2_3,A3_2,A3_4,A8_3,A11_1,A13_2,A15_1,A15_2 nofloat;
    class A2_4,A2_5 loe;
```

**PERT notes (activity durations and dependencies):**  
Week 1 sets up the repository (WBS-1.1) and the requirement specification (WBS-2.1). In week 2 the API contract and mock server (WBS-1.2) and the authentication API (WBS-4.1) are produced. From then on three streams run in parallel: backend APIs (from the authentication API), web and mobile clients (from the API contract, using mocks and dummy data) and the AI services (from the listing API). Each report activity depends on the previous one (WBS-2.1 → 2.2 → 2.3). All feature activities end by the feature freeze in week 7 and converge on integration and end-to-end testing against the deployed system (WBS-3.3) in week 8, where the clients are switched from the mock server to the real API. The Software Test Report (WBS-3.4) is written in the same week from the test results, and user documentation and demo preparation (WBS-2.6) follow in week 9. Durations follow from the effort estimates and the allocation in Section 4.2 (effort ÷ allocated FTE, rounded to whole weeks).

### 5.2 Critical Path and Total Project Duration

**Critical path (in activity order):**  
`WBS-1.1 → WBS-1.2 → WBS-4.3 → WBS-9.3 → WBS-3.3 → WBS-2.6`  

Equally critical in parallel: WBS-2.1, WBS-4.4 (WBS-2.1 is a predecessor of WBS-1.2 like WBS-1.1; WBS-4.4 runs in parallel with WBS-4.3 and has the same duration).

| Critical-path activity ID | Duration (weeks) | Reason it is critical |
|---|---|---|
| WBS-1.1 | 1 | Every development activity needs the repository and skeletons. |
| WBS-1.2 | 1 | All client activities are built against the API contract and mock server. |
| WBS-4.3 | 2 | Participation screens build on the web auth and profile screens. |
| WBS-9.3 | 2 | Longest client activity before integration testing. |
| WBS-3.3 | 1 | The codebase can only be frozen after all features are tested together. |
| WBS-2.6 | 1 | Final step before the demo and presentation. |

**Total project schedule:** **9 weeks**, from **2026-10-26** to **2026-12-25** (code freeze); demo on 2026-12-26 and presentation on 2026-12-28.

**Critical-path explanation:**  
Earliest start and finish times were calculated with a forward pass over the PERT network (level-of-effort activities WBS-2.4 and WBS-2.5 excluded), and latest times with a backward pass. The longest chain is **8 weeks** long and runs through the client stream: the clients can only start after the API contract, and the participation screens are the longest client work before integration testing. The planned schedule has 9 weeks, so the critical path has **1 week of total float**. This float is not used for planned work: it is the **stabilisation buffer in week 9** (21–25 December) before the code freeze. In that week only user documentation and demo preparation are planned (team load 0.95 FTE of 3.00), so about 2.0 man-weeks are free for bug fixes that slip out of week 8.

Inside the first eight weeks, some activities were placed later than their earliest start so that no member exceeds the weekly availability (resource levelling). Because of this levelling, the report deadlines and the feature freeze, the following activities have no float left in the planned schedule and are monitored like critical activities: WBS-2.2, WBS-2.3, WBS-3.2, WBS-3.4, WBS-8.3, WBS-11.1, WBS-13.2, WBS-15.1, WBS-15.2. Each of them has several owners or a named backup owner (Section 4.2), and every critical-path activity has either several owners or a named backup (WBS-4.3 and WBS-4.4), so no part of the critical path depends on a single person. Activities with float in the planned schedule (in weeks): WBS-1.1 (1), WBS-1.2 (1), WBS-1.3 (3), WBS-1.4 (1), WBS-3.1 (4), WBS-4.1 (2), WBS-4.2 (2), WBS-4.3 (1), WBS-4.4 (1), WBS-5.1 (3), WBS-5.2 (2), WBS-6.1 (2), WBS-6.2 (1), WBS-6.3 (1), WBS-7.1 (2), WBS-7.2 (2), WBS-8.1 (3), WBS-8.2 (1), WBS-9.1 (2), WBS-9.2 (2), WBS-10.1 (1), WBS-10.2 (1), WBS-11.2 (1), WBS-12.1 (2), WBS-13.1 (1), WBS-14.1 (2).

### 5.3 Gantt Chart — Project Timeline

```mermaid
gantt
    title GetIn — Project Plan v1.1 (2026-10-26 to 2026-12-25)
    dateFormat YYYY-MM-DD
    axisFormat %d %b

    section Setup, contract & deployment
    WBS-1.1 Repository & project skeletons :crit, a1_1, 2026-10-26, 5d
    WBS-1.2 API contract (OpenAPI) & mock server :crit, a1_2, 2026-11-02, 5d
    WBS-1.3 CI pipeline :a1_3, 2026-11-02, 5d
    WBS-1.4 Cloud deployment :a1_4, 2026-11-23, 12d

    section Project management
    WBS-2.4 Sprint ceremonies & customer meetings :a2_4, 2026-10-26, 61d
    WBS-2.5 Progress tracking, backlog & effort/token reporting :a2_5, 2026-10-26, 61d

    section Reports & documentation
    WBS-2.1 Requirement Specification Report :crit, a2_1, 2026-10-26, 5d
    WBS-2.2 Requirement Analysis Report :a2_2, 2026-11-02, 19d
    WBS-2.3 Software Design Report :a2_3, 2026-11-23, 12d
    WBS-2.6 User documentation, demo & presentation preparation :crit, a2_6, 2026-12-21, 5d

    section Backend
    WBS-4.1 Auth & user data model API :a4_1, 2026-11-02, 5d
    WBS-4.2 Profile & interests API :a4_2, 2026-11-09, 5d
    WBS-5.1 School email verification service :a5_1, 2026-11-16, 5d
    WBS-6.1 Listing CRUD API :a6_1, 2026-11-09, 5d
    WBS-7.1 Club & organization API :a7_1, 2026-11-23, 5d
    WBS-8.1 Search, filter & distance API :a8_1, 2026-11-16, 5d
    WBS-9.1 Participation & waitlist logic :a9_1, 2026-11-16, 5d
    WBS-9.2 Notification service (in-app & push) :a9_2, 2026-11-23, 5d
    WBS-10.1 Message board API :a10_1, 2026-11-30, 5d
    WBS-11.1 Ratings & trust score logic :a11_1, 2026-12-07, 5d
    WBS-15.1 Admin & moderation API :a15_1, 2026-12-07, 5d

    section Web client
    WBS-4.3 Web auth & profile screens :crit, a4_3, 2026-11-09, 12d
    WBS-6.2 Web listing form with map picker :a6_2, 2026-11-16, 5d
    WBS-7.2 Club pages & management UI (web) :a7_2, 2026-11-16, 12d
    WBS-8.2 Web discovery page with map :a8_2, 2026-11-23, 12d
    WBS-15.2 Admin panel (web) :a15_2, 2026-12-07, 5d

    section Mobile client
    WBS-4.4 Mobile auth & profile screens :crit, a4_4, 2026-11-09, 12d
    WBS-6.3 Mobile listing form :a6_3, 2026-11-16, 5d
    WBS-8.3 Mobile discovery with map & location :a8_3, 2026-11-30, 12d

    section Shared web & mobile UI
    WBS-5.2 Verification UI (web & mobile) :a5_2, 2026-11-23, 5d
    WBS-9.3 Participation & notification UI :crit, a9_3, 2026-11-30, 12d
    WBS-10.2 Message board UI :a10_2, 2026-11-30, 5d
    WBS-11.2 Rating UI (web & mobile) :a11_2, 2026-11-30, 5d
    WBS-13.2 Natural-language input UI :a13_2, 2026-12-07, 5d

    section AI
    WBS-12.1 Recommendation engine :a12_1, 2026-11-16, 12d
    WBS-14.1 Content moderation service :a14_1, 2026-11-16, 5d
    WBS-13.1 Natural-language listing extraction :a13_1, 2026-11-30, 5d

    section Testing
    WBS-3.1 Test strategy & test-first test cases :a3_1, 2026-11-02, 12d
    WBS-3.2 AI evaluation :a3_2, 2026-12-14, 5d
    WBS-3.3 Integration, end-to-end testing & bug fixing :crit, a3_3, 2026-12-14, 5d
    WBS-3.4 Software Test Report :a3_4, 2026-12-14, 5d

    section Buffer & milestones
    No classes (higher availability) :done, 2026-11-16, 5d
    Stabilisation buffer before code freeze :active, 2026-12-21, 5d
    Requirement Specification due :milestone, 2026-11-02, 0d
    Requirement Analysis due :milestone, 2026-11-23, 0d
    Software Design due :milestone, 2026-12-07, 0d
    Feature freeze :milestone, 2026-12-11, 0d
    Software Test Report due :milestone, 2026-12-21, 0d
    Code freeze :milestone, 2026-12-25, 0d
    Demo :milestone, 2026-12-26, 0d
    Presentation :milestone, 2026-12-28, 0d
```

**Schedule consistency check:**  
- Every WBS activity in Section 2 appears with the same ID and size in Sections 3, 4.2, 5.1 and 5.3, and every task in Section 1.3 has at least one WBS activity.
- All dependencies in the PERT chart are respected by the Gantt dates: no activity starts before all of its predecessors have finished.
- Every report activity ends before its deadline: WBS-2.1 ends 30 Oct (due 02 Nov); WBS-2.2 ends 20 Nov (due 23 Nov); WBS-2.3 ends 04 Dec (due 07 Dec); WBS-3.4 ends 18 Dec (due 21 Dec).
- All feature activities end by the feature freeze (11 Dec); integration testing and bug fixing end on 18 Dec, one week before the code freeze (25 Dec); demo material is ready on 25 Dec, before the demo (26 Dec).
- Total human effort (22.93 man-weeks) is below the available capacity (29 man-weeks), and the weekly load table in Section 4.2 shows that no member exceeds the capacity of any week. The AI Agent's share appears in Sections 3 and 4.2 and is not counted against team capacity.
- The critical path (8 weeks) plus the one-week stabilisation buffer equals the planned schedule of 9 weeks.

---

## 6. Risks

### 6.1 Risk Impact / Probability Chart

| Risk ID | Risk description | Probability (1–5) | Impact (1–5) | Risk score (P × I) | Affected WBS activity ID(s) |
|---|---|---|---|---|---|
| R-01 | Merge conflicts and a broken main branch due to parallel work by five members | 2 | 2 | 4 | WBS-1.1, WBS-1.3 |
| R-02 | OpenStreetMap/Nominatim usage limits block geocoding or map tiles | 2 | 2 | 4 | WBS-6.2, WBS-6.3, WBS-8.2, WBS-8.3 |
| R-03 | AI API usage causes unexpected costs | 2 | 2 | 4 | WBS-12.1, WBS-13.1, WBS-14.1, WBS-3.2 |
| R-04 | Personal data (school email, location) handled in a way that violates KVKK/GDPR principles | 2 | 4 | 8 | WBS-2.3, WBS-5.1, WBS-8.1, WBS-8.3 |
| R-05 | Push notification setup (FCM credentials, development build) takes longer than planned | 3 | 2 | 6 | WBS-9.2, WBS-1.4 |
| R-06 | A local embedding model for recommendations does not fit into the 512 MB memory of the free hosting tier | 3 | 3 | 9 | WBS-12.1, WBS-1.4 |
| R-07 | Gemini API free-tier limits or policy changes interrupt AI features | 3 | 3 | 9 | WBS-13.1, WBS-14.1, WBS-3.2 |
| R-08 | Scope creep from new feature ideas during sprints | 3 | 3 | 9 | WBS-2.5, all feature activities |
| R-09 | AI-generated code introduces bugs or security issues | 3 | 3 | 9 | all implementation activities, WBS-3.3 |
| R-10 | Mock server and real API drift apart, so clients break at integration | 3 | 3 | 9 | WBS-1.2, WBS-3.3 |
| R-11 | Free-tier cloud hosting (Render cold starts, Neon limits) makes the demo slow or unavailable | 3 | 4 | 12 | WBS-1.4, WBS-2.6 |
| R-12 | The AI Agent saves less effort than assumed, so estimates are too low | 3 | 4 | 12 | all implementation activities |
| R-13 | A key person has a bad week while working on a critical or no-float activity (e.g. the AI stream depends mostly on one member) | 3 | 4 | 12 | WBS-12.1, WBS-13.1, WBS-3.2, WBS-8.3, WBS-9.3, WBS-3.3 |
| R-14 | Members are unavailable because of midterms or other course deadlines | 4 | 3 | 12 | activities in weeks 3–7 |
| R-15 | Limited experience with React Native/Expo, FastAPI or LLM integration slows development | 4 | 3 | 12 | WBS-4.1, WBS-4.3, WBS-4.4, WBS-12.1, WBS-13.1 |

| Impact ↓ / Probability → | 1 (Very low) | 2 (Low) | 3 (Medium) | 4 (High) | 5 (Very high) |
|---|---|---|---|---|---|
| **1 — Very low** | — | — | — | — | — |
| **2 — Low** | — | R-01, R-02, R-03 | R-05 | — | — |
| **3 — Medium** | — | — | R-06, R-07, R-08, R-09, R-10 | R-14, R-15 | — |
| **4 — High** | — | R-04 | R-11, R-12, R-13 | — | — |
| **5 — Very high** | — | — | — | — | — |

### 6.2 Risk Mitigation / Aversion Plan

| Risk ID | Related WBS activity ID(s) | Mitigation / avoidance strategy | Responsible member | Contingency if risk occurs |
|---|---|---|---|---|
| R-01 | WBS-1.1, WBS-1.3 | Branch protection, small pull requests, mandatory review and CI checks before merge. | Aleyna Polat | Revert the faulty merge; pair to resolve conflicts on the same day. |
| R-02 | WBS-6.2, WBS-6.3, WBS-8.2, WBS-8.3 | Cache geocoding results, debounce address search, follow the usage policy. | Elif Züleyha Taçyıldız | Let users pick locations directly on the map without address search. |
| R-03 | WBS-12.1, WBS-13.1, WBS-14.1, WBS-3.2 | Free tier only; usage limits and budget alerts on every API key; per-user call limits; LLM calls mocked in tests. | Rojhat Baran | Disable the AI call behind its service interface and use the keyword fallback until the limit resets. |
| R-04 | WBS-2.3, WBS-5.1, WBS-8.1, WBS-8.3 | Data minimisation in the design, location shown only to approved participants, privacy checklist in design review. | Elif Işıl Özhan | Remove or anonymise the problematic data field and document the change. |
| R-05 | WBS-9.2, WBS-1.4 | Set up the Expo development build and FCM credentials early in week 5; follow Expo documentation. | Hakan Taha Işık | Demonstrate in-app notifications only and keep push as a known limitation. |
| R-06 | WBS-12.1, WBS-1.4 | Decide the embedding source in the Software Design Report: a hosted embedding API within its free tier, or a small model whose memory use is measured before deployment; compute listing embeddings once when a listing is saved, not per request. | Rojhat Baran | Switch to the hosted embedding API behind the same service interface, or fall back to category- and tag-based recommendations. |
| R-07 | WBS-13.1, WBS-14.1, WBS-3.2 | Cache responses, limit calls per user, mock the API in tests, keep the model behind one service interface. | Rojhat Baran | Switch to another free LLM API through the same interface; use the keyword fallback for moderation. |
| R-08 | WBS-2.5, all feature activities | PO keeps a prioritised backlog; new ideas go to optional scope and are only started after in-scope work is done. | Rojhat Baran | Drop optional items and re-plan the sprint in the next planning meeting. |
| R-09 | all implementation activities, WBS-3.3 | Specification and tests written before generation; every AI output reviewed by its owner and another member; linters and security checks in CI. | Hakan Taha Işık | Rewrite the affected module manually and add regression tests. |
| R-10 | WBS-1.2, WBS-3.3 | OpenAPI contract is the single source of truth; contract tests in CI check the backend against it; contract changes only through reviewed pull requests. | Elif Işıl Özhan | Fix the client or backend in the integration week; the week-9 buffer absorbs the extra work. |
| R-11 | WBS-1.4, WBS-2.6 | Deploy in week 5 and use the deployed system from then on; warm up the service before the demo; keep the local Docker Compose setup ready. | Aleyna Polat | Run the demo on the local Docker Compose stack with a recorded backup video. |
| R-12 | all implementation activities | Log hours and tokens per WBS activity from Sprint 1; compare with the plan at every sprint review and re-estimate (WBS-2.5). | Elif Işıl Özhan | Use the 21% capacity buffer and the week-9 buffer; move lower-priority features to optional scope. |
| R-13 | WBS-12.1, WBS-13.1, WBS-3.2, WBS-8.3, WBS-9.3, WBS-3.3 | Backup owner for each such activity (Section 4.2); specifications and tests kept in the repository so others can continue; pair work on the AI stream. | Elif Işıl Özhan | Backup owner takes over with the AI Agent; the activity uses its float or the week-9 buffer. |
| R-14 | activities in weeks 3–7 | Exam dates collected in sprint planning; work planned around them; tasks small enough to hand over. | Elif Işıl Özhan | Re-assign tasks to backup owners and shift activities within their float. |
| R-15 | WBS-4.1, WBS-4.3, WBS-4.4, WBS-12.1, WBS-13.1 | Short spikes in weeks 1–2, pairing with more experienced members, AI Agent for guidance. | Elif Züleyha Taçyıldız | Simplify the affected screens or features and ask for help in team meetings. |
