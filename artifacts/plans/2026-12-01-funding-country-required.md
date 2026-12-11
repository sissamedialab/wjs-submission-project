# Funding country required at entry — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Authors can no longer save a funding without a country, can fill in a missing one, and revision
fundings can no longer hold `NULL` country/funding statement (the cause of the step 8 crash in wjs/specs#3478).

**Architecture:** Form-level requirement in the step 7 funding forms (shared by submission and revision);
`NOT NULL` + `default=""` on `RevisionSubmissionArticleFunding.country`/`.funding_statement` with a migration
that first rewrites existing `NULL`s to `""`. No model change on `SubmissionArticleFunding`, no change in
wjs-profile-project.

**Tech Stack:** Django 4.2 (Janeway plugin), pytest-django, ruff.

**Spec:** `artifacts/specs/2026-12-01-funding-country-required-design.md`

## Global Constraints

- Only `wjs-submission-project` changes; never import from wjs-profile-project (`.claude/rules/dependencies.md`).
- `SubmissionArticleFunding.country` keeps `blank=True` (the typesetter's TeX sync stores `""`).
- No `CheckConstraint` on country; existing `""` rows stay valid and do not block step 8.
- Line length 119, double quotes, docstrings in imperative mood; `pre-commit run --all-files` must pass.
- Tests run from `janeway/src` (outside the repo boundary — needs the user's go-ahead for this flow), e.g.
  `/Users/sfedoruk/.pyenv/versions/janeway/bin/python -m pytest -p no:freezegun ../../wjs-submission-project/tests/test_step7_funding.py`
  (plus the local scratch-settings workaround if django-debug-toolbar's `setdefault` error reappears).
- Tests skip migrations: the test DB is built from the current models, so a `NULL` row cannot be created
  in tests once Task 2 lands; the data step is verified against the local dev DB instead.
- Documentation and comments in English.

## Review Focus

1. Registry typeahead pick of a funder with no country in the registry: the modal opens bound (GET with
   `fundref_id`) and shows the country as required; the author types it and saves. — Task 1 test.
2. Editing a pre-existing funding whose country is `""` (old submission or TeX sync) in a revision: the
   country input is editable and saving with a country works. — Task 1 test (revision form).
3. Editing a funding that already has a country: country stays read-only (unchanged behaviour). — Task 1 test.
4. Saving a revision funding with an empty funding statement stores `""`, not `None`. — Task 2 test.
5. Whitespace-only country (`"   "`): Django's `CharField` strips it, so it is rejected as empty. — Task 1 test.

---

### Task 1: Country required in the funding forms, editable when empty

**Files:**
- Modify: `wjs/plugins/wjs_submission/step7/forms.py` (`AddFundingForm.__init__`, ~lines 145-174)
- Create: `tests/test_step7_funding.py`

**Interfaces:**
- Consumes: `AddFundingForm(data, article=..., instance=...)`, `RevisionAddFundingForm(...)` (existing).
- Produces: `form.fields["country"].required is True` for both forms; on edit, `"readonly"` in
  `form.fields["country"].widget.attrs` iff `instance.country` is truthy.

- [ ] **Step 1: Write the failing tests** in `tests/test_step7_funding.py` (use the `article` fixture; for the
  revision form create `RevisionStorage.objects.create(article=article)` so `article.revisionstorage` exists;
  build POST-like data dicts with `name`, `fundref_id`, `funding_id`, `funding_statement`, `country`):
  - `test_country_is_required` — parametrized over `[AddFundingForm, RevisionAddFundingForm]`; with
    `country=""`: `not form.is_valid()` and `"country" in form.errors`.
  - `test_whitespace_country_is_rejected` — `country="   "` → `"country" in form.errors` (submission form).
  - `test_country_is_marked_required` — `form.fields["country"].widget.attrs.get("required") is True`.
  - `test_empty_country_is_editable_on_edit` — parametrized over both forms; existing instance
    (`SubmissionArticleFunding.objects.create(article=article, name="F", country="")` /
    `RevisionSubmissionArticleFunding.objects.create(revision_storage=rs, name="F", country="")`);
    form built with `instance=` → `"readonly" not in widget.attrs`; with `country="Japan"` in data,
    `form.is_valid()` and after `form.save()` the refreshed instance has `country == "Japan"`.
  - `test_filled_country_stays_readonly_on_edit` — instance with `country="Italy"` →
    `form.fields["country"].widget.attrs.get("readonly") is True`; `name` and `fundref_id` read-only too.
  - `test_typeahead_prefill_without_country_shows_required_error` — view-level:
    `client.get(reverse("add-funding", kwargs={"article_id": article.pk}), {"fundref_id": "https://doi.org/10.13039/1", "name": "F"})`
    → status 200 and the rendered modal contains the country field's required error.

- [ ] **Step 2: Run** `pytest ../../wjs-submission-project/tests/test_step7_funding.py -v` — expected: the
  required/whitespace/marker/editable/typeahead tests FAIL, `test_filled_country_stays_readonly_on_edit` PASSES.

- [ ] **Step 3: Implement** in `AddFundingForm.__init__`: right after `super().__init__`, set
  `self.fields["country"].required = True`; in the `if self.instance and self.instance.pk:` block, set
  `readonly` on `country` only when `self.instance.country` is truthy. Leave the existing
  required-attribute/help-text loop after it so it picks up the change. Update the docstring sentence about
  read-only fields accordingly.

- [ ] **Step 4: Run** the same command — expected: all PASS. Also run `tests/test_required_markers.py` — PASS.

- [ ] **Step 5: Commit** (per the commit strategy chosen at flow step 4):
  `fix(funding): require the funding country and let authors fill in a missing one`

### Task 2: No NULL country/funding statement on revision fundings

**Files:**
- Modify: `wjs/plugins/wjs_submission/models.py` (`RevisionSubmissionArticleFunding`, ~lines 546-575)
- Create: `wjs/plugins/wjs_submission/migrations/0029_revisionsubmissionarticlefunding_not_null.py`
- Test: `tests/test_step7_funding.py`

**Interfaces:**
- Consumes: Task 1's form behaviour (country required).
- Produces: `RevisionSubmissionArticleFunding.country` / `.funding_statement` are `NOT NULL`, default `""`.

- [ ] **Step 1: Write the failing tests** in `tests/test_step7_funding.py`:
  - `test_revision_funding_defaults_to_empty_strings` —
    `RevisionSubmissionArticleFunding.objects.create(revision_storage=rs, name="F")`, refreshed:
    `country == ""` and `funding_statement == ""` (currently `None`).
  - `test_revision_form_stores_empty_statement_as_empty_string` — `RevisionAddFundingForm` with
    `country="Japan"`, `funding_statement=""` → saved row has `funding_statement == ""`, not `None`
    (regression for wjs/specs#3478).

- [ ] **Step 2: Run** them — expected: FAIL (`None != ""`).

- [ ] **Step 3: Change the model fields**:
  `country = models.CharField(max_length=128, blank=True, default="")` and
  `funding_statement = models.TextField(blank=True, default="", help_text=...)` (keep the help text);
  drop the `# noqa: DJ001` on both.

- [ ] **Step 4: Write the migration** `0029_revisionsubmissionarticlefunding_not_null.py` (dependency
  `("wjs_submission", "0028_unaccent_extension")`): first a `RunPython` that runs
  `RevisionSubmissionArticleFunding.objects.filter(country__isnull=True).update(country="")` and the same
  for `funding_statement` (via `apps.get_model`, reverse `migrations.RunPython.noop`), then the two
  `AlterField`s. Generate the `AlterField`s with `makemigrations wjs_submission` from `janeway/src` and add
  the data step by hand; check `makemigrations --check --dry-run` reports no further changes.

- [ ] **Step 5: Run** the Task 1 + Task 2 tests — expected: all PASS.

- [ ] **Step 6: Verify the migration on the local dev DB** (from `janeway/src`): insert or find a revision
  funding with `NULL` country/funding statement, run `python manage.py migrate wjs_submission`, confirm the
  row now holds `""` and `\d wjs_submission_revisionsubmissionarticlefunding` shows both columns `not null`.
  Then `migrate wjs_submission 0028` and forward again to confirm the reverse path works.

- [ ] **Step 7: Commit**: `fix(funding): forbid NULL country and funding statement on revision fundings`

### Task 3: Full suite and lint

- [ ] **Step 1:** `pytest --create-db -n7 ../../wjs-submission-project` from `janeway/src` — expected: no
  new failures versus `origin/wjs-develop` (known local-only failure:
  `tests/test_views.py::test_submission_author_only[False]`).
- [ ] **Step 2:** `pre-commit run --all-files` in the repo — expected: all hooks pass.
