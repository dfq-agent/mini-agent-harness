from __future__ import annotations

from pathlib import Path

from mini_harness.retrieval import Article
from scripts.build_index import check as index_check
from scripts.check_corpus import validate


def article(
    number: int,
    law_name: str = "测试法",
    law_id: str = "test",
    source_url: str = "https://www.gov.cn/test.htm",
) -> Article:
    return Article(
        law_name=law_name,
        article_no=f"第{number}条",
        article_num=number,
        text=f"正文{number}",
        source_path=Path("corpus/national/测试法.md"),
        law_id=law_id,
        source_url=source_url,
    )


def write_file(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "测试法.md"
    path.write_text(text, encoding="utf-8")
    return path


def test_validate_accepts_clean_corpus(tmp_path):
    path = write_file(
        tmp_path,
        "---\nsource_url: https://www.gov.cn/test.htm\nverified_at: 2026-12-06\n---\n",
    )
    files = {"测试法": (path, [article(1), article(2), article(3)])}
    problems, total = validate(files, {"测试法": 3})
    assert problems == []
    assert total == 3


def test_validate_catches_duplicates_missing_and_count(tmp_path):
    path = write_file(
        tmp_path,
        "---\nsource_url: https://www.163.com/test.htm\n---\n",
    )
    files = {
        "测试法": (
            path,
            [
                article(1, source_url="https://www.163.com/test.htm"),
                article(1, source_url="https://www.163.com/test.htm"),
                article(3, source_url="https://www.163.com/test.htm"),
            ],
        )
    }
    problems, _ = validate(files, {"测试法": 4})
    text = "\n".join(problems)
    assert "重复条号" in text
    assert "缺号" in text
    assert "条数" in text
    assert "不是官方域名" in text
    assert "缺少 verified_at" in text


def test_validate_catches_manifest_file_missing(tmp_path):
    files = {}
    problems, total = validate(files, {"测试法": 3})
    assert total == 0
    assert any("corpus 缺文件" in problem for problem in problems)


def test_build_index_check_catches_duplicates_and_collisions():
    problems = index_check(
        [
            article(1, law_name="同名法", law_id="a"),
            article(1, law_name="同名法", law_id="b"),
        ]
    )
    text = "\n".join(problems)
    assert "重复条号" in text
    assert "名称碰撞" in text
