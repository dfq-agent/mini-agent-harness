"""run_calculator：把 4 个确定性计算器包成一个 Agent 工具。

模型只传工具名 + 参数对象；这里负责校验参数、调用计算器、返回 JSON 字符串。
"""

from __future__ import annotations

from typing import Any

from ..calculators import (
    DoubleWageInput,
    LimitationInput,
    OvertimeInput,
    SeveranceInput,
    calculate_double_wage,
    calculate_limitation,
    calculate_overtime,
    calculate_severance,
)

CALCULATORS = {
    "severance": (SeveranceInput, calculate_severance),
    "overtime": (OvertimeInput, calculate_overtime),
    "double_wage": (DoubleWageInput, calculate_double_wage),
    "limitation": (LimitationInput, calculate_limitation),
}

SCHEMA = {
    "name": "run_calculator",
    "description": (
        "运行确定性法律计算器，返回 JSON。name 可选："
        "severance（经济补偿）、overtime（加班费）、"
        "double_wage（未签合同双倍工资）、limitation（仲裁时效）。"
        "inputs 是参数对象。severance/overtime 可传 jurisdiction（省或城市，如 江苏/苏州）；"
        "overtime 还可传 min_wage_tier（默认 1）。显式 local_avg_wage/local_min_wage 优先。"
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "name": {"type": "string", "enum": list(CALCULATORS)},
            "inputs": {
                "type": "object",
                "description": "计算器参数；字段见各计算器输入模型。",
            },
        },
        "required": ["name", "inputs"],
    },
}


def run(name: str, inputs: dict[str, Any]) -> str:
    """按名字分发到计算器；成功返回 JSON，失败返回 Error 字符串。"""
    spec = CALCULATORS.get(name)
    if spec is None:
        return f"Error: 未知计算器 {name}。可用：{list(CALCULATORS)}"

    model_cls, func = spec
    try:
        result = func(model_cls(**inputs))
    except Exception as exc:
        return f"Error: {exc}"
    return result.model_dump_json()
