## 2026-12-16 — Step 5 keeps article rights and licence
**What:** `SubmissionStep5Form` (and `RevisionStep5Form` through inheritance) removes `license`/`rights` from the form for every submission and writes them back after save. Before, this happened only for corrections.
**Why:** wjs/specs#3534. `rights` was in the form but not rendered, and the model field has no default, so every step 5 save blanked `Article.rights`. With the licence disabled in the journal's submission configuration (e.g. JCAP), Janeway's `handle_defaults()` also reset the licence to `default_license`. Custom values on override articles were lost for good.
**Decisions:**
- Pop the fields after `super().__init__()`. `Meta` exclusion is not possible because `ArticleInfo.__init__` accesses `self.fields["license"]` directly.
- Restore after `super().save()` to undo `handle_defaults()`.
- Behaviour change, as the spec intends: Janeway's `default_license` is no longer applied at step 5. The licence comes only from the access mode (step 7).
- Verified across the view's double `form.save()` (own call plus `ModelFormMixin`).
**Agent usage:**

| Stage | Agent/skill | Tokens | Time |
|---|---|---|---|
| Review | general-purpose code reviewer (opus) | ≈73k | ≈1m |

**Considered & dropped:** `Meta.fields` exclusion (KeyError in `ArticleInfo`); pop without restore (the licence is still reset by `handle_defaults()`).
**Claude's calls:**
- Flow level `default`, chosen from the task.
- Documentation language English.
- Worked in the repository root, no worktree.
- Changes left in the working tree until the commit review.
- Web quality audit skipped (setup not ready, no page touched).
- Inline execution (`executing-plans`).
- Added `section` to the non-correction test POST data (it is required there).
- Browser check: saved step 5 without editing the abstract, so no real article text was changed in the local DB; logged in via a created cache session (deleted afterwards) instead of resetting a real user's password.
**Follow-ups:** Not tracked in an issue, by choice:
- The double `form.save()` in `SubmissionStep5View.form_valid`.
- Other unrendered `ArticleInfo` fields (`custom_how_to_cite`, `page_numbers`, `remote_url`, `non_specialist_summary`) can be blanked the same way.
- Journals without an `AccessModeJournal` now keep `license=None` after step 5.
- The view's double save is not exercised by the tests.
**Tests:** Full suite 581 passed (`-n2`; `-n7` hits Postgres `max_locks_per_transaction` locally). Browser check on local JCAP article 9312: rights `Authors` and licence CC BY 4.0 unchanged after the step 5 save.
**Eval:** 82% — artifacts/evaluations/2026-12-16-step5-preserve-rights-license.md
**Refs:** wjs/specs#3534 (related wjs/specs#3428); spec `artifacts/specs/2026-12-16-step5-preserve-rights-license-design.md`; plan `artifacts/plans/2026-12-16-step5-preserve-rights-license.md`.
