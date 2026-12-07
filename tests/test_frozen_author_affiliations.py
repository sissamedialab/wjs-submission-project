import io

import pytest
from core.models import Account, ControlledAffiliation, Organization, OrganizationName
from django.core.management import call_command
from django.test import Client
from django.urls import reverse
from submission.models import Article, FrozenAuthor

from .conftest import _user


def _organization(name: str) -> Organization:
    """Create an organization with a display name."""
    organization = Organization.objects.create()
    OrganizationName.objects.create(value=name, ror_display_for=organization)
    return organization


def _user_without_affiliations(name: str) -> Account:
    """Create a user whose profile has no affiliation."""
    user = _user(name)
    user.affiliations.delete()
    return user


def _add_profile_affiliation(account: Account, organization_name: str) -> ControlledAffiliation:
    """Add a primary affiliation to the account profile."""
    return ControlledAffiliation.objects.create(
        account=account, is_primary=True, organization=_organization(organization_name)
    )


@pytest.fixture
def owner_without_affiliation(article: Article) -> Account:
    """
    Make a profile-less owner the corresponding author, snapshotted as at step 1.

    The owner's FrozenAuthor is created while the profile has no affiliation, then an affiliation is added to the
    profile, as happens when step 4 sends the corresponding author to complete it.
    """
    owner = _user_without_affiliations("owner")
    article.owner = owner
    article.correspondence_author = owner
    article.save()
    owner.snapshot_as_author(article)
    _add_profile_affiliation(owner, "Owner University")
    return owner


def _post_step4(client: Client, article: Article, owner: Account) -> None:
    """Save step 4 as the owner, keeping the owner as corresponding author."""
    client.force_login(owner)
    url = reverse("wjs_submission_4", kwargs={"article_id": article.pk})
    response = client.post(
        url,
        {
            "affiliation": str(owner.primary_affiliation().pk),
            "correspondence_author": str(owner.pk),
            "collaboration_relation": "none",
        },
    )
    assert response.status_code == 302, "Step 4 save should redirect to the next step"


@pytest.mark.django_db
def test_step4_save_copies_affiliation_added_after_step1(client, article, owner_without_affiliation):
    owner = owner_without_affiliation
    assert not owner.frozen_author(article).affiliations.exists(), "Precondition: step 1 snapshot is empty"

    _post_step4(client, article, owner)

    frozen_affiliations = owner.frozen_author(article).affiliations
    assert frozen_affiliations.count() == 1, "The profile affiliation should be copied to the author record"
    assert frozen_affiliations.get().organization == owner.primary_affiliation().organization, "Wrong organization"


@pytest.mark.django_db
def test_step4_save_copies_coauthor_affiliations(client, article, owner_without_affiliation):
    coauthor = _user_without_affiliations("co")
    FrozenAuthor.objects.create(article=article, author=coauthor, order=2)
    _add_profile_affiliation(coauthor, "Coauthor Institute")

    _post_step4(client, article, owner_without_affiliation)

    frozen_affiliations = coauthor.frozen_author(article).affiliations
    assert frozen_affiliations.count() == 1, "The co-author profile affiliation should be copied too"
    assert frozen_affiliations.get().organization == coauthor.primary_affiliation().organization, "Wrong organization"


@pytest.mark.django_db
def test_step4_save_keeps_frozen_names_and_order(client, article, owner_without_affiliation):
    frozen_author = owner_without_affiliation.frozen_author(article)
    frozen_author.first_name = "Frozen"
    frozen_author.last_name = "Name"
    frozen_author.order = 5
    frozen_author.save()

    _post_step4(client, article, owner_without_affiliation)

    frozen_author.refresh_from_db()
    assert (frozen_author.first_name, frozen_author.last_name) == ("Frozen", "Name"), "Names must not be refreshed"
    assert frozen_author.order == 5, "Author order must not change"


@pytest.mark.django_db
def test_step4_save_skips_authors_without_account(client, article, owner_without_affiliation):
    external = FrozenAuthor.objects.create(article=article, author=None, first_name="Ext", last_name="Ernal", order=3)
    ControlledAffiliation.objects.create(frozen_author=external, organization=_organization("External Lab"))

    _post_step4(client, article, owner_without_affiliation)

    assert external.affiliations.count() == 1, "Authors not linked to an account keep their affiliations"


def _run_command(**options) -> str:
    """Run the data-fix command and return its output."""
    out = io.StringIO()
    call_command("refresh_frozen_author_affiliations", stdout=out, **options)
    return out.getvalue()


@pytest.fixture
def empty_frozen_author(article: Article) -> FrozenAuthor:
    """Create an author record on an unpublished article, with no affiliations while the account has one."""
    account = _user_without_affiliations("empty")
    frozen_author = FrozenAuthor.objects.create(article=article, author=account, order=10)
    _add_profile_affiliation(account, "Empty University")
    return frozen_author


