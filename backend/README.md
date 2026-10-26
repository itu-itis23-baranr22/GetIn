# GetIn Backend

FastAPI service that provides the REST API for the GetIn web and mobile clients.

## Structure

```
backend/
├── app/
│   ├── main.py            # FastAPI app factory, middleware, router registration
│   ├── core/              # Settings (config.py) and database session (database.py)
│   ├── api/routers/       # HTTP endpoints, one module per feature
│   ├── schemas/           # Pydantic request/response models
│   ├── services/          # Business logic
│   ├── repositories/      # Database access
│   └── models/            # SQLAlchemy ORM models
├── tests/                 # pytest tests (SQLite in-memory, no PostgreSQL needed)
├── requirements.txt       # Runtime dependencies
├── requirements-dev.txt   # + test and lint tools
└── Dockerfile
```

A request flows **router → service → repository → model**. Routers only handle HTTP concerns,
services hold the business rules, repositories are the only layer that talks to the database.

## Run locally

Requires Python 3.12+ and a PostgreSQL database (the Docker Compose setup in the repository root
starts one).

```bash
cd backend
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env               # then edit DATABASE_URL if needed
uvicorn app.main:app --reload
```

- API: http://localhost:8000
- Interactive docs (Swagger): http://localhost:8000/docs
- Health checks: `GET /health` (API is running), `GET /health/db` (database is reachable)

## Tests and linting

```bash
pytest
ruff check .
```

Tests replace the database with an in-memory SQLite database, so they run without PostgreSQL.
Following the test-first approach, write the tests for a user story before implementing it.

## Docker

```bash
docker build -t getin-backend .
docker run -p 8000:8000 --env-file .env getin-backend
```

The container listens on `$PORT` (set by Render) or 8000 by default.
