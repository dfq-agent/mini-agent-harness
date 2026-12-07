"""计算器工具分发的测试。"""

import json

from mini_harness.tools.run_calculator import run


def test_severance_dispatch():
    output = run(
        "severance",
        {
            "start_date": "2022-01-01",
            "end_date": "2025-03-01",
            "monthly_wage": "8000",
            "termination_type": "illegal",
        },
    )
    data = json.loads(output)
    assert data["name"] == "severance"
    assert data["result"] == 56000.0


def test_overtime_dispatch():
    output = run(
        "overtime",
        {"monthly_wage": "8000", "weekday_hours": "10"},
    )
    data = json.loads(output)
    assert data["name"] == "overtime"
    assert data["result"] == 689.66


def test_double_wage_dispatch():
    output = run(
        "double_wage",
        {"monthly_wage": "8000", "unsigned_months": 3},
    )
    data = json.loads(output)
    assert data["name"] == "double_wage"
    assert data["result"] == 24000.0


def test_limitation_dispatch():
    output = run(
        "limitation",
        {
            "case_type": "general",
            "trigger_date": "2026-06-01",
            "as_of_date": "2026-12-02",
        },
    )
    data = json.loads(output)
    assert data["deadline_date"] == "2027-06-01"
    assert data["days_left"] == 181
    assert data["risk_level"] == "green"


def test_unknown_calculator_returns_error():
    output = run("nope", {})
    assert output.startswith("Error:")
    assert "未知计算器" in output


def test_invalid_inputs_return_error():
    output = run("severance", {"monthly_wage": "0"})
    assert output.startswith("Error:")


def test_result_is_valid_json():
    output = run("double_wage", {"monthly_wage": "8000", "unsigned_months": 1})
    data = json.loads(output)
    assert data["formula"]
    assert data["assumptions"]


def test_severance_with_jurisdiction_passes_through():
    output = run(
        "severance",
        {
            "start_date": "2010-01-01",
            "end_date": "2025-01-01",
            "monthly_wage": "30000",
            "termination_type": "article_41",
            "jurisdiction": "江苏",
        },
    )
    data = json.loads(output)
    assert data["inputs"]["jurisdiction"] == "江苏"
    assert data["result"] == 301524.0