@pytest.mark.django_db
def test_command_dry_run_by_default(article, empty_frozen_author):
    output = _run_command()

    assert not empty_frozen_author.affiliations.exists(), "Dry run must not write anything"
    assert "1 author record(s) on 1 paper(s)" in output, output
    assert f"Paper IDs: {article.pk}" in output, output
    assert "Dry run" in output, output


@pytest.mark.django_db
def test_command_apply_copies_affiliations(empty_frozen_author):
    _run_command(apply=True)

    frozen_affiliations = empty_frozen_author.affiliations
    assert frozen_affiliations.count() == 1, "The profile affiliation should be copied with --apply"
    expected = empty_frozen_author.author.primary_affiliation().organization
    assert frozen_affiliations.get().organization == expected, "Wrong organization"


@pytest.mark.django_db
def test_command_skips_published_articles(published_article):
    account = _user_without_affiliations("published")
    frozen_author = FrozenAuthor.objects.create(article=published_article, author=account, order=10)
    _add_profile_affiliation(account, "Published University")

    output = _run_command(apply=True)

    assert not frozen_author.affiliations.exists(), "Published papers must not be touched"
    assert "0 author record(s) on 0 paper(s)" in output, output


@pytest.mark.django_db
def test_command_skips_records_with_affiliations(article):
    account = _user_without_affiliations("edited")
    frozen_author = FrozenAuthor.objects.create(article=article, author=account, order=10)
    _add_profile_affiliation(account, "Profile University")
    hand_added = ControlledAffiliation.objects.create(
        frozen_author=frozen_author, organization=_organization("Hand Added Lab")
    )

    _run_command(apply=True)

    assert list(frozen_author.affiliations) == [hand_added], "Existing affiliations on the record must be kept"


@pytest.mark.django_db
def test_command_skips_authors_without_account_or_profile_affiliations(article):
    external = FrozenAuthor.objects.create(article=article, author=None, first_name="Ext", last_name="Ernal", order=10)
    no_profile = FrozenAuthor.objects.create(article=article, author=_user_without_affiliations("bare"), order=11)

    output = _run_command(apply=True)

    assert not external.affiliations.exists(), "Authors without account are skipped"
    assert not no_profile.affiliations.exists(), "Authors whose profile has no affiliation are skipped"
    assert "0 author record(s) on 0 paper(s)" in output, output


@pytest.fixture
def correction(article: Article, published_article: Article) -> Article:
    """Turn the unpublished article into an erratum of the published one."""
    hydra_models = pytest.importorskip("plugins.hydra.models", reason="hydra plugin not installed")
    hydra_models.LinkedArticle.objects.create(
        from_article=published_article, to_article=article, relationship="erratum"
    )
    return article


@pytest.mark.django_db
def test_command_fills_correction_from_original(correction, published_article):
    account = _user_without_affiliations("corrected")
    original = FrozenAuthor.objects.create(article=published_article, author=account, order=10)
    original_affiliation = ControlledAffiliation.objects.create(
        frozen_author=original, organization=_organization("Original University")
    )
    target = FrozenAuthor.objects.create(article=correction, author=account, order=10)
    _add_profile_affiliation(account, "Current University")

    output = _run_command(apply=True)

    organizations = list(target.affiliations.values_list("organization", flat=True))
    assert organizations == [original_affiliation.organization_id], "Corrections copy from the original paper"
    assert f"Corrections filled from the original paper: {correction.pk}" in output, output


@pytest.mark.django_db
def test_command_fills_correction_author_without_account(correction, published_article):
    original = FrozenAuthor.objects.create(
        article=published_article, author=None, first_name="Ext", last_name="Ernal", order=10
    )
    ControlledAffiliation.objects.create(frozen_author=original, organization=_organization("External Lab"))
    target = FrozenAuthor.objects.create(
        article=correction, author=None, first_name="Ext", last_name="Ernal", order=10
    )

    _run_command(apply=True)

    assert target.affiliations.count() == 1, "Authors without account are matched by order and name"


@pytest.mark.django_db
def test_command_skips_correction_when_original_has_none(correction, published_article):
    account = _user_without_affiliations("unfixable")
    FrozenAuthor.objects.create(article=published_article, author=account, order=10)
    target = FrozenAuthor.objects.create(article=correction, author=account, order=10)
    _add_profile_affiliation(account, "Current University")

    output = _run_command(apply=True)

    assert not target.affiliations.exists(), "No fallback to the profile for corrections"
    assert f"Corrections skipped, no affiliations on the original paper: {correction.pk}" in output, output
