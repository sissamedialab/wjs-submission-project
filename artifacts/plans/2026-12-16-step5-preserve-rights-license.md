# Step 5 never changes article rights or licence — Implementation Plan

- **Branch:** `bugfix/issue-3534-step5-preserve-rights-license`
- **Flow level:** default

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Saving submission step 5 leaves `Article.rights` and `Article.license` unchanged for every
submission (wjs/specs#3534).

**Architecture:** `SubmissionStep5Form` removes `license`/`rights` from its fields and captures the
instance values for every submission (today only for corrections), and writes them back after
`super().save()` so Janeway's `SubmissionConfiguration.handle_defaults()` cannot reset the licence.
`RevisionStep5Form` inherits the `__init__` change; its `save()` already writes only to `RevisionStorage`.

**Tech Stack:** Django 5.2, Janeway `submission.forms.ArticleInfo`, pytest / pytest-django.

**Spec:** `artifacts/specs/2026-12-16-step5-preserve-rights-license-design.md`

## Global Constraints

- Change only `wjs/plugins/wjs_submission/step5/forms.py` and `tests/test_forms.py`.
- Section restore stays correction-only.
- Tests run from `janeway/src`: `pytest ../../wjs-submission-project/tests/test_forms.py -k step5`.

## Review Focus

- Journal with `submissionconfiguration.license = True`: the hidden licence must not make step 5 invalid
  nor be changed → covered by the `licence_enabled` parametrization in Task 1.
- Article with `rights_override=True` and custom rights (wjapp import / EO edit): unchanged → the form
  does not read the override, so the non-correction case with custom rights covers it; Task 1 sets
  `rights_override=True` on the submission data in the non-correction case.
- Revision step 5: article row unchanged in DB → Task 1 revision test.
- POST that maliciously includes `license`/`rights`: ignored → Task 1 sends `"license": ""`, `"rights": ""`.

---

### Task 1: Preserve licence and rights in step 5 for every submission

**Files:**
- Modify: `wjs/plugins/wjs_submission/step5/forms.py:34-45` (`__init__`), `:118-127` (`save`)
- Test: `tests/test_forms.py` (replace `test_step5_form_correction_preserves_license_and_rights`, ~line 821)

**Interfaces:**
- Consumes: fixtures `journal`, `install_plugins`, `article`, `fake_request` (tests/conftest.py).
- Produces: none (no public signature changes).

- [ ] **Step 1: Write the failing tests**

Rename and parametrize the existing correction test:

```python
@pytest.mark.parametrize("is_correction", [True, False])
@pytest.mark.parametrize("licence_enabled", [True, False])
@pytest.mark.django_db
def test_step5_form_preserves_license_and_rights(
    journal, install_plugins, article, fake_request, is_correction: bool, licence_enabled: bool
):
    """Step 5 never changes license and rights, not even through the journal default licence."""
    # setup: default_licence ≠ article licence; journal.submissionconfiguration.license = licence_enabled;
    # article.rights = "original rights"; if not is_correction:
    #     article.submission_data.rights_override = True (and license_override); save.
    # data: title, abstract, language, "license": "", "rights": ""
    form = SubmissionStep5Form(data=..., journal=journal, instance=article, step=5, is_correction=is_correction)
    assert "license" not in form.fields
    assert "rights" not in form.fields
    assert form.is_valid(), form.errors
    form.save(request=fake_request)
    article.refresh_from_db()
    assert article.license == licence
    assert article.rights == "original rights"
```

Add the revision guard:

```python
@pytest.mark.django_db
def test_revision_step5_form_does_not_touch_license_and_rights(journal, install_plugins, article, fake_request):
    """A revision step 5 writes to the revision storage only: article license and rights are unchanged."""
    # article.license = licence, article.rights = "original rights"; RevisionStorage.objects.create(article=article)
    form = RevisionStep5Form(data={title, abstract}, journal=journal, instance=article, step=5)
    assert "rights" not in form.fields and "license" not in form.fields
    assert form.is_valid(), form.errors
    form.save(request=fake_request)
    assert form.instance.rights == "original rights"  # in-memory instance not blanked by construct_instance
    article.refresh_from_db()
    assert (article.license, article.rights) == (licence, "original rights")
```

Import `RevisionStep5Form` next to `SubmissionStep5Form`. If `article.submission_data` does not exist on the
fixture, create the `ArticleSubmission` as other tests in the file do.

- [ ] **Step 2: Run tests to verify they fail**

Run (from `janeway/src`): `pytest ../../wjs-submission-project/tests/test_forms.py -k "step5_form_preserves or revision_step5_form" -v`
Expected: `is_correction=False` cases FAIL (`"rights" in form.fields` / rights `''`); correction cases PASS;
revision test FAILS on the `fields` assertion.

- [ ] **Step 3: Implement in `SubmissionStep5Form`**

- `__init__`: move the `license`/`rights` pop and the `self._license` / `self._rights` capture out of
  `if self._is_correction:` so they run for every submission; update the comment (access mode, correction
  setup or EO set them, never step 5).
- `save()`: restore `license`/`rights` with `save(update_fields=["license", "rights"])` unconditionally
  (drop the `if self._is_correction` guard, keep it for section).

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest ../../wjs-submission-project/tests/test_forms.py -k step5 -v` → all PASS.
Then the full repo suite: `pytest --create-db -n7 ../../wjs-submission-project` → no new failures.

- [ ] **Step 5: Commit** (only if the per-change cadence is chosen at C2)

```bash
git add wjs/plugins/wjs_submission/step5/forms.py tests/test_forms.py
git commit -m "fix(submission): keep article rights and licence when saving step 5"
```
