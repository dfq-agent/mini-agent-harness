# mini-agent-harness

一个 300–500 行的文档问答 Agent harness：给模型 3 个工具、一个带边界的主循环、一套可量化的上下文管理，用 30 题评测证明它可靠。

> **Status: WIP** — v0 代码正在开发中（目标 2026-12 中旬可运行）。当前仓库包含项目设计、架构与工作流文档，快速开始命令尚未实现。

## 为什么做

不是为了再做一个 RAG，而是为了讲清楚 Agent 工程的最小闭环：

```
LLM + 工具 + 循环 + 上下文管理 + 终止条件 + 可量化评测
```

架构参考 [learn-claude-code](https://github.com/shareAI-lab/learn-claude-code) 的 s01 / s02 / s08，**代码自己重写**，不是复刻。

## 它做什么

用户在 CLI 里问一个关于本地文档库的问题：

```bash
python -m mini_harness "退款政策里多少天内可以无理由退货？"
```

Agent 会：

1. 判断需要检索 → 调 `search_docs`
2. 看命中片段 → 需要上下文时调 `read_doc`
3. 信息够了 → 直接回答，并给出来源文件
4. 信息不够 → 明确说"文档里没有"，不编

## 3 个工具

| 工具 | 作用 | 关键约束 |
|---|---|---|
| `search_docs(query, top_k)` | 在 `corpus/` 里做关键词检索，返回命中的文件和片段 | 不返回全文，只给片段 + 路径 |
| `read_doc(path)` | 读某篇文档的完整内容 | 只能读 `corpus/` 内的文件 |
| `save_note(title, content)` | 把结论写进 `notes/notes.jsonl`，跨提问复用 | 只能写 `notes/` |

## 快速开始

```bash
cd mini-harness
pip install -r requirements.txt
cp .env.example .env          # 填 ANTHROPIC_API_KEY / MODEL_ID
python -m mini_harness "你的问题"
```

## 评测（第 3 周）

```bash
python -m eval.run_eval
```

指标：

- 任务成功率（答对 / 30）
- 工具调用正确率（该搜的搜了、该读的读了）
- 引用正确率（答案里的来源真实存在）
- 拒答正确率（文档没有时是否说没有）

## 局限（主动写出来）

- 检索是关键词匹配，不是向量检索；同义改写会漏。
- 单轮 CLI，无 Web、无多 Agent、无权限系统。
- 上下文压缩是简化版：只保留最近 N 条 + 大结果落盘 + 超限摘要。

## 目录

```
mini-harness/
├─ mini_harness/
│  ├─ __main__.py      # CLI 入口
│  ├─ llm.py           # 模型客户端
│  ├─ agent.py         # 主循环 + 工具分发
│  ├─ context.py       # 上下文预算 / 截断 / 摘要
│  ├─ memory.py        # 跨提问笔记
│  └─ tools/
│     ├─ search_docs.py
│     ├─ read_doc.py
│     └─ save_note.py
├─ corpus/             # 被检索的文档
├─ notes/              # save_note 的落盘位置
├─ eval/
│  ├─ cases.json       # 30 题
│  └─ run_eval.py
├─ ARCHITECTURE.md
└─ WORKFLOW.md
```

> 参考 learn-claude-code 的架构设计，代码为本项目自行重写。
