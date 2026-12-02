# mini-agent-harness

一个 300–500 行的劳动法规问答 Agent harness：给模型 3 个工具、一个带边界的主循环、一套可量化的上下文管理，用 30—50 个公开案例评测证明它可靠。

> **Status: v0** — `--ping` + `read_doc` 已可运行；`search_docs` / `save_note` / 评测开发中。

## 为什么做

不是为了再做一个 RAG，而是为了讲清楚 Agent 工程的最小闭环：

```
LLM + 工具 + 循环 + 上下文管理 + 终止条件 + 可量化评测
```

架构参考 [learn-claude-code](https://github.com/shareAI-lab/learn-claude-code) 的 s01 / s02 / s08，**代码自己重写**，不是复刻。

## 它做什么

用户在 CLI 里问一个劳动法问题：

```bash
python -m mini_harness "试用期最长可以多久？"
```

Agent 的目标流程：

1. 判断需要检索 → 调 `search_docs`
2. 看命中片段 → 需要上下文时调 `read_doc`
3. 信息够了 → 直接回答，并给法条出处
4. 信息不够 → 明确说“文档里没有”，不编

当前 v0 只实现了 `read_doc`；`search_docs` / `save_note` 是接下来要写的。

## 3 个工具（目标）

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
python -m mini_harness --ping
python -m mini_harness "试用期最长可以多久？"
```

## 评测（第 3 周）

```bash
python -m eval.run_eval
```

指标：

- 任务成功率（答对 / 30）
- 工具调用正确率（该搜的搜了、该读的读了）
- 引用正确率（答案里的法条真实存在）
- 拒答正确率（文档没有时是否说没有）

## 局限（主动写出来）

- 检索是关键词匹配，不是向量检索；同义改写会漏。
- 单轮 CLI，无 Web、无多 Agent、无权限系统。
- 上下文压缩是简化版：只保留最近 N 条 + 大结果落盘 + 超限摘要。
- **法律信息仅供参考，不构成法律意见；各地细则不同，请拨打当地 12348/12333 核实。**

## 目录

```text
mini-harness/
├─ mini_harness/
│  ├─ __main__.py      # CLI 入口
│  ├─ llm.py           # 模型客户端
│  ├─ agent.py         # 主循环 + 工具分发
│  ├─ context.py       # 上下文预算 / 截断 / 摘要（待写）
│  ├─ memory.py        # 跨提问笔记（待写）
│  └─ tools/
│     ├─ read_doc.py   # v0 已实现
│     ├─ search_docs.py（待写）
│     └─ save_note.py（待写）
├─ corpus/             # 法规文档
├─ notes/              # save_note 的落盘位置（待写）
├─ eval/
│  ├─ cases.json       # 公开案例评测集（10 个种子）
│  └─ run_eval.py      # 待写
├─ scripts/
│  └─ daily_push.sh    # 每天一键提交推送
├─ ARCHITECTURE.md
└─ WORKFLOW.md
```

> 参考 learn-claude-code 的架构设计，代码为本项目自行重写。
