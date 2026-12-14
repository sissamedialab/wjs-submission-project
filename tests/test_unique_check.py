import pytest
from django.db import connection
from identifiers.models import Identifier
from journal.models import Journal
from plugins.wjs_submission.arxiv import ArticleAlreadySubmittedError
from plugins.wjs_submission.step5.forms import RevisionStep5Form, SubmissionStep5Form
from plugins.wjs_submission.unique_check import (
    get_articles_matching_signature,
    normalise_text,
    strip_arxiv_version,
)
from submission.models import STAGE_UNASSIGNED, STAGE_UNDER_REVISION, Article


def _match_arxiv(arxiv_id: str | None, journal: Journal) -> list[int]:
    response_content = {"arxiv_id": arxiv_id, "title": "Unrelated title", "abstract": "Unrelated abstract"}
    return list(get_articles_matching_signature(response_content, journal).values_list("pk", flat=True))


def _add_arxiv_id(article: Article, arxiv_id: str) -> None:
    Identifier.objects.create(id_type="arxiv", identifier=arxiv_id, article=article)


@pytest.mark.parametrize(
    ("arxiv_id", "expected"),
    [
        ("2504.10562v12", "2504.10562"),
        ("2504.10562", "2504.10562"),
        ("hep-th/0101001v1", "hep-th/0101001"),
    ],
)
@pytest.mark.django_db  # the autouse install_plugins fixture needs the DB
def test_strip_arxiv_version(arxiv_id: str, expected: str):
    """The trailing version is removed, ids without a version are left as they are."""
    assert strip_arxiv_version(arxiv_id) == expected, f"Unexpected base id for {arxiv_id}"


@pytest.mark.parametrize(
    ("stored", "incoming"),
    [
        ("2504.10562v1", "2504.10562v2"),
        ("2504.10562v2", "2504.10562v1"),
        ("2504.10562v1", "2504.10562"),
        ("2504.10562", "2504.10562v3"),
    ],
)
@pytest.mark.django_db
def test_arxiv_match_ignores_version(article: Article, stored: str, incoming: str):
    """Another version of the same preprint matches the stored identifier."""
    _add_arxiv_id(article, stored)
    assert _match_arxiv(incoming, article.journal) == [article.pk], f"{incoming} should match stored {stored}"


@pytest.mark.parametrize(
    ("stored", "incoming"),
    [
        ("2504.10562v1", "2504.1056v1"),
        ("2504.1056v1", "2504.10562v1"),
    ],
)
@pytest.mark.django_db
def test_arxiv_match_no_prefix_collision(article: Article, stored: str, incoming: str):
    """An arXiv id that is a prefix of another one is a different preprint."""
    _add_arxiv_id(article, stored)
    assert _match_arxiv(incoming, article.journal) == [], f"{incoming} must not match stored {stored}"


@pytest.mark.django_db
def test_arxiv_match_escapes_old_style_id(article: Article):
    """Old-style ids are matched literally: "/" and "." are not regex wildcards."""
    _add_arxiv_id(article, "hep-th/0101001v1")
    assert _match_arxiv("hep-th/0101001v2", article.journal) == [article.pk], "Old-style id should match"
    assert _match_arxiv("hep-thX0101001v2", article.journal) == [], "Regex metacharacters must be escaped"


@pytest.mark.parametrize("arxiv_id", [None, ""])
@pytest.mark.django_db
def test_arxiv_match_empty_id(article: Article, arxiv_id: str | None):
    """A submission without arXiv id does not match every article that has one."""
    _add_arxiv_id(article, "2504.10562v1")
    assert _match_arxiv(arxiv_id, article.journal) == [], "An empty arXiv id must not match anything"


