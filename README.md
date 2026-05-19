# NoneBot Agent System

This directory contains an independent Agent Core service and a NoneBot bridge
plugin. The first runnable loop is:

```text
NapCat / QQ -> NoneBot -> nonebot-agent-bridge -> WebSocket -> agent-core
```

The tool path is designed as:

```text
agent-core -> MCP Client -> bridge MCP Server -> explicitly registered NoneBot tools
```

The current implementation includes protocol models, in-memory sessions,
runtime tool loops, bridge event mapping, a tool registry, WebSocket client/server
facades, and documentation for the next MCP and persistence steps.
