# GetIn — Final Demo Script (WBS-2.6, #56)

Live demo on the deployed system: web https://get-in-orpin.vercel.app, API
https://getin-api.onrender.com (Render), database on Neon. All three deploy from `main`.

- **Goal:** show one realistic end-to-end story (sign up → find → organise → join → talk →
  moderate → rate) on the live system, covering the Must requirements, in about **15 minutes**.
- **Date / time:** **25 December 2026, 17:00** (Istanbul). The README still says 26 Dec; this
  file is the reference. **Room:** TBD.
- **Rehearsal:** 25 December, around 12:00, full run with a timer on the live system.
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
| 7 | 7:15–7:45 | My activities | Züleyha |
| 8 | 7:45–9:15 | Join request, approval, waitlist | Aleyna |
| 9 | 9:15–10:15 | Message board in two windows | Aleyna (board API); TBD: Züleyha could drive the web UI |
| 10 | 10:15–11:15 | Notifications and push on Android | Hakan |
| 11 | 11:15–12:30 | Report and moderation panel | Işıl |
| 12 | 12:30–13:45 | Attendance and rating (prepared past events) | Aleyna |
| 13 | 13:45–15:00 | Test results and deployment summary | Hakan (tests), Aleyna (deployment, 1 sentence) |

## 2. Preparation checklist

### 2.1 Release (completed 24 Dec via PR #193; Android preview APK pending)

