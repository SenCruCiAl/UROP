"""Session status rules (contracts/README.md section 1 crash rules + section 3). Pure stdlib.

created -> in_progress           on first event upload
created|in_progress -> completed|aborted|interrupted   via /end
interrupted -> aborted           ("End session"); resuming starts a NEW session, so an
                                 interrupted session can never become completed.
completed, aborted               terminal
"""
from __future__ import annotations

STATUSES = ("created", "in_progress", "completed", "interrupted", "aborted")
END_STATUSES = ("completed", "aborted", "interrupted")

_END_FROM = {
    "created": {"completed", "aborted", "interrupted"},
    "in_progress": {"completed", "aborted", "interrupted"},
    "interrupted": {"aborted"},
    "completed": set(),
    "aborted": set(),
}


class TransitionError(ValueError):
    pass


def end_transition(current: str, requested: str) -> str | None:
    """Status after an /end request. Returns None when it is an idempotent repeat (no change).
    Raises TransitionError when the change is not allowed."""
    if requested not in END_STATUSES:
        raise TransitionError(f"status must be one of {END_STATUSES}")
    if current == requested:
        return None
    if requested not in _END_FROM[current]:
        raise TransitionError(f"cannot end a {current} session as {requested}")
    return requested


def status_after_events(current: str) -> str:
    """Status after an event upload. Late uploads to an interrupted session are accepted
    (events recorded before the crash) but do not change its status."""
    if current in ("completed", "aborted"):
        raise TransitionError(f"session is {current}; no more events accepted")
    return "in_progress" if current == "created" else current
