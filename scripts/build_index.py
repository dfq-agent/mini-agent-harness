"""把 corpus/*.md 预解析成 corpus/index/articles.jsonl。

为什么要预建索引：
- 每次启动都重新扫描、切分全量语料（当前 1445 条），冷启动慢且重复劳动；
- 预建后启动只读一个 JSONL，快且结构稳定，便于评测和部署。

用法：
    python scripts/build_index.py            # 构建
    python scripts/build_index.py --check    # 只做条号连续性校验，不写文件
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from mini_harness import retrieval  # noqa: E402


def scan() -> list[retrieval.Article]:
    articles: list[retrieval.Article] = []
    for path in sorted(retrieval.CORPUS.rglob("*.md")):
        if "index" in path.parts:
            continue
        articles.extend(retrieval.parse_law_file(path))
    return articles


def check(articles: list[retrieval.Article]) -> list[str]:
    """按法规核对条号是否 1..N 连续、有无重复，以及名称是否碰撞。"""
    by_law: dict[str, list[int]] = {}
    law_ids: dict[str, set[str]] = {}
    for article in articles:
        by_law.setdefault(article.law_name, []).append(article.article_num)
        law_ids.setdefault(article.law_name, set()).add(article.law_id)

    problems: list[str] = []
    for law_name, numbers in by_law.items():
        unique = set(numbers)
        duplicates = sorted(n for n in unique if numbers.count(n) > 1)
        if duplicates:
            problems.append(f"{law_name} 重复条号：{duplicates[:10]}")
        missing = [n for n in range(1, max(unique) + 1) if n not in unique]
        if missing:
            problems.append(f"{law_name} 缺号：{missing[:10]}")
        if len(law_ids[law_name]) > 1:
            problems.append(f"名称碰撞：{law_name} 对应多个 law_id {sorted(law_ids[law_name])}")
    return problems


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="只校验，不写索引")
    parser.add_argument("--strict", action="store_true", help="有校验问题则退出码 1")
    args = parser.parse_args()

    started = time.perf_counter()
    articles = scan()
    scan_seconds = time.perf_counter() - started

    problems = check(articles)
    for problem in problems:
        print(f"[{'error' if args.strict else 'warn'}] {problem}")

    by_law: dict[str, int] = {}
    for article in articles:
        by_law[article.law_name] = by_law.get(article.law_name, 0) + 1

    print(f"法规 {len(by_law)} 部，条文 {len(articles)} 条，扫描解析耗时 {scan_seconds * 1000:.1f} ms")
    for law_name, count in sorted(by_law.items()):
        print(f"  - {law_name}: {count} 条")

    if args.check:
        if args.strict and problems:
            raise SystemExit(1)
        return

    target = retrieval.INDEX_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8") as handle:
        for article in articles:
            handle.write(
                json.dumps(
                    {
                        "law_id": article.law_id,
                        "law_name": article.law_name,
                        "article_no": article.article_no,
                        "article_num": article.article_num,
                        "text": article.text,
                        "source_path": article.source_path.relative_to(retrieval.ROOT).as_posix(),
                        "source_url": article.source_url,
                        "effective_date": article.effective_date,
                        "scope": article.scope,
                    },
                    ensure_ascii=False,
                )
                + "\n"
            )

    # 预热：让索引文件时间晚于语料，避免被判定为过期
    target.touch()
    print(f"已写入 {target}（{target.stat().st_size / 1024:.1f} KB）")


if __name__ == "__main__":
    main()
