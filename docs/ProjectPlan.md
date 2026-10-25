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
| **Submission date** | 2026-10-25 |
| **Document version** | 1.0 |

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
- Cloud deployment, CI pipeline, test-first development and project documentation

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
- **Time:** implementation runs for 9 weeks, from 2026-10-26 to 2026-12-28, in sprints aligned with the course report deadlines (Requirement Specification 2026-11-02, Requirement Analysis 2026-11-23, Software Design 2026-12-07, Software Test 2026-12-21, Codebase 2026-12-25, Demo 2026-12-26, Presentation 2026-12-28).
- **Team:** five human members working part-time alongside other courses, planned at 0.6 FTE (about 24 hours per week); in the week of 16–20 November there are no classes, so availability rises to 1.0 FTE (about 40 hours). The AI Agent is the sixth team member and supports every activity.
- **Budget:** zero budget; only free tiers are used (Render, Neon, Vercel, Expo/EAS, Google AI Studio, Brevo, OpenStreetMap, GitHub). Free-tier limits (cold starts, request quotas) are accepted for the demo.
- **Technology:** Python/FastAPI and PostgreSQL backend, React/TypeScript web client, React Native/Expo mobile client, Gemini API and sentence-transformers for AI, as defined in the Project Charter.
- **Course:** test-first development, sustained use of GitHub (Issues, Projects, Actions) and every member holding one technical and one management role are mandatory.
- **Mobile:** the demo uses an Android development build (APK); push notifications are demonstrated on Android because iOS push requires a paid Apple Developer account.

### 1.2 Deliverables

| Deliverable ID | Deliverable name | Description / contents | Acceptance criterion |
|---|---|---|---|
| D-01 | Backend REST API service | FastAPI service exposing all business functions to the web and mobile clients, PostgreSQL schema and seed data. | All in-scope endpoints implemented, documented in OpenAPI (Swagger) and passing their automated tests in CI. |
| D-02 | Web application | React/TypeScript client for participants, organizers, club administrators and moderators, including the admin panel. | All in-scope user flows can be completed in a desktop and a mobile browser against the deployed API. |
| D-03 | Mobile application | React Native/Expo app for Android and iOS covering participant and organizer features with push notifications. | Android build installs on a physical device and completes discovery, listing, joining, messaging and rating flows; push notifications are received. |
| D-04 | AI services | Recommendation engine, natural-language listing extraction and content moderation modules integrated into the backend. | Each feature works end to end; evaluation results (extraction accuracy, moderation precision) are recorded on a labeled sample set. |
| D-05 | Cloud deployment & infrastructure | Docker Compose setup, deployed backend (Render), database (Neon), web client (Vercel) and mobile build pipeline (EAS). | Public URLs and an installable Android build work together; a new member can run the full stack locally with one command. |
| D-06 | Automated test suite & CI pipeline | Unit, API, UI and end-to-end tests written test-first, executed by GitHub Actions on every pull request. | CI blocks merging on failing tests; all critical end-to-end scenarios pass before the codebase deadline. |
| D-07 | Documentation | Requirements, analysis, design and test documentation, API documentation, README, user guide, demo script and presentation. | All course reports submitted on time; README lets a reviewer run and use the system without help. |

### 1.3 Functional Requirements / Tasks

| Task ID | Functional requirement / task | Description | Related deliverable ID(s) |
|---|---|---|---|
| T-01 | Infrastructure, CI & deployment | Repository, Docker Compose environment, CI workflows and cloud deployment of all components. | D-05, D-06 |
| T-02 | Documentation | Requirements, analysis, design and test documentation; user and developer documentation; demo and presentation material. | D-07 |
| T-03 | Testing & quality assurance | Test-first test cases, AI evaluation, integration and end-to-end testing with bug fixing. | D-06, D-04 |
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
| Privacy | Personal data (school email, location) processed in line with KVKK/GDPR principles: minimum data collection, location shared only when the user allows it, account deletion supported. | Review of data model against a privacy checklist; manual test of account deletion and location permissions. |
| Performance | Typical API requests (search, listing details, join) respond within 500 ms on the deployed backend once warm; AI-assisted listing creation responds within 5 s. | Response-time measurement with a simple load script (e.g. Locust) on seeded data; timing of AI calls in logs. |
| Usability | Main flows (find an activity and request to join; create a listing) completable in under 2 minutes by a first-time user; responsive web layout; clear error messages; Turkish and English text supported in AI features. | Hallway usability test with at least 5 students outside the team; task-completion time and feedback recorded. |
| Reliability | Graceful degradation when external services fail (e.g. keyword moderation fallback if the Gemini API is unavailable, retry on push delivery); input validation on all endpoints. | Tests with mocked service failures; error-rate monitoring in Render logs during the test week. |
| Maintainability & testability | Layered backend (router, service, repository), typed code (TypeScript, Python type hints), test-first development, consistent code style enforced by linters. | CI runs linters and tests on each pull request; backend test coverage target of at least 70%. |
| Portability | Web client works on current Chrome, Firefox and Safari; mobile app works on Android and iOS from one codebase. | Manual cross-browser check and testing on at least one Android and one iOS device (via Expo Go for non-push features). |

---

## 2. Project Plan — Work Breakdown Structure (WBS)

Size scale: **T = Tiny · S = Small · M = Medium · L = Large · XL = Extra-large**

