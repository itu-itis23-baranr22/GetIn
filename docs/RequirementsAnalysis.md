# GetIn — Requirements Analysis

## Cover Page

| Field | Details |
|---|---|
| **Course** | BLG 411E Software Engineering |
| **Report name** | Requirements Analysis |
| **Project title** | GetIn |
| **Group name / number** | Iterate |
| **Group members** | Elif Işıl Özhan — 150230035, Aleyna Polat — 150220058, Elif Züleyha Taçyıldız — 150220074, Hakan Taha Işık — 150220047, Rojhat Baran — 150220048, AI Agent |
| **Instructor** | Muhammet Alpaslan Tavukçu |
| **Submission date** | 2026-11-29 |
| **Document version** | 1.0 |

## Change Log

| Version | Date | Section(s) | Change |
|---|---|---|---|
| Spec 1.0 | 2026-11-07 | All | Requirements Specification released. |
| Spec 1.1 | 2026-11-20 | 2, 3 | Requirements split, contradictions fixed, implementation details removed. |
| 1.0 | 2026-11-29 | 4, 5 added; 1–3 shortened | UI model, flow, state and activity diagrams added; text shortened, IDs unchanged. |

---

## 1. Introduction

GetIn is a web and mobile platform for finding company for activities. A user publishes a listing, for example a Saturday hike for six people; others find it on a list or map and request to join, with a waitlist when it is full. Clubs publish official events, school email verification builds trust, participants coordinate on a board and rate each other afterwards. AI recommends activities, fills listings from a description and detects harmful content.

This document states **what** the system does: requirements (Section 2), use cases (Section 3), user interface (Section 4), data model, data flows and states (Section 5). Task, deliverable and WBS IDs follow the [Project Plan](ProjectPlan.md); the design follows in the Design Specification.

**Conventions.** **shall** = *Must*, **should** = *Should*. FR-01 means all of FR-01.1, FR-01.2, … Verification names acceptance scenarios (Appendix A). Steps relying on a *Should* requirement apply once it is implemented. Times are Istanbul time; email addresses are case-insensitive.

**Definitions**

| Term | Meaning |
|---|---|
| Capacity | People **including the organizer**; free places = capacity − 1 − participants − active waitlist offers. |
| Join mode | *Approval required* (organizer decides) or *open* (automatic while places are free). |
| Last-minute cancellation | Leaving, or cancelling a listing with participants, under 24 hours before the start (exceptions FR-26.3). |
| Rating window | From final attendance until 72 hours after the end. |
| Public area | District of the meeting point, shown to users who are not approved (FR-13). |

---

## 2. System Requirements

### 2.1 Functional Requirements

Deliverables: D-01 server, D-02 web application, D-03 mobile application, D-04 AI services. "D-01–03" means D-01, D-02 and D-03. Rows are grouped by Project Plan task; a row linked to further tasks names them. Requirement texts continue "The system …" unless they name another subject.

