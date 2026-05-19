# NoneBot + NapCat Agent 服务化架构方案

## Summary

目标是做一套独立 Agent Core，接入 NoneBot/NapCat，但不把 Agent 推理核心塞进 NoneBot 插件里。整体分三层：

NapCat / QQ
-> NoneBot Bridge 插件
-> Agent Core 服务
-> MCP 工具层
-> NoneBot 插件能力 / OneBot API

默认技术选型：

- Agent Core：Python 独立服务。
- NoneBot Bridge：NoneBot 插件。
- Bridge 与 Agent Core：WebSocket 双向通信。
- 工具层：完整 MCP。
- NoneBot 插件调用方式：插件显式注册 MCP tools。
- 会话隔离：私聊独立会话，群聊按 group_id:user_id 隔离。
- 触发策略：可配置，支持 @机器人、命令前缀、全量上下文监听三种模式。

## Key Architecture

### NoneBot Bridge 插件

NoneBot Bridge 是平台接入层，负责：

- 接收 NapCat/OneBot 事件。
- 判断消息是否进入 Agent。
- 构造标准 AgentEvent 发送给 Agent Core。
- 接收 Agent 的流式回复、最终回复、工具调用状态。
- 调用 NoneBot/NapCat 发送 QQ 消息。
- 暴露 NoneBot 插件能力给 MCP 工具层。

Bridge 不负责复杂推理，不维护 LLM agent loop。

推荐插件结构：

nonebot_plugin_agent_bridge/
**init**.py
config.py
session.py
ws_client.py
event_mapper.py
mcp_server.py
tool_registry.py
permissions.py

### Agent Core 服务

Agent Core 是独立 Python 服务，负责：

- WebSocket server，接收 NoneBot Bridge 事件。
- 维护会话上下文、消息历史、长期记忆。
- 调用 LLM。
- 执行 agent loop：模型输出 tool call -> 调 MCP tool -> tool result -> 模型继续。
- 管理任务取消、超时、并发、流式输出。
- 连接 NoneBot MCP Server，发现和调用 NoneBot tools。

Agent Core 不直接依赖 NoneBot，不直接处理 QQ 平台细节。

### MCP 工具层

NoneBot Bridge 内置一个 MCP Server，向 Agent Core 暴露工具。

基础工具：

- nonebot.send_private_msg
- nonebot.send_group_msg
- nonebot.get_group_member_info
- nonebot.get_group_msg_history
- nonebot.get_msg
- nonebot.delete_msg
- nonebot.call_api

插件工具：

- NoneBot 插件通过显式注册暴露工具。
- 每个工具必须声明 name、description、input schema、permission、handler。
- Agent Core 通过 MCP tool list 自动发现这些工具。

示例工具注册概念：

register_agent_tool(
name="weather.query",
description="查询指定城市天气",
input_schema={
"type": "object",
"properties": {"city": {"type": "string"}},
"required": ["city"],
},
handler=query_weather,
)

## Message And Session Design

### 触发策略

支持三种可配置模式，可按私聊/群聊分别配置：

1. mention
   - 群聊只有 @机器人 时进入 Agent。
   - 私聊默认进入 Agent。
2. prefix
   - 群聊消息以指定前缀进入 Agent。
   - 默认前缀：/、-。
   - 例如 /总结一下刚才的讨论、-帮我查天气。
3. context
   - 群聊全量消息进入上下文。
   - Agent 可配置为"只记录不回复"，只有满足回复条件时才输出。
   - 适合群聊助手，但需要限流和上下文压缩。

推荐默认：

- 私聊：全部进入 Agent。
- 群聊：mention + prefix 触发回复。
- 群聊全量上下文：可选开启，只作为背景上下文，不默认回复。

### 会话 Key

私聊和群聊分开：

private:{user_id}
group:{group_id}:user:{user_id}

可扩展支持群共享会话：

group:{group_id}

但第一版默认不用群共享，避免多人上下文互相污染。

### AgentEvent

