import { sleep } from 'k6';
import exec from 'k6/execution';
import http from 'k6/http';
import { Counter, Trend } from 'k6/metrics';

const target = __ENV.QA07_API_URL || '';
const port = Number(target.match(/^http:\/\/127\.0\.0\.1:(\d{4,5})$/)?.[1]);
if (!Number.isInteger(port) || port < 1024 || port > 65535) {
  throw new Error('QA07_API_URL must be a literal http://127.0.0.1:<port> origin.');
}

const fixture = JSON.parse(open(__ENV.QA07_FIXTURE || ''));
const password = __ENV.QA07_FIXTURE_PASSWORD;
const mode = __ENV.QA07_MODE || 'full';
if (!['smoke', 'full'].includes(mode) || typeof password !== 'string' || password.length < 8) {
  throw new Error('Set QA07_MODE to smoke or full and supply a synthetic QA07_FIXTURE_PASSWORD.');
}
const uuid = /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/;
if (
  fixture.accounts.length !== 20 || fixture.details.length !== 1000 ||
  fixture.searches.length !== 11 ||
  fixture.details.some(item => !uuid.test(item.id)) ||
  fixture.accounts.some(account =>
    !/^nfr06-participant-\d{2}@example\.com$/.test(account.email) ||
    !uuid.test(account.id) || account.joins.length !== 25 ||
    account.joins.some(join => !uuid.test(join.id) || !['approved', 'pending'].includes(join.state)))
) {
  throw new Error('Fixture does not match the disposable NFR-06 dataset.');
}

const detailsById = new Map(fixture.details.map(item => [item.id, item]));
const approvedListings = new Set(); // k6 gives each VU its own JavaScript runtime.
const vus = mode === 'smoke' ? 2 : 20;
const iterations = mode === 'smoke' ? 4 : 50;
const attempts = new Trend('nfr06_attempt_ms', true);
const starts = new Counter('nfr06_request_started');
const assertions = new Counter('nfr06_assertion_failed');

export const options = {
  scenarios: {
    benchmark: { executor: 'per-vu-iterations', vus, iterations, maxDuration: '3m' },
  },
  maxRedirects: 0,
  setupTimeout: '90s',
  systemTags: ['name', 'method', 'status', 'scenario', 'error_code', 'expected_response'],
  thresholds: {
    nfr06_request_started: [`count==${vus * (2 * iterations + iterations / 2)}`],
    nfr06_assertion_failed: ['count==0'],
  },
};

function request(method, path, name, token, body) {
  const headers = { Accept: 'application/json' };
  if (token) headers.Authorization = `Bearer ${token}`;
  if (body !== null) headers['Content-Type'] = 'application/json';
  return http.request(method, `${target}${path}`, body, {
    headers, tags: { name }, timeout: '5s', redirects: 0,
  });
}

function decoded(response) {
  try {
    return response.json();
  } catch {
    return null;
  }
}

function searchMatches(body, expected) {
  return body?.page === expected.page &&
    body.pageSize === expected.pageSize && body.totalItems === expected.total &&
    Array.isArray(body.items) && body.items.length === expected.ids.length &&
    body.items.every((item, index) =>
      item?.id === expected.ids[index] && ['open', 'full'].includes(item.status));
}

function detailMatches(body, expected, approved = false) {
  const location = body?.exactLocation;
  const locationMatches = approved
    ? location?.lat === expected.location.lat && location.lng === expected.location.lng &&
      location.address === expected.location.address
    : location === null;
  return body?.id === expected.id &&
    body.title === expected.title && body.status === expected.status &&
    body.publicArea?.district === expected.district && body.capacity === expected.capacity &&
    locationMatches;
}

function joinMatches(body, expected, account, message) {
  return uuid.test(body?.id ?? '') &&
    body.listing?.id === expected.id && body.applicant?.id === account.id &&
    body.status === expected.state && body.message === message;
}

