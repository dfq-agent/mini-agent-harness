"""更新任意文本型省级参数（失业金、工伤一次性补助等）。

用法：
    python scripts/update_text_param.py --province 北京 \
        --param unemployment_benefit --value "一类区 2233 元/月；二类区 2126 元/月" \
        --unit text --effective 2025-01-01 --url https://... --note "京人社发〔...〕"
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
    from local_params_lib import (
        ALLOWED_UNITS,
        COLUMNS,
        PROVINCES,
        Row,
        official_host_ok,
        sorted_rows,
    )
except ImportError:
    from scripts.local_params_lib import (  # type: ignore
        ALLOWED_UNITS,
        COLUMNS,
        PROVINCES,
        Row,
        official_host_ok,
        sorted_rows,
    )

SEED = ROOT / "data" / "local_params.seed.csv"
TODAY = date.today().isoformat()
SUPPORTED = {
    "unemployment_benefit",
    "work_injury_local_subsidy",
    "overtime_base_rule",
    "severance_base_rule",
    "double_wage_limitation_rule",
    "medical_period_rule",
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
    parser.add_argument("--param", required=True, choices=sorted(SUPPORTED))
    parser.add_argument("--value", required=True)
    parser.add_argument("--unit", default="text", choices=sorted(ALLOWED_UNITS))
    parser.add_argument("--effective", required=True)
    parser.add_argument("--url", required=True)
    parser.add_argument("--note", required=True)
    args = parser.parse_args()

    if not official_host_ok(args.url):
        raise SystemExit(f"非官方 URL：{args.url}")

    rows = [
        row for row in read_rows()
        if not (row.province == args.province and row.param == args.param)
    ]
    rows.append(
        Row(
            province=args.province,
            param=args.param,
            value=args.value,
            unit=args.unit,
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
    print(f"{args.province}/{args.param} = {args.value}；共 {len(ordered)} 行")


if __name__ == "__main__":
    main()
