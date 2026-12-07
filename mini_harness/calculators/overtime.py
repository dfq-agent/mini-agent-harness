"""加班费计算器：1.5 倍 / 2 倍 / 3 倍 + 21.75 计薪天数。

法律依据：
- 《劳动法》第 44 条：工作日延时 1.5 倍；休息日不能补休 2 倍；法定节假日 3 倍。
- 《工资支付暂行规定》第 13 条：加班工资基数和支付方式。

注意：本模块只做“按输入假设试算”，不构成法律意见。工时制是否经审批、月工资
是否包含加班费、地方特殊口径，都会影响结果；输出必须带假设和风险提示。
"""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from typing import Literal

from pydantic import BaseModel, Field

from .. import jurisdiction
from ..schemas import CalcResult

WorkSystem = Literal["standard", "comprehensive", "irregular"]

DAYS_PER_MONTH = Decimal("21.75")
HOURS_PER_DAY = Decimal("8")


class OvertimeInput(BaseModel):
    monthly_wage: Decimal = Field(
        gt=0,
        description="正常工作时间月工资（不含加班费）",
    )
    weekday_hours: Decimal = Field(default=Decimal("0"), ge=0)
    rest_day_hours: Decimal = Field(default=Decimal("0"), ge=0)
    holiday_hours: Decimal = Field(default=Decimal("0"), ge=0)
    work_system: WorkSystem = "standard"
    rest_day_comp_time: bool = False
    local_min_wage: Decimal | None = Field(default=None, gt=0)
    jurisdiction: str | None = Field(
        default=None,
        description="省或城市，例如 江苏/苏州；用于查询当地最低工资",
    )
    min_wage_tier: int = Field(
        default=1,
        ge=1,
        le=4,
        description="最低工资档位；tier1 最高，默认按第一档试算",
    )


def _money(value: Decimal) -> Decimal:
    """金额保留 2 位小数，四舍五入。"""
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def calculate_overtime(data: OvertimeInput) -> CalcResult:
    """按标准工时公式试算加班费，返回统一 CalcResult。"""
    base_wage = data.monthly_wage
    assumptions = [
        "月工资按正常工作时间工资计算，不含加班费；具体口径以当地裁判为准。",
        "小时基数 = 月工资 ÷ 21.75 ÷ 8；21.75 是月计薪天数。",
        "休息日加班优先安排补休；不能补休才支付 2 倍。",
        "法定节假日加班通常另行支付 3 倍，不包含正常工资。",
    ]
    warnings: list[str] = []

    local_min_wage = data.local_min_wage
    local_source = "input" if local_min_wage is not None else None

    if local_min_wage is None and data.jurisdiction:
        param = jurisdiction.minimum_wage(data.jurisdiction, data.min_wage_tier)
        if param is None or param.number is None:
            warnings.append(
                f"未取得{data.jurisdiction}的最低工资（未收录/unknown），"
                "未做最低工资兜底。"
            )
        else:
            local_min_wage = param.number
            local_source = f"jurisdiction:{param.province}"
            assumptions.append(
                f"地区参数：{param.province} minimum_wage_monthly_tier"
                f"{data.min_wage_tier}={param.value} {param.unit}"
                f"（来源 {param.source_url}，核验 {param.verified_at}）。"
            )
            warnings.append(
                f"最低工资按{param.province}第{data.min_wage_tier}档试算；"
                "实际工作地可能适用更低档，请按劳动合同履行地确认。"
            )
    elif data.local_min_wage is not None and data.jurisdiction:
        assumptions.append("已使用调用方提供的 local_min_wage，未查询地方参数库。")

    if local_min_wage is not None and base_wage < local_min_wage:
        base_wage = local_min_wage
        warnings.append("月工资低于当地最低工资，基数已按最低工资计算。")

    hourly = base_wage / DAYS_PER_MONTH / HOURS_PER_DAY

    weekday_hours = data.weekday_hours
    rest_hours = data.rest_day_hours
    holiday_hours = data.holiday_hours

    if data.work_system == "irregular":
        weekday_hours = Decimal("0")
        rest_hours = Decimal("0")
        warnings.append(
            "不定时工时（经审批）通常不支持工作日/休息日加班费；"
            "本结果仅试算法定节假日部分，具体按当地口径。"
        )
    elif data.work_system == "comprehensive":
        warnings.append(
            "综合工时按审批周期结算；本结果按标准工时公式试算，仅供参考。"
        )

    weekday_pay = _money(hourly * Decimal("1.5") * weekday_hours)

    if data.rest_day_comp_time:
        rest_pay = Decimal("0.00")
    else:
        rest_pay = _money(hourly * Decimal("2.0") * rest_hours)

    holiday_pay = _money(hourly * Decimal("3.0") * holiday_hours)
    total = _money(weekday_pay + rest_pay + holiday_pay)

    if data.rest_day_comp_time and data.rest_day_hours > 0:
        warnings.append(
            "假设休息日已安排同等时间补休；若补休不足，未补休部分仍需支付 2 倍。"
        )

    if (
        data.work_system == "standard"
        and data.weekday_hours + data.rest_day_hours > Decimal("36")
    ):
        warnings.append(
            "标准工时下月加班一般不超过 36 小时；超出部分可向劳动监察投诉，"
            "但加班费仍按实际小时数试算。"
        )

    warnings.append(
        "月工资是否已包含加班费、合同约定基数是否有效，需按当地裁判口径核实。"
    )

    rest_line = (
        "休息日：已补休，0.00 元"
        if data.rest_day_comp_time
        else f"休息日 {rest_hours}h × 2.0 = {rest_pay} 元"
    )
    formula = (
        f"小时基数 = {_money(base_wage)} ÷ 21.75 ÷ 8 = {_money(hourly)}\n"
        f"工作日 {weekday_hours}h × 1.5 = {weekday_pay} 元\n"
        f"{rest_line}\n"
        f"法定节假日 {holiday_hours}h × 3.0 = {holiday_pay} 元\n"
        f"合计 = {total} 元"
    )

    return CalcResult(
        name="overtime",
        inputs={
            "monthly_wage": str(data.monthly_wage),
            "base_wage": str(base_wage),
            "hourly_base": str(_money(hourly)),
            "weekday_hours": str(data.weekday_hours),
            "rest_day_hours": str(data.rest_day_hours),
            "holiday_hours": str(data.holiday_hours),
            "work_system": data.work_system,
            "rest_day_comp_time": data.rest_day_comp_time,
            "local_min_wage": str(local_min_wage) if local_min_wage else None,
            "jurisdiction": data.jurisdiction,
            "min_wage_tier": data.min_wage_tier,
            "local_min_wage_source": local_source,
        },
        formula=formula,
        result=float(total),
        assumptions=assumptions,
        legal_basis=["《劳动法》第 44 条", "《工资支付暂行规定》第 13 条"],
        warnings=warnings,
    )
