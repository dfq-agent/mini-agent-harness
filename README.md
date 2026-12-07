# mini-agent-harness

一个 300–500 行的劳动法规问答 Agent harness：给模型 3 个工具、一个带边界的主循环、一套可量化的上下文管理，用 30—50 个公开案例评测证明它可靠。

> **Status: 可用原型** — 条文级检索（2gram / BM25 / 向量 / 混合）、4 个确定性计算器、30 部 / 1445 条国家法语料、31 省参数表、引用审计 v1 已接通；交接见 `docs/handoff.md`。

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

1. 判断需要检索 → 调 `search_law`
2. 看命中片段 → 需要上下文时调 `read_doc`
3. 信息够了 → 直接回答，并给法条出处
4. 信息不够 → 明确说“文档里没有”，不编

当前已接通 4 个工具；`search_law` 返回片段和地域覆盖说明，引用前必须用 `read_article` 读全文。

## 4 个工具

| 工具 | 作用 | 关键约束 |
|---|---|---|
| `search_law(query, top_k, method, rewrite, jurisdiction)` | 条文级检索，返回片段 + `scope` + 地域覆盖说明 | 不返回全文；默认只查全国法 |
| `read_article(law_name, article_no)` | 按法规名 + 条号精确读取原文 | 引用校验的地基 |
| `read_doc(path)` | 读 `corpus/` 内整篇文档 | 路径限制在 `corpus/` |
| `run_calculator(name, inputs)` | 经济补偿 / 加班费 / 双倍工资 / 仲裁时效 | 确定性 Python；可选 `jurisdiction` |

## 快速开始

```bash
cd mini-harness
pip install -r requirements.txt
cp .env.example .env          # 填 ANTHROPIC_API_KEY / MODEL_ID
python -m mini_harness --ping
python -m mini_harness "试用期最长可以多久？"
```

## 每日自动提交

Windows 计划任务 `LaborRights Daily Git Push` 每天 **21:00** 运行 `scripts/daily_push.cmd`：
`git add -A` → 疑似密钥扫描 → `git commit` → `git push`。

- 日志：`%LOCALAPPDATA%\LaborRights\daily_push.log`
- 手动运行：`scripts\daily_push.cmd`
- 只看不提交：`scripts\daily_push.cmd --dry-run`
- 重新注册任务：`powershell -ExecutionPolicy Bypass -File scripts\install_daily_push_task.ps1`
- 电脑关机/睡眠时，任务设为 `StartWhenAvailable`，下次开机/唤醒后补跑。
- 没有改动时脚本会直接退出，不会产生空提交。

## 检索评测

```bash
python -m eval.run_retrieval_eval
```

33 条标注查询，当前语料 **30 部 / 1445 条**：

| 方法 | hit@1 | hit@5 | MRR |
|---|---|---|---|
| 2gram | 0.394 | 0.727 | 0.524 |
| bm25 | 0.545 | 0.818 | 0.650 |
| vector | 0.515 | 0.879 | 0.664 |
| hybrid | 0.576 | 0.879 | 0.696 |
| hybrid_rewrite | 0.576 | **0.909** | **0.714** |

报告写入 `eval/reports/retrieval.md`；语料扩容后与旧报告不可直接横向比较。

## 局限（主动写出来）

- 检索有四种方法可切换：`2gram` / `bm25` / `vector` / `hybrid`，并可叠加查询改写。33 条标注查询上 hit@5：0.727 → 0.818 → 0.879 → 0.879 → **0.909**（hybrid + 改写），MRR 0.714。
- 评测集只有 33 条、且词表参考过失败案例，0.909 **不代表真实世界 90.9%**；下一步要补未参与调参的锁定测试集。
- embedding 后端可切 `local`（BGE-small-zh）或 `zhipu`（embedding-3）；实测本地更好更快，默认本地。
- 预建索引（`corpus/index/articles.jsonl`）在当前 1445 条规模下的价值是结构稳定、可版本管理；真正的性能收益要等结果缓存。
- 地方细则目录 `corpus/local/` **目前为空**；未收录时检索只返回全国法，并在结果里标注“地方性法规库暂未收录”。
- 参数表 `data/local_params.csv` 带 UTF-8 BOM，读取必须 `utf-8-sig`；语料/参数更新后运行时需重启（`lru_cache`）。
- 单轮 CLI，无 Web、无多 Agent、无权限系统。
- 上下文压缩是简化版：只保留最近 N 条 + 大结果落盘 + 超限摘要。
- **法律信息仅供参考，不构成法律意见；各地细则不同，请拨打当地 12348/12333 核实。**

## 目录

```text
mini-harness/
├─ mini_harness/
│  ├─ __main__.py      # CLI 入口（ask / --calc / --audit）
│  ├─ llm.py           # 模型客户端
│  ├─ agent.py         # 主循环 + 工具分发
│  ├─ retrieval.py     # 条文检索 + scope 过滤
│  ├─ bm25.py / embeddings.py / rewrite.py
│  ├─ jurisdiction.py  # 31 省参数表读取与解析
│  ├─ citation.py      # 引用存在性 + 引文匹配 + 门禁
│  ├─ schemas.py       # CalcResult / CaseProfile
│  ├─ intake.py / issue.py / playbooks/
│  ├─ calculators/     # severance / overtime / double_wage / limitation
│  └─ tools/           # search_law / read_article / read_doc / run_calculator
├─ corpus/
│  ├─ national/        # 30 部国家法
│  ├─ local/           # 地方细则（目前为空）
│  └─ index/           # articles.jsonl + embeddings.npy
├─ data/               # local_params.csv、manifest
├─ eval/               # queries.jsonl、run_retrieval_eval.py、reports/
├─ tests/              # 210 条测试
├─ scripts/            # 语料导入、索引构建、参数表更新
├─ ARCHITECTURE.md
└─ docs/handoff.md     # 新会话先读这里
```

> 参考 learn-claude-code 的架构设计，代码为本项目自行重写。
