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
          返回最终答案                  执行 search_law / read_article / run_calculator
              │                                  │
              │                    tool_result 回填 messages
              │                                  │
              └──────────── 循环 ◀──────────────┘

上下文管理：当前直接累积 messages（简化版）；完整预算/摘要待做。
```

## 模块

| 文件 | 职责 |
|---|---|
| `llm.py` | 读取 `.env`，创建 Anthropic 兼容客户端；`chat()` 支持可选 temperature/max_tokens |
| `agent.py` | 主循环、最大步数、工具分发、未知工具兜底、异常转 tool_result |
| `retrieval.py` | 条文索引、精确读取、2gram/BM25/向量/混合检索、scope 地域过滤 |
| `bm25.py` / `embeddings.py` / `rewrite.py` | BM25、BGE/智谱向量、口语查询改写 |
| `jurisdiction.py` | 31 省参数表读取、城市/省名解析、社平工资/最低工资/覆盖说明 |
| `citation.py` | 引用抽取、存在性、引文匹配、可选 LLM judge、门禁降级 |
| `calculators/*.py` | 4 个确定性计算器（经济补偿/加班费/双倍工资/时效） |
| `intake.py` / `issue.py` / `playbooks/` | 引导采集、规则争点识别、8 类争议 playbook |
| `schemas.py` | `CalcResult` / `LimitationResult` / `CaseProfile` |
| `tools/*.py` | 每个工具一个文件：`SCHEMA` + `run()` |

## 关键决策（面试要能解释）

1. **最大步数 `max_steps=6`**
   防止模型陷入"搜了又搜"死循环。到上限时返回"未能完成 + 已收集的信息"，而不是抛异常。

2. **未知工具不崩溃**
   `TOOL_HANDLERS.get(name)` 返回 `Unknown tool: xxx. Available: ...` 作为 `tool_result`，让模型自己纠正。

3. **工具异常也变成 `tool_result`**
   工具抛异常不能打断循环；把 `Error: ...` 回填给模型，它能换参数重试。

4. **所有工具路径限制在项目内**
   `read_doc` / `read_article` 只能读 `corpus/`（`read_article` 在已解析条文中查找，不接受路径）。这是最小权限边界。

5. **上下文按成本分级**
   先丢可恢复的（大结果落盘、旧消息归档），最后才调模型摘要。每一步保留回取路径。

6. **终止条件**
   模型不再返回 `tool_use`，或达到 `max_steps`。

## 检索方案：基线 → BM25 → 向量 → 混合（已有评测数字）

- **四档实现**：`2gram`（`retrieval._score`）、`bm25`（`bm25.py`）、`vector`（BGE 中文小模型 + 余弦，`embeddings.py`）、`hybrid`（BM25 与向量做 RRF 融合）。
- **数字**（33 条标注查询，30 部 / 1445 条语料，`eval/reports/retrieval.md`）：hit@5 依次 0.727 / 0.818 / 0.879 / 0.879；再叠加查询改写（`rewrite.py`）后 **0.909**，hit@1 0.576、MRR 0.714。语料扩容后与 259 条旧基线不可直接比较。
- **查询改写**：规则词表把“公司不给钱”改成“拖欠劳动报酬”，原查询与改写结果各走一路再融合，避免改写失败丢召回。
- **embedding 后端可切换**：`local`（BGE-small-zh，512 维，离线）与 `zhipu`（embedding-3，1024/2048 维，走 API）。实测本地 BGE 在本题集上更好且快约 60 倍（P50 3ms vs 200ms），因此默认本地；智谱后端保留为可选项（`.env` 设 `EMBEDDING_PROVIDER=zhipu` 后重建向量）。
- **代价**：向量/混合每次查询多 3–4ms；改写多一次字符串替换（几乎零成本），但词表要维护。
- **为什么保留多档**：基线是证明“优化有效”的参照物；只留最好的一档，就没法回答“为什么用向量”。

## 为什么不是更复杂

- 暂不做向量库：几百条条文用 numpy 余弦足够，上向量库只是增加运维负担。
- 不做多 Agent：300–500 行的项目，单循环才能每一行都讲清楚。
- 不做 Web：CLI + 评测脚本就能演示，也符合"skills 化，不平台化"。

## 进度

- [x] 30 部 / 1445 条国家法 + 预建索引 + 四档检索 + 33 条检索评测
- [x] 4 个确定性计算器 + 31 省参数表（`jurisdiction`）
- [x] 引用审计 v1（存在性 + 引文匹配 + 可选 judge + 门禁）
- [ ] `pipeline.py` 串通采集 → 争点 → 检索 → 计算 → 行动 → 审计
- [ ] `eval/coverage` 与端到端评测
- [ ] FastAPI / SSE / SQLite / Web / Docker
