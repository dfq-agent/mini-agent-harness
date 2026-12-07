# 交接说明（新会话从这里开始）

> 更新：2026-12-07（第二轮）。评测报告、地域运行时、引用审计 v1 已接通，本文是唯一交接凭据。
> 先读本文件 → 再读 `docs/corpus-report.md`（补齐报告）→ 计划文件 `md-declarative-tarjan.md`（0.20–0.26）。

## 1. 项目一句话

「劳有据」：面向中国大陆劳动者的劳动维权导航 LLM Agent。确定性流水线 + 局部 Agent loop：
引导采集 → 争点识别 → 条文级检索 → 确定性计算 → 证据/行动方案 → 引用审计 → 转介。

## 2. 当前状态（2026-12-07，实测）

| 项 | 状态 |
|---|---|
| 语料 | `corpus/national/` **30 部 / 1445 条**，每部带 frontmatter（law_id / issuer / promulgated / effective / revised / source_url / verified_at） |
| 参数表 | `data/local_params.csv` **428 行**：31 省 + 全国，25 种参数，仅 3 行 unknown |
| 索引 | `corpus/index/articles.jsonl`（992KB）+ `embeddings.npy`（498→ 现为 1445×512，2.9MB）；`load_articles()` 13ms |
| 测试 | **210 passed** |
| 检索 | `2gram / bm25 / vector / hybrid` + 查询改写 + `jurisdiction` 过滤（默认只查全国法） |
| 地域 | `mini_harness/jurisdiction.py`：31 省参数读取、城市/省名解析、社平工资/最低工资、覆盖说明 |
| 计算器 | 4 个；`severance`/`overtime` 支持可选 `jurisdiction`（显式 `local_*` 优先） |
| 引用审计 | `mini_harness/citation.py` v1：存在性 + 引文匹配 + 可选 LLM judge + 门禁；`--audit` 可演示 |
| 模型 | `.env` 中 `MODEL_ID=deepseek-v4-flash`（**禁止读取或打印 key**） |

**全量语料下的检索评测（33 条查询，`eval/reports/retrieval.md`）**：

| 方法 | hit@1 | hit@5 | MRR |
|---|---|---|---|
| 2gram | 0.394 | 0.727 | 0.524 |
| bm25 | 0.545 | 0.818 | 0.650 |
| vector | 0.515 | 0.879 | 0.664 |
| hybrid | 0.576 | 0.879 | 0.696 |
| hybrid_rewrite | 0.576 | **0.909** | 0.714 |

> 语料从 259 → 1445 条，干扰项增加，分数按预期下降。这是正常现象，报告里要写清楚“同一语义、不同语料规模不可直接比较”。

## 3. 已完成的工程

- 语料导入：`scripts/import_law.py`（HTML → Markdown，SPEC 登记元数据）、`scripts/build_index.py`（含条号连续性/重复/名称碰撞校验、`--strict`）
- 参数表：`data/local_params.csv` + `scripts/build_local_params.py`、`update_min_wage.py`、`update_social_wage.py`、`update_maternity.py`、`update_high_temp.py`、`fill_remaining_params.py`、`parse_mohrss_min_wage.py`、`update_text_param.py`，校验库 `scripts/local_params_lib.py`，测试 `tests/test_local_params.py`
- 检索：`mini_harness/retrieval.py`（四档 + 改写 + scope 过滤）、`bm25.py`、`embeddings.py`、`rewrite.py`
- 地域：`mini_harness/jurisdiction.py`；`corpus/local/README.txt` 约定；`Article.scope`；索引已写入 `scope`
- 计算器：`severance` 查社平工资 3 倍封顶（`annual/4`，江苏 25127）；`overtime` 查最低工资（默认第一档，可传 `min_wage_tier`）
- 引用审计：`mini_harness/citation.py`；`tests/test_citation.py`；`python -m mini_harness "问题" --audit`
- 评测：`eval/queries.jsonl`、`eval/run_retrieval_eval.py`（报告头为活数据）、`eval/reports/`

## 4. 已知问题 / 边界

1. **地方细则目录为空**：`corpus/local/` 只有 `.gitkeep` 和 `README.txt`。过滤逻辑已实现：未收录时只返回全国法，并在 `search_law` 的 `note` 里标注“地方性法规库暂未收录”。不要往 `corpus/local/` 放 `.md` 说明文件（会被当法规解析）。
2. **引用审计只做到 v1**：存在性、引文匹配、门禁是确定性的；支撑性 judge 默认关闭，没 judge 时标 `uncertain`，不假装判断。judge 需要 `--audit` 之外的显式调用/后续 pipeline 接入。
3. **pipeline 未串通**：`intake.py` / `issue.py` / playbooks 还在，但采集 → 检索 → 计算 → 行动 → 审计没有统一入口；`CaseProfile.jurisdiction` 字段已加，但 intake 还没有地区问题。
4. **工具输出契约变了**：`tools/search_law.run()` 现在返回对象 `{results, jurisdiction, scopes, note}`；`retrieval.search_law()` 仍返回 list（eval 用）。
5. 30 部语料中有 3 行参数为 unknown，见 `data/local_params.csv` 的 `note` 列。

