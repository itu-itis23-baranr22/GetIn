# GetIn — Final Demo Script (WBS-2.6, #56)

Live demo on the deployed system: web https://get-in-orpin.vercel.app, API
https://getin-api.onrender.com (Render), database on Neon. All three deploy from `main`.

- **Goal:** show one realistic end-to-end story (sign up → find → organise → join → talk →
  moderate → rate) on the live system, covering the Must requirements, in about **15 minutes**.
- **Date / time / room:** TBD (README lists the final demo on 26 Dec 2026; code freeze 25 Dec).
- **Coordinator:** Işıl (demo script and coordination). Demo scenario acceptance: Rojhat (PO).
- Everything marked **TBD** must be filled in before the rehearsal. Do not guess these values.

## 1. Timeline and presenters

Presenters follow the roles in `docs/ProjectPlan.md` §4.1. Where the owner is unclear, the slot is
marked TBD.

| # | Time | Section | Presenter |
|---|---|---|---|
| 0 | 0:00–1:00 | Problem, goal, architecture in one sentence | Rojhat (PO) |
| 1 | 1:00–2:30 | Sign up and school email verification | Işıl (auth); TBD: Aleyna owns verification API |
| 2 | 2:30–3:00 | Profile and interests | Züleyha (web) |
| 3 | 3:00–3:45 | Recommendations | Rojhat (AI) |
| 4 | 3:45–5:00 | Discover: filters, map, district privacy | Işıl |
| 5 | 5:00–6:15 | Create a listing from a description (AI) | Rojhat |
| 6 | 6:15–7:15 | Official club event and club page | Işıl |
| 7 | 7:15–7:45 | My listings | Züleyha |
| 8 | 7:45–9:15 | Join request, approval, waitlist | Aleyna |
| 9 | 9:15–10:15 | Message board in two windows | Aleyna (board API); TBD: Züleyha could drive the web UI |
| 10 | 10:15–11:15 | Notifications and push on Android | Hakan |
| 11 | 11:15–12:30 | Report and moderation panel | Işıl |
| 12 | 12:30–13:45 | Attendance and rating (prepared past events) | Aleyna |
| 13 | 13:45–15:00 | Test results and deployment summary | Hakan (tests), Aleyna (deployment, 1 sentence) |

## 2. Preparation checklist

### 2.1 Release (by 24 Dec, owner: Aleyna / TBD)

- [ ] **Release `develop` → `main`.** On 23 Dec `main` was last updated on 16 Dec (#149). These
      merged PRs are on `develop` but **not live**: #143 (My listings fix), #147 (message board
      navigation), #150 (English notification texts), #151 (web account deletion), #152 (trust
      badges), #153 and #155 (mobile Must gaps and fixes), #154 (Android deployment).
- [ ] After the release: `python tests/smoke/smoke.py` passes against live.
- [ ] Android **preview APK** built from the released code (`npx eas-cli build --platform android
      --profile preview`) and installed on the demo phone (owner: Hakan).

### 2.2 Accounts

Live accounts are opened by hand once. Real listings must not be created with the CI smoke
accounts (`tests/e2e/README.md`).

| Key | Purpose | Email | Needs |
|---|---|---|---|
| A | Organizer + club administrator | TBD | Verified student (ITU); admin of an **active** club; must not hit the 5-listings-per-day limit on demo day (FR-55.3) |
| B | Participant (approved) | TBD | Verified student; member of the club in 6 (if the event is members-only); logged in on the phone |
| C | Second participant (goes to the waitlist) | TBD | Any account |
| D | Moderator | TBD | `role = 'moderator'` (see 2.3) |
| E | New user, created live in step 1 | TBD | An inbox the presenter can open on screen **and** an ITU address that was never verified before (FR-56.2: one account per school email, ever) |

Passwords: shared only in the team channel, not in this file.

### 2.3 Moderator role on live (Neon)

There is no UI to grant the moderator role. In the Neon console → project `getin` → **SQL Editor**:

```sql
UPDATE users SET role = 'moderator' WHERE lower(email) = lower('<account D email>');
SELECT email, role FROM users WHERE role = 'moderator';
```

