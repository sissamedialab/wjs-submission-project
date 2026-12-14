# Submission uniqueness check (NS, arXiv version, normalised title/abstract) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Block resubmission of Not Suitable papers in the same journal, match arXiv ids regardless of version, and
match title/abstract regardless of markup, entities, whitespace and case (wjs/specs#2973).

**Architecture:** The matching lives in wjs-submission `unique_check.get_articles_matching_signature` (DB pre-filter
on a title skeleton computed by Postgres on both sides, then exact comparison of normalised title+abstract in Python;
arXiv ids matched by base id). The status rules live in wjs-profile `wjs_review/unique_check.py`. Revision step 5
stops running the check; the synctex arXiv sync uses the cross-journal rules.

**Tech Stack:** Django ORM on PostgreSQL (`regexp_replace`, `lower`), Python `re`/`html`, pytest.

**Spec:** `wjs-submission-project/artifacts/specs/2026-11-19-unique-check-not-suitable-design.md`

## Global Constraints

- Branch in both repos: `bugfix/issue-2973-unique-check-not-suitable` (already created from `origin/wjs-develop`).
- `get_articles_matching_signature(response_content: dict, journal: Journal = None) -> QuerySet` keeps name,
  signature and queryset return type (wjs-profile imports it; callers chain `.exclude()`/`.filter()`).
- No migration, no DB extension, no stored normalised column.
- wjs-submission must not import anything from wjs-profile, in code or tests (`.claude/rules/dependencies.md`).
- Do not use `Article.arxiv_id` (`partition("v")`) for matching.
- Function names with `and_section` in `wjs_review/unique_check.py` stay (referenced in `SUBMISSION_UNIQUENESS_CHECK`).
- The default check `check_article_uniqueness_by_submission_status` (wjs-submission) is not changed.
- Error message `ArticleAlreadySubmittedError` unchanged.
- Lint: wjs-submission = ruff (`pre-commit run --all-files`); wjs-profile = black/isort/flake8/pydocstyle (same
  command). Line length 119, double quotes, imperative docstrings.
- Commit strategy and push are decided at flow step 4 — the "Commit" steps below only apply if per-change commits
  were chosen; otherwise leave changes in the working tree.

### Test commands (local, from `janeway/src`)

- wjs-submission: `/Users/sfedoruk/.pyenv/versions/janeway/bin/python -m pytest -p no:freezegun ../../wjs-submission-project/tests/<file>::<test> -v`
  (if `MIGRATION_MODULES.setdefault` fails, use the scratch settings workaround from the
  `wjs-submission-local-pytest` memory note; add `--create-db` once if the test DB is stale).
- wjs-profile: `PYTHONPATH=<scratch dir with local_profile_tests.py> /Users/sfedoruk/.pyenv/versions/janeway/bin/python -m pytest -p no:freezegun --ds=local_profile_tests ../../wjs-profile-project/wjs/plugins/wjs_review/tests/<file>::<test> -v`
  (settings module content in the `wjs-profile-local-pytest` memory note).
- wjs-profile tests run against the **editable wjs-submission checkout** installed in the `janeway` pyenv env, so
  they see Tasks 1–3 as soon as those are in the working tree. Verify once with
  `/Users/sfedoruk/.pyenv/versions/janeway/bin/pip show wjs-submission` (`Editable project location` must point at
  `/Users/sfedoruk/Projects/sissa/wjs-submission-project`).

## Review Focus

- A literal non-breaking space (U+00A0, what a browser paste often produces) in the incoming title where the stored
  title has a normal space must still match — test in Task 2.
- `response_content["arxiv_id"]` `None` or `""` (step-5 non-arXiv flow) must not match every article with an arXiv
  identifier (an empty base would make the regex `^(v\d+)?$`) — test in Task 1.
- arXiv base ids that are prefixes of each other (`2504.1056` vs `2504.10562`) and ids containing regex
  metacharacters (`.`, `/` in old-style `hep-th/0101001`) — test in Task 1.
- A stored article with `abstract=None` or empty must neither crash the comparison nor match — test in Task 2.
- A title typed with `&`/`<` (bleach stores `&amp;`/`&lt;`) compared with a raw one — test in Task 2.

---

### Task 1: Version-free arXiv id matching (wjs-submission)

**Files:**
- Modify: `wjs-submission-project/wjs/plugins/wjs_submission/unique_check.py` (`get_articles_matching_signature`)
- Create: `wjs-submission-project/tests/test_unique_check.py`

**Interfaces:**
- Produces: `strip_arxiv_version(arxiv_id: str) -> str` in `unique_check.py` — removes a trailing `v<digits>`
  (`re.sub(r"v\d+$", "", arxiv_id)`); used by Task 2's rewrite of the same function.

- [ ] **Step 1: Write the failing tests** in `tests/test_unique_check.py` (articles from the `article` fixture /
  `_article(...)`; identifiers created with `Identifier.objects.create(id_type="arxiv", identifier=..., article=...)`;
  call `get_articles_matching_signature({"arxiv_id": X, "title": "unrelated", "abstract": "unrelated"}, journal)`):
  - `test_strip_arxiv_version`: `"2504.10562v12"` → `"2504.10562"`; `"2504.10562"` unchanged;
    `"hep-th/0101001v1"` → `"hep-th/0101001"`.
  - `test_arxiv_match_ignores_version` (parametrize stored/incoming): (`2504.10562v1`, `2504.10562v2`),
    (`2504.10562v2`, `2504.10562v1`), (`2504.10562v1`, `2504.10562`), (`2504.10562`, `2504.10562v3`) → stored article
    in result.
  - `test_arxiv_match_no_prefix_collision`: stored `2504.10562v1`, incoming `2504.1056v1` → empty; stored
    `2504.1056v1`, incoming `2504.10562v1` → empty.
  - `test_arxiv_match_escapes_old_style_id`: stored `hep-th/0101001v1`, incoming `hep-th/0101001v2` → match;
    incoming `hep-thX0101001v2` → empty.
  - `test_arxiv_match_empty_id` (parametrize `None`, `""`): an article with an arXiv identifier is **not** in the
    result.
  - `test_get_or_create_recovers_v1_draft_for_v2` (in `tests/test_logic.py`, next to
    `test_double_arxiv_id_submission`): create the owner's draft with `HandleArticleCreation` from
    `arxiv_metadata("2504.10562v1")` and set `current_step=1`; call
    `ArXivToArticle(arxiv_id="2504.10562v2", journal=journal, user=user)._get_or_create_article(metadata)` where
    `metadata` is the fixture result with `arxiv_id="2504.10562v2"` and unrelated title/abstract → raises
    `ArXivIDContinueSubmissionError` (the v1 draft is found through the version-free id alone).

- [ ] **Step 2: Run** `pytest ../../wjs-submission-project/tests/test_unique_check.py -v` — expected: FAIL
  (`ImportError: strip_arxiv_version` / version cases not matched).

- [ ] **Step 3: Implement** `strip_arxiv_version` and, in `get_articles_matching_signature`, build the identifier
  subquery only when `response_content["arxiv_id"]` is truthy: `Identifier.objects.filter(id_type="arxiv",
  article__isnull=False, identifier__regex=rf"^{re.escape(base)}(v\d+)?$")`; otherwise use an empty set of pks.

- [ ] **Step 4: Run** the same command — expected: PASS. Also run
  `pytest ../../wjs-submission-project/tests/test_logic.py -v` — expected: same results as before the change
  (`test_double_arxiv_id_submission` still passes).

- [ ] **Step 5: Commit** (only with per-change commits) `fix(unique-check): match arXiv ids regardless of version`.

### Task 2: Normalised title/abstract matching (wjs-submission)

**Files:**
- Modify: `wjs-submission-project/wjs/plugins/wjs_submission/unique_check.py`
- Test: `wjs-submission-project/tests/test_unique_check.py`

**Interfaces:**
- Consumes: `strip_arxiv_version` (Task 1).
- Produces:
  - `normalise_text(value: str | None) -> str` — strip tags (`<[^>]*>` → `" "`), `html.unescape`, collapse `\s+` to
    one space (Python `\s` includes U+00A0), `strip()`, `casefold()`; `None` → `""`.
  - module constant `TITLE_SKELETON_PATTERN` and a private helper building the DB expression
    `regexp_replace(lower(<expr>), TITLE_SKELETON_PATTERN, '', 'g')`, applied to `F("title")` and to
    `Value(incoming_title)`. Pattern = tags `<[^>]*>` | entities `&#?[a-z0-9]+;` | one char of
    `[\s !-/:-@\[-`{-~]` (whitespace incl. NBSP and ASCII punctuation). Both sides go through the DB.
  - `get_articles_matching_signature` returns `Article.objects.filter(Q(pk__in=<title/abstract pks>) |
    Q(pk__in=<arXiv pks>))`, then `.filter(journal=journal)` when given.

- [ ] **Step 1: Write the failing tests** in `tests/test_unique_check.py` (stored article: `title`/`abstract` set
  and saved; call with `arxiv_id=None`):
  - `test_normalise_text`: `"<p class=\"MsoNormal\" style=\"x\"><span>Climate&nbsp;change</span>  is\nreal</p>"` →
    `"climate change is real"`; `None` → `""`; `"A &amp; B"` and `"a & b"` normalise equal.
  - `test_title_abstract_match_ignores_markup`: stored abstract
    `<p class="MsoNormal" style="margin: 0cm 0cm 8pt; font-family: Calibri, sans-serif;"><span style="font-size: 12pt;">Climate change communication encompasses multiple dimensions.</span></p>`,
    incoming `<p><span style="color: #212529; font-family: Arial, sans-serif; font-size: 16px;">Climate change communication encompasses multiple dimensions.</span></p>`
    (reduced from the local reproduction, articles 4420/4478), same title → match.
  - `test_title_abstract_match_ignores_case_whitespace_entities` (parametrize incoming title/abstract): upper-cased;
    double spaces and `\n`; `&` vs stored `&amp;`; incoming title with `" "` where stored has `" "`;
    non-ASCII title `"Évolution da Ciência"` identical on both sides → all match.
  - `test_title_abstract_different_abstract_no_match`: same title, abstract differing by one word → empty.
  - `test_title_abstract_stored_abstract_none`: stored `abstract=None`, incoming non-empty → empty, no exception.
  - `test_title_abstract_journal_filter`: same title/abstract in another journal (`jquant_journal` fixture) → not
    in result with `journal=journal`, in result with `journal=None`.

- [ ] **Step 2: Run** `pytest ../../wjs-submission-project/tests/test_unique_check.py -v` — expected: the new tests
  FAIL (markup/whitespace/NBSP cases not matched, `normalise_text` missing).

- [ ] **Step 3: Implement** `normalise_text`, the skeleton expression, and the two-step title/abstract branch
  (pre-filter with `.annotate(skeleton=...)`/`.filter(skeleton=<same expression on Value>)` restricted by journal
  when given, `.values_list("pk", "title", "abstract")`, then keep pks whose `normalise_text` of title and abstract
  equal the incoming ones). Update the function docstring (both matching rules, version-free arXiv, normalisation).

- [ ] **Step 4: Run** `pytest ../../wjs-submission-project/tests/test_unique_check.py ../../wjs-submission-project/tests/test_logic.py -v`
  — expected: PASS.

- [ ] **Step 5: Commit** (only with per-change commits) `fix(unique-check): compare normalised title and abstract`.

### Task 3: Step 5 — keep the check on submission, skip it on revision (wjs-submission)

**Files:**
- Modify: `wjs-submission-project/wjs/plugins/wjs_submission/step5/forms.py` (`RevisionStep5Form`)
- Test: `wjs-submission-project/tests/test_unique_check.py`

**Interfaces:**
- Consumes: matching from Tasks 1–2 through `check_article_unique` (default check in this repo's test settings).
- Produces: `RevisionStep5Form` never raises `ArticleAlreadySubmittedError`; `SubmissionStep5Form` unchanged.

- [ ] **Step 1: Write the failing tests** (form data as in wjs-profile's `test_unique_submission_form_*`: `title`,
  `abstract`, `language`, `section`, `license`; the other article is a **submitted** one: `_article(...,
  submitted=True)` with `stage=STAGE_UNASSIGNED`, `current_step=5`):
  - `test_step5_blocks_markup_only_duplicate`: other article holds the Word-style abstract of Task 2, the form gets
    the TinyMCE-style one → `SubmissionStep5Form(...).is_valid()` is `False` and the non-field error is the
    `ArticleAlreadySubmittedError` message.
  - `test_revision_step5_skips_uniqueness`: same data on `RevisionStep5Form` for an article under revision → valid.

- [ ] **Step 2: Run** — expected: `test_step5_blocks_markup_only_duplicate` PASSES (Task 2 is in place; it is the
  step-5 regression guard; it would fail on `origin/wjs-develop`, where `iexact` misses the markup difference); `test_revision_step5_skips_uniqueness`
  FAILS (revision currently blocked).

- [ ] **Step 3: Implement** in `RevisionStep5Form`: override `_validate_metadata` to return `True`, with a docstring
  saying the article passed the check at first submission.

- [ ] **Step 4: Run** `pytest ../../wjs-submission-project/tests -k "unique or step5" -v` — expected: PASS.

- [ ] **Step 5: Commit** (only with per-change commits) `fix(step5): skip the uniqueness check on revisions`.

### Task 4: Same-journal rules — Not Suitable blocks (wjs-profile)

**Files:**
- Modify: `wjs-profile-project/wjs/plugins/wjs_review/unique_check.py`
- Test: `wjs-profile-project/wjs/plugins/wjs_review/tests/test_article_uniqueness.py`

**Interfaces:**
- Consumes: `get_articles_matching_signature` (Tasks 1–2, via the editable wjs-submission install).
- Produces: `check_article_uniqueness_by_submission_status_and_section` excludes only `stage=STAGE_UNSUBMITTED`,
  `articleworkflow__state=WITHDRAWN`, `current_step=0` and `pk=article_id`. Other two functions unchanged in code.

- [ ] **Step 1: Write the failing tests** (candidate = `submitted_article` with the same title/abstract as
  `article`; set its state with `ArticleWorkflow.objects.filter(article=...).update(state=...)` and its stage/section
  as needed; check through `check_article_unique(response_content, article.journal, article.pk)`, i.e. the configured
  `_combined` check):
  - `test_same_journal_not_suitable_blocks` (parametrize same section / different section; stage
    `STAGE_REJECTED`, state `NOT_SUITABLE`) → `False`.
  - `test_same_journal_rejected_blocks` (state `REJECTED`, stage `STAGE_REJECTED`) → `False`.
  - `test_same_journal_not_blocking` (parametrize: state `WITHDRAWN`; stage `STAGE_UNSUBMITTED`; `current_step=0`)
    → `True`.
  - `test_other_journal_not_blocking` (candidate moved to another journal; parametrize NS, rejected) → `True`;
    `test_other_journal_submitted_blocks` (state `EDITOR_SELECTED`, other journal) → `False`.
  - `test_same_journal_not_suitable_blocks_markup_only` — NS candidate with the Word-style abstract, incoming
    TinyMCE-style one (same strings as wjs-submission Task 2) → `False`.
  - Update the existing `test_unique_submission_form_with_submitted`: with `revision=True` the form is now
    **valid** (Task 3); keep `revision=False` invalid. Adjust its docstring.

- [ ] **Step 2: Run** `pytest .../wjs_review/tests/test_article_uniqueness.py -v` — expected: the NS tests FAIL
  (`True` returned), the others pass or fail only where they depend on Tasks 1–3.

- [ ] **Step 3: Implement** the exclusion above; remove the `WjsSection` query and import if unused; rewrite the
  docstrings of the three functions to the actual rules (same journal: unsubmitted, withdrawn, `current_step=0`,
  self do not block; other journals: unsubmitted, rejected, NS, withdrawn, self do not block).

- [ ] **Step 4: Run** the same file — expected: PASS.

- [ ] **Step 5: Commit** (only with per-change commits) `fix(unique-check): block resubmission of Not Suitable papers`.

### Task 5: Synctex arXiv sync — only in-progress or published papers block (wjs-profile)

**Files:**
- Modify: `wjs-profile-project/wjs/plugins/wjs_review/synctex/forms.py` (`SyncArxivForm.clean_arxiv`, ≈ line 328)
- Test: `wjs-profile-project/wjs/plugins/wjs_review/tests/test_logic.py` (next to `test_sync_texdb_license`)

**Interfaces:**
- Consumes: `check_article_uniqueness_by_submission_status_and_section_in_all_journals(response_content, journal,
  article_id)` from `wjs_review/unique_check.py`.
- Produces: `clean_arxiv` calls that function instead of `check_article_unique`; the `check_article_unique` import
  goes if unused. Error message unchanged.

- [ ] **Step 1: Write the failing tests** (`texdata = MetadataFromTeX(workflow=article.articleworkflow)`,
  `texdata.data = {"arxiv_num": "2504.10562v2"}`; `article` has exactly one identifier `2504.10562v1`; `other`
  = `submitted_article` with identifier `2504.10562v1`; `SyncArxivForm(texdata, data={"action": "sync_arxiv"})`):
  - `test_sync_arxiv_not_blocked_by_ns_or_rejected` (parametrize `other` state `NOT_SUITABLE` / `REJECTED`, stage
    `STAGE_REJECTED`) → `form.is_valid()`.
  - `test_sync_arxiv_blocked_by_in_progress_other_version` (`other` state `EDITOR_SELECTED`, identifier
    `2504.10562v1`, TeX `v2`) → not valid, error on `arxiv` contains `already exists`.

- [ ] **Step 2: Run** — expected: the NS/rejected cases FAIL (blocked by the `_combined` check after Task 4).

- [ ] **Step 3: Implement** the call swap.

- [ ] **Step 4: Run** `pytest .../wjs_review/tests/test_logic.py -k "sync_arxiv or sync_texdb" .../test_article_uniqueness.py -v`
  — expected: PASS.

- [ ] **Step 5: Commit** (only with per-change commits) `fix(synctex): ignore NS and rejected papers in the arXiv sync check`.

### Task 6: Verification and outward-facing drafts

**Files:** none in the repos (scratchpad only).

- [ ] **Step 1:** Re-run the browser reproduction with a fresh step-5 draft of the local test author
  (`t2973.author@example.org`, script `/private/tmp/claude-501/-Users-sfedoruk-Projects-sissa/156db1a1-ac97-45b6-95ff-8441aae90654/scratchpad/pw/paste.js`,
  creating a new draft at `current_step=4` as before; the local server must run the working tree). Expected: the form
  stays on step 5 and shows "this preprint has already been submitted to the Journal…".
- [ ] **Step 2:** Time `get_articles_matching_signature` on the local DB (JCOM title/abstract of article 4420,
  with `journal=JCOM` and with `journal=None`, 5 runs each). Expected: well below the ≈0.3 s Python-only figure;
  report the numbers.
- [ ] **Step 3:** Draft the issue comment for wjs/specs#2973 (root-cause-2 findings from the spec, `65f6fd1`
  history, old-style arXiv id note, local reproduction labelled as local, results of Steps 1–2) and the wiki
  update text for Submissions2025/Requirements (three bullets of the DoD). Show both to the user; post nothing
  without approval.

### After wjs-submission is released (not part of this branch's work)

- In wjs-profile `setup.cfg`, raise `wjs-submission >= 2.1.9` to the released version that contains Tasks 1–3,
  before merging the wjs-profile MR (spec, "Merge and release order").
