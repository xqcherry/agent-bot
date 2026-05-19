from __future__ import annotations

import json
from typing import Any, AsyncIterator


class AgentCoreWsClient:
    def __init__(self, url: str) -> None:
        self.url = url

    async def send_event(self, event: Any) -> AsyncIterator[dict[str, Any]]:
        try:
            import websockets
        except ImportError as exc:
            raise RuntimeError("Install the 'websockets' package to connect to Agent Core.") from exc

        payload = event.model_dump() if hasattr(event, "model_dump") else event
        async with websockets.connect(self.url) as websocket:
            await websocket.send(json.dumps(payload, ensure_ascii=False))
            async for raw in websocket:
                yield json.loads(raw)