Then D signs out and in again (or reloads). The navbar shows **Moderation**. Who runs this: TBD
(needs Neon access, likely Aleyna).

### 2.4 Demo data

- [ ] **Club:** A requests a club (**Clubs** → **Request a club**, `/clubs/new`); D approves it in Moderation →
      Queue → **Approve club** (FR-14, FR-51). Club name: TBD. B requests membership, A accepts.
- [ ] **Optional pending club request** (to show "Approve club" live in step 11): created by another
      verified account. TBD whether we want this.
- [ ] **Moderation keyword:** D adds one keyword in Moderation → **Keywords** (FR-46.2). Word: TBD.
      Used in step 11 and as the Gemini fallback.
- [ ] **Background listings for Discover:** at least a few upcoming listings from different users,
      categories and districts so filters and the map have content. Options (decision TBD, PO):
      - create a handful by hand with the team's accounts, or
      - run `python backend/scripts/seed_demo.py --allow-remote` against Neon. This writes 6
        `@example.com` users and 20 listings into production (password in the script). Start
        times are relative to the run date, so run it within 2 days of the demo.
- [ ] **Prepared past event P1 (attendance):** organised by A, B and C approved, **ended less than
      24 h before the demo** (attendance window FR-33.2). Example: create it the day before the demo
      with a start ~1–2 h ahead and 30 min duration (min 15). Approve B and C before it starts;
      pending requests expire at the start (FR-22.4).
- [ ] **Prepared past event P2 (rating):** organised by A, B and C approved, **ended between 24 h
      and 72 h before the demo**. The rating window opens only when attendance is final, 24 h after
      the end, and closes 72 h after the end (FR-34.1, US-24-S2). Example: create it 2 days before
      the demo. Exact dates depend on the demo time (TBD).
- [ ] Listings created during rehearsal: cancel them afterwards so they do not show in Discover.

### 2.5 Devices

| Device | What runs | Account |
|---|---|---|
| Laptop 1 (projector) | Browser window 1 | A (organizer), later E in step 1–4 (TBD: separate browser profile for E) |
| Laptop 1 (projector) | Browser window 2 (other profile / incognito), side by side with window 1 | B |
| Laptop 2 or a third browser profile | Browser | D (moderator), C |
| Android phone (mirrored to projector: TBD tool, e.g. scrcpy) | Preview APK | B, notification permission granted |

Expo Go is **not** enough for push: Expo Go has no Android push since SDK 53
(`mobile/README.md`). Use the preview APK. Expo Go (`cd mobile && npm start -- --go`) is only a
fallback for screens without push.

### 2.6 Day of the demo

- [ ] T-15 min: all accounts signed in on their devices; phone on Wi-Fi/mobile data, Do Not Disturb off.
- [ ] **T-5 min: wake Render and Neon** (free tier sleeps; first request can take up to a minute):
      ```bash
      curl https://getin-api.onrender.com/health      # {"status":"ok"}
      curl https://getin-api.onrender.com/health/db   # {"status":"ok","database":"reachable"}
      ```
      Then open the web app once and load Discover.
- [ ] Browser zoom ~125% for the projector; close unrelated tabs and notifications.
- [ ] Backup video of the full flow ready offline (who records: TBD).

## 3. Step-by-step flow

Web navbar (signed in): **Discover · Clubs · Moderation** (moderators only) **· Create listing ·
My listings · My requests ·** bell (Notifications) **· Profile**. Mobile tabs: **Discover · My
Activities · Notifications · Profile**.

### Step 0 — Intro (Rojhat)
Say: what GetIn solves, the three clients (web, Android, shared REST API), AI features, live on
Render + Vercel + Neon. No clicking.

### Step 1 — Sign up and school email verification (Işıl) · UC-01, UC-03
- **Device:** laptop 1, browser window for E.
- Home → **Sign up** → "Create your account": Name, Email, Password (≥ 8 chars), 18+ and privacy
  checkboxes → **Sign up**.
- **Show:** short password is refused (FR-01.3); the account is created and the user is signed in
  (FR-01.1, FR-58).
