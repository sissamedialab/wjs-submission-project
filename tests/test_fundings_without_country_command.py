"""Management command exporting fundings without a country and loading the filled-in file back."""

import csv
import io
from pathlib import Path

import pytest
from django.core.management import CommandError, call_command
from plugins.wjs_submission.models import RevisionStorage, RevisionSubmissionArticleFunding, SubmissionArticleFunding
from submission.models import Article

COMMAND = "fundings_without_country"


def _export(*args) -> list[dict[str, str]]:
    out = io.StringIO()
    call_command(COMMAND, *args, stdout=out)
    return list(csv.DictReader(io.StringIO(out.getvalue())))


def _write_csv(path: Path, rows: list[dict[str, str]]) -> Path:
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return path


@pytest.fixture
def fundings(article: Article) -> dict[str, object]:
    revision_storage = RevisionStorage.objects.create(article=article)
    return {
        "submission_empty": SubmissionArticleFunding.objects.create(
            article=article, name="Empty funder", fundref_id="https://doi.org/10.13039/1", country=""
        ),
        "submission_blank": SubmissionArticleFunding.objects.create(
            article=article, name="Blank funder", country="  "
        ),
        "submission_filled": SubmissionArticleFunding.objects.create(article=article, name="Filled", country="Italy"),
        "revision_empty": RevisionSubmissionArticleFunding.objects.create(
            revision_storage=revision_storage, name="Revision funder", country=""
        ),
        "revision_filled": RevisionSubmissionArticleFunding.objects.create(
            revision_storage=revision_storage, name="Revision filled", country="France"
        ),
    }


@pytest.mark.django_db
def test_export_lists_only_fundings_without_country(fundings: dict[str, object], article: Article):
    """Both funding tables are exported, only rows whose country is empty or blank."""
    rows = _export()

    exported = {(row["model"], int(row["pk"])) for row in rows}
    expected = {
        ("submission", fundings["submission_empty"].pk),
        ("submission", fundings["submission_blank"].pk),
        ("revision", fundings["revision_empty"].pk),
    }
    assert exported == expected, "only fundings without a country are exported"
    first = next(row for row in rows if int(row["pk"]) == fundings["submission_empty"].pk)
    assert first["journal"] == article.journal.code, "the journal code is exported"
    assert first["article_id"] == str(article.pk), "the article id is exported"
    assert first["fundref_id"] == "https://doi.org/10.13039/1", "the funder id is exported to help filling the country"
    assert not first["country"], "the country column is left empty, to be filled in"


@pytest.mark.django_db
def test_export_to_file(fundings: dict[str, object], tmp_path: Path):
    """--output writes the CSV to the given file."""
    target = tmp_path / "fundings.csv"

    call_command(COMMAND, "--output", str(target), stdout=io.StringIO())

    with target.open() as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 3, "the file holds every funding without a country"


@pytest.mark.django_db
def test_apply_sets_filled_countries(fundings: dict[str, object], tmp_path: Path):
    """--apply saves the countries filled in the file and skips the rows still empty."""
    rows = _export()
    for row in rows:
        if row["model"] == "submission" and int(row["pk"]) == fundings["submission_empty"].pk:
            row["country"] = "Germany"
        if row["model"] == "revision":
            row["country"] = " Spain "
    source = _write_csv(tmp_path / "filled.csv", rows)

    call_command(COMMAND, "--apply", str(source), stdout=io.StringIO())

    for funding in fundings.values():
        funding.refresh_from_db()
    assert fundings["submission_empty"].country == "Germany", "the filled submission funding is updated"
    assert fundings["revision_empty"].country == "Spain", "the filled revision funding is updated, stripped"
    assert fundings["submission_blank"].country == "  ", "a row left empty in the file is not touched"


@pytest.mark.django_db
def test_apply_does_not_overwrite_an_existing_country(fundings: dict[str, object], tmp_path: Path):
    """A funding that got a country after the export keeps it."""
    rows = [
        {"model": "submission", "pk": str(fundings["submission_filled"].pk), "country": "Germany"},
    ]
    source = _write_csv(tmp_path / "filled.csv", rows)

    call_command(COMMAND, "--apply", str(source), stdout=io.StringIO())

    fundings["submission_filled"].refresh_from_db()
    assert fundings["submission_filled"].country == "Italy", "an existing country is never overwritten"


@pytest.mark.django_db
def test_apply_rejects_unknown_model(fundings: dict[str, object], tmp_path: Path):
    """A row with an unknown model aborts the import before any change."""
    rows = [
        {"model": "submission", "pk": str(fundings["submission_empty"].pk), "country": "Germany"},
        {"model": "other", "pk": "1", "country": "Spain"},
    ]
    source = _write_csv(tmp_path / "filled.csv", rows)

    with pytest.raises(CommandError):
        call_command(COMMAND, "--apply", str(source), stdout=io.StringIO())

    fundings["submission_empty"].refresh_from_db()
    assert not fundings["submission_empty"].country, "nothing is saved when the file is invalid"
