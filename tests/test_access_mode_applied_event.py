"""Tests for the ON_ACCESS_MODE_APPLIED event raised by ArticleSubmission.save()."""

from collections.abc import Iterator
from unittest.mock import MagicMock

import pytest
from events import logic as events_logic
from plugins.wjs_submission.events import SubmissionEvent
from plugins.wjs_submission.models import AccessMode, AccessModeJournal
from submission.models import Article, Licence


@pytest.fixture
def access_mode_journal(article: Article) -> AccessModeJournal:
    """Create an AccessModeJournal for the article's journal, with its own licence and copyright."""
    access_mode = AccessMode.objects.create(name="Test OA", code="test-oa", user_selectable=True)
    licence = Licence.objects.create(name="Test licence", short_name="test-licence", journal=article.journal)
    return AccessModeJournal.objects.create(
        access_mode=access_mode, journal=article.journal, licence=licence, copyright="Test copyright"
    )


@pytest.fixture
def handler() -> Iterator[MagicMock]:
    """
    Register a mock handler for ON_ACCESS_MODE_APPLIED and remove it after the test.

    Yields:
        The mock handler.

    """
    mock = MagicMock()
    events_logic.Events.register_for_event(SubmissionEvent.ON_ACCESS_MODE_APPLIED, mock)
    yield mock
    events_logic.Events.unregister_for_event(SubmissionEvent.ON_ACCESS_MODE_APPLIED, mock)


@pytest.mark.django_db
def test_event_raised_when_access_mode_is_applied(
    article: Article, access_mode_journal: AccessModeJournal, handler: MagicMock
):
    """Saving the submission data with an access mode applies it and raises the event with article and preset."""
    submission_data = article.submission_data
    submission_data.access_mode = access_mode_journal.access_mode
    submission_data.save()

    handler.assert_called_once()
    kwargs = handler.call_args.kwargs
    assert kwargs["article"] == article, "The event must carry the article"
    assert kwargs["access_mode_journal"] == access_mode_journal, "The event must carry the applied AccessModeJournal"
    assert kwargs["article"].rights == "Test copyright", "Rights must be already applied when the event is raised"


@pytest.mark.django_db
def test_event_raised_at_every_save(article: Article, access_mode_journal: AccessModeJournal, handler: MagicMock):
    """The event is raised at every save of the submission data, not only the first time."""
    submission_data = article.submission_data
    submission_data.access_mode = access_mode_journal.access_mode
    submission_data.save()
    submission_data.special_request = "something"
    submission_data.save()

    assert handler.call_count == 2, f"Expected one event per save, got {handler.call_count}"


@pytest.mark.django_db
def test_event_raised_also_with_overrides(
    article: Article, access_mode_journal: AccessModeJournal, handler: MagicMock
):
    """With the override flags set, licence and rights are kept, but the event is raised anyway."""
    article.rights = "Custom rights"
    article.save()
    submission_data = article.submission_data
    submission_data.access_mode = access_mode_journal.access_mode
    submission_data.license_override = True
    submission_data.rights_override = True
    submission_data.save()

    handler.assert_called_once()
    assert handler.call_args.kwargs["article"].rights == "Custom rights", "Overridden rights must be kept"


@pytest.mark.django_db
def test_event_not_raised_without_access_mode(article: Article, handler: MagicMock):
    """Without an access mode nothing is applied and no event is raised."""
    submission_data = article.submission_data
    submission_data.access_mode = None
    submission_data.save()

    handler.assert_not_called()


@pytest.mark.django_db
def test_event_not_raised_without_access_mode_journal(article: Article, handler: MagicMock):
    """An access mode not configured for the journal applies nothing and raises no event."""
    submission_data = article.submission_data
    submission_data.access_mode = AccessMode.objects.create(name="Unconfigured", code="unconfigured")
    submission_data.save()

    handler.assert_not_called()