- **Profile** → Student status "Not verified yet" → **Verify your student status** →
  University email `name@itu.edu.tr` → **Send verification link**.
- Open the inbox (TBD: on screen or on phone) → click the link → "You are verified" →
  **Go to your profile** → verified student badge with the university name.
- **Requirements:** FR-01, FR-07.1–07.2, FR-08.

### Step 2 — Profile and interests (Züleyha) · UC-02
- **Device / account:** laptop 1, E.
- **Profile** → **Edit profile** → Display name, About, Interests (pick e.g. hiking, board games
  with a level) → **Save changes**.
- **Show:** interests appear on the profile; Trust shows "New member" (FR-35.2).
- **Requirements:** FR-04, FR-53.1.

### Step 3 — Recommendations (Rojhat) · UC-16
- **Device / account:** laptop 1, E.
- **Discover** → section **"Recommended for you"**, subtitle **"Based on your interests"** (E has no
  joined activity, FR-40).
- Optional: sign in as a user with history to show "Based on your interests and past activities".
- **Show:** no full, started or own listings in the list (FR-39.2).
- **Requirements:** FR-39.1, FR-39.2, FR-40.

### Step 4 — Discover: filters, map, district privacy (Işıl) · UC-08
- **Device / account:** laptop 1, E.
- **Discover** → "Find your next activity". Filter panel: **Search** ("Hiking, laser tag, chess…"),
  **Category**, **Cost**, distance ("Measured from the centre of each district.").
- Switch **View** to the map → **Use my location** (or click a point on the map, FR-20.2) → select an
  area → **View details**.
- On the listing detail (not approved), **Where** shows only the district, not the meeting point.
- **Show:** combined filters (FR-19), keyword search (FR-21), map (FR-20), full listings marked
  "Waitlist" (FR-18), exact location hidden (FR-13.1–13.2).
- **Talking point:** distance is measured to the district centre on purpose (privacy), so a campus
  event may not appear in a "5 km" search from campus (`tests/e2e/README.md`, finding 3).