| ID | Deliverable | Requirement | Priority | Verification |
|---|---|---|---|---|
| **T-04** | | **User management, authentication & authorization** | | |
| FR-01.1 | D-01–03 | **shall** create an account from name, email address and password. | Must | US-01-S1 |
| FR-01.2 | D-01–03 | **shall** refuse an email address that is already registered. | Must | US-01-S2 |
| FR-01.3 | D-01–03 | **shall** refuse a password shorter than 8 characters. | Must | US-01-S3 |
| FR-02.1 | D-01–03 | **shall** let a registered user sign in with email address and password. | Must | US-02-S1, US-02-S2, US-02-S4 |
| FR-02.2 | D-01–03 | **shall** let a user sign out. | Must | US-02-S6 |
| FR-02.3 | D-01 | **shall** block sign-in to an account for 15 minutes after 5 failed attempts within 15 minutes. | Must | US-02-S5 |
| FR-02.4 | D-01 | Sign-in and password-reset responses **shall not** reveal whether an address is registered. | Must | US-02-S5, US-32-S3 |
| FR-03 | D-01 | **shall** allow each function only to its permitted roles (participant, organizer, club administrator, moderator). | Must | US-03-S1, US-03-S2, US-03-S3 |
| FR-04 | D-01–03 | **shall** let users edit name, photo, bio, and interests with experience levels. | Must | US-04-S1, US-04-S2, US-04-S3 |
| FR-05.1 | D-01–02 | **should** let users set a new password through a link sent by email. | Should | US-32-S1 |
| FR-05.2 | D-01–02 | A reset link **should** work once and for 1 hour. | Should | US-32-S2 |
| FR-06.1 | D-01–03 | **shall** delete an account after password confirmation and remove its personal data (except a banned address, FR-56). | Must | US-06-S1 |
| FR-06.2 | D-01–03 | On deletion, **shall** cancel the user's upcoming listings and notify participants. | Must | US-06-S2 |
| FR-06.3 | D-01–03 | On deletion, **shall** remove the user from activities without penalty, freeing the places. | Must | US-06-S4 |
| FR-06.4 | D-01–03 | On deletion, **shall** show the user's messages as written by "deleted user". | Must | US-06-S3 |
| FR-06.5 | D-01–03 | On deletion, **shall** delete the ratings the user received. | Must | US-06-S5 |
| FR-06.6 | D-01–03 | On deletion, **shall** keep the ratings the user gave, without the name. | Must | US-06-S5 |
| FR-53.1 | D-01–03 | **shall** show signed-in users public profiles (name, interests, badges, trust score) without email or location. | Must | US-05-S1, US-05-S2 |
| FR-53.2 | D-01–03 | **shall not** show profiles to visitors. | Must | US-05-S3 |
| FR-58 | D-01–03 | **shall not** create an account unless the visitor declares being 18 or older. | Must | US-01-S4 |
| **T-05** | | **School email verification** | | |
| FR-07.1 | D-01 | **shall** accept for verification only addresses on a recognised university domain. | Must | US-07-S2 |
| FR-07.2 | D-01–03 | **shall** mark a user as verified student when the emailed link is opened. | Must | US-07-S1 |
| FR-07.3 | D-01 | A verification link **shall** expire after 24 hours. | Must | US-07-S3 |
| FR-07.4 | D-01 | Only the latest link **shall** be accepted, and only once. | Must | US-07-S5 |
| FR-08 | D-02–03 | **shall** show a "verified student" badge with the university on profiles and listings. | Must | US-07-S1, US-07-S4 |
| FR-09.1 | D-01–03 | **shall** let organizers restrict a listing to verified students and refuse others. (also T-06) | Must | US-08-S1 |
| FR-09.2 | D-01–03 | **shall** let organizers restrict a listing to students of one university and refuse others. (also T-06) | Must | US-08-S2 |
| **T-06** | | **Activity listing management** | | |
| FR-10.1 | D-01–03 | **shall** let users publish a listing (title, category, description, start, duration, map point, capacity, difficulty, requirements, cost, join mode) as its organizer. | Must | US-09-S1, US-36-S1 |
| FR-10.2 | D-01–03 | **shall** refuse a listing with a missing required field. | Must | US-09-S4 |
| FR-10.3 | D-01–03 | **shall** refuse a start time in the past. | Must | US-09-S2 |
| FR-10.4 | D-01–03 | **shall** refuse a capacity below 2. | Must | US-09-S3 |
| FR-11.1 | D-01–03 | **shall** let the organizer edit a listing until it starts. | Must | US-10-S1 |
| FR-11.2 | D-01–03 | **shall** notify participants when date, time or location changes. | Must | US-10-S1 |
| FR-11.3 | D-01–03 | **shall** refuse a capacity below organizer + participants + active offers. | Must | US-10-S2 |
| FR-12.1 | D-01–03 | **shall** let the organizer cancel a listing before it starts; it leaves discovery. | Must | US-11-S1, US-11-S2 |
| FR-12.2 | D-01–03 | **shall** notify approved and waitlisted users of a cancellation. | Must | US-11-S1 |
| FR-13.1 | D-01–03 | **shall** show the exact meeting point only to the organizer and approved participants. (also T-08) | Must | US-12-S1, US-12-S2 |
| FR-13.2 | D-01–03 | Others **shall** see only the public area; distances use its centre. (also T-08) | Must | US-12-S3, US-12-S4 |
| FR-13.3 | D-01–03 | A user who leaves or is removed **shall** lose access to the meeting point. (also T-08) | Must | US-12-S5 |
| **T-07** | | **Organization & club management** | | |
| FR-14.1 | D-01–02 | **shall** let only verified students request a club account with name, university and description. | Must | US-13-S1, US-13-S3 |
| FR-14.2 | D-01–02 | A club **shall** become visible after moderator approval (FR-51), with the requester as first administrator. | Must | US-13-S2 |
| FR-15.1 | D-01–02 | **shall** let club administrators accept or reject membership requests. | Must | US-14-S1 |
| FR-15.2 | D-01–02 | **shall** let club administrators remove members. | Must | US-14-S3 |
| FR-15.3 | D-01–02 | **shall** let club administrators appoint other administrators. | Must | US-14-S2 |
| FR-15.4 | D-01–02 | **shall** refuse member-list changes by non-administrators. | Must | US-14-S4 |
| FR-15.5 | D-01–02 | **shall** refuse to remove the last administrator. | Must | US-14-S5 |
| FR-16.1 | D-01–03 | **shall** let club administrators publish official events with the club badge. | Must | US-15-S1 |
| FR-16.2 | D-01–03 | **shall** let club administrators restrict an event to members and refuse others. | Must | US-15-S2 |
| FR-17.1 | D-02–03 | **shall** provide a club page with description and upcoming events. | Must | US-15-S3, US-34-S1 |
| FR-17.2 | D-02–03 | **shall** let users request membership on the club page. | Must | US-34-S2 |
| FR-17.3 | D-02–03 | The club page **should** show the member count. | Should | US-34-S1 |
| **T-08** | | **Discovery & search** | | |
| FR-18 | D-01–03 | **shall** list upcoming open and full listings by start time, full ones marked "Waitlist". | Must | US-16-S1 |
| FR-19 | D-01–03 | **shall** filter by category, date range, difficulty, cost and distance from a chosen point. | Must | US-16-S2, US-16-S3, US-16-S4 |
| FR-20.1 | D-02–03 | **shall** show listings on a map around the user's location when access is allowed. | Must | US-17-S1, US-17-S3 |
| FR-20.2 | D-02–03 | Without location access, **shall** centre the map on a chosen point. | Must | US-17-S2 |
| FR-21 | D-01–03 | **should** search title and description by keywords. | Should | US-35-S1, US-35-S2 |
| **T-09** | | **Participation management & notifications** | | |
| FR-22.1 | D-01–03 | **shall** accept one join request per user and listing, with an optional message. | Must | US-18-S1, US-18-S2 |
| FR-22.2 | D-01–03 | **shall** refuse requests to one's own or a started listing. | Must | US-18-S3 |
| FR-22.3 | D-01–03 | **shall** refuse a new request after a rejection for the same listing. | Must | US-18-S6 |
| FR-22.4 | D-01 | Requests pending at the start **shall** expire. | Must | US-18-S7 |
| FR-23.1 | D-01–03 | In *approval required* mode, **shall** let the organizer approve or reject each request. | Must | US-19-S1, US-19-S2, US-36-S4 |
| FR-23.2 | D-01–03 | In *open* mode, **shall** approve requests while places are free. | Must | US-36-S2 |
| FR-23.3 | D-01–03 | **shall** let the organizer change the join mode until the start. | Must | US-36-S5 |
| FR-23.4 | D-01 | On a change to *open*, **shall** approve pending requests in arrival order while places are free. | Must | US-36-S5 |
| FR-23.5 | D-01–03 | **shall** let the organizer remove a participant before the start, without a penalty for them. | Must | US-19-S5 |
| FR-24.1 | D-01 | Organizer, participants and active offers **shall** never exceed the capacity, also for simultaneous requests. | Must | US-18-S4, US-18-S5, US-19-S3, US-20-S9 |
| FR-24.2 | D-01 | Requests to a full listing **shall** join the waitlist in arrival order. | Must | US-20-S1, US-36-S3 |
| FR-24.3 | D-01 | When a listing becomes full, its pending requests **shall** move to the waitlist in order. | Must | US-19-S4 |
| FR-25.1 | D-01–03 | A freed place **shall** be offered to and reserved for the first person on the waitlist. | Must | US-20-S2, US-20-S6, US-20-S7 |
| FR-25.2 | D-01–03 | The offered person **shall** join only by confirming within 2 hours (30 minutes when the start is under 3 hours away). | Must | US-20-S2, US-20-S5, US-20-S8 |
| FR-25.3 | D-01–03 | A declined or expired offer **shall** pass to the next person without penalty. | Must | US-20-S3, US-20-S4 |
| FR-26.1 | D-01–03 | **shall** let participants withdraw a request or leave before the start. | Must | US-21-S1, US-21-S6 |
| FR-26.2 | D-01–03 | Leaving under 24 hours before the start **shall** count as a last-minute cancellation. | Must | US-21-S2, US-21-S4 |
| FR-26.3 | D-01–03 | No late cancellation **shall** be recorded after a promotion within 24 hours of the start or a schedule change. | Must | US-21-S3, US-21-S5 |
| FR-27.1 | D-01–03 | **shall** notify in-app of participation events (new request, leaving, approval, rejection, expiry, waitlisting, offers, removal). | Must | US-18-S1, US-19-S1, US-19-S4, US-20-S2, US-21-S1, US-22-S1, US-22-S5 |
| FR-27.2 | D-01–03 | **shall** notify in-app of activity events (change, cancellation, board message, reminder, attendance and rating opened). | Must | US-10-S1, US-11-S1, US-22-S3, US-38-S1, US-39-S1 |
| FR-27.3 | D-01–03 | **shall** notify in-app of trust and moderation events (no-show, decisions, content held, restored or removed, suspension, ban, reinstatement). | Must | US-28-S1, US-31-S1, US-33-S1, US-45-S1, US-45-S3 |
| FR-28.1 | D-01, D-03 | The Android app **shall** deliver the notifications of FR-27 as push notifications when allowed. | Must | US-22-S2 |
| FR-28.2 | D-01, D-03 | The app **shall** let users turn push off per event type; in-app notifications remain. | Must | US-38-S1, US-38-S2 |
| FR-29 | D-01–03 | **should** remind participants 24 and 2 hours before the start. | Should | US-22-S3 |
| FR-55.1 | D-01 | **should** allow at most 10 pending join requests per user (waitlisted ones excluded). | Should | US-43-S1, US-43-S3 |
| FR-55.2 | D-01 | **should** allow at most 30 join requests per user per day. | Should | US-43-S4 |
| FR-55.3 | D-01 | **should** allow at most 5 new listings per user per day. (also T-06) | Should | US-43-S2 |
| **T-10** | | **Activity message board** | | |
| FR-30 | D-01–03 | **shall** provide a board per listing that only the organizer and approved participants can read and write. | Must | US-23-S1, US-23-S2 |
| FR-31 | D-02–03 | New messages **should** appear within 10 seconds without a reload. | Should | US-23-S1 |
| FR-32.1 | D-01–03 | **should** let authors delete their messages. | Should | US-37-S1 |
| FR-32.2 | D-01–03 | **should** let only the organizer delete any message on the board. | Should | US-37-S2, US-37-S3 |
| **T-11** | | **Ratings & trust score** | | |
| FR-33.1 | D-01 | **shall** mark a listing completed after its end time. | Must | US-39-S1 |
| FR-33.2 | D-01–03 | **shall** let the organizer mark each participant attended or no-show within 24 hours after the end. | Must | US-39-S1, US-39-S2 |
| FR-33.3 | D-01 | Participants not marked within 24 hours **shall** count as attended. | Must | US-39-S3 |
| FR-34.1 | D-01–03 | **shall** open the rating window when attendance is final, not before. | Must | US-24-S5, US-39-S3 |
| FR-34.2 | D-01–03 | **shall** let each attendee rate every other attendee once with 1–5 stars while the window is open. | Must | US-24-S1, US-24-S4 |
| FR-34.3 | D-01–03 | No-shows and non-participants **shall** neither rate nor be rated. | Must | US-24-S3, US-39-S2 |
| FR-35.1 | D-01–03 | **shall** hide individual received ratings and count ratings only after the window closes. | Must | US-24-S2 |
| FR-35.2 | D-01–03 | **shall** show "New member" instead of a score until 3 ratings are received. | Must | US-25-S3, US-42-S4 |
| FR-36.1 | D-01–03 | **shall** show a trust score: average rating minus a penalty per event of FR-37. | Must | US-25-S1, US-25-S2 |
| FR-36.2 | D-01 | The score **shall** stay within 0–5 and penalise each event once. | Must | US-25-S6 |
| FR-36.3 | D-01–03 | **shall** recalculate the score when a dispute is accepted (FR-57.4). | Must | US-25-S7, US-45-S2 |
| FR-37.1 | D-01 | **shall** penalise each last-minute cancellation and no-show of a participant. | Must | US-25-S2, US-39-S2 |
| FR-37.2 | D-01 | **shall** penalise an organizer cancelling a listing with participants under 24 hours before the start. | Must | US-25-S4, US-25-S5 |
| FR-38.1 | D-01–03 | **should** let users block a user, who then no longer sees the blocker's listings. | Should | US-40-S1 |
| FR-38.2 | D-01–03 | Neither **should** be able to request to join the other's activities. | Should | US-40-S2 |
| FR-38.3 | D-01–03 | Participations from before the block **should** remain. | Should | US-40-S3 |
| FR-54.1 | D-01–03 | **should** show an "Often cancels" badge for 3 or more last-minute cancellations or no-shows in 90 days. | Should | US-42-S1, US-42-S2 |
| FR-54.2 | D-01–03 | The badge **should** disappear when fewer than 3 such events remain. | Should | US-42-S3 |
| FR-57.1 | D-01–03 | The no-show notification (FR-27.3) **should** say that it can be disputed and until when. | Should | US-45-S1 |
| FR-57.2 | D-01–03 | **should** let the participant dispute a no-show with an explanation while the window is open. | Should | US-45-S1 |
| FR-57.3 | D-01–02 | **should** let a moderator accept or reject a dispute. (also T-15) | Should | US-45-S2, US-45-S3 |
| FR-57.4 | D-01 | An accepted dispute **should** remove the no-show. | Should | US-45-S2 |
| **T-12** | | **Personalized recommendations (AI)** | | |
| FR-39.1 | D-01–04 | **shall** show up to 10 upcoming listings ranked by similarity to the user's interests and joined activities. | Must | US-26-S1; AI evaluation: ≥ 70% of the first 5 match an interest |
| FR-39.2 | D-01–04 | Recommendations **shall** exclude full, started, own, joined and blocked users' listings. | Must | US-26-S3 |
| FR-40 | D-01, D-04 | Without joined activities, **shall** recommend from profile interests. | Must | US-26-S2 |
| **T-13** | | **Natural-language listing creation (AI)** | | |
| FR-41.1 | D-02–04 | **shall** fill the listing form (title, category, date and time, location, capacity, difficulty, cost) from a description. | Must | US-27-S1; AI evaluation: ≥ 80% of filled fields correct |
| FR-41.2 | D-02–04 | Values not stated **shall** stay empty (e.g. no time for "morning"). | Must | US-27-S2, US-27-S6 |
| FR-42 | D-01–03 | A filled form **shall** be published only after the user confirms it. | Must | US-27-S1 |
| FR-43.1 | D-04 | **shall** accept Turkish and English descriptions. | Must | US-27-S3 |
| FR-43.2 | D-04 | **shall** resolve relative dates ("this Saturday") to calendar dates. | Must | US-27-S6 |
| **T-14** | | **Content moderation (AI)** | | |
| FR-44 | D-01, D-04 | **shall** classify new or edited listings, messages and bios as safe, spam, harassment or hate, sexual, or dangerous. | Must | US-28-S1, US-28-S2, US-28-S8; AI evaluation: precision ≥ 80%, recall ≥ 70% for "not safe" |
| FR-45.1 | D-01–03 | Unsafe content **shall** be hidden from others (except FR-45.3), queued for moderation and its author informed. | Must | US-28-S1, US-28-S6, US-28-S8 |
| FR-45.2 | D-01–03 | Flagged content **shall not** be deleted automatically. | Must | US-28-S4 |
| FR-45.3 | D-01–03 | A flagged edit of a listing with participants **shall** only remove it from discovery until reviewed. | Must | US-28-S7 |
| FR-46.1 | D-01 | Without the AI classification, **shall** queue content containing a listed keyword. | Must | US-28-S3 |
| FR-46.2 | D-01 | **shall** let moderators maintain the keyword list, effective for the next check. | Must | US-28-S9 |
| **T-15** | | **Admin & moderation panel** | | |
| FR-47.1 | D-01–03 | **shall** let users report a listing, message or user with a reason and optional comment. | Must | US-29-S1 |
| FR-47.2 | D-01–03 | A repeated report by the same user **shall not** create a second report. | Must | US-29-S2 |
| FR-48 | D-01–02 | **shall** show moderators one queue of reports, flagged content, club requests and disputes. | Must | US-30-S1 |
| FR-49.1 | D-01–02 | **shall** let moderators restore reported or flagged content. | Must | US-30-S2 |
| FR-49.2 | D-01–02 | **shall** let moderators remove content and notify the author with the reason. | Must | US-31-S1 |
| FR-50.1 | D-01–02 | **shall** let moderators suspend an account for a period or ban it; suspended users cannot sign in. | Must | US-31-S2, US-31-S3 |
| FR-50.2 | D-01–02 | On suspension, **shall** cancel the user's upcoming listings and notify participants. | Must | US-31-S2 |
| FR-50.3 | D-01–02 | **shall** let moderators reinstate an account. | Must | US-31-S4 |
| FR-51 | D-01–02 | **shall** let moderators approve or reject club requests. (also T-07) | Must | US-33-S1, US-33-S2 |
| FR-52 | D-01–02 | **should** let moderators maintain the recognised university domains. (also T-05) | Should | US-41-S1, US-41-S2 |
| FR-56.1 | D-01 | **should** refuse registration with a banned account's address, also after deletion. (also T-04, T-05) | Should | US-44-S1, US-44-S4 |
| FR-56.2 | D-01 | A university address **should** verify only one account and never again after a ban. (also T-04, T-05) | Should | US-44-S2, US-44-S3 |

