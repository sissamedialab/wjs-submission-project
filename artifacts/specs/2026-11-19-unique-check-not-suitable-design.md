# Submission uniqueness check: block Not Suitable papers, version-free arXiv ids, normalised title/abstract — design

- **Date:** 2026-11-19
- **Issue:** wjs/specs#2973 ("Block new submission of Not Suitable manuscripts")
- **Projects:** wjs-submission-project (`wjs/plugins/wjs_submission`), wjs-profile-project (`wjs/plugins/wjs_review`) —
  one branch and one MR per project
- **Language:** English
- **Related:** wjs/specs#1809 (original uniqueness check), wjs/specs#2940 (unique_check coherence between the two
  projects)

## Intent

An author must not be able to submit again, to the same journal, a manuscript the journal has already rejected,
declared Not Suitable (NS), or still has in progress. Today the check misses three cases:

1. **NS papers are never blocked.** The same-journal check excludes `NOT_SUITABLE` from the blocking candidates.
2. **arXiv ids are compared with their version.** `2401.12345v1` and `2401.12345v2` are treated as different
   preprints.
3. **Title and abstract are compared too literally** (`__iexact` on stored HTML), so any difference in markup defeats
   the match. This is how a rejected JCOM paper was resubmitted without warning in Maite's tests (issue comment of
   2026-10-14).

The rule itself does not change: a duplicate is a paper with the same arXiv id (ignoring version) and/or the same
title and abstract. arXiv ids are the main signal where they exist; title and abstract are the only signal for
journals and submissions without one (JCOM, or an arXiv journal submission made without an id).

## Findings (verified 2026-11-12 … 2026-11-19, local DB and code)

- **Root cause 1** is in `wjs_review/unique_check.py::check_article_uniqueness_by_submission_status_and_section`:
  `NOT_SUITABLE` is OR-ed into the exclusion regardless of section; `sections` is every section of the journal, so the
  "same/different section" clauses never take effect; and the new submission's section is not known at either call
  site. NS and rejected papers both end in `Article.decline_article()` (`STAGE_REJECTED`, `wjs_review/logic.py`
  around lines 2884–2918) and differ only in `articleworkflow.state`.
- **Root cause 2 reproduced locally.** JCOM rejected article 4420 was rendered on a page, copied with the clipboard
  and pasted into the step-5 form of a new draft (4478) by a test author, through a real Chromium. The form accepted
  it and moved to step 6. Title: byte-identical. Abstract: same text, different HTML — stored
  `<p class="MsoNormal" style="margin: 0cm 0cm 8pt; … font-family: Calibri…">` (Word paste), posted
  `<p><span style="color: #212529; font-family: Arial…; font-size: 16px; …">` (browser computed styles pasted into
  TinyMCE). After the normalisation below, both title and abstract match.
- **The step-5 title/abstract check is recent, not broken.** It was added on 2026-07-28 (wjs-submission commit
  `65f6fd1`, "Uniqueness check functions names and \"position\""), after #1809 was closed (May 2026). Before that the
  check only ran at the arXiv step, so non-arXiv JCOM submissions were never checked; the #1809 tests most likely went
  through the arXiv flow.
- **Stored data (local DB, 4437 articles: JCOM 3998, JCOMAL 395, JQuant 39, JCAP 5):**
  - titles: 27 contain HTML entities, all `&amp;`; 1 contains tags (`<span>`); 886 contain non-ASCII characters,
    stored as plain Unicode (no `&eacute;`-style entities);
  - abstracts commonly carry Word/browser inline-style markup;
  - all 44 arXiv identifiers are new-style with a version (`NNNN.NNNNNvN`); no old-style `archive/NNNNNNN` ids.
- **Cost of normalising in Python only:** fetching all ≈4100 non-unsubmitted articles and normalising them takes
  ≈0.3 s locally per step-5 save, growing linearly (production JCAP is orders of magnitude larger than locally). Hence
  the DB pre-filter below.
- **Historical duplicates (local DB):** with the normalised rule there are 94 same-journal groups of non-unsubmitted
  articles sharing title and abstract (56 under the current `iexact` rule) — mostly a withdrawn paper resubmitted.
  Two articles still in progress would be blocked by an older NS paper if the check ran on them again: 3797
  (`ToBeRevised`, matches NS 1613) and 4134 (`EditorSelected`, matches NS 4056). Both are NS resubmissions the old
  rule let through. This is why the check must not re-run against NS/rejected papers for articles already submitted
  (see "Articles already submitted").
- **Existing tests:** `wjs_review/tests/test_article_uniqueness.py` (wjs-profile) and five uniqueness tests in
  `tests/test_logic.py` (wjs-submission) cover submitted/self/form cases only. No test covers NS, rejected,
  withdrawn, section, cross-journal, arXiv version or markup cases.

## Goals

1. Same journal: a paper whose workflow is `NOT_SUITABLE` blocks a new submission with the same arXiv id and/or the
   same title and abstract, whatever article type either has.
2. arXiv ids match regardless of version, on both sides.
3. Title and abstract match when their text is the same, regardless of letter case, HTML markup, HTML entities and
   whitespace.
