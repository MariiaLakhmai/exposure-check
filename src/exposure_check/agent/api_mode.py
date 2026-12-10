"""API mode: the Anthropic Messages API with tool use. Costs money per use.

Built but switched off: it runs only if AI_MODE=api and an API key is in .env.
"""

import anthropic

from .errors import AgentError
from .prompts import SYSTEM
from .reply import Reply
from .settings import DEFAULT_MODEL, Settings
from .tools import DEFINITIONS, ToolBox, ToolError

MAX_TURNS = 20
MAX_TOKENS = 16000


def new_client(api_key: str) -> anthropic.Anthropic:
    return anthropic.Anthropic(api_key=api_key)


def reply(toolbox: ToolBox, request: str, settings: Settings) -> Reply:
    if not settings.api_key:
        raise AgentError("API mode needs ANTHROPIC_API_KEY in .env, and none is set.")
    try:
        return _loop(new_client(settings.api_key), toolbox, request, settings.model)
    except anthropic.AuthenticationError:
        raise AgentError("The API key was not accepted.") from None
    except anthropic.NotFoundError:
        raise AgentError("The model was not found. Check AI_MODEL in .env.") from None
    except anthropic.RateLimitError:
        raise AgentError("The API usage limit is reached. Try again later.") from None
    except anthropic.APIStatusError as error:
        raise AgentError(f"The Claude API returned error {error.status_code}.") from None
    except anthropic.APIConnectionError:
        raise AgentError("Could not reach the Claude API. Check your connection.") from None


def _loop(client: anthropic.Anthropic, toolbox: ToolBox, request: str, model: str) -> Reply:
    """Send the request, run the tools Claude asks for, and repeat until it replies."""
    extra = {}
    if model == DEFAULT_MODEL:
        extra = {
            "output_config": {"effort": "medium"},
            # If the model declines a request, the API tries a suitable other model.
            "betas": ["server-side-fallback-2026-07-01"],
            "fallbacks": "default",
        }
    messages = [{"role": "user", "content": request}]
    for _ in range(MAX_TURNS):
        response = client.beta.messages.create(
            model=model,
            max_tokens=MAX_TOKENS,
            system=SYSTEM,
            tools=DEFINITIONS,
            messages=messages,
            **extra,
        )
        if response.stop_reason == "refusal":
            raise AgentError("Claude declined to reply to this.")
        if response.stop_reason == "max_tokens":
            raise AgentError("The reply was too long and was cut off.")
        if response.stop_reason != "tool_use":
            text = "".join(b.text for b in response.content if b.type == "text")
            if not text.strip():
                raise AgentError("Claude sent an empty reply.")
            # response.model, not the one asked for: a fallback model may have replied.
            return Reply(text, response.model)
        # Send Claude's turn back unchanged, with the results of all its tool calls.
        messages.append({"role": "assistant", "content": response.content})
        results = [_run(toolbox, b) for b in response.content if b.type == "tool_use"]
        messages.append({"role": "user", "content": results})
    raise AgentError("Claude used too many steps without finishing.")


def _run(toolbox: ToolBox, block) -> dict:
    try:
        content, failed = toolbox.call(block.name, block.input), False
    except ToolError as error:
        content, failed = str(error), True
    return {"type": "tool_result", "tool_use_id": block.id, "content": content, "is_error": failed}
