# Customer meetings

Meetings with the customer, represented by the teaching assistant. In each meeting the team presented the progress made so far and received feedback.

Team participants (all meetings): Elif Işıl Özhan, Aleyna Polat, Elif Züleyha Taçyıldız, Hakan Taha Işık, Rojhat Baran.

## 2026-10-16

**Customer side:** Muhammet Alpaslan Tavukçu (teaching assistant)

**State of the project**

- Project Charter prepared; v1.0 was added to the repository the next day.
- Project Plan in preparation; v1.0 was finished on 25 Oct.

**Feedback and decisions**

- The mobile application was approved as part of the scope.
- The team has to decide which services it will use.
- The Product Owner and the other roles will be changed. Muhammet Alpaslan Tavukçu had been entered as Product Owner.
- The AI models will be updated.
- All work will go through pull requests.

**Follow-up**

- Services: chosen in the Project Charter v1.0 (17 Oct): Render, Neon, Vercel, Expo/EAS and the Gemini API.
- Roles: the Product Owner was changed to Rojhat Baran. The current roles are recorded in the Project Charter v1.0.
- AI models: the Charter planned a local sentence-transformers model for recommendations. The system now uses the Gemini embedding API, because a local model does not fit the 512 MB memory of the hosting tier.
- Pull requests: work is done on separate branches and merged through reviewed pull requests, as described in the README.

## 2026-10-30

**Customer side:** Muhammet Alpaslan Tavukçu (teaching assistant)

**State of the project**

- Project Charter v1.0 and Project Plan v1.0 released on GitHub on the day of the meeting.
- Sprint 1 in its first week: requirements specification and project skeleton in progress.

**Feedback**

The Project Plan was revised after instructor feedback on 3 Nov (v1.1). The changes were:

- Project-management activities added to the plan (WBS-2.4, WBS-2.5).
- One activity per report, each ending before its deadline.
- Effort planned again by phase, and workload balanced so that no member exceeds their weekly availability.
- API contract and mock server added, so that the clients do not wait for the backend.
- Backup owners for critical activities and a one-week buffer before code freeze.
- Tracking of AI usage, tokens and cost.

**Follow-up:** Project Plan v1.1 (3 Nov) and v1.2 (7 Nov).

## 2026-12-12

**Customer side:** Muhammet Alpaslan Tavukçu (teaching assistant)

**State of the project**

