"""法条检索的第一组测试：先保证「取得到、取得对、找不到不崩」。"""

import json
from pathlib import Path

import pytest

from mini_harness.retrieval import (
    ArticleNotFound,
    chinese_to_int,
    load_articles,
    parse_article_no,
    read_article,
    search_law,
)


def test_chinese_to_int_common_article_numbers():
    assert chinese_to_int("第一条") == 1
    assert chinese_to_int("第十条") == 10
    assert chinese_to_int("第十九条") == 19
    assert chinese_to_int("第八十二条") == 82
    assert chinese_to_int("第一百零二条") == 102


def test_parse_article_no_accepts_arabic_and_chinese():
    assert parse_article_no("19") == 19
    assert parse_article_no("第十九条") == 19
    assert parse_article_no("第87条") == 87


def test_read_article_returns_exact_text():
    article = read_article("劳动合同法", "第十九条")
    assert article.law_name == "劳动合同法"
    assert article.article_num == 19
    assert "试用期不得超过一个月" in article.text


def test_read_article_normalizes_law_name_and_number():
    article = read_article("中华人民共和国劳动合同法（节选）", "87")
    assert article.article_num == 87
    assert "经济补偿标准的二倍" in article.text


def test_read_article_missing_raises_clear_error():
    with pytest.raises(ArticleNotFound) as exc:
        read_article("劳动合同法", "第九十九条")
    assert "未找到" in str(exc.value)


def test_path_traversal_is_not_a_file_read():
    # 法规名不是文件路径；../../.env 只会匹配不到任何法条
    with pytest.raises(ArticleNotFound):
        read_article("../../.env", "第一条")


def test_search_law_finds_probation_article():
    results = search_law("试用期 多久", top_k=5)
    numbers = [article.article_num for article, _score in results]
    assert 19 in numbers


def test_search_law_finds_severance_article():
    results = search_law("经济补偿 工作年限", top_k=5)
    numbers = [article.article_num for article, _score in results]
    assert 47 in numbers


def test_search_law_empty_query_returns_empty():
    assert search_law("   ") == []


def test_frontmatter_is_parsed_into_article():
    article = read_article("劳动合同法", "第十九条")
    assert article.law_id == "labor_contract"
    assert article.source_url.startswith("https://flk.npc.gov.cn/")
    assert article.effective_date == "2008-01-01"


def test_article_paragraphs_split_by_blank_line():
    article = read_article("劳动合同法", "第十四条")
    assert len(article.paragraphs) >= 2
    assert all(paragraph.strip() for paragraph in article.paragraphs)


def test_corpus_law_article_counts():
    counts: dict[str, int] = {}
    for article in load_articles():
        if article.scope != "全国":
            continue
        counts[article.law_name] = counts.get(article.law_name, 0) + 1

    # 基线 8 部仍用硬编码锁死，防止误改已有语料。
    baseline = {
        "劳动合同法": 98,
        "劳动法": 107,
        "劳动争议调解仲裁法": 54,
        "工伤保险条例": 67,
        "社会保险法": 98,
        "工资支付暂行规定": 20,
        "劳动合同法实施条例": 38,
        "女职工劳动保护特别规定": 16,
    }
    for name, count in baseline.items():
        assert counts[name] == count

    # 新增法规以 manifest 为唯一事实源。
    manifest_path = Path(__file__).resolve().parents[1] / "data" / "laws_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    imported = {
        law["short_name"]: law["expected_article_count"]
        for law in manifest["laws"]
        if law["import_status"] == "imported"
    }
    for name, count in imported.items():
        assert counts[name] == count, f"{name} 条数与 manifest 不一致"
    assert set(counts) == set(imported)
    assert sum(counts.values()) == sum(imported.values())


def test_bm25_method_returns_ranked_articles():
    results = search_law("劳动争议申请仲裁的时效期间", top_k=3, method="bm25")
    assert results
    assert results[0][0].article_num == 27
    assert results[0][0].law_name == "劳动争议调解仲裁法"
