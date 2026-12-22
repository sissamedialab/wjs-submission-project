from typing import Any

from django import forms
from django.utils.translation import gettext_lazy as _
from plugins.wjs_submission.arxiv import ArticleAlreadySubmittedError
from submission.forms import ArticleInfo
from submission.models import KeywordArticle

from ..fields import WjsSimpleBleach
from ..helpers.forms import required_help_text
from ..models import RevisionStorage
from ..settings_helpers import get_article_language_choices
from ..unique_check import check_article_unique


class SubmissionStep5Form(ArticleInfo):
    FILTER_PUBLIC_FIELDS = True

    title = WjsSimpleBleach(
        label=_("Title"),
        max_length=255,
        help_text=required_help_text(),
        widget=forms.TextInput(attrs={"placeholder": _("Title")}),
    )

    def __init__(self, *args, **kwargs):
        """
        Initialise the ArticleInfo form and assign proper attributes to set required fields.

        License and rights are removed from the form and their current values kept, to be restored on save.
        """
        self.step = kwargs.pop("step")
        self._is_correction = kwargs.pop("is_correction", False)
        self._section = None
        super().__init__(*args, **kwargs)
        if self._is_correction:
            self.fields["title"].widget.attrs["readonly"] = True
            self.fields["title"].required = False
            self.fields["abstract"].required = False
            self._section = self.instance.section
            if "section" in self.fields:
                self.fields.pop("section")
        # license and rights are set by the access mode, the correction setup or the EO, never by step 5:
        # they are not rendered, so leaving them in the form would blank the rights on save
        for field in ("license", "rights"):
            self.fields.pop(field, None)
        self._license = self.instance.license
        self._rights = self.instance.rights
        if "language" in self.fields:
            self.fields["language"].required = True
            self.fields["language"].choices = get_article_language_choices(self.instance.journal)
        if "section" in self.fields:
            self.fields["section"].label = _("Article type")
            self.fields["section"].required = True

        self.fields["title"].label = _("Title")
        self.fields["abstract"].label = _("Abstract")
        for field in self.fields:
            if self.fields[field].required:
                if field == "abstract":
                    self.fields[field].widget.attrs["js_required"] = True
                    self.fields[field].help_text = required_help_text()
                else:
                    self.fields[field].widget.attrs["required"] = True
                    self.fields[field].help_text = required_help_text()
            else:
                self.fields[field].widget.attrs["required"] = False
                self.fields[field].help_text = ""

    def _validate_metadata(self, cleaned_data: dict[str, Any] | None):
        """
        Validate the metadata of the given cleaned data.

        Check whether the combination of title and abstract is unique for the specific
        arXiv ID , journal, and article ID.

        :param cleaned_data: Dictionary representing the metadata to validate. May
            include keys such as "title" and "abstract". Can be None.
        :raises ArXivIDAlreadyUsedError: If the provided metadata is not unique for
            the given context.
        """
        title = cleaned_data.get("title")
        abstract = cleaned_data.get("abstract")
        if title and abstract:
            response_content = {
                "arxiv_id": self.instance.arxiv_id,
                "title": title,
                "abstract": abstract,
            }
            return check_article_unique(
                response_content=response_content,
                journal=self.instance.journal,
                article_id=self.instance.pk,
            )
        return True

    def clean(self):
        """
        Reject the submission if it duplicates an article already submitted to the journal.

        Runs the configured uniqueness check on the submitted title/abstract.
        """
        cleaned_data = super().clean()
        # if the paper has an arXiv id (and since we are past step 1), we know that the check has already been done
        if self.instance.arxiv_id:
            return cleaned_data
        if not self._validate_metadata(cleaned_data):
            raise ArticleAlreadySubmittedError

        return cleaned_data

    def save(self, commit=True, request=None):
        """
        Set article current step to the form step and save the metadata.

        License and rights (and the section for corrections) are restored after saving, because janeway
        may overwrite the license and section with the journal defaults.
        """
        # Workaround to store keywords after form save because utils.forms.KeywordModelForm.save clears the existing
        # keywords. We must use utils.forms.KeywordModelForm (through ArticleInfo) because we need the logic to
        # handle optional fields and this workaround is slightly better than reimplementing the optional fields logic.
        current_keywords = list(KeywordArticle.objects.filter(article=self.instance))
        self.instance.current_step = max(self.instance.current_step, self.step)
        super().save(commit=commit, request=request)
        self.instance.refresh_from_db()
        # for corrections we must restore the original section as janeway overwrites it in
        # submission.models.SubmissionConfiguration.handle_defaults
        if self._section and self._is_correction:
            self.instance.section = self._section
            self.instance.save(update_fields=["section"])
        # license and rights must be restored for every article, as janeway overwrites the license with the journal
        # default when the license is disabled in the submission configuration
        self.instance.license = self._license
        self.instance.rights = self._rights
        self.instance.save(update_fields=["license", "rights"])
        for keyword in current_keywords:
            KeywordArticle.objects.create(
                article=self.instance, keyword=keyword.keyword, order=keyword.order, weight=keyword.weight
            )
        return self.instance


class RevisionStep5Form(SubmissionStep5Form):
    def __init__(self, *args, **kwargs):
        """
        Remove language and section fields hidden because they cannot be changed by the author.
        """
        super().__init__(*args, **kwargs)
        if "language" in self.fields:
            del self.fields["language"]
        if "section" in self.fields:
            del self.fields["section"]

    def _validate_metadata(self, cleaned_data: dict[str, Any] | None):  # noqa: PLR6301 (overrides a method)
        """Skip the uniqueness check: the article already passed it when it was first submitted."""
        return True

    def save(self, commit=True, request=None):
        """
        Extend the save method to save data on revision_storage model.

        Section and language fields are overwritten from the original article value.

        :param commit: commit changes to database
        :return:
        """
        revision_storage = RevisionStorage.objects.get(article=self.instance)
        revision_storage.revision_step = max(revision_storage.revision_step, self.step)

        if "section" in self.fields and self.cleaned_data.get("section"):
            revision_storage.data["section"] = self.cleaned_data.get("section").pk
        else:
            revision_storage.data["section"] = self.instance.section.pk
        if "language" in self.fields and self.cleaned_data.get("language"):
            revision_storage.data["language"] = self.cleaned_data.get("language")
        else:
            revision_storage.data["language"] = self.instance.language
        revision_storage.data["title"] = self.cleaned_data.get("title")
        revision_storage.data["abstract"] = self.cleaned_data.get("abstract")

        revision_storage.save()

        return self.instance
