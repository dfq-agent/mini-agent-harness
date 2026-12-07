"""31 省劳动参数表的纯函数库：常量、字段、离线校验、排序。

只做结构校验，不联网、不判断法律对错。
"""

from __future__ import annotations

from dataclasses import dataclass
import re

try:
    from .lawlib import official_host_ok
except ImportError:
    from lawlib import official_host_ok

PROVINCES = [
    "北京", "天津", "河北", "山西", "内蒙古",
    "辽宁", "吉林", "黑龙江",
    "上海", "江苏", "浙江", "安徽", "福建", "江西", "山东",
    "河南", "湖北", "湖南", "广东", "广西", "海南",
    "重庆", "四川", "贵州", "云南", "西藏",
    "陕西", "甘肃", "青海", "宁夏", "新疆",
]

NATIONAL = "全国"
COLUMNS = [
    "province", "param", "value", "unit",
    "effective_from", "source_url", "verified_at", "note",
]

PRIORITY = {
    "minimum_wage_monthly_tier1": "P0",
    "minimum_wage_monthly_tier2": "P0",
    "minimum_wage_monthly_tier3": "P0",
    "minimum_wage_monthly_tier4": "P0",
    "minimum_wage_hourly_tier1": "P0",
    "minimum_wage_hourly_tier2": "P0",
    "minimum_wage_hourly_tier3": "P0",
    "minimum_wage_hourly_tier4": "P0",
    "maternity_leave_base_days": "P0",
    "maternity_leave_reward_days": "P0",
    "maternity_leave_total_days": "P0",
    "paternity_leave_days": "P0",
    "childcare_leave_days_per_year": "P1",
    "average_social_wage_annual": "P1",
    "high_temperature_allowance_outdoor_monthly": "P1",
    "high_temperature_allowance_indoor_monthly": "P1",
    "high_temperature_allowance_daily": "P1",
    "high_temperature_allowance_daily_other": "P1",
    "high_temperature_allowance_hourly_outdoor": "P1",
    "high_temperature_allowance_hourly_indoor": "P1",
    "unemployment_benefit": "P2",
    "work_injury_local_subsidy": "P2",
    "overtime_base_rule": "P2",
    "severance_base_rule": "P2",
    "double_wage_limitation_rule": "P2",
    "medical_period_rule": "P2",
}

PARAM_ORDER = {param: index for index, param in enumerate(PRIORITY)}

# 数值型参数的 sanity 范围；text 型不做数值范围检查。
NUMERIC_RANGES = {
    "minimum_wage_monthly_tier1": (500, 10000),
    "minimum_wage_monthly_tier2": (500, 10000),
    "minimum_wage_monthly_tier3": (500, 10000),
    "minimum_wage_monthly_tier4": (500, 10000),
    "minimum_wage_hourly_tier1": (5, 100),
    "minimum_wage_hourly_tier2": (5, 100),
    "minimum_wage_hourly_tier3": (5, 100),
    "minimum_wage_hourly_tier4": (5, 100),
    "maternity_leave_base_days": (90, 120),
    "maternity_leave_reward_days": (0, 300),
    "maternity_leave_total_days": (90, 400),
    "paternity_leave_days": (0, 60),
    "childcare_leave_days_per_year": (0, 30),
    "average_social_wage_annual": (10000, 600000),
    "high_temperature_allowance_outdoor_monthly": (0, 1000),
    "high_temperature_allowance_indoor_monthly": (0, 1000),
    "high_temperature_allowance_daily": (0, 100),
    "high_temperature_allowance_daily_other": (0, 100),
    "high_temperature_allowance_hourly_outdoor": (0, 20),
    "high_temperature_allowance_hourly_indoor": (0, 20),
}

TEXT_PARAMS = {
    "unemployment_benefit",
    "work_injury_local_subsidy",
    "overtime_base_rule",
    "severance_base_rule",
    "double_wage_limitation_rule",
    "medical_period_rule",
}

NATIONAL_ONLY_PARAMS = {
    "maternity_leave_base_days",
    "overtime_base_rule",
    "severance_base_rule",
    "double_wage_limitation_rule",
    "medical_period_rule",
}

ALLOWED_UNITS = {
    "CNY/month", "CNY/year", "CNY/day", "CNY/hour", "day", "day_minimum", "text",
}

UNKNOWN_REASONS = (
    "未找到官方来源",
    "官方页面不可访问",
    "官方发布为 PDF",
    "页面数值与候选不一致",
    "上下文不唯一",
    "本轮未采集",
)


