# Refresh author affiliations at step 4 save — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Authors whose profile gains an affiliation after step 1 show it on the status page, for new submissions (step-4 save) and for existing unpublished papers (management command).

**Architecture:** `SubmissionStep4Form.save` calls Janeway's `Account.snapshot_affiliations(frozen_author)` for every account-linked `FrozenAuthor` of the article, touching nothing else on the record. A dry-run-by-default management command applies the same copy to account-linked `FrozenAuthor` rows with no affiliations on unpublished papers.

**Tech Stack:** Django / Janeway plugin (`plugins.wjs_submission`), pytest + pytest-django.

**Spec:** `artifacts/specs/2026-12-03-frozen-author-affiliations-refresh-design.md`

## Global Constraints

- Never call `snapshot_as_author` on an existing `FrozenAuthor`: it overwrites names and `display_email` and resets `order`.
- `RevisionStep4Form.save` is not modified (it does not call the parent `save`; revisions stay untouched).
- No imports from `wjs-profile-project` / `wjs-search-user` (`.claude/rules/dependencies.md`).
- Ruff, line length 119, double quotes, docstrings on public methods.
- Tests run from `janeway/src`: `pytest ../../wjs-submission-project/tests/test_frozen_author_affiliations.py` (see memory `wjs-submission-local-pytest` for local workarounds).
- `FrozenAuthor` / `ControlledAffiliation` are Janeway models: their querysets can't be extended here, so filtering on them stays in the form/command (exception to the "custom queryset" rule in `architecture-django.md`).

## Review Focus

1. `FrozenAuthor` with no linked account (`author=None`) on the article: step-4 save and the command must skip it, not crash and not wipe its affiliations. Tests in Task 1 and Task 2.
2. Author whose frozen name differs from the profile (edited earlier): step-4 save must keep the frozen name and `order`. Test in Task 1.
3. `FrozenAuthor` that already has affiliations (e.g. added by an editor) on a paper in review: the command must not touch it. Test in Task 2.
4. Published paper with an empty `FrozenAuthor`: the command must skip it. Test in Task 2.
5. Revision step 4: no refresh. No new test, since `RevisionStep4Form.save` is unchanged. The reviewer checks the diff doesn't add a call there or in a shared helper it uses.

---

### Task 1: Refresh affiliations on step-4 save

**Files:**
- Modify: `wjs/plugins/wjs_submission/step4/forms.py` (`SubmissionStep4Form.save`, ~line 154)
- Create: `tests/test_frozen_author_affiliations.py`

**Interfaces:**
- Consumes: Janeway `Account.snapshot_affiliations(frozen_author: FrozenAuthor) -> None`; conftest `_user(name)`, `article` fixture.
- Produces: nothing used by Task 2.

