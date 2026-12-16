from collections.abc import Callable
from unittest.mock import patch

import pytest
from core.models import Account
from django.conf import settings
from django.contrib.messages import get_messages
from django.http import HttpResponse
from django.template.loader import render_to_string
from django.test import Client
from django.urls import reverse
from django.utils import timezone
from journal.models import Journal
from plugins.wjs_submission.models import (
    AccessMode,
    ArticleCollaboration,
    ArticleSubmission,
    Collaboration,
    RevisionStorage,
)
from plugins.wjs_submission.revision.logic import SetupRevisionStorageFull, SetupRevisionStorageMetadata
from plugins.wjs_submission.settings import (
    DEFAULT_CORRESPONDENCE_AUTHOR_REQUIRED_FIELDS,
    DEFAULT_CORRESPONDENCE_AUTHOR_VALIDATION_FUNCTION,
)
from plugins.wjs_submission.step1 import SubmissionStep1View
from plugins.wjs_submission.step4.views import SubmissionStep4View
from plugins.wjs_submission.step6 import SubmissionStep6View
from plugins.wjs_submission.step8.views import SubmissionStep8View
from plugins.wjs_submission.views import SubmissionLastStepRedirectView
from plugins.wjs_submission.workflow import STEPS
from submission.models import (
    STAGE_UNDER_REVISION,
    Article,
    FrozenAuthor,
    Keyword,
    KeywordArticle,
    KeywordGroup,
    Licence,
    SubmissionConfiguration,
)
from utils.setting_handler import save_setting

from .conftest import _journal_factory, _user
from .test_step1_resubmission import _create_real_file


@pytest.mark.parametrize("same_journal", [True, False])
@pytest.mark.django_db
def test_journal_check_step_1(
    journal: Journal, install_plugins: Callable, article: Article, fake_request, same_journal: bool
):
    """
    Queryset filter articles by current journal.

    :param journal: An instance of the Journal object that represents the context for
        evaluating step states.
    :type journal: Journal
    :param install_plugins: A callable function to set up required plugins for the journal test.
    :type install_plugins: Callable
    :param article: Submitted article
    :type article: Article
    :param fake_request: Mock request
    :type fake_request: HttpRequest
    :param same_journal: If the article is submitted to the same journal as the one in the queryset
    :type same_journal: bool
    """
    if not same_journal:
        journal2 = _journal_factory("MIJ", journal.press, domain="testserver2.org")
        article.journal = journal2
        article.save()

    fake_request.user = article.owner
    view_obj = SubmissionStep1View()
    view_obj.kwargs = {"article_id": article.pk}
    view_obj.request = fake_request
    if not same_journal:
        assert not view_obj.get_queryset().exists()
    else:
        assert view_obj.get_queryset().exists()


@pytest.mark.parametrize("skip", [True, False])
@pytest.mark.django_db
def test_submission_context_step_1(
    journal: Journal,
    install_plugins: Callable,
    article: Article,
    fake_request,
    skip: bool,
):
    """
    View context data for step 1 include the step, the steps states and the article.

    :param journal: An instance of the Journal object that represents the context for
        evaluating step states.
    :type journal: Journal
    :param install_plugins: A callable function to set up required plugins for the journal test.
    :type install_plugins: Callable
    :param article: Submitted article
    :type article: Article
    :param fake_request: Mock request
    :type fake_request: HttpRequest
    """
    view_obj = SubmissionStep1View()
    view_obj.kwargs = {"article_id": article.pk}
    view_obj.object = article
    view_obj.request = fake_request
    context = view_obj.get_context_data()
    assert context["article"] == article
    assert context["step"] == STEPS.get(1)
    assert context["steps"] == context["step"].get_steps_states(journal, article)
    for index in STEPS:
        func = context["steps"][index].step.check_function
        expected = True if func is None else func(journal)
        assert context["steps"][index].state is expected


@pytest.mark.parametrize(
    "step_number,skip",  # noqa: PT006
    [
        (1, True),
        (1, False),
        (2, True),
        (2, False),
        (3, True),
        (3, False),
        (4, True),
        (4, False),
        (5, True),
        (5, False),
        (6, True),
        (6, False),
        (7, True),
        (7, False),
        (8, True),
        (8, False),
    ],
)
@pytest.mark.django_db
def test_submission_step_skip(
    journal: Journal,
    install_plugins: Callable,
    article: Article,
    fake_request,
    step_number: int,
    skip: bool,
):
    """
    View context data for step 1 include the step, the steps states and the article.

    :param journal: An instance of the Journal object that represents the context for
        evaluating step states.
    :type journal: Journal
    :param install_plugins: A callable function to set up required plugins for the journal test.
    :type install_plugins: Callable
    :param article: Submitted article
    :type article: Article
    :param fake_request: Mock request
    :type fake_request: HttpRequest
    :param step_number: Number of the step to be tested
    :type step_number: int
    :param skip: step is not active
    :type skip: bool
    """
    step = STEPS.get(step_number)
    fake_request.user = article.owner
    with patch.object(step, "check_function", return_value=not skip):
        view_obj = SubmissionStep1View()
        view_obj.kwargs = {"article_id": article.pk}
        view_obj.object = article
        view_obj.request = fake_request
        view_obj.step = step_number
        response = view_obj.get(fake_request, article_id=article.pk)
        if skip:
            # as the step is skipped, the view will redirect to the next step, in case the current step is the last one
            # it's redirected to the (temporary) step 0
            next_step_number = (step_number + 1) % 9
            assert response.status_code == 302
            assert response.headers.get("Location") == reverse(
                f"wjs_submission_{next_step_number}",
                kwargs={"article_id": article.pk},
            )
        else:
            assert response.status_code == 200


