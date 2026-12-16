# GetIn API contract

`openapi.yaml` is the OpenAPI 3.1 contract between the backend, the web client and the mobile
client (WBS-1.2, #20). Every endpoint is served under `/api/v1`, except the health checks
`/health` and `/health/db`.

## Lint

```bash
npx @redocly/cli lint docs/api/openapi.yaml
```

## Mock server (Prism)

Prism serves the paths in `openapi.yaml` from the root and ignores the `/api/v1` part of
`servers`, so a request to `/api/v1/categories` would get 404. The web and mobile clients always
add `/api/v1` themselves. `mock.mjs` therefore writes a temporary copy of the contract in which
every path except `/health` and `/health/db` starts with `/api/v1`, and starts Prism with that
copy. `openapi.yaml` itself is not changed.

```bash
node docs/api/mock.mjs                  # listens on 127.0.0.1:4010
node docs/api/mock.mjs --host 0.0.0.0   # reachable from a phone on the same network
node docs/api/mock.mjs --port 4011      # another port
```

Prism is downloaded by `npx` the first time (`@stoplight/prism-cli@5.14.2`, the last version
that runs on Node 18–22). On start the script prints the address it listens on and the values to
use below. Stop it with Ctrl+C; the temporary copy is deleted.

### Pointing the clients at the mock

Set the base address **without** `/api/v1`; the clients add the prefix.

| Client | Variable | Value |
|---|---|---|
| Web (`web/`) | `VITE_API_URL` | `http://127.0.0.1:4010` |
| Mobile, iOS simulator | `EXPO_PUBLIC_API_URL` | `http://127.0.0.1:4010` |
| Mobile, Android emulator | `EXPO_PUBLIC_API_URL` | `http://10.0.2.2:4010` |
| Mobile, phone (Expo Go) | `EXPO_PUBLIC_API_URL` | `http://<computer's LAN IP>:4010`, with the mock started with `--host 0.0.0.0` |

```bash
cd web && VITE_API_URL=http://127.0.0.1:4010 npm run dev
cd mobile && EXPO_PUBLIC_API_URL=http://10.0.2.2:4010 npm start
```

Prism answers with the examples in the contract (or generated data when an operation has none)
and validates requests against the contract. It keeps no state: a created listing does not appear
in a later list.