4. Unit tests for every case listed in the issue's "Tests" section.
5. Issue comment with the root-cause-2 findings and the wiki update required by the Definition of Done.

## Non-goals

- Fuzzy/similarity matching (`pg_trgm`, full-text search). Discussed and rejected: it would change the rule from
  "same paper" to "similar paper" and cause false blocks (e.g. "Part I"/"Part II").
- Blocking an NS paper of journal A submitted to journal B (cross-journal rule of #1809 part 2 unchanged).
- The STM duplicate-submission tool (#1809 NB2).
- Fixing `fetch_arxiv_metadata`, which drops the archive of old-style ids (`hep-th/0101001v1` → `0101001v1`).
  Mention it in the issue comment only.
- No migration, no new DB extension, no stored normalised column.
- No change to the error message. The only change to where the check runs is the revision step 5 (see "Articles
  already submitted").
- No change to the default check `check_article_uniqueness_by_submission_status` in wjs-submission (it keeps
  excluding rejected papers); every deployment configures the wjs_review `_combined` check.

## Anti-goals

- An author continuing or revising their own submission must never be blocked by that submission.
- Withdrawn and unsubmitted papers must never block, in any journal.
- The match must not depend on the database locale (see "Title/abstract matching").
- `get_articles_matching_signature` keeps its name, signature and queryset return type (#2940: wjs-profile imports it;
  callers chain `.exclude(...)` / `.filter(...)` on the result).

## Part 1 — wjs-profile-project (`wjs/plugins/wjs_review/unique_check.py`)

`check_article_uniqueness_by_submission_status_and_section` (same-journal check): candidates from
`get_articles_matching_signature(response_content, journal)`, excluding:

- `stage=STAGE_UNSUBMITTED`;
- `articleworkflow__state=WITHDRAWN`;
- `current_step=0` (phantom article created by the arXiv step);
- `pk=article_id`.

`NOT_SUITABLE` is no longer excluded; the `WjsSection` query and both section clauses are removed (the
`WjsSection` import goes if unused). Rejected papers keep blocking (they were never excluded).

`..._in_all_journals` is unchanged. `..._combined` is unchanged in code. The docstrings of all three functions are
rewritten to state the actual rules (the "different section" wording disappears).

The function names keep "and_section" because they are referenced by dotted path in `SUBMISSION_UNIQUENESS_CHECK`
(`wjs/defaults/settings.py`) and possibly in deployed settings; renaming is out of scope.

## Part 2 — wjs-submission-project (`wjs/plugins/wjs_submission/unique_check.py`)

### arXiv id matching

- A helper strips a trailing version: `re.sub(r"v\d+$", "", arxiv_id)`.
- Stored identifiers are matched with `identifier__regex=rf"^{re.escape(base)}(v\d+)?$"`, `id_type="arxiv"`,
  `article__isnull=False`.
- When `response_content["arxiv_id"]` is empty/`None` (step-5 non-arXiv flow), the identifier branch matches nothing
  (today `identifier=None` already matches nothing; keep that behaviour explicitly).
- `Article.arxiv_id` (`partition("v")[0]`) is not used.

### Title/abstract matching — two steps

1. **DB pre-filter on a title skeleton.** The skeleton is: lower-case, then remove HTML tags (`<[^>]*>`), HTML
   entities (`&#?[a-z0-9]+;`) and everything that is whitespace or ASCII punctuation. **Both sides are computed by the
   database with the same expression**: the stored `title` column and the incoming title passed as a parameter
   (`Value(...)`). This keeps the comparison independent of the database locale (`lower()` and character classes
   depend on `LC_CTYPE`). Removing (not decoding) entities is safe here because both sides go through the same
   expression and the step is only a pre-filter.
2. **Python final comparison** on the few pre-filtered candidates: `normalise(x)` = strip tags, `html.unescape`,
   collapse whitespace, `strip()`, `casefold()`. A candidate matches when `normalise(title)` and
   `normalise(abstract)` both equal the incoming ones. A `None`/empty stored abstract never matches a non-empty one.

The function returns `Article.objects.filter(Q(pk__in=<title/abstract matches>) | Q(pk__in=<arXiv matches>))`,
further filtered by `journal` when given — the same shape callers get today.

The skeleton strips only ASCII punctuation and whitespace, so non-ASCII letters (886 local titles) stay in it and are
compared as-is on both sides.

### Callers

- `ArXivToArticle.run` (arXiv step) — no code change; raw arXiv API title/abstract (line breaks, double spaces) now
  match stored bleached values.
- `SubmissionStep5Form._validate_metadata` / `clean` — no code change; the case reproduced above.
- `ArXivToArticle._get_or_create_article` — no code change; draft recovery: a v2 now recovers the author's own v1
  unsubmitted draft (wanted).
- `RevisionStep5Form` and the synctex sync — changed, see "Articles already submitted".

## Articles already submitted (decided with the user, 2026-11-25)

The uniqueness check is meant for new submissions. Two callers run it on articles that are already submitted, and
with the fix they would start blocking legitimate in-progress resubmissions of NS papers (3797 and 4134 above):

1. **Revision step 5 (wjs-submission, `step5/forms.py`).** `RevisionStep5Form` no longer runs the uniqueness check:
   the article passed it at its first submission. `SubmissionStep5Form` keeps it.
2. **Synctex arXiv sync (wjs-profile, `wjs_review/synctex/forms.py::clean_arxiv`, around line 328).** The check stays
   — it catches a wrong arXiv id typed in the TeX — but NS, rejected, withdrawn and unsubmitted candidates (in any
   journal), `current_step=0` and the article itself do not block. Only papers still in progress or published block.
   These are exactly the rules of `check_article_uniqueness_by_submission_status_and_section_in_all_journals`, so
   calling it directly from `clean_arxiv` is the expected implementation (the builder may choose another way with the
   same behaviour). The sync now also benefits from version-free arXiv matching: an older in-progress or published
   paper with the same base arXiv id blocks the sync.

## Tests

Use the existing fixtures/conftest of each project (wjs_review's `submitted_article` → `rejected_article` chain where
it fits). Tests go through the configured `_combined` check (`check_article_unique`) unless a unit of the matching
helper is being tested.

wjs-profile-project (`wjs_review/tests/test_article_uniqueness.py`):

- same journal, NS paper, same section and different section → blocked;
- same journal, rejected → blocked; withdrawn → not blocked; unsubmitted → not blocked; `current_step=0` → not blocked;
- other journal, NS / rejected → not blocked; other journal, submitted → blocked (unchanged rule);
- the article itself (`article_id`) → not blocked;
- title/abstract differing only in markup from a same-journal NS paper → blocked (end-to-end with the new matching;
  needs the wjs-submission release, see "Merge and release order");
- synctex `clean_arxiv`: an NS or rejected paper with the same arXiv base id / title+abstract → not blocked; an
  in-progress or published paper with the same base id (other version) → `ValidationError`.

wjs-submission-project (`tests/test_logic.py` or a new `tests/test_unique_check.py`). These tests run with
wjs-submission's own test settings, where `wjs_review` is not installed and the default check (which ignores rejected
papers) is active: test the matching helper directly, and the step-5 form against a **submitted** paper, not a
rejected one.

- arXiv v1 stored, v2 incoming (and vice versa, and no version) → matched; a different id sharing a prefix
  (`2401.1234` vs `2401.12345`) → not matched;
- title/abstract differing only in markup (the Word vs TinyMCE abstracts above, reduced to a fixture), entities
  (`&amp;` vs `&`, `&nbsp;`), whitespace or case → matched; a different abstract with the same title → not matched;
- no arXiv id in `response_content` → title/abstract still matched, no identifier match;
- step-5 form with a markup-only-different abstract of a submitted paper → `ArticleAlreadySubmittedError`;
- revision step-5 form with the same title/abstract as another submitted paper → not blocked;
- `_get_or_create_article` recovers the owner's v1 draft for a v2 id.

## Merge and release order

wjs-profile imports the matching from the installed wjs-submission (`setup.cfg`: `wjs-submission >= 2.1.9`; current
wjs-submission version `2.1.10.dev1`). The wjs-submission MR merges and is released first; the wjs-profile MR then
raises the minimum to the released version that contains the fix and merges after it. wjs-profile tests that rely on
the new matching (markup, arXiv version) need that version installed locally (the editable checkout).

## Verification

- Re-run the local browser reproduction (rejected JCOM 4420 copy-pasted into a fresh step-5 draft): expected
  blocked with the "already submitted" message.
- Time `get_articles_matching_signature` with and without `journal` on the local DB (target: well below the current
  ≈0.3 s Python-only figure) and report it.
- The issue's functional test steps on a test environment are run after deploy (DoD), not part of this
  implementation.

## Outward-facing outputs (each drafted and approved before posting)

- Issue comment on wjs/specs#2973: root-cause-2 findings (above), the `65f6fd1` history, the old-style arXiv id note,
  and the local reproduction method (clearly labelled as local, not Maite's data).
- Update of the wiki page Submissions2025/Requirements: NS blocked whatever the article type (the #1809 exception is
  dropped), arXiv id matched regardless of version, title+abstract matching ignores markup, case and whitespace.

## Left to the builder

- Exact names and location of the normalisation helpers (module-level functions in `unique_check.py` are fine).
- How the skeleton expression is built in Django (`Func`/`Lower` + nested `regexp_replace`, or one raw expression),
  as long as both sides use the same one.
- Whether the title/abstract and arXiv branches are queried separately and combined by pk, or in one query.

## Calls made by Claude (not discussed with the user)

- Spec stored in wjs-submission-project, where most of the change lives; the wjs-profile MR links to it.
- Skeleton keeps non-ASCII letters and strips only ASCII punctuation/whitespace.
- Skeleton computed by the DB on both sides, to avoid locale-dependent mismatches.
- Function names with "and_section" are kept.
- wjs-submission tests use a submitted (not rejected) paper for the step-5 form; rejected/NS cases are tested in
  wjs-profile, where the configured check is installed. The default wjs-submission check is not changed.
- wjs-submission merges and releases first; wjs-profile raises its minimum wjs-submission version.