- Web client, API and database live since 2 Dec. The second release ([#136](https://github.com/itu-itis23-baranr22/GetIn/pull/136)) was made on the day of the meeting.
- Requirements Analysis v1.0 released on 29 Nov; Design Specification in progress ([#75](https://github.com/itu-itis23-baranr22/GetIn/pull/75)).
- Main web screens merged. The mobile screens were merged on the same day ([#125](https://github.com/itu-itis23-baranr22/GetIn/pull/125) to [#130](https://github.com/itu-itis23-baranr22/GetIn/pull/130), [#132](https://github.com/itu-itis23-baranr22/GetIn/pull/132), [#133](https://github.com/itu-itis23-baranr22/GetIn/pull/133)).
- AI evaluation finished ([#113](https://github.com/itu-itis23-baranr22/GetIn/pull/113)).
- First draft of the Software Test Report opened ([#140](https://github.com/itu-itis23-baranr22/GetIn/pull/140)).

**Feedback**

- Activities that do not reach enough participants should be cancelled automatically, and the participants should be notified.
- Expired data should be deleted to protect users' privacy.

**Follow-up (state on 24 Dec)**

| Feedback | State |
|---|---|
| Automatic cancellation and notification | [#171](https://github.com/itu-itis23-baranr22/GetIn/issues/171) (Must, approved by the Product Owner): optional minimum number of participants, checked 24 h (organizer reminder) and 3 h (automatic cancellation) before the start. Implemented and merged across backend ([#175](https://github.com/itu-itis23-baranr22/GetIn/pull/175), [#185](https://github.com/itu-itis23-baranr22/GetIn/pull/185)), web ([#180](https://github.com/itu-itis23-baranr22/GetIn/pull/180)), Requirements Spec v1.2 ([#182](https://github.com/itu-itis23-baranr22/GetIn/pull/182)), and mobile ([#195](https://github.com/itu-itis23-baranr22/GetIn/pull/195)); deployed live in [#193](https://github.com/itu-itis23-baranr22/GetIn/pull/193). Closed. |
| Deletion of expired data | Open. Personal data is cleared when a user deletes their account, but no scheduled job deletes old data. |

## 2026-12-19

**Customer side:** Muhammet Alpaslan Tavukçu (teaching assistant)

**State of the project**

- Third release ([#149](https://github.com/itu-itis23-baranr22/GetIn/pull/149)) live since 16 Dec, with recommendations, club fixes and moderation recheck.
- Email and push notifications switched on in production.
- Web account deletion ([#151](https://github.com/itu-itis23-baranr22/GetIn/pull/151)) and English notification texts ([#150](https://github.com/itu-itis23-baranr22/GetIn/pull/150)) merged that day.
- Design Specification in its final stage; v1.0 was tagged and released from its branch the next day (`design-spec-v1.0`), reviewed by the teaching assistant on 23 Dec, and merged to `main` via [#75](https://github.com/itu-itis23-baranr22/GetIn/pull/75) on 24 Dec.
- Software Test Report in draft, with the regression test of 18 Dec and iPhone acceptance results recorded.

**Feedback**

AI and design rationale:

- Draw a diagram that explains the AI mechanisms: what runs behind each feature, and whether it uses an API or a local model. Consider references as well.
- Explain why this design was chosen, and show that it targets the practices and habits of the users.
- State the options that were rejected or not liked.
- Justify the preferences, make the scenarios clear and design the flow.

Product:

- Fill the application with dummy data.
- Show a pop-up when the user selects "Use my location".
- Add profile photo upload on mobile.
- Improve the logic of deleting messages on the message board.
- Split notifications into separate tabs; messages can have their own section.
- Integrate mobile and web with each other.

**Follow-up (state on 24 Dec)**

| Feedback | State |
|---|---|
| AI diagram, design rationale, rejected options | Open |
| Scenarios and flow | Demo script merged ([#160](https://github.com/itu-itis23-baranr22/GetIn/pull/160), updated in [#198](https://github.com/itu-itis23-baranr22/GetIn/pull/198)) and User Guide added (`docs/user-guide.md`) |
| Dummy data | 20 upcoming demo listings and 3 rated past activities (`#159` merged) seeded on live on 23 Dec |
| "Use my location" pop-up | [#168](https://github.com/itu-itis23-baranr22/GetIn/issues/168): implemented with Jest tests on mobile ([#195](https://github.com/itu-itis23-baranr22/GetIn/pull/195)); kept open only for physical iOS/Android verification |
| Profile photo on mobile | [#167](https://github.com/itu-itis23-baranr22/GetIn/issues/167): JPEG/PNG thumbnail upload merged across backend ([#186](https://github.com/itu-itis23-baranr22/GetIn/pull/186)), web ([#189](https://github.com/itu-itis23-baranr22/GetIn/pull/189)), Requirements Spec v1.2 ([#182](https://github.com/itu-itis23-baranr22/GetIn/pull/182)), and mobile ([#195](https://github.com/itu-itis23-baranr22/GetIn/pull/195)); live-verified (`#193`). Closed. |
| Deleting messages | [#164](https://github.com/itu-itis23-baranr22/GetIn/issues/164) (3 h author window, organizer anytime): merged across backend ([#172](https://github.com/itu-itis23-baranr22/GetIn/pull/172)), web ([#179](https://github.com/itu-itis23-baranr22/GetIn/pull/179)), and mobile ([#195](https://github.com/itu-itis23-baranr22/GetIn/pull/195)); live-verified (`#193`). Closed. [#170](https://github.com/itu-itis23-baranr22/GetIn/issues/170) (moderator read-only case board + audit log): merged ([#176](https://github.com/itu-itis23-baranr22/GetIn/pull/176), [#184](https://github.com/itu-itis23-baranr22/GetIn/pull/184), [#188](https://github.com/itu-itis23-baranr22/GetIn/pull/188)) and deployed. Closed. |
| Notification tabs | [#165](https://github.com/itu-itis23-baranr22/GetIn/issues/165): 5 notification groups merged across backend ([#174](https://github.com/itu-itis23-baranr22/GetIn/pull/174), [#185](https://github.com/itu-itis23-baranr22/GetIn/pull/185)), web ([#181](https://github.com/itu-itis23-baranr22/GetIn/pull/181)), and mobile ([#195](https://github.com/itu-itis23-baranr22/GetIn/pull/195)); live-verified (`#193`). Closed. |
| Mobile and web integration | Both clients share the same REST API and database. [#166](https://github.com/itu-itis23-baranr22/GetIn/issues/166) ("My activities" on web, [#178](https://github.com/itu-itis23-baranr22/GetIn/pull/178)) merged, deployed, and closed. |

## Written feedback outside the meetings

- **Requirements Specification:** a review by the teaching assistant was read on 16 Nov. The document was revised as v1.1, dated 20 Nov: requirements with several behaviours were split into separate IDs, verification was linked to acceptance scenarios, implementation details were removed, and contradictions between sections were corrected.
