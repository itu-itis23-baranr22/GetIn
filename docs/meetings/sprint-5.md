# Sprint 5 (2026-12-21 to 2026-12-25)

## Sprint planning: 2026-12-23

Participants: Elif Işıl Özhan, Aleyna Polat, Elif Züleyha Taçyıldız, Hakan Taha Işık, Rojhat Baran.

Scope of the sprint:

- [#56](https://github.com/itu-itis23-baranr22/GetIn/issues/56) user documentation, demo and presentation preparation.
- Open issues carried over from Sprint 4: [#22](https://github.com/itu-itis23-baranr22/GetIn/issues/22), [#23](https://github.com/itu-itis23-baranr22/GetIn/issues/23), [#27](https://github.com/itu-itis23-baranr22/GetIn/issues/27), [#37](https://github.com/itu-itis23-baranr22/GetIn/issues/37), [#38](https://github.com/itu-itis23-baranr22/GetIn/issues/38), [#42](https://github.com/itu-itis23-baranr22/GetIn/issues/42), [#54](https://github.com/itu-itis23-baranr22/GetIn/issues/54), [#55](https://github.com/itu-itis23-baranr22/GetIn/issues/55). See the [Sprint 4 review](sprint-4.md#sprint-review-2026-12-23).
- New issues opened on 23 Dec:

| Issue | Priority |
|---|---|
| [#171](https://github.com/itu-itis23-baranr22/GetIn/issues/171) Minimum number of participants and automatic cancellation (target 24 Dec) | Must |
| [#163](https://github.com/itu-itis23-baranr22/GetIn/issues/163) Slow answer after a wrong password | Should |
| [#164](https://github.com/itu-itis23-baranr22/GetIn/issues/164) Time limit for deleting board messages | Should |
| [#165](https://github.com/itu-itis23-baranr22/GetIn/issues/165) Notifications split into groups | Should |
| [#166](https://github.com/itu-itis23-baranr22/GetIn/issues/166) "My activities" page on the web | Should |
| [#167](https://github.com/itu-itis23-baranr22/GetIn/issues/167) Profile photo upload | Should |
| [#168](https://github.com/itu-itis23-baranr22/GetIn/issues/168) Explanation before the location permission on mobile | Should |
| [#169](https://github.com/itu-itis23-baranr22/GetIn/issues/169) Requirements Specification v1.2 | Should |
| [#170](https://github.com/itu-itis23-baranr22/GetIn/issues/170) Read-only board access for moderators while a case is open | Should |

The Project Plan keeps this week as a stabilisation buffer. The new features were added because most of them answer the [customer feedback](customer-meetings.md) of 12 and 19 December.

**Decisions of 23 Dec**

- Authors can delete their board messages for 3 hours; organizers can always delete ([#164](https://github.com/itu-itis23-baranr22/GetIn/issues/164)).
- An activity with a minimum number of participants is cancelled 3 hours before the start if the minimum is not reached ([#171](https://github.com/itu-itis23-baranr22/GetIn/issues/171)).
- Moderators can read a board only while a report or flag on it is open, and every access is logged ([#170](https://github.com/itu-itis23-baranr22/GetIn/issues/170)).
- The Product Owner's decisions are recorded in [#169](https://github.com/itu-itis23-baranr22/GetIn/issues/169) and go into the Requirements Specification v1.2 ([#182](https://github.com/itu-itis23-baranr22/GetIn/pull/182)).

**Decisions of 24 Dec (PO)**

- After 3 consecutive flagged board messages across all listings by the same user, the 4th+ flagged message is rejected without creating a new moderation case; approved participants are automatically removed from the activity (`-0.5` trust score penalty, waitlist spot offered on upcoming activities), while organizers only have their message rejected ([#204](https://github.com/itu-itis23-baranr22/GetIn/pull/204), [#205](https://github.com/itu-itis23-baranr22/GetIn/pull/205)).
- Web listing cards show icon-only badges (`Verified student`, `Often cancels`) with hover/screen-reader labels, keeping the full badge with university name on listing details and profiles ([#207](https://github.com/itu-itis23-baranr22/GetIn/pull/207)).

Dates: code freeze and final demo on **25 Dec (17:00 Istanbul)**, final presentation on **28 Dec**.

## Sprint review

_To be filled in at the end of the sprint._

## Sprint retrospective

| | |
|---|---|
| What went well | _to be filled in at the end of the sprint_ |
| What to improve | _to be filled in at the end of the sprint_ |
