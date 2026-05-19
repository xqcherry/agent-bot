from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
from uuid import uuid4


@dataclass(slots=True)
class BridgeTrigger:
    mode: str
    value: str | None = None


@dataclass(slots=True)
class BridgeAgentEvent:
    event_id: str
    session_key: str
    message_type: str
    user_id: str
    text: str
    type: str = "message"
    group_id: str | None = None
    trigger: BridgeTrigger = field(default_factory=lambda: BridgeTrigger("private"))
    metadata: dict[str, Any] = field(default_factory=dict)

    def model_dump(self) -> dict[str, Any]:
        payload = {
            "type": self.type,
            "event_id": self.event_id,
            "session_key": self.session_key,
            "message_type": self.message_type,
            "user_id": self.user_id,
            "text": self.text,
            "trigger": {"mode": self.trigger.mode, "value": self.trigger.value},
            "metadata": self.metadata,
        }
        if self.group_id is not None:
            payload["group_id"] = self.group_id
        return payload


def map_event(raw_event: dict[str, Any], *, bot_id: str, prefixes: tuple[str, ...] = ("/", "-")) -> BridgeAgentEvent | None:
    message_type = str(raw_event.get("message_type", ""))
    text = _message_to_text(raw_event.get("message", ""))
    user_id = str(raw_event.get("user_id", ""))
    event_id = str(raw_event.get("event_id") or raw_event.get("message_id") or uuid4())
    metadata = {"message_id": raw_event.get("message_id")}

    if message_type == "private":
        return BridgeAgentEvent(
            event_id=event_id,
            session_key=f"private:{user_id}",
            message_type="private",
            user_id=user_id,
            text=text,
            trigger=BridgeTrigger("private"),
            metadata=metadata,
        )

    if message_type != "group":
        return None

    group_id = str(raw_event.get("group_id", ""))
    session_key = f"group:{group_id}:user:{user_id}"
    mentioned = _mentions_bot(raw_event.get("message"), bot_id) or text.startswith(f"@{bot_id}")
    if mentioned:
        cleaned = text.replace(f"@{bot_id}", "", 1).strip()
        return BridgeAgentEvent(event_id, session_key, "group", user_id, cleaned, "message", group_id, BridgeTrigger("mention"), metadata)

    for prefix in prefixes:
        if text.startswith(prefix):
            return BridgeAgentEvent(
                event_id,
                session_key,
                "group",
                user_id,
                text[len(prefix) :].strip(),
                "message",
                group_id,
                BridgeTrigger("prefix", prefix),
                metadata,
            )

    return BridgeAgentEvent(event_id, session_key, "group", user_id, text, "passive_context", group_id, BridgeTrigger("passive"), metadata)


def _message_to_text(message: Any) -> str:
    if isinstance(message, str):
        return message.strip()
    if isinstance(message, list):
        parts = []
        for segment in message:
            if segment.get("type") == "text":
                parts.append(str(segment.get("data", {}).get("text", "")))
            elif segment.get("type") == "at":
                parts.append(f"@{segment.get('data', {}).get('qq', '')}")
        return "".join(parts).strip()
    return str(message).strip()


def _mentions_bot(message: Any, bot_id: str) -> bool:
    if not isinstance(message, list):
        return False
    return any(segment.get("type") == "at" and str(segment.get("data", {}).get("qq")) == str(bot_id) for segment in message)
