from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal


MessageType = Literal["private", "group"]
InboundType = Literal["message", "passive_context"]


@dataclass(slots=True)
class Trigger:
    mode: str
    value: str | None = None

    @classmethod
    def model_validate(cls, data: dict[str, Any] | "Trigger" | None, *, message_type: str = "private") -> "Trigger":
        if isinstance(data, Trigger):
            return data
        if data is None:
            return cls(mode="private" if message_type == "private" else "passive")
        return cls(mode=str(data.get("mode", "")), value=data.get("value"))

    def model_dump(self) -> dict[str, Any]:
        payload: dict[str, Any] = {"mode": self.mode}
        if self.value is not None:
            payload["value"] = self.value
        return payload


@dataclass(slots=True)
class AgentEvent:
    event_id: str
    session_key: str
    message_type: MessageType
    user_id: str
    text: str
    type: InboundType = "message"
    group_id: str | None = None
    trigger: Trigger = field(default_factory=lambda: Trigger(mode="private"))
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.user_id = str(self.user_id)
        self.group_id = None if self.group_id is None else str(self.group_id)
        if not isinstance(self.trigger, Trigger):
            self.trigger = Trigger.model_validate(self.trigger, message_type=self.message_type)
        if self.message_type == "group" and not self.group_id:
            raise ValueError("group_id is required for group messages")
        if self.type not in {"message", "passive_context"}:
            raise ValueError(f"unsupported event type: {self.type}")

    @classmethod
    def model_validate(cls, data: dict[str, Any] | "AgentEvent") -> "AgentEvent":
        if isinstance(data, AgentEvent):
            return data
        payload = dict(data)
        payload["trigger"] = Trigger.model_validate(payload.get("trigger"), message_type=payload.get("message_type", "private"))
        return cls(**payload)

    def model_dump(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "type": self.type,
            "event_id": self.event_id,
            "session_key": self.session_key,
            "message_type": self.message_type,
            "user_id": self.user_id,
            "text": self.text,
            "trigger": self.trigger.model_dump(),
            "metadata": self.metadata,
        }
        if self.group_id is not None:
            payload["group_id"] = self.group_id
        return payload


@dataclass(slots=True)
class AssistantDeltaEvent:
    event_id: str
    text: str
    type: str = "assistant_delta"

    def model_dump(self) -> dict[str, Any]:
        return {"type": self.type, "event_id": self.event_id, "text": self.text}


@dataclass(slots=True)
class AssistantMessageEvent:
    event_id: str
    text: str
    type: str = "assistant_message"

    def model_dump(self) -> dict[str, Any]:
        return {"type": self.type, "event_id": self.event_id, "text": self.text}


@dataclass(slots=True)
class ToolStartEvent:
    event_id: str
    tool: str
    type: str = "tool_start"

    def model_dump(self) -> dict[str, Any]:
        return {"type": self.type, "event_id": self.event_id, "tool": self.tool}


@dataclass(slots=True)
class ToolResultEvent:
    event_id: str
    tool: str
    ok: bool
    result: Any | None = None
    error_code: str | None = None
    error_message: str | None = None
    type: str = "tool_result"

    def model_dump(self) -> dict[str, Any]:
        payload: dict[str, Any] = {"type": self.type, "event_id": self.event_id, "tool": self.tool, "ok": self.ok}
        if self.result is not None:
            payload["result"] = self.result
        if self.error_code is not None:
            payload["error_code"] = self.error_code
        if self.error_message is not None:
            payload["error_message"] = self.error_message
        return payload


@dataclass(slots=True)
class ErrorEvent:
    event_id: str | None
    error_code: str
    error_message: str
    type: str = "error"

    def model_dump(self) -> dict[str, Any]:
        payload: dict[str, Any] = {"type": self.type, "error_code": self.error_code, "error_message": self.error_message}
        if self.event_id is not None:
            payload["event_id"] = self.event_id
        return payload


AgentResponseEvent = AssistantDeltaEvent | AssistantMessageEvent | ToolStartEvent | ToolResultEvent | ErrorEvent