| WBS activity ID | Parent task ID | Activity / subtask | Description / completion condition | Size (T/S/M/L/XL) |
|---|---|---|---|---|
| WBS-1.1 | T-01 | Repository & project skeletons | GitHub repo, GitHub Projects board and branch rules; FastAPI, React and Expo skeletons running together with Docker Compose. Done when every member runs the full stack locally with one command. | S |
| WBS-1.2 | T-01 | CI pipeline | GitHub Actions workflow running backend, web and mobile tests and linters on every pull request. Done when a failing test blocks merging. | S |
| WBS-1.3 | T-01 | Cloud deployment | Backend on Render, database on Neon, web app on Vercel and Android build with EAS. Done when the deployed web and mobile apps work against the cloud API. | M |
| WBS-2.1 | T-02 | Requirements specification & analysis | User stories with acceptance criteria, use-case and activity diagrams, domain model. Done when the Requirement Specification and Requirement Analysis reports are approved by the team. | L |
| WBS-2.2 | T-02 | Software design | Architecture, database schema, API specification, sequence and class diagrams. Done when the Software Design Report is approved by the team. | M |
| WBS-2.3 | T-02 | Test report, user docs & demo preparation | Software Test Report, README, API docs, user guide, demo script and presentation slides. Done when the demo runs end to end on the deployed system. | M |
| WBS-3.1 | T-03 | Test strategy & test-first test cases | Test plan and unit/API test cases written from the acceptance criteria before implementation. Done when the user stories of each sprint have (initially failing) tests in the repository. | S |
| WBS-3.2 | T-03 | AI evaluation | Labeled sample set to measure extraction accuracy and moderation precision; LLM mocks for unit tests. Done when the results are recorded for the test report. | S |
| WBS-3.3 | T-03 | Integration, end-to-end testing & bug fixing | End-to-end scenarios on web and mobile against the deployed system, followed by bug fixing. Done when all critical scenarios pass and no blocking bugs remain. | L |
| WBS-4.1 | T-04 | Auth & user data model API | User and role tables, registration, login, JWT issuing and role-based access checks. Done when the auth endpoints pass their API tests. | M |
| WBS-4.2 | T-04 | Profile & interests API | Profile, interests and experience-level endpoints. Done when the profile CRUD tests pass. | S |
| WBS-4.3 | T-04 | Web auth & profile screens | Sign-up, login and profile pages on the web app. Done when a user can register, log in and edit the profile in the browser. | M |
| WBS-4.4 | T-04 | Mobile auth & profile screens | Sign-up, login and profile screens in the mobile app with secure token storage. Done when the same flow works on an Android device. | M |
| WBS-5.1 | T-05 | School email verification service | Verification token, SMTP email, verified-student badge and university-only restrictions. Done when a student is verified through an emailed link. | S |
| WBS-5.2 | T-05 | Verification UI (web & mobile) | Verification request and status screens, badge display. Done when the badge is shown on both clients. | T |
| WBS-6.1 | T-06 | Listing CRUD API | Create, edit, cancel and view listings with category, time, location, capacity, difficulty and cost validation. Done when the listing API tests pass. | M |
| WBS-6.2 | T-06 | Web listing form with map picker | Listing form with a Leaflet location picker. Done when an organizer publishes a listing from the web. | M |
| WBS-6.3 | T-06 | Mobile listing form | Listing form on mobile using the device location. Done when a listing is published from the phone. | S |
| WBS-7.1 | T-07 | Club & organization API | Club accounts, club administrators, member lists and official club events. Done when the club API tests pass. | M |
| WBS-7.2 | T-07 | Club pages & management UI (web) | Club profile and club administration pages. Done when a club admin manages members and publishes an official event. | S |
| WBS-8.1 | T-08 | Search, filter & distance API | Filtering by category, date, difficulty, cost and distance. Done when the search tests pass with seed data. | S |
| WBS-8.2 | T-08 | Web discovery page with map | List and map views with filters. Done when nearby listings appear on the map. | M |
| WBS-8.3 | T-08 | Mobile discovery with map & location | Map and list discovery around the user's current location. Done when it works on a physical device. | M |
| WBS-9.1 | T-09 | Participation & waitlist logic | Join requests, approval/rejection, capacity control, waitlist with automatic promotion. Done when all participation rules pass their unit tests. | M |
| WBS-9.2 | T-09 | Notification service (in-app & push) | In-app notification records and Expo push delivery for participation events. Done when an approval triggers a push notification on an Android development build. | M |
| WBS-9.3 | T-09 | Participation & notification UI | Join, approval and waitlist screens and the notification list on web and mobile. Done when the full join flow works on both clients. | M |
| WBS-10.1 | T-10 | Message board API | Per-activity message board restricted to approved participants and polled by the clients. Done when the access-control tests pass. | S |
| WBS-10.2 | T-10 | Message board UI | Message board on web and mobile with periodic refresh. Done when messages appear on both clients within the polling interval. | T |
| WBS-11.1 | T-11 | Ratings & trust score logic | Post-activity ratings, blind rating window, trust score and cancellation penalties. Done when the trust-score rules pass their unit tests. | M |
| WBS-11.2 | T-11 | Rating UI (web & mobile) | Rating screens and trust badge on profiles. Done when a participant rates the others after an activity on both clients. | T |
| WBS-12.1 | T-12 | Recommendation engine | Multilingual sentence-transformers embeddings, user interest vector and cosine-similarity ranking endpoint. Done when recommendations are returned for seeded users. | M |
| WBS-13.1 | T-13 | Natural-language listing extraction | Gemini structured-output service mapping free text to listing fields. Done when the sample descriptions are parsed into valid listing data. | S |
| WBS-13.2 | T-13 | Natural-language input UI | Free-text box that pre-fills the listing form on web and mobile. Done when the form is filled from a sentence on both clients. | T |
| WBS-14.1 | T-14 | Content moderation service | Gemini classification of listings and messages with a keyword-list fallback; flagged items are stored for review. Done when the inappropriate samples are flagged. | S |
| WBS-15.1 | T-15 | Admin & moderation API | Reports, flagged-content queue, user suspension and listing removal. Done when the moderator-only endpoints pass their access tests. | S |
| WBS-15.2 | T-15 | Admin panel (web) | Moderator dashboard for reports and flagged content. Done when a moderator resolves a flagged listing from the panel. | S |

**WBS decomposition notes:**  
Each functional task was split along the system's layers: a backend activity (data model, business rules and API with tests) followed by separate web and mobile client activities, so that backend, web and mobile developers can work in parallel once the API contract is agreed. Small client changes that touch both clients in the same way (e.g. message board, ratings) were kept as one activity. Cross-cutting work — infrastructure (T-01), testing (T-03) and documentation (T-02) — forms its own activities. Main dependencies: every feature depends on the authentication API (WBS-4.1); client screens depend on their API; notifications (WBS-9.2) depend on participation logic (WBS-9.1); ratings and the message board depend on participation; integration testing (WBS-3.3) starts only after all feature activities are complete. No activity is larger than L, so each fits into one or two weeks.

> **Course guideline note:** User stories for these subtasks will be written in the separate requirements document; this project plan defines and sizes the subtasks.

---

## 3. Estimates

