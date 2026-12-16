"""Tests for the revision storage setup (revision/logic.py)."""

import pytest
from django.db import connection
from plugins.wjs_submission.models import (
    ArticleSubmission,
    RevisionStorage,
    RevisionSubmissionArticleFunding,
    SubmissionArticleFunding,
)
from plugins.wjs_submission.revision.logic import PopulateStep6, SetupRevisionStorageFull
from submission.models import STAGE_UNDER_REVISION, Article

from .conftest import _article


@pytest.mark.django_db
def test_populate_step6_copies_cas_das_text(article: Article):
    """The single cas_text/das_text field is copied alongside cas/das."""
    article.submission_data.cas = ArticleSubmission.CasDeclaration.OTHER
    article.submission_data.cas_text = "some code statement"
    article.submission_data.das = ArticleSubmission.DasDeclaration.OTHER
    article.submission_data.das_text = "some data statement"
    article.submission_data.save()
    revision_storage = RevisionStorage.objects.create(article=article)

    PopulateStep6(revision_storage)(commit=True)

    assert revision_storage.data["cas_text"] == "some code statement"
    assert revision_storage.data["das_text"] == "some data statement"


def _under_revision(article: Article) -> Article:
    article.stage = STAGE_UNDER_REVISION
    article.save()
    return article


def _funding(article: Article, name: str, **kwargs) -> SubmissionArticleFunding:
    return SubmissionArticleFunding.objects.create(
        article=article,
        name=name,
        funding_id=f"{name}-grant",
        funding_statement=f"{name} statement",
        country="Italy",
        **kwargs,
    )


def _unused_pk() -> int:
    """Return a pk not used by, and above the counters of, both funding tables."""
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT GREATEST("
            "(SELECT last_value FROM submission_articlefunding_id_seq),"
            "(SELECT last_value FROM wjs_submission_revisionsubmissionarticlefunding_id_seq),"
            "(SELECT COALESCE(MAX(id), 0) FROM submission_articlefunding),"
            "(SELECT COALESCE(MAX(id), 0) FROM wjs_submission_revisionsubmissionarticlefunding))"
        )
        return cursor.fetchone()[0] + 1000


def _revision_fundings(article: Article) -> list[tuple]:
    return sorted(
        RevisionSubmissionArticleFunding.objects.filter(revision_storage__article=article).values_list(
            "name", "funding_id", "funding_statement", "country"
        )
    )


def _article_fundings(article: Article) -> list[tuple]:
    return sorted(
        SubmissionArticleFunding.objects.filter(article=article).values_list(
            "name", "funding_id", "funding_statement", "country"
        )
    )


@pytest.mark.django_db
def test_populate_step7_copies_fundings(article: Article):
    """Starting a full revision copies the article fundings into the revision storage."""
    _under_revision(article)
    _funding(article, "funder-a")
    _funding(article, "funder-b")

    SetupRevisionStorageFull(article_id=article.pk).run()

    assert _revision_fundings(article) == _article_fundings(article), "revision fundings must mirror the article"


@pytest.mark.django_db
def test_populate_step7_adding_funding_after_copy_does_not_collide(article: Article):
    """
    Regression wjs/specs#3502: a funding added during the revision must not collide with a copied one.

    Copying with the source pk did not advance the revision table counter, so the next plain insert
    could get the pk of a copied row.
    """
    _under_revision(article)
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT nextval(pg_get_serial_sequence('wjs_submission_revisionsubmissionarticlefunding', 'id'))"
        )
        next_revision_pk = cursor.fetchone()[0] + 1
    _funding(article, "funder-a", pk=next_revision_pk)
    SetupRevisionStorageFull(article_id=article.pk).run()

    added = RevisionSubmissionArticleFunding.objects.create(
        revision_storage=article.revisionstorage, name="funder-added"
    )

    assert added.pk, "the funding added during the revision must be saved"
    assert len(_revision_fundings(article)) == 2, "both the copied and the added funding must exist"


@pytest.mark.django_db
def test_populate_step7_source_pk_used_by_other_revision(article: Article, author, coauthor, journal, sections):
    """Regression wjs/specs#3502: a source pk already used by another article's revision must not break the start."""
    shared_pk = _unused_pk()
    other_article = _under_revision(_article(author, coauthor, journal, sections))
    other_storage = RevisionStorage.objects.create(article=other_article)
    RevisionSubmissionArticleFunding.objects.create(pk=shared_pk, revision_storage=other_storage, name="other")
    _under_revision(article)
    _funding(article, "funder-a", pk=shared_pk)

    SetupRevisionStorageFull(article_id=article.pk).run()

    assert _revision_fundings(article) == _article_fundings(article), "revision fundings must mirror the article"
    assert RevisionSubmissionArticleFunding.objects.get(pk=shared_pk).revision_storage == other_storage, (
        "the other article's revision funding must be untouched"
    )


@pytest.mark.django_db
def test_populate_step7_restart_resets_fundings(article: Article):
    """
    Regression wjs/specs#3502: starting the revision again resets the fundings, like the other steps.

    The author re-runs the start each time they click "Submit revision"; an edited copy used to make
    the start crash (same pk, different data), and a deleted copy was added back next to the others.
    """
    _under_revision(article)
    _funding(article, "funder-a")
    _funding(article, "funder-b")
    SetupRevisionStorageFull(article_id=article.pk).run()
    copies = RevisionSubmissionArticleFunding.objects.filter(revision_storage__article=article).order_by("name")
    edited, deleted = copies[0], copies[1]
    edited.funding_statement = "edited by the author"
    edited.save()
    deleted.delete()
    RevisionSubmissionArticleFunding.objects.create(revision_storage=article.revisionstorage, name="funder-added")

    SetupRevisionStorageFull(article_id=article.pk).run()

    assert _revision_fundings(article) == _article_fundings(article), (
        "a repeated start must reset the revision fundings to the article ones, without duplicates"
    )
