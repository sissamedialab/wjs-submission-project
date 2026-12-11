## 2026-11-25 — Uniqueness check: Not Suitable blocks, version-free arXiv ids, normalised title/abstract
**What:** Fixed the submission uniqueness check (wjs/specs#2973) in both repos.
- Not Suitable papers now block resubmission in the same journal (wjs-profile `wjs_review/unique_check.py`).
- arXiv ids match regardless of version.
- Title and abstract match after removing tags, entities, whitespace and case (`get_articles_matching_signature`, here).
- Revision step 5 no longer runs the check, and the synctex arXiv sync uses the cross-journal rules.

**Why:**
- Maite found NS papers resubmittable and JCOM rejected papers resubmittable without warning.
- Local reproduction (rejected JCOM 4420 copy-pasted into a step-5 draft): the title was identical but the abstract HTML differed (Word `MsoNormal` markup vs TinyMCE computed styles), so `abstract__iexact` never matched.
- The step-5 title/abstract check only exists since `65f6fd1` (2026-07-28), after #1809: it was not broken, JCOM was never checked before.

**Decisions:**
- **Exact rule after normalisation, no fuzzy matching.** `pg_trgm` was rejected because it would cause false blocks ("Part I/II").
- **Two-step match.**
  - Postgres pre-filters on a title "skeleton": lower-case, ASCII `[a-z0-9]` only after removing tags and entities, computed by the DB on both sides so it does not depend on the locale.
  - Python then compares the normalised title and abstract.
  - The pre-filter checks the base `title` column and every modeltranslation `title_*` field, because `F("title")` reads the base column while `values_list("title")` reads `title_<lang>` (17 local rows differ).
- **Whitespace is removed, not collapsed.** Otherwise inline tags (`<em>N</em>-body`, `CO<sub>2</sub>`) would split words.
- **Articles already submitted are not re-checked against NS/rejected papers.** Locally, 3797 and 4134 are in-progress NS resubmissions that would otherwise be blocked at revision or sync.
- **No migration**, and the default wjs-submission check is unchanged.

**Agent usage:**

| Stage | Agent/skill | Tokens | Time |
|---|---|---|---|
| Design | general-purpose subagent (builder check of the spec) | ≈96k | ≈1.5m |
| Review | general-purpose subagent, opus (final whole-branch review) | ≈119k | ≈4.6m |

**Considered & dropped:**
- Python-only normalisation over all candidates: ≈0.3 s per step-5 save locally, growing linearly.
- SQL-only normalisation: entity handling is fragile.
- `[:space:][:punct:]` skeleton: it can be stricter than the Python comparison (locale, entity letters).

**Follow-ups:**
- Raise `wjs-submission >=` in wjs-profile `setup.cfg` to the release that contains this fix before merging the wjs-profile MR.
- Run `EXPLAIN ANALYZE` of the matching on a production-size copy (locally ≈0.04 s on 4.4k articles).
- Raw `<…>` in arXiv API text is read as a tag (deferred minor).
- Old-style arXiv ids lose their archive in `fetch_arxiv_metadata` (out of scope).
- Publish the issue comment and the Submissions2025/Requirements wiki update (drafted).
- Run the functional test steps on a test environment.

**Refs:**
- wjs/specs#2973, #1809, #2940.
- Spec `artifacts/specs/2026-11-19-unique-check-not-suitable-design.md`.
- Plan `artifacts/plans/2026-11-19-unique-check-not-suitable.md`.
- e2e: skipped (backend-only change; Playwright set to skip for this flow).
- Eval: 78% — artifacts/evaluations/2026-11-19-unique-check-not-suitable.md
