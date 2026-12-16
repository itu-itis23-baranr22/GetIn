# Effort and AI-usage log

This file is the weekly log of hours and AI-agent token usage required by WBS-2.5 ([#19](https://github.com/itu-itis23-baranr22/GetIn/issues/19), Project Plan Section 3 "Calibration of the AI assumptions"). It starts with Sprint 2 (2026-11-09); Sprint 1 was not logged, so it has no figures. At every sprint review the team compares planned and actual hours (table "Sprint summaries" at the end), re-estimates, and reports the token figures.

## How to fill it in

- **Who:** every team member adds rows for their own work only and never edits another member's rows. The "hours and token log" owner (Elif Züleyha Taçyıldız) reminds the team and prepares the sprint summaries.
- Each member's group starts with the table header row, otherwise GitHub shows it as plain text.
- **When:** at least once a week and always before the sprint review. Add new rows to the section of the sprint in which the work happened.
- **One row per day and WBS activity** (the issue you worked on). Write the activity as `WBS-x.y / #issue` and a short description. If the work belongs to no activity, leave the WBS cell empty and explain it in the Note.
- **Hours:** time you worked on that activity that day, rounded to the nearest 0.5 hour. Include coding, review, testing, writing and meetings that belong to the activity. If you did not measure it, estimate it from your sessions, commits and pull requests and say so in the Note.
- **AI tool, Tokens, Cost:**
  - For Claude Code use `npx ccusage@latest daily --since YYYYMMDD` (Node.js 20 or newer). Copy the day's "Total Tokens" (input, output, cache write and cache read together) and "Cost (USD)". Cost is an estimate from public prices.
  - AI usage in this log covers Claude Code sessions, measured with ccusage.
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

| Date | Member | WBS / Issue | Hours | AI tool | Tokens | Cost (USD) | Note |
|---|---|---|---|---|---|---|---|
| 2026-11-20 | Elif Işıl Özhan | WBS-1.2 / #20 API contract, OpenAPI draft (PR #62) | 1.0 | Claude Code | 16,247,938 | 10.98 | Day total for all rows of this date (ccusage reports per day, not per task). Also contains the Claude Code settings (00:17–00:25) and a short planning of #28. Commits 1ed6dd6, 891002f. Token detail: input 198 / output 177,250 / cache write 551,363 / cache read 15,519,127. Hours are the member's own estimate. |
| 2026-11-20 | Elif Işıl Özhan | WBS-1.1 / #60 Settings read a .env file outside the repository (PR #63, merged) | 0.5 | Claude Code | (in day total above) |  | Commit d3613cd. Hours are the member's own estimate. |
| 2026-11-20 | Elif Işıl Özhan | WBS-4.1 / #24 Registration, sign-in, JWT and roles (PR #64) | 1.0 | Claude Code | (in day total above) |  | Commits a669120, 4eb06a2; merged 2026-11-25. Hours are the member's own estimate. |
| 2026-11-20 | Elif Işıl Özhan | WBS-2.3 / #38 Design Specification (planning) | 0.5 | Claude Code | (in day total above) |  | Session 15:08–15:21, no commit. Hours are the member's own estimate. |
| 2026-11-20 | Elif Işıl Özhan | WBS-2.1 / #6 Review of user stories against the project plan | 0.5 | – | – | – | Result in the comment on #6 (14:59). Hours are the member's own estimate. |

| Date | Member | WBS / Issue | Hours | AI tool | Tokens | Cost (USD) | Note |
|---|---|---|---|---|---|---|---|
| 2026-11-19 | Aleyna Polat | WBS-1.1 / #2 (review of PR #61) | 0.5 | – | – | – | Hours estimated from commit and review times. No AI usage logged before 2026-11-25. |
| 2026-11-20 | Aleyna Polat | WBS-4.1 / #24 (review of PR #64) | 0.5 | – | – | – | Hours estimated from commit and review times. No AI usage logged before 2026-11-25. |

| Date | Member | WBS / Issue | Hours | AI tool | Tokens | Cost (USD) | Note |
|---|---|---|---|---|---|---|---|
| 2026-11-07 | Rojhat Baran |  | 0.0 | Claude Code | 21,854,736 | 11.00 | Cloned the repository on this computer and compared the branches with develop; no commit or issue, so no WBS activity. Session 13:16–13:17. Done on the weekend before Sprint 2 (Saturday). Day total of the member's Claude Code rows of this date. ccusage daily cannot separate GetIn from the member's other projects on this computer (all sessions are under one project folder), so the figures are sums of the member's per-task log, which has the ccusage session figures taken at the end of each task; cache write and read are from the same sessions. Cost is ccusage's estimate. Token detail: input 248 / output 190,622 / cache write 366,318 / cache read 21,297,548. Hours are estimated from session times. |
| 2026-11-07 | Rojhat Baran | WBS-1.4 / #37 GitHub Pages for the web client (not possible) | 0.0 | Claude Code | (in day total above) |  | The free plan does not support GitHub Pages for a private repository, so the web client stays on Vercel as planned. Session 14:22–14:26. Done on the weekend before Sprint 2. Hours are estimated from session times. |
| 2026-11-07 | Rojhat Baran | WBS-14.1 / #36 Content moderation service, review fixes and tests with the real Gemini API (PR #57) | 0.5 | Claude Code | (in day total above) |  | Commit f5679c1 (23:10), on top of the first commit 742e765 (22:28). Session 22:43–23:10. Done on the weekend before Sprint 2. Hours are estimated from session times. |
| 2026-11-07 | Rojhat Baran | WBS-12.1 / #35 Recommendation engine, branch from develop, code from the chat draft, review fixes and tests with the real Gemini API (PR #58) | 0.5 | Claude Code | (in day total above) |  | Commit c0754d3 (00:13 on 8 November). Session 23:46–00:13, after a 36-minute break. Done on the weekend before Sprint 2. Hours are estimated from session times. |
| 2026-11-07 | Rojhat Baran | WBS-2.5 / #19 Backlog script and the GitHub issues of the WBS activities | 1.0 | Claude (claude.ai chat) | – | – | claude.ai chat on 7 and 8 November (weekend before Sprint 2), about 3 h for the five chat rows of this date. The member's log does not split it by day or task, so the split is an estimate. claude.ai shows no token count. Hours are the member's own estimate. |
| 2026-11-07 | Rojhat Baran | WBS-2.1 / Requirements Specification, release fix | 0.5 | Claude (claude.ai chat) | – | – | Part of the claude.ai chat of 7–8 November; the split is an estimate. Hours are the member's own estimate. |
| 2026-11-07 | Rojhat Baran | WBS-2.2 / #22 Requirements Analysis, domain model | 0.5 | Claude (claude.ai chat) | – | – | Part of the claude.ai chat of 7–8 November; the split is an estimate. Hours are the member's own estimate. |
| 2026-11-07 | Rojhat Baran | WBS-14.1 / #36 Content moderation service, first code draft | 0.5 | Claude (claude.ai chat) | – | – | The draft went into PR #57. Part of the claude.ai chat of 7–8 November; the split is an estimate. Hours are the member's own estimate. |
| 2026-11-07 | Rojhat Baran | WBS-12.1 / #35 Recommendation engine, first code draft | 0.5 | Claude (claude.ai chat) | – | – | The draft went into PR #58. Part of the claude.ai chat of 7–8 November; the split is an estimate. Hours are the member's own estimate. |
| 2026-11-13 | Rojhat Baran | WBS-2.5 / #19 Repository status check | 0.0 | Claude (claude.ai chat) | – | – | About 0.1 h of claude.ai chat. WBS is the nearest activity (estimate). claude.ai shows no token count. Hours are the member's own estimate. |
| 2026-11-16 | Rojhat Baran | WBS-1.1 / #5 (review of PR #59) | 0.5 | Claude (claude.ai chat) | – | – | PR #59 (FastAPI backend skeleton) merged 2026-11-17 00:33. About 0.8 h of claude.ai chat for the three chat rows of this date; the split is an estimate. claude.ai shows no token count. Hours are the member's own estimate. |
| 2026-11-16 | Rojhat Baran | WBS-2.5 / #19 GitHub Projects board workflows | 0.5 | Claude (claude.ai chat) | – | – | Part of the claude.ai chat of this date; the split is an estimate. Hours are the member's own estimate. |
| 2026-11-16 | Rojhat Baran | WBS-2.4 / #18 Reading the teaching assistant's review | 0.0 | Claude (claude.ai chat) | – | – | Part of the claude.ai chat of this date; the split is an estimate. WBS is the nearest activity (feedback from the customer). Hours are the member's own estimate. |
| 2026-11-17 | Rojhat Baran | WBS-14.1, WBS-12.1 / #36, #35 develop (with PR #59) merged into the PR branches, ruff rules applied (PRs #57, #58) | 0.5 | Claude Code | 5,779,581 | 2.68 | Commits bff696a, 76916cd (PR #57) and 38fa31f, 56fd5c4 (PR #58), 18:49–19:03. Session 18:47–19:02. Day total of the member's Claude Code rows of this date, summed from the per-task log (method in the member's first row of this sprint). Cost is ccusage's estimate. Token detail: input 120 / output 34,280 / cache write 107,789 / cache read 5,637,392. Hours are estimated from session times. |
| 2026-11-17 | Rojhat Baran | WBS-14.1, WBS-12.1 / #36, #35 Steps to update PRs #57 and #58 from develop | 0.5 | Claude (claude.ai chat) | – | – | About 0.3 h of claude.ai chat. claude.ai shows no token count. Hours are the member's own estimate. |
| 2026-11-19 | Rojhat Baran | WBS-1.1 / #2 (review of PR #61) | 0.5 | Claude (claude.ai chat) | – | – | claude.ai chat on 19 and 20 November, about 1.3 h for the four chat rows of this date. The member's log does not split it by day, so the rows are dated 19 November and the split is an estimate. claude.ai shows no token count. Hours are the member's own estimate. |
| 2026-11-19 | Rojhat Baran | WBS-14.1 / #36 Settings fix for the review of PR #57 | 0.5 | Claude (claude.ai chat) | – | – | Part of the claude.ai chat of 19–20 November; the split is an estimate. Hours are the member's own estimate. |
| 2026-11-19 | Rojhat Baran | WBS-1.1 / #60 Issue: Settings read a .env file outside the repository | 0.0 | Claude (claude.ai chat) | – | – | Issue #60 written; fixed by PR #63. Part of the claude.ai chat of 19–20 November; the split is an estimate. Hours are the member's own estimate. |
| 2026-11-19 | Rojhat Baran | WBS-2.5 / #19 Effort and token log, set-up | 0.5 | Claude (claude.ai chat) | – | – | Part of the claude.ai chat of 19–20 November; the split is an estimate. Hours are the member's own estimate. |
| 2026-11-20 | Rojhat Baran | WBS-14.1 / #36 review fix: moderation settings read from Settings (PR #57, merged) | 0.5 | Claude Code | 17,246,324 | 8.81 | Commit 2c26ffa (00:41); PR #57 merged 00:48 (fd4499d). Session 00:17–00:46, shared with the next row; the 1 h of the two rows is split by session times. Day total of the member's Claude Code rows of this date, summed from the per-task log (method in the member's first row of this sprint). Cost is ccusage's estimate. Token detail: input 314 / output 134,187 / cache write 346,613 / cache read 16,765,210. Hours are estimated from session times. |
| 2026-11-20 | Rojhat Baran | WBS-2.5 / #19 The member's effort and token log, set-up (sessions of 7–20 November) | 0.5 | Claude Code | (in day total above) |  | Kept outside the repository; the member's rows in this file come from it. Same session as the row above (00:20–00:46). Hours are estimated from session times. |
| 2026-11-20 | Rojhat Baran | WBS-12.1 / #35 review fixes: embedding settings read from Settings, times compared in UTC (PR #58); develop merged after PR #63 | 0.5 | Claude Code | (in day total above) |  | Commits 29063c7 (merge, 00:50), 212ed23 (12:02) and 72f8ca2 (merge after PR #63, 16:54). Sessions 00:49–00:54, 11:53–12:00 and 16:52–17:01. Hours are estimated from session times. |
| 2026-11-20 | Rojhat Baran | WBS-12.1 / #35 review fixes (PR #58) | 0.5 | Claude (claude.ai chat) | – | – | About 1 h of claude.ai chat for the three chat rows of this date; the split is an estimate. claude.ai shows no token count. Hours are the member's own estimate. |
| 2026-11-20 | Rojhat Baran | WBS-1.1 / #60 (review of PR #63) | 0.0 | Claude (claude.ai chat) | – | – | PR #63 merged 14:30. Part of the claude.ai chat of this date; the split is an estimate. Hours are the member's own estimate. |
| 2026-11-20 | Rojhat Baran | WBS-4.1 / #24 (review of PR #64) | 0.5 | Claude (claude.ai chat) | – | – | Part of the claude.ai chat of this date; the split is an estimate. Hours are the member's own estimate. |
| 2026-11-22 | Rojhat Baran | WBS-2.1 / Requirements Specification v1.1 after the instructor review, patch applied and committed (PR #17) | 0.0 | Claude Code | 2,952,019 | 1.71 | Commit 13d7782 (16:20). Session 16:10–16:18. Done on the weekend between Sprint 2 and Sprint 3 (Sunday). Day total of the member's Claude Code rows of this date, summed from the per-task log (method in the member's first row of this sprint). Cost is ccusage's estimate. Token detail: input 78 / output 18,078 / cache write 98,292 / cache read 2,835,571. Hours are estimated from session times. |
| 2026-11-22 | Rojhat Baran | WBS-1.1 / #2 (review of PR #61) | 0.0 | Claude Code | (in day total above) |  | Screenshots of the web client for the review (desktop 1280×800, mobile 390×844) with the backend running; PR comment text prepared. Session 16:55–17:00. Done on the weekend between Sprint 2 and Sprint 3 (Sunday). Hours are estimated from session times. |


## Sprint 3 (2026-11-23 to 2026-12-04)

Sprint 3 milestone, in progress.

| Date | Member | WBS / Issue | Hours | AI tool | Tokens | Cost (USD) | Note |
|---|---|---|---|---|---|---|---|
| 2026-11-28 | Elif Züleyha Taçyıldız | WBS-4.3 / #3 Tailwind, shadcn/ui, React Router and base layout (PR #77, merged) | 2.0 | Claude Code | 16,967,479 | 4.66 | Day total for all rows of this date (ccusage reports per day, not per task). Commits 80c6729, 14c7d21, 1c2d3d0. Token detail: input 320 / output 146,293 / cache write 387,126 / cache read 16,433,740. Hours are the member's own estimate (about 2 h per item). |
| 2026-11-28 | Elif Züleyha Taçyıldız | WBS-2.3 / #38 Design Specification, Section 5 (class and sequence diagrams) | 2.0 | Claude Code | (in day total above) |  | Commit b6a567f on docs/design-spec (PR #75). Hours are the member's own estimate (about 2 h per item). |
| 2026-11-28 | Elif Züleyha Taçyıldız | WBS-4.3 / #26 Web auth and profile screens (PR #91, open) | 2.0 | Claude Code | (in day total above) |  | Commits 5b966b8, f7325c9. Hours are the member's own estimate (about 2 h per item). |
| 2026-11-30 | Elif Züleyha Taçyıldız | WBS-4.3 / #26 Web auth and profile screens (PR #91, open) | 2.0 | Claude Code | 10,257,573 | 2.56 | Day total for all rows of this date (ccusage reports per day, not per task). Collected on 2026-11-30, so the day is not complete. Commits ab6cb6f, ee22e08, 87cd7c0 (01:09–01:29). Token detail: input 82 / output 37,623 / cache write 297,582 / cache read 9,922,286. Hours are the member's own estimate (about 2 h per item). |
| 2026-11-30 | Elif Züleyha Taçyıldız | WBS-2.5 / #19 Effort and AI-usage log | 2.0 | Claude Code | (in day total above) |  | This file. Hours are the member's own estimate (about 2 h per item). |

| Date | Member | WBS / Issue | Hours | AI tool | Tokens | Cost (USD) | Note |
|---|---|---|---|---|---|---|---|
| 2026-12-01 | Elif Işıl Özhan | WBS-1.2 / #20 API contract, review fixes (PR #62, open) | 0.5 | Claude Code | 17,642,426 | 9.69 | Day total for all rows of this date (ccusage reports per day, not per task). Commits a8094b7, 70408cb. Token detail: input 140 / output 136,337 / cache write 443,177 / cache read 17,062,772. Hours are the member's own estimate. |
| 2026-12-01 | Elif Işıl Özhan | WBS-8.1 / #33 Search, filter and distance API (PR #97, open) | 1.0 | Claude Code | (in day total above) |  | Commit 10f6c11. Hours are the member's own estimate. |
| 2026-12-01 | Elif Işıl Özhan | WBS-2.5 / #19 Effort and AI-usage log | 0.5 | Claude Code | (in day total above) |  | This file. Hours are the member's own estimate. |
| 2026-12-01 | Elif Işıl Özhan | WBS-2.3 / #38 Design Specification, Sections 2 (Architecture) and 4 (API Design) | 0.5 | Claude Code | (in day total above) |  | Commit d5cf477 (21:22) on docs/design-spec, from the draft of 2026-11-27. Hours are the member's own estimate. |
| 2026-12-01 | Elif Işıl Özhan | WBS-10.2 / #46 Web message board with polling (PR #99) | 1.0 | Claude Code | (in day total above) |  | Commit e891def (21:56); merged 2026-12-09. Hours are the member's own estimate. |

| Date | Member | WBS / Issue | Hours | AI tool | Tokens | Cost (USD) | Note |
|---|---|---|---|---|---|---|---|
| 2026-11-25 | Aleyna Polat | WBS-1.3 / #21 CI pipeline (PR #65) | 1.0 | Claude Code | 118,027,600 | – | Commit 9a742b1; Node 22 check for PR #61. Day total for all rows of this date (UTC day), from a local script that sums the GetIn Claude Code sessions only; cost not computed. Token detail: input 694 / output 448,196 / cache write 766,780 / cache read 116,811,930. Hours estimated from commit and review times. |
| 2026-11-25 | Aleyna Polat | WBS-6.1 / #28 Listing CRUD API (PR #66, merged) | 0.5 | Claude Code | (in day total above) |  | Commit b89ac76. Hours estimated from commit and review times. |
| 2026-11-25 | Aleyna Polat | WBS-5.1 / #29 School email verification (PR #69, merged) | 0.5 | Claude Code | (in day total above) |  | Commits d2d5655, 29de79d. Hours estimated from commit and review times. |
| 2026-11-25 | Aleyna Polat | WBS-4.2 / #25 Account deletion (PR #68, merged) and review of PR #67 | 1.0 | Claude Code | (in day total above) |  | Commit efb6937. Hours estimated from commit and review times. |
| 2026-11-25 | Aleyna Polat | WBS-9.1 / #34 Participation and waitlist (PR #70, merged) | 0.5 | Claude Code | (in day total above) |  | Commit ae6c30e. Hours estimated from commit and review times. |
| 2026-11-25 | Aleyna Polat | WBS-2.3 / #38 Design Specification, Sections 3 and 7 | 0.5 | Claude Code | (in day total above) |  | Commits 4d1d986, b04f55f. Hours estimated from commit and review times. |
| 2026-11-25 | Aleyna Polat | WBS-1.4 / #37 Cloud deployment configuration (PR #74, merged) | 0.5 | Claude Code | (in day total above) |  | Commit 55841da. Hours estimated from commit and review times. |
| 2026-11-25 | Aleyna Polat | WBS-9.2 / #42 Notification service (PR #71, merged) | 0.5 | Claude Code | (in day total above) |  | Commit 1344602. Hours estimated from commit and review times. |
| 2026-11-25 | Aleyna Polat | WBS-10.1 / #45 Message board API (PR #72, merged) | 0.5 | Claude Code | (in day total above) |  | Commit efee79e. Hours estimated from commit and review times. |
| 2026-11-27 | Aleyna Polat | WBS-5.1, WBS-9.1 / #29, #34 review fixes (PR #76, merged) | 0.5 | Claude Code | 79,417,167 | – | Commit 1cf242f. Day total for all rows of this date (UTC day), from a local script that sums the GetIn Claude Code sessions only; cost not computed. Token detail: input 210 / output 108,515 / cache write 862,994 / cache read 78,445,448. Hours estimated from commit and review times. |
| 2026-11-27 | Aleyna Polat | WBS-10.1 / #45 review fixes (PR #72, merged) | 0.5 | Claude Code | (in day total above) |  | Commit 1052333. Hours estimated from commit and review times. |
| 2026-11-27 | Aleyna Polat | WBS-15.1 / #51 Admin and moderation API (PR #78, merged) | 0.5 | Claude Code | (in day total above) |  | Commit 1126b1d. Hours estimated from commit and review times. |
| 2026-11-27 | Aleyna Polat | WBS-2.3 / #38 Design Specification, review of PR #75 and Sections 3 and 7 | 0.5 | Claude Code | (in day total above) |  | Commit a6e26d2. Hours estimated from commit and review times. |
| 2026-11-27 | Aleyna Polat | WBS-1.4 / #37 review fixes (PR #74, merged) | 0.5 | Claude Code | (in day total above) |  | Commit 0308cc2. Hours estimated from commit and review times. |
| 2026-11-27 | Aleyna Polat | WBS-4.2 / #25 review fixes (PR #68, merged) | 0.5 | Claude Code | (in day total above) |  | Commit 684fac5. Hours estimated from commit and review times. |
| 2026-11-28 | Aleyna Polat | WBS-15.1 / #51 Club requests, review fixes, places of suspended users (PRs #78, #80, merged) | 1.5 | Claude Code | 28,783,935 | – | Commits 943a048, e5ba331, 967bb19, cd730fd. Day total for all rows of this date (UTC day), from a local script that sums the GetIn Claude Code sessions only; cost not computed. Token detail: input 344 / output 181,410 / cache write 615,112 / cache read 27,987,069. Hours estimated from commit and review times. |
| 2026-11-28 | Aleyna Polat | WBS-4.2 / #25 Reviews of PR #67, deletion fix (PR #81, merged) | 1.0 | Claude Code | (in day total above) |  | Commit ba664f2. Hours estimated from commit and review times. |
| 2026-11-28 | Aleyna Polat | WBS-9.2 / #42 Review fixes, no names in notifications (PRs #71, #79, merged) | 1.0 | Claude Code | (in day total above) |  | Commits 582824f, 3e9108b, fe2f3ce (the last one at 00:06 on 29 November). Hours estimated from commit and review times. |
| 2026-11-28 | Aleyna Polat | WBS-10.1 / #45 Merge of PR #72 | 0.5 | Claude Code | (in day total above) |  | Merge commits 028b43d, 3e0af25. Hours estimated from commit and review times. |
| 2026-11-28 | Aleyna Polat | WBS-4.3 / #3 Review of PR #77 | 0.5 | Claude Code | (in day total above) |  | Approved and merged on this day. Hours estimated from commit and review times. |
| 2026-11-30 | Aleyna Polat | WBS-1.3 / #21 CI review fixes (PR #65) and review of PR #85 | 0.5 | Claude Code | 41,848,109 | – | Commit 570d0be. Day total for all rows of this date (UTC day), from a local script that sums the GetIn Claude Code sessions only; cost not computed. Complete day, updated on 2026-12-04 (the first figure, 5,871,771, was collected during the day). Token detail: input 260 / output 242,724 / cache write 1,730,060 / cache read 39,875,065. Hours estimated from commit and review times. |
| 2026-11-30 | Aleyna Polat | WBS-4.2 / #25 Review of PR #83 | 0.5 | Claude Code | (in day total above) |  | PRs #79, #80 and #81 were merged on this day. Hours estimated from commit and review times. |
| 2026-11-30 | Aleyna Polat | WBS-13.1 / #48 Review of PR #89 | 0.5 | Claude Code | (in day total above) |  | Changes requested. Hours estimated from commit and review times. |
| 2026-11-30 | Aleyna Polat | WBS-12.1 / #35 Review of PR #90 | 0.5 | Claude Code | (in day total above) |  | Changes requested. Hours estimated from commit and review times. |
| 2026-11-30 | Aleyna Polat | WBS-2.3 / #38 Design Specification, Sections 3 and 7 | 0.5 | Claude Code | (in day total above) |  | Commit 91d45b2. Hours estimated from commit and review times. |
| 2026-11-30 | Aleyna Polat | WBS-2.5 / #19 Review of PR #92 and own rows | 0.5 | Claude Code | (in day total above) |  | This file. Hours estimated from commit and review times. |
| 2026-11-30 | Aleyna Polat | WBS-4.4, WBS-13.1, WBS-4.2, WBS-2.5 / #4, #48, #25, #19 Merge of PRs #82, #89, #83, #92 | 0.5 | Claude Code | (in day total above) |  | Merge commits 9d0c98d, f894c0d, ad4adc1, c9747b5; develop merged into the CI branch (ce6a880). Hours estimated from session, commit and review times. |
| 2026-11-30 | Aleyna Polat | WBS-4.3 / #26 Review comment on PR #91 | 0.5 | Claude Code | (in day total above) |  | Hours estimated from session, commit and review times. |
| 2026-11-30 | Aleyna Polat | WBS-7.1 / #40 Club & organization API (PR #95, merged 2026-12-04) | 1.0 | Claude Code | (in day total above) |  | Commit a742788. Hours estimated from session, commit and review times. |
| 2026-11-30 | Aleyna Polat | WBS-1.4 / #37 Release PR #94 (develop → main, first deployment) | 0.5 | Claude Code | (in day total above) |  | PR opened on this day, merged on 2026-12-02 by Rojhat Baran. Hours estimated from session, commit and review times. |
| 2026-11-30 | Aleyna Polat | WBS-2.3 / #38 Design Specification, Sections 3 and 7 (migration 0011, user row lock) | 0.5 | Claude Code | (in day total above) |  | Commit f06512b. Hours estimated from session, commit and review times. |
| 2026-11-30 | Aleyna Polat | WBS-1.4 / #37 Brevo e-mail sender (PR #96, merged 2026-12-04) | 1.5 | Claude Code | (in day total above) |  | Commit 22a5098. Includes the research on e-mail providers (Render's free tier blocks SMTP). Hours estimated from session, commit and review times. |
| 2026-11-30 | Aleyna Polat | WBS-12.1 / #35 Second review and approval of PR #90 | 0.5 | Claude Code | (in day total above) |  | Hours estimated from session, commit and review times. |
| 2026-11-30 | Aleyna Polat |  | 0.5 | Claude Code | (in day total above) |  | Analysis of the members' contributions in the repository and the reports; no WBS activity. Hours estimated from session, commit and review times. |
| 2026-12-02 | Aleyna Polat | WBS-7.1 / #40 develop merged into PR #95 (merge conflict, migration 0013) | 0.5 | Claude Code | 5,181,346 | – | Commit 7243a7a. Day total (UTC day), from a local script that sums the GetIn Claude Code sessions only; cost not computed. Token detail: input 124 / output 32,045 / cache write 200,828 / cache read 4,948,349. Hours estimated from session, commit and review times. |
| 2026-12-04 | Aleyna Polat | WBS-7.1, WBS-1.4 / #40, #37 Integration test and merge of PRs #95 and #96 | 0.5 | Claude Code | 75,470,051 | – | Merge commits 1b102d4, 46a9eca. Day total for all rows of this date (UTC day), from a local script that sums the GetIn Claude Code sessions only; cost not computed. Complete day, updated on 2026-12-10 (the first figure, 65,419,391, was collected during the day). Token detail: input 838 / output 410,182 / cache write 838,787 / cache read 74,220,244. Hours estimated from session, commit and review times. |
| 2026-12-04 | Aleyna Polat | #88 (review of PR #102) and review of PR #101 | 0.5 | Claude Code | (in day total above) |  | PR #101 (README live demo) approved and merged (630084a); PR #102 (NUL characters, #88): changes requested. Neither belongs to a WBS activity. Hours estimated from session, commit and review times. |
| 2026-12-04 | Aleyna Polat | WBS-11.1 / #49 Ratings and trust score logic (PR #104) | 1.0 | Claude Code | (in day total above) |  | Commits 51f3d27, be617db. Hours estimated from session, commit and review times. |
| 2026-12-04 | Aleyna Polat | WBS-6.2 / #30 Web listing form with map picker (PR #105) | 0.5 | Claude Code | (in day total above) |  | Commits 4cbc5f9, 0693bd3. Hours estimated from session, commit and review times. |
| 2026-12-04 | Aleyna Polat | WBS-11.2 / #47 Rating UI, web part (branch feature/47-rating-ui, no PR yet) | 0.5 | Claude Code | (in day total above) |  | Commit 1d5c103. The mobile part waits for the mobile auth screens (#27). Hours estimated from session, commit and review times. |
| 2026-12-04 | Aleyna Polat | WBS-2.5 / #19 Own rows | 0.5 | Claude Code | (in day total above) |  | This file. Hours estimated from session, commit and review times. |
| 2026-12-04 | Aleyna Polat | WBS-3.3 / #54 Smoke test set against the deployed system (PR #108) | 0.5 | Claude Code | (in day total above) |  | Commit ed2df04. Read-only checks of the live API, database, web and CORS, plus a short listing → join → cancel flow with a test account. Hours estimated from session and commit times. |
| 2026-12-04 | Aleyna Polat | WBS-3.3 / #54 End-to-end API and web scenarios, local stack, scenario catalogue (PR #108) | 2.0 | Claude Code | (in day total above) |  | Commit 373d0a4. 42 acceptance scenarios against the API, 14 Playwright scenarios (desktop and phone), local SQLite stack for develop, catalogue and findings in tests/e2e/README.md. All pass on develop; on the live system only the checks without accounts ran (test accounts not created yet). Hours estimated from session and commit times. |

| Date | Member | WBS / Issue | Hours | AI tool | Tokens | Cost (USD) | Note |
|---|---|---|---|---|---|---|---|
| 2026-11-25 | Rojhat Baran | WBS-12.1 / #35 develop (with PR #64) merged into the PR #58 branch | 0.0 | Claude Code | 18,517,531 | 7.71 | Merge commit dd13d85 (13:12); PR #58 merged 13:13 (07269f9). Session 13:08–13:11. Day total of the member's Claude Code rows of this date. ccusage daily cannot separate GetIn from the member's other projects on this computer (all sessions are under one project folder), so the figures are sums of the member's per-task log, which has the ccusage session figures taken at the end of each task; cache write and read are from the same sessions. Cost is ccusage's estimate. Token detail: input 208 / output 107,003 / cache write 241,636 / cache read 18,168,684. Hours are estimated from session times. |
| 2026-11-25 | Rojhat Baran | WBS-4.2 / #25 Profile and interests API (PR #67) | 0.5 | Claude Code | (in day total above) |  | Commit 7840a20 (14:39). Sessions 13:14–13:34 and 14:32–14:39; migration checked on PostgreSQL 16. Hours are estimated from session times. |
| 2026-11-25 | Rojhat Baran | WBS-2.3 / #38 Design Specification, skeleton (PR #75) | 1.0 | Claude (claude.ai chat) | – | – | Commit 6eb71da (17:03); PR #75 opened 17:05. claude.ai shows no token count. Hours are the member's own estimate. |
| 2026-11-28 | Rojhat Baran | WBS-4.2 / #25 develop merged twice into PR #67, conflicts resolved, bio moderation rules | 0.5 | Claude Code | 26,422,524 | 9.85 | Merge commits 108a451 (22:24) and 61329a4 (23:50); PR #67 merged 23:56 (50c6944). Session 22:07–23:45, idle gaps over 15 minutes excluded. Day total of the member's Claude Code rows of this date, summed from the per-task log (method in the member's first row of this sprint). Cost is ccusage's estimate. Token detail: input 256 / output 118,529 / cache write 284,830 / cache read 26,018,909. Hours are estimated from session times. |
| 2026-11-28 | Rojhat Baran | WBS-4.2 / #25 Review handling of PR #67, two develop merges | 1.0 | Claude (claude.ai chat) | – | – | Merge commits 108a451 (22:24) and 61329a4 (23:50); PR #67 merged 23:56. Separate from the Claude Code row of this date. claude.ai shows no token count. Hours are the member's own estimate. |
| 2026-11-29 | Rojhat Baran | WBS-4.2 / #25 review fixes: user row locked in profile updates and account deletion (PR #83) | 0.5 | Claude Code | 80,114,725 | 28.99 | Commit 690c53d (14:57). Session 14:30–14:55. Day total of the member's Claude Code rows of this date, summed from the per-task log (method in the member's first row of this sprint). Cost is ccusage's estimate. Token detail: input 468 / output 344,076 / cache write 788,682 / cache read 78,981,499. Hours are estimated from session times. |
| 2026-11-29 | Rojhat Baran | WBS-13.1 / #48 Natural-language listing extraction and its AI evaluation (PR #89) | 1.0 | Claude Code | (in day total above) |  | Commit fd7cb03 (21:32). Session 20:42–21:30. Evaluation with 22 samples: 98.4% of the filled fields correct, p90 1.01 s. Hours are estimated from session times. |
| 2026-11-29 | Rojhat Baran | WBS-12.1 / #35 Recommendations API with pgvector (PR #90) | 0.5 | Claude Code | (in day total above) |  | Commit 389217f (00:19 on 30 November). Session 21:45–22:17. Evaluation: 93.3% of the first five recommendations match an interest. Hours are estimated from session times. |
| 2026-11-29 | Rojhat Baran | WBS-2.2 / #22 Requirements Analysis v1.0: diagrams, word limit, release (PR #87) | 3.0 | Claude (claude.ai chat) | – | – | Commit a90d920 (20:04), PR #87 opened 20:06, release requirements-analysis-v1.0 (21:54). claude.ai shows no token count. Hours are the member's own estimate. |
| 2026-11-29 | Rojhat Baran | WBS-9.2 / #42 (review of PR #79) | 0.5 | Claude (claude.ai chat) | – | – | Approved 20:10. claude.ai shows no token count. Hours are the member's own estimate. |
| 2026-11-29 | Rojhat Baran | WBS-4.4 / #4 (review of PR #82) | 0.5 | Claude (claude.ai chat) | – | – | Approved 20:14. claude.ai shows no token count. Hours are the member's own estimate. |
| 2026-11-30 | Rojhat Baran | WBS-4.2 / #25 review fix: user row lock without deadlock, FOR NO KEY UPDATE (PR #83) | 0.5 | Claude Code | 36,384,413 | 14.65 | Commits 86d0764 (merge) and d46f3e4 (16:18); PR #83 merged 17:09 (ad4adc1). Session 15:41–16:13. Day total of the member's Claude Code rows of this date, summed from the per-task log (method in the member's first row of this sprint). Cost is ccusage's estimate. Token detail: input 388 / output 200,252 / cache write 437,415 / cache read 35,746,358. Hours are estimated from session times. |
| 2026-11-30 | Rojhat Baran | WBS-13.1 / #48 review fixes (PR #89) | 0.5 | Claude Code | (in day total above) |  | Commits 44b1edd (merge) and 18ef966 (16:43); PR #89 merged 17:10 (f894c0d). Session 16:25–16:43. Hours are estimated from session times. |
| 2026-11-30 | Rojhat Baran | WBS-12.1 / #35 review fixes (PR #90) | 0.5 | Claude Code | (in day total above) |  | Commits ef229d5 (merge) and 354c54d (17:59); PR #90 merged 22:40 (2f6b021). Session 17:19–17:46. Hours are estimated from session times. |
| 2026-11-30 | Rojhat Baran | WBS-4.2 / #25 Review handling and merge of PR #83 | 0.5 | Claude (claude.ai chat) | – | – | PR #83 merged 17:09. 1.5 h for the three rows of this date about PRs #83, #89 and #90; the split is an estimate. claude.ai shows no token count. Hours are the member's own estimate. |
| 2026-11-30 | Rojhat Baran | WBS-13.1 / #48 Review handling and merge of PR #89 | 0.5 | Claude (claude.ai chat) | – | – | PR #89 merged 17:10. Part of the 1.5 h above; the split is an estimate. Hours are the member's own estimate. |
| 2026-11-30 | Rojhat Baran | WBS-12.1 / #35 Review handling and merge of PR #90 | 0.5 | Claude (claude.ai chat) | – | – | PR #90 merged 22:40. Part of the 1.5 h above; the split is an estimate. Hours are the member's own estimate. |
| 2026-11-30 | Rojhat Baran | WBS-2.5 / #19 (review of PR #92) | 0.5 | Claude (claude.ai chat) | – | – | No review of the member is recorded on GitHub; the PR was open only on this date (opened 02:48, merged 17:10), so the row is dated 30 November. claude.ai shows no token count. Hours are the member's own estimate. |
| 2026-12-02 | Rojhat Baran | WBS-2.3 / #38 Design Specification, Sections 1, 6 and 8 (PR #75) | 0.0 | Claude Code | 5,178,818 | 2.67 | Commit 48b695c (21:28). Session 21:01–21:14. Day total of the member's Claude Code rows of this date, summed from the per-task log (method in the member's first row of this sprint). Cost is ccusage's estimate. Token detail: input 90 / output 33,454 / cache write 125,086 / cache read 5,020,188. Hours are estimated from session times. |
| 2026-12-02 | Rojhat Baran | WBS-2.3 / #38 Design Specification, Sections 1, 6 and 8 (PR #75) | 2.0 | Claude (claude.ai chat) | – | – | Commit 48b695c (21:28). Separate from the Claude Code row of this date. claude.ai shows no token count. Hours are the member's own estimate. |
| 2026-12-02 | Rojhat Baran | WBS-1.4 / #37 Deployment: Render, Neon, Vercel, live demo; README (PR #101) | 2.0 | Claude (claude.ai chat) | – | – | PR #94 (develop → main) merged 21:47; Render deployments 21:56 and 22:17; README commits e952c8d (22:28) and be46531 (22:34), PR #101 opened 22:31. The member's estimate covers 2–3 December, but every commit, pull request and deployment is on 2 December, so the row is dated 2 December. claude.ai shows no token count. Hours are the member's own estimate. |
| 2026-12-02 | Rojhat Baran | WBS-1.4 / #37 (review of PR #94) | 0.5 | Claude (claude.ai chat) | – | – | Approved 21:42; merged by the member 21:47. claude.ai shows no token count. Hours are the member's own estimate. |
| 2026-12-02 | Rojhat Baran | WBS-7.1 / #40 (review of PR #95) | 0.5 | Claude (claude.ai chat) | – | – | Approved 21:43, with PO decisions. claude.ai shows no token count. Hours are the member's own estimate. |
| 2026-12-02 | Rojhat Baran | WBS-4.3 / #26 (review of PR #100) | 0.5 | Claude (claude.ai chat) | – | – | Approved 21:44. claude.ai shows no token count. Hours are the member's own estimate. |
| 2026-12-04 | Rojhat Baran | WBS-4.2 / #88 NUL character in text fields: 422 instead of 500 (PR #102) | 0.5 | Claude Code | 42,481,932 | 17.50 | Commit 9d94d4f (01:02). Session 00:21–00:57. Found in the review of PR #67 (#25), so it is logged under the profile API; the fix is in the schema base of all request bodies. Day total of the member's Claude Code rows of this date, summed from the per-task log (method in the member's first row of this sprint). Collected on 2026-12-04 at 01:31, so the day is not complete. Cost is ccusage's estimate. Token detail: input 286 / output 264,609 / cache write 483,278 / cache read 41,733,759. Hours are estimated from session times. |
| 2026-12-04 | Rojhat Baran | WBS-2.5 / #19 Effort and AI-usage log | 0.5 | Claude Code | (in day total above) |  | This file. Session 01:06–01:42. Hours are estimated from session times. |
| 2026-12-04 | Rojhat Baran | WBS-4.2, WBS-2.5 / #88, #19 Pull request preparation (PR #102 and the #19 pull request) | 0.5 | Claude (claude.ai chat) | – | – | PR #102 opened 01:04. One estimate for both pull requests. claude.ai shows no token count. Hours are the member's own estimate. |


## Sprint 4 (2026-12-07 to 2026-12-18)

Sprint 4 milestone.

| Date | Member | WBS / Issue | Hours | AI tool | Tokens | Cost (USD) | Note |
|---|---|---|---|---|---|---|---|
| 2026-12-09 | Aleyna Polat | WBS-6.2, WBS-11.1, WBS-3.3 / #30, #49, #54 develop merged into PRs #105, #104, #108; all three merged | 1.0 | Claude Code | 45,163,993 | – | Merge commits f54f30c, bcca079, c60debd, 36344b2, 80028d5, 8ef2861. Day total for all rows of this date (UTC day), from a local script that sums the GetIn Claude Code sessions only; cost not computed. Complete day. Token detail: input 644 / output 209,398 / cache write 828,388 / cache read 44,125,563. Hours estimated from session, commit and review times. |
| 2026-12-09 | Aleyna Polat | Reviews of PRs #102, #107, #116 and #117 | 1.0 | Claude Code | (in day total above) |  | #102 (#88) and #107 (WBS-5.2 / #39 web) merged (a17c31c, e507315). The reviews cover several activities, so no single WBS. Hours estimated from session, commit and review times. |
| 2026-12-09 | Aleyna Polat | #110 Club admin must be a verified student of the club's university (PR #121, merged) | 0.5 | Claude Code | (in day total above) |  | Commit ab3552f, merged 038aa7b. Bug fix, no WBS activity. Hours estimated from session, commit and review times. |
| 2026-12-09 | Aleyna Polat | WBS-11.2 / #47 Rating UI, web part (PR #122) | 1.0 | Claude Code | (in day total above) |  | Commit 99be6c5, develop merged in 2cd63d8, review requested. Hours estimated from session, commit and review times. |
| 2026-12-09 | Aleyna Polat | #112 Review of PR #124 (moderation recheck), changes requested | 1.0 | Claude Code | (in day total above) |  | Four blocking findings and three notes. #112 belongs to no WBS activity. Hours estimated from session, commit and review times. |
| 2026-12-09 | Aleyna Polat | WBS-1.4 / #37 Brevo account and API key setup | 0.5 | Claude Code | (in day total above) |  | Guidance session, no commit; the key setup was not finished. Hours estimated from session, commit and review times. |
| 2026-12-09 | Aleyna Polat | WBS-4.4 / #27 Mobile registration, secure sessions and profile editing (PR #125) | 0.5 | Codex | 57,526,951 | – | Added account registration, sign-in and sign-out, secure session storage and profile editing. Commit 4c39b45 and draft PR opened at 19:43 UTC. Mobile CI passed. Android device acceptance is pending. Day total of the Codex rows of this date, from the local Codex session logs of GetIn only. Separate from the Claude Code total of this date. Token detail: input 57,444,637 / cached input 56,441,728 / output 82,314 / reasoning 29,164. Hours estimated from session, commit and review times. |
| 2026-12-09 | Aleyna Polat | WBS-1.3 / #21 Update and merge test coverage reporting (PR #85) | 0.0 | Codex | (in day total above) | – | Updated the branch from develop (30345ee), checked CI and approved and merged it at 18:14 UTC (96bb418). Hours estimated from session, commit and review times. |
| 2026-12-09 | Aleyna Polat | WBS-9.2 / #42 Fix the Expo push migration and merge (PR #86) | 0.5 | Codex | (in day total above) | – | Reviewed the Expo push change, fixed the Alembic chain and Ruff checks (b7a7c36), then approved and merged it at 19:38 UTC (182254d). Hours estimated from session, commit and review times. |
| 2026-12-10 | Aleyna Polat | WBS-11.2 / #47 Rating UI, mobile part (PR #126) | 0.5 | Claude Code | 47,568,130 | – | Commit a162d18. Day total for all rows of this date (UTC day), from a local script that sums the GetIn Claude Code sessions only; cost not computed. Collected on 2026-12-10 at 19:33 UTC, so the day is not complete. Token detail: input 516 / output 200,041 / cache write 1,036,262 / cache read 46,331,311. Hours estimated from session, commit and review times. |
| 2026-12-10 | Aleyna Polat | WBS-9.3 / #44 Mobile listing detail, participation, organizer panel and notifications (PR #127) | 0.5 | Claude Code | (in day total above) |  | Commit f9de16d. Hours estimated from session, commit and review times. |
| 2026-12-10 | Aleyna Polat | WBS-10.2 / #46 Mobile message board (PR #128) | 0.5 | Claude Code | (in day total above) |  | Commit e9f5d16. Hours estimated from session, commit and review times. |
| 2026-12-10 | Aleyna Polat | WBS-8.3 / #43 Mobile discovery, search, filters and map (PR #129) | 1.5 | Claude Code | (in day total above) |  | Commit 96e5788. Includes adding expo-location and react-native-maps. Hours estimated from session, commit and review times. |
| 2026-12-10 | Aleyna Polat | WBS-6.3 / #31 Mobile listing form: create, edit, cancel (PR #130) | 1.0 | Claude Code | (in day total above) |  | Commit 244c1a0. Hours estimated from session, commit and review times. |
| 2026-12-10 | Aleyna Polat | WBS-13.2 / #50 Natural-language box on the mobile listing form (PR #131) | 0.5 | Claude Code | (in day total above) |  | Commit aa9ee06. Hours estimated from session, commit and review times. |
| 2026-12-10 | Aleyna Polat | WBS-5.2 / #39 Mobile student verification screens (PR #132) | 0.5 | Claude Code | (in day total above) |  | Commit c7afd1c. GitHub returned HTTP 500 when the PR was opened against its base branch; opened against develop and then retargeted. Hours estimated from session, commit and review times. |
| 2026-12-10 | Aleyna Polat | WBS-9.2 / #42 Mobile push registration and notification preferences (PR #133) | 0.5 | Claude Code | (in day total above) |  | Commit f81f47b. Not tried on a device; push needs an Android development build. Hours estimated from session, commit and review times. |
| 2026-12-10 | Aleyna Polat | WBS-1.3 / #21 CI also runs on PRs into feature branches (PR #134) | 0.5 | Claude Code | (in day total above) |  | Commit c0e73ab. Hours estimated from session, commit and review times. |
| 2026-12-10 | Aleyna Polat | WBS-2.5 / #19 Progress overview by area and own rows | 0.5 | Claude Code | (in day total above) |  | This file. Hours estimated from session, commit and review times. |
| 2026-12-10 | Aleyna Polat | WBS-8.2 / #41 Web discovery integration and location privacy fix (PR #116) | 0.0 | Codex | 29,003,650 | – | Resolved the navigation conflict and kept device coordinates in temporary page state (e55904f). Approved and merged at 13:45 UTC (ffcde30). Day total of the Codex rows of this date, from the local Codex session logs of GetIn only. Separate from the Claude Code total of this date. Token detail: input 28,965,806 / cached input 28,025,088 / output 37,844 / reasoning 18,711. Collected on 2026-12-10 at 21:03 UTC, so the day is not complete. Hours estimated from session, commit and review times. |
| 2026-12-10 | Aleyna Polat |  | 0.0 | Codex | (in day total above) | – | Re-reviewed PR #124 at 0a71b85 and posted a comment at 13:34 UTC. The two P1 findings were divergent Alembic 0015 heads and a moderation race during concurrent listing updates. Issue #112 has no WBS activity in this log. Hours estimated from session, commit and review times. |

| Date | Member | WBS / Issue | Hours | AI tool | Tokens | Cost (USD) | Note |
|---|---|---|---|---|---|---|---|
| 2026-12-09 | Elif Işıl Özhan | WBS-1.2 / #20 API contract aligned with develop (#95, #96) and PR #104; moderation reporters and suspended users added (PR #62, open) | 0.5 | Claude Code | 89,006,566 | 30.77 | Day total for all rows of this date (ccusage reports per day, not per task). Commits b5252e5, f1dfa89. Token detail: input 618 / output 286,604 / cache write 934,560 / cache read 87,784,784. Hours are the member's own estimate. |
| 2026-12-09 | Elif Işıl Özhan | WBS-10.2 / #46 Web message board: develop merges, author links to profiles, route parameter and review suggestions (PR #99, merged) | 0.5 | Claude Code | (in day total above) |  | Commits c4e4982, 3b501f9, e3a6e68, 2fd5b6a; merged 12:07. Hours are the member's own estimate. |
| 2026-12-09 | Elif Işıl Özhan | WBS-15.2 / #52 Web admin panel and report dialog; moderation backend: reporters in the queue and suspended users list (PR #114, merged) | 1.0 | Claude Code | (in day total above) |  | Commits f9bc2a3, 2b79ae7, 3ed35bf; merged 11:53. The contract part is in PR #62 (row of WBS-1.2 above). Hours are the member's own estimate. |
| 2026-12-09 | Elif Işıl Özhan | WBS-7.2 / #32 Web club pages, membership and club administration (PR #115, merged) | 0.5 | Claude Code | (in day total above) |  | Commits a699aa7, 4d0c5c3; merged 11:59. Hours are the member's own estimate. |
| 2026-12-09 | Elif Işıl Özhan | WBS-8.2 / #41 Web discovery page with filters and map (PR #116) | 0.5 | Claude Code | (in day total above) |  | Commit b1a1bc4, on top of PR #105. Hours are the member's own estimate. |
| 2026-12-09 | Elif Işıl Özhan | WBS-2.5 / #19 Effort and AI-usage log | 0.5 | Claude Code | (in day total above) |  | This file. Hours are the member's own estimate. |
| 2026-12-09 | Elif Işıl Özhan | WBS-3.2 / #53 (review of PR #113) | 0.5 | Claude Code | (in day total above) |  | Review of the AI evaluation (PR #113, merged 11:32). Hours are the member's own estimate. |
| 2026-12-09 | Elif Işıl Özhan | WBS-2.3 / #38 Design Specification, Sections 2 and 4 updated, stale statuses refreshed (PR #75) | 0.5 | Claude Code | (in day total above) |  | Commits e7010cc (12:53, Sections 2 and 4 to the state of develop) and b454231 (12:54, statuses in Sections 3, 5 and 8) on docs/design-spec. Hours are the member's own estimate. |
| 2026-12-13 | Elif Işıl Özhan | WBS-8.2 / #41 My listings page (PR #143) | 1.0 | Claude Code | 17,571,352 | 7.31 | Day total for all rows of this date (ccusage reports per day, not per task). Commit 67f6725 (18:08). Token detail: input 234 / output 91,454 / cache write 254,723 / cache read 17,224,941. Hours are the member's own estimate. |
| 2026-12-13 | Elif Işıl Özhan | WBS-7.2 / #32 Official club events, GET /users/me/clubs, club-members audience (PR #144) | 2.0 | Claude Code | (in day total above) |  | Commits 72c45ed, 2651386, 82cb1aa (18:19–18:26). Hours are the member's own estimate. |
| 2026-12-13 | Elif Işıl Özhan | WBS-1.2 / #20 API contract synced with develop (PR #62) | 0.5 | Claude Code | (in day total above) |  | Commit 1ac8007 (18:45). Hours are the member's own estimate. |
| 2026-12-13 | Elif Işıl Özhan | WBS-3.4 / #55 Test Report: coverage, PostgreSQL and browser/viewport measurements (PR #140) | 1.0 | Claude Code | (in day total above) |  | Measurements run this day; committed as c6d9c08 on 2026-12-16 (19:04), with the merge 6e318bd. Hours are the member's own estimate. |
| 2026-12-16 | Elif Işıl Özhan | WBS-1.2 / #20 Review changes from Hakan, reinstatement endpoint, Prism mock under /api/v1 (PR #62, merged) | 1.0 | Claude Code | 27,051,624 | 11.14 | Day total for all rows of this date (ccusage reports per day, not per task). Measured at 20:09 on 2026-12-16, so the day is not complete. Commit d27af16 (19:14); PR #62 merged 19:24 (fcd4d60). Token detail: input 260 / output 85,281 / cache write 518,068 / cache read 26,448,015. Hours are the member's own estimate. |
| 2026-12-16 | Elif Işıl Özhan | WBS-7.2 / #32 Conflicts with #137 resolved, club kept through autofill (PR #144, merged) | 1.0 | Claude Code | (in day total above) |  | Commits 719b873 (merge), f2c7c5b (19:26–19:29); PR #144 merged 19:48 (fedd3b5). Hours are the member's own estimate. |
| 2026-12-16 | Elif Işıl Özhan | WBS-8.2 / #41 Merged develop, review notes, navbar on small screens (PR #143) | 1.0 | Claude Code | (in day total above) |  | Commits 776431c (merge), e26d02f (19:51–19:53). Hours are the member's own estimate. |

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