@pytest.mark.parametrize(
    "step_number",
    [
        1,
        2,
        3,
        4,
        5,
        6,
        7,
        8,
    ],
)
@pytest.mark.django_db
def test_submission_first_incomplete_step(
    journal: Journal,
    install_plugins: Callable,
    article: Article,
    fake_request,
    step_number: int,
):
    """

    SubmissionLastStepRedirectView redirect to the first incomplete step for the article.

    :param journal: An instance of the Journal object that represents the context for
        evaluating step states.
    :type journal: Journal
    :param install_plugins: A callable function to set up required plugins for the journal test.
    :type install_plugins: Callable
    :param article: Submitted article
    :type article: Article
    :param fake_request: Mock request
    :type fake_request: HttpRequest
    :param step_number: Number of the step to be tested
    :type step_number: int
    """
    fake_request.user = article.owner
    article.current_step = step_number
    article.save()
    view_obj = SubmissionLastStepRedirectView()
    view_obj.kwargs = {"article_id": article.pk}
    view_obj.object = article
    view_obj.request = fake_request
    response = view_obj.get(fake_request, article_id=article.pk)
    next_step_number = (step_number + 1) % 9
    assert response.status_code == 302
    assert response.headers.get("Location") == reverse(
        f"wjs_submission_{next_step_number}",
        kwargs={"article_id": article.pk},
    )


@pytest.mark.parametrize("authenticate", [True, False])
@pytest.mark.django_db
def test_submission_auth_only(
    client: Client, journal: Journal, install_plugins: Callable, user: Account, fake_request, authenticate: bool
):
    """
    Submittion views are only accessible to authenticated users.

    :param client: A test client instance
    :type client: Client
    :param journal: An instance of the Journal object that represents the context for
        evaluating step states.
    :type journal: Journal
    :param install_plugins: A callable function to set up required plugins for the journal test.
    :type install_plugins: Callable
    :param fake_request: Mock request
    :type fake_request: HttpRequest]
    :param authenticate: If the user should be authenticated or not
    :type authenticate: bool
    """
    if authenticate:
        client.force_login(user)
        fake_request.user = user
    response = client.get(reverse("wjs_submission_1"))
    if authenticate:
        assert response.status_code == 200
    else:
        assert response.status_code == 302


@pytest.mark.parametrize("is_author", [True, False])
@pytest.mark.django_db
def test_submission_author_only(
    client: Client, article: Article, install_plugins: Callable, user: Account, fake_request, is_author: bool
):
    """
    Submission views are only accessible to authenticated users.

    :param client: A test client instance
    :type client: Client
    :param article: An instance of the article object.
    :type article: Article
    :param install_plugins: A callable function to set up required plugins for the journal test.
    :type install_plugins: Callable
    :param fake_request: Mock request
    :type fake_request: HttpRequest]
    :param is_author: If the user is the article author or a different user
    :type is_author: bool
    """
    if is_author:
        client.force_login(article.owner)
    else:
        client.force_login(user)
    response = client.get(reverse("wjs_submission_1", kwargs={"article_id": article.pk}))
    if is_author:
        assert response.status_code == 200
    else:
        assert response.status_code == 404


@pytest.mark.parametrize("comments_to_the_editor", [True, False])
@pytest.mark.django_db
def test_revision_step1_existing_cover_letter_field_has_an_id(
    article: Article, install_plugins: Callable, comments_to_the_editor: bool
):
    """
    The hidden field marking an uploaded cover letter has an id, whatever the journal setting.

    The required fields checklist stores the id of every required field and later looks it up: without an id the
    browser logs "Empty string passed to getElementById()".
    """
    article.journal.submissionconfiguration.comments_to_the_editor = comments_to_the_editor
    article.journal.submissionconfiguration.save()
    cover_letter = _create_real_file(article, article.owner, filename="cover.pdf", content=b"cover letter")
    RevisionStorage.objects.create(
        article=article,
        revision_flow_type=RevisionStorage.RevisionFlowType.FULL,
        data={"cover_letter_file": cover_letter.pk},
    )
    # Only the fragment holding the hidden field is rendered: the whole page needs URLs of other plugins
    html = render_to_string(
        "wjs_submission/step1/includes/existing_cover_letter.html",
        {"article": article, "journal": article.journal, "is_revision": True},
    )

    hidden = _existing_cover_letter_inputs(html)
    assert len(hidden) == 1, "the hidden field is rendered when the revision already has a cover letter file"
    assert 'id="id_cover_letter_file_existing"' in hidden[0], hidden[0]


def _existing_cover_letter_inputs(html: str) -> list[str]:
    """Return the lines of the rendered HTML holding the hidden "existing cover letter" input."""
    return [line for line in html.splitlines() if 'type="hidden"' in line and 'name="cover_letter_file"' in line]


