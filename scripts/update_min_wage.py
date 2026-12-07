"""更新某省的最低工资行（值、生效日、官方来源）。

用法：
    python scripts/update_min_wage.py --province 内蒙古 --effective 2026-12-01 \
        --url https://... --monthly 2500,2430,2360 --hourly 24.7,24,23.3 \
        --note "内政办发〔2026〕48号"

只改该省 minimum_wage_* 行；其他参数不动。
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
    parser.add_argument("--monthly", required=True, help="逗号分隔，按第一档到第四档")
    parser.add_argument("--hourly", required=True, help="逗号分隔，非全日制小时标准")
    parser.add_argument("--note", default="省级通知核验")
    args = parser.parse_args()

    if not official_host_ok(args.url):
        raise SystemExit(f"非官方 URL：{args.url}")

    monthly = [value.strip() for value in args.monthly.split(",") if value.strip()]
    hourly = [value.strip() for value in args.hourly.split(",") if value.strip()]
    if len(monthly) != len(hourly):
        print(f"警告：月标准 {len(monthly)} 档、小时标准 {len(hourly)} 档不一致")

    rows = [
        row for row in read_rows()
        if not (row.province == args.province and row.param.startswith("minimum_wage_"))
    ]
    for index, value in enumerate(monthly, start=1):
        rows.append(
            Row(
                province=args.province,
                param=f"minimum_wage_monthly_tier{index}",
                value=value,
                unit="CNY/month",
                effective_from=args.effective,
                source_url=args.url,
                verified_at=TODAY,
                note=args.note,
            )
        )
    for index, value in enumerate(hourly, start=1):
        rows.append(
            Row(
                province=args.province,
                param=f"minimum_wage_hourly_tier{index}",
                value=value,
                unit="CNY/hour",
                effective_from=args.effective,
                source_url=args.url,
                verified_at=TODAY,
                note=args.note,
            )
        )

    ordered = sorted_rows(rows)
    SEED.parent.mkdir(parents=True, exist_ok=True)
    with SEED.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(row.as_dict() for row in ordered)
    print(
        f"{args.province}：月 {monthly}，小时 {hourly}，"
        f"{args.effective} 起；共 {len(ordered)} 行"
    )


if __name__ == "__main__":
    main()
