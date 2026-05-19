from __future__ import annotations

import inspect
import logging
from typing import Any

from .config import BridgeConfig
from .event_mapper import BridgeAgentEvent, map_event
from .permissions import PermissionPolicy
from .ws_client import AgentCoreWsClient


ERROR_REPLY = "Agent Core 暂时无法处理这条消息，请稍后再试。"

logger = logging.getLogger(__name__)


async def handle_nonebot_message(
    *,
    bot: Any,
    event: Any,
    matcher: Any,
    config: BridgeConfig,
    client: Any | None = None,
) -> None:
    raw_event = _event_to_dict(event)
    mapped = map_event(raw_event, bot_id=str(getattr(bot, "self_id", "")), prefixes=config.group_prefixes)
    if mapped is None:
        return

    policy = PermissionPolicy(config)
    if not policy.can_trigger(message_type=mapped.message_type, user_id=mapped.user_id, group_id=mapped.group_id):
        logger.info("nonebot bridge ignored event due to permission policy: %s", mapped.event_id)
        return

    ws_client = client or AgentCoreWsClient(config.agent_core_ws_url)
    await _forward_event(mapped, matcher=matcher, client=ws_client)


async def _forward_event(event: BridgeAgentEvent, *, matcher: Any, client: Any) -> None:
    is_passive = event.type == "passive_context"
    try:
        async for response in client.send_event(event):
            response_type = response.get("type")
            if is_passive:
                continue
            if response_type == "assistant_message":
                text = str(response.get("text") or "").strip()
                if text:
                    await _send_matcher_reply(matcher, text)
            elif response_type == "error":
                logger.info("agent core returned error for event %s: %s", event.event_id, response)
                await _send_matcher_reply(matcher, ERROR_REPLY)
            elif response_type in {"assistant_delta", "tool_start", "tool_result"}:
                logger.debug("agent core progress event ignored for QQ reply: %s", response_type)
            else:
                logger.debug("agent core unknown event ignored for QQ reply: %s", response)
    except Exception:
        logger.exception("failed to forward nonebot event to agent core: %s", event.event_id)
        if not is_passive:
            await _send_matcher_reply(matcher, ERROR_REPLY)


def _event_to_dict(event: Any) -> dict[str, Any]:
    for method_name in ("model_dump", "dict"):
        method = getattr(event, method_name, None)
        if method is None:
            continue
        try:
            payload = method()
        except AttributeError:
            continue
        if isinstance(payload, dict):
            return payload
    if isinstance(event, dict):
        return event
    raise TypeError(f"unsupported NoneBot event object: {type(event)!r}")


async def _send_matcher_reply(matcher: Any, text: str) -> None:
    send = getattr(matcher, "send")
    result = send(text)
    if inspect.isawaitable(result):
        await result
