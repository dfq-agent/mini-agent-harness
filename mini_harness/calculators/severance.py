"""经济补偿 N / 违法解除 2N / 代通知金 N+1。

法律依据：
- 《劳动合同法》第 47 条：经济补偿按工作年限，每满 1 年支付 1 个月工资；
  6 个月以上不满 1 年按 1 年；不满 6 个月支付半个月。
- 《劳动合同法》第 87 条：违法解除/终止，按经济补偿标准的 2 倍支付赔偿金。
- 《劳动合同法》第 40 条：无过失性辞退，未提前 30 日书面通知的，额外支付 1 个月工资（代通知金）。
- 第 39 条过失性解除、劳动者主动辞职，一般无经济补偿。

注意：本模块只做“按输入假设试算”，不构成法律意见；月工资口径、地方封顶标准
以当地上一年度职工月平均工资和裁判口径为准。
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Literal

from pydantic import BaseModel, Field

from .. import jurisdiction
from ..schemas import CalcResult

# 解除类型：
# illegal=违法解除；article_40=第40条无过失性辞退；article_41=第41条经济性裁员；
# negotiated=协商一致（单位提出）；forced=第38条被迫解除；misconduct=第39条过失性解除；
# resignation=劳动者主动辞职
TerminationType = Literal[
    "illegal",
    "article_40",
    "article_41",
    "negotiated",
    "forced",
    "misconduct",
    "resignation",
]


class SeveranceInput(BaseModel):
    start_date: date
    end_date: date
    monthly_wage: Decimal = Field(gt=0, description="解除/终止前 12 个月平均应得工资")
    termination_type: TerminationType
    notice_given: bool = True
    local_avg_wage: Decimal | None = Field(
        default=None,
        gt=0,
        description="当地上年度职工月平均工资；用于 3 倍封顶",
    )
    jurisdiction: str | None = Field(
        default=None,
        description="省或城市，例如 江苏/苏州；用于查询当地社平工资",
    )


def _months_between(start: date, end: date) -> int:
    """计算完整月数；例如 2022-01-01 到 2025-03-01 是 38 个月。"""
    if end < start:
        raise ValueError("end_date 不能早于 start_date")

    months = (end.year - start.year) * 12 + (end.month - start.month)
    if end.day < start.day:
        months -= 1
    return max(months, 0)


def _service_years(months: int, days: int) -> Decimal:
    """把完整月数折成 N（月工资的倍数）。

    - 满 1 年 = 1；
    - 6 个月以上不满 1 年 = 1；
    - 不满 6 个月 = 0.5；
    - 一天都没工作 = 0。
    """
    if days <= 0:
        return Decimal("0")
    if months == 0:
        return Decimal("0.5")

    full_years, remainder = divmod(months, 12)
    result = Decimal(full_years)
    if remainder >= 6:
        result += Decimal("1")
    elif remainder > 0:
        result += Decimal("0.5")
    return result


def _money(value: Decimal) -> Decimal:
    """金额保留 2 位小数，四舍五入。"""
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def calculate_severance(data: SeveranceInput) -> CalcResult:
    """按输入计算经济补偿/赔偿金，返回统一 CalcResult。"""
    months = _months_between(data.start_date, data.end_date)
    days = (data.end_date - data.start_date).days
    n = _service_years(months, days)

    assumptions = [
        "月工资按解除/终止前 12 个月平均应得工资计算；实际口径以当地裁判为准。",
        "工作年限按完整月份折算：满 6 个月不满 1 年按 1 年，不满 6 个月按 0.5 年。",
    ]
    warnings: list[str] = []
    legal_basis = ["《劳动合同法》第 47 条"]

    base = data.monthly_wage
    cap = data.local_avg_wage * 3 if data.local_avg_wage is not None else None
    local_avg_display = data.local_avg_wage
    local_source = "input" if data.local_avg_wage is not None else None

    if cap is None and data.jurisdiction:
        got = jurisdiction.severance_cap(data.jurisdiction)
        if got is None:
            warnings.append(
                f"未取得{data.jurisdiction}的社平工资（未收录/unknown），"
                "未适用 3 倍封顶；请补充 local_avg_wage 或人工核实。"
            )
        else:
            cap, param = got
            local_avg_display = _money(cap / Decimal("3"))
            local_source = f"jurisdiction:{param.province}"
            assumptions.append(
                f"地区参数：{param.province} average_social_wage_annual="
                f"{param.value} {param.unit}（来源 {param.source_url}，"
                f"核验 {param.verified_at}）；3 倍月均封顶 = {_money(cap)} 元。"
            )
    elif data.local_avg_wage is not None and data.jurisdiction:
        assumptions.append("已使用调用方提供的 local_avg_wage，未查询地方参数库。")

    if cap is not None and data.monthly_wage > cap:
        base = cap
        n = min(n, Decimal("12"))
        warnings.append(
            "月工资超过当地上年度职工月平均工资 3 倍，已按 3 倍封顶，年限最高按 12 年计。"
        )
    else:
        assumptions.append("未触发 3 倍封顶；如当地有特别口径，以当地规定为准。")

    if data.termination_type == "illegal":
        amount = Decimal("2") * n * base
        formula = f"N = {n}；违法解除赔偿金 = 2 × {n} × {_money(base)} = {_money(amount)} 元"
        legal_basis.append("《劳动合同法》第 87 条")
        warnings.append("违法解除是 2N，不是 2N+1；2N+1 不是法定表述。")
    elif data.termination_type == "article_40":
        legal_basis.extend(["《劳动合同法》第 40 条", "《劳动合同法》第 46 条"])
        if data.notice_given:
            amount = n * base
            formula = f"N = {n}；经济补偿 = {n} × {_money(base)} = {_money(amount)} 元"
            warnings.append("第 40 条解除且已提前 30 日书面通知：按 N 计算。")
        else:
            amount = (n + Decimal("1")) * base
            formula = (
                f"N = {n}；N+1 = ({n} + 1) × {_money(base)} = {_money(amount)} 元"
                "（含 1 个月代通知金）"
            )
            warnings.append("第 40 条解除且未提前 30 日通知：按 N+1；N+1 不是 2N+1。")
    elif data.termination_type == "article_41":
        amount = n * base
        formula = f"N = {n}；经济性裁员经济补偿 = {n} × {_money(base)} = {_money(amount)} 元"
        legal_basis.extend(["《劳动合同法》第 41 条", "《劳动合同法》第 46 条"])
        warnings.append("第 41 条经济性裁员通常按 N，不适用代通知金。")
    elif data.termination_type == "negotiated":
        amount = n * base
        formula = f"N = {n}；协商解除经济补偿 = {n} × {_money(base)} = {_money(amount)} 元"
        legal_basis.extend(["《劳动合同法》第 36 条", "《劳动合同法》第 46 条"])
        warnings.append("协商一致解除：只有由用人单位提出时才支付 N；劳动者先提出的一般不支付。")
    elif data.termination_type == "forced":
        amount = n * base
        formula = f"N = {n}；被迫解除经济补偿 = {n} × {_money(base)} = {_money(amount)} 元"
        legal_basis.extend(["《劳动合同法》第 38 条", "《劳动合同法》第 46 条"])
        warnings.append("劳动者依据第 38 条被迫解除：按 N 计算。")
    elif data.termination_type == "misconduct":
        amount = Decimal("0")
        formula = "第 39 条过失性解除：经济补偿 = 0"
        legal_basis.append("《劳动合同法》第 39 条")
        warnings.append("第 39 条过失性解除通常无经济补偿；需确认解除理由和证据是否成立。")
    else:  # resignation
        amount = Decimal("0")
        formula = "劳动者主动辞职：一般无经济补偿"
        legal_basis.append("《劳动合同法》第 37 条")
        warnings.append("主动辞职一般无经济补偿；除非属于第 38 条被迫解除。")

    return CalcResult(
        name="severance",
        inputs={
            "start_date": data.start_date.isoformat(),
            "end_date": data.end_date.isoformat(),
            "service_months": months,
            "service_years": str(n),
            "monthly_wage": str(data.monthly_wage),
            "termination_type": data.termination_type,
            "notice_given": data.notice_given,
            "local_avg_wage": str(local_avg_display) if local_avg_display else None,
            "jurisdiction": data.jurisdiction,
            "local_avg_wage_source": local_source,
        },
        formula=formula,
        result=float(_money(amount)),
        assumptions=assumptions,
        legal_basis=legal_basis,
        warnings=warnings,
    )
