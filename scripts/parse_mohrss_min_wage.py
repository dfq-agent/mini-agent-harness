"""把用户保存的人社部「全国最低工资标准情况」HTML 解析成 seed CSV。

用法：
    python scripts/parse_mohrss_min_wage.py \
        --html _archive/manual/mohrss/minimum_wage_2026-10-01.html \
        --out data/local_params.seed.csv

只做表格结构解析，不判断数值对错；数值仍用官方页面逐省核验。
"""

from __future__ import annotations

import argparse
import csv
import html
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_URL = (
    "http://www.mohrss.gov.cn/SYrlzyhshbzb/laodongguanxi_/fwyd/202610/"
    "t20261008_585187.html"
)
TODAY = "2026-12-06"
COLUMNS = [
    "province", "param", "value", "unit",
    "effective_from", "source_url", "verified_at", "note",
]


def cell_text(cell: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", cell))).strip()


def parse(html_text: str) -> tuple[list[dict[str, str]], dict]:
    rows = re.findall(r"<tr[^>]*>(.*?)</tr>", html_text, re.S | re.I)
    meta = {
        "title": "",
        "pub_date": "",
        "url": DEFAULT_URL,
    }
    title = re.search(r'name="ArticleTitle"[^>]*content="([^"]*)"', html_text, re.I)
    pub_date = re.search(r'name="PubDate"[^>]*content="([^"]*)"', html_text, re.I)
    url = re.search(r'name="Url"[^>]*content="([^"]*)"', html_text, re.I)
    if title:
        meta["title"] = cell_text(title.group(1))
    if pub_date:
        meta["pub_date"] = pub_date.group(1).strip()
    if url:
        meta["url"] = url.group(1).strip()

    result: list[dict[str, str]] = []
    shenzhen: dict[str, str] | None = None

    for tr in rows:
        cells = re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S | re.I)
        if len(cells) != 9:
            continue
        name = cell_text(cells[0]).replace(" ", "")
        if name.startswith("其中：深圳"):
            shenzhen = {
                "monthly": cell_text(cells[1]),
                "hourly": cell_text(cells[5]),
            }
            continue
        if not name or name in ("地区",):
            continue

        monthly = [cell_text(cell) for cell in cells[1:5]]
        hourly = [cell_text(cell) for cell in cells[5:9]]
        tiers = sum(1 for value in monthly if value)
        if not tiers:
            continue

        note = (
            "国家表截至2026-10-01（2026-10-08发布）；"
            "省级具体生效日待省通知核验；"
            f"该省设{tiers}档"
        )
        if name == "广东" and shenzhen:
            note += f"；深圳第一档 {shenzhen['monthly']} 元/月、{shenzhen['hourly']} 元/小时（计划单列市）"

        for index, value in enumerate(monthly, start=1):
            if not value:
                continue
            result.append(
                {
                    "province": name,
                    "param": f"minimum_wage_monthly_tier{index}",
                    "value": value,
                    "unit": "CNY/month",
                    "effective_from": "unknown",
                    "source_url": meta["url"],
                    "verified_at": TODAY,
                    "note": note,
                }
            )
        for index, value in enumerate(hourly, start=1):
            if not value:
                continue
            result.append(
                {
                    "province": name,
                    "param": f"minimum_wage_hourly_tier{index}",
                    "value": value,
                    "unit": "CNY/hour",
                    "effective_from": "unknown",
                    "source_url": meta["url"],
                    "verified_at": TODAY,
                    "note": note,
                }
            )
    return result, meta


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--html", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=ROOT / "data" / "local_params.seed.csv")
    args = parser.parse_args()

    raw = args.html.read_bytes()
    text = None
    for encoding in ("utf-8", "gb18030"):
        try:
            text = raw.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        raise SystemExit("无法解码 HTML")

    rows, meta = parse(text)
    if not rows:
        raise SystemExit("没有解析出最低工资行")

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)

    provinces = sorted({row["province"] for row in rows})
    print(f"标题：{meta['title']}")
    print(f"发布：{meta['pub_date']}  来源：{meta['url']}")
    print(f"省份：{len(provinces)}  行数：{len(rows)}")
    print(f"已写入 {args.out}")


if __name__ == "__main__":
    main()