@pytest.mark.parametrize(
    "revision_flow_type",
    [RevisionStorage.RevisionFlowType.FULL, RevisionStorage.RevisionFlowType.CONFIRM],
)
@pytest.mark.django_db
def test_revision_step1_ignores_the_previous_version_cover_letter(
    article: Article, install_plugins: Callable, revision_flow_type: str
):
    """
    During a revision, the cover letter of the previous version does not count as the revision's cover letter.

    detect_required.js looks up the first element named "cover_letter_file" to tell whether the cover letter
    requirement is met: rendering the hidden field for the previous version's file would mark the requirement as
    met (and enable the submit button) before the author has provided any cover letter for the revision.
    """
    previous_cover_letter = _create_real_file(article, article.owner, filename="previous.pdf", content=b"previous")
    article.submission_data.cover_letter_file = previous_cover_letter
    article.submission_data.save()
    RevisionStorage.objects.create(
        article=article,
        revision_flow_type=revision_flow_type,
        data={"cover_letter_file": None},
    )
    html = render_to_string(
        "wjs_submission/step1/includes/existing_cover_letter.html",
        {"article": article, "journal": article.journal, "is_revision": True},
    )

    assert _existing_cover_letter_inputs(html) == [], "the previous version's cover letter must not be rendered"


@pytest.mark.django_db
def test_revision_step1_renders_the_revision_cover_letter_not_the_previous_one(
    article: Article, install_plugins: Callable
):
    """When both exist, the hidden field holds the revision's cover letter, not the previous version's one."""
    previous_cover_letter = _create_real_file(article, article.owner, filename="previous.pdf", content=b"previous")
    article.submission_data.cover_letter_file = previous_cover_letter
    article.submission_data.save()
    revision_cover_letter = _create_real_file(article, article.owner, filename="revision.pdf", content=b"revision")
    RevisionStorage.objects.create(
        article=article,
        revision_flow_type=RevisionStorage.RevisionFlowType.FULL,
        data={"cover_letter_file": revision_cover_letter.pk},
    )
    html = render_to_string(
        "wjs_submission/step1/includes/existing_cover_letter.html",
        {"article": article, "journal": article.journal, "is_revision": True},
    )

    hidden = _existing_cover_letter_inputs(html)
    assert len(hidden) == 1, "exactly one hidden field must be rendered"
    assert f'value="{revision_cover_letter.pk}"' in hidden[0], hidden[0]


@pytest.mark.django_db
def test_submission_step1_renders_the_submission_cover_letter(article: Article, install_plugins: Callable):
    """Outside a revision, the hidden field holds the cover letter saved on the submission."""
    cover_letter = _create_real_file(article, article.owner, filename="cover.pdf", content=b"cover letter")
    article.submission_data.cover_letter_file = cover_letter
    article.submission_data.save()
    html = render_to_string(
        "wjs_submission/step1/includes/existing_cover_letter.html",
        {"article": article, "journal": article.journal, "is_revision": False},
    )

    hidden = _existing_cover_letter_inputs(html)
    assert len(hidden) == 1, "the hidden field is rendered when the submission has a cover letter file"
    assert f'value="{cover_letter.pk}"' in hidden[0], hidden[0]


@pytest.mark.parametrize("enabled", [True, False])
@pytest.mark.django_db
def test_submission_disabled(
    client: Client, article: Article, install_plugins: Callable, user: Account, fake_request, enabled: bool
):
    """
    Submission views are only accessible when submission is enabled.

    :param client: A test client instance
    :type client: Client
    :param article: An instance of the article object.
    :type article: Article
    :param install_plugins: A callable function to set up required plugins for the journal test.
    :type install_plugins: Callable
    :param fake_request: Mock request
    :type fake_request: HttpRequest]
    :param enabled: If the submission is enabled or not
    :type enabled: bool
    """
    save_setting("general", "disable_journal_submission", article.journal, not enabled)
    client.force_login(article.owner)
    response = client.get(reverse("wjs_submission_1", kwargs={"article_id": article.pk}))
    if enabled:
        assert response.status_code == 200
    else:
        assert response.status_code == 302
        assert response.headers.get("Location") == reverse("wjs_submission_closed")


@pytest.mark.parametrize(
    ("post_data", "expected_keywords", "expected_error"),
    [
        ({"keyword_1_weight": ["25"], "keyword_2_weight": ["100"]}, {1: 25, 2: 100}, None),
        ({"keyword_1_weight": ["123"]}, {}, "Corrupted weight data"),
        ({}, {}, "You must select between 1 and 3 keywords."),
        ({"keyword_x_weight": ["25"]}, {}, "Invalid keyword weight data"),
        ({"keyword_1_weight": ["abc"]}, {}, "Invalid keyword weight data"),
        ({"keyword_1_weight": ["25"], "keyword_2_weight": [""]}, {}, "Invalid keyword weight data"),
        ({"keyword_1_weight": ["25"], "alien": ["field"]}, {1: 25}, None),
    ],
)
@pytest.mark.django_db
def test_keyword_handling(hierarchical_keywords, client, article, post_data, expected_keywords, expected_error):
    settings.WJS_KEYWORD_WEIGHT_VALIDATORS = {
        "JQuant": ("plugins.wjs_submission.logic.always_pass",),
    }

    Keyword.objects.create(pk=1, word="keyword1", journal=article.journal)
    Keyword.objects.create(pk=2, word="keyword2", journal=article.journal)

    client.force_login(article.owner)
    url = reverse("wjs_submission_3", kwargs={"article_id": article.pk})

    if expected_error:
        response = client.post(url, {**post_data})
        assert response.status_code == 200
        assert not response.context_data["form"].is_valid()
        assert expected_error in response.context_data["form"].errors["__all__"][0]
        assert not KeywordArticle.objects.filter(article=article).exists()
    else:
        response = client.post(url, {**post_data})
        assert response.status_code == 302
        weights = {ka.keyword_id: ka.weight for ka in KeywordArticle.objects.filter(article=article)}
        assert weights == expected_keywords


