# Effort and AI-usage log

This file is the weekly log of hours and AI-agent token usage required by WBS-2.5 ([#19](https://github.com/itu-itis23-baranr22/GetIn/issues/19), Project Plan Section 3 "Calibration of the AI assumptions"). It starts with Sprint 2 (2026-11-09); Sprint 1 was not logged, so it has no figures. At every sprint review the team compares planned and actual hours (table "Sprint summaries" at the end), re-estimates, and reports the token figures.

## How to fill it in

- **Who:** every team member adds rows for their own work only and never edits another member's rows. The "hours and token log" owner (Elif Züleyha Taçyıldız) reminds the team and prepares the sprint summaries.
- **When:** at least once a week and always before the sprint review. Add new rows to the section of the sprint in which the work happened.
- **One row per day and WBS activity** (the issue you worked on). Write the activity as `WBS-x.y / #issue` and a short description. If the work belongs to no activity, leave the WBS cell empty and explain it in the Note.
- **Hours:** time you worked on that activity that day, rounded to the nearest 0.5 hour. Include coding, review, testing, writing and meetings that belong to the activity. If you did not measure it, estimate it from your sessions, commits and pull requests and say so in the Note.
- **AI tool, Tokens, Cost:**
  - For Claude Code use `npx ccusage@latest daily --since YYYYMMDD` (Node.js 20 or newer). Copy the day's "Total Tokens" (input, output, cache write and cache read together) and "Cost (USD)". Cost is an estimate from public prices.
  - ccusage reports per day, not per task. If you worked on several activities that day, write the day's total in the first row of that date and `(in day total above)` in the others, so nothing is counted twice.
  - If you used another AI tool, write its name and the value it shows (for example "Copilot, 120 premium requests"), or `–` if it shows nothing.
  - Optional: set `CCUSAGE_TELEMETRY_DISABLED=1` to turn off ccusage's anonymous usage statistics.
- **Sprint summaries:** "Planned hours" comes from the "≈ Hours" column of Project Plan Section 3. Activities that run across sprints are split in proportion to the working days (Monday to Friday) they have in each sprint, using the dates of the Gantt chart. "Actual hours" is the sum of the Hours column of that activity across all members. It is filled in at the sprint review.
- **Sprint dates** are the dates of the GitHub milestones.

## Sprint 2 (2026-11-09 to 2026-11-20)

Sprint 2 milestone, closed.

| Date | Member | WBS / Issue | Hours | AI tool | Tokens | Cost (USD) | Note |
|---|---|---|---|---|---|---|---|
| 2026-11-11 | Elif Züleyha Taçyıldız |  | 2.0 | Claude Code | 315,403 | 0.19 | Two sessions in a local GetIn clone, both about running the project locally. No commit or issue is linked to them, so the WBS activity is not known. Hours are the member's own estimate (about 2 h per item). |
| 2026-11-19 | Elif Züleyha Taçyıldız | WBS-1.1 / #2 (PR #61) web project structure, API client and Vitest setup | 2.0 | Claude (claude.ai chat) | – | – | PR #61 opened 2026-11-19, merged 2026-11-25. The work was done in a claude.ai chat, not in Claude Code, so ccusage has no data for it and claude.ai shows no token count. Its only commit (7a4e54f) is authored as "Claude". Hours are the member's own estimate (about 2 h per item). |
| 2026-11-20 | Elif Züleyha Taçyıldız | WBS-4.3 / #3 (planning) | 2.0 | Claude Code | 405,236 | 0.18 | One 20-minute session about how to approach #3 and whether #2 had to be merged first. WBS taken from the session topic. Hours are the member's own estimate (about 2 h per item). |

## Sprint 3 (2026-11-23 to 2026-12-04)

Sprint 3 milestone, in progress.

| Date | Member | WBS / Issue | Hours | AI tool | Tokens | Cost (USD) | Note |
|---|---|---|---|---|---|---|---|
| 2026-11-28 | Elif Züleyha Taçyıldız | WBS-4.3 / #3 Tailwind, shadcn/ui, React Router and base layout (PR #77, merged) | 2.0 | Claude Code | 16,967,479 | 4.66 | Day total for all rows of this date (ccusage reports per day, not per task). Commits 80c6729, 14c7d21, 1c2d3d0. Token detail: input 320 / output 146,293 / cache write 387,126 / cache read 16,433,740. Hours are the member's own estimate (about 2 h per item). |
| 2026-11-28 | Elif Züleyha Taçyıldız | WBS-2.3 / #38 Design Specification, Section 5 (class and sequence diagrams) | 2.0 | Claude Code | (in day total above) |  | Commit b6a567f on docs/design-spec (PR #75). Hours are the member's own estimate (about 2 h per item). |
| 2026-11-28 | Elif Züleyha Taçyıldız | WBS-4.3 / #26 Web auth and profile screens (PR #91, open) | 2.0 | Claude Code | (in day total above) |  | Commits 5b966b8, f7325c9. Hours are the member's own estimate (about 2 h per item). |
| 2026-11-30 | Elif Züleyha Taçyıldız | WBS-4.3 / #26 Web auth and profile screens (PR #91, open) | 2.0 | Claude Code | 10,257,573 | 2.56 | Day total for all rows of this date (ccusage reports per day, not per task). Collected on 2026-11-30, so the day is not complete. Commits ab6cb6f, ee22e08, 87cd7c0 (01:09–01:29). Token detail: input 82 / output 37,623 / cache write 297,582 / cache read 9,922,286. Hours are the member's own estimate (about 2 h per item). |
| 2026-11-30 | Elif Züleyha Taçyıldız | WBS-2.5 / #19 Effort and AI-usage log | 2.0 | Claude Code | (in day total above) |  | This file. Hours are the member's own estimate (about 2 h per item). |

## Sprint 4 (2026-12-07 to 2026-12-18)

Sprint 4 milestone.

| Date | Member | WBS / Issue | Hours | AI tool | Tokens | Cost (USD) | Note |
|---|---|---|---|---|---|---|---|

## Sprint 5 (2026-12-21 to 2026-12-25)

Sprint 5 milestone.

| Date | Member | WBS / Issue | Hours | AI tool | Tokens | Cost (USD) | Note |
|---|---|---|---|---|---|---|---|

## Sprint summaries

Planned hours are the team total for the sprint, prorated as described above. Actual hours are filled in at the sprint review. Tokens in the "Sprint total" rows are summed from the rows above and are incomplete until every member has added their usage.

| Sprint | WBS | Planned hours | Actual hours | Tokens | Note |
|---|---|---|---|---|---|
| Sprint 2 | WBS-2.4 | 16 | | | Sprint ceremonies & customer meetings. Prorated: 10 of 45 working days in this sprint, plan total 72 h |
| Sprint 2 | WBS-2.5 | 4 | | | Progress tracking, backlog & effort/token reporting. Prorated: 10 of 45 working days in this sprint, plan total 18 h |
| Sprint 2 | WBS-2.2 | 37.3 | | | Requirement Analysis Report. Prorated: 10 of 15 working days in this sprint, plan total 56 h |
| Sprint 2 | WBS-3.1 | 7 | | | Test strategy & test-first test cases. Prorated: 5 of 10 working days in this sprint, plan total 14 h |
| Sprint 2 | WBS-4.2 | 15 | | | Profile & interests API |
| Sprint 2 | WBS-4.3 | 28 | | | Web auth & profile screens |
| Sprint 2 | WBS-4.4 | 28 | | | Mobile auth & profile screens |
| Sprint 2 | WBS-6.1 | 30 | | | Listing CRUD API |
| Sprint 2 | WBS-5.1 | 15 | | | School email verification service |
| Sprint 2 | WBS-6.2 | 28 | | | Web listing form with map picker |
| Sprint 2 | WBS-6.3 | 14 | | | Mobile listing form |
| Sprint 2 | WBS-7.2 | 7 | | | Club pages & management UI (web). Prorated: 5 of 10 working days in this sprint, plan total 14 h |
| Sprint 2 | WBS-8.1 | 15 | | | Search, filter & distance API |
| Sprint 2 | WBS-9.1 | 30 | | | Participation & waitlist logic |
| Sprint 2 | WBS-12.1 | 8 | | | Recommendation engine. Prorated: 5 of 10 working days in this sprint, plan total 16 h |
| Sprint 2 | WBS-14.1 | 16 | | | Content moderation service |
| **Sprint 2** | **Sprint total** | **298.3** | | 720,639 ($0.37) | Sprint total. Tokens so far: Elif Züleyha Taçyıldız only. |
| Sprint 3 | WBS-2.4 | 16 | | | Sprint ceremonies & customer meetings. Prorated: 10 of 45 working days in this sprint, plan total 72 h |
| Sprint 3 | WBS-2.5 | 4 | | | Progress tracking, backlog & effort/token reporting. Prorated: 10 of 45 working days in this sprint, plan total 18 h |
| Sprint 3 | WBS-7.2 | 7 | | | Club pages & management UI (web). Prorated: 5 of 10 working days in this sprint, plan total 14 h |
| Sprint 3 | WBS-12.1 | 8 | | | Recommendation engine. Prorated: 5 of 10 working days in this sprint, plan total 16 h |
| Sprint 3 | WBS-1.4 | 16 | | | Cloud deployment |
| Sprint 3 | WBS-2.3 | 28 | | | Software Design Report |
| Sprint 3 | WBS-5.2 | 7 | | | Verification UI (web & mobile) |
| Sprint 3 | WBS-7.1 | 15 | | | Club & organization API |
| Sprint 3 | WBS-8.2 | 28 | | | Web discovery page with map |
| Sprint 3 | WBS-9.2 | 30 | | | Notification service (in-app & push) |
| Sprint 3 | WBS-8.3 | 14 | | | Mobile discovery with map & location. Prorated: 5 of 10 working days in this sprint, plan total 28 h |
| Sprint 3 | WBS-9.3 | 14 | | | Participation & notification UI. Prorated: 5 of 10 working days in this sprint, plan total 28 h |
| Sprint 3 | WBS-10.1 | 15 | | | Message board API |
| Sprint 3 | WBS-10.2 | 7 | | | Message board UI |
| Sprint 3 | WBS-11.2 | 7 | | | Rating UI (web & mobile) |
| Sprint 3 | WBS-13.1 | 16 | | | Natural-language listing extraction |
| **Sprint 3** | **Sprint total** | **232** | | 27,225,052 ($7.21) | Sprint total. Tokens so far: Elif Züleyha Taçyıldız only. |
| Sprint 4 | WBS-2.4 | 16 | | | Sprint ceremonies & customer meetings. Prorated: 10 of 45 working days in this sprint, plan total 72 h |
| Sprint 4 | WBS-2.5 | 4 | | | Progress tracking, backlog & effort/token reporting. Prorated: 10 of 45 working days in this sprint, plan total 18 h |
| Sprint 4 | WBS-8.3 | 14 | | | Mobile discovery with map & location. Prorated: 5 of 10 working days in this sprint, plan total 28 h |
| Sprint 4 | WBS-9.3 | 14 | | | Participation & notification UI. Prorated: 5 of 10 working days in this sprint, plan total 28 h |
| Sprint 4 | WBS-11.1 | 30 | | | Ratings & trust score logic |
| Sprint 4 | WBS-13.2 | 7 | | | Natural-language input UI |
| Sprint 4 | WBS-15.1 | 15 | | | Admin & moderation API |
| Sprint 4 | WBS-15.2 | 14 | | | Admin panel (web) |
| Sprint 4 | WBS-3.2 | 14 | | | AI evaluation |
| Sprint 4 | WBS-3.3 | 56 | | | Integration, end-to-end testing & bug fixing |
| Sprint 4 | WBS-3.4 | 14 | | | Software Test Report |
| **Sprint 4** | **Sprint total** | **198** | |  | Sprint total. |
| Sprint 5 | WBS-2.4 | 8 | | | Sprint ceremonies & customer meetings. Prorated: 5 of 45 working days in this sprint, plan total 72 h |
| Sprint 5 | WBS-2.5 | 2 | | | Progress tracking, backlog & effort/token reporting. Prorated: 5 of 45 working days in this sprint, plan total 18 h |
| Sprint 5 | WBS-2.6 | 28 | | | User documentation, demo & presentation preparation |
| **Sprint 5** | **Sprint total** | **38** | |  | Sprint total. |
