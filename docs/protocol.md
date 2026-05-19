# Agent System Protocol

This document freezes the first Agent Core and NoneBot Bridge wire contract.
All payloads are transport-neutral JSON objects. OneBot/NapCat-specific fields
belong in `metadata` unless they are part of the stable fields below.

## AgentEvent

Bridge sends `AgentEvent` objects to Agent Core.

```json
{
  "type": "message",
  "event_id": "evt_001",
  "session_key": "group:123:user:456",
  "message_type": "group",
  "user_id": "456",
  "group_id": "123",
  "text": "/hello",
  "trigger": {"mode": "prefix", "value": "/"},
  "metadata": {"message_id": "789"}
}
```

Fields:

- `type`: `message` or `passive_context`.
- `event_id`: bridge-generated id used to correlate all response events.
- `session_key`: stable session id, currently `private:{user_id}` or `group:{group_id}:user:{user_id}`.
- `message_type`: `private` or `group`.
- `user_id`: platform user id as a string.
- `group_id`: required for group messages.
- `text`: normalized plain text.
- `trigger`: `{mode, value}`. Known modes are `private`, `mention`, `prefix`, and `passive`.
- `metadata`: transport-specific data such as message ids.

`passive_context` events are stored as background context and must not trigger a
model reply.

## AgentResponseEvent

Agent Core streams response events back to Bridge.

```json
{"type": "assistant_delta", "event_id": "evt_001", "text": "partial"}
{"type": "tool_start", "event_id": "evt_001", "tool": "weather.query"}
{"type": "tool_result", "event_id": "evt_001", "tool": "weather.query", "ok": true, "result": {"weather": "sunny"}}
{"type": "assistant_message", "event_id": "evt_001", "text": "final reply"}
{"type": "error", "event_id": "evt_001", "error_code": "turn_timeout", "error_message": "Turn timed out"}
```

Fields:

- `assistant_delta`: partial assistant text for incremental display.
- `assistant_message`: final assistant text for the turn.
- `tool_start`: emitted before a tool handler is called.
- `tool_result`: emitted after a tool handler returns or fails.
- `error`: emitted when the request payload or turn fails outside a single tool call.

Failed `tool_result` events must include `error_code` and `error_message`.

## AgentMessage

Agent Core stores conversation state as OpenAI-compatible chat messages:

- `system`: system prompt and passive group context.
- `user`: active user requests.
- `assistant`: assistant text or assistant tool-call requests.
- `tool`: tool results linked by `tool_call_id`.

Assistant tool-call messages use:

```json
{
  "role": "assistant",
  "content": "",
  "tool_calls": [
    {
      "id": "call_001",
      "type": "function",
      "function": {
        "name": "weather.query",
        "arguments": "{\"city\":\"Shanghai\"}"
      }
    }
  ]
}
```

Tool result messages use:

```json
{
  "role": "tool",
  "name": "weather.query",
  "tool_call_id": "call_001",
  "content": "{\"ok\":true,\"result\":{\"weather\":\"sunny\"}}"
}
```

## ToolCall And ToolResult

Runtime `ToolCall` fields:

- `id`: model-provided tool call id.
- `name`: registered tool name.
- `arguments`: decoded JSON object.

Runtime tool results are dictionaries with this shape:

```json
{"ok": true, "result": {}}
{"ok": false, "error_code": "tool_error", "error_message": "details"}
```

Current error codes:

- `tool_not_found`: the requested tool is not registered.
- `permission_denied`: policy rejected the call.
- `tool_error`: handler or input validation failed.
- `tool_timeout`: tool handler exceeded its configured timeout.
- `tool_round_limit_reached`: model kept requesting tools beyond the configured loop limit.
- `mcp_not_connected`: MCP transport is unavailable.
- `mcp_error`: Bridge MCP server returned a JSON-RPC error.
- `invalid_json`: WebSocket payload was not valid JSON.
- `invalid_event`: WebSocket payload failed AgentEvent validation.
- `runtime_error`: turn failed outside a typed timeout.
- `turn_timeout`: whole turn exceeded its configured timeout.

## Timeouts And Disconnects

- Agent Core enforces tool-level timeout as failed `tool_result` with `tool_timeout`.
- Agent Core enforces turn-level timeout as an `error` event with `turn_timeout`.
- If Bridge disconnects while a turn is running, Agent Core may stop streaming responses for that connection; session messages already persisted to SQLite remain available for later turns.
- Bridge should reconnect to Agent Core for later events and preserve the same `session_key`.
