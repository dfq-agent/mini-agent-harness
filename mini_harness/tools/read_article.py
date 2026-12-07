"""read_article：按法规名 + 条号精确读取条文，返回 JSON。"""

from __future__ import annotations

import json

from .. import retrieval

SCHEMA = {
    "name": "read_article",
    "description": (
        "按法规名和条号精确读取一条法条原文。"
        "法规名可用简称，例如：劳动合同法；条号例如：第十九条 或 19。"
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "law_name": {"type": "string", "description": "法规名，例如：劳动合同法"},
            "article_no": {"type": "string", "description": "条号，例如：第十九条"},
        },
        "required": ["law_name", "article_no"],
    },
}


def run(law_name: str, article_no: str) -> str:
    """返回条文 JSON；找不到/非法条号返回 Error 字符串。"""
    try:
        article = retrieval.read_article(law_name, article_no)
    except Exception as exc:
        return f"Error: {exc}"

    return json.dumps(
        {
            "law_name": article.law_name,
            "article_no": article.article_no,
            "article_num": article.article_num,
            "text": article.text,
            "paragraphs": list(article.paragraphs),
            "source_path": str(article.source_path),
            "source_url": article.source_url,
            "effective_date": article.effective_date,
            "scope": article.scope,
        },
        ensure_ascii=False,
    )
