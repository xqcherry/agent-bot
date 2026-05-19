# NoneBot Agent Core 全周期落地计划

  ## Summary

  在当前仓库下新增一个独立工程目录：

  ```text
  agent-system/
  ```

  该目录承载完整服务化 Agent 方案：

  ```text
  agent-system/
    agent-core/                    # Python Agent Core 独立服务
    nonebot-agent-bridge/           # NoneBot Bridge 插件
    docs/                           # 协议、架构、部署、工具注册文档
    examples/                       # 示例配置、示例插件工具
  ```

  最终目标：

  ```text
  NapCat / QQ
    -> NoneBot
    -> nonebot-agent-bridge
    -> WebSocket
    -> agent-core
    -> MCP Client
    -> NoneBot MCP Server
    -> 显式注册的 NoneBot 插件工具
  ```

  第一版先实现可运行闭环：私聊/群聊触发 -> Agent Core 推理 -> MCP 调用 NoneBot 工具 -> QQ 回复。后续逐步补齐 ClaudeCode
  风格的上下文压缩、权限确认、多 agent、记忆和工具编排。

  ## Key Design

  ### 工程目录

  创建：

  ```text
  agent-system/
    agent-core/
      pyproject.toml
      README.md
      agent_core/
        app.py
        config.py
        protocol.py
        runtime.py
        messages.py
        sessions.py
        context.py
        llm/
        tools/
        mcp/
        storage/
      tests/
    nonebot-agent-bridge/
      pyproject.toml
      README.md
      nonebot_plugin_agent_bridge/
        __init__.py
        config.py
        event_mapper.py
        ws_client.py
        mcp_server.py
        tool_registry.py
        permissions.py
      tests/
    docs/
      architecture.md
      protocol.md
      tool-registration.md
      deployment.md
    examples/
      docker-compose.yml
      agent-core.example.toml
      nonebot-bridge.example.toml
      tools/weather_tool.py
  ```

  ### 核心接口

  Agent Core 接收统一事件：

  ```json
  {
    "type": "message",
    "event_id": "evt_001",
    "session_key": "group:123:user:456",
    "message_type": "group",
    "user_id": "456",
    "group_id": "123",
    "text": "/总结一下",
    "trigger": {"mode": "prefix", "value": "/"},
    "metadata": {"message_id": "789"}
  }
  ```

  Agent Core 返回统一事件：

  ```json
  {"type": "assistant_delta", "event_id": "evt_001", "text": "我先看一下上下文"}
  {"type": "tool_start", "event_id": "evt_001", "tool": "weather.query"}
  {"type": "tool_result", "event_id": "evt_001", "tool": "weather.query", "ok": true}
  {"type": "assistant_message", "event_id": "evt_001", "text": "总结如下..."}
  ```

  NoneBot 插件显式注册工具：

  ```python
  register_agent_tool(
      name="weather.query",
      description="查询指定城市天气",
      input_schema={
          "type": "object",
          "properties": {"city": {"type": "string"}},
          "required": ["city"],
      },
      risk="read",
      handler=query_weather,
  )
  ```

  ### 会话策略

  默认会话 Key：

  ```text
  private:{user_id}
  group:{group_id}:user:{user_id}
  ```

  触发策略可配置：
  - 私聊：默认全部进入 Agent。
  - 群聊：支持 `@机器人`、`/` 或 `-` 前缀、全量上下文。
  - 全量上下文默认只写入 passive context，不主动回复。

  ## Lifecycle Plan

  ### Phase 0：架构文档和协议冻结

  产物：
  - `agent-system/docs/architecture.md`
  - `agent-system/docs/protocol.md`
  - `agent-system/docs/tool-registration.md`

  内容：
  - Agent Core、Bridge、MCP 三层边界。
  - WebSocket 事件协议。
  - MCP 工具注册规范。
  - 会话 Key、触发策略、权限分级。
  - 错误码和超时策略。

  验收：
  - 能根据文档独立实现 Core 和 Bridge。
  - 事件协议不依赖 QQ/NapCat 私有结构。
  - NoneBot 插件工具暴露方式明确。

  ### Phase 1：Agent Core 最小服务

  实现：
  - WebSocket server。
  - `AgentEvent` / `AgentResponseEvent` Pydantic 模型。
  - `SessionManager`，内存存储。
  - `LLMProvider` 抽象和 OpenAI-compatible provider。
  - 最小 `AgentRuntime.run_turn()`。
  - 无工具的一问一答流式回复。

  验收：
  - 可用 WebSocket 发送一条 message event。
  - Agent Core 调模型并返回 `assistant_delta` / `assistant_message`。
  - 不接 NoneBot 也能用测试客户端跑通。

  ### Phase 2：NoneBot Bridge 最小插件

  实现：
  - NoneBot 插件监听私聊和群聊消息。
  - 触发策略：私聊全接、群聊 `@`、`/`、`-`。
  - `event_mapper.py` 把 OneBot 事件转 AgentEvent。
  - `ws_client.py` 连接 Agent Core。
  - Bridge 接收 assistant message 后调用 NoneBot 发回 QQ。
  - 同一 `session_key` 串行排队。

  验收：
  - 私聊可连续对话。
  - 群聊 `@机器人` 可触发。
  - 群聊 `/问题` 和 `-问题` 可触发。
  - 私聊和群聊上下文隔离。

  ### Phase 3：MCP 工具层闭环

  实现：
  - Bridge 内置 MCP Server。
  - Agent Core 内置 MCP Client。
  - Bridge 暴露基础工具：
    - `nonebot.send_current_session_msg`
    - `nonebot.get_group_member_info`
    - `nonebot.get_msg`
    - `nonebot.get_group_msg_history`
  - Agent Core 启动时 `list_tools`，将 MCP tools 注册到 ToolRuntime。
  - ToolRuntime 支持 tool schema 校验、调用 MCP、返回 tool result。

  验收：
  - 模型能调用 MCP 工具。
  - 工具结果进入 Agent 消息历史。
  - Agent 能根据工具结果继续生成最终回复。
  - 工具失败时返回结构化错误，不中断整个会话。

  ### Phase 4：显式插件工具注册

  实现：
  - Bridge 提供 `register_agent_tool()`。
  - NoneBot 其他插件可以注册工具。
  - 注册工具自动出现在 MCP tool list。
  - 工具 handler 支持 async。
  - 增加示例 `weather.query` 工具。

  验收：
  - 示例天气工具可被 Agent 发现和调用。
  - 工具 input schema 校验生效。
  - handler 异常会变成 tool error。
  - 工具文档能指导第三方插件接入。

  ### Phase 5：权限、限流和风控

  实现：
  - 工具风险级别：`read`、`reply`、`dangerous`。
  - Bridge 层用户/群白名单。
  - Agent Core 层工具权限检查。
  - `reply` 工具默认只能回复当前 session。
  - `dangerous` 工具默认拒绝，允许配置超级用户或群管理员开放。
  - 每个 session 单任务锁和队列。
  - 超时、取消、重连策略。

  验收：
  - 无权限用户无法触发 Agent。
  - 危险工具默认无法调用。
  - Agent 请求危险工具时收到 `permission_denied` tool result。
  - 同一用户快速连发不会打乱消息顺序。

  ### Phase 6：上下文和记忆

  实现：
  - SQLite 持久化 session messages。
  - active messages 和 passive context 分开存。
  - 群聊全量上下文写 passive context。
  - ContextManager 构建模型输入：
    - system prompt
    - 最近 active history
    - 最近 passive context
    - 当前 user request
  - 简单 token/字符预算截断。
  - 第二步加入摘要压缩。

  验收：
  - 重启后可恢复会话。
  - 群聊普通消息可作为背景上下文。
  - 超长上下文不会无限增长。
  - 私聊和群聊上下文不串。

  ### Phase 7：接近 ClaudeCode 的高级 Agent Runtime

  实现：
  - Tool call 多轮循环上限。
  - Streaming tool progress。
  - 工具并发策略：read-only 可并发，reply/dangerous 串行。
  - Agent definitions：
    - `chat-agent`
    - `group-summary-agent`
    - `plugin-tool-agent`
  - 后续支持 sub-agent delegation。
  - Memory agent 或 summary agent 定期压缩上下文。

  验收：
  - 复杂任务可多轮调用多个工具。
  - 工具调用过程能流式显示。
  - 不同 agent 可配置不同 system prompt 和工具集。
  - 长会话仍可稳定运行。

  ### Phase 8：部署和运维

  实现：
  - `docker-compose.yml` 示例。
  - Agent Core 独立启动命令。
  - NoneBot Bridge 配置示例。
  - 健康检查：
    - `/health`
    - `/metrics`
    - WebSocket heartbeat
  - 日志：
    - event_id
    - session_key
    - tool_call_id
    - latency
    - error code
  - 基础监控和审计日志。

  验收：
  - 一条命令能启动 Agent Core。
  - NoneBot 插件可自动重连 Core。
  - MCP Server 断线后可恢复。
  - 工具调用有审计记录。

  ## Test Plan

  - Agent Core 单测：
    - protocol schema 校验。
    - session key 生成。
    - agent loop 无工具回复。
    - tool call -> tool result -> final reply。
    - permission denied tool result。
  - Bridge 单测：
    - 私聊事件映射。
    - 群聊 `@` 触发。
    - 群聊 `/`、`-` 前缀触发。
    - passive context 记录但不回复。
  - MCP 集成测试：
    - Bridge MCP Server list_tools。
    - Agent Core MCP Client call_tool。
    - 私聊连续对话。
    - 群聊用户隔离。
    - Agent 调 weather tool。
    - Agent 调当前会话回复工具。
  - 第一版使用 Python 实现 Agent Core。
  - Bridge 与 Core 使用 WebSocket。
  - 工具层第一版直接使用 MCP。
  - LLM 第一版支持 OpenAI-compatible API。
  - 不模拟 NoneBot 文本指令触发插件，优先显式注册工具。
  - 默认会话粒度为 `private:{user_id}` 和 `group:{group_id}:user:{user_id}`。
  - 群聊全量上下文默认只作为 passive context。
  - 当前 Plan Mode 下不实际创建 `agent-system/`，切换到执行后再创建目录和文件。

转md让我复制，不要改变内容