58 groups, 135 requirements (112 Must, 23 Should). Listing states: draft, under review, open, full, started, completed, cancelled; only open and full accept requests. Request states: pending, approved, waitlisted, offered, rejected, expired, withdrawn, removed. Payment happens outside the app.

### 2.2 Non-functional Requirements

| ID | Quality attribute | Requirement | Applies to | Verification |
|---|---|---|---|---|
| NFR-01 | Security | Passwords **shall** be stored only as salted hashes, never in plain text. | FR-01, FR-02, FR-05 | Inspection |
| NFR-02 | Security | The server **shall** check identity and role on every protected request. | FR-03 | US-03-S1, US-03-S2, US-03-S3 |
| NFR-03.1 | Security | Sessions **shall** expire after 24 hours. | FR-02 | US-02-S3 |
| NFR-03.2 | Security | Sign-out **shall** end the session on the server. | FR-02 | US-02-S6 |
| NFR-04 | Security | Secrets **shall** never be in the repository. | Whole system | Secret scan |
| NFR-05.1 | Privacy | Only needed personal data **shall** be stored; no date of birth. | Whole system | Privacy checklist |
| NFR-05.2 | Privacy | Device location **shall** be used only after permission. | FR-20 | US-17-S2 |
| NFR-05.3 | Privacy | Only the processed text **shall** be sent to AI services, never account data or coordinates. | FR-39, FR-41, FR-44 | Inspection |
| NFR-06 | Performance | Search, detail and join **shall** answer within 500 ms for 95% of requests (1,000 listings, 20 users). | FR-18–FR-24 | Load test |
| NFR-07 | Performance | A form **shall** be filled from a description within 5 s in 90% of attempts. | FR-41 | US-27-S1; AI evaluation |
| NFR-08 | Usability | A first-time user **shall** join an activity and publish a listing, each in under 2 minutes. | FR-10, FR-18–FR-22 | Test with 5 students |
| NFR-09.1 | Usability | Error messages **shall** say what went wrong and how to fix it. | Whole system | Review |
| NFR-09.2 | Usability | Cancelling, leaving and deleting the account **shall** ask for confirmation. | FR-06, FR-12, FR-26 | US-06-S1, US-11-S3, US-21-S2 |
| NFR-10.1 | Usability | The web application **shall** work from 360 to 1920 px width. | D-02 | Check at 360, 768, 1920 px |
| NFR-10.2 | Usability | The interface **shall** be in English. | D-02, D-03 | Review |
| NFR-11 | Reliability | If an external service fails, other functions **shall** keep working with a fallback. | FR-28, FR-41, FR-44, FR-46 | US-22-S4, US-27-S4, US-28-S3 |
| NFR-12 | Reliability | Invalid input **shall** be refused and not stored. | Whole system | Invalid-input tests |
| NFR-14.1 | Portability | The web application **shall** work on current Chrome, Firefox and Safari. | D-02 | Browser tests |
| NFR-14.2 | Portability | The mobile application **shall** run on Android and iOS. | D-03 | Device tests |
| NFR-15.1 | Cost | Operation **shall** use only free tiers with usage limits. | Whole system | Dashboards |
| NFR-15.2 | Cost | Form filling **shall** be limited to 20 per user per day. | FR-41 | Test of the 21st request |
| NFR-16 | Availability | The system **shall** be reachable in the test week and demo. | D-05 | Health checks |
| NFR-17.1 | Security | AI-filled values **shall** pass the same validation as manual input. | FR-41 | US-27-S5 |
| NFR-17.2 | Security | ≥ 95% of misuse samples **shall** be handled as without the embedded instruction. | FR-41, FR-44 | US-28-S5 |
| NFR-18 | Security | All communication **shall** be encrypted. | Whole system | Plain-text test |
| NFR-19 | Privacy | No account **shall** be created before the privacy notice is acknowledged. | FR-01 | US-01-S1 |
| NFR-20 | Accountability | Moderator decisions **should** be logged with moderator, time and reason. | FR-49–FR-52, FR-57 | Log test |
| NFR-21 | Accessibility | Main web flows **should** meet WCAG 2.1 AA. | D-02 | Accessibility check |