| WBS activity ID | Size | Estimated effort (man-weeks) | ≈ Hours | AI Agent's share (man-weeks equivalent) | Basis / assumptions |
|---|---|---|---|---|---|
| WBS-1.1 | S | 0.40 | 16 | 0.10 | Configuration work, mostly one-time setup; baseline 0.5 − 20% AI Agent share |
| WBS-1.2 | S | 0.40 | 16 | 0.10 | Configuration work, mostly one-time setup; baseline 0.5 − 20% AI Agent share |
| WBS-1.3 | M | 0.80 | 32 | 0.20 | Configuration work, mostly one-time setup; four cloud services; baseline 1 − 20% AI Agent share |
| WBS-2.1 | L | 1.40 | 56 | 0.60 | Report writing and UML diagrams; two course reports; baseline 2 − 30% AI Agent share |
| WBS-2.2 | M | 0.70 | 28 | 0.30 | Report writing and UML diagrams; baseline 1 − 30% AI Agent share |
| WBS-2.3 | M | 0.70 | 28 | 0.30 | Report writing and UML diagrams; baseline 1 − 30% AI Agent share |
| WBS-3.1 | S | 0.35 | 14 | 0.15 | Test design and execution across all clients; baseline 0.5 − 30% AI Agent share |
| WBS-3.2 | S | 0.35 | 14 | 0.15 | Test design and execution across all clients; baseline 0.5 − 30% AI Agent share |
| WBS-3.3 | L | 1.40 | 56 | 0.60 | Test design and execution across all clients; whole system on two clients; baseline 2 − 30% AI Agent share |
| WBS-4.1 | M | 0.75 | 30 | 0.25 | Endpoint group with validation and API tests in FastAPI; baseline 1 − 25% AI Agent share |
| WBS-4.2 | S | 0.38 | 15 | 0.12 | Endpoint group with validation and API tests in FastAPI; baseline 0.5 − 25% AI Agent share |
| WBS-4.3 | M | 0.70 | 28 | 0.30 | Screens built from shadcn/ui or React Native components; first web screens, includes routing and auth state; baseline 1 − 30% AI Agent share |
| WBS-4.4 | M | 0.70 | 28 | 0.30 | Screens built from shadcn/ui or React Native components; first mobile screens, includes navigation and token storage; baseline 1 − 30% AI Agent share |
| WBS-5.1 | S | 0.38 | 15 | 0.12 | Endpoint group with validation and API tests in FastAPI; baseline 0.5 − 25% AI Agent share |
| WBS-5.2 | T | 0.17 | 7 | 0.07 | Screens built from shadcn/ui or React Native components; baseline 0.25 − 30% AI Agent share |
| WBS-6.1 | M | 0.75 | 30 | 0.25 | Endpoint group with validation and API tests in FastAPI; baseline 1 − 25% AI Agent share |
| WBS-6.2 | M | 0.70 | 28 | 0.30 | Screens built from shadcn/ui or React Native components; baseline 1 − 30% AI Agent share |
| WBS-6.3 | S | 0.35 | 14 | 0.15 | Screens built from shadcn/ui or React Native components; baseline 0.5 − 30% AI Agent share |
| WBS-7.1 | M | 0.75 | 30 | 0.25 | Endpoint group with validation and API tests in FastAPI; baseline 1 − 25% AI Agent share |
| WBS-7.2 | S | 0.35 | 14 | 0.15 | Screens built from shadcn/ui or React Native components; baseline 0.5 − 30% AI Agent share |
| WBS-8.1 | S | 0.38 | 15 | 0.12 | Endpoint group with validation and API tests in FastAPI; baseline 0.5 − 25% AI Agent share |
| WBS-8.2 | M | 0.70 | 28 | 0.30 | Screens built from shadcn/ui or React Native components; map integration; baseline 1 − 30% AI Agent share |
| WBS-8.3 | M | 0.70 | 28 | 0.30 | Screens built from shadcn/ui or React Native components; map and location permissions; baseline 1 − 30% AI Agent share |
| WBS-9.1 | M | 0.75 | 30 | 0.25 | Endpoint group with validation and API tests in FastAPI; rule-heavy (waitlist promotion, capacity); baseline 1 − 25% AI Agent share |
| WBS-9.2 | M | 0.75 | 30 | 0.25 | Endpoint group with validation and API tests in FastAPI; includes Expo push credentials and development build; baseline 1 − 25% AI Agent share |
| WBS-9.3 | M | 0.70 | 28 | 0.30 | Screens built from shadcn/ui or React Native components; baseline 1 − 30% AI Agent share |
| WBS-10.1 | S | 0.38 | 15 | 0.12 | Endpoint group with validation and API tests in FastAPI; baseline 0.5 − 25% AI Agent share |
| WBS-10.2 | T | 0.17 | 7 | 0.07 | Screens built from shadcn/ui or React Native components; baseline 0.25 − 30% AI Agent share |
| WBS-11.1 | M | 0.75 | 30 | 0.25 | Endpoint group with validation and API tests in FastAPI; rule-heavy (blind window, penalties); baseline 1 − 25% AI Agent share |
| WBS-11.2 | T | 0.17 | 7 | 0.07 | Screens built from shadcn/ui or React Native components; baseline 0.25 − 30% AI Agent share |
| WBS-12.1 | M | 0.80 | 32 | 0.20 | External model/API integration with prompt or embedding design; embedding pipeline and ranking; baseline 1 − 20% AI Agent share |
| WBS-13.1 | S | 0.40 | 16 | 0.10 | External model/API integration with prompt or embedding design; baseline 0.5 − 20% AI Agent share |
| WBS-13.2 | T | 0.17 | 7 | 0.07 | Screens built from shadcn/ui or React Native components; baseline 0.25 − 30% AI Agent share |
| WBS-14.1 | S | 0.40 | 16 | 0.10 | External model/API integration with prompt or embedding design; baseline 0.5 − 20% AI Agent share |
| WBS-15.1 | S | 0.38 | 15 | 0.12 | Endpoint group with validation and API tests in FastAPI; baseline 0.5 − 25% AI Agent share |
| WBS-15.2 | S | 0.35 | 14 | 0.15 | Screens built from shadcn/ui or React Native components; baseline 0.5 − 30% AI Agent share |
| **Total** | — | **20.42** | **817** | **7.58** | — |

**Estimation method:**  
Each WBS size was first converted into a **baseline effort** for a student developer working without AI assistance: T = 0.25, S = 0.5, M = 1, L = 2 and XL = 3 man-weeks (one man-week = one person working full time for one week, about 40 hours; the hours column is the human effort × 40). The baseline values were calibrated against the team's previous course and internship projects (e.g. an authenticated CRUD REST API with Spring Boot took roughly one man-week).

The AI Agent is counted as a team member: for every activity, part of the baseline work is assigned to the AI Agent, and only the remaining part is estimated as human effort. The AI Agent's share depends on the type of work, because the more routine the work, the more of it the AI Agent can produce reliably:

| Type of work | AI Agent's share | What the AI Agent does |
|---|---|---|
| Web and mobile UI | 30% | Generates screens and components from wireframes, forms, styling, client tests |
| Testing | 30% | Drafts test cases from acceptance criteria, test data, regression tests |
| Documentation | 30% | Drafts report sections, diagram code (Mermaid/PlantUML), README and user guide |
| Backend APIs and business logic | 25% | Generates endpoints, schemas and API tests; the business rules are designed by humans |
| Infrastructure and DevOps | 20% | Writes Dockerfiles, CI workflows and deployment configuration |
| AI feature integration | 20% | Helps with prompts and code; model choice and evaluation need human judgement |

The AI Agent's share is kept at 20–30% because all of its output still has to be reviewed, integrated and tested by the responsible human member, and that review time is included in the human effort. The AI Agent has no capacity limit of its own, so its share (7.58 man-weeks equivalent in total) does not consume team capacity. The total human effort of **20.42 man-weeks (about 817 hours)** compares with an available capacity of 5 members × (8 weeks × 0.6 FTE + 1 week × 1.0 FTE) = **29 man-weeks**, leaving a buffer of about 30% for risks, meetings and Scrum ceremonies.

**Effort versus duration:** If an activity requires **2 man-weeks** and **2 fully allocated team members** can work in parallel, its estimated duration is **1 week** (assuming no other constraints). Scheduling must account for actual availability and dependencies. Also, take the AI agent(s) into the account.

---

## 4. Resources

