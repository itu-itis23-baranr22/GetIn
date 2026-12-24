# GetIn — User Guide (WBS-2.6, #56)

**Web application:** https://get-in-orpin.vercel.app  
**API documentation:** https://getin-api.onrender.com/docs  
**Mobile application:** Android preview APK (EAS) and Expo Go (iOS/Android; push notifications require the Android preview build).

> The backend runs on Render's free tier and sleeps when idle. If the first page load takes up to a minute, wait for the API to wake up and retry.

---

## 1. Getting Started

### Sign up and sign in
1. Open **Register** (`/register` on web, or **Create an account** on mobile).
2. Enter your display name, email address, and a password (at least 8 characters).
3. After signing in, your session stays active until you sign out, change your password, or your token expires.
4. **Forgot password:** Select **Forgot password?** on the sign-in screen (web or mobile) and enter your email. If an account exists, GetIn sends a reset link valid for 1 hour that opens on the web app to set a new password.

### Verify your university student status
1. Open **Profile → Verify your student status** (`/verify-student` on web, or in the Profile tab on mobile).
2. Enter your university email address (for example `@itu.edu.tr`).
3. Open the verification link sent to your inbox within 24 hours.
4. Once verified, your profile and listings display the **Verified student** badge with your university name, and you can join university-only activities or request student clubs. Each university email can only be verified by one account.

---

## 2. Profile, Interests, Photo, and Trust Score

Open **Profile** (`/profile`) → **Edit profile** (`/profile/edit`):
- **Display name & bio:** Update your public name (up to 60 characters) and short bio (up to 500 characters; bios are checked by content moderation).
- **Profile photo:** Upload a JPEG or PNG image (resized and stored as a 256×256 thumbnail) or remove an existing photo.
- **Interests & skill levels:** Pick categories you enjoy and set your level (`Beginner`, `Intermediate`, `Advanced`). GetIn uses your interests and past activity history to rank personalized recommendations.
- **Trust score:** Computed automatically after you receive at least **3** finalized activity ratings (until then, your profile displays **New member**). Scores run from `0.0` to `5.0`, reduced by no-shows (`-0.5`), last-minute cancellations (`-0.25`), and automatic removals for repeated flagged chat messages (`-0.5`). Users with 3 or more no-shows/late cancellations in the last 90 days also display the **Often cancels** warning badge.
- **Delete account:** Permanently deletes your account after password confirmation. Your personal details are anonymized while past activity history remains consistent for other participants.

---

## 3. Discovering Activities

Open **Discover** (`/discover` on web, **Discover** tab on mobile):
- **Search & filters:** Search by keyword and filter by category (18 categories), difficulty, free-only, date/time, and distance (optional location filter; mobile asks for confirmation before triggering the OS location permission prompt, and manual map selection is always available).
- **List & interactive map:** Switch between list cards and the map view. Until your participation is approved, only the general district/neighborhood is shown — the exact meeting point stays private.
- **Recommended for you:** When signed in with no active search filters, GetIn shows personalized activity recommendations based on your interests and participation history.

---

## 4. Creating and Managing Listings

Open **Create listing** (`/listings/new` on web, **Create** tab on mobile):

### Option A — Draft from a natural-language description (AI)
1. Describe your activity in plain Turkish or English (10–1,000 characters), e.g. *"Yarın saat 18:00'da Maçka Parkı'nda 6 kişilik ücretsiz voleybol, başlangıç seviyesi."*
2. Select **Fill form from description**. GetIn extracts the title, category, date, start time, duration, capacity, difficulty, cost, and meeting details into the form without publishing yet.
3. Review highlighted fields, pick the exact location on the map, and publish when ready. *(Daily limit: 20 AI extraction requests per user; manual entry is always available.)*

### Option B — Manual form
Fill in the activity details directly:
- **Title, category, description, start time (Istanbul), duration (15–1,440 min), capacity (2–100), difficulty, cost (free or estimated cost), and map location.**
- **Join mode:** Choose **I approve each request** (`approval_required`) or **Anyone can join right away** (`open`).
- **Minimum participants (optional):** Set a minimum between `2` and `capacity`. If the minimum is not reached 24 hours before the start, you receive a reminder; if it is still not reached 3 hours before the start, the activity is cancelled automatically and everyone is notified.
- **Audience restriction:** Open to everyone, verified students only, one university only, or club members only (for official club events).

