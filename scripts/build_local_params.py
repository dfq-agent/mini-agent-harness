"""离线校验并生成 data/local_params.csv。

用法：
    python scripts/build_local_params.py --check
    python scripts/build_local_params.py --write
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

try:
    from local_params_lib import (
        COLUMNS,
        PRIORITY,
        PROVINCES,
        Row,
        sorted_rows,
        validate_rows,
    )
except ImportError:
    from scripts.local_params_lib import (  # type: ignore
        COLUMNS,
        PRIORITY,
        PROVINCES,
        Row,
        sorted_rows,
        validate_rows,
    )

SEED = ROOT / "data" / "local_params.seed.csv"
OUT = ROOT / "data" / "local_params.csv"


def load_rows(path: Path) -> list[Row]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        return [
            Row(**{column: (record.get(column) or "").strip() for column in COLUMNS})
            for record in reader
        ]


def summarize(rows: list[Row]) -> None:
    provinces = sorted({row.province for row in rows if row.province != "全国"})
    print(f"行数 {len(rows)}；覆盖省份 {len(provinces)}/{len(PROVINCES)}；参数 {len({row.param for row in rows})}")
    for priority in ("P0", "P1", "P2"):
        params = sorted({row.param for row in rows if PRIORITY.get(row.param) == priority})
        print(f"  {priority}: {', '.join(params) if params else '无'}")
    missing = sorted(set(PROVINCES) - set(provinces))
    if missing:
        print(f"  未覆盖省份：{missing}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()

    if not SEED.exists():
        raise SystemExit(f"缺少 seed：{SEED}")
    rows = load_rows(SEED)
    summarize(rows)

    problems = validate_rows(rows)
    if problems:
        print(f"\n问题 {len(problems)} 项：")
        for problem in problems[:50]:
            print(f"  - {problem}")
        if args.check or args.write:
            raise SystemExit(1)
        return

    print("\n离线校验通过。")
    if args.write:
        ordered = sorted_rows(rows)
        with OUT.open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=COLUMNS)
            writer.writeheader()
            writer.writerows(row.as_dict() for row in ordered)
        print(f"已写入 {OUT}")


if __name__ == "__main__":
    main()
