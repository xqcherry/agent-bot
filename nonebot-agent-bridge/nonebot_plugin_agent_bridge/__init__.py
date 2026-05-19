from __future__ import annotations

from typing import Any

from .config import load_bridge_config
from .nonebot_runtime import handle_nonebot_message
from .tool_registry import default_registry, register_agent_tool

__all__ = ["default_registry", "register_agent_tool"]


def _register_nonebot_plugin() -> None:
    try:
        from nonebot import get_driver, on_message
    except ImportError:
        return

    matcher = on_message(priority=50, block=False)

    @matcher.handle()
    async def _handle_agent_bridge_message(bot: Any, event: Any) -> None:
        config = load_bridge_config(get_driver().config)
        await handle_nonebot_message(bot=bot, event=event, matcher=matcher, config=config)


_register_nonebot_plugin()
