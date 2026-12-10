from dataclasses import dataclass


@dataclass(frozen=True)
class Reply:
    """A report or an answer, and the model that wrote it."""

    text: str
    model: str  # as named in the response, never taken from the settings
