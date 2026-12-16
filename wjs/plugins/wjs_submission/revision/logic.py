import dataclasses

from django.db.transaction import atomic
from plugins.wjs_submission.access_mode import get_access_mode_configuration
from submission.models import (
    STAGE_UNDER_REVISION,
    Article,
    FrozenAuthor,
)

from ..models import (
    ArticleCollaboration,
    ArticleSubmission,
    CollaborationRelation,
    RevisionArticleAuthorOrder,
    RevisionArticleCollaboration,
    RevisionStorage,
    RevisionSubmissionArticleFunding,
    SubmissionArticleFunding,
)
from ..settings import RESET_ARTICLE_CURRENT_STEP


@dataclasses.dataclass
class BaseSetupRevisionStorage:
    """
    Base class to create RevisionStorage objects according to the revision flow type.
    """

    article_id: int
    revision_flow_type: RevisionStorage.RevisionFlowType = None
    revision_storage: RevisionStorage = None
    created: bool = False
    article: Article = None

    def _get_article(self):
        return Article.objects.get(pk=self.article_id)

    def _check_conditions(self, article: Article) -> bool:  # noqa: PLR6301
        """
        Check if the article is in a revision stage and if the revision flow type is valid.

        :param article: The article to create submission data.
        :type article: Article
        """
        return article.stage == STAGE_UNDER_REVISION

    def _ensure_storage(self, article: Article):
        """
        Ensure that the RevisionStorage object exists.

        :param article: The article to create submission data.
        :type article: Article
        """
        self.revision_storage, self.created = RevisionStorage.objects.get_or_create(article=article)
        self.revision_storage.revision_flow_type = self.revision_flow_type

    def _populate_additional_models(self):
        """Create additional models required for the revision flow type."""

    def _populate_storage(self):
        """Populate the RevisionStorage object with data based on the revision flow type."""
        raise NotImplementedError

    def _reset_article_step(self, article: Article):  # noqa: PLR6301
        """
        Reset the current step of the article to the initial state if the RESET_ARTICLE_CURRENT_STEP flag is enabled.

        :param article: The article to create submission data.
        :type article: Article
        """
        if not RESET_ARTICLE_CURRENT_STEP:
            return
        article.current_step = 1
        article.save()

    def _ensure_submission_data(self, article: Article) -> ArticleSubmission:  # noqa: PLR6301
        """
        Ensure ArticleSubmission wrapper exists.

        It is possible that articles submitted before the ArticleSubmission wrapper was introduced
        do not have one such object associated, because it (the ArticleSubmission object) is created
        only when the Article is created.

        However, such object is needed in some steps (e.g. step6) of the revision process.

        Here we ensure that it exists.

        :param article: The article to create submission data.
        :type article: Article
        """
        submission_data, created = ArticleSubmission.objects.get_or_create(article=article)
        if created:
            pass
            # TODO: do I need to fix some of its data?
        return submission_data

    def run(self):
        """Run the initialization of the RevisionStorage object according to the initialized revision flow."""
        article = self._get_article()
        with atomic():
            if not self._check_conditions(article):
                raise ValueError(f"Conditions for starting revision {self.revision_flow_type} not met.")
            self._reset_article_step(article)
            self._ensure_storage(article)
            self._populate_storage()
            self._populate_additional_models()
            self._ensure_submission_data(article)


@dataclasses.dataclass
class PopulateStep1:
    """
    Populate the RevisionStorage object with data for step 1 of the revision flow.

    Reset submission requirements and cover letter fields.
    """

    revision_storage: RevisionStorage

    def __call__(self, commit: bool = False):
        """
        Run the initialization of the RevisionStorage object according to the initialized revision flow.

        :param commit: Save the updated models. Set to True if it's the last step to initialize RevisionStorage.
        :type commit: bool
        """
        self.revision_storage.data["competing_interests"] = self.revision_storage.article.competing_interests
        self.revision_storage.data["submission_requirements"] = False
        self.revision_storage.data["cover_letter_file"] = None
        self.revision_storage.data["comments_editor"] = ""
        if commit:
            self.revision_storage.save()