@pytest.mark.django_db
def test_keyword_validator_rejects_selection_outside_journal_interval(hierarchical_keywords, client, article):
    """Step 3 rejects a JCOM selection with more keywords than the journal interval allows."""
    for i in range(1, 5):
        Keyword.objects.create(pk=i, word=f"kw{i}", journal=article.journal)
    post_data = {f"keyword_{i}_weight": ["50"] for i in range(1, 5)}

    client.force_login(article.owner)
    response = client.post(reverse("wjs_submission_3", kwargs={"article_id": article.pk}), post_data)

    assert response.status_code == 200, "the form is re-rendered"
    assert "You must select between 1 and 3 keywords." in response.context_data["form"].errors["__all__"][0], (
        "the journal validator error is shown"
    )
    assert not KeywordArticle.objects.filter(article=article).exists(), "no keyword is saved"


@pytest.mark.parametrize(
    ("keywords", "expected_error"),
    [
        ("one", None),
        ("one,two,three", None),
        ("", "You must select between 1 and 3 keywords."),
        ("one,two,three,four", "You must select between 1 and 3 keywords."),
    ],
)
@pytest.mark.django_db
def test_flat_journal_keyword_count_enforced(client, article, keywords, expected_error):
    """Step 3 enforces the journal keyword count without weights when keywords are not hierarchical."""
    assert not article.journal.submissionconfiguration.hierarchical_keywords, "the journal has flat keywords"

    client.force_login(article.owner)
    response = client.post(reverse("wjs_submission_3", kwargs={"article_id": article.pk}), {"keywords": keywords})

    if expected_error:
        assert response.status_code == 200, "the form is re-rendered"
        assert expected_error in response.context_data["form"].errors["__all__"][0], "the interval error is shown"
        assert not article.keywords.exists(), "the keyword save is rolled back"
    else:
        assert response.status_code == 302, "step 3 passes"
        assert article.keywords.count() == len(keywords.split(",")), "all the keywords are saved"


@pytest.mark.django_db
def test_flat_journal_resubmit_counts_new_selection(client, article):
    """Re-submitting step 3 on a flat journal validates the new selection, not the stored one."""
    client.force_login(article.owner)
    url = reverse("wjs_submission_3", kwargs={"article_id": article.pk})

    assert client.post(url, {"keywords": "one,two,three"}).status_code == 302, "first selection is valid"
    response = client.post(url, {"keywords": "one,two,three,four"})

    assert response.status_code == 200, "the oversized selection is rejected"
    assert article.keywords.count() == 3, "the previous selection is kept"


@pytest.mark.django_db
def test_context_contains_only_journal_keyword_groups(hierarchical_keywords, client, article):
    journal = article.journal

    kw1 = Keyword.objects.create(word="kw1")
    kw2 = Keyword.objects.create(word="kw2")
    kw3 = Keyword.objects.create(word="kw3")

    g1 = KeywordGroup.objects.create(name="group1")
    g2 = KeywordGroup.objects.create(name="group2", parent_group=g1)
    g3 = KeywordGroup.objects.create(name="group3")

    kw1.group = g1
    kw1.save()
    kw2.group = g2
    kw2.save()
    kw3.group = g3
    kw3.save()

    journal.keywords.add(kw1, kw2)

    client.force_login(article.owner)
    url = reverse("wjs_submission_3", kwargs={"article_id": article.pk})
    response = client.get(url)
    groups = response.context["keywords_list"]

    assert g1 in groups
    assert g2 not in groups
    assert g3 not in groups


@pytest.mark.django_db
def test_context_contains_only_journal_keywords(client, article):
    journal = article.journal

    kw1 = Keyword.objects.create(word="kw1")
    kw2 = Keyword.objects.create(word="kw2")
    kw3 = Keyword.objects.create(word="kw3")

    g1 = KeywordGroup.objects.create(name="group1")
    g2 = KeywordGroup.objects.create(name="group2", parent_group=g1)
    g3 = KeywordGroup.objects.create(name="group3")

    kw1.group = g1
    kw1.save()
    kw2.group = g2
    kw2.save()
    kw3.group = g3
    kw3.save()

    journal.keywords.add(kw1, kw2)

    client.force_login(article.owner)
    url = reverse("wjs_submission_3", kwargs={"article_id": article.pk})
    response = client.get(url)
    keywords = response.context["keywords_list"]

    assert kw1 in keywords
    assert kw2 in keywords
    assert kw3 not in keywords


