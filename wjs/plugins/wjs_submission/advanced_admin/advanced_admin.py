from urllib.parse import urlencode

from django.contrib import admin, messages
from django.contrib.admin.widgets import RelatedFieldWidgetWrapper
from django.http import HttpRequest
from django.shortcuts import redirect, render, reverse
from django.urls import path
from django.utils.translation import gettext_lazy as _
from wjs.advanced_admin.admin import ArticleSearchFilterMixin, advanced_admin_site

from ..models import (
    ArticleCollaboration,
    ArticleSubmission,
    Collaboration,
    WhitelistedCorrespondenceAuthors,
)
from .forms import ArticleSubmissionAdminForm, CollaborationMergeForm


class ParamsWrapper(RelatedFieldWidgetWrapper):
    def __init__(self, wrapper, extra):
        """
        Add wrapper to wrap some extra context to url params.
        """
        super().__init__(
            wrapper.widget,
            wrapper.rel,
            wrapper.admin_site,
            wrapper.can_add_related,
            wrapper.can_change_related,
            wrapper.can_delete_related,
            wrapper.can_view_related,
        )
        self.extra = extra

    def get_context(self, name, value, attrs):
        """
        Add extra context to url params.
        """
        ctx = super().get_context(name, value, attrs)
        ctx["url_params"] += "&" + urlencode(self.extra)
        return ctx


class CollaborationProxy(Collaboration):
    class Meta:
        proxy = True
        verbose_name = _("Manage collaboration")
        verbose_name_plural = _("Manage collaborations")


class ArticleCollaborationInline(admin.TabularInline):
    model = ArticleCollaboration
    extra = 1
    raw_id_fields = ("article",)
    autocomplete_fields = ("article",)
    fields = ("article", "relation", "order")


@admin.register(CollaborationProxy, site=advanced_admin_site)
class CollaborationAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "short_name",
        "institutional_email",
        "public_listing",
        "creator",
        "linked_account",
        "article_list",
    )
    list_filter = ("public_listing", "cluster", "author_list_mode", "collaboration_list_mode")
    search_fields = (
        "name",
        "short_name",
        "institutional_email",
        "address",
        "notes",
        "logo_name",
        "articles__article__title",
        "articles__article__identifier__identifier",
    )
    raw_id_fields = ("logo", "creator", "linked_account")
    ordering = ("name",)
    change_list_template = "admin/wjs_submission/collaboration/change_list.html"
    inlines = [ArticleCollaborationInline]

    @admin.display(description="Articles")
    def article_list(self, obj):  # noqa: PLR6301
        """Return a comma-separated list of the first five article titles for this collaboration."""
        return ", ".join(obj.articles.values_list("article__title", flat=True)[:5])

    def get_urls(self):
        """
        Extend the default admin URL set with a custom route for merging collaborations.

        Add the "merge/" endpoint, mapped to `merge_view`, under this admin site.
        """
        urls = super().get_urls()
        custom_urls = [
            path("merge/", self.admin_site.admin_view(self.merge_view), name="wjs_submission_collaboration_merge"),
        ]
        return custom_urls + urls

    def changelist_view(self, request, extra_context=None):
        """
        Inject the merge view URL into the changelist context.

        Ensure the template can access the merge action link via `merge_url`.
        """
        merge_url = reverse("advanced_admin:wjs_submission_collaboration_merge")
        extra_context = extra_context or {}
        extra_context["merge_url"] = merge_url
        return super().changelist_view(request, extra_context=extra_context)

    def merge_view(self, request):
        """
        Handle the merge operation between two Collaboration objects.

        If the submitted form is valid, reassign all Articles linked to the merged Collaboration
        to the kept one, delete the merged Collaboration, and display a success message.
        Otherwise, render the merge form template.
        """
        form = CollaborationMergeForm(request.POST or None)
        if request.method == "POST" and form.is_valid():
            kept = form.cleaned_data["kept"]
            merged = form.cleaned_data["merged"]

            for ac in merged.articles.all():
                if ArticleCollaboration.objects.filter(article=ac.article, collaboration=kept).exists():
                    continue
                ArticleCollaboration.objects.create(
                    article=ac.article,
                    collaboration=kept,
                    relation=ac.relation,
                    order=Collaboration.next_collaboration_sort(ac.article),
                )

            merged.delete()
            messages.success(request, f"Merged '{merged}' into '{kept}'.")
            return redirect("..")

        context = {
            **self.admin_site.each_context(request),
            "form": form,
            "title": "Merge two collaborations",
        }
        return render(request, "admin/wjs_submission/collaboration/merge_collaborations.html", context)


