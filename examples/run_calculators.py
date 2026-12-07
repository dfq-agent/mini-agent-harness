"""在 VSCode 里点右上角 Run 就能跑：一次看 4 个计算器的结果。"""

import json
import sys
from pathlib import Path

# 让脚本从 examples/ 目录运行时也能 import mini_harness
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from mini_harness.tools.run_calculator import run  # noqa: E402


def show(title: str, payload: str) -> None:
    print(f"\n=== {title} ===")
    try:
        print(json.dumps(json.loads(payload), ensure_ascii=False, indent=2))
    except json.JSONDecodeError:
        print(payload)


def main() -> None:
    show(
        "1. 经济补偿：3 年 2 个月，月薪 8000，违法解除",
        run(
            "severance",
            {
                "start_date": "2022-01-01",
                "end_date": "2025-03-01",
                "monthly_wage": "8000",
                "termination_type": "illegal",
            },
        ),
    )
    show(
        "2. 加班费：月薪 8000，工作日加班 10 小时",
        run("overtime", {"monthly_wage": "8000", "weekday_hours": "10"}),
    )
    show(
        "3. 双倍工资：月薪 8000，未签 3 个月",
        run("double_wage", {"monthly_wage": "8000", "unsigned_months": 3}),
    )
    show(
        "4. 时效：2026-06-01 起算，截至 2026-12-02",
        run(
            "limitation",
            {
                "case_type": "general",
                "trigger_date": "2026-06-01",
                "as_of_date": "2026-12-02",
            },
        ),
    )


if __name__ == "__main__":
    main()
