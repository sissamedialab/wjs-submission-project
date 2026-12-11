# Evaluation — unique-check-not-suitable

- **Date:** 2026-11-25
- **Branch:** bugfix/issue-2973-unique-check-not-suitable, in wjs-submission-project and wjs-profile-project (working tree compared with origin/wjs-develop)
- **Task:** wjs/specs#2973
- **Coverage:** full (4 production files and 4 test files across both repos; spec and plan read)

## Scores
| Dimension | Score | Weight | Key evidence |
|---|---|---|---|
| Functionality | 4 | 20 | All spec goals are met: `wjs_review/unique_check.py` (NS no longer excluded), `wjs_submission/unique_check.py` (version-free arXiv, normalised title/abstract), `RevisionStep5Form._validate_metadata`, `synctex/forms.py::clean_arxiv`. Local draft 4478 is now refused at step 5. The browser path was not re-run (Playwright skipped). Raw `<…>` in arXiv text is deferred. |
| Testing | 4 | 15 | 31 new or updated tests, each watched RED→GREEN (also the 4 fixes from the final review). Full suites: submission 516/518 and profile 2341/2353; every failure comes from the local environment (opentelemetry missing, PosixPath 404, external service). |
| Security | 4 | 15 | Incoming values reach SQL only as parameters (`Value(title)`). The arXiv regex is built with `re.escape`. No raw SQL in production code; the test `UPDATE` is parameterised. |
| Code quality | 4 | 15 | pre-commit is clean in both repos (ruff / black+isort+flake8). Small private helpers (`_title_skeleton`, `_get_article_ids_by_title_abstract`). Two justified `noqa` comments (`PLR6301` override, `SLF001` in a test). |
| Maintainability | 4 | 15 | The public signature is unchanged (#2940). `TITLE_SKELETON_PATTERN` is named and explained. Translation fields are read from modeltranslation, not hard-coded. The `and_section` function names are kept but are now misleading. |
| Error handling | 4 | 10 | `None`/empty inputs are guarded (`normalise_text(None)`, empty arXiv id, empty normalised text). Error messages and the propagation path (`ArticleAlreadySubmittedError`, synctex `ValidationError`) are unchanged. |
| Documentation | 3 | 10 | Docstrings are rewritten for all touched functions, and the spec and plan are in `artifacts/`. The wiki update and issue comment are drafted but not published yet; doc-sync is still to run. |

## Recommendations
- Documentation: publish the Submissions2025/Requirements wiki update and the #2973 issue comment (drafts are ready) once approved.

## Total
**78%** — solid, well-tested fix; the remaining gaps are the outward docs and a production-size `EXPLAIN ANALYZE`.
