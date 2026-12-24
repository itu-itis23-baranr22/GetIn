# NFR-06 local API benchmark

NFR-06 requires at least 95% of requests to respond within 500 ms on a warmed deployment with 1,000 listings and 20 simultaneous users. This benchmark measures a local PostgreSQL 16 and FastAPI baseline. Record deployment acceptance separately. [Requirement](https://github.com/itu-itis23-baranr22/GetIn/blob/cee7c1a/docs/RequirementsSpec.md#L307)

## Prepare a disposable run

Use Python 3.12, a local Docker Desktop Unix socket, and k6 (QA07 used v2.4.0). Run from a fresh checkout without application `.env` files. Use a new container, API process and run directory for smoke and for each full repeat. Use the same seed and UTC anchor for all runs in one measurement series. Pick an anchor whose seeded dates are in the future. Keep outputs in a QA evidence directory outside the checkout.

```bash
qa07_run() (
  set -euo pipefail
  qa_mode="$1"
  [[ "$qa_mode" == smoke || "$qa_mode" == full ]]
  [[ ! -e .env && ! -e backend/.env ]]

  qa_run=$(mktemp -d /tmp/getin-nfr06.XXXXXX)
  qa_container="getin-nfr06-$(basename "$qa_run")"
  qa_api_pid=
  unset DOCKER_HOST DOCKER_CONTEXT PGHOST PGHOSTADDR PGPORT PGSERVICE PGSERVICEFILE
  unset HTTP_PROXY HTTPS_PROXY ALL_PROXY http_proxy https_proxy all_proxy
  unset K6_HTTP_DEBUG K6_OUT K6_CLOUD_TOKEN
  qa_socket=$(docker context inspect desktop-linux --format '{{.Endpoints.docker.Host}}')
  [[ "$qa_socket" == unix:///* && -S "${qa_socket#unix://}" ]]

  cleanup() {
    if [[ -n "$qa_api_pid" ]]; then
      kill "$qa_api_pid" 2>/dev/null || true
      wait "$qa_api_pid" 2>/dev/null || true
    fi
    docker --context desktop-linux stop "$qa_container" >/dev/null 2>&1 || true
    printf 'Evidence directory %s\n' "$qa_run"
  }
  trap cleanup EXIT
  trap 'exit 130' INT
  trap 'exit 143' TERM

  python3 -m venv "$qa_run/venv"
  "$qa_run/venv/bin/python" -m pip install -r backend/requirements-dev.txt
  export POSTGRES_PASSWORD="$(openssl rand -hex 16)"
  export QA07_FIXTURE_PASSWORD="$(openssl rand -hex 16)"
  docker --context desktop-linux run -d --rm --name "$qa_container" \
    -p 127.0.0.1::5432 -e POSTGRES_USER=qa07 -e POSTGRES_PASSWORD \
    -e POSTGRES_DB=qa07_nfr06 \
    pgvector/pgvector@sha256:e6d8e5e37ceb25639628e11ca011b90ff6f2b7beb9c2698b2575f3b0038a4c30 \
    -c cluster_name=getin-qa07-nfr06 > "$qa_run/container-id.txt"
  for ((qa_try=0; qa_try<45; qa_try++)); do
    if docker --context desktop-linux exec "$qa_container" \
      pg_isready -h 127.0.0.1 -U qa07 -d qa07_nfr06 > "$qa_run/db-ready.log" 2>&1; then
      break
    fi
    sleep 1
  done
  (( qa_try < 45 ))
  qa_binding=$(docker --context desktop-linux port "$qa_container" 5432/tcp)
  [[ "$qa_binding" =~ ^127\.0\.0\.1:[1-9][0-9]{3,4}$ ]]
  export DATABASE_URL="postgresql+psycopg://qa07:$POSTGRES_PASSWORD@$qa_binding/qa07_nfr06"
  export ENVIRONMENT=development BACKGROUND_JOBS_ENABLED=false
  export GEMINI_API_KEY='' BREVO_API_KEY='' PUSH_SENDER=logging
  export JWT_SECRET="$(openssl rand -hex 32)"

  "$qa_run/venv/bin/python" tests/perf/seed_nfr06.py --check-target > "$qa_run/database-target.json"
  (cd backend && "$qa_run/venv/bin/alembic" upgrade head &&
    "$qa_run/venv/bin/alembic" current) > "$qa_run/migration.log" 2>&1
  "$qa_run/venv/bin/python" tests/perf/seed_nfr06.py \
    --seed 2106 --anchor "$QA07_ANCHOR" --out "$qa_run/fixture.json" > "$qa_run/seed.json"

  qa_api_port=$("$qa_run/venv/bin/python" -c \
    'import socket; s=socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1])')
  (cd backend && exec "$qa_run/venv/bin/python" -m uvicorn app.main:app \
    --host 127.0.0.1 --port "$qa_api_port" --workers 1 --no-access-log) > "$qa_run/api.log" 2>&1 &
  qa_api_pid=$!
  export QA07_API_URL="http://127.0.0.1:$qa_api_port"
  export QA07_FIXTURE="$qa_run/fixture.json"
  for ((qa_try=0; qa_try<45; qa_try++)); do
    kill -0 "$qa_api_pid"
    if curl --fail --silent --max-time 2 "$QA07_API_URL/health/db" > "$qa_run/health-db.json"; then
      break
    fi
    sleep 1
  done
  (( qa_try < 45 ))

  qa_k6_status=0
  QA07_MODE="$qa_mode" K6_NO_USAGE_REPORT=true \
    k6 run --out "json=$qa_run/k6.jsonl" tests/perf/nfr06.js > "$qa_run/k6.log" 2>&1 ||
    qa_k6_status=$?
  printf '%s\n' "$qa_k6_status" > "$qa_run/k6-exit.txt"
  exit "$qa_k6_status"
)

export QA07_ANCHOR="$(date -u +%Y-%m-%dT00:00:00+00:00)"
qa07_run smoke
# After smoke succeeds, run the full workload three times with the same anchor.
# qa07_run full && qa07_run full && qa07_run full
```

The seed requires PostgreSQL 16 at a literal loopback address, the dedicated database and user, and the benchmark cluster marker. It refuses a database with existing users, listings or join requests. The pinned image matches the QA07 benchmark. Each invocation waits for database and API readiness and cleans up its container and API process on exit. The k6 runner verifies a fixture listing before authenticating and rejects redirect responses. Use the loopback API backed by the container created above.

## Workload and evidence

- The seed creates 850 open and 150 full, publicly discoverable future listings. Full listings include the organizer plus enough historical approvals to fill capacity. The verification query records counts by status, district, category and cost, checks capacities, and verifies that none of the 20 benchmark participants already owns an activity or has a join request.
- Each full run schedules 20 VUs and 50 iterations per VU. Every iteration issues one search and one detail request. Every second iteration also issues a join request. Each account uses 25 different listings, including 8 approval-required listings. Targets are disjoint across accounts, leaving competition for the same listing outside this baseline. Search exercises popular feeds, category, page, keyword, geo/free and empty-result cases. Smoke uses two VUs and four iterations per VU. It revisits each account’s first join target to exercise the location privacy assertion for approved and pending requests.
- Setup authenticates the benchmark accounts and warms read routes. Analyze `nfr06_attempt_ms` and `nfr06_request_started` instead of the all-traffic HTTP totals. Confirm matching start and completion counts by operation before accepting a run. The timed duration is client wall time from dispatch to response return, before assertion evaluation. Responses count toward the 500 ms requirement only if the expected HTTP status and fixture-based body checks pass. Report latencies over all completed attempts and include failures in the denominator. Throughput uses the measured window from first workload start to last workload completion. Preserve status 0 as a transport outcome and identify timeouts separately.
- Preserve each run's raw k6 stream, exit status, seed verification, migration and API logs. Use start and completion samples with their VU tags to derive observed concurrency alongside k6's sampled `vus` gauge. Record source SHA, migration revision, PostgreSQL/pgvector and k6 versions, CPU/RAM and worker count. Store a SHA-256 manifest alongside the evidence. Keep credentials out of evidence and source control.
