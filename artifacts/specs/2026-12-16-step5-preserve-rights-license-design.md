# Step 5 never changes article rights or licence — design

- **Date:** 2026-12-16
- **Issue:** wjs/specs#3534 (related: wjs/specs#3428)
- **Projects:** wjs-submission-project (`wjs/plugins/wjs_submission`) only
- **Branch:** `bugfix/issue-3534-step5-preserve-rights-license`
- **Flow level:** default

## Intent

Saving submission step 5 blanks `Article.rights` (the field is in the form but not rendered, and the
model field has no default, so `construct_instance` writes `''`) and, when the journal's submission
configuration has the licence disabled, Janeway's `SubmissionConfiguration.handle_defaults()` resets
`Article.license` to `default_license`. For articles with `rights_override`/`license_override` the
custom values are lost for good, because the access-mode preset is not re-applied.

Expected: step 5 never changes `A.rights` or `A.license`. They are set only by the access-mode machinery
(`ArticleSubmission._apply_access_mode_to_article`), the correction setup, or the EO.

## Goals / non-goals

- Goal: `SubmissionStep5Form` (and `RevisionStep5Form`, which inherits it) leaves `license` and `rights`
  untouched for every submission, correction or not, whatever the journal's licence configuration.
- Non-goal: other ArticleInfo fields that are in the form but not rendered (`custom_how_to_cite`,
  `page_numbers`, `remote_url`, `non_specialist_summary`, …) — candidate new issue.
- Non-goal: the double `form.save()` in `SubmissionStep5View.form_valid` (own call + `ModelFormMixin`) —
  candidate new issue.
- Anti-goal: changing how the access mode applies licence/rights at steps 6–8.

## Approaches

1. **Pop the fields for every submission and restore after save (chosen).** In `__init__`, remove
   `license`/`rights` and store the instance values unconditionally; in `save()`, write them back after
   `super().save()` (the restore currently done only for corrections). Covers both the blanking and
   `handle_defaults()`.
2. *Exclude via `Meta.fields`* — rejected: `ArticleInfo.__init__` accesses `self.fields["license"]`
   unconditionally (KeyError).
3. *Only pop, no restore* — rejected: `handle_defaults()` still overwrites the licence when the journal
   disables it.

## Design

- `SubmissionStep5Form.__init__`: move the `for field in ("license", "rights"): pop` and the
  `self._license`/`self._rights` capture out of the `if self._is_correction` block.
- `SubmissionStep5Form.save()`: restore `license`/`rights` (`save(update_fields=["license", "rights"])`)
  unconditionally; the section restore stays correction-only.
- `RevisionStep5Form`: no code change (its `save()` writes only to `RevisionStorage`); covered by tests.

## Tests (TDD)

- Generalise `test_step5_form_correction_preserves_license_and_rights` to non-corrections
  (parametrize `is_correction`), with journal licence disabled + a different `default_license`.
- Also cover journal licence enabled (the field is popped, so validation does not require it).
- Revision: `RevisionStep5Form` save leaves `A.rights`/`A.license` unchanged in DB.

## Left to the builder

Exact test parametrisation and fixtures; comment wording.

## Claude's calls

- Flow level `default`, chosen from the task (multi-file bugfix).
- Documentation language: English (consistent with existing `artifacts/specs/`).
- Work in the repository root of wjs-submission-project, no worktree.
