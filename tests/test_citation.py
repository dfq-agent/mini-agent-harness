"""引用审计的离线测试：抽取、存在性、引文匹配、judge、门禁。"""

from mini_harness import citation


def _check(text: str) -> citation.CitationCheck:
    (ref,) = citation.extract_citations(text)
    return citation.check_citation(ref)


def test_extract_chinese_and_arabic_numbers():
    (ref,) = citation.extract_citations("《劳动合同法》第八十七条")
    assert ref.law_name == "劳动合同法"
    assert ref.article_no == "第八十七条"
    assert ref.article_num == 87

    (ref,) = citation.extract_citations("《中华人民共和国劳动合同法》第 87 条")
    assert ref.law_name == "劳动合同法"
    assert ref.article_num == 87

    (ref,) = citation.extract_citations("《劳动合同法》第八十七条第二款")
    assert ref.paragraph == 2


def test_real_citation_exists():
    check = _check("《劳动合同法》第八十七条")
    assert check.exists is True
    assert check.article is not None
    assert check.quote_match == "not_provided"


def test_fabricated_article_does_not_exist():
    check = _check("《劳动合同法》第九百九十九条")
    assert check.exists is False
    assert "语料中不存在该条文" in check.issues


def test_fabricated_law_does_not_exist():
    check = _check("《外星人劳动法》第一条")
    assert check.exists is False


def test_quote_exact_match():
    text = (
        "《劳动合同法》第八十七条："
        "“应当依照本法第四十七条规定的经济补偿标准的二倍向劳动者支付赔偿金”"
    )
    check = _check(text)
    assert check.exists is True
    assert check.quote_match == "exact"


def test_quote_normalized_match():
    text = (
        "《劳动合同法》第八十七条："
        "“应当依照本法第四十七条规定的经济补偿标准的两倍向劳动者支付赔偿金”"
    )
    check = _check(text)
    assert check.quote_match == "normalized"


def test_quote_mismatch():
    text = "《劳动合同法》第八十七条：“公司必须赔偿外星人损失”"
    check = _check(text)
    assert check.quote_match == "none"
    assert "引文未在条文原文中找到" in check.issues


def test_paragraph_out_of_range():
    check = _check("《劳动合同法》第八十七条第二款")
    assert check.exists is True
    assert any("该条只有" in issue for issue in check.issues)


def test_audit_blocks_fabricated_citation():
    answer = "依据《劳动合同法》第八十七条应支付 2N；另见《劳动合同法》第九百九十九条。"
    result = citation.audit_text(answer)

    assert result.gate == "block"

    gated = citation.apply_gate(answer, result)
    assert "【未通过引用校验】" in gated
    assert "（未在语料中核实）" in gated


def test_audit_without_judge_is_uncertain():
    result = citation.audit_text("依据《劳动合同法》第八十七条应支付 2N。")

    assert result.gate == "degrade"
    assert result.claims[0].support == "uncertain"


def test_audit_with_supported_judge_passes():
    result = citation.audit_text(
        "依据《劳动合同法》第八十七条应支付 2N。",
        judge=lambda claim, checks: "supported",
    )

    assert result.gate == "pass"
    assert result.claims[0].support == "supported"


def test_audit_with_unsupported_judge_degrades():
    result = citation.audit_text(
        "依据《劳动合同法》第八十七条应支付 2N。",
        judge=lambda claim, checks: "unsupported",
    )

    assert result.gate == "degrade"
    assert result.claims[0].support == "unsupported"


def test_audit_with_bad_judge_output_is_uncertain():
    result = citation.audit_text(
        "依据《劳动合同法》第八十七条应支付 2N。",
        judge=lambda claim, checks: "maybe",
    )

    assert result.claims[0].support == "uncertain"


def test_no_citation_degrades_with_note():
    result = citation.audit_text("今天天气不错。")
    assert result.claims == ()
    assert result.gate == "degrade"

    gated = citation.apply_gate("今天天气不错。", result)
    assert "全文未发现可核验引用" in gated


def test_apply_gate_adds_disclaimer():
    answer = "依据《劳动合同法》第八十七条应支付 2N。"
    result = citation.audit_text(answer)
    gated = citation.apply_gate(answer, result)

    assert "法律信息仅供参考，不构成法律意见。" in gated


def test_parse_verdict():
    assert citation.parse_verdict('{"verdict":"supported","reason":"ok"}') == (
        "supported",
        "ok",
    )
    verdict, reason = citation.parse_verdict("不是 JSON")
    assert verdict == "uncertain"
    assert "不是 JSON" in reason


def test_make_llm_judge_with_fake_chat():
    check = _check("《劳动合同法》第八十七条")
    judge = citation.make_llm_judge(
        chat=lambda messages, system: '{"verdict":"supported","reason":"ok"}'
    )
    assert judge("应支付 2N", (check,)) == "supported"


def test_make_llm_judge_bad_json_is_uncertain():
    check = _check("《劳动合同法》第八十七条")
    judge = citation.make_llm_judge(chat=lambda messages, system: "不知道")
    assert judge("应支付 2N", (check,)) == "uncertain"
