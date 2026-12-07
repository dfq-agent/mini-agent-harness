"""仲裁时效计算器：算截止日、剩余天数、风险等级。

法律依据：
- 《劳动争议调解仲裁法》第 27 条：一般 1 年；劳动报酬在职期间不受 1 年限制，
  劳动关系终止的，自终止之日起 1 年内提出。
- 《工伤保险条例》第 17 条：单位 30 日内申请工伤认定；个人 1 年内申请。

注意：本模块只做日历试算，不构成法律意见。起算日、时效中断/中止、地方口径
以当地裁判/官方解释为准。
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Literal

from pydantic import BaseModel, Field

from ..schemas import LimitationResult

CaseType = Literal[
    "general",
    "labor_remuneration",
    "work_injury_employee",
    "work_injury_employer",
]

RiskLevel = Literal["green", "yellow", "red", "none"]


class LimitationInput(BaseModel):
    case_type: CaseType
    trigger_date: date
    as_of_date: date | None = None
    employment_ongoing: bool = True
    termination_date: date | None = None


def _add_years(value: date, years: int) -> date:
    """加年份；2 月 29 日遇到平年时落到 2 月 28 日。"""
    try:
        return value.replace(year=value.year + years)
    except ValueError:
        return value.replace(year=value.year + years, day=28)


def _risk_level(days_left: int | None) -> RiskLevel:
    """>180 绿；30–180 黄；<30 红；没有截止日 none。"""
    if days_left is None:
        return "none"
    if days_left > 180:
        return "green"
    if days_left >= 30:
        return "yellow"
    return "red"


def calculate_limitation(data: LimitationInput) -> LimitationResult:
    """按输入计算时效截止日、剩余天数和风险等级。"""
    as_of = data.as_of_date or date.today()
    deadline: date | None = None
    legal_basis: list[str] = []
    warnings: list[str] = []

    if data.case_type == "general":
        deadline = _add_years(data.trigger_date, 1)
        legal_basis.append("《劳动争议调解仲裁法》第 27 条")
        formula = f"一般时效：{data.trigger_date} + 1 年 = {deadline}"
    elif data.case_type == "labor_remuneration":
        legal_basis.append("《劳动争议调解仲裁法》第 27 条")
        if data.employment_ongoing:
            warnings.append(
                "劳动关系存续期间追索劳动报酬不受 1 年限制；离职后应在 1 年内提出。"
            )
            formula = "在职欠薪：不受 1 年限制（离职后 1 年内提出）"
        else:
            if data.termination_date is None:
                raise ValueError("已离职的劳动报酬案件必须提供 termination_date")
            deadline = _add_years(data.termination_date, 1)
            formula = (
                f"劳动报酬（已离职）：{data.termination_date} + 1 年 = {deadline}"
            )
    elif data.case_type == "work_injury_employee":
        deadline = _add_years(data.trigger_date, 1)
        legal_basis.append("《工伤保险条例》第 17 条")
        warnings.append("劳动者个人可在事故伤害发生之日起 1 年内申请工伤认定。")
        formula = f"工伤认定（个人）：{data.trigger_date} + 1 年 = {deadline}"
    else:  # work_injury_employer
        deadline = data.trigger_date + timedelta(days=30)
        legal_basis.append("《工伤保险条例》第 17 条")
        warnings.append("用人单位应在 30 日内申请工伤认定；个人仍可在 1 年内申请。")
        formula = f"工伤认定（单位）：{data.trigger_date} + 30 日 = {deadline}"

    days_left = (deadline - as_of).days if deadline is not None else None
    risk = _risk_level(days_left)

    if deadline is not None:
        formula += f"；截至 {as_of} 剩余 {days_left} 天 → {risk}"
    if days_left is not None and days_left <= 0:
        warnings.append("已到期/可能超过时效，尽快咨询 12348/法律援助。")
    elif days_left is not None and days_left < 30:
        warnings.append("临近时效，优先处理。")

    warnings.append("时效可能中断/中止；本结果只做日历试算，不构成法律意见。")

    return LimitationResult(
        name="limitation",
        inputs={
            "case_type": data.case_type,
            "trigger_date": data.trigger_date.isoformat(),
            "as_of_date": as_of.isoformat(),
            "employment_ongoing": data.employment_ongoing,
            "termination_date": (
                data.termination_date.isoformat() if data.termination_date else None
            ),
        },
        formula=formula,
        result=float(days_left) if days_left is not None else 0.0,
        assumptions=[
            "按自然日计算；起算日是否计入、时效中断/中止按当地口径。",
            "本结果只做日历试算，不构成法律意见。",
        ],
        legal_basis=legal_basis,
        warnings=warnings,
        deadline_date=deadline.isoformat() if deadline else None,
        days_left=days_left,
        risk_level=risk,
    )
