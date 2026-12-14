## 2026-12-03 — Funding country required, no NULL on revision fundings
**What:** The step 7 funding forms (submission and revision) now require the country; on edit an empty country stays editable so the author can fill it in. `RevisionSubmissionArticleFunding.country`/`.funding_statement` are NOT NULL with default `""` (migrations 0029 data, 0030 schema). A rejected edit keeps `funding_pk` so fixing it does not create a duplicate funding (specs#3463).
**Why:** Fundings without a country reached Crossref/production; a NULL country or statement on a revision funding crashed the step 8 copy into `SubmissionArticleFunding` (IntegrityError, specs#3478). The NULL came from the ModelForm CharField with `null=True` (empty value `None`).
**Decisions:**
- Requirement lives in the form, not the model: the typesetter's TeX sync (wjs-profile `SyncFundingsForm`) deliberately stores `country=""`, so `SubmissionArticleFunding.country` keeps `blank=True` and no CheckConstraint was added.
- Data and schema migrations split: an UPDATE followed by ALTER TABLE in one transaction fails on Postgres with "pending trigger events" (same gotcha as 0026, specs#3295). Verified forward/back/forward on the local DB.
- Hand-written migrations only: `makemigrations` also proposes a pre-existing `CollaborationProxy` drift from wjs-develop (b9c2e52), left out.
- Final review Important (rejected edit lost `funding_pk` → duplicate on next save) fixed with TDD in `FundingTableRenderingMixin`.
- Playwright ad hoc check passed 4/4 (empty country editable; blank rejected, same funding kept, saved without duplicate; filled country read-only; typeahead GET without country shows the required error). Locally JCOM has funding disabled, so the flag was switched on for the check and reverted. Web quality audit skipped (user choice). Gotcha: the Janeway session cookie is `JANEWAYSESSID` (cache backend, Redis db 2) and must be added through the browser context, since an HttpOnly cookie from the server shadows one set via `document.cookie`.
**Agent usage:**

| Stage | Agent/skill | Tokens | Time |
|---|---|---|---|
| Design | superpowers:brainstorming (inline) | not measured | — |
| Design | superpowers:writing-plans (inline) | not measured | — |
| Implementation | superpowers:executing-plans (native, TDD) | not measured | — |
| Review | final reviewer subagent (opus) | ≈96k | ≈2m |

**Considered & dropped:** Approach B (only make the model NOT NULL, leave the country optional) — does not fix missing countries in Crossref/production. A CheckConstraint on country — would break the TeX sync and existing `""` rows.
**Follow-ups:**
- An existing whitespace-only country is read-only and cannot be fixed (compare `country.strip()`).
- Rolling deploy: old processes may still write NULL after 0030 until they restart.
- No step 8 regression test (copy site is in wjs-profile-project) and no migration test (tests skip migrations); the typeahead test covers only the submission URL.
**Refs:** specs#3463, specs#3478; spec `artifacts/specs/2026-12-01-funding-country-required-design.md`; plan `artifacts/plans/2026-12-01-funding-country-required.md`. Eval: 76% — artifacts/evaluations/2026-12-03-funding-country-required.md