### 4.1 Team Structure and Member Roles

| Member | Student ID | Role(s) | Main responsibilities |
|---|---|---|---|
| Elif Işıl Özhan | 150230035 | Backend Developer / Project Manager & Scrum Master | Authentication, listing, participation and rating logic; software architecture; sprint planning, Scrum ceremonies, progress tracking on GitHub Projects, risk monitoring. |
| Aleyna Polat | 150220058 | Backend Developer / DevOps & GitHub Workflow Manager | Email verification, club, notification, message board and admin APIs; repository rules, CI pipeline and cloud deployment. |
| Elif Züleyha Taçyıldız | 150220074 | Web Frontend Developer / Communication, Meeting & Documentation Coordinator | React web client (auth, listings, discovery, clubs, participation); meeting scheduling and minutes, communication channels, report editing and formatting. |
| Hakan Taha Işık | 150220047 | Mobile Developer / Test Manager | React Native/Expo app and push notifications; test strategy, test-first test cases, end-to-end testing and the Software Test Report. |
| Rojhat Baran | 150220048 | AI/ML Engineer / Product Owner | Recommendation, natural-language listing and moderation services and their evaluation; product backlog, user stories, acceptance criteria and sprint review acceptance. |
| AI Agent | — | AI Teammate & Development Assistant | Supports all members: code generation and review, test writing, debugging, documentation drafts, backlog refinement and meeting summaries. All output is reviewed by the responsible member before merging or submission. |

### 4.2 Member-to-Activity Assignment

Allocation is the share of a member's full-time week spent on the activity while it runs (effort share ÷ duration). The AI Agent takes part in every activity; its rows show the work it produces, expressed in man-weeks equivalent instead of FTE, because it has no capacity limit.

| WBS activity ID | Assigned member | Responsibility | Allocation to activity (FTE) |
|---|---|---|---|
| WBS-1.1 | Aleyna Polat | Repository, Docker Compose and project skeletons | 0.24 |
| WBS-1.1 | Elif Işıl Özhan | Backend skeleton and conventions | 0.16 |
| WBS-1.1 | AI Agent | Writes configuration files and workflows | assist (0.10 man-weeks eq.) |
| WBS-1.2 | Aleyna Polat | GitHub Actions workflows | 0.40 |
| WBS-1.2 | AI Agent | Writes configuration files and workflows | assist (0.10 man-weeks eq.) |
| WBS-1.3 | Aleyna Polat | Render, Neon, Vercel and EAS setup | 0.40 |
| WBS-1.3 | AI Agent | Writes configuration files and workflows | assist (0.20 man-weeks eq.) |
| WBS-2.1 | Elif Züleyha Taçyıldız | Use-case/activity diagrams, report editing | 0.14 |
| WBS-2.1 | Rojhat Baran | Leads user stories and acceptance criteria (PO) | 0.10 |
| WBS-2.1 | Hakan Taha Işık | Testable acceptance criteria | 0.07 |
| WBS-2.1 | Elif Işıl Özhan | Review and sprint alignment | 0.03 |
| WBS-2.1 | AI Agent | Drafts text and diagram code for review | assist (0.60 man-weeks eq.) |
| WBS-2.2 | Elif Işıl Özhan | Architecture and API specification | 0.14 |
| WBS-2.2 | Hakan Taha Işık | Test-oriented design review | 0.10 |
| WBS-2.2 | Elif Züleyha Taçyıldız | Diagrams and report editing | 0.10 |
| WBS-2.2 | AI Agent | Drafts text and diagram code for review | assist (0.30 man-weeks eq.) |
| WBS-2.3 | Elif Züleyha Taçyıldız | User guide, README, slides | 0.28 |
| WBS-2.3 | Hakan Taha Işık | Software Test Report | 0.21 |
| WBS-2.3 | Elif Işıl Özhan | Demo script and coordination | 0.21 |
| WBS-2.3 | AI Agent | Drafts text and diagram code for review | assist (0.30 man-weeks eq.) |
| WBS-3.1 | Hakan Taha Işık | Test plan and test-first test cases | 0.17 |
| WBS-3.1 | AI Agent | Drafts test cases and test data | assist (0.15 man-weeks eq.) |
| WBS-3.2 | Rojhat Baran | Evaluation set and measurements | 0.35 |
| WBS-3.2 | AI Agent | Drafts test cases and test data | assist (0.15 man-weeks eq.) |
| WBS-3.3 | Hakan Taha Işık | Leads E2E scenarios and bug triage | 0.42 |
| WBS-3.3 | Elif Işıl Özhan | Backend fixes | 0.28 |
| WBS-3.3 | Elif Züleyha Taçyıldız | Web fixes | 0.28 |
| WBS-3.3 | Aleyna Polat | Deployment fixes | 0.21 |
| WBS-3.3 | Rojhat Baran | AI and PO acceptance checks | 0.21 |
| WBS-3.3 | AI Agent | Drafts test cases and test data | assist (0.60 man-weeks eq.) |
| WBS-4.1 | Elif Işıl Özhan | Backend implementation, API tests | 0.45 |
| WBS-4.1 | Aleyna Polat | Backend implementation, API tests | 0.30 |
| WBS-4.1 | AI Agent | Generates endpoints, schemas and API tests | assist (0.25 man-weeks eq.) |
| WBS-4.2 | Rojhat Baran | Endpoint implementation and tests | 0.38 |
| WBS-4.2 | AI Agent | Generates endpoints, schemas and API tests | assist (0.12 man-weeks eq.) |
| WBS-4.3 | Elif Züleyha Taçyıldız | Web pages (React) | 0.35 |
| WBS-4.3 | AI Agent | Generates components and screens, writes client tests | assist (0.30 man-weeks eq.) |
| WBS-4.4 | Hakan Taha Işık | Mobile screens (React Native) | 0.35 |
| WBS-4.4 | AI Agent | Generates components and screens, writes client tests | assist (0.30 man-weeks eq.) |
| WBS-5.1 | Aleyna Polat | Backend implementation, API tests | 0.38 |
| WBS-5.1 | AI Agent | Generates endpoints, schemas and API tests | assist (0.12 man-weeks eq.) |
| WBS-5.2 | Elif Züleyha Taçyıldız | Web pages (React) | 0.09 |
| WBS-5.2 | Hakan Taha Işık | Web pages (React) | 0.09 |
| WBS-5.2 | AI Agent | Generates components and screens, writes client tests | assist (0.07 man-weeks eq.) |
| WBS-6.1 | Elif Işıl Özhan | Backend implementation, API tests | 0.45 |
| WBS-6.1 | Aleyna Polat | Backend implementation, API tests | 0.30 |
| WBS-6.1 | AI Agent | Generates endpoints, schemas and API tests | assist (0.25 man-weeks eq.) |
| WBS-6.2 | Elif Züleyha Taçyıldız | Web pages (React) | 0.49 |
| WBS-6.2 | Elif Işıl Özhan | Web pages (React) | 0.21 |
| WBS-6.2 | AI Agent | Generates components and screens, writes client tests | assist (0.30 man-weeks eq.) |
| WBS-6.3 | Hakan Taha Işık | Mobile screens (React Native) | 0.35 |
| WBS-6.3 | AI Agent | Generates components and screens, writes client tests | assist (0.15 man-weeks eq.) |
| WBS-7.1 | Aleyna Polat | Backend implementation, API tests | 0.30 |
| WBS-7.1 | Rojhat Baran | Endpoint implementation and tests | 0.08 |
| WBS-7.1 | AI Agent | Generates endpoints, schemas and API tests | assist (0.25 man-weeks eq.) |
| WBS-7.2 | Elif Işıl Özhan | Web pages (React) | 0.09 |
| WBS-7.2 | Elif Züleyha Taçyıldız | Web pages (React) | 0.09 |
| WBS-7.2 | AI Agent | Generates components and screens, writes client tests | assist (0.15 man-weeks eq.) |
| WBS-8.1 | Elif Işıl Özhan | Backend implementation, API tests | 0.38 |
| WBS-8.1 | AI Agent | Generates endpoints, schemas and API tests | assist (0.12 man-weeks eq.) |
| WBS-8.2 | Elif Züleyha Taçyıldız | Web pages (React) | 0.35 |
| WBS-8.2 | AI Agent | Generates components and screens, writes client tests | assist (0.30 man-weeks eq.) |
| WBS-8.3 | Hakan Taha Işık | Mobile screens (React Native) | 0.35 |
| WBS-8.3 | AI Agent | Generates components and screens, writes client tests | assist (0.30 man-weeks eq.) |
| WBS-9.1 | Aleyna Polat | Backend implementation, API tests | 0.45 |
| WBS-9.1 | Elif Işıl Özhan | Backend implementation, API tests | 0.30 |
| WBS-9.1 | AI Agent | Generates endpoints, schemas and API tests | assist (0.25 man-weeks eq.) |
| WBS-9.2 | Aleyna Polat | Backend implementation, API tests | 0.45 |
| WBS-9.2 | Elif Işıl Özhan | Backend implementation, API tests | 0.30 |
| WBS-9.2 | AI Agent | Generates endpoints, schemas and API tests | assist (0.25 man-weeks eq.) |
| WBS-9.3 | Hakan Taha Işık | Mobile screens | 0.17 |
| WBS-9.3 | Elif Züleyha Taçyıldız | Web pages | 0.17 |
| WBS-9.3 | AI Agent | Generates components and screens, writes client tests | assist (0.30 man-weeks eq.) |
| WBS-10.1 | Aleyna Polat | Backend implementation, API tests | 0.38 |
| WBS-10.1 | AI Agent | Generates endpoints, schemas and API tests | assist (0.12 man-weeks eq.) |
| WBS-10.2 | Elif Işıl Özhan | Web pages | 0.09 |
| WBS-10.2 | Hakan Taha Işık | Mobile screens | 0.09 |
| WBS-10.2 | AI Agent | Generates components and screens, writes client tests | assist (0.07 man-weeks eq.) |
| WBS-11.1 | Elif Işıl Özhan | Backend implementation, API tests | 0.45 |
| WBS-11.1 | Rojhat Baran | Endpoint implementation and tests | 0.30 |
| WBS-11.1 | AI Agent | Generates endpoints, schemas and API tests | assist (0.25 man-weeks eq.) |
| WBS-11.2 | Elif Işıl Özhan | Web pages (React) | 0.09 |
| WBS-11.2 | Hakan Taha Işık | Web pages (React) | 0.09 |
| WBS-11.2 | AI Agent | Generates components and screens, writes client tests | assist (0.07 man-weeks eq.) |
| WBS-12.1 | Rojhat Baran | Model integration, prompt/embedding design, tests | 0.40 |
| WBS-12.1 | AI Agent | Helps with prompt and integration code | assist (0.20 man-weeks eq.) |
| WBS-13.1 | Rojhat Baran | Model integration, prompt/embedding design, tests | 0.40 |
| WBS-13.1 | AI Agent | Helps with prompt and integration code | assist (0.10 man-weeks eq.) |
| WBS-13.2 | Elif Işıl Özhan | Web pages | 0.09 |
| WBS-13.2 | Rojhat Baran | Web/mobile integration of the AI feature | 0.09 |
| WBS-13.2 | AI Agent | Generates components and screens, writes client tests | assist (0.07 man-weeks eq.) |
| WBS-14.1 | Rojhat Baran | Model integration, prompt/embedding design, tests | 0.40 |
| WBS-14.1 | AI Agent | Helps with prompt and integration code | assist (0.10 man-weeks eq.) |
| WBS-15.1 | Aleyna Polat | Backend implementation, API tests | 0.38 |
| WBS-15.1 | AI Agent | Generates endpoints, schemas and API tests | assist (0.12 man-weeks eq.) |
| WBS-15.2 | Elif Işıl Özhan | Web pages (React) | 0.17 |
| WBS-15.2 | Rojhat Baran | Web pages (React) | 0.17 |
| WBS-15.2 | AI Agent | Generates components and screens, writes client tests | assist (0.15 man-weeks eq.) |

