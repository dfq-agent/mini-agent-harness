"""检索地域过滤的测试：scope 推断、分数掩码、带元信息的检索结果。"""

from pathlib import Path

from mini_harness import retrieval
from mini_harness.retrieval import Article


def _article(scope: str, number: int = 1) -> Article:
    if scope == "全国":
        path = Path("corpus/national/测试法.md")
    else:
        path = Path(f"corpus/local/{scope}/测试法.md")
    return Article(
        law_name=f"测试法{scope}",
        article_no=f"第{number}条",
        article_num=number,
        text=f"正文{number}",
        source_path=path,
        scope=scope,
    )


def test_infer_scope_from_path_and_declared():
    assert retrieval.infer_scope(Path("corpus/national/劳动合同法.md")) == "全国"
    assert retrieval.infer_scope(Path("corpus/local/江苏/工资支付条例.md")) == "江苏"
    assert retrieval.infer_scope(Path("corpus/local/江苏/x.md"), "四川") == "四川"


def test_parse_law_file_reads_scope(tmp_path):
    path = tmp_path / "corpus" / "local" / "江苏" / "测试法.md"
    path.parent.mkdir(parents=True)
    path.write_text(
        "---\nlaw_id: test_local\nshort_name: 测试法\nscope: 江苏\n---\n"
        "# 测试法\n\n## 第一条\n正文\n",
        encoding="utf-8",
    )

    articles = retrieval.parse_law_file(path)
    assert len(articles) == 1
    assert articles[0].scope == "江苏"


def test_mask_scores_keeps_length_and_only_allows_scopes():
    articles = [_article("全国"), _article("江苏"), _article("四川")]
    masked = retrieval._mask_scores([1.0, 2.0, 3.0], articles, frozenset({"全国", "江苏"}))

    assert masked == [1.0, 2.0, 0.0]
    assert len(masked) == len(articles)


def test_search_with_jurisdiction_returns_national_results():
    results = retrieval.search_law("试用期 多久", top_k=5, jurisdiction="江苏")
    assert results
    assert any(article.article_no == "第十九条" for article, _score in results)


def test_search_with_meta_reports_fallback_note():
    outcome = retrieval.search_law_with_meta("试用期 多久", jurisdiction="苏州")

    assert outcome.resolved == "江苏"
    assert outcome.scopes == ("全国",)
    assert "地方性法规库暂未收录江苏规定" in outcome.note
    assert outcome.results


def test_search_with_unknown_jurisdiction_falls_back_to_national():
    outcome = retrieval.search_law_with_meta("试用期 多久", jurisdiction="火星")

    assert outcome.resolved is None
    assert outcome.scopes == ("全国",)
    assert "未能识别所在地区" in outcome.note
    assert outcome.results