export function setup() {
  // Verify the loopback service owns this dataset before sending any credentials or writes.
  const expected = fixture.details[0];
  const probe = request('GET', `/api/v1/listings/${expected.id}`, 'setup fixture identity', null, null);
  if (probe.status !== 200 || !detailMatches(decoded(probe), expected)) {
    exec.test.abort(`QA07 fixture identity failed on loopback (HTTP ${probe.status}).`);
  }
  const tokens = fixture.accounts.slice(0, vus).map(account => {
    const credentials = JSON.stringify({ email: account.email, password });
    const response = request('POST', '/api/v1/auth/login', 'setup login', null, credentials);
    const body = decoded(response);
    if (response.status !== 200 || !body?.accessToken || body.user?.id !== account.id) {
      exec.test.abort(`Synthetic account login failed (HTTP ${response.status}).`);
    }
    return body.accessToken;
  });
  // Warm both reads after login. Keep setup traffic out of workload samples.
  for (let repetition = 0; repetition < 3; repetition++) {
    const search = fixture.searches[repetition];
    const detail = fixture.details[repetition];
    const found = request('GET', `/api/v1/listings?${search.query}`, 'setup warm search', tokens[0], null);
    const opened = request('GET', `/api/v1/listings/${detail.id}`, 'setup warm detail', tokens[0], null);
    if (found.status !== 200 || !searchMatches(decoded(found), search)) {
      exec.test.abort(`Warm-up search case ${repetition} failed (HTTP ${found.status}).`);
    }
    if (opened.status !== 200 || !detailMatches(decoded(opened), detail)) {
      exec.test.abort(`Warm-up detail case ${repetition} failed (HTTP ${opened.status}).`);
    }
  }
  return tokens;
}

function measure(operation, expectedStatus, method, path, token, payload, matches) {
  const vu = String(exec.vu.idInTest);
  starts.add(1, { operation, vu });
  const start = Date.now();
  const response = request(method, path, operation, token, payload);
  const duration = Date.now() - start;
  const passed = response.status === expectedStatus && matches(decoded(response));
  let outcome = 'success';
  if (!passed) {
    if (response.status === 0) {
      outcome = response.error_code === 1050 ? 'timeout' : 'transport_error';
    } else {
      outcome = response.status === expectedStatus ? 'body_mismatch' : 'unexpected_status';
    }
  }
  attempts.add(duration, {
    operation, vu, status: String(response.status), outcome,
    within_500: passed && duration <= 500 ? 'yes' : 'no',
  });
  assertions.add(passed ? 0 : 1, { operation });
  if (!passed) {
    console.error(`${operation} VU ${vu} iteration ${exec.vu.iterationInScenario}: ${outcome}, status=${response.status}, k6_error=${response.error_code || 0}`);
  }
  return passed;
}

export default function (tokens) {
  const index = exec.vu.idInTest - 1;
  const iteration = exec.vu.iterationInScenario;
  const account = fixture.accounts[index];
  const token = tokens[index];
  // Repeat common queries more often than filtered, secondary-page and no-match queries.
  const queryMix = [0, 0, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10];
  const search = fixture.searches[queryMix[(iteration + index * 3) % queryMix.length]];
  const detailIndex = iteration % 3 === 0
    ? (iteration + index) % 16
    : (iteration * 31 + index * 53) % fixture.details.length;
  const detail = mode === 'smoke' && iteration === 1
    ? detailsById.get(account.joins[0].id)
    : fixture.details[detailIndex];

  measure('search', 200, 'GET', `/api/v1/listings?${search.query}`, token, null,
    body => searchMatches(body, search));
  measure('detail', 200, 'GET', `/api/v1/listings/${detail.id}`, token, null,
    body => detailMatches(body, detail, approvedListings.has(detail.id)));
  if (iteration % 2 === 0) {
    const join = account.joins[iteration / 2];
    const message = 'Synthetic benchmark request';
    const joined = measure('join', 201, 'POST', `/api/v1/listings/${join.id}/join-requests`, token,
      JSON.stringify({ message }), body => joinMatches(body, join, account, message));
    if (joined && join.state === 'approved') approvedListings.add(join.id);
  }
  sleep(0.15);
}
