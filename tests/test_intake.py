"""引导式采集的测试。"""

from decimal import Decimal

import pytest

from mini_harness.intake import (
    apply_answer,
    compute_missing,
    new_profile,
    next_question,
)


def fill_common(profile):
    answers = [
        ("employment_status", "在职"),
        ("start_date", "2022-01-01"),
        ("monthly_wage", "8000"),
        ("contract_signed", "是"),
        ("termination_reason", "公司拖欠工资"),
    ]
    for slot, raw in answers:
        profile = apply_answer(profile, slot, raw)
    return profile


def test_new_profile_missing_common_slots():
    profile = new_profile()
    assert "employment_status" in profile.missing_slots
    assert "start_date" in profile.missing_slots
    assert "monthly_wage" in profile.missing_slots


def test_next_question_starts_with_employment_status():
    profile = new_profile()
    question = next_question(profile)
    assert question is not None
    assert question.slot == "employment_status"


def test_fill_common_profile_has_no_missing():
    profile = fill_common(new_profile())
    assert profile.employment_status == "employed"
    assert profile.monthly_wage == Decimal("8000")
    assert compute_missing(profile) == []
    assert next_question(profile) is None


def test_left_status_requires_end_date():
    profile = apply_answer(new_profile(), "employment_status", "已离职")
    assert "end_date" in profile.missing_slots
    profile = apply_answer(profile, "start_date", "2022-01-01")
    question = next_question(profile)
    assert question is not None
    assert question.slot == "end_date"


def test_invalid_wage_raises():
    with pytest.raises(ValueError):
        apply_answer(new_profile(), "monthly_wage", "abc")


def test_invalid_status_raises():
    with pytest.raises(ValueError):
        apply_answer(new_profile(), "employment_status", "随便")


def test_profile_serializes_to_json():
    profile = fill_common(new_profile())
    text = profile.model_dump_json()
    assert '"employment_status":"employed"' in text
    assert '"monthly_wage":"8000"' in text
