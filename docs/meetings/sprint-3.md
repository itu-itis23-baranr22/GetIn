# Sprint 3 (2026-11-23 to 2026-12-04)

Participants of all meetings below: Elif Işıl Özhan, Aleyna Polat, Elif Züleyha Taçyıldız, Hakan Taha Işık, Rojhat Baran.

## Sprint planning: 2026-11-25

Scope of the sprint in the Project Plan:

- **Backend:** [#40](https://github.com/itu-itis23-baranr22/GetIn/issues/40) club and organization API, [#42](https://github.com/itu-itis23-baranr22/GetIn/issues/42) notification service, [#45](https://github.com/itu-itis23-baranr22/GetIn/issues/45) message board API.
- **Web and mobile:** [#39](https://github.com/itu-itis23-baranr22/GetIn/issues/39) verification UI, [#41](https://github.com/itu-itis23-baranr22/GetIn/issues/41) web discovery page, [#46](https://github.com/itu-itis23-baranr22/GetIn/issues/46) message board UI, [#47](https://github.com/itu-itis23-baranr22/GetIn/issues/47) rating UI. [#43](https://github.com/itu-itis23-baranr22/GetIn/issues/43) mobile discovery and [#44](https://github.com/itu-itis23-baranr22/GetIn/issues/44) participation and notification UI start here and end in Sprint 4.
- **AI:** [#48](https://github.com/itu-itis23-baranr22/GetIn/issues/48) natural-language listing extraction, [#35](https://github.com/itu-itis23-baranr22/GetIn/issues/35) recommendation engine.
- **Deployment and reports:** [#37](https://github.com/itu-itis23-baranr22/GetIn/issues/37) cloud deployment, [#38](https://github.com/itu-itis23-baranr22/GetIn/issues/38) Software Design Report (due 7 Dec).
- **Carried over from Sprint 2:** see the [Sprint 2 review](sprint-2.md#sprint-review-2026-11-25).

## Weekly sync: 2026-12-02

State of the project:

- Merged since the last meeting, backend: listing CRUD ([#66](https://github.com/itu-itis23-baranr22/GetIn/issues/66)), school email verification and participation ([#76](https://github.com/itu-itis23-baranr22/GetIn/issues/76)), profile and interests ([#67](https://github.com/itu-itis23-baranr22/GetIn/issues/67)), account deletion ([#68](https://github.com/itu-itis23-baranr22/GetIn/issues/68)), notifications ([#71](https://github.com/itu-itis23-baranr22/GetIn/issues/71)), message board ([#72](https://github.com/itu-itis23-baranr22/GetIn/issues/72)), moderation API ([#78](https://github.com/itu-itis23-baranr22/GetIn/issues/78)), natural-language extraction ([#89](https://github.com/itu-itis23-baranr22/GetIn/issues/89)), recommendations ([#90](https://github.com/itu-itis23-baranr22/GetIn/issues/90)), search ([#97](https://github.com/itu-itis23-baranr22/GetIn/issues/97)).
- Merged since the last meeting, clients: web UI stack ([#77](https://github.com/itu-itis23-baranr22/GetIn/issues/77)), mobile navigation ([#82](https://github.com/itu-itis23-baranr22/GetIn/issues/82)), web auth and profile ([#91](https://github.com/itu-itis23-baranr22/GetIn/issues/91)).
- Requirements Analysis v1.0 was released on 29 Nov.
- The first release to production ([#94](https://github.com/itu-itis23-baranr22/GetIn/issues/94)) was merged the same evening. The web client, API and database went live.

## Sprint review: 2026-12-09

14 of the 32 issues in the milestone were closed and 35 pull requests were merged. The full closing note is a comment on [#18](https://github.com/itu-itis23-baranr22/GetIn/issues/18).

**Completed**

- Backend: [#24](https://github.com/itu-itis23-baranr22/GetIn/issues/24) auth, [#25](https://github.com/itu-itis23-baranr22/GetIn/issues/25) profile and interests, [#28](https://github.com/itu-itis23-baranr22/GetIn/issues/28) listing CRUD, [#29](https://github.com/itu-itis23-baranr22/GetIn/issues/29) school email verification, [#33](https://github.com/itu-itis23-baranr22/GetIn/issues/33) search, [#34](https://github.com/itu-itis23-baranr22/GetIn/issues/34) participation and waitlist, [#40](https://github.com/itu-itis23-baranr22/GetIn/issues/40) clubs, [#45](https://github.com/itu-itis23-baranr22/GetIn/issues/45) message board.
- AI: [#35](https://github.com/itu-itis23-baranr22/GetIn/issues/35) recommendation engine, [#48](https://github.com/itu-itis23-baranr22/GetIn/issues/48) natural-language extraction.
- Web and mobile: [#2](https://github.com/itu-itis23-baranr22/GetIn/issues/2) web project structure, [#3](https://github.com/itu-itis23-baranr22/GetIn/issues/3) web UI stack, [#26](https://github.com/itu-itis23-baranr22/GetIn/issues/26) web auth and profile, [#4](https://github.com/itu-itis23-baranr22/GetIn/issues/4) mobile navigation.
- [#51](https://github.com/itu-itis23-baranr22/GetIn/issues/51) admin and moderation API, planned for Sprint 4, was finished early.

**Carried over to Sprint 4 (late, 14 issues)**

- In review: [#20](https://github.com/itu-itis23-baranr22/GetIn/issues/20) API contract, [#21](https://github.com/itu-itis23-baranr22/GetIn/issues/21) CI pipeline, [#30](https://github.com/itu-itis23-baranr22/GetIn/issues/30) web listing form, [#39](https://github.com/itu-itis23-baranr22/GetIn/issues/39) verification UI, [#42](https://github.com/itu-itis23-baranr22/GetIn/issues/42) notification service, [#46](https://github.com/itu-itis23-baranr22/GetIn/issues/46) message board UI, [#88](https://github.com/itu-itis23-baranr22/GetIn/issues/88) NUL characters return 500.
- Not started, because the APIs they use were merged late in the sprint: [#27](https://github.com/itu-itis23-baranr22/GetIn/issues/27) mobile auth and profile, [#31](https://github.com/itu-itis23-baranr22/GetIn/issues/31) mobile listing form, [#32](https://github.com/itu-itis23-baranr22/GetIn/issues/32) club pages, [#41](https://github.com/itu-itis23-baranr22/GetIn/issues/41) web discovery page, [#47](https://github.com/itu-itis23-baranr22/GetIn/issues/47) rating UI.
- Partly done: [#37](https://github.com/itu-itis23-baranr22/GetIn/issues/37) cloud deployment (Android build and email open), [#23](https://github.com/itu-itis23-baranr22/GetIn/issues/23) test strategy.

**Continuing in Sprint 4 (as planned, 4 issues):** [#22](https://github.com/itu-itis23-baranr22/GetIn/issues/22) Requirement Analysis Report, [#38](https://github.com/itu-itis23-baranr22/GetIn/issues/38) Software Design Report, [#43](https://github.com/itu-itis23-baranr22/GetIn/issues/43) mobile discovery, [#44](https://github.com/itu-itis23-baranr22/GetIn/issues/44) participation and notification UI.

**Decisions of the Product Owner**

- The mock-server condition of [#20](https://github.com/itu-itis23-baranr22/GetIn/issues/20) is dropped, because the clients now use the live API.
- Backend, Web and Mobile checks are required on `develop` from 4 Dec.

## Sprint retrospective: 2026-12-09

Written from the project record (issues, pull requests and documents).

**What went well**

- Most of the backend was finished, and the moderation API ([#51](https://github.com/itu-itis23-baranr22/GetIn/issues/51)) was ready one sprint early.
- The web client, API and database went live on 2 December ([#94](https://github.com/itu-itis23-baranr22/GetIn/issues/94)).

**What to improve**

- The search API, the club API and the mobile base layout were merged late in the sprint, so five client activities could not start.
- 14 issues were late and moved to Sprint 4.
- Several pull requests waited for review or were behind `develop`.

**Actions for the next sprint**

- Work that is already in review is finished before new work.
- Passing checks are required before merging into `develop` (from 4 December).
- Client screens are built on the live API instead of the mock server.
