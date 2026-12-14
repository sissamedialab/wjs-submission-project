from copy import copy
from typing import Any

from django import forms
from django.db import transaction
from django.utils.translation import gettext_lazy as _
from plugins.wjs_submission.workflow import is_revision_full
from submission.models import Article

from ..helpers.forms import required_help_text
from ..models import (
    AccessMode,
    RevisionStorage,
    RevisionSubmissionArticleFunding,
    SubmissionArticleFunding,
)


class SubmissionStep7Form(forms.ModelForm):
    access_mode = forms.ModelChoiceField(queryset=AccessMode.objects.none(), required=True)
    special_request = forms.CharField(
        label=_("If you require a special copyright/licence, please write them here:"),
        widget=forms.Textarea(attrs={"rows": 3}),
        required=False,
    )

    class Meta:
        model = Article
        fields = []

    def __init__(self, *args, **kwargs):
        """
        Initialise the ArticleInfo form and assign proper attributes to set required fields.
        """
        self.step = kwargs.pop("step")
        self.journal = kwargs.pop("journal")
        self.configuration = kwargs.pop("configuration")
        kwargs = self._inject_configuration_values(kwargs)
        super().__init__(*args, **kwargs)
        self._setup_fields()

    def _inject_configuration_values(self, kwargs):
        """
        Set initial values for fields based on configuration.

        :param kwargs: Form kwargs
        :return: Updated kwargs
        """
        if not self.configuration:
            return kwargs
        if kwargs.get("instance") and kwargs.get("instance").pk:
            kwargs["initial"]["access_mode"] = self._get_submission_data_fields(kwargs.get("instance")).get(
                "access_mode"
            )
            kwargs["initial"]["special_request"] = self._get_submission_data_fields(kwargs.get("instance")).get(
                "special_request"
            )
        access_mode = self.configuration.access_mode
        if "access_mode" not in kwargs["initial"] or not kwargs["initial"]["access_mode"]:
            kwargs["initial"]["access_mode"] = access_mode
        # form data is overwritten with the configuration only if the access mode is not customisable by the user
        # in the form UI
        if not self.configuration.user_can_select_access_mode:
            if "data" in kwargs:
                kwargs["data"] = copy(kwargs["data"])
                kwargs["data"]["access_mode"] = access_mode
            kwargs["initial"] = copy(kwargs["initial"])
            kwargs["initial"]["access_mode"] = access_mode
        return kwargs

    @staticmethod
    def _get_submission_data_fields(article: Article) -> dict[str, Any]:
        """
        Extract submission data fields from an article.

        Checks if the article has a full revision and either returns the
        revision storage data or constructs a dictionary with submission data
        fields for incomplete revisions.

        :param article: The article instance to extract submission data from.
        :type article: Article
        :return: A dictionary containing the submission data fields.
        :rtype: dict[str, Any]
        """
        if is_revision_full(article):
            return article.revisionstorage.data
        return {
            "access_mode": article.submission_data.access_mode_id,
            "special_request": article.submission_data.special_request,
        }

    def _setup_fields(self):
        """
        Configure fields according to access mode configuration.
        """
        if self.configuration:
            if self.configuration.user_can_select_access_mode:
                self.fields["access_mode"].queryset = AccessMode.objects.filter(
                    parameters__journal=self.journal, user_selectable=True
                )
            else:
                if self.configuration.access_mode:
                    self.fields["access_mode"].queryset = AccessMode.objects.filter(
                        pk=self.configuration.access_mode.pk
                    )
                else:
                    self.fields["access_mode"].queryset = AccessMode.objects.filter(
                        parameters__journal=self.journal, user_selectable=False
                    )
                self.fields["access_mode"].widget = forms.HiddenInput()
        else:
            self.fields["access_mode"].required = False
        for field in self.fields:
            if self.fields[field].required:
                self.fields[field].widget.attrs["required"] = True
                self.fields[field].help_text = required_help_text()

    def save(self, commit=True):
        """
        Extend the save method to set additional data.

        :param commit: commit changes to database
        :return:
        """
        self.instance.current_step = max(self.instance.current_step, self.step)
        instance = super().save(commit=commit)
        instance.submission_data.access_mode = self.cleaned_data["access_mode"]
        instance.submission_data.special_request = self.cleaned_data["special_request"]
        instance.submission_data.save()
        return instance


