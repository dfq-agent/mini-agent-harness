from __future__ import annotations

from scripts.local_params_lib import (
    NATIONAL,
    PROVINCES,
    Row,
    normalize_number,
    sorted_rows,
    validate_rows,
)


def row(
    province: str = "北京",
    param: str = "minimum_wage_monthly_tier1",
    value: str = "2540",
    unit: str = "CNY/month",
    effective_from: str = "2025-09-01",
    source_url: str = "https://rsj.beijing.gov.cn/test.html",
    verified_at: str = "2026-12-06",
    note: str = "",
) -> Row:
    return Row(province, param, value, unit, effective_from, source_url, verified_at, note)


def test_provinces_are_31_unique():
    assert len(PROVINCES) == 31
    assert len(set(PROVINCES)) == 31


def test_clean_row_passes():
    assert validate_rows([row()]) == []


def test_duplicate_rejected():
    problems = validate_rows([row(), row()])
    assert any("重复" in problem for problem in problems)


def test_unknown_requires_note():
    problems = validate_rows([row(value="unknown", source_url="unknown", note="")])
    assert any("必须写 note" in problem for problem in problems)


def test_non_official_url_rejected():
    problems = validate_rows([row(source_url="https://www.163.com/news")])
    assert any("非官方" in problem for problem in problems)


def test_sanity_range_rejected():
    problems = validate_rows([row(value="99999")])
    assert any("sanity" in problem for problem in problems)


def test_tier_inversion_rejected():
    rows = [
        row(param="minimum_wage_monthly_tier1", value="2000"),
        row(param="minimum_wage_monthly_tier2", value="2200"),
    ]
    problems = validate_rows(rows)
    assert any("倒挂" in problem for problem in problems)


def test_maternity_total_mismatch_rejected():
    rows = [
        row(param="maternity_leave_reward_days", value="60", unit="day"),
        row(param="maternity_leave_total_days", value="178", unit="day"),
    ]
    problems = validate_rows(rows)
    assert any("产假合计" in problem for problem in problems)


def test_national_only_param_rejected_for_province():
    problems = validate_rows(
        [row(param="severance_base_rule", value="前12个月平均工资", unit="text")]
    )
    assert any("应使用全国行" in problem for problem in problems)


def test_national_row_allowed_for_rule_params():
    problems = validate_rows(
        [
            row(
                province=NATIONAL,
                param="severance_base_rule",
                value="前12个月平均工资",
                unit="text",
                source_url="https://www.gov.cn/test.html",
            )
        ]
    )
    assert problems == []


def test_normalize_number_full_width():
    assert normalize_number("２，５４０") == "2540"
    assert normalize_number("unknown") == "unknown"


def test_sorted_rows_province_then_param():
    rows = [
        row(province="天津"),
        row(province="北京", param="minimum_wage_monthly_tier2", value="2100"),
        row(province="北京"),
    ]
    ordered = sorted_rows(rows)
    assert ordered[0].province == "北京"
    assert ordered[0].param == "minimum_wage_monthly_tier1"
    assert ordered[1].param == "minimum_wage_monthly_tier2"
    assert ordered[-1].province == "天津"
