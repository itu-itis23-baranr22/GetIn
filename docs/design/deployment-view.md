# Software Design Report — Deployment View

*Section owner: Aleyna Polat (WBS-2.3; implemented in WBS-1.3 CI and WBS-1.4 cloud deployment).
To be merged into the Software Design Report.*

## 1. Deployment diagram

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
        Mail["Email provider<br/>(chosen in WBS-1.4)"]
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

## 2. Nodes

| Node | Technology | Hosting | Responsibility |
|---|---|---|---|
| Web client | React, TypeScript, Vite | Vercel (static files on a CDN) | All web screens. Calls the API with the URL in `VITE_API_URL`. |
| Mobile client | React Native, Expo | Users' phones; builds with Expo EAS | Mobile screens, device location, push token registration. |
| Backend API | Python 3.12, FastAPI, SQLAlchemy, Alembic | Render web service built from `backend/Dockerfile` | REST API `/api/v1`, business rules, authentication (JWT), calls to external services. Stateless: any instance can serve any request. |
| Database | PostgreSQL 16 with pgvector | Neon | All persistent data (see *Database Schema*). Connection over TLS (`sslmode=require`). |
| AI services | Google Gemini API | Google | Content moderation (FR-44), natural-language listing extraction (FR-41), embeddings for recommendations (FR-39). Behind service interfaces with fallbacks (NFR-11). |
| Email | Transactional email API (provider chosen in WBS-1.4) | Provider | School verification and password reset links. Behind the `EmailSender` interface; locally the links are written to the log. |
| Push | Expo Push Service | Expo | Delivers push notifications to Android (FCM) and iOS (APNs). |
| Maps | OpenStreetMap tiles | OSM | Map display on both clients. The backend derives the public area of a listing itself, without calling a geocoder. |

## 3. Environments

| Environment | How it runs | Database | Purpose |
|---|---|---|---|
| Local development | `docker compose up` starts `db` (postgres:16-alpine), `backend` (port 8000, hot reload) and `web` (port 5173, Node 22). The mobile app runs with `npx expo start` against the computer's LAN address. | Local container; migrations run when the backend container starts. | Daily development. |
| CI | GitHub Actions on every pull request to `develop`/`main` and every push to them: backend (ruff + pytest), web (ESLint, Vitest, build), mobile (lint + tests once the Expo project exists). | Tests use in-memory SQLite; no secrets needed. | Keep `develop` working (R-01, R-09). |
| Production | Render (API), Vercel (web), Neon (DB), EAS (Android build). Deployed from `main`. | Neon | Demo and end-to-end testing (WBS-3.3). |

## 4. Release flow

1. A developer opens a pull request from a `feature/…`, `fix/…` or `chore/…` branch to `develop`.
   CI runs; the PR is reviewed and merged only when CI is green (team rule; the repository has
   no branch protection).
2. At the end of a sprint, `develop` is merged into `main`.
3. Render and Vercel deploy `main` automatically through their GitHub integrations; they do
   not depend on GitHub Actions minutes. Vercel also builds a preview for each pull request.
4. The backend container runs `alembic upgrade head` before it starts serving, so the
   database schema always matches the deployed code. Migrations are additive where possible,
   so the previous version keeps working during the switch.
5. Android builds are produced with EAS from `main` and installed on the demo devices.

## 5. Configuration and secrets

Secrets are set in the dashboards of Render and Vercel (and as EAS secrets), never committed.
`.env.example` lists the variables for local development.

| Variable | Used by | Notes |
|---|---|---|
| `DATABASE_URL` | API | Neon connection string; `postgres://` is converted to the psycopg driver automatically. |
| `ENVIRONMENT` | API | `production` makes the API refuse to start with the default `JWT_SECRET` or `EMAIL_HASH_KEY` (NFR-04). |
| `JWT_SECRET` | API | At least 32 random bytes. |
| `EMAIL_HASH_KEY` | API | Key of the address hashes (FR-56). Must never change after go-live, otherwise banned and verified addresses are no longer recognised. |
| `CORS_ORIGINS` | API | The Vercel domain(s); the mobile app is not subject to CORS. |
| `FRONTEND_URL` | API | Base URL of the links in emails (`/verify-student`, `/reset-password`). |
| `GEMINI_API_KEY` and model settings | API | Without a key, moderation uses the keyword list and recommendations the category fallback. |
| Email provider key | API | Added with the provider in WBS-1.4. |
| `VITE_API_URL` | Web (build time) | Public URL of the API. |
| `EXPO_PUBLIC_API_URL` | Mobile (build time) | Public URL of the API. |

## 6. Design decisions and constraints

| Topic | Decision | Related risk / requirement |
|---|---|---|
| Container image | The production command runs uvicorn without `--reload` on the port given by Render (`$PORT`); the development command in `docker-compose.yml` keeps hot reload. | WBS-1.4 |
| Memory (512 MB) | No local ML model in the API process; embeddings come from the Gemini API and are computed when a listing is saved, not per request. | R-06 |
| Cold starts | The free Render service sleeps after a period without traffic, and the first request then takes longer. Before the demo the service is woken up, and a free external uptime check can call `GET /health` regularly during demo days. | R-11, NFR performance |
| Time-based rules | Waitlist offers expire and pending requests expire at the start time. These changes are applied whenever a listing is used, and `refresh_due_listings()` processes the remaining ones. It is triggered periodically by an in-process task while the API runs (added with notifications, #42), so a sleeping instance catches up when it wakes. A separate cron service is not needed. | FR-25, US-18-S7 |
| Concurrency | Capacity rules use row locks in PostgreSQL (`SELECT … FOR UPDATE`), so several API instances can run without double-booking a place. | FR-24, NFR-12 |
| External service failures | Gemini, email and push are called behind interfaces with timeouts; a failure is logged and does not fail the user's main action (keyword fallback, "request a new link"). | NFR-11, R-07 |
| Transport security | All public endpoints use HTTPS (provided by Render and Vercel); the database connection uses TLS. | NFR-04 |
| Health checks | `GET /health` (process) and `GET /health/db` (database, 503 if unreachable) are used by Render's health check and by monitoring. | WBS-1.4 |
| CI minutes | The repository is private, so GitHub Actions minutes are billed to the owner's account. Deployments do not depend on Actions (point 3 of the release flow). | WBS-1.3 |