@pytest.mark.django_db
def test_keyword_article_order_preserved(hierarchical_keywords, client, article):
    # JCOM accepts at most 3 keywords
    for i in range(1, 4):
        Keyword.objects.create(word=f"kw{i}", journal=article.journal)

    post_data = {
        "keyword_1_weight": ["25"],
        "keyword_2_weight": ["50"],
        "keyword_3_weight": ["100"],
    }

    client.force_login(article.owner)
    url = reverse("wjs_submission_3", kwargs={"article_id": article.pk})
    client.post(url, post_data)

    kws = list(KeywordArticle.objects.filter(article=article).order_by("order"))
    assert [ka.keyword_id for ka in kws] == [1, 2, 3]
    assert [ka.weight for ka in kws] == [25, 50, 100]
    KeywordArticle.objects.all().delete()  # not usre why we need to delete them, but otherwise the test teardown fails


@pytest.mark.django_db
def test_free_text_keywords(client, article):
    journal = article.journal
    configuration = SubmissionConfiguration.objects.get(journal=journal)
    configuration.autocomplete_keywords = True
    configuration.hierarchical_keywords = True
    configuration.save()

    g1 = KeywordGroup.objects.create(name="group1")
    g2 = KeywordGroup.objects.create(name="group2")
    kw1 = Keyword.objects.create(word="kw1", group=g1)
    kw2 = Keyword.objects.create(word="kw2", group=g2)
    journal.keywords.add(kw1, kw2)

    free_keywords = [Keyword.objects.create(word=f"free{i}") for i in range(3)]
    journal.keywords.add(*free_keywords)

    post_data = {
        "keywords": [str(kw.pk) for kw in free_keywords],
        f"keyword_{kw1.pk}_weight": ["50"],
        f"keyword_{kw2.pk}_weight": ["100"],
    }

    client.force_login(article.owner)
    url = reverse("wjs_submission_3", kwargs={"article_id": article.pk})
    response = client.post(url, post_data)
    assert response.status_code == 302

    kws = KeywordArticle.objects.filter(article=article)

    created_ids = {ka.keyword_id for ka in kws}
    expected_ids = {kw1.pk, kw2.pk} | {kw.pk for kw in free_keywords}
    assert created_ids == expected_ids


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("collaboration_relation", "expect_clear"),
    [
        ("none", True),
        ("on_behalf_of", False),
    ],
)
def test_submission_step4_form_saves_country_and_authors(client, article, collaboration_relation, expect_clear):
    author1 = _user("author1")
    author2 = _user("author2")
    article.owner = _user("owner")
    article.save()

    FrozenAuthor.objects.create(article=article, author=author1, order=1)
    FrozenAuthor.objects.create(article=article, author=author2, order=2)

    article.correspondence_author = author1
    article.save()
    post_data = {
        "affiliation": str(author1.primary_affiliation().pk),
        "correspondence_author": str(author1.pk),
        "collaboration_relation": collaboration_relation,
    }
    collaboration = Collaboration.objects.create(name="Collab 1")
    ArticleCollaboration.objects.create(
        article=article,
        collaboration=collaboration,
        relation="by",
        order=Collaboration.next_collaboration_sort(article),
    )
    client.force_login(article.owner)
    url = reverse("wjs_submission_4", kwargs={"article_id": article.pk})
    response = client.post(url, post_data)
    assert response.status_code == 302

    article.refresh_from_db()
    article.submission_data.refresh_from_db()

    assert article.correspondence_author == author1
    assert Article.objects.get(pk=article.pk).submission_data.affiliation == author1.primary_affiliation()

    ids_in_order = set(FrozenAuthor.objects.filter(article=article).values_list("author_id", flat=True))
    ids_on_article = set(article.author_accounts.values_list("id", flat=True))
    assert ids_in_order == ids_on_article

    if expect_clear:
        assert article.collaborations.count() == 0
    else:
        assert article.collaborations.count() == 1


@pytest.mark.django_db
def test_submission_step4_anonymous_redirects_without_500(client, article):
    """
    Regression: an unauthenticated step-4 request must redirect to login, not raise.

    ``SubmissionStep4View.setup()`` runs before ``UserPassesTestMixin`` performs its auth
    check in ``dispatch()``. Previously ``setup()`` eagerly called ``get_object()``, whose
    ``AuthorFilteringView.get_queryset()`` filtered ``owner``/``correspondence_author`` by
    ``request.user``. For an anonymous user that is ``AnonymousUser``, which Django cannot
    coerce to an FK id, raising ``TypeError: Field 'id' expected a number...`` (a 500).
    """
    url = reverse("wjs_submission_4", kwargs={"article_id": article.pk})
    # No client.force_login(): the request is anonymous.
    response = client.get(url)
    assert response.status_code == 302
    assert settings.LOGIN_URL in response.url


@pytest.mark.parametrize(
    ("declaration", "text"),
    [
        (ArticleSubmission.CasDeclaration.URL, "http://example.com"),
        (ArticleSubmission.CasDeclaration.OTHER, "some statement"),
    ],
)
@pytest.mark.django_db
def test_submission_step6_load_value(fake_request, article, declaration, text):
    """The single cas_text/das_text field is prefilled regardless of whether it holds a URL or free text."""
    article.submission_data.das = declaration
    article.submission_data.das_text = text
    article.submission_data.cas = declaration
    article.submission_data.cas_text = text

    view_obj = SubmissionStep6View()
    view_obj.kwargs = {"article_id": article.pk}
    view_obj.object = article
    view_obj.request = fake_request
    form = view_obj.get_form()
    assert form.initial["das"] == declaration
    assert form.initial["das_text"] == text
    assert form.initial["cas"] == declaration
    assert form.initial["cas_text"] == text


