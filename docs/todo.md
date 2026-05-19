# Agent System Todo

- [x] **0. 冻结协议文档**
  - [x] 补齐 `docs/protocol.md`
  - [x] 明确 `AgentEvent`
  - [x] 明确 `AgentResponseEvent`
  - [x] 明确 `AgentMessage`
  - [x] 明确 `ToolCall / ToolResult`
  - [x] 明确错误码、超时、断线语义

- [x] **1. Agent Core 最小闭环**
  - [x] 完善 OpenAI-compatible provider 的 tool-call 解析
  - [x] 把 assistant tool calls 写入消息历史
  - [x] 把 tool result 正确回灌给下一轮模型
  - [x] 增加 tool loop 上限和错误退出
  - [x] 补单测覆盖无工具、多工具、工具失败

- [ ] **2. Bridge 最小 NoneBot 接入**
  - [ ] 在 `__init__.py` 中挂载 NoneBot 消息监听
  - [ ] 接入 `map_event`
  - [ ] 接入 `PermissionPolicy.can_trigger`
  - [ ] 通过 `AgentCoreWsClient` 发送事件
  - [ ] 接收 `assistant_message` 后回复当前 QQ 会话
  - [ ] 保持 NoneBot 依赖可选，测试仍可脱离真实 bot 跑

- [ ] **3. MCP 工具层打通**
  - [ ] 确定 Bridge MCP Server 传输方式
  - [ ] Agent Core 启动时连接 MCP
  - [ ] Agent Core 拉取 `tools/list`
  - [ ] 将 MCP tools 包装进 `ToolRuntime`
  - [ ] 调用 `tools/call`
  - [ ] 工具错误转为结构化 `tool_result`

- [ ] **4. 内置 NoneBot 工具**
  - [ ] `nonebot.send_current_session_msg`
  - [ ] `nonebot.get_msg`
  - [ ] `nonebot.get_group_member_info`
  - [ ] `nonebot.get_group_msg_history`
  - [ ] 工具全部走注册表，不让 Agent Core 直接依赖 NoneBot

- [ ] **5. 显式插件工具注册**
  - [ ] 稳定 `register_agent_tool()` API
  - [ ] 统一 schema 字段命名：`input_schema` vs `inputSchema`
  - [ ] 增加风险级别：`read / reply / dangerous`
  - [ ] 增加示例 `weather.query`
  - [ ] 写 `docs/tool-registration.md`

- [ ] **6. 权限与会话安全**
  - [ ] Bridge 层检查用户/群白名单
  - [ ] Core 层检查工具风险等级
  - [ ] `dangerous` 默认拒绝
  - [ ] `reply` 默认限制当前 session
  - [ ] 每个 `session_key` 串行处理
  - [ ] 记录工具调用审计信息

- [ ] **7. 上下文和存储**
  - [ ] 区分 active messages 和 passive context
  - [ ] 群聊普通消息只进 passive context
  - [ ] 加 SQLite session storage
  - [ ] 重启后恢复会话
  - [ ] 加简单上下文预算截断
  - [ ] 后续再做摘要压缩

- [ ] **8. 测试与验收**
  - [ ] Agent Core 协议模型测试
  - [ ] Agent Core runtime tool loop 测试
  - [ ] Bridge 私聊映射测试
  - [ ] Bridge 群聊 @ / prefix / passive context 测试
  - [ ] Tool registry 测试
  - [ ] MCP list/call 集成测试
  - [ ] 一条端到端 smoke test：模拟 QQ event -> Core -> tool -> final reply