NFR-13 moved to the Project Plan.

---

## 3. Use Cases

### 3.1 User Types

| ID | User type / actor | Description | Typical actions | Requirements |
|---|---|---|---|---|
| UT-01 | Visitor | Not signed in. | Register, sign in, see public listing data. | FR-01, FR-02, FR-05, FR-18, FR-58 |
| UT-02 | Participant | Every signed-in user. | Create, find and join activities; boards, ratings, reports. | FR-04, FR-06, FR-10, FR-19–FR-22, FR-26–FR-32, FR-34, FR-38–FR-42, FR-47, FR-53, FR-57 |
| UT-03 | Organizer | Publisher of a listing. | Edit, cancel, decide, mark attendance. | FR-09, FR-11–FR-13, FR-23, FR-33 |
| UT-04 | Verified Student | Participant with a verified university address. | Student-only activities, club requests. | FR-07, FR-08, FR-14 |
| UT-05 | Club Administrator | Verified student managing a club. | Members, official events. | FR-15–FR-17 |
| UT-06 | Moderator | Team member. | Queue, suspensions, clubs, lists. | FR-46, FR-48–FR-52, FR-56, FR-57 |
| UT-07 | Email Service | External system. | Verification and reset emails. | FR-05, FR-07 |
| UT-08 | Push Notification Service | External system. | Push to mobile devices. | FR-28 |
| UT-09 | AI Language Service | External system. | Fill forms, classify text. | FR-41, FR-43, FR-44 |
| UT-10 | Map Service | External system. | Maps, address positions. | FR-10, FR-20 |

Time-triggered steps belong to their use cases and have no actor.

### 3.2 User Scenarios

**Personas**

| ID | Name | Context | User type(s) |
|---|---|---|---|
| P-01 | Deniz | 21, student; hikes, friends do not. | UT-02, UT-04 |
| P-02 | Mert | 27, organises hikes and laser tag. | UT-03 |
| P-03 | Ayşe | 22, outdoor club president. | UT-04, UT-05 |
| P-04 | Lena | 23, exchange student. | UT-02 |
| P-05 | Can | Platform moderator. | UT-06 |
| P-06 | Kaan | Tries to misuse the platform. | UT-02 |

**Scenarios** (persona; requirements)

**SC-01 — Joining as a student** (P-01; FR-01, FR-04, FR-07, FR-08, FR-58). Deniz signs up, picks hiking and verifies her university address; her profile shows the badge.

**SC-02 — Describing a hike** (P-02; FR-10, FR-13, FR-41–FR-44). Mert describes a Saturday hike in one sentence, adds the missing start time and publishes; others see only the district.

**SC-03 — Joining the waitlist** (P-01; FR-18–FR-20, FR-22, FR-24). Deniz finds Mert's full hike on the map and becomes first on the waitlist.

**SC-04 — Moving up** (P-01; FR-25, FR-26, FR-28, FR-30). Someone leaves; Deniz confirms the pushed offer and asks a question on the board.

**SC-05 — Rating each other** (P-02; FR-33–FR-37). Mert marks one no-show; attendees rate each other and the no-show's score drops.

**SC-06 — A club event** (P-03; FR-09, FR-14–FR-16, FR-51). Ayşe's club is approved and she publishes a students-only night walk.

**SC-07 — A newcomer** (P-04; FR-04, FR-39, FR-40, FR-43). Lena gets recommendations from her interests and describes a listing in English.

**SC-08 — A spam listing** (P-05; FR-44, FR-45, FR-47–FR-50). A flagged, reported advert is removed and its author suspended.

**SC-09 — One place, two people** (P-01; FR-23, FR-24). Two simultaneous requests: one approved, one waitlisted.

**SC-10 — A last-minute place** (P-04; FR-25, FR-26). Lena confirms an offer within 30 minutes and later leaves without penalty.

**SC-11 — Open or approval** (P-02; FR-10, FR-23). Mert requires approval for a hard hike, then opens it.