@dataclasses.dataclass
class PopulateStep4:
    """
    Populate the RevisionStorage object with data for step 4 of the revision flow.

    Setup the following fields:
    - collaboration_relation
    - correspondence_author
    - owner
    - affiliation_pk
    - article_authors
    """

    revision_storage: RevisionStorage

    def __call__(self, commit: bool = False):
        """
        Run the initialization of the RevisionStorage object according to the initialized revision flow.

        :param commit: Save the updated models. Set to True if it's the last step to initialize RevisionStorage.
        :type commit: bool
        """
        self.revision_storage.data["collaboration_relation"] = (
            ArticleCollaboration.objects.filter(article=self.revision_storage.article)
            .values_list("relation", flat=True)
            .first()
        ) or CollaborationRelation.NONE
        self.revision_storage.data["correspondence_author"] = self.revision_storage.article.correspondence_author.pk
        self.revision_storage.data["owner"] = self.revision_storage.article.owner.pk
        self.revision_storage.data["affiliation_pk"] = getattr(
            getattr(self.revision_storage.article, "submission_data", None), "affiliation_id", None
        )
        self.revision_storage.data["article_authors"] = list(
            self.revision_storage.article.author_accounts.all().values_list("id", flat=True)
        )
        if commit:
            self.revision_storage.save()


@dataclasses.dataclass
class PopulateStep4AdditionalModels:
    """
    Create additional models required for Step 4.

    Create ArticleAuthorOrder and ArticleCollaboration objects for the article.
    """

    revision_storage: RevisionStorage

    def __call__(self, commit: bool = False):
        """
        Run the initialization of the RevisionStorage object according to the initialized revision flow.

        :param commit: Save the updated models. Set to True if it's the last step to initialize RevisionStorage.
        :type commit: bool
        """
        RevisionArticleAuthorOrder.objects.filter(revision_storage=self.revision_storage).delete()
        RevisionArticleCollaboration.objects.filter(revision_storage=self.revision_storage).all().delete()
        frozen_authors = FrozenAuthor.objects.filter(article=self.revision_storage.article)
        # compatibility step from imported articles without FrozenAuthor set (because the old submission
        # creates FrozenAuthor only after acceptance
        if not frozen_authors.exists():
            frozen_authors = self.revision_storage.article.articleauthororder_set.all()
        for frozen_author in frozen_authors:
            RevisionArticleAuthorOrder.objects.get_or_create(
                revision_storage=self.revision_storage,
                author=frozen_author.author,
                order=frozen_author.order,
            )

        article_collaborations = ArticleCollaboration.objects.filter(article=self.revision_storage.article)
        for article_collaboration in article_collaborations:
            RevisionArticleCollaboration.objects.get_or_create(
                revision_storage=self.revision_storage,
                collaboration=article_collaboration.collaboration,
                relation=article_collaboration.relation,
                order=article_collaboration.order,
            )


@dataclasses.dataclass
class PopulateStep5:
    """
    Populate the RevisionStorage object with data for step 5 of the revision flow.

    Setup the following fields:
    - title
    - abstract
    - section
    - language
    - access_mode
    """

    revision_storage: RevisionStorage

    def __call__(self, commit: bool = False):
        """
        Run the initialization of the RevisionStorage object according to the initialized revision flow.

        :param commit: Save the updated models. Set to True if it's the last step to initialize RevisionStorage.
        :type commit: bool
        """
        self.revision_storage.data["title"] = self.revision_storage.article.title
        self.revision_storage.data["abstract"] = self.revision_storage.article.abstract
        self.revision_storage.data["section"] = self.revision_storage.article.section_id
        self.revision_storage.data["language"] = self.revision_storage.article.language
        if commit:
            self.revision_storage.save()


@dataclasses.dataclass
class PopulateStep6:
    """
    Populate the RevisionStorage object with data for step 6 of the revision flow.

    Setup the following fields:
    - supplementary_files
    - data_figure_files
    """

    revision_storage: RevisionStorage

    def __call__(self, commit: bool = False):
        """
        Run the initialization of the RevisionStorage object according to the initialized revision flow.

        :param commit: Save the updated models. Set to True if it's the last step to initialize RevisionStorage.
        :type commit: bool
        """
        article = self.revision_storage.article
        self.revision_storage.data["das"] = article.submission_data.das
        self.revision_storage.data["das_text"] = article.submission_data.das_text
        self.revision_storage.data["cas"] = article.submission_data.cas
        self.revision_storage.data["cas_text"] = article.submission_data.cas_text
        # Note that we keep the standard slot names (e.g. manuscript_fileS),
        # even for fields where we know that only one item will be set.
        self.revision_storage.data["manuscript_files"] = None
        self.revision_storage.data["source_files"] = None
        # Supplementary files are core.SupplementaryFiles, not core.Files,
        # but we store the File pk in the revision storage
        self.revision_storage.data["supplementary_files"] = list(
            article.supplementary_files.all().values_list("file_id", flat=True),
        )
        self.revision_storage.data["data_figure_files"] = list(
            article.data_figure_files.all().values_list("id", flat=True),
        )
        if commit:
            self.revision_storage.save()


