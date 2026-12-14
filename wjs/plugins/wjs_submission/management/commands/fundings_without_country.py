"""
Export the fundings without a country to CSV, and load the countries filled in that file back.

Both submission fundings and revision fundings are exported. Fill the ``country`` column (the ``fundref_id`` column
helps looking the funder up in Crossref) and load the file with ``--apply``: rows left empty are skipped, and a
funding that got a country in the meantime is never overwritten.

Usage:
    python manage.py fundings_without_country [--output fundings.csv]
    python manage.py fundings_without_country --apply fundings.csv
"""

import csv
import sys
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from plugins.wjs_submission.models import RevisionSubmissionArticleFunding, SubmissionArticleFunding
from submission.models import Article

FIELDNAMES = ["model", "pk", "journal", "article_id", "name", "fundref_id", "country"]
MODELS = {
    "submission": SubmissionArticleFunding,
    "revision": RevisionSubmissionArticleFunding,
}
# _meta is Django's public model API, despite the underscore
COUNTRY_MAX_LENGTH = SubmissionArticleFunding._meta.get_field("country").max_length  # noqa: SLF001


class Command(BaseCommand):
    help = "Export the fundings without a country to CSV, or load the filled-in CSV back with --apply"

    def add_arguments(self, parser):  # noqa: PLR6301
        """Add the --output and --apply options, which are mutually exclusive."""
        group = parser.add_mutually_exclusive_group()
        group.add_argument("--output", type=Path, help="Write the CSV to this file instead of the standard output")
        group.add_argument("--apply", type=Path, help="Load the countries filled in this CSV file")

    @staticmethod
    def _row(
        model: str, funding: SubmissionArticleFunding | RevisionSubmissionArticleFunding, article: Article
    ) -> dict:
        """
        Build the CSV row of a funding, with the country column left empty.

        :param model: The key of the funding model in MODELS.
        :type model: str
        :param funding: The funding to export.
        :type funding: SubmissionArticleFunding | RevisionSubmissionArticleFunding
        :param article: The article the funding belongs to.
        :type article: Article
        :return: The CSV row.
        :rtype: dict
        """
        return {
            "model": model,
            "pk": funding.pk,
            "journal": article.journal.code if article.journal else "",
            "article_id": article.pk,
            "name": funding.name,
            "fundref_id": funding.fundref_id or "",
            "country": "",
        }

    def _export_rows(self) -> list[dict]:
        """
        Build one CSV row for each submission and revision funding without a country.

        :return: The rows, submission fundings first.
        :rtype: list[dict]
        """
        submission_fundings = SubmissionArticleFunding.objects.without_country().select_related("article__journal")
        revision_fundings = RevisionSubmissionArticleFunding.objects.without_country().select_related(
            "revision_storage__article__journal"
        )
        return [self._row("submission", funding, funding.article) for funding in submission_fundings] + [
            self._row("revision", funding, funding.revision_storage.article) for funding in revision_fundings
        ]

    def _export(self, output: Path | None) -> None:
        """
        Write the fundings without a country as CSV, to a file or to the standard output.

        :param output: The file to write, or None for the standard output.
        :type output: Path | None
        """
        handle = output.open("w", newline="") if output else self.stdout
        try:
            writer = csv.DictWriter(handle, fieldnames=FIELDNAMES)
            writer.writeheader()
            count = 0
            for row in self._export_rows():
                writer.writerow(row)
                count += 1
        finally:
            if output:
                handle.close()
        if output:
            self.stdout.write(f"Exported {count} fundings without a country to {output}")
        else:
            sys.stderr.write(f"Exported {count} fundings without a country\n")

    @staticmethod
    def _read_filled_rows(source: Path) -> list[tuple[type, int, str]]:
        """
        Read and validate the filled-in CSV, keeping only the rows with a country.

        :param source: The CSV file to read.
        :type source: Path
        :return: The funding model, primary key and country of each filled row.
        :rtype: list[tuple[type, int, str]]
        :raises CommandError: If the file is missing or any row is invalid.
        """
        if not source.is_file():
            raise CommandError(f"File not found: {source}")
        filled = []
        with source.open(newline="") as handle:
            for line, row in enumerate(csv.DictReader(handle), start=2):
                country = (row.get("country") or "").strip()
                if not country:
                    continue
                model = MODELS.get(row.get("model", ""))
                if not model:
                    raise CommandError(f"Line {line}: unknown model {row.get('model')!r}")
                try:
                    pk = int(row.get("pk", ""))
                except ValueError:
                    raise CommandError(f"Line {line}: invalid pk {row.get('pk')!r}") from None
                if len(country) > COUNTRY_MAX_LENGTH:
                    raise CommandError(f"Line {line}: country longer than {COUNTRY_MAX_LENGTH} characters")
                filled.append((model, pk, country))
        return filled

    def _apply(self, source: Path) -> None:
        """
        Save the countries filled in the CSV on the fundings that still have none, in a single transaction.

        :param source: The filled-in CSV file.
        :type source: Path
        """
        filled = self._read_filled_rows(source)
        updated = 0
        with transaction.atomic():
            for model, pk, country in filled:
                updated += model.objects.without_country().filter(pk=pk).update(country=country)
        skipped = len(filled) - updated
        self.stdout.write(
            f"Updated {updated} fundings, skipped {skipped} (not found or already with a country)",
        )

    def handle(self, *args, **options):
        """Export the fundings without a country, or apply the filled-in file when --apply is given."""
        if options["apply"]:
            self._apply(options["apply"])
        else:
            self._export(options["output"])