Bridge 发给 Agent Core 的事件至少包含：

{
"type": "message",
"session_key": "group:123:user:456",
"platform": "onebot-v11",
"message_type": "group",
"group_id": 123,
"user_id": 456,
"message_id": 789,
"text": "/总结一下",
"raw_event": {},
"trigger": {
"mode": "prefix",
"prefix": "/"
}
}

Agent Core 返回事件：

{"type": "assistant_delta", "session_key": "...", "text": "正在整理"}
{"type": "assistant_message", "session_key": "...", "text": "总结如下..."}
{"type": "tool_start", "tool": "weather.query", "input": {"city": "上海"}}
{"type": "tool_result", "tool": "weather.query", "ok": true}
{"type": "error", "message": "工具调用失败"}

## Permissions And Safety

权限分两层：

1. Bridge 层权限
   - 判断用户、群、角色是否允许使用 Agent。
   - 判断是否允许某个 MCP tool。
   - 高风险工具必须确认或限制管理员使用。
2. Agent Core 层权限
   - 根据 tool metadata 判断 read-only/destructive。
   - 对 destructive tools 要求确认。
   - 记录 tool call audit log。

工具权限建议：

- 只读工具默认允许：查询天气、查资料、读群成员信息。
- 发送消息类工具谨慎允许：默认只允许回复当前会话。
- 管理类工具默认拒绝：禁言、踢人、撤回、群公告，需要显式白名单。

## Implementation Plan

1. 建立 Agent Core 服务骨架
   - Python WebSocket server。
   - 支持 AgentEvent 输入和流式 AgentResponseEvent 输出。
   - 先实现无工具的一问一答 agent loop。
2. 建立 NoneBot Bridge 插件
   - 监听私聊和群聊消息。
   - 实现触发策略：mention、prefix、context。
   - 按 private:{user_id} 和 group:{group_id}:user:{user_id} 生成 session key。
   - 连接 Agent Core WebSocket。
   - 把 Agent 回复发回 QQ。
3. 建立 MCP 工具层
   - Bridge 内启动 MCP Server。
   - 暴露基础 OneBot tools。
   - Agent Core 作为 MCP Client 连接 Bridge。
   - Agent loop 支持 tool call -> MCP call -> tool result。
4. 建立 NoneBot 插件工具注册 API
   - 提供 register_agent_tool()。
   - 工具注册后自动暴露到 MCP Server。
   - 工具 handler 可以调用现有插件函数或 NoneBot API。
5. 加入权限、限流和上下文策略
   - 用户/群白名单。
   - 工具权限配置。
   - 单会话并发锁。
   - 群聊全量上下文只记录不默认回复。
   - 上下文长度超限时摘要压缩。

## Test Plan

- 私聊消息进入 private:{user_id} 会话，并能连续上下文对话。
- 群聊 @机器人 触发 Agent，生成 group:{group_id}:user:{user_id} 会话。
- 群聊 / 或 - 前缀触发 Agent。
- 群聊开启全量上下文后，普通消息进入上下文但不主动回复。
- Agent 调用基础 MCP tool，例如发送当前会话回复。
- 一个 NoneBot 插件注册 weather.query 后，Agent 能发现并调用。
- 无权限用户触发 Agent 时被 Bridge 拒绝。
- 高风险 tool 在未授权情况下被拒绝。
- Agent Core 断线时 Bridge 能重连或返回友好错误。
- 单用户连续发多条消息时按会话顺序处理，避免上下文错乱。

## Assumptions

- 第一版不模拟 NoneBot 文本指令触发插件，优先采用显式 MCP tool 注册。
- Agent Core 使用 Python 实现，但保持协议独立，后续可替换为 Node/TypeScript。
- 私聊默认允许进入 Agent；群聊默认只在 @机器人 或指定前缀时触发回复。
- 群聊全量上下文是可选能力，默认关闭或只记录不回复。
- MCP 是 Agent Core 调用 NoneBot 插件和 OneBot API 的唯一工具协议。