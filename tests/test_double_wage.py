"""双倍工资计算器的边界测试。"""

from decimal import Decimal

import pytest
from pydantic import ValidationError

from mini_harness.calculators.double_wage import (
    DoubleWageInput,
    calculate_double_wage,
)


def make_input(**overrides) -> DoubleWageInput:
    data = {
        "monthly_wage": Decimal("8000"),
        "unsigned_months": 3,
        "normal_wage_paid": True,
    }
    data.update(overrides)
    return DoubleWageInput(**data)


def test_three_months_extra_difference():
    result = calculate_double_wage(make_input())
    assert result.result == 24000.0
    assert "额外一倍" in result.formula
    assert any("第 82 条" in item for item in result.legal_basis)


def test_zero_months_is_zero_and_warns():
    result = calculate_double_wage(make_input(unsigned_months=0))
    assert result.result == 0.0
    assert any("未超过 1 个月" in item for item in result.warnings)


def test_one_month():
    result = calculate_double_wage(make_input(unsigned_months=1))
    assert result.result == 8000.0


def test_eleven_months_is_max_and_deemed_open_ended():
    result = calculate_double_wage(make_input(unsigned_months=11))
    assert result.result == 88000.0
    assert any("无固定期限" in item for item in result.warnings)


def test_more_than_eleven_is_capped():
    result = calculate_double_wage(make_input(unsigned_months=14))
    assert result.inputs["capped_months"] == 11
    assert result.result == 88000.0
    assert any("按 11 个月封顶" in item for item in result.warnings)
    assert any("无固定期限" in item for item in result.warnings)


def test_normal_wage_not_paid_uses_two_times():
    result = calculate_double_wage(
        make_input(unsigned_months=3, normal_wage_paid=False)
    )
    assert result.result == 48000.0
    assert "× 2" in result.formula
    assert any("正常工资未发" in item for item in result.warnings)


def test_decimal_wage_precision():
    result = calculate_double_wage(
        make_input(monthly_wage=Decimal("8000.50"), unsigned_months=3)
    )
    assert result.result == pytest.approx(24001.50, abs=0.01)


def test_zero_wage_rejected():
    with pytest.raises(ValidationError):
        make_input(monthly_wage=Decimal("0"))


def test_negative_months_rejected():
    with pytest.raises(ValidationError):
        make_input(unsigned_months=-1)


def test_formula_contains_months_and_total():
    result = calculate_double_wage(make_input(unsigned_months=3))
    assert "3 个月" in result.formula
    assert "24000.00" in result.formula


def test_inputs_record_capped_months():
    result = calculate_double_wage(make_input(unsigned_months=14))
    assert result.inputs["unsigned_months"] == 14
    assert result.inputs["capped_months"] == 11


def test_five_months_is_40000():
    result = calculate_double_wage(make_input(unsigned_months=5))
    assert result.result == 40000.0
