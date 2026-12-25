"""The AI agent (section 10 of the requirements). It reads results; it never runs a check."""

from . import api_mode, mock, pro
from .errors import AgentError
from .output_checks import add_rule_names, format_problems, unverified_numbers
from .report import assemble, parse_insights, parse_summary, split_reply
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
    "format_problems",
    "load_settings",
    "unverified_numbers",
    "write_report",
]


def write_report(toolbox: ToolBox, settings: Settings) -> Reply:
    """Code builds the report. In pro and api mode the AI adds its insights to it."""
    if settings.mode not in MODES:
        raise AgentError(f"AI_MODE must be mock, pro or api, not '{settings.mode}'.")
    if settings.mode == "mock":
        return Reply(add_rule_names(assemble(toolbox, None)), mock.MODEL)
    ask = pro.reply if settings.mode == "pro" else api_mode.reply
    reply = ask(toolbox, REPORT_REQUEST, settings)
    insights_text, summary_text = split_reply(reply.text)
    text = assemble(toolbox, parse_insights(insights_text), parse_summary(summary_text))
    return Reply(add_rule_names(text), reply.model)


def answer_question(toolbox: ToolBox, question: str, settings: Settings) -> Reply:
    return _run(toolbox, question, settings)


def _run(toolbox: ToolBox, question: str, settings: Settings) -> Reply:
    """Get an answer to a question, in the mode chosen in the settings."""
    if settings.mode not in MODES:
        raise AgentError(f"AI_MODE must be mock, pro or api, not '{settings.mode}'.")
    if settings.mode == "mock":
        reply = mock.reply(toolbox, question)
    elif settings.mode == "pro":
        reply = pro.reply(toolbox, question, settings)
    else:
        reply = api_mode.reply(toolbox, question, settings)
    return Reply(add_rule_names(reply.text.strip()), reply.model)
