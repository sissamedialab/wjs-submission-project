# Refresh author affiliations at step 4 save — design

- **Date:** 2026-12-03
- **Issue:** wjs/specs#3292 ("Sometimes author's affiliations are hidden from article page")
- **Projects:** wjs-submission-project (`wjs/plugins/wjs_submission`) only
- **Size:** small change

## Intent

The WJS status page lists authors from `article.frozen_authors` and shows only
`ControlledAffiliation` rows attached to each `FrozenAuthor`. The owner's `FrozenAuthor` is
created at step 1 (`HandleArticleCreation._create_article` → `Account.snapshot_as_author`), which
copies the profile affiliations once. Step 4 sends a corresponding author with no affiliation to
complete their profile, so the affiliation is often added after step 1. Nothing copies it to the
`FrozenAuthor` afterwards, so the author appears without affiliations (JQuant paper 4552).

Expected behaviour (issue): every author linked to an account shows the affiliations that were in
their profile when step 4 was last saved (or when the revision was submitted).

## Goals

- On a first submission, saving step 4 re-copies profile affiliations onto every `FrozenAuthor`
  of the article that is linked to an account.
- Names, e-mail, `display_email` and `order` of existing `FrozenAuthor` rows stay unchanged.
- A management command fixes existing unpublished papers, dry-run by default.

## Non-goals

- Profile changes made after the last step-4 save and before step 8 (decision on the issue).
- Revisions: `PopulateRevisionStep4` already re-snapshots authors from current profiles;
  `RevisionStep4Form.save` does not call the parent `save`, so it is untouched.
- Showing `submission_data.affiliation` on the status page.
- `Account.snapshot_affiliations` not copying `is_primary` and silently skipping invalid forms.

## Anti-goals

- Reordering authors or overwriting author names on the paper.
- Removing affiliations that an editor added by hand to a `FrozenAuthor`.

## Approaches

1. **`snapshot_as_author(article, force_update=True)`** (suggested in the issue). Rejected:
   on an existing record it also overwrites the name fields and `display_email`, and sets
   `order = article.next_frozen_author_order()`, which moves the author to the end of the list
   (`janeway/src/core/models.py:867-905`).
2. **`account.snapshot_affiliations(frozen_author)` directly** — chosen. It deletes the
   `FrozenAuthor`'s affiliations and copies the account's, touching nothing else.
3. Signal on profile/affiliation save. Rejected: the issue decided on the step-4 save; a signal
   would also reach papers already in review and published ones.

## Design

1. **Step 4 refresh.** In `SubmissionStep4Form.save`
   (`wjs/plugins/wjs_submission/step4/forms.py`), after saving, for each
   `FrozenAuthor.objects.filter(article=instance, author__isnull=False)` call
   `frozen_author.author.snapshot_affiliations(frozen_author)`. Applies to co-authors too.
   At step 4 of a first submission no editor has edited the records, so the delete-and-copy is safe.
2. **Tests.**
   - Owner without affiliation creates the article; an affiliation is added to the account;
     saving step 4 leaves `frozen_author.affiliations` non-empty.
   - Name fields and `order` of the `FrozenAuthor` rows are unchanged by the save.
   - A co-author whose account gains an affiliation before the save gets it copied.
3. **Data fix: management command** in `wjs/plugins/wjs_submission/management/commands/`.
   - Scope: articles with `date_published` null, all journals.
   - Targets `FrozenAuthor` rows linked to an account, with no `ControlledAffiliation` rows,
     whose account has affiliations; calls `snapshot_affiliations` on them.
   - Dry-run by default; writes only with an explicit flag. Prints the count and the paper IDs
     (to be posted on the issue; 4552 expected among them).
   - Rows that already have affiliations are skipped, so manual edits are preserved.

## Addendum: corrections (decided 2026-12-03, after the final review)

The final review found that `SetupCorrectionStorage._populate_metadata` (`correction/logic.py`) copies the
original paper's `FrozenAuthor` rows to the erratum/addendum **without** their `ControlledAffiliation` rows. So
every correction shows authors without affiliations, and every unpublished correction would match the data-fix
command, which would fill it from current profiles instead of from the original paper. Decision (user): fix it in
this MR.

4. **Correction setup.** When copying each `FrozenAuthor` to the correction, also copy its `ControlledAffiliation`
   rows as they are (organization, title, department, dates, `is_primary`), via a shared helper
   `copy_frozen_author_affiliations(source, target)` in `correction/logic.py`.
5. **Command, corrections.** For an unpublished article that is a correction (`correction_parent(article)` is
   not None), empty author records are filled from the matching author record on the original paper, never from
   profiles:
   - matching: same account (`author_id`) for account-linked records; for records without an account, same
     `order`, `first_name` and `last_name` (the fields the correction setup copies verbatim);
   - *my call:* if there's no match, or the original's record has no affiliations either, the record is skipped
     and listed in the output (paper IDs), with no fallback to the profile, so an erratum never shows
     affiliations that differ from the original paper;
   - the output lists the correction IDs filled from the original separately from the others.

## Left to the builder

- Command name, flag name and output format, following the existing commands in the same folder.
- Whether the step-4 loop lives inline in `save` or in a small helper.
