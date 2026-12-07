"""仲裁时效计算器的边界测试。"""

from datetime import date

import pytest
from pydantic import ValidationError

from mini_harness.calculators.limitation import LimitationInput, calculate_limitation


def make_input(**overrides) -> LimitationInput:
    data = {
        "case_type": "general",
        "trigger_date": date(2026, 6, 1),
        "as_of_date": date(2026, 12, 2),
        "employment_ongoing": True,
        "termination_date": None,
    }
    data.update(overrides)
    return LimitationInput(**data)


def test_general_green_over_180_days():
    result = calculate_limitation(make_input())
    assert result.deadline_date == "2027-06-01"
    assert result.days_left == 181
    assert result.risk_level == "green"
    assert result.result == 181.0


def test_general_yellow_at_180_days():
    result = calculate_limitation(make_input(as_of_date=date(2026, 12, 3)))
    assert result.days_left == 180
    assert result.risk_level == "yellow"


def test_general_yellow_at_30_days():
    result = calculate_limitation(make_input(as_of_date=date(2027, 5, 2)))
    assert result.days_left == 30
    assert result.risk_level == "yellow"


def test_general_red_below_30_days():
    result = calculate_limitation(make_input(as_of_date=date(2027, 5, 3)))
    assert result.days_left == 29
    assert result.risk_level == "red"
    assert any("临近时效" in item for item in result.warnings)


def test_general_expired_is_red_and_warns():
    result = calculate_limitation(
        make_input(trigger_date=date(2025, 1, 1), as_of_date=date(2026, 12, 3))
    )
    assert result.days_left is not None and result.days_left < 0
    assert result.risk_level == "red"
    assert any("超过时效" in item for item in result.warnings)


def test_labor_remuneration_ongoing_has_no_deadline():
    result = calculate_limitation(
        make_input(case_type="labor_remuneration", employment_ongoing=True)
    )
    assert result.deadline_date is None
    assert result.days_left is None
    assert result.risk_level == "none"
    assert result.result == 0.0
    assert any("不受 1 年限制" in item for item in result.warnings)


def test_labor_remuneration_after_termination_uses_termination_date():
    result = calculate_limitation(
        make_input(
            case_type="labor_remuneration",
            employment_ongoing=False,
            termination_date=date(2026, 1, 1),
            as_of_date=date(2026, 12, 3),
        )
    )
    assert result.deadline_date == "2027-01-01"
    assert result.days_left == 29
    assert result.risk_level == "red"


def test_labor_remuneration_after_termination_requires_termination_date():
    with pytest.raises(ValueError):
        calculate_limitation(
            make_input(case_type="labor_remuneration", employment_ongoing=False)
        )


def test_work_injury_employee_one_year():
    result = calculate_limitation(
        make_input(
            case_type="work_injury_employee",
            trigger_date=date(2026, 6, 1),
            as_of_date=date(2026, 12, 2),
        )
    )
    assert result.deadline_date == "2027-06-01"
    assert result.days_left == 181
    assert any("个人" in item for item in result.warnings)


def test_work_injury_employer_thirty_days():
    result = calculate_limitation(
        make_input(
            case_type="work_injury_employer",
            trigger_date=date(2026, 6, 1),
            as_of_date=date(2026, 12, 3),
        )
    )
    assert result.deadline_date == "2026-07-01"
    assert result.days_left is not None and result.days_left < 0
    assert result.risk_level == "red"
    assert any("30 日" in item for item in result.warnings)


def test_leap_day_falls_back_to_feb_28():
    result = calculate_limitation(
        make_input(trigger_date=date(2024, 2, 29), as_of_date=date(2024, 3, 1))
    )
    assert result.deadline_date == "2025-02-28"


def test_invalid_case_type_rejected():
    with pytest.raises(ValidationError):
        make_input(case_type="unknown")


def test_formula_contains_deadline_days_and_risk():
    result = calculate_limitation(make_input())
    assert "2027-06-01" in result.formula
    assert "剩余 181 天" in result.formula
    assert "green" in result.formula