**Availability or allocation constraints:**  
- All human members are full-time students with other courses; the plan assumes 0.6 FTE (about 24 hours per week) of availability per member, and 1.0 FTE (about 40 hours) in week 4 (16–20 November), when there are no classes. The schedule uses this week for extra work: the listing forms, the content moderation service and parts of the discovery work were moved into it to lower the load of weeks 5–7.
- Planned load per member and week (FTE, summed over parallel activities):

| Member | W1 (26.10) | W2 (02.11) | W3 (09.11) | W4 (16.11) — no classes | W5 (23.11) | W6 (30.11) | W7 (07.12) | W8 (14.12) | W9 (21.12) | Total (man-weeks) |
|---|---|---|---|---|---|---|---|---|---|---|
| *Available capacity* | *0.60* | *0.60* | *0.60* | *1.00* | *0.60* | *0.60* | *0.60* | *0.60* | *0.60* | *5.8* |
| Elif Işıl Özhan | 0.20 | 0.48 | 0.48 | 0.92 | 0.44 | 0.68 | 0.52 | 0.28 | 0.21 | 4.22 |
| Aleyna Polat | 0.24 | 0.70 | 0.68 | 0.75 | 0.75 | 0.75 | 0.40 | 0.61 | — | 4.88 |
| Elif Züleyha Taçyıldız | 0.14 | 0.14 | 0.49 | 0.98 | 0.54 | 0.72 | 0.26 | 0.28 | 0.28 | 3.83 |
| Hakan Taha Işık | 0.07 | 0.24 | 0.59 | 0.77 | 0.54 | 0.63 | 0.35 | 0.42 | 0.21 | 3.83 |
| Rojhat Baran | 0.10 | 0.10 | 0.48 | 0.98 | 0.48 | 0.70 | 0.61 | 0.21 | — | 3.67 |

