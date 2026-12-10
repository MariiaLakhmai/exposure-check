"""Pre-written answers that stand in for the AI agent until step 4. No AI is called."""

REPORT = (
    "MOCK REPORT. This is pre-written text: the AI agent is not built yet. "
    "It says nothing about your file. See the rule results for what the checks found."
)


class AgentError(Exception):
    """The agent could not do its job. The message is the reason shown to the user."""


def write_report() -> str:
    return REPORT


ANSWER = (
    "MOCK ANSWER. This is pre-written text: the AI agent is not built yet, "
    "so your question was saved but not answered."
)