**SC-12 — Always cancelling** (P-02; FR-26, FR-37, FR-54). Mert rejects a request with the "Often cancels" badge.

**SC-13 — Hunting the meeting point (misuse)** (P-06; FR-13). Kaan's searches reveal only the district.

**SC-14 — Evading rules (misuse)** (P-06; FR-45, FR-50, FR-55, FR-56). Kaan's manipulative listing is flagged and he is banned; where implemented, limits cap his requests and his addresses stay blocked.

**SC-15 — An unfair no-show** (P-01; FR-33, FR-57). Deniz disputes a wrong no-show and the penalty is removed.

**User stories linked to the Project Plan.** Acceptance criteria: Appendix A. Internal tasks T-01–T-03 have no stories.

| ID | Scenario | WBS activity | User story | Requirements |
|---|---|---|---|---|
| US-01 | SC-01 | WBS-4.1, 4.3, 4.4 | As a visitor, I want to register so that I can join activities. | FR-01, FR-58 |
| US-02 | SC-01 | WBS-4.1, 4.3, 4.4 | As a user, I want to sign in and out so that only I use my account. | FR-02 |
| US-03 | — | WBS-4.1 | As a user, I want role-based access so that others cannot change my data. | FR-03 |
| US-04 | SC-01, SC-07 | WBS-4.2, 4.3, 4.4 | As a user, I want a profile with interests so that I get suitable recommendations. | FR-04 |
| US-05 | SC-03 | WBS-4.2, 4.3, 4.4 | As a participant, I want to see others' profiles so that I can decide whom to join. | FR-53 |
| US-06 | — | WBS-4.1, 4.2 | As a user, I want to delete my account so that my data is removed. | FR-06 |
| US-07 | SC-01 | WBS-5.1, 5.2 | As a student, I want to verify my university address so that I get a badge. | FR-07, FR-08 |
| US-08 | SC-06 | WBS-5.1, 6.1 | As an organizer, I want to restrict an activity to students so that only they join. | FR-09 |
| US-09 | SC-02 | WBS-6.1–6.3 | As an organizer, I want to create a listing so that others can join. | FR-10 |
| US-10 | — | WBS-6.1–6.3 | As an organizer, I want to edit my listing so that its information is correct. | FR-11 |
| US-11 | — | WBS-6.1–6.3 | As an organizer, I want to cancel my activity so that participants know. | FR-12 |
| US-12 | SC-02, SC-13 | WBS-6.1–6.3, 8.1 | As a participant, I want the meeting point private so that strangers cannot find us. | FR-13 |
| US-13 | SC-06 | WBS-7.1, 7.2 | As a verified student, I want to request a club so that it can publish events. | FR-14 |
| US-14 | SC-06 | WBS-7.1, 7.2 | As a club administrator, I want to manage members so that the club is accurate. | FR-15 |
| US-15 | SC-06 | WBS-7.1, 7.2 | As a club administrator, I want official events so that students trust them. | FR-16, FR-17 |
| US-16 | SC-03 | WBS-8.1–8.3 | As a participant, I want to filter listings so that I find suitable ones. | FR-18, FR-19 |
| US-17 | SC-03 | WBS-8.1–8.3 | As a participant, I want a map so that I find nearby activities. | FR-20, NFR-05.2 |
| US-18 | SC-03, SC-09 | WBS-9.1, 9.3 | As a participant, I want to send a join request so that I can take part. | FR-22, FR-24 |
| US-19 | SC-11 | WBS-9.1, 9.3 | As an organizer, I want to decide on requests so that I choose who joins. | FR-23, FR-24 |
| US-20 | SC-03, SC-04, SC-10 | WBS-9.1–9.3 | As a waitlisted person, I want to confirm offers so that I join only when free. | FR-24, FR-25 |
| US-21 | SC-04, SC-10 | WBS-9.1, 9.3 | As a participant, I want to leave so that my place is freed. | FR-26 |
| US-22 | SC-04 | WBS-9.2, 9.3 | As a user, I want notifications so that I miss nothing. | FR-27, FR-28, FR-29 |
| US-23 | SC-04 | WBS-10.1, 10.2 | As a participant, I want a message board so that we coordinate. | FR-30, FR-31 |
| US-24 | SC-05 | WBS-11.1, 11.2 | As an attendee, I want to rate others so that reliability is visible. | FR-34, FR-35 |
| US-25 | SC-05, SC-12 | WBS-11.1, 11.2 | As a user, I want trust scores so that I can judge others. | FR-35, FR-36, FR-37 |
| US-26 | SC-07 | WBS-12.1 | As a participant, I want recommendations so that I need not search. | FR-39, FR-40 |
| US-27 | SC-02, SC-07 | WBS-13.1, 13.2 | As an organizer, I want to describe my activity so that the form is filled for me. | FR-41, FR-42, FR-43 |
| US-28 | SC-02, SC-08, SC-14 | WBS-14.1 | As a moderator, I want harmful content detected so that it is hidden before review. | FR-44, FR-45, FR-46 |
| US-29 | SC-08 | WBS-15.1, 15.2 | As a user, I want to report problems so that moderators act. | FR-47 |
| US-30 | SC-08 | WBS-15.1, 15.2 | As a moderator, I want one queue so that I resolve items. | FR-48, FR-49 |
| US-31 | SC-08, SC-14 | WBS-15.1, 15.2 | As a moderator, I want to remove content and suspend users for safety. | FR-49, FR-50 |
| US-32 | — | WBS-4.1, 4.3, 4.4 | As a user, I want to reset my password so that I keep my account. | FR-02, FR-05 |
| US-33 | SC-06 | WBS-7.1, 15.1, 15.2 | As a moderator, I want to approve clubs so that only real clubs publish. | FR-51 |
| US-34 | SC-06 | WBS-7.1, 7.2 | As a student, I want to request club membership so that I join the club. | FR-17 |
| US-35 | — | WBS-8.1–8.3 | As a participant, I want keyword search so that I find a specific activity. | FR-21 |
| US-36 | SC-11 | WBS-6.1, 9.1, 9.3 | As an organizer, I want to choose the join mode so that open events need no work. | FR-10, FR-23, FR-24 |
| US-37 | — | WBS-10.1, 10.2 | As a board member, I want to delete messages so that mistakes are removed. | FR-32 |
| US-38 | SC-04 | WBS-9.2, 9.3 | As a mobile user, I want push settings per event type so that alerts stay relevant. | FR-28 |
| US-39 | SC-05, SC-15 | WBS-11.1, 11.2 | As an organizer, I want to mark attendance so that only attendees rate. | FR-33, FR-34, FR-37 |
| US-40 | — | WBS-11.1, 11.2 | As a user, I want to block someone so that we do not meet again. | FR-38 |
| US-41 | — | WBS-5.1, 15.1, 15.2 | As a moderator, I want to maintain university domains without code changes. | FR-52 |
| US-42 | SC-12 | WBS-11.1, 11.2 | As a user, I want an "Often cancels" badge so that I avoid unreliable people. | FR-35, FR-54 |
| US-43 | SC-14 | WBS-6.1, 9.1 | As an organizer, I want per-user limits so that spammers cannot flood. | FR-55 |
| US-44 | SC-14 | WBS-4.1, 15.1 | As a moderator, I want banned addresses blocked so that bans hold. | FR-56 |
| US-45 | SC-15 | WBS-11.1, 11.2, 15.2 | As a participant, I want to dispute a no-show so that my score is fair. | FR-36, FR-57 |

### 3.3 Use Case Diagrams

Dashed arrows show «include» and «extend»; sources are in `docs/diagrams/`.

#### 3.3.1 Whole-System Use Case Diagram

![uc-whole-system](images/uc-whole-system.png)

