"""严格语料门禁：条号、重复、期望条数、frontmatter、名称碰撞。

用法：
    python scripts/check_corpus.py
    python scripts/check_corpus.py --strict   # 有问题退出码 1
"""

from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mini_harness import retrieval  # noqa: E402

try:
    from lawlib import official_host_ok  # noqa: E402
except ImportError:
    from scripts.lawlib import official_host_ok  # type: ignore

MANIFEST_PATH = ROOT / "data" / "laws_manifest.json"
CORPUS = ROOT / "corpus" / "national"


def scan() -> dict[str, tuple[Path, list[retrieval.Article]]]:
    files: dict[str, tuple[Path, list[retrieval.Article]]] = {}
    for path in sorted(CORPUS.glob("*.md")):
        articles = retrieval.parse_law_file(path)
        if not articles:
            continue
        name = articles[0].law_name
        if name in files:
            files[f"{name}（{path.name}）"] = (path, articles)
        else:
            files[name] = (path, articles)
    return files


def validate(
    files: dict[str, tuple[Path, list[retrieval.Article]]],
    expected: dict[str, int],
) -> tuple[list[str], int]:
    problems: list[str] = []
    total = 0

    for name, (path, articles) in files.items():
        total += len(articles)
        numbers = [article.article_num for article in articles]
        counter = Counter(numbers)
        duplicates = sorted(number for number, count in counter.items() if count > 1)
        missing = [number for number in range(1, max(numbers) + 1) if number not in counter]
        if duplicates:
            problems.append(f"{name} 重复条号：{duplicates[:10]}")
        if missing:
            problems.append(f"{name} 缺号：{missing[:10]}")

        want = expected.get(name)
        if want is None:
            problems.append(f"{name} 未在 manifest 登记为 imported（或缺少期望条数）")
        elif len(articles) != want:
            problems.append(f"{name} 条数 {len(articles)} ≠ 期望 {want}")

        source_url = articles[0].source_url
        if not source_url or not official_host_ok(source_url):
            problems.append(f"{name} source_url 不是官方域名：{source_url or '空'}")

        frontmatter = path.read_text(encoding="utf-8").split("---", 2)
        meta = frontmatter[1] if len(frontmatter) >= 3 else ""
        if "verified_at:" not in meta or "verified_at: \n" in meta:
            problems.append(f"{name} 缺少 verified_at")

    missing_files = sorted(set(expected) - set(files))
    if missing_files:
        problems.append(f"manifest 标为 imported 但 corpus 缺文件：{missing_files}")
    return problems, total


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()

    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    expected = {
        law["short_name"]: law["expected_article_count"]
        for law in manifest["laws"]
        if law["import_status"] == "imported" and law.get("expected_article_count")
    }

    files = scan()
    for name, (_, articles) in files.items():
        print(f"  - {name}: {len(articles)} 条  1..{max(a.article_num for a in articles)}")

    problems, total = validate(files, expected)
    print(f"\n法规 {len(files)} 部，条文 {total} 条")
    if problems:
        print(f"问题 {len(problems)} 项：")
        for problem in problems:
            print(f"  [{'error' if args.strict else 'warn'}] {problem}")
        if args.strict:
            raise SystemExit(1)
    else:
        print("检查通过：条号连续、无重复、条数与 manifest 一致、来源与核验日期齐全。")


if __name__ == "__main__":
    main()
