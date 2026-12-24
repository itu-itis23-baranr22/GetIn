# GetIn

**Live demo:** https://get-in-orpin.vercel.app · **API docs:** https://getin-api.onrender.com/docs

> The API runs on Render's free tier and sleeps when idle; the first request can take up to a minute.

**Find people. Share experiences. Get involved.**

GetIn is a web and mobile platform that connects people through shared activities and interests. It helps users find companions for activities, organize events, join communities, and build meaningful social connections.

Whether it's hiking, playing sports, attending a campus event, or exploring a new hobby, GetIn makes it easier to find people with similar interests.

## Project Overview

GetIn allows users to create activity listings, discover nearby events, request participation, and communicate with other participants.

The platform also supports universities and student clubs through verified student accounts and official organization events.

AI-powered features enhance the experience through personalized activity recommendations, natural-language listing creation, and content moderation.

## Key Features

### User & Activity Management
- User registration, authentication, and role-based authorization
- User profiles with interests and experience levels
- Activity creation, editing, and cancellation
- Activity discovery through search, filters, and interactive maps
- Participation requests, organizer approval, and waitlist management
- In-app and mobile push notifications

### Community & Trust
- University email verification
- Verified student badges and university-restricted activities
- University and student club accounts
- Activity-specific message boards
- Participant ratings and trust scores
- Administrative and moderation tools

### AI-Powered Features
- **Personalized Recommendations:** Suggesting relevant activities based on user interests and participation history
- **Natural-Language Listing Creation:** Converting simple text descriptions into structured activity listings
- **Content Moderation:** Detecting potentially inappropriate content and forwarding flagged items for human review

### Cross-Platform Support
- Responsive web application
- Android and iOS mobile applications
- Shared REST API for web and mobile clients

## Technology Stack

| Component | Technologies |
|---|---|
| Backend | Python, FastAPI, SQLAlchemy, JWT |
| Database | PostgreSQL, Neon |
| Web Frontend | React, TypeScript, Vite, Tailwind CSS, shadcn/ui |
| Mobile | React Native, Expo, TypeScript |
| Maps & Location | Leaflet, OpenStreetMap, react-native-maps, Expo Location |
| AI & Machine Learning | Google Gemini API, Sentence Transformers, NumPy |
| Testing | pytest, Vitest, Jest, React Native Testing Library |
| Deployment | Docker, Render, Vercel, Expo EAS |
| CI/CD | GitHub Actions |
| Project Management | GitHub Issues, GitHub Projects |

## Project Team

| Team Member | Development Role | Management Role |
|---|---|---|
| Elif Işıl Özhan | Backend Developer | Project Manager & Scrum Master |
| Aleyna Polat | Backend Developer | DevOps & GitHub Workflow Manager |
| Elif Züleyha Taçyıldız | Web Frontend Developer | Communication, Meeting & Documentation Coordinator |
| Hakan Taha Işık | Mobile Developer | Test Manager |
| Rojhat Baran | AI/ML Engineer | Product Owner |

**AI Teammate:** An AI development assistant supports team members with code generation, code reviews, testing, debugging, documentation, and project planning. All AI-generated contributions are reviewed by the responsible team member before integration.

## Project Structure

- `backend/` — FastAPI REST API, SQLAlchemy models, Alembic migrations, AI services (Gemini moderation, embeddings, listing extraction)
- `web/` — React, TypeScript, Vite, Tailwind CSS, shadcn/ui web client
- `mobile/` — React Native / Expo mobile client (iOS & Android)
- `docs/` — Project reports, API specification ([OpenAPI](docs/api/openapi.yaml)), [User Guide](docs/user-guide.md), [Demo Script](docs/demo-script.md), [Deployment Guide](docs/deployment.md), [AI Evaluation](docs/ai-evaluation.md), meeting minutes, and effort log
- `tests/` — Gherkin feature specs, backend pytest suite, E2E smoke/API/Playwright suites, and k6 load tests

## Development Workflow

The project follows a collaborative development process using GitHub.

- Features and tasks are tracked using GitHub Issues and Projects.
- Team members work on separate branches and contribute through pull requests.
- Pull requests are reviewed before merging.
- Automated tests are integrated into the development workflow.
- Project documents are maintained and versioned through GitHub Releases.
- Customer requests are tracked using the `customer-requests` label.

## Project Milestones

| Deliverable | Deadline |
|---|---|
| Project Charter | 11 October 2026 |
| Project Plan | 19 October 2026 |
| Requirements Specification | 2 November 2026 |
| Requirements Analysis | 23 November 2026 |
| Software Design | 7 December 2026 |
| Software Test | 21 December 2026 |
| Code Freeze | 25 December 2026 |
| Final Demo | 25 December 2026 (17:00 Istanbul) |
| Final Presentation | 28 December 2026 |

## Project Status

**Deployed (Pre-Demo Release)**

GetIn is live on Vercel, Render, and Neon, and is being finalized for the 25 December 2026 final demo as a collaborative software engineering project at Istanbul Technical University.

## Repository

[GetIn – GitHub Repository](https://github.com/itu-itis23-baranr22/GetIn)