@admin.register(ArticleSubmission, site=advanced_admin_site)
class ArticleSubmissionAdmin(ArticleSearchFilterMixin, admin.ModelAdmin):
    form = ArticleSubmissionAdminForm

    fields = (
        "cover_letter_file",
        "access_mode",
        "affiliation",
        "license_override",
        "article_license",
        "rights_override",
        "article_rights",
        "special_request",
    )
    autocomplete_fields = ("cover_letter_file",)
    readonly_fields = ("special_request",)

    list_display = ["article_title", "pubid", "article_journal", "state"]
    ordering = ("-pk",)
    article_lookup_prefix = "article__"

    def formfield_for_dbfield(self, db_field, request, **kwargs):
        """
        Add article id in widget.
        """
        ff = super().formfield_for_dbfield(db_field, request, **kwargs)
        if db_field.name == "cover_letter_file":
            object_id = request.resolver_match.kwargs.get("object_id")
            if object_id:
                article_id = self.model.objects.get(id=object_id).article.id
                ff.widget = ParamsWrapper(ff.widget, {"article": article_id})
        return ff

    def has_add_permission(self, request: HttpRequest) -> bool:  # noqa: PLR6301
        """
        Determine if the user has permission to add an object.

        Current implementation blocks all users from adding new ArticleSubmission.

        :param request: The HTTP request object containing user information and metadata
        :type request: HttpRequest
        :return: False indicating that the user does not have permission to add
        :rtype: bool
        """
        return False

    def state(self, obj: ArticleSubmission) -> str:  # noqa: PLR6301
        """
        Retrieve the display name of the current state of the object's article workflow.

        :param obj: The object whose article workflow state display name is retrieved
        :type obj: ArticleSubmission
        :return: The display name of the current state of the object's article workflow
        :rtype: str
        """
        return obj.article.articleworkflow.get_state_display()

    def article_title(self, obj: ArticleSubmission) -> str:  # noqa: PLR6301
        """
        Retrieve the title of the object's article.

        :param obj: The object whose article title is retrieved
        :type obj: ArticleSubmission
        :return: The article title of the object's article
        :rtype: str
        """
        return obj.article.title

    def article_journal(self, obj: ArticleSubmission) -> str:  # noqa: PLR6301
        """
        Retrieve the journal of the object's article.

        :param obj: The object whose workflow state display name is retrieved
        :type obj: ArticleSubmission
        :return: The journal of the object's article
        :rtype: str
        """
        return obj.article.journal

    def pubid(self, obj: ArticleSubmission) -> str:  # noqa: PLR6301
        """
        Retrieve the pubid of the ArticleSubmission.article.

        :param obj: The object whose article pubid is retrieved
        :type obj: ArticleSubmission
        :return: The pubid of the article
        :rtype: str
        """
        return obj.article.get_pubid()


@admin.register(WhitelistedCorrespondenceAuthors, site=advanced_admin_site)
class WhitelistedCorrespondenceAuthorsAdmin(admin.ModelAdmin):
    """Let EOs whitelist users as correspondence authors, bypassing the profile validation."""

    list_display = ("user", "journal", "validity_start_date", "validity_stop_date")
    search_fields = ("user__email", "user__first_name", "user__last_name")
    list_filter = ["journal"]
    raw_id_fields = ("user",)