@dataclass(frozen=True)
class Row:
    province: str
    param: str
    value: str
    unit: str
    effective_from: str
    source_url: str
    verified_at: str
    note: str

    def as_dict(self) -> dict[str, str]:
        return {
            "province": self.province,
            "param": self.param,
            "value": self.value,
            "unit": self.unit,
            "effective_from": self.effective_from,
            "source_url": self.source_url,
            "verified_at": self.verified_at,
            "note": self.note,
        }


def normalize_number(text: str) -> str:
    """全角数字转半角、去千分位和空白；保留 unknown。"""
    value = text.strip()
    if value.lower() == "unknown":
        return "unknown"
    value = value.translate(str.maketrans("０１２３４５６７８９．，", "0123456789.,"))
    value = value.replace(",", "").replace(" ", "")
    return value


def is_unknown(row: Row) -> bool:
    return row.value.strip().lower() == "unknown"


def validate_rows(rows: list[Row]) -> list[str]:
    problems: list[str] = []
    seen: set[tuple[str, str]] = set()

    for row in rows:
        key = (row.province, row.param)
        if key in seen:
            problems.append(f"{row.province}/{row.param} 重复")
        seen.add(key)

        if row.province not in PROVINCES + [NATIONAL]:
            problems.append(f"未知省份：{row.province}")
        if row.param not in PRIORITY:
            problems.append(f"未知参数：{row.param}")
            continue
        if row.unit not in ALLOWED_UNITS:
            problems.append(f"{row.province}/{row.param} 单位不合法：{row.unit}")
        if row.province == NATIONAL and row.param not in NATIONAL_ONLY_PARAMS:
            problems.append(f"{row.param} 不允许全国行，应按省填写")
        if row.province != NATIONAL and row.param in NATIONAL_ONLY_PARAMS:
            problems.append(f"{row.param} 应使用全国行，不按省重复")

        if is_unknown(row):
            if not row.note.strip():
                problems.append(f"{row.province}/{row.param} unknown 必须写 note")
            continue

        if not row.source_url or not official_host_ok(row.source_url):
            problems.append(f"{row.province}/{row.param} source_url 非官方：{row.source_url or '空'}")
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", row.verified_at):
            problems.append(f"{row.province}/{row.param} verified_at 不是 ISO 日期")

        if row.param in NUMERIC_RANGES:
            try:
                number = float(normalize_number(row.value))
            except ValueError:
                problems.append(f"{row.province}/{row.param} 不是数值：{row.value}")
                continue
            low, high = NUMERIC_RANGES[row.param]
            if not (low <= number <= high):
                problems.append(f"{row.province}/{row.param} 超出 sanity 范围 {low}–{high}：{number}")

    problems.extend(_check_tiers(rows))
    problems.extend(_check_maternity(rows))
    return problems


def _check_tiers(rows: list[Row]) -> list[str]:
    problems: list[str] = []
    for province in PROVINCES:
        tiers = []
        for tier in range(1, 5):
            param = f"minimum_wage_monthly_tier{tier}"
            row = next((r for r in rows if r.province == province and r.param == param), None)
            if row and not is_unknown(row):
                try:
                    tiers.append((tier, float(normalize_number(row.value))))
                except ValueError:
                    pass
        for previous, current in zip(tiers, tiers[1:]):
            if previous[1] < current[1]:
                problems.append(
                    f"{province} 最低工资档位倒挂：tier{previous[0]} {previous[1]} < "
                    f"tier{current[0]} {current[1]}"
                )
    return problems


def _check_maternity(rows: list[Row]) -> list[str]:
    problems: list[str] = []
    for province in PROVINCES:
        reward = next(
            (r for r in rows if r.province == province and r.param == "maternity_leave_reward_days"),
            None,
        )
        total = next(
            (r for r in rows if r.province == province and r.param == "maternity_leave_total_days"),
            None,
        )
        if not reward or not total or is_unknown(reward) or is_unknown(total):
            continue
        try:
            reward_days = float(normalize_number(reward.value))
            total_days = float(normalize_number(total.value))
        except ValueError:
            continue
        if "minimum" not in total.unit and total_days != reward_days + 98:
            problems.append(
                f"{province} 产假合计 {total_days} ≠ 98 + 奖励假 {reward_days}"
            )
    return problems


def sort_key(row: Row) -> tuple[int, int, str]:
    province_index = (PROVINCES + [NATIONAL]).index(row.province) if row.province in PROVINCES + [NATIONAL] else 999
    param_index = PARAM_ORDER.get(row.param, 999)
    return province_index, param_index, row.value


def sorted_rows(rows: list[Row]) -> list[Row]:
    return sorted(rows, key=sort_key)
