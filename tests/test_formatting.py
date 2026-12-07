"""format_citation 的测试。"""

from mini_harness.formatting import format_citation


def test_format_citation_with_quote():
    result = format_citation("劳动合同法", "第十九条", "试用期不得超过一个月")
    assert "《劳动合同法》" in result
    assert "第十九条" in result
    assert "试用期不得超过一个月" in result


def test_format_citation_without_quote():
    result = format_citation("劳动合同法", "第十九条")
    assert result == "《劳动合同法》第十九条"
