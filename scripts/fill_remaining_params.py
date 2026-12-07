"""补齐参数表结构：国家默认行、未核验的社平工资、P2 未采集行。

不做任何数值推断；没有官方数据的统一写 unknown + note。
"""

from __future__ import annotations

import csv
from datetime import date
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

try:
    from local_params_lib import COLUMNS, PROVINCES, Row, sorted_rows
except ImportError:
    from scripts.local_params_lib import (  # type: ignore
        COLUMNS,
        PROVINCES,
        Row,
        sorted_rows,
    )

SEED = ROOT / "data" / "local_params.seed.csv"
TODAY = date.today().isoformat()

HOME = {
    "北京": "https://www.beijing.gov.cn/",
    "天津": "https://www.tj.gov.cn/",
    "河北": "https://www.hebei.gov.cn/",
    "山西": "https://www.shanxi.gov.cn/",
    "内蒙古": "https://www.nmg.gov.cn/",
    "辽宁": "https://www.ln.gov.cn/",
    "吉林": "https://www.jl.gov.cn/",
    "黑龙江": "https://www.hlj.gov.cn/",
    "上海": "https://www.shanghai.gov.cn/",
    "江苏": "https://www.jiangsu.gov.cn/",
    "浙江": "https://www.zj.gov.cn/",
    "安徽": "https://www.ah.gov.cn/",
    "福建": "https://www.fj.gov.cn/",
    "江西": "https://www.jiangxi.gov.cn/",
    "山东": "https://www.shandong.gov.cn/",
    "河南": "https://www.henan.gov.cn/",
    "湖北": "https://www.hubei.gov.cn/",
    "湖南": "https://www.hunan.gov.cn/",
    "广东": "https://www.gd.gov.cn/",
    "广西": "https://www.gxzf.gov.cn/",
    "海南": "https://www.hainan.gov.cn/",
    "重庆": "https://www.cq.gov.cn/",
    "四川": "https://www.sc.gov.cn/",
    "贵州": "https://www.guizhou.gov.cn/",
    "云南": "https://www.yn.gov.cn/",
    "西藏": "https://www.xizang.gov.cn/",
    "陕西": "https://www.shaanxi.gov.cn/",
    "甘肃": "https://www.gansu.gov.cn/",
    "青海": "https://www.qinghai.gov.cn/",
    "宁夏": "https://www.nx.gov.cn/",
    "新疆": "https://www.xinjiang.gov.cn/",
}

NATIONAL_DEFAULTS = [
    (
        "overtime_base_rule",
        "加班费基数按劳动合同约定的正常工作时间工资确定，不得低于当地最低工资标准",
        "https://www.gov.cn/zhengce/2022-08/31/content_5711284.htm",
        "《工资支付暂行规定》第十三条；国家统一口径，地方另有规定的从地方规定",
    ),
    (
        "severance_base_rule",
        "经济补偿按劳动者在本单位工作年限，每满一年支付一个月工资；月工资为解除前十二个月平均工资，高于当地上年度职工月平均工资三倍的按三倍封顶",
        "https://flk.npc.gov.cn/detail?title=%E4%B8%AD%E5%8D%8E%E4%BA%BA%E6%B0%91%E5%85%B1%E5%92%8C%E5%9B%BD%E5%8A%B3%E5%8A%A8%E5%90%88%E5%90%8C%E6%B3%95&id=2c909fdd678bf17901678bf74d7106b3",
        "《劳动合同法》第四十七条；国家统一口径",
    ),
    (
        "double_wage_limitation_rule",
        "劳动争议申请仲裁的时效期间为一年，从当事人知道或者应当知道其权利被侵害之日起计算",
        "https://flk.npc.gov.cn/detail?title=%E4%B8%AD%E5%8D%8E%E4%BA%BA%E6%B0%91%E5%85%B1%E5%92%8C%E5%9B%BD%E5%8A%B3%E5%8A%A8%E4%BA%89%E8%AE%AE%E8%B0%83%E8%A7%A3%E4%BB%B2%E8%A3%81%E6%B3%95&id=2c909fdd678bf17901678bf64f28039d",
        "《劳动争议调解仲裁法》第二十七条；双倍工资争议适用该时效",
    ),
    (
        "medical_period_rule",
        "医疗期为三个月到二十四个月，按实际工作年限和在本单位工作年限确定",
        "https://www.gov.cn/zhengce/2022-08/31/content_5711269.htm",
        "《企业职工患病或非因工负伤医疗期规定》第三条；国家统一口径",
    ),
]

P2_UNKNOWN = [
    (
        "unemployment_benefit",
        "本轮未逐省核验失业金标准；需查省人社厅/社保局最新失业保险待遇文件",
    ),
    (
        "work_injury_local_subsidy",
        "本轮未逐省核验一次性工伤医疗补助金/就业补助金标准；国家统一伤残补助系数不按省重复",
    ),
]


def read_rows() -> list[Row]:
    with SEED.open(encoding="utf-8-sig", newline="") as handle:
        return [
            Row(**{column: (record.get(column) or "").strip() for column in COLUMNS})
            for record in csv.DictReader(handle)
        ]


def main() -> None:
    rows = read_rows()
    existing = {(row.province, row.param): row for row in rows}

    for param, value, url, note in NATIONAL_DEFAULTS:
        key = ("全国", param)
        if key not in existing:
            rows.append(
                Row("全国", param, value, "text", "unknown", url, TODAY, note)
            )

    for province in PROVINCES:
        key = (province, "average_social_wage_annual")
        if key not in existing:
            rows.append(
                Row(
                    province,
                    "average_social_wage_annual",
                    "unknown",
                    "CNY/year",
                    "unknown",
                    HOME[province],
                    TODAY,
                    "2025年全口径数据未逐省核验；请以省人社厅2026年社保缴费基数通知为准",
                )
            )
        for param, note in P2_UNKNOWN:
            key = (province, param)
            if key not in existing:
                rows.append(
                    Row(
                        province,
                        param,
                        "unknown",
                        "text",
                        "unknown",
                        HOME[province],
                        TODAY,
                        note,
                    )
                )

    ordered = sorted_rows(rows)
    with SEED.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(row.as_dict() for row in ordered)
    print(f"补齐后共 {len(ordered)} 行")


if __name__ == "__main__":
    main()
