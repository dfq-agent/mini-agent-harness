"""search_law：按关键词找法条候选，返回 JSON。"""

from __future__ import annotations

import json

from .. import retrieval

SCHEMA = {
    "name": "search_law",
    "description": (
        "按关键词在 corpus/ 法规中检索条文，返回对象：results 是候选（法规名、条号、"
        "正文片段、来源、scope），jurisdiction 是识别出的省份，note 是地域覆盖说明。"
        "返回的是片段，不是全文；在回答或引用某一条之前，必须调用 read_article 读取全文。"
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "关键词，例如：试用期 多久"},
            "top_k": {
                "type": "integer",
                "minimum": 1,
                "maximum": 10,
                "default": 5,
            },
            "method": {
                "type": "string",
                "enum": ["2gram", "bm25", "vector", "hybrid"],
                "default": "bm25",
                "description": "检索方法；bm25 零依赖且稳定，hybrid 融合向量后对口语化说法更稳。",
            },
            "rewrite": {
                "type": "boolean",
                "default": True,
                "description": "是否把口语说法改写成法定表述后再检索。",
            },
            "jurisdiction": {
                "type": "string",
                "description": "省份或城市，例如 江苏/苏州；不传只查全国法。",
            },
        },
        "required": ["query"],
    },
}


def run(
    query: str,
    top_k: int = 5,
    method: str = "bm25",
    rewrite: bool = True,
    jurisdiction: str | None = None,
) -> str:
    """返回候选条文对象；没有命中返回空 results；出错返回 Error 字符串。"""
    try:
        top_k = int(top_k)
        if top_k < 1:
            return "Error: top_k 必须 >= 1"
        outcome = retrieval.search_law_with_meta(
            query,
            top_k=top_k,
            method=method,
            rewrite=rewrite,
            jurisdiction=jurisdiction,
        )
    except Exception as exc:
        return f"Error: {exc}"

    payload = {
        "results": [
            {
                "law_name": article.law_name,
                "article_no": article.article_no,
                "article_num": article.article_num,
                "text": article.text[:300],
                "source_path": str(article.source_path),
                "scope": article.scope,
                "score": round(score, 3),
            }
            for article, score in outcome.results
        ],
        "jurisdiction": outcome.resolved,
        "scopes": list(outcome.scopes),
        "note": outcome.note,
    }
    return json.dumps(payload, ensure_ascii=False)