### Editing and cancelling
Open your listing from **My activities** (`/my-activities`) to edit details (approved participants are notified when time or place changes) or cancel with a reason. Cancelling a listing with approved participants within 24 hours of the start counts as a late cancellation.

---

## 5. Joining Activities, Waitlist, and Message Board

### Joining and waitlist
- On a listing page, click **Request to join** (optional message up to 300 characters).
- If the activity is full, your request joins the **waitlist** in FIFO order. When an approved participant leaves or is removed before the start, the first person on the waitlist receives a timed **waitlist offer** (2 hours, or 30 minutes if under 3 hours to start) to confirm or decline.
- Once approved, the **exact meeting point** and **Message board** unlock for you.
- Leaving an approved activity within 24 hours of the start counts as a last-minute cancellation unless the schedule changed after your approval or you were promoted from the waitlist inside the last 24 hours.

### Activity message board
- Only the organizer and approved participants can read and post messages (up to 1,000 characters). New messages and status updates refresh automatically every ~8 seconds.
- **Deleting messages:** Authors can delete their own messages within **3 hours** of posting; organizers can delete any message on their board at any time.
- **Automatic moderation:** Messages are checked on submission. Clean messages appear immediately; flagged messages are hidden from other members (`Under review`) and sent to moderators. If a user triggers **more than 3 consecutive flagged messages** across any boards without a clean message in between, the 4th flagged message is rejected without opening a moderation case, approved participants are automatically removed from the activity (freeing their spot for the waitlist and applying a `-0.5` trust penalty), and organizers have the message rejected while keeping board access.

---

## 6. Clubs and Official Club Events

Open **Clubs** (`/clubs`):
- Signed-in users see **My clubs** at the top (with `Administrator` / `Member` badges) and **Clubs you can join** below.
- **Request a club:** Verified students can submit a club request (`/clubs/new`) for moderator approval. Once approved, the requester becomes the club's first administrator.
- **Club management:** Club administrators approve/reject membership requests, promote/demote members, and post **Official club events** (which display the club badge and can optionally be restricted to club members). A club must always keep at least one administrator.

---

## 7. Notifications and Push Preferences

Open **Notifications** (`/notifications` on web, **Alerts** tab on mobile):
- Filter by **All** or **Unread**, and switch across five category tabs: **Requests**, **Activities**, **Messages**, **Ratings**, and **Account**.
- Clicking a notification marks it as read and opens the linked listing or club page.
- On mobile (Android preview build), grant notification permission and customize which event types trigger push notifications under **Notification settings**.

---

## 8. Attendance, Ratings, Disputes, and Blocking

- **Attendance (0–24 hours after activity end):** The organizer marks approved participants as `Attended` or `No-show`. Unmarked participants default to `Attended` once the 24-hour window closes.
- **No-show disputes:** A participant marked `No-show` can submit one dispute before the rating window closes for moderator review.
- **Blind ratings (24–72 hours after activity end):** Attendees rate each other from **1 to 5 stars**. Ratings stay hidden until the 72-hour window closes, when they update each user's trust score.
- **Blocking:** From a public profile, you can block another user. Blocked users cannot send join requests to each other's listings and do not see each other's listings in Discover or recommendations.

---

## 9. Reporting and Moderation Panel

- **Reporting:** Any signed-in user can report a listing, another member's board message, or a user profile with a reason and optional comment.
- **Moderation panel (moderators only):** Open **Moderation** (`/moderation`) to review:
  - **Queue:** Flagged content, user reports, pending club requests, and no-show disputes. For listing/message cases, moderators can open a **read-only view of the activity message board** while the case is open (every access is recorded in the audit log).
  - **Decisions:** Restore content, remove content with a reason, approve/reject clubs, accept/reject no-show disputes, or suspend/ban/reinstate accounts.
  - **Keywords, University domains, Suspensions, and Audit log:** Manage fallback moderation keywords, recognized university domains, active suspensions, and the immutable moderator action history.
