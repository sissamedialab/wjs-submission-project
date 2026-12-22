# Changelog

## [2.1.18] - 2026-12-22

- [specs#3534: Submission step 5 blanks the article rights (and resets the licence to the journal default)](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/3534) — fix(submission): keep article rights and licence when saving step 5 (!212)

## [2.1.17] - 2026-12-21

- [specs#2728: As a user i want to know exactly which fields must be populated to pass validation](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/2728) — Register whitelisted correspondence authors in the advanced admin (!201)
- [specs#3568: Verify if detect_required.js works well for cover letter on revisions](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/3568) — fix(step1): ignore the previous version's cover letter in revisions (!211)

## [2.1.16] - 2026-12-16

- [specs#3502: Revision: duplicate pk on RevisionSubmissionArticleFunding when adding a funding or reopening the revision](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/3502) — fix(revision): reset revision fundings on start instead of copying the source pk (!203)
- [specs#3503: Step 7 funding edit/delete views don't check the funding belongs to the article](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/3503) — fix(revision): reset revision fundings on start instead of copying the source pk (!203)
- [specs#3428: Render copyright and licence in TeX](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/3428) — feat(events): raise ON_ACCESS_MODE_APPLIED when the access mode is applied (!209)

## [2.1.15] - 2026-12-14

- [specs#3478: IntegrityError on step8: NULL country/funding_statement in RevisionSubmissionArticleFunding crashes revision submission](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/3478) — fix(funding): require the funding country and forbid NULL on revision fundings (!205)
- [specs#3463: Investigate missing country in fundings](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/3463) — fix(funding): require the funding country and forbid NULL on revision fundings (!205)
- [specs#3547: TeX fundings sync must not save fundings without a country](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/3547) — fix(funding): require the funding country and forbid NULL on revision fundings (!205)
- [wjs-help#237: JCAP_8063 - system error submitting revision](https://gitlab.sissamedialab.it/wjs/wjs-help/-/work_items/237) — fix(funding): require the funding country and forbid NULL on revision fundings (!205)
- [specs#3548: missing country in fundings](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/3548) — fix(funding): require the funding country and forbid NULL on revision fundings (!205)
- [specs#2973: Block new submission of Not Suitable manuscripts](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/2973) — fix(unique-check): match arXiv ids regardless of version and normalised title/abstract (!198)
- [specs#2940: Verify unique_check code coherence between wjs-profile and wjs-submission](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/2940) — fix(unique-check): match arXiv ids regardless of version and normalised title/abstract (!198)

## [2.1.14] - 2026-12-07

- [specs#3292: Sometimes author's affiliations are hidden from article page](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/3292) — fix: refresh author affiliations from profiles and copy them to corrections (!207)
- [specs#3523: Allow deployment to T envs even if tests fail](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/3523) — ci: allow deploy to T1-T5 even if tests fail (!208)

## [2.1.13] - 2026-12-03

- [specs#3452: Enhance arxiv error messages](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/3452) — fix(arxiv): return 4xx/502 instead of 500 for expected arXiv validation errors (!204)
- No linked issue — docs(version-control): require rebase-merge and a green pipeline before merging (!202)

## [2.1.12] - 2026-11-30

- [specs#3482: Change "View only with Action Required" in wjs-review lists to a django-filter backend filter](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/3482) — docs: prefer queryset methods for queryset filter helpers (!199)
- [specs#3452: Enhance arxiv error messages](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/3452) — fix(arxiv): log arXiv validation errors with context and cause (!200)

## [2.1.11] - 2026-11-25

- [specs#3392: Review eligibility of correspondence-author wrt to additional informations](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/3392) — docs(account_validation): describe how installing projects keep required-field paths to visible fields (!196)
- No linked issue — docs(rules): always use State: QA label and propose a main: issue (!197)
- [wjs-submission-project#34: Replace wjs-search-user with and open source alternative](https://gitlab.sissamedialab.it/wjs/wjs-submission-project/-/work_items/34) — docs: add rule on dependencies from wjs-profile-project and wjs-search-user (!193)
- [specs#3472: Replace wjs-search-user with and open source alternative](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/3472) — docs: add rule on dependencies from wjs-profile-project and wjs-search-user (!193)
- [specs#3353: uploading file in step 8 works not so well](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/3353) — fix(step8): keep the files table read-only after the conversion refresh (!195)

## [2.1.10] - 2026-11-17

- [specs#3329: Share filters between articlesubmission, article and articleworkflow](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/3329) — feat(advanced_admin): use shared article search on Article submissions (!192)
- [specs#3414: Same list columns on Articles, Article submissions and Article workflows advanced admin pages](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/3414) — feat(advanced_admin): use shared article search on Article submissions (!192)

## [2.1.9] - 2026-11-16

- [specs#3295: CAS/DAS should accept "other" as valid keyword](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/3295) — fix(migration): split 0026 into data copy + RemoveField to avoid pending-trigger-events on PG (!194)
- [specs#3332: Change textf for DAS/CAS?](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/3332) — Feature/issue 3295 cas das other (!191)
- [specs#3295: CAS/DAS should accept "other" as valid keyword](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/3295) — Feature/issue 3295 cas das other (!191)
- [specs#3233: Internal Server Error: /plugins/wjs-submission/submission/4351/8/](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/3233) — fix(step8): serialize step-8 submissions to prevent double submits (!190)
- [specs#3330: Review design of additional submission fields](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/3330) — feat(submission): show required labels and field help text instead of placeholders (!187)
- [specs#2728: As a user i want to know exactly which fields must be populated to pass validation](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/2728) — Step 4: list missing profile fields, driven by a per-journal required-fields dict (!178)

## [2.1.8] - 2026-11-05

- [specs#3198: Problems in advanced admin](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/3198) — fix(advanced_admin): search article submissions by article title and pk (!185)
- [specs#3329: Share filters between articlesubmission, article and articleworkflow](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/3329) — fix(advanced_admin): search article submissions by article title and pk (!185)

## [2.1.7] - 2026-10-30

- No linked issue — fix: fix correction init error template (!188)
- [specs#3352: upgrade msgpack to 1.2.3](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/3352) — upgrade msgpack to 1.2.3 (!189)

## [2.1.6] - 2026-10-29

- [specs#3280: Step 3 keyword validators never reject invalid selections](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/3280) — fix(step3): validate keyword count for journals without hierarchical keywords (!186)
- [specs#3205: 25.9 feedback general tests JCAP](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/3205) — fix(step1): require the cover letter in revisions whatever the journal setting (!175)
- [specs#3205: 25.9 feedback general tests JCAP](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/3205) — fix: remove check in template hiding cover letter file from detect required (!171)
- [wjs-help#193: Revision: do not skip step](https://gitlab.sissamedialab.it/wjs/wjs-help/-/work_items/193) — fix(revision): make revision steps available only after the previous one is saved (!184)
- [wjs-help#190: revision submission errror (dev - 4220)](https://gitlab.sissamedialab.it/wjs/wjs-help/-/work_items/190) — fix(revision): make revision steps available only after the previous one is saved (!184)
- [specs#3258: Improve rendering of required fields in form](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/3258) — Rename "Use of AI" field to "Artificial Intelligence" and bold "Required" help text (!177)
- [specs#3330: Review design of additional submission fields](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/3330) — Rename "Use of AI" field to "Artificial Intelligence" and bold "Required" help text (!177)
- [specs#3204: Add support for free to read access mode](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/3204) — feat(correction): free to read errata/addenda and a single access mode / licence / rights policy (!167)
- [specs#3248: Access should not be changed if corresponding author and affiliation are not changed](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/3248) — feat(correction): free to read errata/addenda and a single access mode / licence / rights policy (!167)
- [specs#3195: Errata / Addenda access mode special requirement](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/3195) — feat(correction): free to read errata/addenda and a single access mode / licence / rights policy (!167)
- [specs#3280: Step 3 keyword validators never reject invalid selections](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/3280) — fix(step3): enforce the per-journal keyword validators (!173)

## [2.1.5] - 2026-10-21

- [wjs-help#219: Validate ArXiv ID broken - Sumbission process](https://gitlab.sissamedialab.it/wjs/wjs-help/-/work_items/219) — fix(arxiv): import defusedxml.ElementTree explicitly (!181)

## [2.1.4] - 2026-10-21

- [specs#3270: Math is not rendered in abstract](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/3270) — fix(step8): render mathjax on the abstract summary (!176)
- [specs#3131: As EO I want imported papers to have affiliation](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/3131) — feat: let the EO set the paper affiliation in the advanced admin (!170)

## [2.1.3] - 2026-10-08

- [specs#3208: Internal Server Error: /plugins/wjs-submission/submission/4242/8/](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/3208) — fix(step8): redirect to step 7 when the access mode is not known (!168)
- [specs#3169: missing access mode added by import after upgrade to 2.1](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/3169) — fix(step8): redirect to step 7 when the access mode is not known (!168)
- [specs#3242: Remove the dependency of wjs-submission on wjs-profile-project code](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/3242) — fix(step8): redirect to step 7 when the access mode is not known (!168)
- [specs#3212: Errata / Addenda should have arXiv category on article page](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/3212) — fix: copy arXiv category to errata and addenda (!166)
- [specs#3179: Improve Collaboration advanced admin](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/3179) — Fix collaborations advanced admin (!165)

## [2.1.2] - 2026-09-29

- [specs#3201: Internal Server Error: /admin/wjs_submission/articlesubmission/](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/3201) — fix: use exact lookup for article_id in admin search_fields (!162)
- chore: bump wjs-themes
- [specs#3171: 18.9: feedback errata/addenda](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/3171) — fix: fix errata workflow (!159)
- [specs#2873: Submit erratum / addendum](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/2873) — fix: fix errata workflow (!159)
- [specs#2873: Submit erratum / addendum](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/2873) — feat: adapt labels to submission of erratum/addendum (!156)
- [specs#2873: Submit erratum / addendum](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/2873) — feat: erratum addendum (part 1/2) (!120)
- [specs#3099: Test erratum / addendum](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/3099) — feat: erratum addendum (part 1/2) (!120)
- [specs#3056: Integrate hydra in erratum / addenda submission](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/3056) — feat: erratum addendum (part 1/2) (!120)
- [specs#3053: Respect Keyword.deactivated filter in submission](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/3053) — fix(keywords): respect Keyword.deactivated when offering keywords (!161)

## [2.1.1] - 2026-09-23

- fix: fix accessibily issue
- [specs#2981: Investigate possible bugs in submission and revision-submission related to cover-letter file](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/2981) — fix(submission): stop orphaning/recreating the step1 cover-letter file on resubmit (!157)
- [specs#2983: Quality of life admin improvementrs](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/2983) — Feat: advanced admin (!152)
- [specs#2984: As EO I want to create new files](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/2984) — Feat: advanced admin (!152)
- [specs#3162: 17.9: 2nd Feedback JCAP & other journals' whole flow with Django 5.2](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/3162) — Fix: set creator on Collaboration created in step4 (!158)
- [specs#2808: Drop JCOM-theme](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/2808) — chore: drop dead BOOTSTRAP5 setting referencing JCOM-theme (!160)

## [2.1.0] - 2026-09-16

- [specs#2595: Migrate to Django 5.2](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/2595) — Django 5.2 migration (!151)
- [specs#3155: Deploy to production](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/3155) — Feature: change_article_license_rights management command (!142)
- [specs#2892: Align JCOM/JCOMAL license/rights fields for article from old submission](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/2892) — Feature: change_article_license_rights management command (!142)
- [specs#3042: Drop key "affiliation" from revisionstorage.data and favor "affiliation_pk"](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/3042) — fix: correspondence author, affiliation and access-mode consistency in submission/revision steps 4, 7 and 8 (!128)
- [specs#3076: Submission - Revise metadata change specifications](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/3076) — fix: correspondence author, affiliation and access-mode consistency in submission/revision steps 4, 7 and 8 (!128)
- [specs#3083: 28.8 feedback - JCAP (and other journals) entire flow](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/3083) — fix: correspondence author, affiliation and access-mode consistency in submission/revision steps 4, 7 and 8 (!128)
- [wjs-help#190: revision submission errror (dev - 4220)](https://gitlab.sissamedialab.it/wjs/wjs-help/-/work_items/190) — fix: correspondence author, affiliation and access-mode consistency in submission/revision steps 4, 7 and 8 (!128)
- [specs#2782: Check Open Access Mode behaviour](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/2782) — fix: correspondence author, affiliation and access-mode consistency in submission/revision steps 4, 7 and 8 (!128)
- [specs#3074: Investigate "submission_requirements NOT set"](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/3074) — fix: correspondence author, affiliation and access-mode consistency in submission/revision steps 4, 7 and 8 (!128)
- [specs#2729: Inconsistency in information update in step 8](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/2729) — fix: correspondence author, affiliation and access-mode consistency in submission/revision steps 4, 7 and 8 (!128)
- [specs#3097: Test Django 5.2](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/3097) — fix: correspondence author, affiliation and access-mode consistency in submission/revision steps 4, 7 and 8 (!128)
- [specs#3113: Verify that no Article has an "arXiv" DOI](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/3113) — fix: correspondence author, affiliation and access-mode consistency in submission/revision steps 4, 7 and 8 (!128)
- [specs#3119: Investigate missing "ControlledAffiliation" in step8](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/3119) — fix: correspondence author, affiliation and access-mode consistency in submission/revision steps 4, 7 and 8 (!128)
- [specs#3118: Investigate failed revision submission - step4 affiliation.pk](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/3118) — fix: correspondence author, affiliation and access-mode consistency in submission/revision steps 4, 7 and 8 (!128)
- [specs#2979: 31 Jul feedback - Test JCAP whole review flow](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/2979) — fix: correspondence author, affiliation and access-mode consistency in submission/revision steps 4, 7 and 8 (!128)
- [specs#3083: 28.8 feedback - JCAP (and other journals) entire flow](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/3083) — fix: ensure special request updated it's not overwritten when editing step 7 (!153)
- No linked issue — Convert submission navigation markup to semantic ol/li (!155)
- [specs#3145: Ensure that corr.au without affiliation in JCOM can still submit/revision-submit](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/3145) — Do not assume affiliation exists (!154)

## [2.0.19] - 2026-09-09

- [specs#2971: Analyse how to sync collaboration between tex and db](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/2971) — Adapt Collaboration to tabellone (!147)

## [2.0.18] - 2026-09-09

- [specs#3054: Allow to modify access mode from advanced admin](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/3054) — feat: allow editing access mode (!148)
- [specs#2918: JCAP corresponding author's required information](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/2918) — refactor(account_validation): move jcom/jcap validators to wjs.jcom_profile (!150)
- [wjs-submission-project#30: Verify that wjs-submission does not depend from wjs-profile](https://gitlab.sissamedialab.it/wjs/wjs-submission-project/-/work_items/30) — refactor(account_validation): move jcom/jcap validators to wjs.jcom_profile (!150)

## [2.0.17] - 2026-08-26

- [wjs-help#205: JCOM_3682 - revision submission problem (step 7 - access)](https://gitlab.sissamedialab.it/wjs/wjs-help/-/work_items/205) — fix: fix inconsistencies in step 8 (!149)
- [specs#2042: JCAP / JHEP Submissions tests](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/2042) — fix: fix inconsistencies in step 8 (!149)
- [specs#2979: 31 Jul feedback - Test JCAP whole review flow](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/2979) — fix: fix inconsistencies in step 8 (!149)
- [specs#2977: 31 Jul feedback: JCAP settings and reminders for go-live](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/2977) — fix: fix inconsistencies in step 8 (!149)
- [wjs-submission-project#31: Always add "article_data" to the context as a dictionary or as an instance in submission step-8](https://gitlab.sissamedialab.it/wjs/wjs-submission-project/-/work_items/31) — fix: fix inconsistencies in step 8 (!149)

## [2.0.16] - 2026-08-24

- [specs#2846: Investigate missing access mode in step-8](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/2846) — fix: ensure missing step 7 does not break step8 (!133)
- [specs#2979: 31 Jul feedback - Test JCAP whole review flow](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/2979) — fix: ensure missing step 7 does not break step8 (!133)
- [specs#2042: JCAP / JHEP Submissions tests](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/2042) — fix: ensure disclaimer for access modes can be selected per journal (!132)
- [specs#2979: 31 Jul feedback - Test JCAP whole review flow](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/2979) — fix: ensure disclaimer for access modes can be selected per journal (!132)
- No linked issue — Fix: improve error reporting for keyword / arxiv errors (!135)
- [specs#2042: JCAP / JHEP Submissions tests](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/2042) — fix: fix typo (!130)

## [2.0.15] - 2026-08-14

- [specs#2879: Integrate hydra in wjs](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/2879) — Relax dependencies (!145)

## [2.0.14] - 2026-08-12

- [specs#2784: Revisione accessibilità](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/2784) — Bump dependencies (!144)

## [2.0.13] - 2026-08-12

- [wjs-profile-project#204: As developer I want to investigate why pytest 8.4 breaks our tests setup](https://gitlab.sissamedialab.it/wjs/wjs-profile-project/-/work_items/204) — chore(deps): bump pytest to 9.x, keep pytest-django capped below 4.13 (!139)
- [specs#3017: Ensure that step 2 (issue selection) fills primary_issue slot also](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/3017) — Actually assign the projected issue to the article (!141)
- [wjs-help#201: JCOMAL_4314 - wrong issue assignation](https://gitlab.sissamedialab.it/wjs/wjs-help/-/work_items/201) — Actually assign the projected issue to the article (!141)
- [wjs-submission-project#30: Verify that wjs-submission does not depend from wjs-profile](https://gitlab.sissamedialab.it/wjs/wjs-submission-project/-/work_items/30) — Actually assign the projected issue to the article (!141)
- [specs#3033: Verify that wjs-submission does not depend from wjs-profile](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/3033) — Actually assign the projected issue to the article (!141)
- No linked issue — bugfix: fix das_display (!143)
- No linked issue — feat(a11y): add a11y review fixes (!110)
- No linked issue — docs: onboard Claude Code and align MR conventions with GitLab workflow (!140)

## [2.0.12] - 2026-08-06

- [wjs-profile-project#204: As developer I want to investigate why pytest 8.4 breaks our tests setup](https://gitlab.sissamedialab.it/wjs/wjs-profile-project/-/work_items/204) — chore: pin pytest / pytest-django (!136)
- [specs#2042: JCAP / JHEP Submissions tests](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/2042) — fix: load article from kwargs instead of request.POST in DeleteFundingView (!131)
- [specs#2943: Internal Server Error: submission/4252/delete-funding/](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/2943) — fix: load article from kwargs instead of request.POST in DeleteFundingView (!131)
- [wjs-submission-project#29: a new submission that I made did not have the A.section set](https://gitlab.sissamedialab.it/wjs/wjs-submission-project/-/work_items/29) — fix: load article from kwargs instead of request.POST in DeleteFundingView (!131)

## [2.0.11] - 2026-07-30

- [specs#2942: ensure submission step is not bumped if form validation fails](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/2942) — Fix JCAP submission issues (!122)
- [specs#2042: JCAP / JHEP Submissions tests](https://gitlab.sissamedialab.it/wjs/specs/-/work_items/2042) — Fix JCAP submission issues (!122)
- Bump - Release 2.0.10.dev1
