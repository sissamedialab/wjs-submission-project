"""
Submission workflow.
"""


class SubmissionEvent:
    ON_ACCESS_MODE_SELECTION = "on_access_mode_selection"

    # This event is triggered every time ArticleSubmission.save() applies the access mode of the article, i.e. sets
    # the article licence and rights from the journal's AccessModeJournal unless license_override/rights_override are
    # set (the event is triggered also when they are set).
    # It is triggered at every save of an ArticleSubmission that has an access mode, not only once per submission:
    # handlers must be idempotent.
    # kwargs: article, access_mode_journal
    ON_ACCESS_MODE_APPLIED = "on_access_mode_applied"

    # This event will be triggered at the end of the submission of a revision.
    # This event should trigger the journal-specific logic related to revision-submission
    # (notifications, etc.)
    # The logic itself is then in charge of emitting
    # - ON_REVISIONS_COMPLETE and
    # - ON_WORKFLOW_ELEMENT_COMPLETE
    ON_REVISION_SUBMISSION_COMPLETED = "on_revision_submission_completed"
