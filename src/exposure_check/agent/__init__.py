"""The AI agent (section 10 of the requirements). It reads results; it never runs a check."""

from . import api_mode, mock, pro
from .errors import AgentError
from .output_checks import add_rule_names, unverified_numbers
from .prompts import REPORT_REQUEST
from .reply import Reply
from .settings import MODES, Settings, load_settings
from .tools import ToolBox

__all__ = [
    "AgentError",
    "Reply",
    "Settings",
    "ToolBox",
    "answer_question",
    "load_settings",
    "unverified_numbers",
    "write_report",
]


def write_report(toolbox: ToolBox, settings: Settings) -> Reply:
    return _run(toolbox, "", settings)


def answer_question(toolbox: ToolBox, question: str, settings: Settings) -> Reply:
    return _run(toolbox, question, settings)


def _run(toolbox: ToolBox, question: str, settings: Settings) -> Reply:
    """Get the report (no question) or an answer, in the mode chosen in the settings."""
    if settings.mode not in MODES:
        raise AgentError(f"AI_MODE must be mock, pro or api, not '{settings.mode}'.")
    if settings.mode == "mock":
        reply = mock.reply(toolbox, question)
    elif settings.mode == "pro":
        reply = pro.reply(toolbox, question or REPORT_REQUEST, settings)
    else:
        reply = api_mode.reply(toolbox, question or REPORT_REQUEST, settings)
    return Reply(add_rule_names(reply.text.strip()), reply.model)
