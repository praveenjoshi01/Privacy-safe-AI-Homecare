"""Errors the core raises. The API layer turns them into HTTP answers."""


class DomainError(Exception):
    pass


class NotFound(DomainError):
    pass


class NotAllowed(DomainError):
    """The person's role or identity does not permit the action."""


class InvalidState(DomainError):
    """The action does not fit the current state, e.g. editing an approved entry."""


class ApprovalRequired(InvalidState):
    """An entry was marked approved without a named approver and a time."""