- Average planned load is 0.45 FTE, well below the 0.6 FTE capacity. In some weeks an individual member's load exceeds the capacity by up to 0.15 FTE (about 6 hours), mainly for Aleyna Polat, who owns both backend and DevOps work. These peaks are absorbed by the weekly buffer and by teammates with a lighter load in the same week taking over reviews and smaller issues; week-by-week reassignment is done in sprint planning.
- Midterm exams: each member's exam dates are collected in the first sprint planning meeting; activities that fall on exam weeks are shifted within their slack or temporarily reassigned.
- Weeks 4 and 6 contain the Requirement Analysis (2026-11-23) and Software Design (2026-12-07) deadlines; documentation work for them is spread over the preceding weeks (WBS-2.1, WBS-2.2).
- The New Year period after 2026-12-28 is outside the plan.

---

## 5. Schedule

### 5.1 PERT Chart — Activity Sequence

Durations are in weeks (w). Red nodes form the main critical path; orange nodes are other zero-slack activities.

```mermaid
flowchart LR
    START((Start))
    A13_1["WBS-1.1<br/>Repository & project skeletons<br/>1w"]
    A13_2["WBS-1.2<br/>CI pipeline<br/>1w"]
    A13_3["WBS-1.3<br/>Cloud deployment<br/>2w"]
    A15_1["WBS-2.1<br/>Requirements specification & analysis<br/>4w"]
    A15_2["WBS-2.2<br/>Software design<br/>2w"]
    A15_3["WBS-2.3<br/>Test report, user docs & demo preparation<br/>1w"]
    A14_1["WBS-3.1<br/>Test strategy & test-first test cases<br/>2w"]
    A14_3["WBS-3.2<br/>AI evaluation<br/>1w"]
    A14_2["WBS-3.3<br/>Integration, end-to-end testing & bug fixing<br/>1w"]
    A1_1["WBS-4.1<br/>Auth & user data model API<br/>1w"]
    A1_2["WBS-4.2<br/>Profile & interests API<br/>1w"]
    A1_3["WBS-4.3<br/>Web auth & profile screens<br/>2w"]
    A1_4["WBS-4.4<br/>Mobile auth & profile screens<br/>2w"]
    A2_1["WBS-5.1<br/>School email verification service<br/>1w"]
    A2_2["WBS-5.2<br/>Verification UI (web & mobile)<br/>1w"]
    A4_1["WBS-6.1<br/>Listing CRUD API<br/>1w"]
    A4_2["WBS-6.2<br/>Web listing form with map picker<br/>1w"]
    A4_3["WBS-6.3<br/>Mobile listing form<br/>1w"]
    A3_1["WBS-7.1<br/>Club & organization API<br/>2w"]
    A3_2["WBS-7.2<br/>Club pages & management UI (web)<br/>2w"]
    A5_1["WBS-8.1<br/>Search, filter & distance API<br/>1w"]
    A5_2["WBS-8.2<br/>Web discovery page with map<br/>2w"]
    A5_3["WBS-8.3<br/>Mobile discovery with map & location<br/>2w"]
    A6_1["WBS-9.1<br/>Participation & waitlist logic<br/>1w"]
    A6_2["WBS-9.2<br/>Notification service (in-app & push)<br/>1w"]
    A6_3["WBS-9.3<br/>Participation & notification UI<br/>2w"]
    A7_1["WBS-10.1<br/>Message board API<br/>1w"]
    A7_2["WBS-10.2<br/>Message board UI<br/>1w"]
    A8_1["WBS-11.1<br/>Ratings & trust score logic<br/>1w"]
    A8_2["WBS-11.2<br/>Rating UI (web & mobile)<br/>1w"]
    A9_1["WBS-12.1<br/>Recommendation engine<br/>2w"]
    A10_1["WBS-13.1<br/>Natural-language listing extraction<br/>1w"]
    A10_2["WBS-13.2<br/>Natural-language input UI<br/>1w"]
    A11_1["WBS-14.1<br/>Content moderation service<br/>1w"]
    A12_1["WBS-15.1<br/>Admin & moderation API<br/>1w"]
    A12_2["WBS-15.2<br/>Admin panel (web)<br/>1w"]
    FINISH((Finish))
    START --> A13_1
    A13_1 --> A13_2
    A13_2 --> A13_3
    A6_2 --> A13_3
    START --> A15_1
    A15_1 --> A15_2
    A14_2 --> A15_3
    A13_3 --> A15_3
    A15_2 --> A15_3
    A15_3 --> FINISH
    A13_1 --> A14_1
    A9_1 --> A14_3
    A10_1 --> A14_3
    A11_1 --> A14_3
    A6_3 --> A14_2
    A7_2 --> A14_2
    A8_2 --> A14_2
    A10_2 --> A14_2
    A12_2 --> A14_2
    A14_3 --> A14_2
    A2_2 --> A14_2
    A3_2 --> A14_2
    A5_2 --> A14_2
    A5_3 --> A14_2
    A1_2 --> A14_2
    A14_1 --> A14_2
    A13_1 --> A1_1
    A1_1 --> A1_2
    A1_1 --> A1_3
    A1_1 --> A1_4
    A1_1 --> A2_1
    A2_1 --> A2_2
    A1_3 --> A2_2
    A1_4 --> A2_2
    A1_1 --> A4_1
    A4_1 --> A4_2
    A1_1 --> A4_2
    A4_1 --> A4_3
    A1_1 --> A4_3
    A4_1 --> A3_1
    A3_1 --> A3_2
    A4_1 --> A5_1
    A5_1 --> A5_2
    A4_2 --> A5_2
    A5_1 --> A5_3
    A4_3 --> A5_3
    A4_1 --> A6_1
    A6_1 --> A6_2
    A6_2 --> A6_3
    A6_2 --> A7_1
    A7_1 --> A7_2
    A6_2 --> A8_1
    A8_1 --> A8_2
    A4_1 --> A9_1
    A4_1 --> A10_1
    A10_1 --> A10_2
    A4_2 --> A10_2
    A4_3 --> A10_2
    A4_1 --> A11_1
    A11_1 --> A12_1
    A12_1 --> A12_2
    classDef critical fill:#ffe1e1,stroke:#d33,stroke-width:3px;
    classDef zeroslack fill:#fff1dc,stroke:#e8a33d,stroke-width:2px;
    class A13_1,A1_1,A4_1,A6_1,A6_2,A6_3,A14_2,A15_3 critical;
    class A3_1,A3_2,A7_1,A7_2,A8_1,A8_2 zeroslack;
```

**PERT notes (activity durations and dependencies):**  
Week 1 sets up the repository and project skeletons (WBS-1.1) while requirements work (WBS-2.1) starts in parallel. The authentication API (WBS-4.1) is the gateway for all features. From week 3 the network fans out into three parallel streams — backend APIs, web screens and mobile screens — plus an AI stream that starts once the listing API (WBS-6.1) exists. Durations were derived from the effort estimates and the members' allocation (effort ÷ allocated FTE, rounded to whole weeks). All feature streams converge on integration and end-to-end testing (WBS-3.3) in week 8, followed by final documentation and demo preparation (WBS-2.3) in week 9. Cloud deployment (WBS-1.3) runs in weeks 7–8 so that the deployed system is used during testing.

