"""Custom exceptions for MiniGit"""


class MiniGitError(Exception):
    """Base class for all MiniGit errors."""


class NotARepositoryError(MiniGitError):
    """Raised when a command is run outside a MiniGit repository."""


class RepositoryExistsError(MiniGitError):
    """Raised when init is run in an existing repository."""


class NothingToCommitError(MiniGitError):
    """Raised when a commit is requested with no staged files."""


class MissingObjectError(MiniGitError):
    """Raised when a referenced object does not exist."""


class CorruptedObjectError(MiniGitError):
    """Raised when an object's content does not match its hash."""