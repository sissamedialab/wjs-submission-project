"""
Django management command to copy affiliations to author records of unpublished papers that have none.

Author records (FrozenAuthor) copy the profile affiliations only when they are created, so affiliations added to the
profile later in the submission never reached them (wjs/specs#3292). Corrections (errata/addenda) copied the original
paper's author records without their affiliations. This command fixes the existing unpublished papers:

- on a correction, an empty author record gets the affiliations of the matching author record on the original paper
  (same account, or same order and name for records without an account); if that record has none, it is skipped and
  reported, never filled from the profile;
- on any other paper, an empty author record linked to an account gets the profile affiliations.

Records that already have affiliations are left untouched. Without ``--apply`` the command only reports.

Usage:
    python manage.py refresh_frozen_author_affiliations [--apply]
"""

from core.models import ControlledAffiliation
from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import Exists, OuterRef, QuerySet
from plugins.wjs_submission.correction.links import correction_parent
from plugins.wjs_submission.correction.logic import copy_frozen_author_affiliations
from plugins.wjs_submission.workflow import is_correction
from submission.models import Article, FrozenAuthor


class Command(BaseCommand):
    help = "Copy affiliations to author records of unpublished papers that have none"

    def add_arguments(self, parser):  # noqa: PLR6301
        """
        Add command-line arguments.

        :param parser: The argument parser.
        """
        parser.add_argument(
            "--apply",
            action="store_true",
            help="Write changes; without it the command only reports (dry run)",
        )

    @staticmethod
    def _select_frozen_authors() -> QuerySet[FrozenAuthor]:
        """
        Return author records of unpublished papers without affiliations.

        :return: The candidate author records, ordered by article.
        """
        return (
            FrozenAuthor.objects.filter(article__date_published__isnull=True)
            .filter(~Exists(ControlledAffiliation.objects.filter(frozen_author=OuterRef("pk"))))
            .select_related("author", "article")
            .order_by("article_id", "pk")
        )

    @staticmethod
    def _original_record(frozen_author: FrozenAuthor, original: Article) -> FrozenAuthor | None:
        """
        Return the author record on the original paper matching a correction's author record, if it has affiliations.

        Records linked to an account are matched by account; the others by the order and name fields, which the
        correction setup copies verbatim.

        :param frozen_author: The correction's author record.
        :param original: The original paper of the correction.
        :return: The matching author record with affiliations, or None.
        """
        records = FrozenAuthor.objects.filter(article=original)
        if frozen_author.author_id:
            records = records.filter(author_id=frozen_author.author_id)
        else:
            records = records.filter(
                author__isnull=True,
                order=frozen_author.order,
                first_name=frozen_author.first_name,
                last_name=frozen_author.last_name,
            )
        return records.filter(Exists(ControlledAffiliation.objects.filter(frozen_author=OuterRef("pk")))).first()

    @staticmethod
    def _ids(article_ids: set[int]) -> str:
        """
        Format a set of paper IDs for the report.

        :param article_ids: The paper IDs.
        :return: The sorted, comma-separated IDs, or ``none``.
        """
        return ", ".join(str(article_id) for article_id in sorted(article_ids)) or "none"

    def handle(self, *args, **options):
        """
        Report the author records to fix and, with ``--apply``, copy the affiliations to them.

        :param args: Positional arguments (unused).
        :param options: Command options; ``apply`` enables writing.
        """
        originals = {}
        from_original, from_profile = [], []
        corrections_filled, corrections_skipped = set(), set()
        for frozen_author in self._select_frozen_authors():
            article = frozen_author.article
            if article.pk not in originals:
                originals[article.pk] = correction_parent(article) if is_correction(article) else None
            original = originals[article.pk]
            if original:
                source = self._original_record(frozen_author, original)
                if source:
                    from_original.append((source, frozen_author))
                    corrections_filled.add(article.pk)
                else:
                    corrections_skipped.add(article.pk)
            elif frozen_author.author and frozen_author.author.affiliations.exists():
                from_profile.append(frozen_author)

        article_ids = {frozen_author.article_id for frozen_author in from_profile} | corrections_filled
        self.stdout.write(
            f"{len(from_original) + len(from_profile)} author record(s) on {len(article_ids)} paper(s) to fix"
        )
        self.stdout.write(f"Paper IDs: {self._ids(article_ids)}")
        self.stdout.write(f"Corrections filled from the original paper: {self._ids(corrections_filled)}")
        self.stdout.write(
            f"Corrections skipped, no affiliations on the original paper: {self._ids(corrections_skipped)}"
        )

        if not options["apply"]:
            self.stdout.write("Dry run: no changes written. Re-run with --apply to fix.")
            return

        with transaction.atomic():
            for source, frozen_author in from_original:
                copy_frozen_author_affiliations(source, frozen_author)
            for frozen_author in from_profile:
                frozen_author.author.snapshot_affiliations(frozen_author)
        self.stdout.write("Done.")
