# Mobile API fixtures

These fixtures and the TypeScript wire types in `src/api/types.ts` are **provisional**.
Issue #20 (WBS-1.2) tracks the shared contract and mock server. Issue #27 will
use these examples for the mobile auth and profile flows.

## Sources

- Backend baseline: `develop` at `50c69441cef24e0a086a96cff70e1979f52c7be0`.
  Auth and profile shapes come from `backend/app/schemas/{auth,user}.py` and
  the corresponding routers. Problem details and status codes come from
  `backend/app/core/errors.py`, `backend/app/api/deps.py`, and the auth,
  password reset, profile, ban and moderation services.
- Category shape: `backend/app/api/routers/categories.py` and
  `backend/app/schemas/listing.py`. The Hiking item uses the seeded value from
  `backend/alembic/versions/0002_listings.py` and the UUID from
  `backend/app/models/category.py`. The fixture contains one representative item.
- OpenAPI draft: PR #62, `891002fa8a0a1e38cf3a6c1573b8050b33f68587`,
  `docs/api/openapi.yaml`. YAML parsing fails at lines 3979 and 3995.
  Auth, profiles, categories and errors here were modeled from backend source.

## Using the fixtures

Import the endpoint scenario into a Jest test and use its status, headers and
body to construct the HTTP response double. Null bodies on reset request,
reset confirmation and logout represent empty responses. Use a fake clock for
time-based scenarios and mock secure storage when adding the #27 screens.
Names, credentials, user IDs and auth tokens are fictional.

## Contract follow-up

Regenerate wire types after the team publishes a valid OpenAPI revision.
Align reset email and token validation, login password validation, and the
403 responses on protected routes. Add named examples for auth and profile
successes and their endpoint-specific problems. Outside this fixture slice,
the previous review still tracks account deletion, listing detail, notification
types and message syncing. Prism integration is pending the YAML fix and a
smoke test with the updated contract.

## Listing, participation and club scenarios

| Mobile fixture | PR #62 example | HTTP operation |
| --- | --- | --- |
| `listingDetailResponses.asApprovedParticipant` | `ListingDetailParticipant` | `GET /listings/{listingId}` → 200 |
| `listingDetailResponses.asVisitor` | `ListingDetailVisitor` | `GET /listings/{listingId}` → 200 |
| `joinRequestResponses.pending` | `JoinRequestPending` | `POST /listings/{listingId}/join-requests` → 201 |
| `joinRequestResponses.waitlisted` | `JoinRequestWaitlisted` | `POST /listings/{listingId}/join-requests` → 201 |
| `createClubPendingResponse` | `ClubPending` | `POST /clubs` → 201 |

The five example bodies were extracted from the draft after quoting two invalid
YAML lines in memory. Listing category IDs use the backend seed and active listing
details include the backend's `cancelledAt: null`. The pending club response
uses the backend's `memberCount: 0` and `viewer.role: "none"`. The requester
becomes an admin after moderator approval.

These scenarios remain **provisional**. The sample participant distance is draft
data: current listing detail leaves `distanceKm` null. Listing organizer avatar
and rated trust values and participation applicant rating counts are draft data:
the current backend summary builders use default photo/trust fields. Display
names, club and university IDs, dates, queue position and location are sample
values. Verify the API scenarios and named examples again after PR #62 is updated.
