"""加班费计算器的边界测试。"""

from decimal import Decimal

import pytest
from pydantic import ValidationError

from mini_harness.calculators.overtime import OvertimeInput, calculate_overtime


def make_input(**overrides) -> OvertimeInput:
    data = {
        "monthly_wage": Decimal("8000"),
        "weekday_hours": Decimal("0"),
        "rest_day_hours": Decimal("0"),
        "holiday_hours": Decimal("0"),
        "work_system": "standard",
        "rest_day_comp_time": False,
        "local_min_wage": None,
    }
    data.update(overrides)
    return OvertimeInput(**data)


def test_standard_mixed_overtime():
    result = calculate_overtime(
        make_input(
            weekday_hours=Decimal("10"),
            rest_day_hours=Decimal("8"),
            holiday_hours=Decimal("8"),
        )
    )
    assert result.result == pytest.approx(2528.74, abs=0.01)
    assert "小时基数" in result.formula
    assert "合计" in result.formula
    assert any("第 44 条" in item for item in result.legal_basis)


def test_rest_day_comp_time_is_zero_for_rest_part():
    result = calculate_overtime(
        make_input(
            weekday_hours=Decimal("10"),
            rest_day_hours=Decimal("8"),
            holiday_hours=Decimal("8"),
            rest_day_comp_time=True,
        )
    )
    assert result.result == pytest.approx(1793.11, abs=0.01)
    assert "已补休" in result.formula
    assert any("补休" in item for item in result.warnings)


def test_irregular_work_system_only_holiday():
    result = calculate_overtime(
        make_input(
            weekday_hours=Decimal("10"),
            rest_day_hours=Decimal("8"),
            holiday_hours=Decimal("8"),
            work_system="irregular",
        )
    )
    assert result.result == pytest.approx(1103.45, abs=0.01)
    assert any("不定时工时" in item for item in result.warnings)


def test_comprehensive_work_system_warns():
    result = calculate_overtime(
        make_input(
            weekday_hours=Decimal("10"),
            work_system="comprehensive",
        )
    )
    assert result.result == pytest.approx(689.66, abs=0.01)
    assert any("综合工时" in item for item in result.warnings)


def test_no_overtime_is_zero():
    result = calculate_overtime(make_input())
    assert result.result == 0.0


def test_weekday_only():
    result = calculate_overtime(make_input(weekday_hours=Decimal("10")))
    assert result.result == pytest.approx(689.66, abs=0.01)


def test_holiday_only():
    result = calculate_overtime(make_input(holiday_hours=Decimal("8")))
    assert result.result == pytest.approx(1103.45, abs=0.01)


def test_local_min_wage_raises_base():
    result = calculate_overtime(
        make_input(
            monthly_wage=Decimal("2500"),
            local_min_wage=Decimal("3000"),
            weekday_hours=Decimal("10"),
        )
    )
    assert result.inputs["base_wage"] == "3000"
    assert result.result == pytest.approx(258.62, abs=0.01)
    assert any("最低工资" in item for item in result.warnings)


def test_36_hour_warning():
    result = calculate_overtime(make_input(weekday_hours=Decimal("40")))
    assert any("36 小时" in item for item in result.warnings)


def test_negative_hours_rejected():
    with pytest.raises(ValidationError):
        make_input(weekday_hours=Decimal("-1"))


def test_zero_wage_rejected():
    with pytest.raises(ValidationError):
        make_input(monthly_wage=Decimal("0"))


def test_invalid_work_system_rejected():
    with pytest.raises(ValidationError):
        make_input(work_system="unknown")


def test_formula_contains_breakdown_and_total():
    result = calculate_overtime(
        make_input(
            weekday_hours=Decimal("10"),
            rest_day_hours=Decimal("8"),
            holiday_hours=Decimal("8"),
        )
    )
    assert "工作日 10h × 1.5" in result.formula
    assert "休息日 8h × 2.0" in result.formula
    assert "法定节假日 8h × 3.0" in result.formula
    assert "2528.74" in result.formula


def test_inputs_record_work_system_and_hours():
    result = calculate_overtime(make_input(work_system="comprehensive"))
    assert result.inputs["work_system"] == "comprehensive"
    assert result.inputs["monthly_wage"] == "8000"


def test_jiangsu_jurisdiction_raises_base_to_min_wage():
    result = calculate_overtime(
        make_input(
            monthly_wage=Decimal("2000"),
            weekday_hours=Decimal("10"),
            jurisdiction="江苏",
        )
    )
    assert result.inputs["base_wage"] == "2660"
    assert result.result == pytest.approx(229.31, abs=0.01)
    assert result.inputs["local_min_wage_source"] == "jurisdiction:江苏"
    assert any("第1档" in item for item in result.warnings)


def test_min_wage_tier_two():
    result = calculate_overtime(
        make_input(
            monthly_wage=Decimal("1000"),
            weekday_hours=Decimal("10"),
            jurisdiction="江苏",
            min_wage_tier=2,
        )
    )
    assert result.inputs["base_wage"] == "2430"


def test_explicit_local_min_wage_wins_over_jurisdiction():
    result = calculate_overtime(
        make_input(
            monthly_wage=Decimal("1000"),
            weekday_hours=Decimal("10"),
            local_min_wage=Decimal("3000"),
            jurisdiction="江苏",
        )
    )
    assert result.inputs["base_wage"] == "3000"
    assert result.inputs["local_min_wage_source"] == "input"
    assert any("未查询地方参数库" in item for item in result.assumptions)


def test_unknown_jurisdiction_warns():
    result = calculate_overtime(
        make_input(
            monthly_wage=Decimal("2000"),
            weekday_hours=Decimal("10"),
            jurisdiction="火星",
        )
    )
    assert result.inputs["base_wage"] == "2000"
    assert any("未取得火星" in item for item in result.warnings)
