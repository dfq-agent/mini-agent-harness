"""国家法律法规数据库（flk.npc.gov.cn）新版接口客户端。

只取元数据和条号树，不取正文：
- 元数据用于确认「现行有效」与公布/施行日期；
- 条号树用于给出 expected_article_count，和官方 HTML 正文交叉核对。
"""

from __future__ import annotations

import json
import re
from urllib.parse import quote
from urllib.request import Request, urlopen

try:  # 作为包导入（tests / scripts.xxx）
    from .lawlib import cn_to_int
except ImportError:  # 直接运行脚本
    from lawlib import cn_to_int

BASE = "https://flk.npc.gov.cn"
LIST_URL = f"{BASE}/law-search/search/list"
DETAIL_URL = f"{BASE}/law-search/search/flfgDetails"
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
)
ARTICLE_TITLE = re.compile(r"^第[0-9〇零一二三四五六七八九十百千两]+条$")
TAG_RE = re.compile(r"<[^>]+>")


def _request(url: str, data: bytes | None = None) -> dict:
    headers = {"User-Agent": UA, "Accept": "application/json"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    request = Request(url, data=data, headers=headers)
    with urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def clean_title(title: str) -> str:
    return re.sub(r"\s+", "", TAG_RE.sub("", title or ""))


def search_laws(keyword: str, page_size: int = 50) -> list[dict]:
    body = {
        "searchRange": 1,
        "sxrq": [],
        "gbrq": [],
        "sxx": [],
        "searchType": 2,
        "xgzlSearch": False,
        "searchContent": keyword,
        "pageNum": 1,
        "pageSize": page_size,
    }
    payload = _request(LIST_URL, json.dumps(body, ensure_ascii=False).encode("utf-8"))
    return payload.get("rows") or []


def find_current_law(title: str) -> dict | None:
    """按标题找现行有效（sxx=3）的最新版本；找不到返回 None。"""
    variants = [title, title.removeprefix("中华人民共和国")]
    for keyword in dict.fromkeys(variants):
        rows = search_laws(keyword)
        exact = [
            row
            for row in rows
            if clean_title(row.get("title", "")) in {title, keyword}
        ]
        current = [row for row in exact if row.get("sxx") == 3]
        if current:
            return max(current, key=lambda row: row.get("gbrq") or "")
    return None


def law_details(bbbs: str) -> dict:
    payload = _request(f"{DETAIL_URL}?bbbs={quote(bbbs)}")
    return payload.get("data") or {}


def article_numbers_from_tree(details: dict) -> list[int]:
    numbers: list[int] = []
    root = (details.get("content") or {})

    def walk(node: dict) -> None:
        title = (node.get("title") or "").strip()
        if ARTICLE_TITLE.fullmatch(title):
            numbers.append(cn_to_int(title[1:-1]))
        for child in node.get("children") or []:
            walk(child)

    walk(root)
    return sorted(set(numbers))


def count_articles_from_tree(details: dict) -> tuple[int, list[int]]:
    numbers = article_numbers_from_tree(details)
    if not numbers:
        return 0, []
    expected = list(range(1, max(numbers) + 1))
    missing = [n for n in expected if n not in numbers]
    if missing:
        return max(numbers), missing
    return max(numbers), []


def official_detail_url(bbbs: str, title: str) -> str:
    return f"{BASE}/detail?title={quote(clean_title(title))}&id={quote(bbbs)}"
