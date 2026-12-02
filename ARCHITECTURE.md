# 架构

## 数据流

```
用户问题
   │
   ▼
__main__.py  ── 追加 user message ──▶  agent.run()
                                          │
              ┌───────────────────────────┘
              ▼
        ┌───────────┐   有 tool_use?    ┌──────────────────┐
        │  LLM API  │ ─────── yes ────▶ │ dispatch by name │
        └─────┬─────┘                   └────────┬─────────┘
              │ no                               │
              ▼                                  ▼
          返回最终答案                  执行 search/read/save
              │                                  │
              │                    tool_result 回填 messages
              │                                  │
              └──────────── 循环 ◀──────────────┘

每次调 LLM 之前：context.prepare(messages)
```

## 模块

| 文件 | 职责 | 对应 learn-claude-code |
|---|---|---|
| `llm.py` | 读取 `.env`，创建 Anthropic 兼容客户端，带超时和重试 | — |
| `agent.py` | 主循环、最大步数、工具分发、未知工具兜底、异常转 tool_result | s01 + s02 |
| `context.py` | 消息数/字符预算、旧消息截断、大结果落盘、超限摘要 | s08 简化版 |
| `memory.py` | 读取/追加 `notes/notes.jsonl`，把旧笔记注入 system | s09 简化版 |
| `tools/*.py` | 每个工具一个文件：`SCHEMA` + `run()` | s02 |

## 关键决策（面试要能解释）

1. **最大步数 `max_steps=8`**
   防止模型陷入"搜了又搜"死循环。到上限时返回"未能完成 + 已收集的信息"，而不是抛异常。

2. **未知工具不崩溃**
   `TOOL_HANDLERS.get(name)` 返回 `Unknown tool: xxx. Available: ...` 作为 `tool_result`，让模型自己纠正。

3. **工具异常也变成 `tool_result`**
   工具抛异常不能打断循环；把 `Error: ...` 回填给模型，它能换参数重试。

4. **所有工具路径限制在项目内**
   `read_doc` 只能读 `corpus/`，`save_note` 只能写 `notes/`。这是最小权限边界。

5. **上下文按成本分级**
   先丢可恢复的（大结果落盘、旧消息归档），最后才调模型摘要。每一步保留回取路径。

6. **终止条件**
   模型不再返回 `tool_use`，或达到 `max_steps`。

## 为什么不是更复杂

- 不做向量库：关键词检索足够跑通评测，也避免"又一个 RAG"。
- 不做多 Agent：300–500 行的项目，单循环才能每一行都讲清楚。
- 不做 Web：CLI + 评测脚本就能演示，也符合"skills 化，不平台化"。

## 待实现清单

- [ ] 第 2 周：`llm.py` / `agent.py` / 3 个工具 / CLI
- [ ] 第 3 周：`context.py` / `memory.py` / 30 题评测
- [ ] 第 4 周：README 指标回填 + 5 分钟 demo 脚本