### Step 5 — Create a listing from a description (Rojhat) · UC-05, UC-04
- **Device / account:** laptop 1, **A** (switch window).
- **Create listing** → "Create a listing" → description box (placeholder "e.g. Saturday 9am hike in
  Belgrad Forest, 6 people, free") → type a Turkish description, e.g.
  `Pazar günü saat 10:00'da Belgrad Ormanı'nda yürüyüş, 2 kişi, ücretsiz` → **Fill the form**.
- Review the filled fields (Title, Category, Date, Start time, Capacity, Cost, Meeting point on the
  map). Set **Joining** to approval required if not set. Capacity **2** (= A + 1, "Including you.")
  so step 8 can show the waitlist.
- Submit → "Your listing is published."
- **Show:** Turkish input and relative date resolved (FR-43.1–43.2); unstated values left empty
  (FR-41.2); nothing is published before the organizer confirms (FR-42).
- **Requirements:** FR-41, FR-42, FR-43, FR-10.1, FR-44 (the text is moderated on publish).

### Step 6 — Official club event and club page (Işıl) · UC-07
- **Device / account:** laptop 1, A.
- **Create listing** → fill the form by hand (or reuse autofill) → **Post as official club event**
  → choose the club → **Who can join**: club members only (optional) → submit.
- **Clubs** → the club → club page shows description, member count and the event under upcoming
  official events; the listing shows the club name/badge.
- **Requirements:** FR-16.1, FR-16.2, FR-17.1, FR-17.3, FR-14 (club approved in prep).
- Note: A now has 2 listings today out of 5 (FR-55.3).

### Step 7 — My listings (Züleyha)
- **Device / account:** laptop 1, A → **My listings** → "Activities you organise, newest first";
  use **Filter by status** to show the two new listings and the prepared past ones.
- **Requirements:** FR-11/FR-12 entry point (Edit listing / cancel), organizer view.

### Step 8 — Join request, approval, waitlist (Aleyna) · UC-09, UC-10, UC-11
- **Devices:** window 1 = A, window 2 = B, laptop 2 = C. **Keep the phone (B) visible.**
- B opens the listing from step 5 → **Request to join** → "Your request is waiting for the
  organizer's decision."
- A: listing detail → panel "Participants and requests" → **Join requests** → **Approve <B's name>**.
- B reloads: approved, **Where** now shows the exact meeting point (FR-13.1). Phone: push arrives
  (used again in step 10).
- C opens the same listing → "This activity is full. You can join the waitlist." → **Join the
  waitlist** → "You are on the waitlist."
- Optional (if time): B leaves (**Yes, leave**) → C gets "A place is free for you." offer (FR-25).
- **Requirements:** FR-22.1, FR-23.1, FR-24.1–24.2, FR-13.1, FR-25 (optional), FR-27.1.

### Step 9 — Message board in two windows (Aleyna) · UC-13
- **Devices:** window 1 = A, window 2 = B, side by side, both on the listing's **Message board**
  (`/listings/<id>/board`).
- B types in "Write a message…" → **Send**. Within ~10 s it appears in A's window without reload.
- A replies. C (waitlist) opens the board: "Only the organizer and approved participants can see
  the message board."
- **Requirements:** FR-30, FR-31, FR-32.1–32.2.

### Step 10 — Notifications and push (Hakan) · UC-12
- **Device:** Android phone (preview APK), account B; mirror to projector.
- Show the push that arrived for the approval (step 8) and the new board message (step 9). Tap it
  → **Notifications** tab opens.
- **Notifications** tab → **Notification settings** → turn one event type off (FR-28.2).
- On the web, the bell shows the unread count; **Notifications** page lists the same events.
- **Requirements:** FR-27.1–27.2, FR-28.1–28.2.

### Step 11 — Report and moderation panel (Işıl) · UC-17, UC-18, UC-19
- **Devices:** window 2 = B, laptop 2 = D.
- Automatic check: B posts a board message containing the prepared keyword (2.4) → it shows
  "Under review" / "Hidden from others until a moderator decides." (FR-44, FR-45.1).
- Report: B (or C) uses **Report message** / **Report user** → **Reason** → submit → "Thank you.
  Moderators will review your report." (FR-47.1).
- D: **Moderation** → **Queue** (sections: Queue, Suspended users, Domains, Keywords, Audit log) →
  open the case (labels "Keyword flag:" or "AI flag:") → **Remove content** → "Content removed. The
  author was notified." or **Restore** (FR-48, FR-49).
- Optional: pending club request → **Approve club** (FR-51); Domains page (FR-52).
- **Requirements:** FR-44–FR-49, FR-51, FR-03 (non-moderators get "Access denied").

### Step 12 — Attendance and rating (Aleyna) · UC-15, UC-14
- **Window 1 = A → P1** (ended < 24 h): **Attendance** → mark B **Attended**, C **No-show** →
  **Save attendance** → "Attendance saved." (FR-33.2). C receives a no-show notification with the
  dispute option (FR-57.1); optionally C → **Send dispute** and D sees "Attendance decision" in the
  queue.
- **Window 2 = B → P2** (ended 24–72 h ago): **Ratings** → choose 1–5 stars for the other attendees →
  **Rate** (FR-34.2). Individual ratings are not shown; trust appears after 3 ratings ("New member"
  before) (FR-35.1–35.2).
- **Talking point:** why a prepared event: attendance closes 24 h after the end, then rating opens
  for 48 h.
- **Requirements:** FR-33, FR-34, FR-35, FR-36, FR-57.

### Step 13 — Test results and deployment (Hakan, Aleyna)
- One slide or terminal screenshot (owner: Hakan). Numbers must come from a run **after** the
  release, not from this file:
  - backend: `python -m pytest tests/backend` → TBD passed
  - web: `cd web && npm test` → TBD; mobile: `cd mobile && npm test` → TBD
  - E2E on live: `python tests/smoke/smoke.py`, `python tests/e2e/api/scenarios.py`
    (42 API scenarios), `cd tests/e2e/web && npx playwright test` (14 web scenarios) → TBD
  - performance (NFR-06, #156, `tests/perf/`) → TBD
  - Last recorded run (4 Dec, `tests/e2e/README.md`): all 42 API and 14 web scenarios passed on
    local develop; no blocking bugs. Mobile manual checklist M-01…M-08: TBD.
- Aleyna, one sentence: `main` auto-deploys to Render (Docker) + Vercel, Neon DB, migrations run on
  start, rollback in Render/Vercel (`docs/deployment.md`).
- Link to Test Spec report: TBD.

## 4. Backup plans

| Problem | Symptom | What to do |
|---|---|---|
| Render asleep | First request hangs up to ~1 min | Should not happen if 2.6 was done. Presenter keeps talking; reload after `curl …/health` returns. |
| Render down / failed deploy | `/health` errors, web shows backend error | Render → `getin-api` → Logs; Deploys → last good deploy → **Rollback**. If not fixed in 2 min: switch to the **local stack** (below) or the backup video. |
| Neon suspended / slow | `/health/db` slow, first query delayed | Call `/health/db` again; wait a few seconds. |
| Gemini down or daily limit | Autofill shows "AI is unavailable right now. Fill the form manually." or "Daily limit reached. Fill the form manually." | Fill the form by hand (step 5 continues; FR-42 still shown). Moderation falls back to the keyword list (FR-46.1): use the prepared keyword in step 11. Recommendations: if empty, explain and move on. |
| Push does not arrive | Nothing on the phone in step 8/10 | Show the **Notifications** tab on the phone and the web bell (FR-27 is in-app). Check Notifications tab → Notification settings and Android notification permission. Fall back to the backup video for push. |
| Verification email late / in spam | No email in step 1 | Check spam; **Send a new link** (only the newest link works, FR-07.4). After 1 min: continue with a **pre-verified account** (TBD which) and show its badge. Render log line `Brevo refused the email (HTTP …)` explains failures (`docs/deployment.md` §6). |
| Daily listing limit hit for A | "You can publish at most 5 listings per day." | Use a second organizer account (TBD) or show an already-created listing. |
| Wi-Fi fails | Nothing loads | Phone hotspot (whose: TBD). Then backup video. |

### Local stack (last resort)

Shown data is then local, not live; say so.

```bash
# Option A: docker compose (Postgres + API on :8000 + web on :5173)
cp .env.example .env && docker compose up
python backend/scripts/seed_demo.py              # local DB only; prints the seed password
docker compose exec db psql -U getin -d getin \
  -c "UPDATE users SET role='moderator' WHERE email='<email>';"

# Option B: throwaway SQLite with categories, ITU and test accounts (used for E2E)
python tests/e2e/local_stack.py --accounts 3 --port 8765
cd web && VITE_API_URL=http://127.0.0.1:8765 npx vite build --outDir ../.e2e-dist \
  && npx vite preview --outDir ../.e2e-dist --port 4173 --host localhost
```

Locally no email is sent: the verification link is printed in the backend log. `local_stack.py`
clears the Gemini and Brevo keys, so AI autofill falls back to the manual form. Whether
universities/categories exist in option A without extra seeding: TBD (check in rehearsal).

## 5. Open items (TBD)

1. Demo date, time, room; projector and phone-mirroring setup.
2. Who runs the `develop` → `main` release and when (before 25 Dec).
3. Emails of accounts A–E; the unused ITU address and visible inbox for step 1; a pre-verified
   fallback account.
4. Who runs the Neon SQL for the moderator role.
5. Club name; optional second pending club request.
6. Moderation keyword for step 11.
7. Background listings: by hand or `seed_demo.py --allow-remote` (PO decision).
8. Exact creation times for P1 and P2 (depend on demo time).
9. Presenter for step 1 (Işıl vs. Aleyna) and step 9 (Aleyna vs. Züleyha).
10. Test numbers for step 13 and link to the Test Spec report.
11. Backup video (who records, where stored); hotspot owner.
12. Second organizer account in case of the daily listing limit.
13. Rehearsal date (suggested: day before the demo, full run with timer).
