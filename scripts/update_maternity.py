"""更新某省的产假/护理假/育儿假行。

用法：
    python scripts/update_maternity.py --province 北京 --effective 2021-11-26 \
        --url https://... --reward 60 --paternity 15 --childcare 5 \
        --note "《北京市人口与计划生育条例》第十九条"

total 不填时按 98 + reward 计算。
"""

from __future__ import annotations

import argparse
import csv
from datetime import date
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

try:
    from local_params_lib import COLUMNS, PROVINCES, Row, official_host_ok, sorted_rows
except ImportError:
    from scripts.local_params_lib import (  # type: ignore
        COLUMNS,
        PROVINCES,
        Row,
        official_host_ok,
        sorted_rows,
    )

SEED = ROOT / "data" / "local_params.seed.csv"
TODAY = date.today().isoformat()
PARAMS = {
    "maternity_leave_reward_days",
    "maternity_leave_total_days",
    "paternity_leave_days",
    "childcare_leave_days_per_year",
}


def read_rows() -> list[Row]:
    with SEED.open(encoding="utf-8-sig", newline="") as handle:
        return [
            Row(**{column: (record.get(column) or "").strip() for column in COLUMNS})
            for record in csv.DictReader(handle)
        ]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--province", required=True, choices=PROVINCES)
    parser.add_argument("--effective", required=True)
    parser.add_argument("--url", required=True)
    parser.add_argument("--reward", required=True, help="地方奖励假天数")
    parser.add_argument("--total", default=None, help="产假合计；默认 98+reward")
    parser.add_argument("--paternity", required=True, help="男方护理假/陪产假天数")
    parser.add_argument("--childcare", required=True, help="育儿假每年天数")
    parser.add_argument("--minimum", action="store_true", help="奖励假/合计原文为「不少于 X 天」")
    parser.add_argument("--paternity-minimum", action="store_true", help="护理假原文为「不少于 X 天」")
    parser.add_argument("--childcare-minimum", action="store_true", help="育儿假原文为「不少于 X 天」")
    parser.add_argument("--note", required=True)
    args = parser.parse_args()

    if not official_host_ok(args.url):
        raise SystemExit(f"非官方 URL：{args.url}")

    unknown = args.reward.strip().lower() == "unknown" or (args.total or "").strip().lower() == "unknown"
    if unknown:
        reward_value = total_value = "unknown"
        reward_unit = total_unit = "day"
    else:
        reward = float(args.reward)
        total = float(args.total) if args.total is not None else reward + 98
        reward_value = args.reward
        total_value = str(int(total) if total.is_integer() else total)
        reward_unit = "day_minimum" if args.minimum else "day"
        total_unit = "day_minimum" if args.minimum else "day"
    paternity_unit = "day_minimum" if (args.minimum or args.paternity_minimum) else "day"
    childcare_unit = "day_minimum" if args.childcare_minimum else "day"

    rows = [
        row for row in read_rows()
        if not (row.province == args.province and row.param in PARAMS)
    ]
    for param, value, unit in (
        ("maternity_leave_reward_days", reward_value, reward_unit),
        ("maternity_leave_total_days", total_value, total_unit),
        ("paternity_leave_days", args.paternity, paternity_unit),
        ("childcare_leave_days_per_year", args.childcare, childcare_unit),
    ):
        rows.append(
            Row(
                province=args.province,
                param=param,
                value=value,
                unit=unit,
                effective_from=args.effective,
                source_url=args.url,
                verified_at=TODAY,
                note=args.note,
            )
        )

    ordered = sorted_rows(rows)
    with SEED.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(row.as_dict() for row in ordered)
    print(
        f"{args.province}：奖励假 {reward_value}，合计 {total_value}，"
        f"护理假 {args.paternity}，育儿假 {args.childcare}；共 {len(ordered)} 行"
    )


if __name__ == "__main__":
    main()
