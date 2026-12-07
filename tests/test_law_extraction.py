from __future__ import annotations

import pytest

from mini_harness.retrieval import normalize_law_name
from scripts.lawlib import (
    ArticleDraft,
    ExtractionError,
    article_digest,
    extract_articles,
    five_samples,
    html_to_lines,
    int_to_chinese,
    verify_containment,
)


def extract(markup: str, expected: int | None = None):
    return extract_articles(html_to_lines(markup), expected=expected)


def test_extract_simple_articles():
    markup = """
    <div class="article-content">
      <p>第一条 为了规范用工，制定本规定。</p>
      <p>第二条 本规定适用于企业。</p>
      <p>第三条 本规定自公布之日起施行。</p>
    </div>
    """
    result = extract(markup, expected=3)
    assert [a.number for a in result.articles] == [1, 2, 3]
    assert result.articles[0].body.startswith("为了规范用工")
    assert result.articles[2].heading == "第三条"


def test_nav_and_footer_fake_articles_ignored():
    markup = """
    <nav><p>第二十条 上一篇</p></nav>
    <div class="article-content">
      <p>第一条 正文一。</p>
      <p>第二条 正文二。</p>
    </div>
    <footer><p>第二十条 下一条</p></footer>
    """
    result = extract(markup, expected=2)
    assert [a.number for a in result.articles] == [1, 2]


def test_related_links_container_skipped():
    markup = """
    <div class="article-content">
      <p>第一条 正文一。</p>
    </div>
    <div class="related-links"><p>第二十条 相关法规</p></div>
    """
    result = extract(markup, expected=1)
    assert [a.number for a in result.articles] == [1]


def test_toc_block_is_dropped():
    markup = """
    <div class="article-content">
      <p>目录</p>
      <p>第一条</p>
      <p>第二条</p>
      <p>第一条 为了规范用工，制定本规定。</p>
      <p>第二条 本规定适用于企业。</p>
    </div>
    """
    result = extract(markup, expected=2)
    assert result.articles[0].body == "为了规范用工，制定本规定。"
    assert result.articles[1].body == "本规定适用于企业。"


def test_conflicting_duplicate_raises():
    markup = """
    <div class="article-content">
      <p>第一条 这是第一个版本的正文，内容非常完整，长度也足够长。</p>
      <p>第一条 这是另一个完全不同的正文，内容同样完整，长度也足够长。</p>
    </div>
    """
    with pytest.raises(ExtractionError, match="多个不同正文"):
        extract(markup, expected=1)


def test_arabic_heading_is_converted_to_chinese():
    markup = """
    <div class="article-content">
      <p>第1条 正文一。</p>
      <p>第2条 正文二。</p>
    </div>
    """
    result = extract(markup, expected=2)
    assert [a.heading for a in result.articles] == ["第一条", "第二条"]


def test_missing_number_raises():
    markup = """
    <div class="article-content">
      <p>第一条 正文一。</p>
      <p>第三条 正文三。</p>
    </div>
    """
    with pytest.raises(ExtractionError, match="不连续"):
        extract(markup, expected=3)


def test_footer_word_inside_body_is_kept():
    markup = """
    <div class="article-content">
      <p>第一条 未经许可从事职业中介的，由主管部门依法予以关闭并没收违法所得。</p>
      <p>第二条 本法自公布之日起施行。</p>
    </div>
    """
    result = extract(markup, expected=2)
    assert "依法予以关闭" in result.articles[0].body


def test_extra_short_heading_is_ignored():
    markup = """
    <div class="article-content">
      <p>第一条 正文一。</p>
      <p>第二条 正文二。</p>
      <p>第二十条 附则</p>
    </div>
    """
    result = extract(markup, expected=2)
    assert [a.number for a in result.articles] == [1, 2]
    assert any("多余" in warning or "短条号" in warning for warning in result.warnings)


def test_infer_expected_from_longest_run():
    markup = """
    <div class="article-content">
      <p>第一条 正文一。</p>
      <p>第二条 正文二。</p>
      <p>第五条 相关链接</p>
    </div>
    """
    result = extract(markup)
    assert result.expected == 2
    assert [a.number for a in result.articles] == [1, 2]


def test_supplementary_article_is_rejected():
    markup = """
    <div class="article-content">
      <p>第一条 正文一。</p>
      <p>第一条之一 附加条。</p>
    </div>
    """
    with pytest.raises(ExtractionError, match="附加条"):
        extract(markup, expected=1)


def test_containment_passes_and_fails():
    articles = [ArticleDraft(number=1, body="为了规范用工，制定本规定。", heading="第一条")]
    assert verify_containment(articles, "第一条 为了规范用工，制定本规定。") == []
    problems = verify_containment(articles, "第一条 为了规范用工。")
    assert len(problems) == 1
    assert "第1条有一行未在官方文本中逐字找到" in problems[0]


def test_chinese_number_round_trip():
    for number in (1, 10, 11, 20, 101, 102, 110, 1001):
        assert int_to_chinese(number)
    assert int_to_chinese(10) == "十"
    assert int_to_chinese(102) == "一百零二"
    assert int_to_chinese(110) == "一百一十"


def test_five_samples_and_digest():
    articles = [ArticleDraft(number=i, body=f"正文{i}", heading=f"第{i}条") for i in range(1, 11)]
    samples = five_samples(articles)
    assert len(samples) == 5
    assert samples[0]["number"] == 1
    assert samples[-1]["number"] == 10
    assert samples[1]["sha256"] == article_digest(articles[2])


def test_normalize_law_name_keeps_interpretation_numbers():
    one = normalize_law_name("最高人民法院关于审理劳动争议案件适用法律问题的解释（一）")
    two = normalize_law_name("最高人民法院关于审理劳动争议案件适用法律问题的解释（二）")
    assert one != two
    assert one.endswith("（一）")
    assert normalize_law_name("中华人民共和国劳动合同法（节选）") == "劳动合同法"