@pytest.mark.django_db
def test_submission_step8_access_mode_verify(client: Client, article: Article, install_plugins: Callable):
    """
    Step 8 is not rendered while the access mode is unknown: the user is sent back to step 7 with an error message.

    Once the access mode is set the step is rendered.
    """
    client.force_login(article.owner)
    url = reverse("wjs_submission_8", kwargs={"article_id": article.pk})
    assert article.submission_data.access_mode is None, "the article has not completed step 7"

    response = client.get(url)

    assert response.status_code == 302
    assert response.headers["Location"] == reverse("wjs_submission_7", kwargs={"article_id": article.pk})
    messages = [str(message) for message in get_messages(response.wsgi_request)]
    assert any("Cannot determine the access mode" in message for message in messages), (
        f"the user must be told why they were redirected: {messages}"
    )

    article.submission_data.access_mode = AccessMode.objects.filter(parameters__journal=article.journal).first()
    article.submission_data.save()
    # The template uses tags provided by wjs-profile-project, which is not available in this repo's CI: the guard
    # lets the request through and the context is built, the rendering itself is replaced.
    with patch(
        "plugins.wjs_submission.step8.views.SubmissionStep8View.render_to_response",
        return_value=HttpResponse("rendered"),
    ):
        response = client.get(url)
    assert response.status_code == 200
    assert response.content == b"rendered", "step 8 must be rendered once the access mode is set"


@pytest.mark.django_db
def test_submission_step8_shows_article_license_and_rights(
    client: Client, article: Article, install_plugins: Callable
):
    """Step 8 summary shows the license and rights of the article, not the presets of its access mode."""
    licence = Licence.objects.create(short_name="original", name="Original", journal=article.journal)
    access_mode = AccessMode.objects.filter(parameters__journal=article.journal).first()
    article.submission_data.access_mode = access_mode
    article.submission_data.license_override = True
    article.submission_data.rights_override = True
    article.submission_data.save()
    article.license = licence
    article.rights = "original rights"
    article.save()
    preset = access_mode.parameters.get(journal=article.journal)
    assert preset.licence != licence
    assert preset.copyright != "original rights"
    client.force_login(article.owner)

    with patch(
        "plugins.wjs_submission.step8.views.SubmissionStep8View.render_to_response",
        return_value=HttpResponse("rendered"),
    ) as render:
        response = client.get(reverse("wjs_submission_8", kwargs={"article_id": article.pk}))

    assert response.status_code == 200
    context = render.call_args.args[0]
    assert context["article_license"] == licence
    assert context["article_rights"] == "original rights"


@pytest.mark.parametrize("flow_type", RevisionStorage.RevisionFlowType.values)
@pytest.mark.django_db
def test_submission_step8_revision_without_access_mode_redirects(
    client: Client, article: Article, install_plugins: Callable, flow_type: str
):
    """The same guard applies to every kind of revision without an access mode (stored or in the submission data)."""
    RevisionStorage.objects.create(
        article=article,
        revision_flow_type=flow_type,
        data={"access_mode": None},
    )
    client.force_login(article.owner)

    response = client.get(reverse("wjs_submission_8", kwargs={"article_id": article.pk}))

    assert response.status_code == 302
    assert response.headers["Location"] == reverse("wjs_submission_7", kwargs={"article_id": article.pk})


def _get_step8_context(client: Client, article: Article):
    """GET step 8 with rendering replaced by a stub, and return the captured context."""
    with patch(
        "plugins.wjs_submission.step8.views.SubmissionStep8View.render_to_response",
        return_value=HttpResponse("rendered"),
    ) as render:
        response = client.get(reverse("wjs_submission_8", kwargs={"article_id": article.pk}))
    assert response.status_code == 200
    return render.call_args.args[0]


def _enable_cas_das(journal):
    """Ensure cas/das are enabled, regardless of the journal's own default settings state."""
    save_setting("wjs_submission", "enable_cas", journal, True)
    save_setting("wjs_submission", "enable_das", journal, True)


@pytest.mark.django_db
def test_submission_step8_cas_das_other_fresh_submission(client: Client, article: Article, install_plugins: Callable):
    """The fresh-submission branch shows the free text when cas/das is 'other'."""
    _enable_cas_das(article.journal)
    article.submission_data.access_mode = AccessMode.objects.filter(parameters__journal=article.journal).first()
    article.submission_data.cas = ArticleSubmission.CasDeclaration.OTHER
    article.submission_data.cas_text = "some code statement"
    article.submission_data.das = ArticleSubmission.DasDeclaration.OTHER
    article.submission_data.das_text = "some data statement"
    article.submission_data.save()
    client.force_login(article.owner)

    context = _get_step8_context(client, article)

    assert context["files_data"]["cas_show_text"] is True
    assert context["files_data"]["cas_text"] == "some code statement"
    assert context["files_data"]["das_show_text"] is True
    assert context["files_data"]["das_text"] == "some data statement"


