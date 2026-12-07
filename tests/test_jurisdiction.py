"""地域参数模块的测试：解析、查表、unknown/缺失降级。"""

from decimal import Decimal

import pytest

from mini_harness import jurisdiction
from scripts.local_params_lib import PROVINCES as SCRIPT_PROVINCES


def test_provinces_match_script_lib_and_csv():
    assert jurisdiction.PROVINCES == tuple(SCRIPT_PROVINCES)

    csv_provinces = {
        province
        for province, _param in jurisdiction._rows()
        if province != jurisdiction.NATIONAL
    }
    assert csv_provinces == set(jurisdiction.PROVINCES)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("苏州", "江苏"),
        ("江苏省", "江苏"),
        ("我在江苏苏州", "江苏"),
        ("上海", "上海"),
        ("上海市", "上海"),
        ("吉林", "吉林"),
        ("吉林市", "吉林"),
        ("全国", "全国"),
        ("中国", "全国"),
        ("不知道", None),
        ("", None),
        (None, None),
        ("河南河北", None),
        ("苏州杭州", None),
        ("火星", None),
    ],
)
def test_resolve(text, expected):
    assert jurisdiction.resolve(text) == expected


def test_get_param_reads_numeric_values():
    annual = jurisdiction.average_social_wage_annual("江苏")
    assert annual is not None
    assert annual.number == Decimal("100508")

    tier2 = jurisdiction.minimum_wage("江苏", 2)
    assert tier2 is not None
    assert tier2.number == Decimal("2430")


def test_severance_cap_is_exact_for_jiangsu():
    got = jurisdiction.severance_cap("江苏")
    assert got is not None
    cap, param = got
    assert cap == Decimal("25127")
    assert param.param == "average_social_wage_annual"


def test_unknown_value_is_returned_with_note():
    param = jurisdiction.get_param("黑龙江", "high_temperature_allowance_outdoor_monthly")
    assert param is not None
    assert param.is_unknown
    assert param.number is None
    assert param.note


def test_missing_param_does_not_fall_back_to_another_province():
    assert jurisdiction.get_param("江苏", "severance_base_rule") is None
    assert jurisdiction.get_param("全国", "severance_base_rule") is not None


def test_coverage_and_fallback_note_for_jiangsu():
    cov = jurisdiction.coverage("江苏")
    assert cov is not None
    assert cov.params_total > 0
    assert cov.has_local_docs is False

    note = jurisdiction.fallback_note("江苏")
    assert "地方性法规库暂未收录江苏规定" in note


def test_fallback_note_for_unknown_region():
    assert "未能识别所在地区" in jurisdiction.fallback_note(None)
    assert "未能识别所在地区" in jurisdiction.fallback_note("火星")


def test_coverage_sees_local_corpus(tmp_path):
    province_dir = tmp_path / "江苏"
    province_dir.mkdir()
    (province_dir / "江苏省工资支付条例.md").write_text("## 第一条\n正文", encoding="utf-8")

    cov = jurisdiction.coverage("江苏", corpus_root=tmp_path)
    assert cov is not None
    assert cov.has_local_docs is True
    assert cov.local_docs == ("江苏/江苏省工资支付条例.md",)


def test_missing_csv_degrades_instead_of_crashing(monkeypatch, tmp_path):
    monkeypatch.setattr(jurisdiction, "PARAMS_PATH", tmp_path / "missing.csv")
    jurisdiction.clear_cache()
    try:
        assert jurisdiction.get_param("江苏", "minimum_wage_monthly_tier1") is None
        assert "参数库暂未收录" in jurisdiction.fallback_note("江苏")
    finally:
        jurisdiction.clear_cache()
