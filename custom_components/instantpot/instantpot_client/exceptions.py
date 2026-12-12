"""Client exceptions."""


class InstantPotError(Exception):
    """Base error."""


class InstantPotAuthError(InstantPotError):
    """Invalid credentials or expired session."""


class InstantPotConnectionError(InstantPotError):
    """Network or upstream unavailable."""
