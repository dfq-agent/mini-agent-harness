"""法条工具（search_law / read_article）的测试。"""

import json

from mini_harness.tools import read_article, search_law


def test_search_law_returns_probation_article():
    data = json.loads(search_law.run("试用期 多久", top_k=5))
    assert isinstance(data, dict)
    assert any(item["article_no"] == "第十九条" for item in data["results"])
    assert "text" in data["results"][0]


def test_search_law_empty_query_returns_empty_results():
    data = json.loads(search_law.run("   "))
    assert data["results"] == []
    assert data["jurisdiction"] is None


def test_search_law_with_jurisdiction_returns_note():
    data = json.loads(search_law.run("试用期", jurisdiction="苏州"))
    assert data["jurisdiction"] == "江苏"
    assert data["scopes"] == ["全国"]
    assert "地方性法规库暂未收录江苏规定" in data["note"]
    assert data["results"]


def test_search_law_invalid_top_k_returns_error():
    assert search_law.run("试用期", top_k=0).startswith("Error:")


def test_read_article_returns_exact_text():
    data = json.loads(read_article.run("劳动合同法", "第十九条"))
    assert data["article_num"] == 19
    assert "试用期" in data["text"]


def test_read_article_missing_returns_error():
    output = read_article.run("劳动合同法", "第九十九条")
    assert output.startswith("Error:")


def test_read_article_path_traversal_returns_error():
    output = read_article.run("../../.env", "第一条")
    assert output.startswith("Error:")


def test_search_law_finds_illegal_termination_article():
    # 用条文原词查询，验证「检索 → 工具输出」链路；
    # 口语化查询（如「违法解除 赔偿」）在 1445 条语料上会漏召回，
    # 这是关键词基线的已知短板，记录在 eval/queries.jsonl 里按 hit@5 统计。
    data = json.loads(search_law.run("赔偿金 二倍 经济补偿标准", top_k=5))
    assert any(item["article_no"] == "第八十七条" for item in data["results"])