- [x] **Release `develop` → `main`.** Merged via PR #193 on 24 December (`main@55b28d6`, Neon backup branch `backup-pre-sprint5-2026-12-24` created beforehand). Everything through `develop@4fa57f9` is now live (#139, #143, #147, #150–#162, #164/#172/#179, #165/#174/#181, #166/#178, #167/#186/#189, #170/#176/#184/#188, #171/#175/#180/#185, #173, #187, #190, #191). Sprint 5 mobile features (#195) are merged into `develop@9206f96`.
- [x] After the release: migrations ran on Render start up to `0020_user_photos` (18 categories, `minParticipants`, moderator case board, profile photo upload verified on `/openapi.json`), Render auto-deploy `dep-dcmioh7b9u1s73cvlie0` succeeded, `/health/db` returned 200 OK, `python tests/smoke/smoke.py` passed 12/12 read-only checks against live, and live web flows were smoke-checked.
- [x] `PUBLIC_API_URL=https://getin-api.onrender.com` is set on Render (verified with live photo upload).
- [ ] Android **preview APK** built from `develop@9206f96` (including PR #195 native modules) via `npx eas-cli build --platform android --profile preview` and installed on the demo phone (owner: Hakan).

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
- [x] **Background listings for Discover:** `backend/scripts/seed_demo.py --allow-remote` ran on
      live on **23 Dec**: 20 upcoming listings from 6 `@example.com` users. Start times are
      relative to the run date, so in the rehearsal check that enough of them are still upcoming.
      To run it again (#158): a remote run needs the seed accounts' password in
      `SEED_DEMO_PASSWORD` (at least 12 characters), set in the shell only, like `DATABASE_URL`:
      ```bash
      # DATABASE_URL and SEED_DEMO_PASSWORD are set in this shell only; never written to a file
      python backend/scripts/seed_demo.py --allow-remote
      ```
- [x] **Rated past activities and personas:** `backend/scripts/seed_past_activities.py
      --with-ratings` ran on live on **23 Dec** (3 past activities, 12 personas
      `seed-…@example.com`, about half of them verified students) and on **24 Dec** (a 4th,
      "Ayazağa akşam koşusu", `/listings/7ad476c5-481a-556c-b477-0200b40487b0`, with 8 of the
      personas). Attendance and ratings are final and the trust scores are visible, so trust
      badges have content (FR-35). Do not run it again: every run adds another activity.
- [x] **P2, rating demo:** `/listings/c1f4dbe1-2410-5cc6-be3d-30614b737910` ("Ayazağa kampüs
      koşusu"). The rating window is open until **26 Dec 13:17** (Istanbul). **Do not mark
      attendance** on it. Which demo account rates on it: TBD (must be an approved participant).
- [ ] **P1, attendance demo, on the morning of 25 Dec:** a past activity that ended 2 h before the
      run, organised by A with B and C approved (attendance window FR-33.2: open for 24 h after
      the end). Without `--title` it would get the same title as P2. Dry run first, then the
      real run:
      ```bash
      # DATABASE_URL is set in this shell only (Neon connection string); never written to a file
      python backend/scripts/seed_past_activities.py --organizer <A email> \
        --participant <B email> --participant <C email> --ended-hours-ago 2 \
        --title "5 km koşu ve esneme" --allow-remote --dry-run
      python backend/scripts/seed_past_activities.py --organizer <A email> \
        --participant <B email> --participant <C email> --ended-hours-ago 2 \
        --title "5 km koşu ve esneme" --allow-remote
      ```
      Who runs it: TBD (needs the Neon connection string). If the rehearsal uses P1: C must not
      send the dispute (only one per activity), and afterwards A saves C as **Attended** again, so
      that **No-show** notifies C again in the demo.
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

- [ ] 16:45: all accounts signed in on their devices; phone on Wi-Fi/mobile data, Do Not Disturb off.
- [ ] **16:55: wake Render and Neon** (free tier sleeps; first request can take up to a minute):
      ```bash
      curl https://getin-api.onrender.com/health      # {"status":"ok"}
      curl https://getin-api.onrender.com/health/db   # {"status":"ok","database":"reachable"}
      ```
      Then open the web app once and load Discover.
- [ ] Browser zoom ~125% for the projector; close unrelated tabs and notifications.
- [ ] Backup video of the full flow ready offline (who records: TBD).

## 3. Step-by-step flow

Web navbar (signed in, after the release): **Discover · Clubs · Moderation** (moderators only)
**· Create listing · My activities · Notifications** (with the unread count) **· Profile**. Before the release the
web still shows **My listings · My requests** instead of My activities. Mobile tabs: **Discover ·
My Activities · Notifications · Profile**.

Steps marked **(new, shown)** use features merged to `develop` on 23–24 Dec. They need the
release in 2.1. Steps marked **(if merged before the release)** use features that were not merged
when this file was updated; skip them if they are not live.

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
- **(new, shown) 18 categories (#161, FR-04):** the interest list now has 18 predefined
  categories, among them Language exchange, Study groups, Cinema and **Other**. Still a fixed
  list, no free text.
- **(if merged before the release) Profile photo (#167):** E uploads a JPG or PNG file and it
  appears on the profile. Backend only on 24 Dec; show it only if the web form is merged too.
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
- **(new, shown) Minimum participants (#171):** set **Minimum participants (optional)**, e.g. 2.
  Say the hint: if fewer people have joined 3 hours before the start, the activity is cancelled
  automatically. Discover cards then show the minimum status ("Minimum reached" once enough
  people have joined).
- **(new, shown)** Category: the AI picks one of the 18 categories and chooses **Other** only
  when none fits (#161, FR-04, FR-41).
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

### Step 7 — My activities (Züleyha)
- **Device / account:** laptop 1, A.
- **(new, shown) My activities (#166):** navbar → **My activities**. One page for what A
  organises, joined or requested; filters **All · Joined · Organized**, upcoming and past
  sections. Show the two new listings and the prepared past ones (P1, P2).
- Before the release: **My listings** → "Activities you organise, newest first" → **Filter by
  status**.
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
- **Devices:** window 1 = A, window 2 = B, side by side, both on the listing page from step 5.
  Scroll to the **Message board** section on the page (shown to the organizer and approved
  participants).
- B types in "Write a message…" → **Send**. Within ~10 s it appears in A's window without reload.
- A replies. C (waitlist) opens the board: "Only the organizer and approved participants can see
  the message board."
- **(new, shown) Delete window (#164, FR-32, US-37):** B deletes their own message (trash icon,
  "Delete your message"); it disappears in A's window too. Say: authors can delete within **3
  hours** of sending, the organizer can delete any message at any time.
- **Requirements:** FR-30, FR-31, FR-32.1–32.2.

### Step 10 — Notifications and push (Hakan) · UC-12
- **Device:** Android phone (preview APK), account B; mirror to projector.
- Show the push that arrived for the approval (step 8) and the new board message (step 9). Tap it
  → **Notifications** tab opens.
- **Notifications** tab → **Notification settings** → turn one event type off (FR-28.2).
- On the web, **Notifications** in the navbar shows the unread count; the **Notifications** page
  lists the same events.
- **(new, shown) Notification tabs (#165, FR-27):** on the web **Notifications** page, the tabs
  **All · Requests · Activities · Messages · Ratings · Account & moderation**, each with its
  unread count. Click **Requests** (the approval from step 8) and **Messages** (step 9). Web
  only; the mobile tab has no groups.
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
- **(if merged before the release) Case board (#170, FR-48, NFR-20):** D opens the board of the
  open message case, read only: deleted and hidden messages are listed with their status, the
  reported message is highlighted, and D cannot post. **Audit log** then shows a `view_board`
  entry with "case <id>". Not merged on 24 Dec (backend only; no web screen yet, TBD).
- **Requirements:** FR-44–FR-49, FR-51, FR-03 (non-moderators get "Access denied").

### Step 12 — Attendance and rating (Aleyna) · UC-15, UC-14
- **Window 1 = A → P1 = "5 km koşu ve esneme"** (ended < 24 h): **Attendance** → mark B
  **Attended**, C **No-show** → **Save attendance** → "Attendance saved." (FR-33.2). C receives a
  no-show notification with the dispute option (FR-57.1); optionally C → **Send dispute** and D
  sees "Attendance decision" in the queue.
- **P2 = "Ayazağa kampüs koşusu"** (`/listings/c1f4dbe1-2410-5cc6-be3d-30614b737910`, rating open
  until 26 Dec 13:17; do not mark attendance). The rating account (TBD, an approved
  participant): **Ratings** → choose 1–5 stars for the other attendees → **Rate** (FR-34.2).
  Individual ratings are not shown; trust appears after 3 ratings ("New member" before)
  (FR-35.1–35.2). Open a seeded persona's profile to show a trust score from the rated past
  activities.
- **Talking point:** why a prepared event: attendance closes 24 h after the end, then rating opens
  for 48 h.
- **Requirements:** FR-33, FR-34, FR-35, FR-36, FR-57.

### Step 13 — Test results and deployment (Hakan, Aleyna)
- One slide or terminal screenshot (owner: Hakan). Latest numbers, **`develop@be5a243`, 23 Dec**
  (before the features merged on 23–24 Dec):

  | Suite | Result |
  |---|---|
  | Backend pytest, PostgreSQL enabled | **1508 passed**, 0 skipped, 0 failed; line coverage **97.91%** (target ≥ 70%) |
  | Web Vitest | **485 passed** |
  | Mobile Jest | **117 passed** |
  | Local E2E: smoke / API / Playwright | **23/23**, **43/43**, **28/28** |

- Earlier measurements (Software Test Report, `docs/SoftwareTestReport.md` on `docs/test-report`):
  - QA05, 15 Dec: backend on PostgreSQL 16, 1,411 passed, 0 skipped; 15 migrations on an empty
    database.
  - QA08, 18 Dec (`dff88a3`): backend 1,497 passed on PostgreSQL (97.91% lines, 92.31% branches),
    web 462 passed, mobile 106 passed; all 16 migrations on an empty PostgreSQL 16 database.
  - NFR-06 (QA07, local k6): 7,500/7,500 responses within 500 ms over three repeats, 20 users,
    1,000 listings. The test on a warmed deployment is still pending.
  - NFR-07: listing extraction p90 3.51 s and 1.10 s in normal runs, 6.50 s during a Gemini load
    spike (conditional pass).
  - Mobile manual checklist on iPhone (iOS 18.7.8, Expo Go, local backend): 41/42 checks passed,
    one blocked (no Gemini key locally). Android M-01…M-08: TBD (pending in the report).
  - Authenticated E2E on live (`e2e-live.yml`): not run as of 19 Dec. Result after the release: TBD.
- Numbers after the release (`main`): TBD. Re-run before the demo if time allows.
- Aleyna, one sentence: `main` auto-deploys to Render (Docker) + Vercel, Neon DB, migrations run on
  start, rollback in Render/Vercel (`docs/deployment.md`).
- Link to the test report: `docs/SoftwareTestReport.md` (branch `docs/test-report`; final link
  after its PR is merged: TBD).

## 4. Backup plans

| Problem | Symptom | What to do |
|---|---|---|
| Render asleep | First request hangs up to ~1 min | Should not happen if 2.6 was done. Presenter keeps talking; reload after `curl …/health` returns. |
| Render down / failed deploy | `/health` errors, web shows backend error | Render → `getin-api` → Logs; Deploys → last good deploy → **Rollback**. If not fixed in 2 min: switch to the **local stack** (below) or the backup video. |
| Neon suspended / slow | `/health/db` slow, first query delayed | Call `/health/db` again; wait a few seconds. |
| Gemini down or daily limit | Autofill shows "AI is unavailable right now. Fill the form manually." or "Daily limit reached. Fill the form manually." | Fill the form by hand (step 5 continues; FR-42 still shown). Moderation falls back to the keyword list (FR-46.1): use the prepared keyword in step 11. Recommendations: if empty, explain and move on. |
| Push does not arrive | Nothing on the phone in step 8/10 | Show the **Notifications** tab on the phone and **Notifications** on the web (FR-27 is in-app). Check Notifications tab → Notification settings and Android notification permission. Fall back to the backup video for push. |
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

1. Room; projector and phone-mirroring setup. (Date and time: 25 Dec 17:00; rehearsal ~12:00.)
2. Who runs the `develop` → `main` release, before the rehearsal on 25 Dec.
3. Emails of accounts A–E; the unused ITU address and visible inbox for step 1; a pre-verified
   fallback account.
4. Who runs the Neon SQL for the moderator role.
5. Club name; optional second pending club request.
6. Moderation keyword for step 11.
7. Who runs `seed_past_activities.py --ended-hours-ago 2` for P1 on the morning of 25 Dec.
8. Which demo account rates on P2 ("Ayazağa kampüs koşusu") in step 12.
9. Presenter for step 1 (Işıl vs. Aleyna) and step 9 (Aleyna vs. Züleyha).
10. Test numbers after the release; Android M-01…M-08; final link to the test report.
11. Backup video (who records, where stored); hotspot owner.
12. Second organizer account in case of the daily listing limit.
13. Whether #170 (case board) and #167 (photo upload) are merged before the release, and their
    web screens.
