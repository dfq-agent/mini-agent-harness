"""更新某省的高温津贴行。

用法示例：
    python scripts/update_high_temp.py --province 北京 --effective unknown \
        --url https://... --outdoor-monthly 180 --indoor-monthly 120 \
        --note "京安监发〔2014〕44号，现行有效"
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
    "high_temperature_allowance_outdoor_monthly",
    "high_temperature_allowance_indoor_monthly",
    "high_temperature_allowance_daily",
    "high_temperature_allowance_daily_other",
    "high_temperature_allowance_hourly_outdoor",
    "high_temperature_allowance_hourly_indoor",
}
UNITS = {
    "high_temperature_allowance_outdoor_monthly": "CNY/month",
    "high_temperature_allowance_indoor_monthly": "CNY/month",
    "high_temperature_allowance_daily": "CNY/day",
    "high_temperature_allowance_daily_other": "CNY/day",
    "high_temperature_allowance_hourly_outdoor": "CNY/hour",
    "high_temperature_allowance_hourly_indoor": "CNY/hour",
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
    parser.add_argument("--outdoor-monthly", default=None)
    parser.add_argument("--indoor-monthly", default=None)
    parser.add_argument("--daily", default=None)
    parser.add_argument("--daily-other", default=None)
    parser.add_argument("--hourly-outdoor", default=None)
    parser.add_argument("--hourly-indoor", default=None)
    parser.add_argument("--note", required=True)
    args = parser.parse_args()

    if not official_host_ok(args.url):
        raise SystemExit(f"非官方 URL：{args.url}")

    values = {
        "high_temperature_allowance_outdoor_monthly": args.outdoor_monthly,
        "high_temperature_allowance_indoor_monthly": args.indoor_monthly,
        "high_temperature_allowance_daily": args.daily,
        "high_temperature_allowance_daily_other": args.daily_other,
        "high_temperature_allowance_hourly_outdoor": args.hourly_outdoor,
        "high_temperature_allowance_hourly_indoor": args.hourly_indoor,
    }
    if not any(value is not None for value in values.values()):
        raise SystemExit("至少提供一个高温津贴值")

    rows = [
        row for row in read_rows()
        if not (row.province == args.province and row.param in PARAMS)
    ]
    added = []
    for param, value in values.items():
        if value is None:
            continue
        rows.append(
            Row(
                province=args.province,
                param=param,
                value=value,
                unit=UNITS[param],
                effective_from=args.effective,
                source_url=args.url,
                verified_at=TODAY,
                note=args.note,
            )
        )
        added.append(f"{param}={value}")
    ordered = sorted_rows(rows)
    with SEED.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(row.as_dict() for row in ordered)
    print(f"{args.province}：{', '.join(added)}；共 {len(ordered)} 行")


if __name__ == "__main__":
    main()