@dataclasses.dataclass
class PopulateStep7:
    """
    Populate the RevisionStorage object with data for step 7 of the revision flow.

    Setup the following fields:
    - access_mode
    - special_request
    - funding
    """

    revision_storage: RevisionStorage

    def __call__(self, commit: bool = False):
        """
        Run the initialization of the RevisionStorage object according to the initialized revision flow.

        :param commit: Save the updated models. Set to True if it's the last step to initialize RevisionStorage.
        :type commit: bool
        """
        if self.revision_storage.article.submission_data.access_mode:
            access_mode = self.revision_storage.article.submission_data.access_mode
        else:
            configuration = get_access_mode_configuration(
                self.revision_storage.article.correspondence_author, self.revision_storage.article
            )
            if configuration:
                access_mode = configuration.access_mode
        self.revision_storage.data["access_mode"] = access_mode.pk
        self.revision_storage.data["special_request"] = self.revision_storage.article.submission_data.special_request

        # Reset the fundings like the other steps reset their data: this runs on every revision start.
        # Never copy the source pk: it comes from Janeway's site-wide ArticleFunding table, and an explicit
        # pk can clash with other revisions' rows and leaves this table's id sequence behind.
        RevisionSubmissionArticleFunding.objects.filter(revision_storage=self.revision_storage).delete()
        fundings = SubmissionArticleFunding.objects.filter(article=self.revision_storage.article)
        for funding in fundings:
            RevisionSubmissionArticleFunding.objects.create(
                revision_storage=self.revision_storage,
                name=funding.name,
                fundref_id=funding.fundref_id,
                funding_id=funding.funding_id,
                funding_statement=funding.funding_statement,
                country=funding.country,
            )

        if commit:
            self.revision_storage.save()


@dataclasses.dataclass
class SetupRevisionStorageConfirm(BaseSetupRevisionStorage):
    """
    Setup the RevisionStorage object for the confirm revision flow type.
    """

    revision_flow_type: RevisionStorage.RevisionFlowType = RevisionStorage.RevisionFlowType.CONFIRM

    def _populate_storage(self):
        """
        Populate the RevisionStorage object with data for step 1 of the revision flow.
        """
        PopulateStep1(self.revision_storage)(commit=True)

    def _populate_additional_models(self):
        """
        Populate additional models required for Step 4.
        """
        PopulateStep4AdditionalModels(self.revision_storage)(commit=True)


@dataclasses.dataclass
class SetupRevisionStorageMetadata(BaseSetupRevisionStorage):
    """
    Setup the RevisionStorage object for the metadata revision flow type.
    """

    revision_flow_type: RevisionStorage.RevisionFlowType = RevisionStorage.RevisionFlowType.METADATA

    def _populate_storage(self):
        """
        Populate the RevisionStorage object with data for step 1, 4,  5 and 7 of the revision flow.
        """
        PopulateStep1(self.revision_storage)()
        PopulateStep4(self.revision_storage)()
        PopulateStep5(self.revision_storage)()
        PopulateStep6(self.revision_storage)()
        PopulateStep7(self.revision_storage)(commit=True)

    def _populate_additional_models(self):
        """
        Populate additional models required for Step 4.
        """
        PopulateStep4AdditionalModels(self.revision_storage)(commit=True)


@dataclasses.dataclass
class SetupRevisionStorageFull(BaseSetupRevisionStorage):
    """
    Setup the RevisionStorage object for the full revision flow type.
    """

    revision_flow_type: RevisionStorage.RevisionFlowType = RevisionStorage.RevisionFlowType.FULL

    def _populate_storage(self):
        """
        Populate the RevisionStorage object with data for step 1, 4, 5 and 7 of the revision flow.
        """
        PopulateStep1(self.revision_storage)()
        PopulateStep4(self.revision_storage)()
        PopulateStep5(self.revision_storage)()
        PopulateStep6(self.revision_storage)()
        PopulateStep7(self.revision_storage)(commit=True)

    def _populate_additional_models(self):
        """
        Populate additional models required for Step 4.
        """
        PopulateStep4AdditionalModels(self.revision_storage)(commit=True)
