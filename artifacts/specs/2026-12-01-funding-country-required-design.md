# Funding country required at entry, no NULLs in revision fundings — design

- **Date:** 2026-12-01
- **Issue:** wjs/specs#3463 ("Investigate missing country in fundings"); closes the code gap left by wjs/specs#3478
- **Projects:** wjs-submission-project (`wjs/plugins/wjs_submission`) only

## Intent

Some `SubmissionArticleFunding` rows have no `country`, and revision fundings can even hold `NULL`
`country`/`funding_statement`. When a revision is completed at step 8,
`PopulateRevisionStep7.run()` (wjs-profile `wjs/plugins/wjs_review/logic.py:2047-2053`) copies each
`RevisionSubmissionArticleFunding` into a new `SubmissionArticleFunding`; a `NULL` there violates the
final model's `NOT NULL` columns and the whole step 8 rolls back with a 500 (wjs/specs#3478, JCAP_7943).
The affected papers have been fixed by hand; this change prevents the problem from reappearing.

Decision on the issue (i.spalletti, 2026-11-25): the country must be required. Agreed scope (option A):
required wherever the **author** enters it, and no `NULL`s at the database level for revision fundings.

## Goals

- Authors cannot save a funding without a country, in both submission and revision step 7.
- An author can fill in an empty country on an existing funding (today the field is read-only on edit).
- `RevisionSubmissionArticleFunding.country` and `.funding_statement` can no longer be `NULL`, so the
  step 8 copy cannot fail on them.

## Non-goals

- No `CheckConstraint` forbidding `country = ''` in the database (option B, rejected): the typesetter's
  TeX sync (wjs-profile `wjs/plugins/wjs_review/synctex/forms.py`, `SyncFundingsForm`) intentionally
  stores `country=""` when the funder has no DOI/ROR id or the registry has no country, and the TeX
  carries no country to fall back on.
- No change to `SubmissionArticleFunding` model fields (`blank=True` stays, for the TeX sync).
- No change to wjs-profile-project code.
- No backfill of existing empty-string countries.

## Anti-goals

- Blocking step 8 because of a pre-existing funding with an empty country: papers synced by the
  typesetter would then get stuck on revision. Existing `""` rows stay valid; authors may fill them in.

## Approaches considered

- **A — required at entry + `NOT NULL` on the revision model (chosen).** Form-level requirement in
  `AddFundingForm`/`RevisionAddFundingForm`, editable empty country, `NOT NULL` with `default=""` on
  the revision draft model plus a data migration `NULL → ""`. Small, fixes #3478's crash at its root,
  keeps the TeX sync working. Only partially "required at the DB level": `""` remains storable.
- **B — `CheckConstraint country <> ''` on both models.** Fully enforced, but needs a backfill of
  existing rows and a new UI in the TeX sync for the typesetter to supply missing countries; well
  beyond the 6h estimate.
- **Default `NULL → ""` at the copy sites only.** Rejected: hides the gap instead of closing it at entry.

## Design

1. **Forms** (`wjs/plugins/wjs_submission/step7/forms.py`)
   - `AddFundingForm.__init__` sets `self.fields["country"].required = True` (inherited by
     `RevisionAddFundingForm`), before the existing loop that adds the `required` attribute and help text.
   - On edit (`self.instance.pk`), `country` is read-only only if `self.instance.country` is non-empty;
     `name` and `fundref_id` stay read-only as today.
2. **Model** (`wjs/plugins/wjs_submission/models.py`, `RevisionSubmissionArticleFunding`)
   - `country = models.CharField(max_length=128, blank=True, default="")`
   - `funding_statement = models.TextField(blank=True, default="", help_text=...)`
   - Drop the now-unneeded `# noqa: DJ001` on those two fields.
3. **Migration** — one migration with a `RunPython` (or `UPDATE`) step setting `NULL` → `""` for both
   columns, followed by the `AlterField`s. Reverse: no-op for the data step.
4. **Copy sites** — unchanged; with no `NULL`s possible they are safe
   (`revision/logic.py:318-327`, wjs-profile `wjs_review/logic.py:2047-2053`).

## Tests

- Submission and revision `AddFundingForm`: empty country → form invalid with a country error.
- Edit of a funding with empty country: field not read-only, saving with a country works.
- Edit of a funding with a country: field read-only (as today).
- Migration: rows with `NULL` country/funding_statement end up `""`.
- Revision step 8 completes when the draft funding had empty country/funding_statement (regression for #3478).

## Notes for the issue

- Import: the importer never touches `SubmissionArticleFunding` (mmizzaro, 2026-11-20).
- Crossref: the deposit (`janeway/src/templates/common/identifiers/crossref_article.xml:66-94`) sends
  funder name, identifier and award number only — no country — so an empty country does not affect it.

## Left to the builder

- Exact migration number/name and whether the data step uses `RunPython` or `RunSQL`.
- Where the tests live, following the existing step 7 / revision test layout.
