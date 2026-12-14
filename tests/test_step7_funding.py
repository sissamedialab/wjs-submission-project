"""Step 7 funding forms: the country is required, and a missing one can be filled in on edit."""

import pytest
from django.core.exceptions import ValidationError
from django.urls import reverse
from plugins.wjs_submission.models import RevisionStorage, RevisionSubmissionArticleFunding, SubmissionArticleFunding
from plugins.wjs_submission.step7.forms import AddFundingForm, RevisionAddFundingForm
from submission.models import Article


def _funding_data(**overrides) -> dict[str, str]:
    data = {
        "name": "Funder",
        "fundref_id": "",
        "funding_id": "",
        "funding_statement": "",
        "country": "Italy",
    }
    data.update(overrides)
    return data


def _existing_funding(form_class, article: Article, country: str):
    """Create a funding of the model edited by form_class, with the given country."""
    if form_class is RevisionAddFundingForm:
        revision_storage = RevisionStorage.objects.get_or_create(article=article)[0]
        return RevisionSubmissionArticleFunding.objects.create(
            revision_storage=revision_storage, name="Funder", country=country
        )
    return SubmissionArticleFunding.objects.create(article=article, name="Funder", country=country)


@pytest.fixture
def revision_storage(article: Article) -> RevisionStorage:
    return RevisionStorage.objects.create(article=article)


@pytest.mark.parametrize("form_class", [AddFundingForm, RevisionAddFundingForm])
@pytest.mark.django_db
def test_country_is_required(form_class, article: Article, revision_storage: RevisionStorage):
    """A funding without a country is rejected in both the submission and the revision form."""
    form = form_class(data=_funding_data(country=""), article=article)

    assert not form.is_valid(), "the form rejects an empty country"
    assert "country" in form.errors, "the error is reported on the country field"


@pytest.mark.django_db
def test_whitespace_country_is_rejected(article: Article):
    """A country made only of spaces counts as empty."""
    form = AddFundingForm(data=_funding_data(country="   "), article=article)

    assert "country" in form.errors, "a blank country is rejected"


@pytest.mark.parametrize("form_class", [AddFundingForm, RevisionAddFundingForm])
@pytest.mark.django_db
def test_country_is_marked_required(form_class, article: Article, revision_storage: RevisionStorage):
    """The country input carries the HTML required attribute."""
    form = form_class(article=article)

    assert form.fields["country"].widget.attrs.get("required") is True, "the country input is marked required"


@pytest.mark.parametrize("form_class", [AddFundingForm, RevisionAddFundingForm])
@pytest.mark.django_db
def test_empty_country_is_editable_on_edit(form_class, article: Article, revision_storage: RevisionStorage):
    """An existing funding without a country lets the author fill it in."""
    funding = _existing_funding(form_class, article, country="")

    form = form_class(data=_funding_data(country="Japan"), article=article, instance=funding)

    assert "readonly" not in form.fields["country"].widget.attrs, "an empty country is editable"
    assert form.is_valid(), form.errors
    form.save()
    funding.refresh_from_db()
    assert funding.country == "Japan", "the country filled in on edit is saved"


@pytest.mark.parametrize("form_class", [AddFundingForm, RevisionAddFundingForm])
@pytest.mark.django_db
def test_filled_country_stays_readonly_on_edit(form_class, article: Article, revision_storage: RevisionStorage):
    """An existing funding with a country keeps country, name and funder id read-only."""
    funding = _existing_funding(form_class, article, country="Italy")

    form = form_class(article=article, instance=funding)

    for field in ("country", "name", "fundref_id"):
        assert form.fields[field].widget.attrs.get("readonly") is True, f"{field} is read-only on edit"


@pytest.mark.django_db
def test_typeahead_prefill_without_country_shows_required_error(client, article: Article):
    """A registry funder without a country opens the modal asking for the country."""
    client.force_login(article.owner)

    response = client.get(
        reverse("add-funding", kwargs={"article_id": article.pk}),
        {"fundref_id": "https://doi.org/10.13039/501100000001", "name": "Funder"},
    )

    assert response.status_code == 200, "the funding modal is rendered"
    assert "country" in response.context["form"].errors, "the modal flags the missing country"


@pytest.mark.django_db
@pytest.mark.parametrize("form_class", [AddFundingForm, RevisionAddFundingForm])
def test_model_validation_rejects_empty_country(form_class, article: Article, revision_storage: RevisionStorage):
    """The country cannot be blank on either funding model, so admin and model forms require it too."""
    funding = _existing_funding(form_class, article, country="")

    with pytest.raises(ValidationError) as excinfo:
        funding.full_clean()

    assert "country" in excinfo.value.message_dict, "model validation reports the missing country"


@pytest.mark.django_db
def test_revision_funding_defaults_to_empty_strings(revision_storage: RevisionStorage):
    """A revision funding created without country and statement stores empty strings, never NULL."""
    funding = RevisionSubmissionArticleFunding.objects.create(revision_storage=revision_storage, name="Funder")
    funding.refresh_from_db()

    assert (funding.country, funding.funding_statement) == ("", ""), "country and statement default to empty strings"


@pytest.mark.django_db
def test_failed_edit_keeps_the_funding_being_edited(client, article: Article):
    """A rejected edit re-renders the modal still bound to the funding, so fixing it does not add a duplicate."""
    funding = SubmissionArticleFunding.objects.create(article=article, name="Funder", country="")
    client.force_login(article.owner)

    response = client.post(
        reverse("add-funding", kwargs={"article_id": article.pk}),
        {**_funding_data(country="   "), "funding_pk": funding.pk},
    )

    assert "country" in response.context["form"].errors, "the blank country is rejected"
    assert str(response.context["funding_pk"]) == str(funding.pk), "the re-rendered modal still edits the funding"
