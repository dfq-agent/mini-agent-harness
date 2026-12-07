"""未签书面劳动合同的双倍工资差额。

法律依据：
- 《劳动合同法》第 10 条：用工之日起 1 个月内应订立书面劳动合同。
- 《劳动合同法》第 82 条：超过 1 个月不满 1 年未签，每月支付二倍工资。
- 《劳动合同法》第 14 条：满 1 年仍未签，视为订立无固定期限劳动合同。

注意：本模块只做“按输入假设试算”，不构成法律意见。双倍工资的起算、截止、
时效和地方口径有差异，具体以当地裁判为准。
"""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

from pydantic import BaseModel, Field

from ..schemas import CalcResult

MAX_DOUBLE_WAGE_MONTHS = 11


class DoubleWageInput(BaseModel):
    monthly_wage: Decimal = Field(gt=0, description="月应得工资")
    unsigned_months: int = Field(
        ge=0,
        description="超过用工 1 个月后仍未签的完整月数（用于计算双倍工资的月数）",
    )
    normal_wage_paid: bool = True


def _money(value: Decimal) -> Decimal:
    """金额保留 2 位小数，四舍五入。"""
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def calculate_double_wage(data: DoubleWageInput) -> CalcResult:
    """计算未签合同的双倍工资差额，返回统一 CalcResult。"""
    months = min(data.unsigned_months, MAX_DOUBLE_WAGE_MONTHS)
    multiplier = Decimal("1") if data.normal_wage_paid else Decimal("2")
    amount = _money(data.monthly_wage * Decimal(months) * multiplier)

    assumptions = [
        "unsigned_months 指超过用工 1 个月后仍未签的完整月数；起算/截止以实际用工和补签日期为准。",
        "月工资按应得工资口径；奖金/津贴是否计入，以当地裁判为准。",
        "双倍工资差额通常指额外一倍；已发正常工资时只补差额。",
    ]
    warnings: list[str] = []

    if data.unsigned_months > MAX_DOUBLE_WAGE_MONTHS:
        warnings.append("超过 11 个月，按 11 个月封顶。")
    if data.unsigned_months >= MAX_DOUBLE_WAGE_MONTHS:
        warnings.append("满 1 年仍未签，视为订立无固定期限劳动合同。")
    if data.unsigned_months == 0:
        warnings.append("未超过 1 个月，通常不产生双倍工资；具体以用工时间和当地口径为准。")
    if not data.normal_wage_paid:
        warnings.append("正常工资未发，合计按 2 倍试算；实际以发放记录/裁判为准。")
    warnings.append("仲裁时效一般 1 年；各地对双倍工资的时效和计算口径有差异，请按当地核实。")

    if data.normal_wage_paid:
        formula = (
            f"双倍工资差额 = {_money(data.monthly_wage)} × {months} 个月 = {amount} 元"
            "（只补额外一倍）"
        )
    else:
        formula = (
            f"合计 = {_money(data.monthly_wage)} × {months} 个月 × 2 = {amount} 元"
            "（正常工资未发，按 2 倍试算）"
        )

    return CalcResult(
        name="double_wage",
        inputs={
            "monthly_wage": str(data.monthly_wage),
            "unsigned_months": data.unsigned_months,
            "capped_months": months,
            "normal_wage_paid": data.normal_wage_paid,
        },
        formula=formula,
        result=float(amount),
        assumptions=assumptions,
        legal_basis=[
            "《劳动合同法》第 10 条",
            "《劳动合同法》第 82 条",
            "《劳动合同法》第 14 条",
        ],
        warnings=warnings,
    )
