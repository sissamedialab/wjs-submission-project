import html
import re

from django.db.models import Expression, F, Func, Q, QuerySet, TextField, Value
from django.db.models.functions import Lower
from django.utils.module_loading import import_string
from identifiers.models import Identifier
from journal.models import Journal
from modeltranslation.translator import translator
from submission.models import STAGE_REJECTED, STAGE_UNSUBMITTED, Article

from .plugin_settings import UNIQUENESS_CHECK

#: What is dropped from a lower-cased title to build its skeleton, the coarse key used to pre-filter candidates in
#: the DB: HTML tags, HTML entities and every character that is not an ASCII letter or digit. Keeping only ASCII
#: letters and digits makes the skeleton independent of the database locale (case folding and character classes of
#: non-ASCII characters), so it is never stricter than the final comparison in :func:`normalise_text`.
TITLE_SKELETON_PATTERN = "<[^>]*>|&#?[a-z0-9]+;|[^a-z0-9]"


def strip_arxiv_version(arxiv_id: str) -> str:
    """
    Remove the version suffix from an arXiv id.

    ``Article.arxiv_id`` is not used because it cuts at the first "v", which breaks old-style ids whose archive
    contains a "v" (e.g. ``solv-int/9901001v1``).

    :param arxiv_id: The arXiv id, with or without version (e.g. ``2401.12345v2``).
    :type arxiv_id: str
    :return: The arXiv id without version (e.g. ``2401.12345``).
    :rtype: str
    """
    return re.sub(r"v\d+$", "", arxiv_id)


def normalise_text(value: str | None) -> str:
    """
    Normalise a title or abstract so that only its text is compared.

    Remove HTML tags, decode HTML entities, remove whitespace (non-breaking spaces included) and ignore case.
    Whitespace is removed rather than collapsed because removing a tag must not split a word: inline markup such as
    ``<em>N</em>-body`` or ``CO<sub>2</sub>`` must match the plain ``N-body`` and ``CO2``.

    :param value: The title or abstract, possibly containing HTML.
    :type value: str | None
    :return: The normalised text; an empty string for ``None``.
    :rtype: str
    """
    text = html.unescape(re.sub(r"<[^>]*>", "", value or ""))
    return re.sub(r"\s+", "", text).casefold()


def _title_skeleton(expression: Expression) -> Func:
    """
    Build the DB expression of the skeleton of a title (lower case, without :data:`TITLE_SKELETON_PATTERN`).

    The stored title and the incoming one both go through this expression, so that the comparison does not depend
    on how the database locale handles case and character classes.
    """
    return Func(
        Lower(expression),
        Value(TITLE_SKELETON_PATTERN),
        Value(""),
        Value("g"),
        function="REGEXP_REPLACE",
        output_field=TextField(),
    )


def _get_article_ids_by_title_abstract(title: str, abstract: str, journal: Journal = None) -> list[int]:
    """
    Return the ids of the articles with the same title and abstract, once normalised (see :func:`normalise_text`).

    Candidates are pre-filtered in the DB by title skeleton, then title and abstract are compared in Python.
    The title is translated (modeltranslation): ``values_list("title")`` reads the active language with fallbacks,
    while an ``F("title")`` would read only the base column, so the pre-filter checks the base column and every
    translation of the title.
    """
    normalised_title = normalise_text(title)
    normalised_abstract = normalise_text(abstract)
    if not normalised_title or not normalised_abstract:
        return []
    title_fields = ["title", *(field.name for field in translator.get_options_for_model(Article).all_fields["title"])]
    incoming_skeleton = _title_skeleton(Value(title))
    candidates = Article.objects.annotate(
        **{f"{field}_skeleton": _title_skeleton(F(field)) for field in title_fields}
    ).filter(Q.create([(f"{field}_skeleton", incoming_skeleton) for field in title_fields], connector=Q.OR))
    if journal:
        candidates = candidates.filter(journal=journal)
    return [
        pk
        for pk, candidate_title, candidate_abstract in candidates.values_list("pk", "title", "abstract")
        if normalise_text(candidate_title) == normalised_title
        and normalise_text(candidate_abstract) == normalised_abstract
    ]