WORD_ABSTRACT = (
    '<p class="MsoNormal" style="margin: 0cm 0cm 8pt; font-family: Calibri, sans-serif;">'
    '<span style="font-size: 12pt;">Climate change communication encompasses multiple dimensions.</span></p>'
)
TINYMCE_ABSTRACT = (
    '<p><span style="color: #212529; font-family: Arial, sans-serif; font-size: 16px;">'
    "Climate change communication encompasses multiple dimensions.</span></p>"
)
TITLE = "Communicating climate change to communities: A one size fits all approach?"


def _match_text(title: str, abstract: str, journal: Journal | None) -> list[int]:
    response_content = {"arxiv_id": None, "title": title, "abstract": abstract}
    return list(get_articles_matching_signature(response_content, journal).values_list("pk", flat=True))


def _set_text(article: Article, title: str, abstract: str | None) -> None:
    article.title = title
    article.abstract = abstract
    article.save()


@pytest.mark.django_db  # the autouse install_plugins fixture needs the DB
def test_normalise_text():
    """Tags, entities, whitespace and case do not count."""
    html = '<p class="MsoNormal" style="x"><span>Climate&nbsp;change</span>  is\nreal</p>'
    assert normalise_text(html) == "climatechangeisreal", "Markup and whitespace should be dropped"
    assert not normalise_text(None), "None should normalise to an empty string"
    assert normalise_text("A &amp; B") == normalise_text("a & b"), "Entities should be decoded"


@pytest.mark.django_db
def test_title_abstract_match_ignores_markup(article: Article):
    """The same abstract pasted from Word or from a web page matches (wjs/specs#2973 reproduction)."""
    _set_text(article, TITLE, WORD_ABSTRACT)
    assert _match_text(TITLE, TINYMCE_ABSTRACT, article.journal) == [article.pk], "Markup should not count"


@pytest.mark.parametrize(
    ("stored_title", "incoming_title", "incoming_abstract"),
    [
        (TITLE, TITLE.upper(), TINYMCE_ABSTRACT.upper()),
        (TITLE, TITLE.replace(" ", "  ").replace(":", ":\n"), TINYMCE_ABSTRACT.replace(" multiple", "\n  multiple")),
        ("Science & society", "Science &amp; society", TINYMCE_ABSTRACT),
        ("Science &amp; society", "Science & society", TINYMCE_ABSTRACT),
        (TITLE, TITLE.replace(" ", "\u00a0"), TINYMCE_ABSTRACT),
        ("Évolution da Ciência", "Évolution da Ciência", TINYMCE_ABSTRACT),
    ],
)
@pytest.mark.django_db
def test_title_abstract_match_ignores_case_whitespace_entities(
    article: Article, stored_title: str, incoming_title: str, incoming_abstract: str
):
    """Case, whitespace (also non-breaking spaces), entities and non-ASCII letters are handled."""
    _set_text(article, stored_title, WORD_ABSTRACT)
    assert _match_text(incoming_title, incoming_abstract, article.journal) == [article.pk], (
        f"{incoming_title!r} should match stored {article.title!r}"
    )


@pytest.mark.django_db
def test_title_abstract_different_abstract_no_match(article: Article):
    """The same title with a different abstract is a different paper."""
    _set_text(article, TITLE, WORD_ABSTRACT)
    other_abstract = TINYMCE_ABSTRACT.replace("multiple", "several")
    assert _match_text(TITLE, other_abstract, article.journal) == [], "A different abstract must not match"


@pytest.mark.parametrize("stored_abstract", [None, ""])
@pytest.mark.django_db
def test_title_abstract_stored_abstract_empty(article: Article, stored_abstract: str | None):
    """An article without abstract never matches a submission with one."""
    _set_text(article, TITLE, stored_abstract)
    assert _match_text(TITLE, TINYMCE_ABSTRACT, article.journal) == [], "An empty abstract must not match"


