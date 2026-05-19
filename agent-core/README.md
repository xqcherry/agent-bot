# Agent Core

Agent Core is an independent Python service that receives transport-neutral
message events over WebSocket, runs an LLM turn, optionally invokes registered
tools, and streams response events back to the bridge.

Run:

```bash
python -m agent_core.app --config ../examples/agent-core.example.toml
```

The current provider targets OpenAI-compatible `/chat/completions` APIs. Tool
calling is represented in the runtime interface. Agent Core persists session
messages to SQLite when `sqlite_path` is configured, connects to Bridge MCP tools
through `agent_core.mcp.McpClient`, applies Core-side tool risk policy, and emits
structured error events for invalid payloads and turn timeouts.