def get_articles_matching_signature(response_content: dict, journal: Journal = None) -> QuerySet:
    """
    Retrieve the articles that are the same paper as the one described by the response content.

    An article matches when it has:
    - an arXiv identifier with the same id, ignoring the version (``2401.12345v1`` matches ``2401.12345v2``);
    - or the same title and the same abstract, ignoring HTML markup, HTML entities, whitespace and case.

    :param response_content: A dictionary containing 'arxiv_id', 'title',
        and 'abstract' keys to filter candidate articles.
    :type response_content: dict
    :param journal: The Journal instance to filter candidates by.
    :type journal: Journal
    :return: A queryset of Article objects that match the given criteria.
    :rtype: QuerySet
    :raises KeyError: If required keys ('arxiv_id', 'title', 'abstract') are missing in
        the response_content.
    """
    articles_by_identifier = []
    if response_content["arxiv_id"]:
        arxiv_base_id = strip_arxiv_version(response_content["arxiv_id"])
        articles_by_identifier = Identifier.objects.filter(
            identifier__regex=rf"^{re.escape(arxiv_base_id)}(v\d+)?$",
            id_type="arxiv",
            article__isnull=False,
        ).values_list("article", flat=True)
    articles_by_title_abstract = _get_article_ids_by_title_abstract(
        response_content["title"], response_content["abstract"], journal
    )
    filtered_articles = Article.objects.filter(Q(pk__in=articles_by_title_abstract) | Q(pk__in=articles_by_identifier))
    if journal:
        filtered_articles = filtered_articles.filter(journal=journal)
    return filtered_articles


def check_article_uniqueness_by_submission_status(response_content: dict, journal: Journal, article_id: int) -> bool:
    """
    Check that Article is unique by submission status and Journal.

    Checks:
    - An Article with the same ArXiv ID already exists and state not in (withdrawn, unsubmitted)
    - An Article with the same title and abstract already exists and state not in (withdrawn, unsubmitted)

    :param response_content: A dictionary containing 'arxiv_id', 'title',
        and 'abstract' keys to filter candidate articles.
    :type response_content: dict
    :param journal: The Journal instance to filter candidates by.
    :type journal: Journal
    :param article_id: The Article id to filter candidates by.
    :type article_id: int
    :return: A boolean
    :rtype: bool
    """
    filtered_articles = get_articles_matching_signature(response_content=response_content, journal=journal)

    filtered_articles = filtered_articles.exclude(
        # Unsubmitted / rejected articles can be re-submitted under new ID
        Q(stage__in={STAGE_UNSUBMITTED, STAGE_REJECTED})
        |
        # If current step is 0, it's an article which just have been created via ArxivMicroservice
        Q(current_step=0)
        |
        # current article being submitted (this is an edit of an existing incomplete submission)
        Q(pk=article_id)
    )
    return not filtered_articles.exists()


def check_article_unique(response_content: dict, journal: Journal, article_id: int) -> bool:
    """
    Get correct function to check that Article is unique.

    :param response_content: A dictionary containing 'arxiv_id', 'title',
    and 'abstract' keys to filter candidate articles.
    :type response_content: dict
    :param journal: The Journal instance to filter candidates by.
    :type journal: Journal
    :param article_id: The Article id to filter candidates by.
    :type article_id: int
    :return: A boolean
    :rtype: bool
    """
    check_article_unique_function_name = UNIQUENESS_CHECK.get(journal.code, UNIQUENESS_CHECK[None])
    check_article_unique_function = import_string(check_article_unique_function_name)
    return check_article_unique_function(response_content=response_content, journal=journal, article_id=article_id)