@pytest.mark.django_db
def test_title_abstract_journal_filter(article: Article, jquant_journal: Journal):
    """The journal filter applies; without journal every journal is searched."""
    _set_text(article, TITLE, WORD_ABSTRACT)
    article.journal = jquant_journal
    article.save()
    other_journal = Journal.objects.exclude(pk=jquant_journal.pk).first()
    assert _match_text(TITLE, TINYMCE_ABSTRACT, other_journal) == [], "Articles of other journals are excluded"
    assert _match_text(TITLE, TINYMCE_ABSTRACT, None) == [article.pk], "Without journal all journals are searched"


def _step5_data(article: Article, title: str, abstract: str) -> dict:
    return {
        "title": title,
        "abstract": abstract,
        "language": article.language,
        "section": article.section.pk,
        "license": article.license.pk,
    }


def _submitted_duplicate(article: Article, published_article: Article) -> Article:
    """Turn ``published_article`` into a submitted paper with the Word-style abstract of ``article``'s title."""
    published_article.title = TITLE
    published_article.abstract = WORD_ABSTRACT
    published_article.stage = STAGE_UNASSIGNED
    published_article.current_step = 5
    published_article.save()
    return published_article


@pytest.mark.django_db
def test_step5_blocks_markup_only_duplicate(article: Article, published_article: Article):
    """A new submission whose abstract differs from a submitted paper only in markup is refused at step 5."""
    _submitted_duplicate(article, published_article)
    form = SubmissionStep5Form(
        step=5, journal=article.journal, data=_step5_data(article, TITLE, TINYMCE_ABSTRACT), instance=article
    )
    assert not form.is_valid(), "The duplicate submission should be refused"
    assert ArticleAlreadySubmittedError().message in form.non_field_errors(), f"Unexpected errors {form.errors}"


@pytest.mark.django_db
def test_revision_step5_skips_uniqueness(article: Article, published_article: Article):
    """A revision is not checked again: the article passed the check at its first submission."""
    _submitted_duplicate(article, published_article)
    article.stage = STAGE_UNDER_REVISION
    article.save()
    form = RevisionStep5Form(
        step=5, journal=article.journal, data=_step5_data(article, TITLE, TINYMCE_ABSTRACT), instance=article
    )
    assert form.is_valid(), f"The revision should not be blocked: {form.errors}"


@pytest.mark.django_db
def test_title_abstract_match_ignores_inline_markup(article: Article):
    """Inline tags inside a word or next to punctuation do not split the text."""
    _set_text(article, TITLE, "<p>We run <em>N</em>-body simulations of CO<sub>2</sub>.</p>")
    assert _match_text(TITLE, "We run N-body simulations of CO2.", article.journal) == [article.pk], (
        "Inline markup should not count"
    )


@pytest.mark.parametrize("stored_abstract", [None, ""])
@pytest.mark.django_db
def test_title_abstract_empty_looking_abstract_no_match(article: Article, stored_abstract: str | None):
    """An abstract made only of markup (an empty editor) is empty: it matches nothing."""
    _set_text(article, "Editorial", stored_abstract)
    assert _match_text("Editorial", "<p>&nbsp;</p>", article.journal) == [], "An empty abstract must not match"


@pytest.mark.django_db
def test_title_abstract_match_entity_letters(article: Article):
    """Letters written as HTML entities match the same letters typed as characters."""
    _set_text(article, "Caf&eacute; scientifique and &alpha; decay", WORD_ABSTRACT)
    assert _match_text("Café scientifique and \u03b1 decay", TINYMCE_ABSTRACT, article.journal) == [article.pk], (
        "Entities decoding to letters should match"
    )


@pytest.mark.django_db
def test_title_abstract_match_reads_translated_title(article: Article):
    """The pre-filter reads the same (translated) title as the final comparison, not only the raw column."""
    _set_text(article, TITLE, WORD_ABSTRACT)
    with connection.cursor() as cursor:
        cursor.execute("UPDATE submission_article SET title = %s WHERE id = %s", ["An older title", article.pk])
    assert _match_text(TITLE, TINYMCE_ABSTRACT, article.journal) == [article.pk], (
        "The translated title should be matched even when the raw title column differs"
    )