class AddFundingForm(forms.ModelForm):
    class Meta:
        model = SubmissionArticleFunding
        fields = ["country", "name", "fundref_id", "funding_id", "funding_statement", "article"]
        labels = {
            "country": "Country of Funding",
        }
        widgets = {
            "article": forms.HiddenInput(),
            "funding_statement": forms.Textarea(attrs={"rows": 4}),
        }

    def __init__(self, *args, **kwargs):
        """
        Initialize the instance and its attributes.

        Sets up default and instance-specific initial values for form fields. Provides functionality to support
        both creation (when an article is being assigned funding) and edit modes (when modifying the
        funding information for an article). The country is always required. On edit, name and funder id are
        read-only, and so is the country unless it is empty, so that the author can fill in a missing one.

        :param args: Positional arguments passed to the parent class.
        :type args: tuple
        :param kwargs: Keyword arguments containing initialization data such as article
                       information, funding details, and other metadata.
        :type kwargs: dict
        """
        self.is_revision = kwargs.pop("is_revision", False)
        self.article = kwargs.pop("article")
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            self.fields["name"].widget.attrs["readonly"] = True
            self.fields["fundref_id"].widget.attrs["readonly"] = True
            if self.instance.country:
                self.fields["country"].widget.attrs["readonly"] = True
        self.data = self.data.copy()
        self.data["article_id"] = self.article.pk
        self.data["article"] = self.article
        for field in self.fields:
            if self.fields[field].required:
                self.fields[field].widget.attrs["required"] = True
                self.fields[field].help_text = required_help_text()


class RevisionAddFundingForm(AddFundingForm):
    class Meta:
        model = RevisionSubmissionArticleFunding
        fields = ["country", "name", "fundref_id", "funding_id", "funding_statement", "revision_storage"]
        widgets = {
            "funding_statement": forms.Textarea(attrs={"rows": 4}),
        }

    def __init__(self, *args, **kwargs):
        """
        Initialize the instance and its attributes.

        Force revision_storage data from article instance.

        :param args: Positional arguments passed to the parent class.
        :type args: tuple
        :param kwargs: Keyword arguments containing initialization data such as article
                       information, funding details, and other metadata.
        :type kwargs: dict
        """
        super().__init__(*args, **kwargs)
        self.data = self.data.copy()
        self.data["revision_storage_id"] = self.article.revisionstorage.pk
        self.data["revision_storage"] = self.article.revisionstorage


class RevisionStep7Form(SubmissionStep7Form):
    def __init__(self, *args, **kwargs):
        """
        Initialize a custom form with pre-filled initial data based on revision storage.

        The constructor fetches the associated `RevisionStorage` object for the given `Article` instance
        and initializes specific form fields using data from the `RevisionStorage`.

        :param args: Positional arguments passed to the superclass initializer.
        :type args: tuple
        :param kwargs: Keyword arguments passed to the superclass initializer. It must contain the key
            `instance`, which refers to an `Article` instance.
        :type kwargs: dict
        """
        self.revision_storage = RevisionStorage.objects.get(article=kwargs["instance"])
        kwargs.setdefault("initial", {})
        for field in self.base_fields:
            kwargs["initial"][field] = self.revision_storage.data.get(field, None)
        self.revision_full = kwargs.pop("revision_full", False)
        self.revision_metadata = kwargs.pop("revision_metadata", False)
        self.revision_confirm = kwargs.pop("revision_confirm", False)
        super().__init__(*args, **kwargs)
        if not self._authors_can_be_changed:
            self.fields["access_mode"].disabled = True

    @property
    def _authors_can_be_changed(self):
        return self.revision_full or self.revision_metadata

    def clean_access_mode(self) -> AccessMode | None:
        """
        Clean and return the appropriate access mode.

        During a full revision the input data is used, otherwise the `access_mode` value stored in `revision_storage`
        is taken, because the field is disabled.

        :returns: The determined access mode, or None if not available.
        :rtype: AccessMode | None
        """
        access_mode = self.cleaned_data.get("access_mode")
        if self._authors_can_be_changed:
            return access_mode
        return self.instance.submission_data.access_mode

    def save(self, commit=True):
        """
        Extend the save method to save data on revision_storage model.

        :param commit: commit changes to database
        :return:
        """
        with transaction.atomic():
            revision_storage = RevisionStorage.objects.select_for_update().get(article=self.instance)
            revision_storage.revision_step = max(revision_storage.revision_step, self.step)

            revision_storage.data["access_mode"] = self.cleaned_data.get("access_mode").pk
            revision_storage.data["special_request"] = self.cleaned_data.get("special_request")

            revision_storage.save()

        return self.instance


class CorrectionStep7Form(SubmissionStep7Form):
    """
    Form for step 7 of a correction (erratum/addendum) submission.

    Only ``special_request`` is editable; ``access_mode`` is pre-set during setup and must not be changed.
    """

    def __init__(self, *args, **kwargs):
        """Initialize the correction step 7 form, disabling pre-set fields."""
        super().__init__(*args, **kwargs)
        # Disable the access_mode field for corrections: it was pre-set during
        # SetupCorrectionStorage._populate_metadata().
        self.fields["access_mode"].disabled = True
        self.fields["access_mode"].widget.attrs["readonly"] = True
