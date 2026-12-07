"""经济补偿/违法解除计算器的边界测试。"""

from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from mini_harness.calculators.severance import SeveranceInput, calculate_severance


def make_input(**overrides) -> SeveranceInput:
    data = {
        "start_date": date(2022, 1, 1),
        "end_date": date(2025, 3, 1),
        "monthly_wage": Decimal("8000"),
        "termination_type": "illegal",
        "notice_given": True,
        "local_avg_wage": None,
    }
    data.update(overrides)
    return SeveranceInput(**data)


def test_illegal_termination_2n():
    result = calculate_severance(make_input())
    assert result.inputs["service_months"] == 38
    assert result.inputs["service_years"] == "3.5"
    assert result.result == 56000.0
    assert "2 × 3.5 × 8000.00" in result.formula
    assert any("第 87 条" in item for item in result.legal_basis)


def test_article_40_with_notice_is_n():
    result = calculate_severance(
        make_input(termination_type="article_40", notice_given=True)
    )
    assert result.result == 28000.0
    assert "N = 3.5" in result.formula


def test_article_40_without_notice_is_n_plus_1():
    result = calculate_severance(
        make_input(termination_type="article_40", notice_given=False)
    )
    assert result.result == 36000.0
    assert "N+1" in result.formula
    assert any("不是 2N+1" in item for item in result.warnings)


def test_article_41_is_n():
    result = calculate_severance(make_input(termination_type="article_41"))
    assert result.result == 28000.0


def test_negotiated_is_n():
    result = calculate_severance(make_input(termination_type="negotiated"))
    assert result.result == 28000.0


def test_forced_resignation_is_n():
    result = calculate_severance(make_input(termination_type="forced"))
    assert result.result == 28000.0


def test_misconduct_is_zero():
    result = calculate_severance(make_input(termination_type="misconduct"))
    assert result.result == 0.0
    assert any("第 39 条" in item for item in result.legal_basis)


def test_voluntary_resignation_is_zero():
    result = calculate_severance(make_input(termination_type="resignation"))
    assert result.result == 0.0


def test_less_than_six_months_is_half_month():
    result = calculate_severance(
        make_input(
            start_date=date(2025, 1, 1),
            end_date=date(2025, 6, 1),
            termination_type="article_41",
        )
    )
    assert result.inputs["service_months"] == 5
    assert result.inputs["service_years"] == "0.5"
    assert result.result == 4000.0


def test_exactly_six_months_is_one_month():
    result = calculate_severance(
        make_input(
            start_date=date(2025, 1, 1),
            end_date=date(2025, 7, 1),
            termination_type="article_41",
        )
    )
    assert result.inputs["service_months"] == 6
    assert result.inputs["service_years"] == "1"
    assert result.result == 8000.0


def test_one_year_five_months_is_one_and_half():
    result = calculate_severance(
        make_input(
            start_date=date(2024, 1, 1),
            end_date=date(2025, 6, 1),
            termination_type="article_41",
        )
    )
    assert result.inputs["service_months"] == 17
    assert result.inputs["service_years"] == "1.5"
    assert result.result == 12000.0


def test_one_year_six_months_is_two():
    result = calculate_severance(
        make_input(
            start_date=date(2024, 1, 1),
            end_date=date(2025, 7, 1),
            termination_type="article_41",
        )
    )
    assert result.inputs["service_months"] == 18
    assert result.inputs["service_years"] == "2"
    assert result.result == 16000.0


def test_one_day_is_half_month():
    result = calculate_severance(
        make_input(
            start_date=date(2025, 1, 1),
            end_date=date(2025, 1, 2),
            termination_type="article_41",
        )
    )
    assert result.inputs["service_months"] == 0
    assert result.inputs["service_years"] == "0.5"
    assert result.result == 4000.0


def test_same_day_is_zero():
    result = calculate_severance(
        make_input(
            start_date=date(2025, 1, 1),
            end_date=date(2025, 1, 1),
            termination_type="article_41",
        )
    )
    assert result.result == 0.0


def test_three_times_cap_and_twelve_year_cap():
    result = calculate_severance(
        make_input(
            start_date=date(2010, 1, 1),
            end_date=date(2025, 1, 1),
            monthly_wage=Decimal("30000"),
            local_avg_wage=Decimal("8000"),
            termination_type="article_41",
        )
    )
    # base = 8000 * 3 = 24000，年限封顶 12 年 -> 288000
    assert result.result == 288000.0
    assert any("3 倍封顶" in item for item in result.warnings)


def test_invalid_date_order_raises():
    with pytest.raises(ValueError):
        calculate_severance(
            make_input(
                start_date=date(2025, 2, 1),
                end_date=date(2025, 1, 1),
            )
        )


def test_monthly_wage_must_be_positive():
    with pytest.raises(ValidationError):
        make_input(monthly_wage=Decimal("0"))


def test_jiangsu_jurisdiction_applies_exact_3x_cap():
    result = calculate_severance(
        make_input(
            start_date=date(2010, 1, 1),
            end_date=date(2025, 1, 1),
            monthly_wage=Decimal("30000"),
            termination_type="article_41",
            jurisdiction="江苏",
        )
    )
    # 江苏 2026 社平 100508/年；3 倍月均封顶 = 100508/4 = 25127；年限封顶 12 年。
    assert result.result == 301524.0
    assert result.inputs["local_avg_wage_source"] == "jurisdiction:江苏"
    assert any("100508" in item for item in result.assumptions)
    assert any("3 倍封顶" in item for item in result.warnings)


def test_jiangsu_jurisdiction_illegal_is_2n_capped():
    result = calculate_severance(
        make_input(
            start_date=date(2010, 1, 1),
            end_date=date(2025, 1, 1),
            monthly_wage=Decimal("30000"),
            termination_type="illegal",
            jurisdiction="江苏",
        )
    )
    assert result.result == 603048.0


def test_explicit_local_avg_wage_wins_over_jurisdiction():
    result = calculate_severance(
        make_input(
            start_date=date(2010, 1, 1),
            end_date=date(2025, 1, 1),
            monthly_wage=Decimal("30000"),
            local_avg_wage=Decimal("10000"),
            termination_type="article_41",
            jurisdiction="江苏",
        )
    )
    assert result.result == 450000.0
    assert result.inputs["local_avg_wage_source"] == "input"
    assert any("未查询地方参数库" in item for item in result.assumptions)


def test_unknown_jurisdiction_warns_and_does_not_cap():
    result = calculate_severance(
        make_input(
            start_date=date(2010, 1, 1),
            end_date=date(2025, 1, 1),
            monthly_wage=Decimal("30000"),
            termination_type="article_41",
            jurisdiction="火星",
        )
    )
    assert result.result == 450000.0
    assert any("未取得火星" in item for item in result.warnings)
