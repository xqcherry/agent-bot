# nonebot-agent-bridge

NoneBot plugin bridge for Agent Core.

The first implementation keeps NoneBot imports optional so the mapping,
permission, WebSocket, and tool registry layers can be tested without a running
bot. Other plugins register tools through:

```python
from nonebot_plugin_agent_bridge import register_agent_tool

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
```
