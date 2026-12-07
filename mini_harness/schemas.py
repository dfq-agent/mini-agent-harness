"""核心数据模型：计算器、流水线和 API 共用的输入输出结构。

先放 CalcResult；CaseProfile / Citation / ActionPlan 随流水线逐步补。
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, Field


class CalcResult(BaseModel):
    """所有计算器的统一输出。

    为什么要统一：
    - 前端/CLI/评测脚本都按同一结构读取；
    - 金额、公式、假设、法条依据、风险提示一次给全；
    - 评测时可以逐字段比对，而不是比一段自然语言。
    """

    name: str
    inputs: dict
    formula: str
    result: float
    range: tuple[float, float] | None = None
    assumptions: list[str] = Field(default_factory=list)
    legal_basis: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class LimitationResult(CalcResult):
    """时效计算结果：在通用 CalcResult 上增加截止日、剩余天数、风险等级。"""

    deadline_date: str | None = None
    days_left: int | None = None
    risk_level: Literal["green", "yellow", "red", "none"] = "none"


class CaseProfile(BaseModel):
    """引导式采集得到的案情档案；缺哪些字段由 intake 计算。"""

    case_id: str = Field(default_factory=lambda: str(uuid4()))
    scenario: list[str] = Field(default_factory=list)
    employment_status: Literal["employed", "left", "unknown"] | None = None
    start_date: date | None = None
    end_date: date | None = None
    monthly_wage: Decimal | None = Field(default=None, gt=0)
    contract_signed: bool | None = None
    social_insurance: bool | None = None
    work_schedule: (
        Literal["standard", "comprehensive", "irregular", "unknown"] | None
    ) = None
    termination_reason: str | None = None
    jurisdiction: str | None = None
    evidence: list[str] = Field(default_factory=list)
    missing_slots: list[str] = Field(default_factory=list)
    risk_flags: list[str] = Field(default_factory=list)