## 5. 下一步优先级（建议）

1. **pipeline 串通**（简历/毕设主证据）：采集 → 争点 → 检索（带 jurisdiction）→ 计算 → 行动方案 → 引用审计；输出统一 JSON。
2. **端到端评测**：`eval/cases.jsonl` 迁移/扩充，接 `citation` 和 `run_calculator`；L1–L4 消融。
3. **覆盖率评测**：`eval/coverage.jsonl`（answerable rate + 按省分组）。
4. **引用支撑性 judge 接入**：`make_llm_judge()` 已有，接到 pipeline；两次判定不一致降级，人工抽检算 kappa。
5. **地方细则**：按目标城市（苏州/南京/杭州/上海/广州/深圳）补 `corpus/local/<省>/`，重建 index + embeddings。
6. **FastAPI + SSE + SQLite + Docker**。

## 6. 硬规则

1. 数据必须准确、不许编；查不到 → `unknown` + 说明。
2. 每条语料/参数必须有官方来源链接 + 核验日期。
3. 入库四条门槛：官方 URL、状态有效、条号 1..N 连续、抽查 5 条逐字一致。
4. 开源数据只作候选文本，必须过门槛。
5. **不要打开 `.env`，不要打印任何 key。**

## 7. 已验证的坑

| 坑 | 结论 |
|---|---|
| `mohrss.gov.cn` | JS 反爬，curl 拿不到正文 → 用省级人社厅镜像 |
| `flk.npc.gov.cn` | 单页应用，无公开 API |
| GitHub API | `api.github.com` 返回 `http=000`；`raw.githubusercontent.com` 可用 |
| `twang2218/law-datasets` | `laws.json` 在 Git LFS，raw 只有指针 |
| 工资支付暂行规定 | **20 条**（不是 21） |
| 产假 | 劳动法 62 条“不少于 90 天”已过时，现行 **98 天**（女职工特别规定第 7 条） |
| CSV 编码 | `local_params.csv` 带 UTF-8 BOM，读时用 `utf-8-sig` |
| `search_law` 返回值 | 工具层返回对象 `{results, jurisdiction, scopes, note}`；`retrieval.search_law()` 仍返回 list |
| 社平工资封顶 | 3 倍月均封顶用 `annual / 4` 算（江苏精确 25127），不要先除 12 再乘 3 |
| `corpus/local` | 说明文件必须是 `.txt`；`.md` 会被 `rglob("*.md")` 当法规解析 |

## 8. 常用命令

```bash
cd e:/lcc/mini-harness
../.venv/Scripts/python.exe -m pytest -q
../.venv/Scripts/python.exe scripts/build_index.py --check --strict
../.venv/Scripts/python.exe scripts/build_index.py
../.venv/Scripts/python.exe scripts/build_embeddings.py
../.venv/Scripts/python.exe -m eval.run_retrieval_eval
../.venv/Scripts/python.exe -m mini_harness "问题"
../.venv/Scripts/python.exe -m mini_harness "问题" --audit
../.venv/Scripts/python.exe -m mini_harness --calc severance --json '{"start_date":"2010-01-01","end_date":"2025-01-01","monthly_wage":"30000","termination_type":"article_41","jurisdiction":"江苏"}'
```

## 8.1 每日自动提交（Windows 计划任务）

- 任务名：`LaborRights Daily Git Push`，每天 **21:00** 运行 `scripts/daily_push.cmd`。
- 流程：`git add -A` → 疑似密钥扫描 → commit → push。
- 日志：`%LOCALAPPDATA%\LaborRights\daily_push.log`。
- 手动：`scripts\daily_push.cmd`；只看不提交：`scripts\daily_push.cmd --dry-run`。
- 重新注册：`powershell -ExecutionPolicy Bypass -File scripts\install_daily_push_task.ps1`。
- 任务用 `StartWhenAvailable`：关机/睡眠错过 21:00 时，下次开机/唤醒后补跑。

## 9. 文件地图

| 文件 | 作用 |
|---|---|
| `docs/corpus-report.md` | 语料补齐报告（完成 / 未找到 / 不确定） |
| `docs/corpus-plan.md` | 30 部清单与勾选 |
| `docs/corpus-progress.md` | 补齐过程记录 |
| `corpus/national/*.md` | 30 部国家法语料 |
| `corpus/local/README.txt` | 地方细则目录约定（目前为空） |
| `data/local_params.csv` | 31 省参数表（428 行） |
| `mini_harness/jurisdiction.py` | 地域解析 + 参数读取 + 覆盖说明 |
| `mini_harness/citation.py` | 引用审计 v1 |
| `mini_harness/` | 检索、工具、计算器、采集、争点 |
| `eval/` | 评测集与报告 |
| `tests/` | 210 条测试 |
| `C:\Users\dfq\.claude\plans\md-declarative-tarjan.md` | 总计划 |
