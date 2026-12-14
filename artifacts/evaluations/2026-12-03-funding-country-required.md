# Evaluation — funding-country-required

- **Date:** 2026-12-03
- **Branch:** feature/issue-3463-funding-country-required (working tree, uncommitted)
- **Task:** wjs/specs#3463
- **Coverage:** full — all 6 changed files read; the step 8 copy site lives in wjs-profile-project and was only read for context

## Scores
| Dimension | Score | Weight | Key evidence |
|---|---|---|---|
| Functionality | 4 | 20 | `step7/forms.py:164-170` country required and editable when empty; `models.py:570-575` NOT NULL; ad hoc Playwright 4/4 pass; an existing whitespace-only country stays read-only and can't be fixed (deferred) |
| Testing | 4 | 15 | `tests/test_step7_funding.py` 12 tests, RED→GREEN recorded in the ledger; 23/23 pass with `test_required_markers.py` (rerun 2026-12-03); no step 8 regression test and no migration test (ruling: copy site is in another repo, tests skip migrations) |
| Security | 4 | 15 | Validation happens server side in the form (`required=True`, CharField strip); no new trust boundary; `readonly` on name/fundref_id is still client-side only (pre-existing) |
| Code quality | 4 | 15 | 15-line production diff; `pre-commit run --all-files` clean; `# noqa: DJ001` removed together with the nullable fields |
| Maintainability | 4 | 15 | One rule lives in the shared `AddFundingForm`, so submission and revision both get it; data and schema migrations kept apart (`0029`/`0030`) for the Postgres pending-trigger issue |
| Error handling | 3 | 10 | Rejected edit keeps `funding_pk` (`step7/views.py:135-136`, verified in the browser); gaps: the whitespace-only country case leaves the user stuck, and old processes can still write NULL during a rolling deploy after 0030 |
| Documentation | 3 | 10 | `AddFundingForm.__init__` docstring updated, spec/plan in `artifacts/`; stale typeahead/readonly wording kept in the docstring; no CHANGELOG entry yet |

## Recommendations
- Error handling: compare `self.instance.country.strip()` in `AddFundingForm.__init__` so that a whitespace-only country stays editable.
- Documentation: add the CHANGELOG/towncrier entry at the changelog step and tidy the old docstring sentence.

## Total
**76%** — the fix is correct and well tested; the remaining gaps are small edge cases and documentation polish.
