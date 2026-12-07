"""更新某省的上年度全口径城镇单位就业人员平均工资。

用法：
    python scripts/update_social_wage.py --province 上海 --effective 2026-07-01 \
        --url https://... --monthly 12577 --note "2025年度全口径"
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
PARAM = "average_social_wage_annual"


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
    parser.add_argument("--monthly", default=None, help="月平均工资；年度值自动乘 12")
    parser.add_argument("--annual", default=None, help="直接给年度值（优先于 monthly）")
    parser.add_argument("--note", required=True)
    args = parser.parse_args()

    if not official_host_ok(args.url):
        raise SystemExit(f"非官方 URL：{args.url}")

    if args.annual is not None:
        annual = float(args.annual)
    elif args.monthly is not None:
        annual = float(args.monthly) * 12
    else:
        raise SystemExit("必须提供 --monthly 或 --annual")
    value = str(int(annual)) if annual.is_integer() else str(annual)

    rows = [row for row in read_rows() if not (row.province == args.province and row.param == PARAM)]
    rows.append(
        Row(
            province=args.province,
            param=PARAM,
            value=value,
            unit="CNY/year",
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
    print(f"{args.province}：{value} 元/年；共 {len(ordered)} 行")


if __name__ == "__main__":
    main()
