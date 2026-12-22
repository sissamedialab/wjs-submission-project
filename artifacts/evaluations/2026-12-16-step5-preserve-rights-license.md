# Evaluation — step5-preserve-rights-license

- **Date:** 2026-12-16
- **Branch:** bugfix/issue-3534-step5-preserve-rights-license (working tree on 3963dd8)
- **Task:** wjs/specs#3534
- **Coverage:** full (`step5/forms.py`, `tests/test_forms.py`; spec and plan read)

## Scores
| Dimension | Score | Weight | Key evidence |
|---|---|---|---|
| Functionality | 5 | 20 | `step5/forms.py:41-46,124-128` pop/capture/restore for every submission; full suite 581 passed; browser check on JCAP 9312: rights/licence unchanged after step 5 save |
| Testing | 4 | 15 | `test_step5_form_preserves_license_and_rights` (correction × licence enabled) + revision test; RED on original code, mutation of restore fails 2 cases; view double `save()` not exercised |
| Security | 4 | 15 | Author-facing form no longer accepts `license`/`rights` from POST (test posts a licence pk and "posted rights", both ignored) |
| Code quality & best practices | 4 | 15 | Minimal diff reusing the existing correction restore; pre-commit (ruff, ruff format) passed |
| Maintainability & flexibility | 4 | 15 | Single place owns the invariant "step 5 never changes licence/rights"; comment states why fields are popped |
| Error handling | N/A | 10 | No failure paths added or changed |
| Documentation | 3 | 10 | Inline comments updated; `save()` docstring ("Set article current step…") does not mention the licence/rights restore |

## Recommendations
- Documentation: extend the `SubmissionStep5Form.save()` docstring to mention that license and rights are restored (doc-sync).

## Total
**82%**: a correct, well-tested fix. The only gap is a docstring.