Organizer and Verified Student specialise Participant, and Club Administrator specialises Verified Student (bold "is a" arrows); they are drawn only for their own use cases; UC-17 starts when content is saved.

#### 3.3.2 Account & school email verification

![uc-account](images/uc-account.png)

**Covers:** T-04, T-05. Saved bios are checked (UC-02 «include» UC-17).

#### 3.3.3 Activity listings & natural-language creation

![uc-listings](images/uc-listings.png)

**Covers:** T-06, T-13. UC-05 optionally extends UC-04; saved listings are checked (UC-04, UC-06 «include» UC-17).

#### 3.3.4 Clubs

![uc-clubs](images/uc-clubs.png)

**Covers:** T-07. A moderator approves club requests in UC-19.

#### 3.3.5 Discovery & recommendations

![uc-discovery](images/uc-discovery.png)

**Covers:** T-08, T-12.

#### 3.3.6 Participation & notifications

![uc-participation](images/uc-participation.png)

**Covers:** T-09. Requests, decisions and offers notify users (UC-09, UC-10, UC-11 «include» UC-12).

#### 3.3.7 Message board, ratings & trust

![uc-board-ratings](images/uc-board-ratings.png)

**Covers:** T-10, T-11. Messages are checked (UC-13 «include» UC-17); rating follows final attendance.

#### 3.3.8 Moderation & administration

![uc-moderation](images/uc-moderation.png)

**Covers:** T-14, T-15. Checks and reports fill the UC-19 queue; decisions notify users (UC-19 «include» UC-12).

### 3.4 Use Cases

#### 3.4.1 Use Case Coverage Matrix

| Task | Requirements | Use cases | Scenarios |
|---|---|---|---|
| T-01–T-03 | Internal (NFR-04, NFR-16) | — | — |
| T-04 | FR-01–FR-06, FR-53, FR-56, FR-58 | UC-01–UC-03, UC-06, UC-08, UC-10, UC-19 | SC-01, SC-07, SC-14 |
| T-05 | FR-07–FR-09, FR-52, FR-56 | UC-01, UC-03, UC-04, UC-09, UC-19 | SC-01, SC-06, SC-14 |
| T-06 | FR-09–FR-13, FR-55 | UC-04, UC-06, UC-08, UC-09 | SC-02, SC-06, SC-11, SC-13, SC-14 |
| T-07 | FR-14–FR-17, FR-51 | UC-07, UC-09, UC-19 | SC-06 |
| T-08 | FR-13, FR-18–FR-21 | UC-04, UC-08 | SC-02, SC-03, SC-13 |
| T-09 | FR-22–FR-29, FR-55 | UC-04, UC-09–UC-12 | SC-03, SC-04, SC-09–SC-12, SC-14 |
| T-10 | FR-30–FR-32 | UC-13 | SC-04 |
| T-11 | FR-33–FR-38, FR-54, FR-57 | UC-06, UC-09, UC-10, UC-14, UC-15, UC-19 | SC-05, SC-12, SC-15 |
| T-12 | FR-39, FR-40 | UC-16 | SC-07 |
| T-13 | FR-41–FR-43 | UC-05 | SC-02, SC-07 |
| T-14 | FR-44–FR-46 | UC-02, UC-04, UC-06, UC-13, UC-17, UC-19 | SC-02, SC-08, SC-14 |
| T-15 | FR-47–FR-52, FR-56, FR-57 | UC-01, UC-03, UC-14, UC-15, UC-18, UC-19 | SC-06, SC-08, SC-14, SC-15 |

