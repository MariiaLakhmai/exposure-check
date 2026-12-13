"""Pro mode: Claude through the Claude Agent SDK, signed in with your Claude plan.

The SDK runs Claude Code underneath. All its own tools (files, Terminal, web) are switched
off, and your settings are not loaded: Claude gets only the tools in tools.py.
"""

import asyncio
import logging
import os
import tempfile

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    ClaudeSDKError,
    CLINotFoundError,
    RateLimitEvent,
    ResultMessage,
    SdkMcpTool,
    create_sdk_mcp_server,
    query,
    tool,
)

from .errors import AgentError
from .prompts import SYSTEM
from .reply import Reply
from .settings import Settings
from .tools import DEFINITIONS, ToolBox, ToolError

SERVER = "checks"
TIMEOUT_SECONDS = 300
MAX_TURNS = 20

REASONS = {
    "rate_limit": "The usage limit of your Claude plan is reached. Try again after it resets.",
    "authentication_failed": "Claude Code is not signed in. In Terminal, run claude, "
    "then type /login.",
    "billing_error": "There is a billing problem with your Claude account.",
    "server_error": "Claude's service had a problem. Try again in a few minutes.",
    "invalid_request": "Claude did not accept the request. Check AI_MODEL in .env.",
}

logger = logging.getLogger(__name__)


def reply(toolbox: ToolBox, request: str, settings: Settings) -> Reply:
    if "ANTHROPIC_API_KEY" in os.environ or settings.api_key:
        raise AgentError(
            "ANTHROPIC_API_KEY is set, which would bill the API instead of using your "
            "Claude plan. Remove it from .env and the Terminal, or set AI_MODE=api."
        )
    try:
        return asyncio.run(asyncio.wait_for(_ask(toolbox, request, settings), TIMEOUT_SECONDS))
    except TimeoutError:
        raise AgentError("Claude took too long to reply. Try again.") from None


def sdk_tools(toolbox: ToolBox) -> list[SdkMcpTool]:
    """The tools in tools.py, in the form the Agent SDK wants."""

    def wrap(definition: dict) -> SdkMcpTool:
        @tool(definition["name"], definition["description"], definition["input_schema"])
        async def run(arguments: dict) -> dict:
            try:
                text = toolbox.call(definition["name"], arguments)
            except ToolError as error:
                return {"content": [{"type": "text", "text": str(error)}], "is_error": True}
            return {"content": [{"type": "text", "text": text}]}

        return run

    return [wrap(d) for d in DEFINITIONS]


def options(toolbox: ToolBox, model: str, folder: str) -> ClaudeAgentOptions:
    return ClaudeAgentOptions(
        model=model,
        system_prompt=SYSTEM,
        tools=[],  # none of Claude Code's own tools
        mcp_servers={SERVER: create_sdk_mcp_server(SERVER, tools=sdk_tools(toolbox))},
        strict_mcp_config=True,  # no other tool servers
        allowed_tools=[f"mcp__{SERVER}__{d['name']}" for d in DEFINITIONS],
        permission_mode="dontAsk",  # anything not listed above is refused
        setting_sources=[],  # ignore your Claude Code settings and CLAUDE.md files
        max_turns=MAX_TURNS,
        cwd=folder,  # an empty folder
        extra_args={"no-session-persistence": None},  # Claude Code keeps no copy of the chat
    )


async def _ask(toolbox: ToolBox, request: str, settings: Settings) -> Reply:
    result: ResultMessage | None = None
    problem = ""
    model = ""  # stays empty if Claude's messages do not name one
    with tempfile.TemporaryDirectory() as folder:
        try:
            async for message in query(
                prompt=request, options=options(toolbox, settings.model, folder)
            ):
                if isinstance(message, AssistantMessage):
                    if message.error:
                        problem = message.error
                    else:
                        model = message.model
                elif isinstance(message, RateLimitEvent):
                    if message.rate_limit_info.status == "rejected":
                        problem = "rate_limit"
                elif isinstance(message, ResultMessage):
                    result = message
        except CLINotFoundError:
            raise AgentError("Claude Code was not found on this computer.") from None
        except ClaudeSDKError:
            # After a failed reply the SDK also raises; the reason was collected above.
            logger.exception("The Claude Agent SDK reported an error")

    if result and not result.is_error and result.result:
        return Reply(result.result, model)
    reason = REASONS.get(problem, "Claude could not complete the reply.")
    if result and result.is_error and result.result:
        reason += f' Claude said: "{result.result[:200]}"'
    raise AgentError(reason)
