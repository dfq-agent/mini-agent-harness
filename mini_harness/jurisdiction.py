"""地域参数：把「省/城市」解析成 31 省，并读取 data/local_params.csv。

为什么需要它：
- 国家法规则全国统一，地方差异大多只是「一个数字」不同（社平工资、最低工资、产假天数）；
- 计算器通过 jurisdiction 查这个数字，不按省复制整部法条。

读取约定：
- CSV 带 UTF-8 BOM，必须用 utf-8-sig；
- value=unknown 不抛错，返回 Param，由调用方降级并提示；
- 文件缺失时返回空表，调用方拿到 None 后写 warning，不崩溃。
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from functools import lru_cache
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
PARAMS_PATH = ROOT / "data" / "local_params.csv"
LOCAL_CORPUS = ROOT / "corpus" / "local"

NATIONAL = "全国"

# 31 个省级行政区（不含“全国”）。顺序与 scripts/local_params_lib.py 一致。
# 故意写死，不从 CSV 派生：CSV 残缺时不能悄悄改变法律地图。
PROVINCES: tuple[str, ...] = (
    "北京", "天津", "河北", "山西", "内蒙古", "辽宁", "吉林", "黑龙江",
    "上海", "江苏", "浙江", "安徽", "福建", "江西", "山东",
    "河南", "湖北", "湖南", "广东", "广西", "海南",
    "重庆", "四川", "贵州", "云南", "西藏",
    "陕西", "甘肃", "青海", "宁夏", "新疆",
)

# 常见城市 → 省。不是穷尽表；目标城市和主要省会优先。
CITY_TO_PROVINCE: dict[str, str] = {
    "苏州": "江苏", "南京": "江苏", "无锡": "江苏", "常州": "江苏",
    "南通": "江苏", "徐州": "江苏", "扬州": "江苏",
    "杭州": "浙江", "宁波": "浙江", "温州": "浙江", "嘉兴": "浙江", "绍兴": "浙江",
    "广州": "广东", "深圳": "广东", "东莞": "广东", "佛山": "广东",
    "珠海": "广东", "中山": "广东",
    "成都": "四川", "绵阳": "四川",
    "武汉": "湖北", "宜昌": "湖北",
    "长沙": "湖南",
    "西安": "陕西",
    "郑州": "河南", "洛阳": "河南",
    "济南": "山东", "青岛": "山东", "烟台": "山东",
    "合肥": "安徽",
    "福州": "福建", "厦门": "福建", "泉州": "福建",
    "南昌": "江西",
    "太原": "山西",
    "石家庄": "河北", "唐山": "河北", "保定": "河北",
    "沈阳": "辽宁", "大连": "辽宁",
    "长春": "吉林",
    "哈尔滨": "黑龙江",
    "呼和浩特": "内蒙古", "包头": "内蒙古",
    "南宁": "广西", "桂林": "广西",
    "海口": "海南", "三亚": "海南",
    "贵阳": "贵州",
    "昆明": "云南",
    "拉萨": "西藏",
    "兰州": "甘肃",
    "西宁": "青海",
    "银川": "宁夏",
    "乌鲁木齐": "新疆",
}

_SUFFIXES = (
    "特别行政区",
    "维吾尔自治区",
    "壮族自治区",
    "回族自治区",
    "自治区",
    "省",
    "市",
)
_UNKNOWN_WORDS = {"不知道", "不详", "不确定", "未知", "未提供"}
_NATIONAL_ALIASES = ("全国", "中国", "国家")


@dataclass(frozen=True)
class Param:
    """参数表的一行。"""

    province: str
    param: str
    value: str
    unit: str
    effective_from: str
    source_url: str
    verified_at: str
    note: str

    @property
    def is_unknown(self) -> bool:
        return self.value.strip().lower() == "unknown"

    @property
    def number(self) -> Decimal | None:
        """数值型参数返回 Decimal；text/unknown/无法解析返回 None。"""
        if self.is_unknown:
            return None
        value = self.value.strip().translate(
            str.maketrans("０１２３４５６７８９．，", "0123456789.,")
        )
        value = value.replace(",", "").replace(" ", "")
        if not value:
            return None
        try:
            return Decimal(value)
        except InvalidOperation:
            return None


@dataclass(frozen=True)
class Coverage:
    province: str
    params_total: int
    params_unknown: tuple[str, ...]
    local_docs: tuple[str, ...]

    @property
    def has_local_docs(self) -> bool:
        return bool(self.local_docs)


@lru_cache(maxsize=1)
def _rows() -> dict[tuple[str, str], Param]:
    """读取参数表；文件缺失时返回空表，让调用方降级。"""
    if not PARAMS_PATH.exists():
        return {}

    rows: dict[tuple[str, str], Param] = {}
    with PARAMS_PATH.open(encoding="utf-8-sig", newline="") as handle:
        for record in csv.DictReader(handle):
            province = (record.get("province") or "").strip()
            param = (record.get("param") or "").strip()
            if not province or not param:
                continue
            rows[(province, param)] = Param(
                province=province,
                param=param,
                value=(record.get("value") or "").strip(),
                unit=(record.get("unit") or "").strip(),
                effective_from=(record.get("effective_from") or "").strip(),
                source_url=(record.get("source_url") or "").strip(),
                verified_at=(record.get("verified_at") or "").strip(),
                note=(record.get("note") or "").strip(),
            )
    return rows


def clear_cache() -> None:
    """清空参数表缓存；测试或更新 CSV 后调用。"""
    _rows.cache_clear()


def _strip_suffix(text: str) -> str:
    for suffix in _SUFFIXES:
        if text.endswith(suffix) and len(text) > len(suffix):
            return text[: -len(suffix)]
    return text


def _find_matches(text: str) -> list[tuple[int, int, str]]:
    """返回 (start, end, canonical) 列表；先按位置、再按长度排序。"""
    matches: list[tuple[int, int, str]] = []

    for province in PROVINCES:
        for found in re.finditer(re.escape(province), text):
            matches.append((found.start(), found.end(), province))

    for city, province in CITY_TO_PROVINCE.items():
        for found in re.finditer(re.escape(city), text):
            matches.append((found.start(), found.end(), province))

    # 同一位置优先更长的名字；整体按 start 升序。
    matches.sort(key=lambda item: (item[0], -(item[1] - item[0])))
    return matches


def resolve(text: str | None) -> str | None:
    """把用户文本/省名/城市解析成 31 省之一，或 "全国"，或 None。

    规则：
    - 空/不知道 → None；
    - 全国/中国/国家 → "全国"；
    - 去掉省/市/自治区后缀后精确匹配；
    - 否则找文本里的省名和城市别名；出现多个不同省 → None，不猜。
    """
    if text is None:
        return None

    clean = re.sub(r"\s+", "", str(text))
    if not clean or clean in _UNKNOWN_WORDS:
        return None

    stripped = _strip_suffix(clean)
    if stripped in PROVINCES:
        return stripped
    if stripped in _NATIONAL_ALIASES:
        return NATIONAL

    # 先找省名/城市；有省名时优先于“全国”字样。
    selected: list[tuple[int, int, str]] = []
    last_end = -1
    for start, end, province in _find_matches(clean):
        if start < last_end:
            continue  # 重叠匹配：保留前面更长的那个
        selected.append((start, end, province))
        last_end = end

    provinces = {province for _, _, province in selected}
    if len(provinces) == 1:
        return provinces.pop()
    if len(provinces) > 1:
        return None  # “河南河北”这类不猜

    if any(alias in clean for alias in _NATIONAL_ALIASES):
        return NATIONAL

    return None


def get_param(province: str, param: str) -> Param | None:
    """精确查 (省, 参数)；查不到返回 None，不静默回退到别的省。"""
    canonical = resolve(province)
    if canonical is None:
        return None
    return _rows().get((canonical, param))


def minimum_wage(province: str, tier: int = 1) -> Param | None:
    """月最低工资，tier 1–4（tier1 最高）。"""
    if tier not in (1, 2, 3, 4):
        raise ValueError("tier 只允许 1–4")
    return get_param(province, f"minimum_wage_monthly_tier{tier}")


def average_social_wage_annual(province: str) -> Param | None:
    """上年度全口径社平工资（年值）。"""
    return get_param(province, "average_social_wage_annual")


def severance_cap(province: str) -> tuple[Decimal, Param] | None:
    """经济补偿 3 倍月均封顶。

    直接用 annual / 4（= 3 × annual / 12），避免先除 12 再乘 3 的舍入误差。
    江苏 100508 / 4 = 25127，精确。
    """
    param = average_social_wage_annual(province)
    if param is None or param.number is None:
        return None
    return param.number / Decimal(4), param


def coverage(province: str, *, corpus_root: Path | None = None) -> Coverage | None:
    """某省参数与地方细则的覆盖情况。"""
    canonical = resolve(province)
    if canonical is None:
        return None

    rows = [
        (key, value)
        for key, value in _rows().items()
        if key[0] == canonical
    ]
    unknown = tuple(sorted(key[1] for key, value in rows if value.is_unknown))

    root = LOCAL_CORPUS if corpus_root is None else Path(corpus_root)
    province_dir = root / canonical
    if province_dir.exists():
        local_docs = tuple(
            sorted(path.relative_to(root).as_posix() for path in province_dir.rglob("*.md"))
        )
    else:
        local_docs = ()

    return Coverage(
        province=canonical,
        params_total=len(rows),
        params_unknown=unknown,
        local_docs=local_docs,
    )


def fallback_note(province: str | None) -> str:
    """地方细则/参数缺失时，插入答案的诚实声明。"""
    canonical = resolve(province)
    if canonical is None:
        return "未能识别所在地区：本次只返回全国性法律法规；如需地方标准，请提供省份或城市。"

    if canonical == NATIONAL:
        return "本次使用全国性法律法规和全国统一口径。"

    cov = coverage(canonical)
    if cov is None or not cov.params_total:
        return (
            f"参数库暂未收录{canonical}的地方参数：本次只返回全国性法律法规；"
            f"{canonical}的具体标准请以当地人社部门或 12333 公布为准。"
        )

    if cov.has_local_docs:
        text = (
            f"本次检索包含全国性法律法规和{canonical}地方规定"
            f"（{len(cov.local_docs)} 篇）。"
        )
    else:
        text = (
            f"地方性法规库暂未收录{canonical}规定：本次检索只返回全国性法律法规；"
            f"{canonical}的具体标准请以当地人社部门或 12333 公布为准。"
        )

    if cov.params_unknown:
        details = []
        for name in cov.params_unknown:
            param = get_param(canonical, name)
            if param is not None and param.note:
                details.append(f"{name}（{param.note}）")
            else:
                details.append(name)
        text += f" 地方参数库：{canonical}的 {'、'.join(details)} 标记 unknown，请人工核实。"

    return text
