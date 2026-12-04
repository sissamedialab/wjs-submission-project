## 2026-12-03 — Refresh author affiliations at step 4, copy them to corrections
**What:** Saving step 4 of a first submission re-copies profile affiliations onto every account-linked author
record (FrozenAuthor). Corrections (errata/addenda) now copy the original paper's author affiliations. A new
command, `refresh_frozen_author_affiliations`, fixes existing unpublished papers; it is a dry run unless `--apply`
is given.
**Why:** wjs/specs#3292 (JQuant 4552). The author record copies the profile only when it is created at step 1,
step 4 sends corresponding authors to add an affiliation afterwards, and the status page reads only the author
record. During the final review we found that corrections had the same symptom for a different reason: the
setup copied author records without their affiliations.
**Decisions:**
- Call `Account.snapshot_affiliations` directly, not `snapshot_as_author`. With `force_update` the latter
  overwrites names and `display_email` and resets `order` to the end of the list.
- The refresh lives in `SubmissionStep4Form.save` only. `RevisionStep4Form.save` doesn't call super, and
  revisions already re-snapshot authors.
- The command only touches author records with no affiliations, so anything an editor added is kept.
- On corrections, the command copies from the original paper's matching author record: same account, or same
  order and name when there's no account. If that record is empty too, the correction record is skipped and
  reported. There's no fallback to the profile, so an erratum always matches the original.
- Inherited Janeway behaviour, left as is: copied profile affiliations are never `is_primary`; invalid ones are
  skipped silently.

Eval: 76% — artifacts/evaluations/2026-12-03-frozen-author-affiliations-refresh.md

Playwright: skipped (backend-only change, mode "skip"). Web quality audit: skipped (mode b).
**Agent usage:**

| Stage | Agent/skill | Tokens | Time |
|---|---|---|---|
| Review | superpowers:requesting-code-review (opus reviewer) | ≈112k | ≈2m |

**Considered & dropped:**
- Signal on profile/affiliation save: it would reach papers in review and published ones.
- Filling corrections from current profiles: an erratum could then disagree with the original paper.
**Follow-ups:**
- Run the command (dry run first) on production. Post the count and paper IDs on #3292 (4552 expected), plus the
  "corrections skipped" list, which needs manual fixing.
- Deferred minors from the review:
  - the command copies `title`/`department`/dates that a step-4 save drops according to the journal's metadata
    settings (no request, so no journal);
  - no tests yet that revision step 4 doesn't refresh, or that step 4 clears affiliations when the profile is
    empty.
- Local test runs still hit the 2 known failures (PosixPath in Janeway's 404 rendering).
**Refs:** wjs/specs#3292; spec artifacts/specs/2026-12-03-frozen-author-affiliations-refresh-design.md; plan
artifacts/plans/2026-12-03-frozen-author-affiliations-refresh.md.
