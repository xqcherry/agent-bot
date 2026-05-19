from __future__ import annotations

from nonebot_plugin_agent_bridge import register_agent_tool


async def query_weather(args: dict) -> dict:
    city = args["city"]
    return {"city": city, "forecast": "sunny", "source": "example"}


register_agent_tool(
    name="weather.query",
    description="Query weather for a city",
    input_schema={
        "type": "object",
        "properties": {"city": {"type": "string"}},
        "required": ["city"],
    },
    risk="read",
    handler=query_weather,
)
