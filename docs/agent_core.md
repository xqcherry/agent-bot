```
## 1. Agent Loop：核心中的核心

源码位置主要是 src/query.ts。

它的主函数是：

export async function* query(params: QueryParams)

这个 query() 不是普通函数，而是 AsyncGenerator。也就是说，它一边执行，一边不断往外吐事件：

用户消息
 -> 模型请求
 -> assistant 流式输出
 -> tool_use
 -> tool 执行中 progress
 -> tool_result
 -> 再次模型请求
 -> 最终 assistant 回复

这就是 ClaudeCode agent 的主循环。

你在 NoneBot Agent Core 里也应该有类似结构：

async def run_agent_turn(session, user_message):
    messages = session.messages + [user_message]

    while True:
        model_output = await llm.chat(messages, tools=tool_schemas)

        if model_output.has_tool_calls:
            for tool_call in model_output.tool_calls:
                result = await tool_runtime.call(tool_call)
                messages.append(tool_result_message(tool_call, result))
            continue

        messages.append(model_output.final_message)
        return model_output.final_message

注意重点：工具调用不是外部附加功能，而是 agent loop 的一部分。

## 2. Message Stream：所有状态都变成消息

ClaudeCode 不是简单保存"聊天文本"，它保存的是一串结构化消息：

user message
assistant message
assistant tool_use
user tool_result
system compact boundary
progress message
attachment message

这很重要，因为 agent 要能恢复上下文、继续执行、解释自己为什么调用工具。

你做 NoneBot Agent Core 时，不要只存：

{"role": "user", "content": "..."}

而要设计类似：

{
  "type": "user",
  "session_key": "group:123:user:456",
  "content": "查一下天气",
  "source": {
    "platform": "onebot",
    "group_id": 123,
    "user_id": 456,
    "message_id": 789
  }
}

工具结果也要进入消息历史：

{
  "type": "tool_result",
  "tool_call_id": "call_001",
  "tool_name": "weather.query",
  "content": {
    "city": "上海",
    "weather": "晴"
  }
}

ClaudeCode 的强大之处就在于：agent 的每一步行为都能回到上下文里。

## 3. Tool Runtime：模型不能直接干活，只能请求工具

源码核心是：

- src/Tool.ts
- src/tools.ts
- src/services/tools/toolOrchestration.ts
- src/services/tools/toolExecution.ts
- src/services/tools/StreamingToolExecutor.ts

ClaudeCode 的 Tool 抽象大概是：

Tool {
  name
  inputSchema
  description/prompt
  call()
  checkPermissions()
  isReadOnly()
  isConcurrencySafe()
}

你要在 NoneBot 版里做类似的 AgentTool：

class AgentTool:
    name: str
    description: str
    input_schema: dict
    permission: ToolPermission
    handler: Callable

工具调用流程应该是：

模型输出 tool_call
 -> 找 tool
 -> 校验 input schema
 -> 权限检查
 -> 调用 handler 或 MCP tool
 -> 记录 tool_result
 -> 回到 agent loop

你选择了"插件显式注册工具"，所以 NoneBot 插件侧就是注册这些 AgentTool。比如：

@agent_tool(
    name="weather.query",
    description="查询天气",
    input_schema={...},
)
async def query_weather(city: str):
    ...

然后 Agent Core 通过 MCP 看到它。

## 4. Permission：权限是工具系统的一部分

ClaudeCode 不会让模型随便执行 Bash、写文件、发请求。权限在工具执行前处理。

对应源码：

- src/utils/permissions/permissions.ts
- 各工具自己的 checkPermissions()
- src/components/permissions/*
- SDK/headless 的 control_request

你在 NoneBot 场景里的权限更重要，因为 agent 可以发群消息、撤回、禁言、踢人、调用插件。

所以工具要分级：

read-only:
  查天气、查群成员、读取消息历史

reply:
  回复当前会话、私聊回复、群聊回复

moderation:
  撤回、禁言、踢人、改群设置

external:
  HTTP 请求、文件访问、调用外部服务

Agent Core 不应该只相信模型。应该是：

模型请求 weather.query
 -> read-only，允许

模型请求 group.ban_user
 -> moderation，检查用户是否群主/管理员/超级用户
 -> 不满足则拒绝，并把拒绝结果返回给模型

这点和 ClaudeCode 完全一致：模型提出动作，runtime 决定能不能执行。

## 5. Session：会话不是聊天窗口，而是 Agent 状态容器

ClaudeCode 里 session 包含很多东西：

messages
session id
transcript
cost/usage
tools
permissions
file read cache
agent definitions
MCP clients
compact state

你在 NoneBot 里至少要有：

class AgentSession:
    session_key: str
    messages: list[AgentMessage]
    created_at: datetime
    updated_at: datetime
    active_task: Optional[Task]
    memory: dict
    trigger_mode: str

会话 key 你已经定了：

private:{user_id}
group:{group_id}:user:{user_id}

这很好。私聊和群聊要完全不同上下文。

## 6. Context Manager：群聊全量上下文要特殊处理

你希望支持三种触发方式：

@机器人
/ 或 - 前缀
全量聊天上下文

这里要学 ClaudeCode 的上下文思想：不是所有东西都应该直接塞进 prompt。

群聊全量上下文建议分成两类：

active message:
  触发 agent 回复的消息

passive context:
  群里普通聊天，只进入背景上下文，不主动回复

例如：

群友 A: 今天晚上吃什么
群友 B: 火锅吧
群友 C: @机器人 总结一下大家想吃什么

Agent 看到的应该是：

背景上下文:
- A: 今天晚上吃什么
- B: 火锅吧

当前请求:
- C: 总结一下大家想吃什么

不要让每条普通群消息都触发一次 LLM，否则成本、噪音和风控都会爆。

## 7. Sub Agent：ClaudeCode 的 delegation 思想

ClaudeCode 有 AgentTool，允许主 agent 启动子 agent：

主 agent
 -> 调用 AgentTool
 -> 子 agent 处理任务
 -> 返回结果给主 agent

源码是：

- src/tools/AgentTool/AgentTool.tsx
- src/tools/AgentTool/runAgent.ts
- src/tools/AgentTool/loadAgentsDir.ts

你第一版可以不做多 agent，但设计上要留接口：

class AgentDefinition:
    name: str
    description: str
    system_prompt: str
    tools: list[str]

未来你可以有：

chat-agent
group-summary-agent
plugin-caller-agent
moderation-agent
memory-agent

主 agent 判断任务复杂时，把任务交给专门 agent。

## 8. MCP：你选的工具连接标准

你选完整 MCP，这意味着：

Agent Core = MCP Client
NoneBot Bridge = MCP Server
NoneBot 插件工具 = MCP Tools

调用链是：

模型 tool_call: weather.query
 -> Agent Core tool runtime
 -> MCP client call_tool("weather.query")
 -> NoneBot Bridge MCP Server
 -> 对应 NoneBot 插件 handler
 -> 返回 tool_result
 -> Agent Core 继续模型循环

这和 ClaudeCode 接 MCP 的方式很接近。ClaudeCode 的 MCP tools 最后也会包装成统一 Tool，进入同一套权限和执行流程。

## 9. 你真正要"抽取"的不是源码，而是架构模式

不要从 ClaudeCode 里硬抠 query.ts 到 Python。它依赖大量 TS 类型、Anthropic SDK、CLI state、React/Ink、settings、telemetry、sessionStorage。

你应该抽取的是这些核心模式：

Query Loop
Message Model
Tool Interface
Tool Runtime
Permission Gate
Session Store
Context Compaction
Agent Definition
MCP Tool Adapter
Streaming Event Protocol

对应到你的项目就是：

agent_core/
  runtime.py          # agent loop
  messages.py         # message schema
  session.py          # session store
  tools/base.py       # tool abstraction
  tools/runtime.py    # tool execution
  permissions.py      # permission gate
  mcp/client.py       # MCP client
  model/provider.py   # LLM provider
  context.py          # context builder / compaction
  agents.py           # agent definitions

NoneBot Bridge：

nonebot_plugin_agent_bridge/
  event_mapper.py     # QQ event -> AgentEvent
  ws_client.py        # WebSocket client
  mcp_server.py       # expose NoneBot tools
  tool_registry.py    # register_agent_tool()
  permissions.py      # QQ/user/group level permission

## 10. 最核心的设计公式

你可以把整个系统记成这个公式：

Agent Core = LLM + Messages + Tools + Permissions + Sessions + Loop

NoneBot 只是输入输出平台：

NoneBot Bridge = QQ Event Adapter + Reply Adapter + Tool Provider

MCP 是两者之间的工具协议：

MCP = Agent 调用 NoneBot 插件能力的标准通道

所以最终架构是：

QQ/NapCat
  -> NoneBot
    -> Bridge 插件
      -> WebSocket AgentEvent
        -> Agent Core
          -> LLM
          -> Tool Call
          -> MCP Client
            -> NoneBot MCP Server
              -> 显式注册的 NoneBot 插件工具

如果下一步要继续，我建议先设计 Agent Core 的最小接口，包括 AgentEvent、AgentResponseEvent、AgentMessage、AgentTool、ToolResult、SessionKey。这几个定稳了，后面实现就不会乱。
```

