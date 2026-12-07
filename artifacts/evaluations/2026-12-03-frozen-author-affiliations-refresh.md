# Evaluation — frozen-author-affiliations-refresh

- **Date:** 2026-12-03
- **Branch:** bugfix/issue-3292-refresh-frozen-author-affiliations (working tree, base d076f06)
- **Task:** wjs/specs#3292
- **Coverage:** full (5 files, 442 insertions)

## Scores
| Dimension | Score | Weight | Key evidence |
|---|---|---|---|
| Functionality | 4 | 20 | `step4/forms.py:171-174` refreshes only affiliations; corrections copy from the original (`correction/logic.py:233-238`); command per spec; known gap: corrections whose original also has no affiliations stay empty (reported, by design) |
| Testing | 4 | 15 | 12 new tests + 1 in `test_correction.py`, all watched RED→GREEN; suite 511 passed / 2 known local failures; no test that revision step 4 doesn't refresh, or that step 4 clears affiliations when the profile is empty |
| Security | 4 | 15 | No user input added; ORM-only queries; command writes only with `--apply`, inside `transaction.atomic()` (`refresh_frozen_author_affiliations.py:131`) |
| Code quality | 4 | 15 | pre-commit (ruff, ruff-format) clean; matches existing command conventions; extra `FrozenAuthor.objects.get` per author in correction setup (`correction/logic.py:233`) |
| Maintainability | 4 | 15 | Shared helper `copy_frozen_author_affiliations` (`correction/logic.py:51`) reused by setup and command; command split into select/match/format helpers |
| Error handling | 3 | 10 | No swallowed errors in new code, but Janeway's `snapshot_affiliations` silently skips invalid affiliation forms (non-goal); a correction partly filled and partly skipped appears in both report lists |
| Documentation | 3 | 10 | Docstrings on all new/changed units incl. command module usage; prose docs/CHANGELOG not yet checked (doc-sync pending) |

## Recommendations
- Error handling: before `--apply` in production, compare the dry-run "skipped corrections" list with the issue comment and fix those by hand.
- Documentation: run doc-sync to check CHANGELOG/docs for the new command.

## Total
**76%** — Correct, well-tested fix with a careful data-fix command; residual risk is in inherited Janeway behaviour and unfixable corrections.