### 5.2 Critical Path and Total Project Duration

**Critical path (in activity order):**  
`WBS-1.1 → WBS-4.1 → WBS-6.1 → WBS-9.1 → WBS-9.2 → WBS-9.3 → WBS-3.3 → WBS-2.3`

| Critical-path activity ID | Duration (weeks) | Reason it is critical |
|---|---|---|
| WBS-1.1 | 1 | Every development activity needs the repository and skeletons. |
| WBS-4.1 | 1 | All feature APIs and client screens require authentication and roles. |
| WBS-6.1 | 1 | Participation, search, clubs and AI features all operate on listings. |
| WBS-9.1 | 1 | Notifications, message board and ratings depend on participation records. |
| WBS-9.2 | 1 | Participation screens display notifications and trigger push messages. |
| WBS-9.3 | 2 | Longest client activity feeding integration testing; no slack before week 8. |
| WBS-3.3 | 1 | Codebase can only be frozen after all features are tested together. |
| WBS-2.3 | 1 | Final step before the demo and presentation deadlines. |

**Total project schedule:** **9 weeks**, from **2026-10-26** to **2026-12-28** (presentation day).

**Critical-path explanation:**  
Earliest and latest start times were calculated for every activity from the PERT network (forward and backward pass). The longest path from Start to Finish is 9 weeks; it runs through the core participation flow shown above, so any delay in these activities directly delays the codebase and demo dates. Because the plan is compressed into 9 weeks, three parallel chains also have zero slack: clubs (WBS-7.1 → WBS-7.2), the message board (WBS-10.1 → WBS-10.2) and ratings (WBS-11.1 → WBS-11.2). These are monitored as critical as well. Moving the listing forms into the no-class week (week 4) gave the web and mobile client chains one to two weeks of slack. Activities with slack (in weeks): WBS-1.2 (4), WBS-1.3 (1), WBS-2.1 (2), WBS-2.2 (2), WBS-3.1 (4), WBS-3.2 (1), WBS-4.2 (4), WBS-4.3 (2), WBS-4.4 (2), WBS-5.1 (3), WBS-5.2 (2), WBS-6.2 (1), WBS-6.3 (1), WBS-8.1 (1), WBS-8.2 (1), WBS-8.3 (1), WBS-12.1 (1), WBS-13.1 (2), WBS-13.2 (2), WBS-14.1 (1), WBS-15.1 (1), WBS-15.2 (1). If a critical activity slips, the plan is to move a member from an activity with slack (e.g. the AI or documentation stream) to it.

### 5.3 Gantt Chart — Project Timeline

```mermaid
gantt
    title GetIn — Project Plan (2026-10-26 to 2026-12-28)
    dateFormat YYYY-MM-DD
    axisFormat %d %b

    section Setup, DevOps & deployment
    WBS-1.1 Repository & project skeletons :crit, a13_1, 2026-10-26, 7d
    WBS-1.2 CI pipeline :a13_2, 2026-11-02, 7d
    WBS-1.3 Cloud deployment :a13_3, 2026-12-07, 14d

    section Documentation
    WBS-2.1 Requirements specification & analysis :a15_1, 2026-10-26, 28d
    WBS-2.2 Software design :a15_2, 2026-11-23, 14d
    WBS-2.3 Test report, user docs & demo preparation :crit, a15_3, 2026-12-21, 7d

    section Backend
    WBS-4.1 Auth & user data model API :crit, a1_1, 2026-11-02, 7d
    WBS-4.2 Profile & interests API :a1_2, 2026-11-09, 7d
    WBS-5.1 School email verification service :a2_1, 2026-11-09, 7d
    WBS-6.1 Listing CRUD API :crit, a4_1, 2026-11-09, 7d
    WBS-7.1 Club & organization API :a3_1, 2026-11-16, 14d
    WBS-8.1 Search, filter & distance API :a5_1, 2026-11-16, 7d
    WBS-9.1 Participation & waitlist logic :crit, a6_1, 2026-11-16, 7d
    WBS-9.2 Notification service (in-app & push) :crit, a6_2, 2026-11-23, 7d
    WBS-10.1 Message board API :a7_1, 2026-11-30, 7d
    WBS-11.1 Ratings & trust score logic :a8_1, 2026-11-30, 7d
    WBS-15.1 Admin & moderation API :a12_1, 2026-11-30, 7d

    section Web client
    WBS-4.3 Web auth & profile screens :a1_3, 2026-11-09, 14d
    WBS-6.2 Web listing form with map picker :a4_2, 2026-11-16, 7d
    WBS-7.2 Club pages & management UI (web) :a3_2, 2026-11-30, 14d
    WBS-8.2 Web discovery page with map :a5_2, 2026-11-23, 14d
    WBS-15.2 Admin panel (web) :a12_2, 2026-12-07, 7d

    section Mobile client
    WBS-4.4 Mobile auth & profile screens :a1_4, 2026-11-09, 14d
    WBS-6.3 Mobile listing form :a4_3, 2026-11-16, 7d
    WBS-8.3 Mobile discovery with map & location :a5_3, 2026-11-23, 14d

    section Shared web & mobile UI
    WBS-5.2 Verification UI (web & mobile) :a2_2, 2026-11-23, 7d
    WBS-9.3 Participation & notification UI :crit, a6_3, 2026-11-30, 14d
    WBS-10.2 Message board UI :a7_2, 2026-12-07, 7d
    WBS-11.2 Rating UI (web & mobile) :a8_2, 2026-12-07, 7d
    WBS-13.2 Natural-language input UI :a10_2, 2026-12-07, 7d

    section AI
    WBS-12.1 Recommendation engine :a9_1, 2026-11-16, 14d
    WBS-14.1 Content moderation service :a11_1, 2026-11-16, 7d
    WBS-13.1 Natural-language listing extraction :a10_1, 2026-11-30, 7d

    section Testing
    WBS-3.1 Test strategy & test-first test cases :a14_1, 2026-11-02, 14d
    WBS-3.2 AI evaluation :a14_3, 2026-12-07, 7d
    WBS-3.3 Integration, end-to-end testing & bug fixing :crit, a14_2, 2026-12-14, 7d

    section Course deadlines
    No classes (higher availability) :done, 2026-11-16, 5d
    Requirement Specification :milestone, 2026-11-02, 0d
    Requirement Analysis :milestone, 2026-11-23, 0d
    Software Design :milestone, 2026-12-07, 0d
    Software Test Report :milestone, 2026-12-21, 0d
    Codebase :milestone, 2026-12-25, 0d
    Demo :milestone, 2026-12-26, 0d
    Presentation :milestone, 2026-12-28, 0d
```