- [ ] **Step 1: Write the failing tests** in `tests/test_frozen_author_affiliations.py`, posting to `reverse("wjs_submission_4", kwargs={"article_id": article.pk})` as in `tests/test_views.py::test_submission_step4_form_saves_country_and_authors` (`client.force_login(article.owner)`, post `affiliation`, `correspondence_author`, `collaboration_relation="none"`, expect 302).
  - Shared setup: `owner = _user("owner")`, `owner.affiliations.delete()`. Set `article.owner = article.correspondence_author = owner`, then `owner.snapshot_as_author(article)` (mirrors step 1, so there's a FrozenAuthor with no affiliations). Then add a `ControlledAffiliation(account=owner, organization=<org>, is_primary=True)`.
  - `test_step4_save_copies_affiliation_added_after_step1`: after the POST, `owner.frozen_author(article).affiliations.count() == 1` and its `organization` equals the profile affiliation's.
  - `test_step4_save_copies_coauthor_affiliations`: co-author `co = _user("co")` with `co.affiliations.delete()` and `FrozenAuthor(article, author=co, order=2)`, then a profile affiliation added to `co`. After the POST, the co-author's frozen affiliations are non-empty.
  - `test_step4_save_keeps_frozen_names_and_order`: set the owner's frozen `first_name="Frozen"`, `last_name="Name"`, `order=5` before the POST. Afterwards they're unchanged (`refresh_from_db`).
  - `test_step4_save_skips_authors_without_account`: `FrozenAuthor(article, author=None, first_name="Ext", last_name="Ernal", order=3)` with one `ControlledAffiliation(frozen_author=ext, organization=<org>)`. After the POST it still has exactly 1 affiliation.

- [ ] **Step 2: Run them and check they fail**

Run: `pytest ../../wjs-submission-project/tests/test_frozen_author_affiliations.py -v`
Expected: the copy and co-author tests FAIL (0 affiliations); the other two may already pass.

- [ ] **Step 3: Implement.** In `SubmissionStep4Form.save`, after `submission_data.save()`, loop over `FrozenAuthor.objects.filter(article=instance, author__isnull=False).select_related("author")` and call `frozen_author.author.snapshot_affiliations(frozen_author)`. Extend the docstring with one sentence on why: affiliations added to the profile after step 1 have to reach the author records the status page reads.

- [ ] **Step 4: Run the new tests and the existing step-4 tests**

Run: `pytest ../../wjs-submission-project/tests/test_frozen_author_affiliations.py ../../wjs-submission-project/tests/test_views.py -k "step4 or affiliation" -v`
Expected: all PASS.

- [ ] **Step 5: Commit (per the commit strategy chosen at flow start)**: `fix(step4): refresh author affiliations from profiles on save`

### Task 2: Data-fix management command

**Files:**
- Create: `wjs/plugins/wjs_submission/management/commands/refresh_frozen_author_affiliations.py`
- Modify: `tests/test_frozen_author_affiliations.py`

**Interfaces:**
- Consumes: `Account.snapshot_affiliations`; `django.core.management.call_command`.
- Produces: `python manage.py refresh_frozen_author_affiliations [--apply]`.

- [ ] **Step 1: Write the failing tests.** Use `call_command("refresh_frozen_author_affiliations", stdout=out)` with `out = io.StringIO()`. Setup: an unpublished `article` whose account-linked FrozenAuthor has no affiliations and whose account has one.
  - `test_command_dry_run_by_default`: no `--apply`, so the target is still at 0 affiliations. Output contains `"1 author record(s) on 1 paper(s)"`, `f"Paper IDs: {article.pk}"` and `"Dry run"`.
  - `test_command_apply_copies_affiliations`: with `apply=True`, the target has 1 affiliation, with the profile's organization.
  - `test_command_skips_published_articles`: the `published_article` fixture with an empty account-linked FrozenAuthor stays at 0 after `apply=True`, and its pk is not in the output.
  - `test_command_skips_records_with_affiliations`: a FrozenAuthor with one hand-added affiliation, on an organization different from the profile's, still has exactly that one after `apply=True`.
  - `test_command_skips_authors_without_account_or_profile_affiliations`: a FrozenAuthor with `author=None`, and a FrozenAuthor whose account has no affiliations. Neither is counted or changed.

- [ ] **Step 2: Run them and check they fail**

Run: `pytest ../../wjs-submission-project/tests/test_frozen_author_affiliations.py -k command -v`
Expected: FAIL with `Unknown command: 'refresh_frozen_author_affiliations'`.

- [ ] **Step 3: Implement `Command(BaseCommand)`** following `import_keywords_json.py` (module docstring with usage, `help`, `add_arguments` with `# noqa: PLR6301`).
  - `--apply` (`store_true`, help "Write changes; without it the command only reports (dry run)").
  - Selection: `FrozenAuthor.objects.filter(article__date_published__isnull=True, author__isnull=False)`, annotated with `Exists` on `ControlledAffiliation` by `frozen_author=OuterRef("pk")` (must be False) and by `account=OuterRef("author")` (must be True), `select_related("author")`, ordered by `article_id`.
  - Output: `f"{count} author record(s) on {n_papers} paper(s) to fix"` and `f"Paper IDs: {', '.join(...)}"` (sorted, unique).
  - With `--apply`, inside `transaction.atomic()`: call `author.snapshot_affiliations(frozen_author)` for each record, then write `"Done."`. Without it, write `"Dry run: no changes written. Re-run with --apply to fix."`.

- [ ] **Step 4: Run the whole new test file**

Run: `pytest ../../wjs-submission-project/tests/test_frozen_author_affiliations.py -v`
Expected: all PASS.

- [ ] **Step 5: Lint and run the full suite**

Run (repo root): `pre-commit run --all-files`. Then from `janeway/src`: `pytest --create-db -n7 ../../wjs-submission-project`.
Expected: pre-commit passes; no new test failures compared with `wjs-develop`.

- [ ] **Step 6: Commit (per the commit strategy chosen at flow start)**: `fix: add command to refresh empty author affiliations on unpublished papers`

---

## Addendum (2026-12-03): corrections

Added after the final review; see the spec's *Addendum: corrections*.

### Task 3: Copy affiliations when a correction is set up

**Files:**
- Modify: `wjs/plugins/wjs_submission/correction/logic.py` (new module-level helper; `_populate_metadata` author loop, ~line 212)
- Test: `tests/test_correction.py`

**Interfaces:**
- Produces: `copy_frozen_author_affiliations(source: FrozenAuthor, target: FrozenAuthor) -> None`, which copies every `ControlledAffiliation` of `source` to `target` (all fields, `is_primary` included). Task 4 uses it.

- [ ] **Step 1: Write the failing test** `test_run_copies_author_affiliations`: on `published_article_with_frozen_authors`, add 1 `ControlledAffiliation` (organization X, `is_primary=True`, `department="Dept"`) to the author's record. After `SetupCorrectionStorage(...).run()`, the matching correction record (same `author`) has exactly 1 affiliation with organization X, `is_primary=True`, `department="Dept"`, and the original keeps its own.
- [ ] **Step 2: Run** `pytest ../../wjs-submission-project/tests/test_correction.py -k affiliations`. Expected: FAIL (0 affiliations).
- [ ] **Step 3: Implement** the helper and call it in the `_populate_metadata` loop. Keep a reference to the source record before `pk = None` reuses the instance (e.g. copy into a new `FrozenAuthor` object, or read the source affiliations first).
- [ ] **Step 4: Run** `pytest ../../wjs-submission-project/tests/test_correction.py`. Expected: all PASS.

### Task 4: Command fills corrections from the original paper

**Files:**
- Modify: `wjs/plugins/wjs_submission/management/commands/refresh_frozen_author_affiliations.py`
- Test: `tests/test_frozen_author_affiliations.py`

**Interfaces:**
- Consumes: `copy_frozen_author_affiliations` (Task 3); `correction_parent(article)` from `correction/links.py`.

- [ ] **Step 1: Write the failing tests.** Make an unpublished correction with `LinkedArticle(from_article=published_article, to_article=article, relationship="erratum")`, as `tests/test_correction.py` does.
  - `test_command_fills_correction_from_original`: the original's record for account A has an affiliation on organization X. The correction's record for A is empty, while A's profile has organization Y. After `apply=True`, the correction's record has organization X only. Output contains `"Corrections filled from the original paper: <correction pk>"`.
  - `test_command_fills_correction_author_without_account`: an original record with `author=None` and its affiliation, and a correction record with the same `order`/`first_name`/`last_name`, also `author=None`. After apply it has the affiliation.
  - `test_command_skips_correction_when_original_has_none`: the original's record for A is empty and A's profile has organization Y. After apply the correction's record stays empty, and the output contains `"Corrections skipped, no affiliations on the original paper: <pk>"`.
- [ ] **Step 2: Run** `pytest ../../wjs-submission-project/tests/test_frozen_author_affiliations.py -k correction`. Expected: FAIL.
- [ ] **Step 3: Implement.** Corrections are found with `correction_parent`, looked up once per article. Their records (with or without an account) are matched to the original's as the spec says and copied with `copy_frozen_author_affiliations`. Non-corrections keep the current behaviour. The first-line count and `Paper IDs` cover every record that will be filled. Two more lines follow: `Corrections filled from the original paper: …` and `Corrections skipped, no affiliations on the original paper: …`. An empty list prints `none`, which also fixes the reviewer's cosmetic minor for `Paper IDs`; update the existing assertions that expect an empty list.
- [ ] **Step 4: Run** the new test file and `tests/test_correction.py`, then `pre-commit run --all-files` and the full suite. Expected: all PASS except the 2 known local failures.
