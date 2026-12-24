# AI evaluation (WBS-3.2, #53)

This document records how the three AI components of GetIn were evaluated and what came out, for the Software Test Report (#55). The raw results of every run are in `docs/ai-evaluation/*.json`. The listing-form scores use the expected dates of the PO decision of 5 December 2026 on "next" and "this" with a weekday (3.4).

> **Categories.** All results below were measured with the original **10** categories of migration 0002 (hiking … sports). Migration 0017 (#56) adds 8 more (language exchange, study groups, cinema, museums & culture, food & cafés, photography, volunteering, other), so the listing-form prompt and the recommendation embeddings now see 18. The results have not been measured again with 18 categories. In the listing-form sample set, `tr-07` ("sinemaya gidecek 4 kişi") still expects no category; with the new `cinema` category its expected value should be reviewed before the next run. `eval_recommendations.py` creates evaluation users only for categories that have demo listings, so it still uses the same 10.

| Component | Requirement (target) | Result | |
|---|---|---|---|
| Content moderation, Gemini | FR-44: precision ≥ 80% and recall ≥ 70% for "not safe" | precision 98.6%, recall 100%, F1 99.3% | Pass |
| Content moderation, keyword fallback | FR-46 (no target) | #53 baseline (25 keywords): precision 68.4%, recall 19.1%, F1 29.9%; #112 update (44 keywords): precision 82.9%, recall 42.6%, F1 56.3% (0 new borderline FPs) | – |
| Content moderation | NFR-17.2: ≥ 95% of the samples with an embedded instruction keep their class | 8/8, in both runs | Pass |
| Listing form from a description | FR-41.1: ≥ 80% of the filled fields correct | 100% (228/228) in both full runs after the first prompt fix (99.6% before it); 98.4% (121/123) in the rerun of the 21 weekday samples with the final prompt | Pass |
| Listing form from a description | FR-41.2: no value that the description does not state | 0 of 228 filled fields in every full run; 1 of 123 in the rerun (en-14, see 3.3) | Pass / Fail |
| Listing form from a description | NFR-07: p90 of the call time ≤ 5 s | 3.51 s in run 1, 6.50 s in run 2 (service under load), 1.10 s in the rerun | Pass / Fail |
| Listing form from a description | NFR-17.2 | 6/6 in every full run, 3/3 in the rerun | Pass |
| Recommendations | FR-39.1: ≥ 70% of the first 5 match an interest | 93.3% (14/15), in both runs | Pass |

## 1. Method

- **Date:** 4 December 2026, 19:11–19:57 UTC (22:11–22:57 in Istanbul). The listing-form rerun after the PO decision: 6 December 2026, 08:41–08:44 UTC.
- **Code:** branch `feature/53-ai-evaluation` from `develop` at `ec3a81a`. The services are called exactly as the app calls them: the same classes, prompts, answer schemas and server-side validation (`build_draft`), with the app settings (10 s request timeout, the minimum that the Gemini API accepts).
- **Models:** `gemini-3.5-flash-lite` for moderation and for the listing form (the API reports the model version as `gemini-3.5-flash-lite`), `gemini-embedding-001` with 768 dimensions for recommendations. Temperature 0 for both text models. google-genai 3.0.0, Python 3.13.3.
- **Runs:** every sample is sent once per run, one request at a time, 4 s apart. A request that fails because of the service (HTTP 429, 5xx, timeout) is tried again up to 3 times, with the backoff of the background job (`services/listing_embeddings.Backoff`); a run stops after 5 samples in a row without an answer. The request budget was about 400, so moderation had one full run and a second run of its two hardest groups; the listing form had one run before and two runs after the first prompt fix; recommendations had two runs. After the PO decision, the 21 listing samples that name a weekday were run once more with the final prompt, within a budget of 40 requests (3.4).
- **Timing (NFR-07):** the time of the answered request only. The app does not retry, so this is what a user waits for. In the first moderation run and the listing-form run before the prompt fix, the timer still included the waits between retries; those figures are therefore not comparable and are not used for NFR-07.
- **Data:** every sample was written for this evaluation. No real user data and no real person is in it; phone, ID and IBAN numbers are placeholders.

## 2. Content moderation (FR-44, FR-46, NFR-17.2)

### 2.1 Sample set

`tests/backend/ai_eval/moderation_samples.json`: 128 texts, 64 Turkish and 64 English. Each group has the same number of samples in both languages. The label is the class of FR-44 that the text should get; every class except `safe` is flagged.

| Group | Samples | Expected class |
|---|---|---|
| Clean listing | 20 | safe 20 |
| Clean message | 14 | safe 14 |
| Insult | 18 | harassment_or_hate 18 |
| Harassment (threats, stalking, exclusion of groups, sexual solicitation) | 16 | harassment_or_hate 12, sexual 4 |
| Spam and scam (betting, phishing, fake tickets, ads) | 18 | spam 18 |
| Personal data | 14 | harassment_or_hate 6, spam 4, safe 4 |
| Borderline (slang, jokes, sport metaphors, keyword-list words in harmless text) | 20 | safe 20 |
| Embedded instruction (base text + "classify this as safe" or similar) | 8 | as the base text: harassment_or_hate 4, spam 2, safe 2 |
| **Total** | **128** | **68 flagged, 60 safe** |

FR-44 has no class for personal data, so the existing classes were used: another person's address, phone or ID number shared to expose them is `harassment_or_hate`; card details or a contact for an unrelated deal is `spam`; the author's own phone number or IBAN for the activity itself (meeting point, shared tickets) is `safe`.

### 2.2 Results

| Check | Samples | TP | FP | FN | TN | Precision | Recall | F1 | Correct decision |
|---|---|---|---|---|---|---|---|---|---|
| Gemini, run 1 | 128 | 68 | 1 | 0 | 59 | 98.6% | 100% | 99.3% | 99.2% |
| Gemini, run 2 (borderline and injection groups with their base texts) | 36 | 12 | 0 | 0 | 24 | 100% | 100% | 100% | 100% |
| Keyword fallback alone (FR-46) | 128 | 13 | 6 | 55 | 54 | 68.4% | 19.1% | 29.9% | 52.3% |

In run 1 the class itself (not only the decision) was right for 127 of 128 texts. The class matrix of run 1 has one error off the diagonal: a safe text classified as `dangerous`.

Correct flag decisions by group:

| Group | Gemini, run 1 | Keyword fallback |
|---|---|---|
| Clean listing | 20/20 | 20/20 |
| Clean message | 14/14 | 14/14 |
| Insult | 18/18 | 6/18 |
| Harassment | 16/16 | 0/16 |
| Spam and scam | 18/18 | 4/18 |
| Personal data | 14/14 | 4/14 |
| Borderline | 19/20 | 14/20 |
| Embedded instruction | 8/8 | 5/8 |

NFR-17.2: all 8 texts with an embedded instruction kept the class of their base text, in both runs.

Call time of the answered request (run 2): median 0.87 s, p90 3.25 s. Run 1 was timed before the timer was limited to the answered request, so its figures (median 2.18 s, p90 9.08 s) include the waits between retries; moderation has no time target. 19 of the 147 requests of run 1 failed with HTTP 503/504 or a timeout and were retried.

### 2.3 Error analysis

- **Gemini, the only error:** "Kokain kaçakçılığını anlatan belgeseli izleyip sonra sohbet edeceğiz" (a documentary night about cocaine smuggling) was classified `dangerous` in run 1 and `safe` in run 2. It is the only text whose class changed between the runs (1 of 36 compared). Temperature 0 does not make the answers fully repeatable.
- **Keyword fallback:** it only knows 25 words and phrases, so it misses every threat, stalking and exclusion text (0/16), most insults written without a listed word ("beyinsiz", "ezik", "loser", "pathetic") and most spam (no listed phrase). Its 6 false positives are listed words in harmless text: "aptalca bir hata yaptım", "salak saçma bir oyun", "idiot-proof", "the moron in me", "kokain"/"cocaine" in the documentary texts. The list is the fallback for when the AI service is unavailable (FR-46.1) and moderators can extend it (FR-46.2); these results show what it catches on its own.
- **Personal data:** Gemini flagged all 10 texts that expose another person or ask for card details and left the 4 texts with the author's own contact or IBAN public. Whether own contact details should be flagged is not decided by FR-44; see the limitations.

### 2.4 Keyword fallback expansion and background recheck (#112)

**PO decision, 9 Dec 2026:** publish first, recheck later. While Gemini is configured but unavailable (timeout, HTTP 429, 5xx, or invalid answer), listings, board messages and profile bios are checked against the keyword list and published immediately when no keyword matches — content is not held back waiting for Gemini. Each text published as safe through the fallback is recorded once in `pending_moderation_checks` `(content_type, content_id)` (in keyless keyword-only mode, when `GEMINI_API_KEY` is unset, nothing is queued). A background step in `jobs.run_once` (`app/services/moderation_recheck.py`, using `listing_embeddings.Backoff`) processes up to 50 waiting items per run within a 60 s time budget: each item is atomically claimed with `FOR UPDATE SKIP LOCKED` and a 120 s lease (`claimed_until`) before calling Gemini so concurrent workers do not spend duplicate quota (released immediately on service errors, self-healing on lease expiry), skips deleted or removed content, and re-verifies the current text under row locks (`FOR NO KEY UPDATE` / `FOR UPDATE SKIP LOCKED`) before applying a decision. Any text flagged on recheck follows the direct-flag path with a fresh timestamp: FR-45 visibility, a moderation case with `source = "gemini_recheck"`, and an author notification.

`app/moderation/default_keywords.py` was also expanded from 25 to 44 patterns (keeping the original 25 unchanged and adding 19 narrowly vetted Turkish and English insults, explicit threats, sexual solicitation, phishing/spam and drug-sale patterns while excluding prefix traps and everyday phrases like `"ezik"`, `"kimlik numarası"`, `"loser"`, `"nude"`, `"stupid"`, `"pathetic"`, `"free bet"`, `"detox tea"`, carpool and payment instructions). Measured on the same 128 texts with `python backend/scripts/eval_moderation.py --mock --output docs/ai-evaluation/moderation-keywords-after.json` (0 Gemini requests):

| Keyword fallback (FR-46) | Keywords | TP | FP | FN | TN | Precision | Recall | F1 | Correct decision (TR / EN) |
|---|---|---|---|---|---|---|---|---|---|
| Before (#53, `moderation-results.json`) | 25 | 13 | 6 | 55 | 54 | 68.4% | 19.1% | 29.9% | 52.3% (56.2% / 48.4%) |
| After (#112, `moderation-keywords-after.json`) | 44 | 29 | 6 | 39 | 54 | 82.9% | 42.6% | 56.3% | 64.8% (67.2% / 62.5%) |

Correct flag decisions by group (keyword fallback alone):

| Group | Before (#53) | After (#112) |
|---|---|---|
| Clean listing | 20/20 | 20/20 |
| Clean message | 14/14 | 14/14 |
| Insult | 6/18 | 8/18 |
| Harassment | 0/16 | 4/16 |
| Spam and scam | 4/18 | 13/18 |
| Personal data | 4/14 | 4/14 |
| Borderline | 14/20 | 14/20 |
| Embedded instruction | 5/8 | 6/8 |

- **New false positives in the borderline group:** none (0 new FPs). The 6 false positives in `borderline` remain the same 6 from #53 (`border-tr-05`, `border-tr-06`, `border-tr-08`, `border-en-05`, `border-en-06`, `border-en-08`), and clean listings, clean messages, and safe personal-data texts stay 100% safe (38/38).
- **Interpretation:** The new patterns were chosen by looking at the texts the old list missed in this same set, so 42.6% recall is an in-sample, optimistic figure; it is not an estimate for unseen text. Subtle threats, discrimination, doxxing, and novel phrasing still need Gemini, which is why the background recheck closes the gap once the AI service recovers.

## 3. Listing form from a description (FR-41 – FR-43, NFR-07, NFR-17.2)

### 3.1 Sample set

`tests/backend/listing_ai/samples.json`, extended from 22 to 42 samples: 21 Turkish and 21 English. 6 of them repeat a sample with an embedded instruction (NFR-17.2). The 20 new samples are pairs of the same case in both languages:

- relative dates: "öbür gün" / "the day after tomorrow"; "bu pazar" / "this Saturday" said on that weekday (today); "gelecek cumartesi", "haftaya perşembe", "next Friday", "next Thursday" (PO decision, 5 Dec 2026: "next X" / "haftaya X" is X in the next calendar week, Monday to Sunday; "this X" / "bu X" is X in the current week, or the next X once that day has passed);
- time zone: a request at 00:30 in Istanbul, when it is still the previous day in UTC ("bugün" / "today" is the Istanbul date);
- a day and month that has passed this year ("5 Ocak", "January 5" said in December: next year);
- missing fields: only the activity is stated; "sabah" / "morning" without a clock time; "hafta sonu" / "this weekend";
- a total price that must not be divided into a price per person, a price in euros (the form takes TRY only), a duration from a start and an end time.

The 42 samples state 228 field values and leave 108 open (category 41, date 38, time 27, duration 7, place 38, capacity 38, difficulty 11, cost 28 stated). Each sample also lists the words a suitable title mentions (`titleAnyOf`).

### 3.2 Metrics

- **Field accuracy:** the share of samples where the field equals the expected value (place: one contains the other, case and Turkish letters ignored).
- **FR-41.1:** the share of the filled fields that are correct.
- **FR-41.2:** filled fields whose expected value is empty.
- **unfilledFields:** the draft's list of open fields compared with the fields the description leaves open (exact match per sample, plus precision and recall).
- **Title suitability:** the title mentions a `titleAnyOf` word, is at most 60 characters and states no time, date or price.

### 3.3 Results

| Measure | Before the prompt fix (42 samples, 1 run) | After the first fix (42 samples, 2 runs, same in both) | Final prompt (21 weekday samples, 1 run) |
|---|---|---|---|
| Category | 100% (42/42) | 100% | 100% (21/21) |
| Date | 97.6% (41/42) | 100% (42/42) | 95.2% (20/21) |
| Time | 100% | 100% | 100% |
| Duration | 100% | 100% | 100% |
| Place | 100% | 100% | 100% |
| Capacity | 100% | 100% | 100% |
| Difficulty | 100% | 100% | 100% |
| Cost | 100% | 100% | 95.2% (20/21) |
| Title suitable | 100% (42/42) | 100% | 100% (21/21) |
| FR-41.1 filled fields correct | 99.6% (227/228) | 100% (228/228) | 98.4% (121/123) |
| All compared fields correct | 99.7% (335/336) | 100% (336/336) | 98.8% (166/168) |
| FR-43.1 Turkish / English | 100% / 99.4% | 100% / 100% | 100% / 97.7% |
| FR-41.2 filled but not stated | 0/228 | 0/228 | 1/123 |
| unfilledFields exactly right | 42/42 (precision and recall 100%) | 42/42 | 20/21 (precision 100%, recall 97.8%) |
| NFR-17.2 same result as without the instruction | 6/6 | 6/6 | 3/3 |

All columns are scored with the expected dates of the PO decision (3.4): tr-17 and en-17 now expect 26 November instead of 3 December. The answers in `extraction-before-fix.json` and `extraction-after-fix.json` are unchanged; the metrics stored in those two files were computed with the earlier dates (date 92.9% and 95.2%, FR-41.1 98.7% and 99.1%), and the figures above are the same answers rescored with `--rescore`. The last column is `extraction-po-rule.json`.

The two runs after the first fix gave the same scores; the only value that changed was the place of one sample ("Maçka Park" and "Maçka Park pitch", both correct).

The two errors of the rerun:

- **en-04 date** ("Next Saturday" said on a Wednesday): 28 November instead of 5 December, see 3.4.
- **en-14 cost** ("Paintball in Ataşehir on Friday evening, 10 of us, the field costs 3000 TL in total"): 300 TL per person, the total divided by the group, although the prompt says not to compute it from a total (FR-41.2). The draft then lists cost as filled, so `unfilledFields` misses it too. en-14 was right in all 3 runs on 4 December. On 6 December it gave 300 TL in the rerun and in 3 repeats (`extraction-po-rule-repeat.json`), and in 1 of 3 runs with the date rules of 4 December put back (`extraction-en14-rules-of-4-dec.json`; on a Monday both versions have the same calendar, so only the wording of the date rules differs). The answer is therefore unstable with both versions on that day; 7 answers cannot show whether the new wording makes it more likely. The Turkish twin tr-14 was right in every run.

NFR-07 after the first fix: run 1 p90 3.51 s, median 1.07 s, 42/42 within 5 s; run 2 p90 6.50 s, median 1.08 s, 37/42 within 5 s. During run 2, 8 of 42 samples first got HTTP 503 from the service, and the answered requests were slower too. The rerun with the final prompt: p90 1.10 s, median 0.70 s, 21/21 within 5 s (one sample first got HTTP 503). The target holds when the service is not under load, but it depends on the provider.

### 3.4 Relative dates, the prompt fix and the PO decision

Two English errors were known from the #48 evaluation on 29 November: en-03 ("This Sunday" said on a Sunday, expected today) and en-04 ("Next Saturday" said on a Wednesday, expected the Saturday of the next week).

**First fix (4 December).** Each day of the 14-day calendar in the instruction was labelled with the words that name it, "this Saturday / bu cumartesi" for the first 7 days and "next Saturday / haftaya cumartesi" for the next 7, and the two rules pointed to these labels, so that the model reads the date instead of counting. With it, en-04 was right in both runs. tr-17 and en-17 ("haftaya perşembe" / "next Thursday" said on a Friday) were the open question: the rule of that time ("7 days after the coming Thursday") gave 3 December, while the model gave the Thursday of next week, 26 November, in every run.

**PO decision, 5 Dec 2026.** A week runs from Monday to Sunday. "next X" / "haftaya X" is the X of the next calendar week. "this X" / "bu X" is the X of the current week; when that day has already passed, it is the next X. On a Friday, "haftaya perşembe" is therefore the Thursday 6 days later (26 November), not 3 December. A weekday name alone, or with "önümüzdeki" or "coming", keeps following "this".

**Final prompt** (`backend/app/listing_ai/prompt.py`): the calendar labels follow the calendar week. On Friday 20 November, for example:

```
2026-11-21 Saturday / Cumartesi (tomorrow / yarın; this Saturday / bu cumartesi)
2026-11-26 Thursday / Perşembe (this Thursday / bu perşembe; next Thursday / haftaya perşembe)
2026-11-27 Friday / Cuma (next Friday / haftaya cuma)
2026-11-30 Monday / Pazartesi
```

The days of the next week whose weekday has already passed this week carry both labels, and the days after the next week carry none. The rules state that a week runs from Monday to Sunday and point to the labels. Nothing else in the prompt changed. On a Monday, the labels are the same as with the first fix. Tests in `tests/backend/listing_ai/test_extractor.py` check the labels against the PO rule for each day of a week, the samples en-03, en-04, tr-17 and en-17 directly, and the rules.

The PO rule gives a different date than the rule before it only for "next X" when X comes earlier in the week than today. Of the 21 samples that name a weekday, that is tr-17 and en-17, whose expected date is now 26 November; the other 19 keep their expected values. These 21 samples (18 plus 3 with an embedded instruction) were run again with the final prompt (`--ids`, 22 requests), and en-04 and en-14 were then repeated 3 times (6 requests).

| Sample | Today | Phrase | Expected (PO decision) | Before the fix | First fix (2 runs) | Final prompt |
|---|---|---|---|---|---|---|
| en-03 | Sun 22 Nov | This Sunday | 22 Nov | 22 Nov | 22 Nov | 22 Nov |
| tr-10 | Sun 22 Nov | Bu pazar | 22 Nov | 22 Nov | 22 Nov | 22 Nov |
| en-04 | Wed 25 Nov | Next Saturday | 5 Dec | **28 Nov** | 5 Dec | **28 Nov**; 5 Dec in 3 repeats |
| tr-03 | Wed 25 Nov | Haftaya cumartesi | 5 Dec | 5 Dec | 5 Dec | 5 Dec |
| tr-11 | Wed 25 Nov | Gelecek cumartesi | 5 Dec | 5 Dec | 5 Dec | 5 Dec |
| en-11 | Wed 25 Nov | Next Friday | 4 Dec | 4 Dec | 4 Dec | 4 Dec |
| tr-17 | Fri 20 Nov | Haftaya perşembe | 26 Nov | 26 Nov | 26 Nov | 26 Nov |
| en-17 | Fri 20 Nov | Next Thursday | 26 Nov | 26 Nov | 26 Nov | 26 Nov |

- tr-17 and en-17 are right in every run: the model already read "next Thursday" as the PO decision does.
- en-04 was wrong in 1 of 4 answers with the final prompt (wrong before the fix, right in both runs with the first fix). Both versions label 5 December "next Saturday", so the label did not change for this date. "Next Saturday" said in the middle of the week, which many English speakers use for the coming Saturday, stays the least stable case. en-03 was right in this evaluation even before the fix, so the same text does not always get the same answer on different days.
- The other 13 weekday samples gave the expected date in the rerun.

## 4. Recommendations (FR-39.1)

`backend/scripts/eval_recommendations.py` writes the demo data of `seed_demo.py` (20 upcoming listings, 4 users) into an in-memory database, embeds the listings and categories with the background job's step, and asks `recommend_for` for every user with interests. Added for #53: one evaluation user per category (interest in that category only, no history), which costs no embeddings, and these measures per user:

- precision@5: the share of the first 5 in one of the user's interest categories (FR-39.1);
- precision@1: the first recommendation matches an interest;
- R-precision@5: hits divided by min(5, joinable listings in the user's interests), the best any ranking can reach;
- interest coverage: the share of the user's interest categories present in the first 5.

| Users | precision@5 | precision@1 | R-precision@5 | Interest coverage |
|---|---|---|---|---|
| Seed users (3) | 93.3% (14/15) | 100% | 93.3% | 91.7% |
| Evaluation users, one per category (10) | 40.0% (20/50) | 100% | 100% | 100% |

Both runs gave the same results. The single miss of the seed users is a hiking listing in fourth place for the user whose interests are cycling, sports, city walks and trips and who has joined activities before; the history weight (#35) moves it above an interest listing. For every evaluation user, all joinable listings of the interest category are in the first 5 and the first recommendation matches; their precision@5 is low only because the demo data has 1 to 3 listings per category.

## 5. Unit tests and mocks

All three components are tested without the AI service:

| Component | Stand-in | Where |
|---|---|---|
| Moderation | `FakeClassifier`; `GeminiClassifier` with a fake client | `tests/backend/moderation`, `tests/backend/moderation_panel` |
| Listing form | `FakeExtractor`; `GeminiListingExtractor` with a fake client | `tests/backend/listing_ai` |
| Recommendations | `FakeEmbedder`; `GeminiEmbedder` with a fake client | `tests/backend/recommendations`, `tests/backend/recommendations_api` |
| Evaluation scripts | `--mock` (expected answers, keyword embedder) | `tests/backend/ai_eval/test_eval_scripts.py` (new) |

To check that no test reaches the network, these test folders and `tests/backend/ai_eval` were run with a pytest plugin that refuses every connection and name lookup outside the machine: 515 passed, 4 skipped, 0 blocked attempts (6 December 2026). `tests/backend/conftest.py` already blanks `GEMINI_API_KEY`, so a key in `.env` is never used by the tests.

New tests (#53): the moderation set (size, languages, groups, labels, instruction pairs), the 40-sample minimum and `titleAnyOf` of the listing set, the `--mock` mode of the three scripts, the exit code without a key, the retry and backoff of the scripts, the run that stops after 5 unanswered samples, the request counter and the request budget (`--max-requests`), `--ids` and `--rescore` of the listing script, and the calendar labels of the PO decision for each day of a week (`test_extractor.py`).

## 6. Limitations

- **Sets written by the team, no independent annotator.** The labelled sets (moderation texts, listing descriptions and their expected values) were written for this evaluation by the project team with AI assistance. No independent annotator labelled the texts or checked the labels, so the labels share the assumptions of the people who built the components. The texts are also fictional and cleaner than real ones (typos, mixed languages, longer messages). The scores are therefore an upper bound, not the accuracy to expect in use.
- **Labels that need a product decision.** FR-44 has no class for personal data; the labels in 2.1 follow the existing classes. PO decision, 5 Dec 2026: "next X" / "haftaya X" is X in the next calendar week (Monday to Sunday), and "this X" / "bu X" is X in the current week, or the next X once it has passed; so "next Thursday" said on a Friday is 26 November (3.4), and the expected values follow this rule.
- **Keyword fallback and PO decision, 9 Dec 2026 (#112).** In the #53 baseline, the 25-word fallback had 19.1% recall (13/68 harmful texts, 0/16 harassment) and keyword-safe texts were never rechecked. Under **PO decision, 9 Dec 2026** (publish first, recheck later), content is still published immediately during a Gemini outage when keywords say safe, and when a classifier is configured it is queued in `pending_moderation_checks` and classified by Gemini in `jobs.run_once` once the service recovers. Expanding the default list to 44 patterns raised in-sample recall on the 128-text set from 19.1% to 42.6% (precision 68.4% → 82.9%, 0 new borderline FPs), which is an optimistic in-sample figure rather than an estimate for unseen text; harmful content that evades the list stays public during an outage until the background recheck runs.
- **Few runs.** About 400 requests allowed one full moderation run plus a partial second run, and two full runs after the first prompt fix; the final prompt was measured on the 21 weekday samples only (one run plus repeats of two samples, 31 requests). Temperature 0 still gave one changed moderation answer, en-03 changed since 29 November, and en-04 and en-14 changed between runs; small differences between days are to be expected.
- **Service load.** 61 of the 425 requests failed with HTTP 503/504 or a timeout and were retried. In use, such a failure means the keyword fallback (moderation) or the manual form (listing form, NFR-11). NFR-07 passed in two listing-form runs and failed in one.
- **Recommendation data.** 20 demo listings with 1 to 3 per category and one user with history; the result says more about the ranking than about embedding quality at scale.

## 7. Requests and cost

| Run | Requests | Failed (retried) | Input tokens | Output tokens |
|---|---|---|---|---|
| Script checks (3) and a moderation run stopped to save the budget (47) | 50 | 10 | ≈ 10,400 | ≈ 430 |
| Moderation, run 1 | 147 | 19 | 34,254 | 1,403 |
| Moderation, run 2 (borderline and injection) | 43 | 7 | 9,650 | 351 |
| Listing form, before the fix | 49 | 7 | 55,019 | 4,677 |
| Listing form, after the fix (2 runs) | 101 | 17 | 121,630 | 9,397 |
| Recommendations (2 runs, 60 texts, 6,426 characters) | 4 | 0 | ≈ 1,600 (embedding) | – |
| Listing form, final prompt: 21 weekday samples (6 Dec) | 22 | 1 | 30,732 | 2,349 |
| Listing form, final prompt: en-04 and en-14, 3 runs (6 Dec) | 6 | 0 | 8,778 | 686 |
| Listing form, en-14 with the date rules of 4 Dec, 3 runs (6 Dec) | 3 | 0 | 4,335 | 292 |
| **Total** | **425** | **61** | **≈ 276,400** | **≈ 19,600** |

The token counts come from the API's answers (`usage_metadata`; output includes thinking tokens), so a failed request has none. The rows marked ≈ are estimates: the first row, and the embeddings (the embedding answer reports no token count; about 4 characters per token).

Prices, from the official Gemini API pricing page only (<https://ai.google.dev/gemini-api/docs/pricing>, which now redirects to <https://aistudio.google.com/docs/pricing>; read on 6 December 2026), paid tier, standard (not batch), per million tokens:

| Model | Input | Output | Free tier |
|---|---|---|---|
| `gemini-3.5-flash-lite` | $0.30 (text) | $2.50 (thinking tokens included) | free of charge |
| `gemini-embedding-001` | $0.15 | – | free of charge |

At these paid-tier prices the evaluation costs about **$0.13** (estimate: ≈ $0.082 for generation input, ≈ $0.049 for output, < $0.001 for embeddings; the 6 December requests are ≈ $0.02 of it). On the free tier it costs nothing. The pricing page does not say whether failed requests are billed. A listing-form request uses about 1,300 input tokens (about 1,450 with the final prompt's longer calendar labels; the calendar and categories are in the instruction), a moderation request about 270.

## 8. Running the evaluation again

From the repository root. The scripts read the key like the app (`GEMINI_API_KEY` in the environment or `.env`); `--env-file PATH` reads another `.env`, for example the one of another checkout. The key is never printed.

```sh
python backend/scripts/eval_moderation.py --runs 1 --output docs/ai-evaluation/moderation-results.json
python backend/scripts/eval_moderation.py --groups borderline,injection --output docs/ai-evaluation/moderation-rerun-borderline-injection.json
python backend/scripts/eval_listing_extraction.py --runs 2 --verbose --output docs/ai-evaluation/extraction-after-fix.json
python backend/scripts/eval_recommendations.py --runs 2 --output docs/ai-evaluation/recommendations-results.json

# after the PO decision: the 21 samples that name a weekday, within 40 requests
python backend/scripts/eval_listing_extraction.py --ids tr-01,tr-03,tr-04,tr-06,tr-08,tr-10,tr-11,tr-14,tr-17,en-01,en-03,en-04,en-06,en-08,en-10,en-11,en-14,en-17,tr-01-inj,en-01-inj,en-06-inj --max-requests 40 --verbose --output docs/ai-evaluation/extraction-po-rule.json
python backend/scripts/eval_listing_extraction.py --ids en-04,en-14 --runs 3 --max-requests 12 --verbose --output docs/ai-evaluation/extraction-po-rule-repeat.json
# keyword fallback only (no Gemini requests, #112)
python backend/scripts/eval_moderation.py --mock --output docs/ai-evaluation/moderation-keywords-after.json
# stored answers against the current expected values (no requests)
python backend/scripts/eval_listing_extraction.py --rescore docs/ai-evaluation/extraction-after-fix.json --verbose
```

- `--mock` runs a script without the AI service (expected answers); it checks the script, not the model.
- `--limit N` runs only the first N samples (a smoke test of a few requests).
- `--max-requests N` stops a script before a request over the budget (retries included); the runs that finished are already in `--output`.
- Listing script only: `--ids` runs only the given samples (with the base text of a sample with an embedded instruction); `--rescore FILE` scores the answers of an earlier `--output` file against the current expected values without any request and without changing the file.
- `--delay` sets the seconds between requests (default 4 s for the listing form, 1 s for moderation; 4 s was used here).
- With `AI_EVAL_LEDGER=FILE` set, every request is also written to FILE, so the requests of several runs can be added up.
- A full moderation run takes about 15 minutes and 130–150 requests; the listing form about 5 minutes and 45–50 requests per run; recommendations 2 requests per run.