**Schedule consistency check:**  
- Every WBS activity in Section 2 appears with the same ID and size in Sections 3, 4.2, 5.1 and 5.3, and every task in Section 1.3 has at least one WBS activity.
- All dependencies in the PERT chart are respected by the Gantt dates: no activity starts before all of its predecessors have finished.
- Total human effort (20.42 man-weeks) is below the available capacity (29 man-weeks), and the weekly load table in Section 4.2 compares each member's load with the capacity of each week, including the higher capacity of week 4. The AI Agent's share appears in Sections 3 and 4.2 and is not counted against team capacity.
- Document deadlines are covered by documentation activities: WBS-2.1 ends before the Requirement Analysis deadline (2026-11-23), WBS-2.2 before the Software Design deadline (2026-12-07), and WBS-3.3 and WBS-2.3 before the Software Test Report, Codebase and Demo deadlines.
- The critical path length (9 weeks) equals the planned schedule from 2026-10-26 to 2026-12-28.

---

## 6. Risks

### 6.1 Risk Impact / Probability Chart

| Risk ID | Risk description | Probability (1–5) | Impact (1–5) | Risk score (P × I) | Affected WBS activity ID(s) |
|---|---|---|---|---|---|
| R-01 | Merge conflicts and broken main branch due to parallel work by five members | 2 | 2 | 4 | WBS-1.1, WBS-1.2 |
| R-02 | Nominatim/OpenStreetMap usage limits block geocoding or map tiles | 2 | 2 | 4 | WBS-6.2, WBS-6.3, WBS-8.2, WBS-8.3 |
| R-03 | Personal data (school email, location) handled in a way that violates KVKK/GDPR principles | 2 | 4 | 8 | WBS-5.1, WBS-8.1, WBS-8.3, WBS-2.2 |
| R-04 | Push notification setup (FCM credentials, development build) takes longer than planned | 3 | 2 | 6 | WBS-9.2, WBS-9.3, WBS-1.3 |
| R-05 | Gemini API free-tier limits or policy changes interrupt AI features | 3 | 3 | 9 | WBS-13.1, WBS-14.1, WBS-3.2 |
| R-06 | Scope creep from new feature ideas during sprints | 3 | 3 | 9 | WBS-2.1, all feature activities |
| R-07 | AI-generated code introduces bugs or security issues | 3 | 3 | 9 | All implementation activities |
| R-08 | Free-tier cloud hosting (Render cold starts, Neon limits) makes the demo slow or unavailable | 3 | 4 | 12 | WBS-1.3, WBS-2.3 |
| R-09 | API contract changes break the web and mobile clients late in the project | 3 | 4 | 12 | WBS-4.1, WBS-6.1, WBS-9.1, WBS-3.3 |
| R-10 | Effort underestimated on the critical path, delaying integration and the codebase deadline | 3 | 5 | 15 | WBS-4.1, WBS-6.1, WBS-9.1, WBS-9.2, WBS-9.3, WBS-3.3 |
| R-11 | Members are unavailable because of midterms or other course deadlines | 4 | 3 | 12 | Weeks 3–7 activities |
| R-12 | Limited experience with React Native/Expo, FastAPI or LLM integration slows development | 4 | 3 | 12 | WBS-4.3, WBS-4.4, WBS-4.1, WBS-12.1, WBS-13.1 |

| Impact ↓ / Probability → | 1 (Very low) | 2 (Low) | 3 (Medium) | 4 (High) | 5 (Very high) |
|---|---|---|---|---|---|
| **1 — Very low** | — | — | — | — | — |
| **2 — Low** | — | R-01, R-02 | R-04 | — | — |
| **3 — Medium** | — | — | R-05, R-06, R-07 | R-11, R-12 | — |
| **4 — High** | — | R-03 | R-08, R-09 | — | — |
| **5 — Very high** | — | — | R-10 | — | — |

### 6.2 Risk Mitigation / Aversion Plan

| Risk ID | Related WBS activity ID(s) | Mitigation / avoidance strategy | Responsible member | Contingency if risk occurs |
|---|---|---|---|---|
| R-01 | WBS-1.1, WBS-1.2 | Branch protection, small pull requests, mandatory review and CI checks before merge. | Aleyna Polat | Revert the faulty merge; pair to resolve conflicts on the same day. |
| R-02 | WBS-6.2, WBS-6.3, WBS-8.2, WBS-8.3 | Cache geocoding results, debounce address search, follow the usage policy. | Elif Züleyha Taçyıldız | Let users pick locations directly on the map without address search. |
| R-03 | WBS-5.1, WBS-8.1, WBS-8.3, WBS-2.2 | Data minimisation in the design, location shown only to approved participants, privacy checklist in design review. | Elif Işıl Özhan | Remove or anonymise the problematic data field and document the change. |
| R-04 | WBS-9.2, WBS-9.3, WBS-1.3 | Set up the Expo development build and FCM credentials early in week 5; follow Expo documentation. | Hakan Taha Işık | Demonstrate in-app notifications only and keep push as a known limitation. |
| R-05 | WBS-13.1, WBS-14.1, WBS-3.2 | Cache responses, limit calls per user, mock the API in tests, keep the model behind one service interface. | Rojhat Baran | Switch to another free LLM API through the same interface; use the keyword fallback for moderation. |
| R-06 | WBS-2.1, all feature activities | PO keeps a prioritised backlog; new ideas go to optional scope and are only started after in-scope work is done. | Rojhat Baran | Drop optional items and re-plan the sprint in the next planning meeting. |
| R-07 | All implementation activities | Every AI output reviewed by its owner and another member; tests written before code; linters and security checks in CI. | Hakan Taha Işık | Rewrite the affected module manually and add regression tests. |
| R-08 | WBS-1.3, WBS-2.3 | Deploy early (week 7), warm up the service before the demo, keep a local Docker Compose setup ready. | Aleyna Polat | Run the demo on the local Docker Compose stack with a recorded backup video. |
| R-09 | WBS-4.1, WBS-6.1, WBS-9.1, WBS-3.3 | Agree on the OpenAPI specification before client work starts; generate typed clients; contract tests in CI. | Elif Işıl Özhan | Freeze the API in week 7; fix clients in the integration week with the whole team. |
| R-10 | WBS-4.1, WBS-6.1, WBS-9.1, WBS-9.2, WBS-9.3, WBS-3.3 | Weekly progress tracking on GitHub Projects; buffer capacity (about 22%); critical activities started as early as possible. | Elif Işıl Özhan | Move members from slack activities to the critical path; move lower-priority features to optional scope. |
| R-11 | Weeks 3–7 activities | Exam dates collected at the start; work planned around them; tasks small enough to hand over. | Elif Işıl Özhan | Re-assign tasks within the team and use the AI agent for drafts; shift activities within their slack. |
| R-12 | WBS-4.3, WBS-4.4, WBS-4.1, WBS-12.1, WBS-13.1 | Short spikes and tutorials in weeks 1–2, pairing with more experienced members, AI agent for guidance. | Elif Züleyha Taçyıldız | Simplify the affected screens or features and ask for help in team meetings. |
