# Project Charter: GetIn

## 1. Project Purpose and Objectives
GetIn is a web and mobile platform that helps people find company for activities they don't want to do alone. A user posts an activity listing (e.g. a Saturday hike in Belgrad Forest for 6 people), others discover it and request to join, and the organizer manages participants. Universities and student clubs can also join as organizations and publish official club events, while school email verification creates a trusted network among students. Participants coordinate through an activity message board and rate each other afterwards, building a trust score. AI features recommend relevant activities, let users create listings by simply describing them in natural language, and automatically moderate inappropriate content.

## 2. Stakeholders & Roles
* **Product Owner:** Rojhat Baran
* **Software Engineering Team:**
    * Elif Işıl Özhan : Backend Developer / Project Manager & Scrum Master
    * Aleyna Polat : Backend Developer / DevOps & GitHub Workflow Manager (repository, CI, cloud deployment)
    * Elif Züleyha Taçyıldız : Web Frontend Developer / Communication, Meeting & Documentation Coordinator
    * Hakan Taha Işık : Mobile Developer / Test Manager (test-first process)
    * Rojhat Baran : AI/ML Engineer / Product Owner (product backlog & requirements)
    * AI Agent : AI Teammate & Development Assistant, available to all members (code generation and review, writing tests, debugging, drafting documentation and reports, backlog refinement and meeting summaries); every output is reviewed by the responsible team member before it is merged or submitted
* **GH Repo/Project URL:** {https://github.com/itu-itis23-baranr22/GetIn}

## 3. Project Scope
### Project domain
Social networking for leisure, sports, outdoor and campus activities. Possible customers are universities (student affairs offices), student clubs, social and outdoor startups, and municipal youth and sports departments. Key users are participants looking for activity partners, organizers, club administrators and moderators.

### In-Scope
* **User Management, Authentication & Authorization:** registration and login with JWT, role-based access control (participant, organizer, club administrator, moderator), profile with interests and experience levels
* **School Email Verification:** verifying students through their university email address (e.g. @itu.edu.tr), showing a "verified student" badge and allowing activities to be restricted to verified students or to a specific university
* **Organization & Club Management:** university and student club accounts with club administrators, official club events, and club member lists
* **Activity Listing Management:** creating, editing and cancelling listings with category, date/time, location on a map, capacity, difficulty level, participation requirements and cost information (free or estimated cost per person)
* **Discovery & Search:** browsing and filtering listings by category, date, difficulty and distance, with a map view of nearby activities
* **Participation Management:** join requests, organizer approval/rejection, capacity control, waitlist with automatic promotion when a spot opens, and notifications for these events (in-app on web and mobile, push notifications on mobile)
* **Activity Message Board:** a message board for each activity, available only to approved participants
* **Ratings & Trust Score:** post-activity mutual ratings, trust score calculation and penalties for last-minute cancellations
* **Mobile Application:** Android and iOS app for participants and organizers, covering discovery with a map and the user's current location, listing creation, joining activities, the message board, ratings and push notifications (e.g. join request approved, new message, activity reminder); club management and the admin panel remain web-only
* **Personalized Recommendations (AI):** recommending activities based on a user's interests and participation history
* **Natural-Language Listing Creation (AI):** turning a free-text description into a pre-filled listing form
* **Content Moderation (AI):** automatically flagging inappropriate listings and messages
* **Admin & Moderation Panel:** reviewing user reports and flagged content, suspending users and removing listings

### Out-of-Scope
* In-app payments, ticket sales and payment processing (paid activities can be listed, but payment is handled outside the app, e.g. on-site)
* Voice and video calls
* Corporate accounts for companies and commercial event organizers
* Identity verification with official government IDs

## 4. Technology Stack

### Backend Stack
* Python & FastAPI (service-based design with REST APIs shared by the web and mobile clients)
* PostgreSQL
* SQLAlchemy (database access from Python)
* JWT authentication & role-based authorization
* pytest (test-first development)
* Docker & Docker Compose

### Frontend Stack
**Web**
* React with TypeScript (Vite)
* Tailwind CSS & shadcn/ui
* React Router
* Leaflet with OpenStreetMap (maps)
* Vitest (tests)

**Mobile**
* React Native with Expo (TypeScript), a single codebase for Android and iOS
* Expo Router (navigation)
* react-native-maps & Expo Location (map view and nearby activities)
* Expo Notifications (receiving push notifications)
* Jest & React Native Testing Library (tests)

### AI Stack
* **Natural-language listing creation:** Google Gemini API (Flash model, free tier via Google AI Studio), called from the FastAPI backend with the google-genai Python SDK. The model returns structured JSON matching a Pydantic schema (title, category, date/time, location, capacity, difficulty, cost). The current date is included in the prompt so that relative expressions such as "this Saturday" are resolved correctly. The backend validates the output and the user reviews the pre-filled form before publishing.
* **Content moderation:** the same Gemini model classifies listings and messages as *safe*, *spam*, *harassment/hate*, *sexual content* or *dangerous activity*, returning a label and a short reason. Flagged content is sent to the moderation panel for human review instead of being deleted automatically. A keyword blocklist is used as a fallback when the API is unavailable or its free-tier limit is reached.
* **Personalized recommendations:** sentence-transformers with a multilingual model supporting Turkish and English (paraphrase-multilingual-MiniLM-L12-v2) converts listing titles, descriptions and categories into embeddings, stored in PostgreSQL. A user's interest vector is built from the interests chosen at sign-up (cold start) and the activities they have joined. Upcoming listings are ranked by cosine similarity (NumPy) after filtering by date, distance and available capacity.
* **Evaluation & testing:** a small labeled test set (sample listing descriptions and messages) is used to measure extraction accuracy and moderation precision; LLM calls are mocked in unit tests.

### Cloud & External Services
* **Render:** hosting the FastAPI backend as a Docker container
* **Neon:** managed PostgreSQL database
* **Vercel:** hosting the React web frontend
* **Expo / EAS Build:** building and distributing the Android and iOS mobile app
* **Expo Push Notification Service:** sending push notifications from the backend to mobile devices, delivered through Firebase Cloud Messaging (Android) and Apple Push Notification service (iOS)
* **Google AI Studio (Gemini API):** LLM service for the AI features
* **SMTP email service (e.g. Brevo free tier):** sending school email verification links
* **OpenStreetMap (tiles & Nominatim geocoding):** maps and address search
* **GitHub:** repository, GitHub Projects (sprint board) and GitHub Actions (CI: automated tests on every pull request)

## 5. Project Milestones
| Deliverable                       | Deadline          |
|---                                |---                |
| Project Charter                   | 11.10.2026 23:59  |
| Project Plan                      | 19.10.2026 23:59  |
| Requirement Specification Report  | 02.11.2026 23:59  |
| Requirement Analysis Report       | 23.11.2026 23:59  |
| Software Design Report            | 07.12.2026 23:59  |
| Software Test Report              | 21.12.2026 23:59  |
| Codebase                          | 25.12.2026 23:59  |
| Demo                              | 26.12.2026 23:59  |
| Presentation                      | 28.12.2026 23:59  |
