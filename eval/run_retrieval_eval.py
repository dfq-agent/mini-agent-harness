"""检索评测：同一批查询，对比 2-gram 基线 与 BM25。

用法：
    python -m eval.run_retrieval_eval
    python -m eval.run_retrieval_eval --top-k 5 --report eval/reports/retrieval.md

指标：
- hit@1 / hit@5：期望条文是否出现在第 1 位 / 前 5 位；
- recall@5：单条 gold 场景下等于 hit@5；
- MRR：期望条文排名的倒数平均。
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from mini_harness import retrieval  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
QUERIES = ROOT / "eval" / "queries.jsonl"
METHODS = ("2gram", "bm25", "vector", "hybrid", "hybrid_rewrite")


def split_method(label: str) -> tuple[str, bool]:
    """`hybrid_rewrite` → ("hybrid", True)；其余 → (label, False)。"""
    if label.endswith("_rewrite"):
        return label[: -len("_rewrite")], True
    return label, False


def load_queries() -> list[dict]:
    with QUERIES.open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def evaluate(label: str, cases: list[dict], top_k: int) -> dict:
    method, rewrite = split_method(label)
    hit1 = hitk = 0
    reciprocal: list[float] = []
    latencies: list[float] = []
    failures: list[dict] = []
    by_law: dict[str, list[bool]] = {}

    for case in cases:
        started = time.perf_counter()
        results = retrieval.search_law(
            case["query"], top_k=top_k, method=method, rewrite=rewrite
        )
        latencies.append((time.perf_counter() - started) * 1000)

        rank = 0
        for index, (article, _) in enumerate(results, start=1):
            if article.law_name == case["law"] and article.article_num == case["article"]:
                rank = index
                break

        hit1 += rank == 1
        hitk += rank > 0
        reciprocal.append(1 / rank if rank else 0.0)
        by_law.setdefault(case["law"], []).append(rank > 0)
        if rank == 0:
            failures.append(
                {
                    "id": case["id"],
                    "query": case["query"],
                    "expected": f'{case["law"]}第{case["article"]}条',
                    "got": [f"{a.law_name}第{a.article_num}条" for a, _ in results],
                    "note": case.get("note", ""),
                }
            )

    total = len(cases)
    return {
        "method": label,
        "hit@1": hit1 / total,
        "hit@k": hitk / total,
        "mrr": statistics.mean(reciprocal),
        "p50_ms": statistics.median(latencies),
        "failures": failures,
        "by_law": {law: sum(v) / len(v) for law, v in by_law.items()},
        "total": total,
    }


def corpus_stats(articles=None) -> dict[str, int]:
    """统计当前语料规模；优先用传入的 Article 序列，默认读运行时索引。"""
    if articles is None:
        articles = retrieval.load_articles()

    national = [article for article in articles if "local" not in article.source_path.parts]
    laws = {article.law_name for article in articles}
    national_laws = {article.law_name for article in national}
    return {
        "laws": len(laws),
        "articles": len(articles),
        "national_laws": len(national_laws),
        "national_articles": len(national),
        "local_laws": len(laws) - len(national_laws),
        "local_articles": len(articles) - len(national),
    }


def render(reports: list[dict], top_k: int, *, cases: list[dict], articles=None) -> str:
    stats = corpus_stats(articles)
    query_laws = sorted({case["law"] for case in cases})
    lines = [
        "# 检索评测报告",
        "",
        f"- 查询数：{reports[0]['total']}",
        f"- 评测覆盖法规：{len(query_laws)} 部（{'、'.join(query_laws)}）",
        f"- top_k：{top_k}",
        (
            f"- 语料：{stats['laws']} 部法规 / {stats['articles']} 条"
            f"（国家法 {stats['national_laws']} 部 / {stats['national_articles']} 条；"
            f"地方细则 {stats['local_laws']} 部 / {stats['local_articles']} 条）"
        ),
        "- 说明：语料扩容后，hit@k 与旧报告不可直接横向比较。",
        "",
        "## 总表",
        "",
        f"| 方法 | hit@1 | hit@{top_k} | MRR | P50 延迟 |",
        "|---|---|---|---|---|",
    ]
    for report in reports:
        lines.append(
            f"| {report['method']} | {report['hit@1']:.3f} | "
            f"{report['hit@k']:.3f} | {report['mrr']:.3f} | {report['p50_ms']:.2f} ms |"
        )

    lines += ["", "## 分法规 hit@" + str(top_k), "", "| 方法 | 法规 | hit |", "|---|---|---|"]
    for report in reports:
        for law, value in sorted(report["by_law"].items()):
            lines.append(f"| {report['method']} | {law} | {value:.3f} |")

    lines += ["", "## 失败案例", ""]
    for report in reports:
        lines.append(f"### {report['method']}（{len(report['failures'])} 条未命中）")
        if not report["failures"]:
            lines.append("")
            lines.append("无。")
            continue
        lines += ["", "| id | 查询 | 期望 | 实际前 5 | 备注 |", "|---|---|---|---|---|"]
        for fail in report["failures"]:
            got = "、".join(fail["got"][:5])
            lines.append(
                f"| {fail['id']} | {fail['query']} | {fail['expected']} | {got} | {fail['note']} |"
            )
        lines.append("")
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--report", default="eval/reports/retrieval.md")
    args = parser.parse_args()

    cases = load_queries()
    reports = [evaluate(method, cases, args.top_k) for method in METHODS]
    text = render(reports, args.top_k, cases=cases)

    target = ROOT / args.report
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")

    for report in reports:
        print(
            f"{report['method']:>6}: hit@1={report['hit@1']:.3f} "
            f"hit@{args.top_k}={report['hit@k']:.3f} MRR={report['mrr']:.3f} "
            f"P50={report['p50_ms']:.2f}ms"
        )
    print(f"报告已写入 {target}")


if __name__ == "__main__":
    main()
