"""引导式采集：用固定问题把模糊遭遇补成 CaseProfile。

设计原则：问题顺序和必填字段由代码控制；LLM 以后只负责从自由文本里抽取，
不让模型自己决定“还缺什么”。
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any, Callable

from .schemas import CaseProfile


@dataclass(frozen=True)
class Question:
    slot: str
    text: str
    parse: Callable[[str], Any]
    required: bool = True


def _parse_status(text: str) -> str:
    mapping = {
        "在职": "employed",
        "employed": "employed",
        "已离职": "left",
        "离职": "left",
        "left": "left",
        "不确定": "unknown",
        "unknown": "unknown",
    }
    key = text.strip()
    if key not in mapping:
        raise ValueError("请回答：在职 / 已离职 / 不确定")
    return mapping[key]


def _parse_date(text: str) -> date:
    try:
        return date.fromisoformat(text.strip())
    except ValueError as exc:
        raise ValueError("日期格式应为 YYYY-MM-DD，例如 2022-01-01") from exc


def _parse_wage(text: str) -> Decimal:
    try:
        value = Decimal(text.strip().replace(",", ""))
    except Exception as exc:
        raise ValueError("工资应为数字，例如 8000") from exc
    if value <= 0:
        raise ValueError("工资必须大于 0")
    return value


def _parse_bool(text: str) -> bool:
    mapping = {
        "是": True,
        "有": True,
        "签了": True,
        "true": True,
        "yes": True,
        "1": True,
        "否": False,
        "没有": False,
        "没签": False,
        "false": False,
        "no": False,
        "0": False,
    }
    key = text.strip().lower()
    if key not in mapping:
        raise ValueError("请回答：是 / 否")
    return mapping[key]


def _parse_text(text: str) -> str:
    value = text.strip()
    if not value:
        raise ValueError("不能为空")
    return value


QUESTIONS = (
    Question("employment_status", "你还在职吗？（在职 / 已离职 / 不确定）", _parse_status),
    Question("start_date", "你什么时候入职的？（YYYY-MM-DD）", _parse_date),
    Question("end_date", "你什么时候离职的？（YYYY-MM-DD）", _parse_date, required=False),
    Question("monthly_wage", "你最近 12 个月的月平均工资是多少？", _parse_wage),
    Question("contract_signed", "公司和你签了书面劳动合同吗？（是 / 否）", _parse_bool),
    Question("termination_reason", "解除 / 离职的原因是什么？", _parse_text),
)

QUESTION_BY_SLOT = {question.slot: question for question in QUESTIONS}


def required_slots(profile: CaseProfile) -> list[str]:
    """必填槽位；已离职时多一个离职日期。"""
    slots = ["employment_status", "start_date"]
    if profile.employment_status == "left":
        slots.append("end_date")
    slots.extend(["monthly_wage", "contract_signed", "termination_reason"])
    return slots


def compute_missing(profile: CaseProfile) -> list[str]:
    return [slot for slot in required_slots(profile) if getattr(profile, slot) is None]


def new_profile() -> CaseProfile:
    profile = CaseProfile()
    profile.missing_slots = compute_missing(profile)
    return profile


def next_question(profile: CaseProfile) -> Question | None:
    for slot in compute_missing(profile):
        question = QUESTION_BY_SLOT.get(slot)
        if question is not None:
            return question
    return None


def apply_answer(profile: CaseProfile, slot: str, raw: str) -> CaseProfile:
    question = QUESTION_BY_SLOT.get(slot)
    if question is None:
        raise ValueError(f"未知槽位：{slot}")
    value = question.parse(raw)
    updated = profile.model_copy(update={slot: value})
    updated.missing_slots = compute_missing(updated)
    return updated
