from __future__ import annotations

from .messages import ChatMessage
from .sessions import SessionState


class ContextManager:
    def __init__(self, system_prompt: str | None = None, max_messages: int = 24, max_passive: int = 8) -> None:
        self.system_prompt = system_prompt or "You are a helpful chat agent connected to NoneBot tools."
        self.max_messages = max_messages
        self.max_passive = max_passive

    def build(self, session: SessionState, current: ChatMessage) -> list[ChatMessage]:
        messages = [ChatMessage(role="system", content=self.system_prompt)]
        passive = session.passive_context[-self.max_passive :]
        if passive:
            context = "\n".join(message.content for message in passive)
            messages.append(ChatMessage(role="system", content=f"Recent passive group context:\n{context}"))
        messages.extend(session.messages[-self.max_messages :])
        messages.append(current)
        return messages