@pytest.mark.django_db
def test_submission_step8_cas_das_other_revision_metadata(client: Client, article: Article, install_plugins: Callable):
    """The revision-metadata branch shows the free text when cas/das is 'other'."""
    _enable_cas_das(article.journal)
    article.submission_data.cas = ArticleSubmission.CasDeclaration.OTHER
    article.submission_data.cas_text = "some code statement"
    article.submission_data.das = ArticleSubmission.DasDeclaration.OTHER
    article.submission_data.das_text = "some data statement"
    article.submission_data.save()
    article.stage = STAGE_UNDER_REVISION
    article.save()
    SetupRevisionStorageMetadata(article_id=article.pk).run()
    client.force_login(article.owner)

    context = _get_step8_context(client, article)

    assert context["files_data"]["cas_show_text"] is True
    assert context["files_data"]["cas_text"] == "some code statement"
    assert context["files_data"]["das_show_text"] is True
    assert context["files_data"]["das_text"] == "some data statement"


@pytest.mark.django_db
def test_submission_step8_cas_das_other_revision_full(client: Client, article: Article, install_plugins: Callable):
    """The full-revision branch shows the free text when cas/das is 'other'."""
    _enable_cas_das(article.journal)
    article.submission_data.cas = ArticleSubmission.CasDeclaration.OTHER
    article.submission_data.cas_text = "some code statement"
    article.submission_data.das = ArticleSubmission.DasDeclaration.OTHER
    article.submission_data.das_text = "some data statement"
    article.submission_data.save()
    article.stage = STAGE_UNDER_REVISION
    article.save()
    SetupRevisionStorageFull(article_id=article.pk).run()
    client.force_login(article.owner)

    context = _get_step8_context(client, article)

    assert context["files_data"]["cas_show_text"] is True
    assert context["files_data"]["cas_text"] == "some code statement"
    assert context["files_data"]["das_show_text"] is True
    assert context["files_data"]["das_text"] == "some data statement"


@pytest.mark.django_db
def test_submission_step8_revision_full_empty_cas_das_does_not_raise(
    client: Client, article: Article, install_plugins: Callable
):
    """
    Regression: the full-revision branch must not raise KeyError for an unset cas/das.

    ``CasDeclaration.as_dict()[value]`` raised ``KeyError`` for "" (nothing selected yet); it must
    fall back to showing the raw (empty) value instead.
    """
    _enable_cas_das(article.journal)
    article.stage = STAGE_UNDER_REVISION
    article.save()
    SetupRevisionStorageFull(article_id=article.pk).run()
    client.force_login(article.owner)

    context = _get_step8_context(client, article)

    assert not context["files_data"]["cas_display"]
    assert not context["files_data"]["das_display"]


@pytest.mark.django_db
def test_deactivated_keywords_not_rendered_hierarchical(hierarchical_keywords, client, article):
    """Deactivated keywords never reach the rendered step 3 form on a hierarchical journal."""
    journal = article.journal
    group = KeywordGroup.objects.create(name="group1")
    subgroup = KeywordGroup.objects.create(name="subgroup1", parent_group=group)

    visible = Keyword.objects.create(word="visible-kw", group=subgroup)
    hidden = Keyword.objects.create(word="hidden-kw", group=subgroup, deactivated=timezone.now())
    journal.keywords.add(visible, hidden)

    client.force_login(article.owner)
    url = reverse("wjs_submission_3", kwargs={"article_id": article.pk})
    content = client.get(url).content.decode()

    assert "visible-kw" in content, "the active keyword must be offered"
    assert "hidden-kw" not in content, "the deactivated keyword must not be offered"


@pytest.mark.django_db
def test_deactivated_keywords_not_rendered_flat(client, article):
    """Deactivated keywords never reach the rendered step 3 form on a flat journal."""
    journal = article.journal

    visible = Keyword.objects.create(word="visible-kw")
    hidden = Keyword.objects.create(word="hidden-kw", deactivated=timezone.now())
    journal.keywords.add(visible, hidden)

    client.force_login(article.owner)
    url = reverse("wjs_submission_3", kwargs={"article_id": article.pk})
    content = client.get(url).content.decode()

    assert "visible-kw" in content, "the active keyword must be offered"
    assert "hidden-kw" not in content, "the deactivated keyword must not be offered"


@pytest.mark.django_db
def test_group_with_only_deactivated_subgroup_still_offers_its_own_keywords(hierarchical_keywords, client, article):
    """
    A group keeps offering its direct keywords when all of its subgroups are emptied.

    The step 3 template picks between the subgroup accordion and the flat keyword list by testing
    ``group.keywordgroup_set``. That test must read the same filtered prefetch the loop below it
    iterates, otherwise the group renders an empty accordion and its own active keywords become
    unselectable.
    """
    journal = article.journal
    group = KeywordGroup.objects.create(name="group1")
    dead_subgroup = KeywordGroup.objects.create(name="dead-subgroup", parent_group=group)

    direct = Keyword.objects.create(word="direct-kw", group=group)
    hidden = Keyword.objects.create(word="hidden-kw", group=dead_subgroup, deactivated=timezone.now())
    journal.keywords.add(direct, hidden)

    client.force_login(article.owner)
    url = reverse("wjs_submission_3", kwargs={"article_id": article.pk})
    content = client.get(url).content.decode()

    assert "direct-kw" in content, "the group's own active keyword must stay selectable"
    assert "hidden-kw" not in content, "the deactivated keyword must not be offered"


