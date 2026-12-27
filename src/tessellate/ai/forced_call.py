"""How a streamed tools round on the OpenAI dialect settles, and the second ask a forced round gets when it came back as prose (L-chat-1544).

Qwen2.5-1.5B on llama-server --jinja does not hold `tool_choice: "required"`:
direct forced requests answered 1 of 3 with a call, the /chat/stream web eval
1 of 5, the forced rounds streaming 550 prose tokens to the reply cap. The
same server decodes `response_format` json_schema under a grammar, so the
reply cannot be prose; it refuses that beside `tools` ("Cannot use
response_format or json_schema with tools"), so the second ask leaves the
tools out, names them in one system line, and puts each tool's parameters in
the schema. A server that refuses the schema keeps the prose answer.
"""

from __future__ import annotations

import json
import logging

from tessellate.ai.provider import extract_text_tool_calls, normalise_tool_calls, offered_tool_names

#: The line the schema ask adds; the tools' own words follow it.
CALL_LINE = "Reply with the one tool call this request needs, as JSON. Tools: "


#: How much prose a forced round may write before it is stopped and the schema asked: a sentence before the call is
#: kept, a reply is not waited for. It is held back, so the agent's reply cap never sees it, and a 1.5B wrote its whole
#: 2,048 tokens (235 s on two cores) before the ask that got the call.
PROSE_CHARS = 200


def is_prose(client, unshown: str, buckets: dict) -> bool:  # noqa: ANN001
    """Whether a forced round has come back as a reply. Never on a server that refused the schema: that reply is all there is."""
    return len(unshown) > PROSE_CHARS and not buckets and "<tool_call" not in unshown and not client.schema_refused


def call_schema(tools: list[dict]) -> dict:
    """One `{"name", "arguments"}` object per offered tool, its arguments the tool's own parameters."""
    shapes = []
    for tool in tools:
        fn = tool.get("function") or {}
        if fn.get("name"):
            params = fn.get("parameters") or {"type": "object"}
            shapes.append({
                "type": "object",
                "properties": {"name": {"const": fn["name"]}, "arguments": params},
                "required": ["name", "arguments"],
            })
    return {"anyOf": shapes}


def call_line(tools: list[dict]) -> str:
    """The system line naming each tool with the first sentence of its description."""
    named = []
    for tool in tools:
        fn = tool.get("function") or {}
        about = (fn.get("description") or "").split(". ")[0][:90]
        named.append(f"{fn.get('name')} ({about})" if about else str(fn.get("name")))
    return CALL_LINE + "; ".join(named)


def _as_settled(calls: list[dict]) -> tuple[list[dict], list[dict], str]:
    raw = [{"function": {"name": c["name"], "arguments": c["arguments"]}} for c in calls]
    return calls, raw, ""


def schema_retry(client, model: str, messages: list[dict], tools: list[dict], mode: str | None):  # noqa: ANN001
    """The forced round asked again under the call schema: (calls, raw calls, "") or None."""
    payload = client._payload(
        model, [*messages, {"role": "system", "content": call_line(tools)}], mode, stream=False,
        response_format={"type": "json_schema", "json_schema": {"name": "tool_call", "schema": call_schema(tools)}},
    )
    try:
        response = client._post(payload, stream=False)
        if response.status_code >= 400:
            response.close()
            client.schema_refused = True
            return None
        message = (response.json()["choices"][0] or {}).get("message") or {}
    except Exception:  # noqa: BLE001 - a failed second ask leaves the first answer standing
        logging.getLogger(__name__).debug("forced call schema retry failed", exc_info=True)
        return None
    calls = normalise_tool_calls(message.get("tool_calls") or [])
    if not calls:
        calls, _ = extract_text_tool_calls(message.get("content") or "", offered_tool_names(tools))
    return _as_settled(calls) if calls else None


def settle(raw_calls: list[dict], content: str, tools: list[dict]) -> tuple[list[dict], list[dict], str]:
    """(calls, raw calls, text left over) once the stream ends: the structured calls, else the text read as one."""
    calls = normalise_tool_calls(raw_calls)
    if calls:
        return calls, raw_calls, content
    # Nothing structured: the text may itself be the call. Anything still
    # gated was never shown, so removing it costs the user nothing.
    recovered, clean = extract_text_tool_calls(content, offered_tool_names(tools))
    if recovered:
        return _as_settled(recovered)[:2] + (clean,)
    return calls, raw_calls, clean


def settle_round(client, raw_calls, content, tools, forced, model, messages, mode, cut=False):  # noqa: ANN001, PLR0913
    """`settle`, then for a forced round that settled on prose, the schema ask (L-chat-1544). None when the prose
    was cut and no call came of it: half a reply is not an answer."""
    settled = settle(raw_calls, content, tools)
    if not forced or settled[0]:
        return settled
    retried = schema_retry(client, model, messages, tools, mode)
    if retried:
        logging.getLogger("tessellate.agent").info("forced round: prose, the call schema asked again: %s",
                                                    json.dumps([c["name"] for c in retried[0]]))
    return retried or (None if cut else settled)
