# Customer meetings

Meetings with the customer, represented by the teaching assistant. In each meeting the team presented the progress made so far and received feedback.

Team participants (all meetings): Elif Işıl Özhan, Aleyna Polat, Elif Züleyha Taçyıldız, Hakan Taha Işık, Rojhat Baran.

## 2026-10-16

**Customer side:** Muhammet Alpaslan Tavukçu (teaching assistant)

**State of the project**

- Project Charter prepared; v1.0 was released on GitHub the next day.
- Project Plan in preparation; v1.0 was released on 25 Oct.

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

- Project Plan v1.0 released on 25 Oct.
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

- Web client, API and database live since 2 Dec. The second release ([#136](https://github.com/itu-itis23-baranr22/GetIn/issues/136)) was made on the day of the meeting.
- Requirements Analysis v1.0 released on 29 Nov; Design Specification in progress ([#75](https://github.com/itu-itis23-baranr22/GetIn/issues/75)).
- Main web screens merged. The mobile screens were merged on the same day ([#125](https://github.com/itu-itis23-baranr22/GetIn/issues/125) to [#130](https://github.com/itu-itis23-baranr22/GetIn/issues/130), [#132](https://github.com/itu-itis23-baranr22/GetIn/issues/132), [#133](https://github.com/itu-itis23-baranr22/GetIn/issues/133)).
- AI evaluation finished ([#113](https://github.com/itu-itis23-baranr22/GetIn/issues/113)).
- First draft of the Software Test Report opened ([#140](https://github.com/itu-itis23-baranr22/GetIn/issues/140)).

**Feedback**

- Activities that do not reach enough participants should be cancelled automatically, and the participants should be notified.
- Expired data should be deleted to protect users' privacy.

**Follow-up (state of `develop` on 23 Dec)**

| Feedback | State |
|---|---|
| Automatic cancellation and notification | Open. A listing has no minimum number of participants yet. |
| Deletion of expired data | Open. Personal data is cleared when a user deletes their account, but no scheduled job deletes old data. |

## 2026-12-19

**Customer side:** Muhammet Alpaslan Tavukçu (teaching assistant)

**State of the project**

- Third release ([#149](https://github.com/itu-itis23-baranr22/GetIn/issues/149)) live since 16 Dec, with recommendations, club fixes and moderation recheck.
- Email and push notifications switched on in production.
- Web account deletion ([#151](https://github.com/itu-itis23-baranr22/GetIn/issues/151)) and English notification texts ([#150](https://github.com/itu-itis23-baranr22/GetIn/issues/150)) merged that day.
- Design Specification in its final stage; v1.0 was released the next day.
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

**Follow-up (state of `develop` on 23 Dec)**

| Feedback | State |
|---|---|
| AI diagram, design rationale, rejected options | Open |
| Scenarios and flow | Demo script in review ([#160](https://github.com/itu-itis23-baranr22/GetIn/issues/160)) |
| Dummy data | 20 upcoming demo listings can be seeded; past activities in review ([#159](https://github.com/itu-itis23-baranr22/GetIn/issues/159)) |
| "Use my location" pop-up | Only the permission prompt of the browser or phone is shown; no pop-up of our own |
| Profile photo on mobile | Open. The web profile accepts a photo link; mobile has no photo field. |
| Deleting messages | Authors can delete their own messages and organizers any message on their board; improvement open |
| Notification tabs | Open. The web page has a filter for unread notifications only. |
| Mobile and web integration | Both clients use the same API and database; further integration open |

## Written feedback outside the meetings

- **Requirements Specification:** a review by the teaching assistant was read on 16 Nov. The document was revised as v1.1, dated 20 Nov: requirements with several behaviours were split into separate IDs, verification was linked to acceptance scenarios, implementation details were removed, and contradictions between sections were corrected.