@pytest.mark.parametrize("comments_to_the_editor", [True, False])
@pytest.mark.parametrize(
    "revision_flow_type",
    [RevisionStorage.RevisionFlowType.FULL, RevisionStorage.RevisionFlowType.CONFIRM],
)
@pytest.mark.django_db
def test_step8_revision_cover_letter_is_required_whatever_the_journal_setting(
    article: Article,
    install_plugins: Callable,
    comments_to_the_editor: bool,
    revision_flow_type: str,
):
    """Step 8 flags a full or confirm revision without cover letter text or file, like step 1 does."""
    article.journal.submissionconfiguration.comments_to_the_editor = comments_to_the_editor
    article.journal.submissionconfiguration.save()
    RevisionStorage.objects.create(
        article=article,
        revision_flow_type=revision_flow_type,
        data={
            "submission_requirements": True,
            "comments_editor": "",
            "cover_letter_file": None,
            "source_files": [1],
            "manuscript_files": [1],
        },
    )

    view = SubmissionStep8View()
    view.object = article
    result = view._validate_revision_data(article)  # noqa: SLF001

    assert not result["cover_letter"], "a revision without cover letter must be flagged"
    assert not result["valid"], "a revision without cover letter must not be valid"


@pytest.mark.django_db
def test_submission_step4_incomplete_correspondence_author_lists_missing_fields(client, article):
    """The step 4 context tells exactly which profile fields of the correspondence author are missing."""
    owner = _user("owner")
    owner.affiliations.all().delete()
    article.owner = owner
    article.correspondence_author = owner
    article.save()
    FrozenAuthor.objects.create(article=article, author=owner, order=1)

    captured = {}

    def fake_render(view, context, **response_kwargs):
        # The full page needs URLs of other plugins (e.g. search-typeahead) that are not available in this repo
        captured.update(context)
        return HttpResponse()

    client.force_login(owner)
    # Pin the default rules: installing projects may override them per journal (e.g. wjs-profile-project)
    with (
        patch.object(SubmissionStep4View, "render_to_response", fake_render),
        patch(
            "plugins.wjs_submission.account_validation.CORRESPONDENCE_AUTHOR_REQUIRED_FIELDS",
            DEFAULT_CORRESPONDENCE_AUTHOR_REQUIRED_FIELDS,
        ),
        patch(
            "plugins.wjs_submission.account_validation.CORRESPONDENCE_AUTHOR_VALIDATION_FUNCTION",
            DEFAULT_CORRESPONDENCE_AUTHOR_VALIDATION_FUNCTION,
        ),
    ):
        response = client.get(reverse("wjs_submission_4", kwargs={"article_id": article.pk}))

    assert response.status_code == 200
    assert [str(field) for field in captured["correspondence_author_missing_fields"]] == ["Affiliation"]


@pytest.mark.django_db
def test_step4_missing_fields_template_lists_fields():
    html = render_to_string(
        "wjs_submission/step4/includes/missing_fields.html",
        {"correspondence_author_missing_fields": ["institution", "email"]},
    )
    assert "<strong>Missing:</strong> institution, email." in html
    assert not render_to_string(
        "wjs_submission/step4/includes/missing_fields.html", {"correspondence_author_missing_fields": []}
    ).strip()


@pytest.mark.parametrize(
    ("current_step", "revision", "query", "expected_read_only"),
    [
        (7, False, "?read_only=1", True),
        (7, True, "?read_only=1", True),
        (6, False, "?read_only=1", True),
        (6, False, "", False),
        (7, True, "", False),
        (7, False, "?read_only=0", False),
        (8, False, "", True),
    ],
)
@pytest.mark.django_db
def test_render_submission_file_read_only(
    client: Client,
    article: Article,
    install_plugins: Callable,
    current_step: int,
    revision: bool,
    query: str,
    expected_read_only: bool,
):
    """
    The files table refreshed from step 8 stays read-only.

    Step 8 asks for it with ``?read_only=1``: ``current_step`` is still 7 while the author looks at step 8 and
    revisions are never covered by the ``current_step`` rule. Without the flag the old rule applies.
    """
    article.current_step = current_step
    article.save()
    if revision:
        RevisionStorage.objects.create(
            article=article,
            revision_flow_type=RevisionStorage.RevisionFlowType.FULL,
            data={"manuscript_files": None, "source_files": None, "supplementary_files": [], "data_figure_files": []},
        )
    client.force_login(article.owner)
    url = reverse("wjs_submission_6_render", kwargs={"article_id": article.pk, "file_type": "manuscript"})

    # The template uses tags provided by wjs-profile-project, which is not available in this repo's CI:
    # the context is built, the rendering itself is replaced.
    with patch(
        "plugins.wjs_submission.step6.views.RenderSubmissionFile.render_to_response",
        return_value=HttpResponse("rendered"),
    ) as render:
        response = client.get(f"{url}{query}")

    assert response.status_code == 200
    context = render.call_args.args[0]
    assert bool(context.get("read_only")) is expected_read_only