Each use case gives actors, tasks, requirements, pre-condition, main flow (A = actor, S = system), alternative (A#) and exception (E#) flows with their branching step, and post-condition.

#### 3.4.2 UC-01 — Register and Sign In

**Actors** UT-01 Visitor; UT-07 Email Service; **Tasks** T-04, T-05, T-15; **Requirements** FR-01, FR-02, FR-05, FR-56, FR-58; **Pre** not signed in.

1. A: Enters name, email, password, 18+ declaration, privacy consent. 2. S: Validates (NFR-19). 3. S: Creates the account, signs in.

**A1 (1)** Sign in. **A2 (1)** Reset password by email (FR-05). **E1 (2)** Address registered or banned: refused. **E2 (A1)** Five failures: blocked 15 minutes (FR-02.3).

**Post-condition:** signed in.

#### 3.4.3 UC-02 — Manage Profile and Account

**Actors** UT-02 Participant; **Tasks** T-04, T-14; **Requirements** FR-04, FR-06, FR-44, FR-53; **Pre** signed in.

1. A: Edits the profile. 2. S: Validates, checks the bio (UC-17). 3. S: Shows it.

**A1 (1)** Delete the account with password (FR-06). **A2 (1)** View another profile (FR-53.1). **E1 (2)** Invalid photo: kept old. **E2 (2)** Bio flagged: hidden.

**Post-condition:** profile updated or account deleted.

#### 3.4.4 UC-03 — Verify School Email

**Actors** UT-02 Participant; UT-07 Email Service; **Tasks** T-04, T-05, T-15; **Requirements** FR-07, FR-08, FR-56; **Pre** signed in, not verified.

1. A: Enters a university address. 2. S: Checks the domain, emails a link. 3. A: Opens it. 4. S: Marks verified, shows the badge.

**A1 (2)** Resend: old link invalid. **E1 (2)** Unknown, used or banned address: refused (FR-56.2). **E2 (4)** Expired or used link: new link offered.

**Post-condition:** verified student.

#### 3.4.5 UC-04 — Create Activity Listing

**Actors** UT-02 Participant, then UT-03 Organizer; UT-10 Map Service; **Tasks** T-05, T-06, T-08, T-09, T-14; **Requirements** FR-09, FR-10, FR-13, FR-44, FR-55; **Pre** signed in, not suspended.

1. A: Fills the form, meeting point, join mode and optional audience (FR-09, FR-10.1). 2. S: Validates, checks the text (UC-17). 3. S: Publishes; exact point private (FR-13).

**A1 (1)** Fill from a description (UC-05). **A2 (1)** Use device location. **E1 (2)** Invalid input: fields marked. **E2 (2)** Flagged: hidden. **E3 (1)** Daily limit: refused (FR-55.3).

**Post-condition:** the user organises the listing.

#### 3.4.6 UC-05 — Create Listing from a Description

**Actors** UT-02 Participant; UT-09 AI Language Service; **Tasks** T-13; **Requirements** FR-41, FR-42, FR-43; **Pre** the UC-04 form is open.

1. A: Types a description. 2. S: Fills stated fields only (FR-41, FR-43). 3. A: Reviews, publishes in UC-04 (FR-42).

**E1 (2)** AI unavailable or limit reached: manual form (NFR-11, NFR-15.2). **E2 (2)** Embedded instructions: treated as text; values validated (NFR-17.1).

**Post-condition:** nothing published without confirmation.

#### 3.4.7 UC-06 — Edit or Cancel Listing

**Actors** UT-03 Organizer; **Tasks** T-04, T-06, T-11, T-14; **Requirements** FR-03, FR-11, FR-12, FR-37, FR-44; **Pre** own listing, not started.

1. A: Changes values. 2. S: Validates, checks text (UC-17), saves. 3. S: Notifies participants of schedule changes.

**A1 (1)** Cancel; participants notified (FR-12), late cancellation penalised (FR-37.2). **E1 (2)** Capacity too low: refused (FR-11.3). **E2 (2)** Flagged: held.

**Post-condition:** listing updated or cancelled.

#### 3.4.8 UC-07 — Manage Club and Publish Official Event

**Actors** UT-04 Verified Student, UT-05 Club Administrator; UT-02 Participant; **Tasks** T-07; **Requirements** FR-14–FR-17; **Pre** verified student or club administrator.

1. A: Requests a club. 2. S: After approval (UC-19 A2), makes the requester administrator. 3. A: Manages members (FR-15). 4. A: Publishes official events, optionally members-only (UC-04, FR-16).

**A1 (3)** Membership request (FR-17.2). **A2 (3)** Remove a member. **E1 (2)** Rejected: requester notified. **E2 (3)** Last administrator: refused.

**Post-condition:** active club with badge events.

#### 3.4.9 UC-08 — Discover Activities

**Actors** UT-02 Participant, UT-01 Visitor; UT-10 Map Service; **Tasks** T-04, T-06, T-08; **Requirements** FR-13, FR-18–FR-21, FR-53; **Pre** none.

1. A: Opens Discover. 2. S: Lists and maps listings by public area. 3. A: Filters or searches, opens one. 4. S: Shows details, organizer profile and "Request to join" (UC-09).

**A1 (2)** No location: chosen point. **A2 (4)** Visitor: asked to sign in. **E1 (3)** No results: clear filters.

**Post-condition:** a matching listing is shown.

#### 3.4.10 UC-09 — Request to Join Activity

**Actors** UT-02 Participant; **Tasks** T-05, T-06, T-07, T-09, T-11; **Requirements** FR-09, FR-16, FR-22–FR-24, FR-38, FR-55; **Pre** signed in, listing not started.

1. A: Requests to join, optionally with a message. 2. S: Checks restrictions and limits. 3. S: Records it; approves if *open* with a free place. 4. S: Notifies (UC-12).

**A1 (3)** Full: waitlisted with position. **A2 (3)** Approval required: UC-10. **E1 (2)** Not allowed: refused with reason. **E2 (2)** Existing request: status shown.

**Post-condition:** one request per user and listing.

#### 3.4.11 UC-10 — Review Join Requests

**Actors** UT-03 Organizer; **Tasks** T-04, T-09, T-11; **Requirements** FR-23, FR-24, FR-53, FR-54; **Pre** own listing with pending requests.

1. A: Opens requests. 2. S: Shows messages, profiles, badges. 3. A: Approves or rejects. 4. S: Notifies (UC-12).

**A1 (1)** Switch to open; pending requests approved in order (FR-23.4). **A2 (4)** Full: pending requests waitlisted. **E1 (3)** No place: refused.

**Post-condition:** capacity never exceeded.

#### 3.4.12 UC-11 — Leave Activity and Promote from Waitlist

**Actors** UT-02 Participant; UT-03 Organizer; **Tasks** T-09; **Requirements** FR-23, FR-25, FR-26; **Pre** approved or waiting; not started.

1. A: Leaves after confirmation. 2. S: Records a late cancellation if applicable (FR-26). 3. S: Offers the place to the first waitlisted person. 4. A (offered person): Confirms in time. 5. S: Approves them.

**A1 (1)** Withdraw: no penalty. **A2 (1)** Organizer removes a participant: step 3 (FR-23.5). **A3 (4)** Declined or expired: next person. **E1 (4)** Start reached: offer ends.

**Post-condition:** place taken by a confirmer or free.

#### 3.4.13 UC-12 — Receive Notifications

**Actors** UT-02 Participant; UT-08 Push Notification Service; **Tasks** T-09; **Requirements** FR-27–FR-29; **Pre** an FR-27 event, or a start in 24 or 2 hours.

1. S: Creates in-app notifications. 2. S: Pushes where allowed. 3. A: Opens one. 4. S: Shows its target.

**A1 (2)** Push off: in-app only (FR-28.2). **E1 (2)** Push service down: retried; in-app kept (NFR-11).

**Post-condition:** every affected user notified in-app.

#### 3.4.14 UC-13 — Use Activity Message Board

**Actors** UT-02 Participant (approved), UT-03 Organizer; **Tasks** T-10, T-14; **Requirements** FR-30–FR-32, FR-44; **Pre** organizer or approved participant.

1. A: Sends a message. 2. S: Checks it (UC-17), shows it and notifies members. 3. S: Shows others' new messages (FR-31).

**A1 (1)** Delete a message (FR-32). **E1 (1)** Not approved: board closed. **E2 (2)** Flagged: hidden until reviewed.

**Post-condition:** message visible or held.

#### 3.4.15 UC-14 — Rate Participants after Activity

**Actors** UT-02 Participant, UT-03 Organizer as attendees; **Tasks** T-11, T-15; **Requirements** FR-34, FR-35, FR-38, FR-57; **Pre** attendance final, window open.

1. A: Opens the rating notification. 2. S: Lists attendees. 3. A: Gives 1–5 stars each. 4. S: Stores them hidden.

**A1 (3)** Block an attendee. **A2 (instead of 1)** A no-show cannot rate; disputes from the no-show notification while the window is open (UC-19 A4). **E1 (1)** Window closed or not an attendee: refused. **E2 (3)** Second rating: refused.

**Post-condition:** ratings stored and hidden.

#### 3.4.16 UC-15 — Mark Attendance

**Actors** UT-03 Organizer; **Tasks** T-11, T-15; **Requirements** FR-33, FR-36, FR-37, FR-54, FR-57; **Pre** the activity has ended and is completed (FR-33.1).

1. A: Marks each participant within 24 hours. 2. S: Notifies no-shows (FR-27.3, FR-57.1), opens rating (UC-14). 3. S: After the window, updates scores and badges.

**A1 (1)** Partly marked: unmarked participants count as attended; no-shows remain (FR-33.3). **E1 (1)** After 24 hours: refused.

**Post-condition:** attendance final.

#### 3.4.17 UC-16 — Get Activity Recommendations

**Actors** UT-02 Participant; **Tasks** T-12; **Requirements** FR-39, FR-40; **Pre** signed in.

1. A: Opens home. 2. S: Shows up to 10 recommendations (FR-39), from interests if nothing joined (FR-40). 3. A: Opens one (UC-08 step 4).

**E1 (2)** No interests: asked to choose (UC-02). **E2 (2)** No suitable listing: link to Discover.

**Post-condition:** no excluded listing shown (FR-39.2).

#### 3.4.18 UC-17 — Check Content Automatically

**Actors** UT-09 AI Language Service; started by the system from UC-02, UC-04, UC-06, UC-13; **Tasks** T-14; **Requirements** FR-44–FR-46; **Pre** a listing, message or bio was saved.

1. S: Has the text classified (FR-44). 2. S: Publishes safe content.

**A1 (2)** Not safe: handled as FR-45, queued for UC-19. **E1 (1)** AI unavailable: keyword list (FR-46.1).

**Post-condition:** published or held; nothing deleted.

#### 3.4.19 UC-18 — Report Content or User

**Actors** UT-02 Participant; **Tasks** T-15; **Requirements** FR-47; **Pre** signed in.

1. A: Reports a listing, message or profile with a reason. 2. S: Queues and confirms it.

**E1 (2)** Already reported: existing report shown (FR-47.2).

**Post-condition:** report queued.

#### 3.4.20 UC-19 — Review Reports and Flagged Content

**Actors** UT-06 Moderator; **Tasks** T-04, T-05, T-07, T-11, T-14, T-15; **Requirements** FR-03, FR-46, FR-48–FR-52, FR-56, FR-57; **Pre** moderator role.

1. A: Opens the queue. 2. A: Restores or removes an item. 3. A: Optionally suspends or bans the author. 4. S: Applies it, notifies users (UC-12), logs it if NFR-20 is implemented.

**A1 (3)** Reinstate (FR-50.3). **A2 (2)** Club request (FR-51). **A3 (1)** Domains or keywords (FR-52, FR-46.2). **A4 (2)** No-show dispute (FR-57.3). **E1 (2)** Already handled: decision shown.

**Post-condition:** decision recorded, users notified; logged (NFR-20) and banned addresses blocked (FR-56) where implemented.

---

## 4. User Interface Model

Nine screens cover the main workflows on web and mobile.

| Screen ID | Screen | User stories | Project Plan component | Requirements / use cases |
|---|---|---|---|---|
| UI-01 | Sign up and sign in | US-01, US-02, US-32 | T-04 | FR-01, FR-02, FR-05, FR-58; UC-01 |
| UI-02 | Discover (list and map) | US-16, US-17, US-35 | T-08 | FR-18–FR-21; UC-08 |
| UI-03 | Listing detail | US-05, US-12, US-18 | T-06, T-09 | FR-13, FR-22, FR-24; UC-08, UC-09 |
| UI-04 | Create listing | US-08, US-09, US-27, US-36 | T-06, T-13 | FR-09, FR-10, FR-41, FR-42; UC-04, UC-05 |
| UI-05 | Join requests | US-19, US-36, US-42 | T-09 | FR-23, FR-24, FR-54; UC-10 |
| UI-06 | Message board | US-23, US-37 | T-10 | FR-30–FR-32; UC-13 |
| UI-07 | Attendance and rating | US-24, US-39, US-45 | T-11 | FR-33, FR-34, FR-57; UC-14, UC-15 |
| UI-08 | Profile and verification | US-04, US-07, US-25 | T-04, T-05, T-11 | FR-04, FR-07, FR-08, FR-36; UC-02, UC-03 |
| UI-09 | Moderation queue | US-30, US-31, US-33 | T-15 | FR-48–FR-51; UC-19 |

### 4.1 UI-01 — Sign up and sign in

![ui-01-sign-in](images/ui-01-sign-in.png)

Sign-in and sign-up tabs; sign-up asks for the 18+ declaration and privacy consent. Errors appear under fields.

### 4.2 UI-02 — Discover

![ui-02-discover](images/ui-02-discover.png)

Filters and search above a list and a map; full listings show "Waitlist", pins mark public areas.

### 4.3 UI-03 — Listing detail

![ui-03-listing-detail](images/ui-03-listing-detail.png)

The button follows the user's state: request, join waitlist, confirm offer with countdown, or leave. Only approved users see the meeting point and board.

### 4.4 UI-04 — Create listing

![ui-04-create-listing](images/ui-04-create-listing.png)

"Fill in" completes the FR-10.1 fields from a description and highlights them; "Publish" needs a valid form.

### 4.5 UI-05 — Join requests

![ui-05-join-requests](images/ui-05-join-requests.png)

Requests with message, score and badges; the organizer approves, rejects, sees the waitlist or changes the join mode.

### 4.6 UI-06 — Message board

![ui-06-message-board](images/ui-06-message-board.png)

Messages appear automatically; authors and the organizer delete them; held ones show "Under review".

### 4.7 UI-07 — Attendance and rating

![ui-07-attendance-rating](images/ui-07-attendance-rating.png)

The organizer marks attendance; attendees then give stars, and a no-show sees a "Dispute" form.

### 4.8 UI-08 — Profile and verification

![ui-08-profile](images/ui-08-profile.png)

Photo, bio, interests, score and badges; the owner edits, verifies a university address or deletes the account.

### 4.9 UI-09 — Moderation queue

![ui-09-moderation-queue](images/ui-09-moderation-queue.png)

Moderators filter the queue, open an item and restore, remove, suspend, ban or decide a club request or dispute with a reason.

---

## 5. Flow Diagrams

### 5.1 General Data Model

![erd](images/erd.png)

| Entity | Key attributes | Relationships |
|---|---|---|
| User | id (PK), email, name, role, verified university (FK) | organises listings, sends requests |
| University | id (PK), name, domains | 0..1 per user; restricts listings, owns clubs |
| Category | id (PK), key, name | classifies listings; chosen as interests |
| Interest | user (FK), category (FK), level | User–Category |
| Club | id (PK), name, university (FK), status | has members; publishes official listings |
| Membership | user (FK), club (FK), admin flag, status | User–Club, at least one admin |
| Listing | id (PK), organizer (FK), category (FK), club (FK, optional), start, capacity, point, area, join mode, audience, status | has requests, messages, ratings |
| JoinRequest | id (PK), listing (FK), user (FK), status, time, offer deadline | one per user and listing; time orders the waitlist |
| Message | id (PK), listing (FK), author (FK, optional), text, status | on one listing's board |
| Rating | listing (FK), rater (FK, optional), rated (FK), stars | one per pair and listing |
| Notification | id (PK), user (FK), type, target, read | many per user |
| Report | id (PK), case (FK), reporter (FK), reason | many per case |
| ModerationCase | id (PK), item, status, decision | one open case per item |
| Block | blocker (FK), blocked (FK) | User–User |

Flagged content keeps its row with a status (FR-45.2).

### 5.2 Important Data Considerations

| Interface | Format / mechanism | Reason | Constraints |
|---|---|---|---|
| Clients ↔ server | JSON over HTTPS (REST) | One API for web and mobile | Validated; UTF-8; ISO 8601 times |
| Board updates | Polling every 10 s | Simple on free hosting | Only new or changed messages (FR-31) |
| Server → push service | JSON per notification | Android push (FR-28) | Retried; in-app copy kept |
| Server ↔ AI service | JSON, text only | Moderation, form filling, recommendations | No account data (NFR-05.3); timeout |
| Server → email service | Single-use link | Verification, reset | Expiry (FR-05.2, FR-07.3) |
| Clients ↔ map service | Tiles, address search | Maps | Exact point only for permitted users (FR-13) |

### 5.3 Data Flow Diagrams

#### 5.3.1 Level 0

![dfd-level-0](images/dfd-level-0.png)

GetIn (process 0) receives account data, listings, requests, messages, ratings and club requests from users and decisions from moderators, and returns statuses, listings, notifications and the queue. It sends text to the AI service, links to the email service, notifications to the push service, and uses map tiles.

#### 5.3.2 Level 1

![dfd-level-1](images/dfd-level-1.png)

Each process keeps its store: 1.0 accounts (D1), 2.0 listings (D2), 4.0 join requests (D3), 5.0 messages and notifications (D4, D5), 6.0 moderation cases (D7), 7.0 ratings (D6), 8.0 clubs (D8). 3.0 reads D1–D3 for discovery and recommendations. Only the main flows are drawn: every process also returns its result to the user and sends events to 5.0, and 6.0 also checks bios (1.0) and club requests (8.0).

#### 5.3.3 Level 2 — 4.0 Manage participation

![dfd-level-2](images/dfd-level-2.png)

4.1 Check eligibility reads D1, D2, D3, D8 and refuses ineligible requests; 4.2 Place request writes D3 as approved, pending or waitlisted; 4.3 Decide request applies the organizer's decision; 4.4 Manage offers handles freed places, confirmations and expiry; each returns the request status and informs 5.0. Inputs and outputs match process 4.0.

### 5.4 State Diagrams

States follow Section 2.1; transitions cite their requirement where one applies. Moderator removal hides a listing (FR-45.2).

#### 5.4.1 Listing

![state-listing](images/state-listing.png)

#### 5.4.2 Join request

![state-join-request](images/state-join-request.png)

### 5.5 Activity Diagram — Joining and the Waitlist

![activity-participation](images/activity-participation.png)

Swimlanes for participant, system and organizer (UC-09–UC-11).

---

## Appendix A — User Story Acceptance Criteria

Acceptance criteria are Gherkin scenarios in [`tests/features/`](../tests/features/), one file per task, each with an ID (`US-##-S#`) used in Verification columns.
