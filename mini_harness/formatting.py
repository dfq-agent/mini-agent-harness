"""格式化工具：把结构化数据转成人和面试官都能读的字符串。"""

from __future__ import annotations


def format_citation(law_name: str, article_no: str, quote: str = "") -> str:
    """返回《法规名》条号：引文；没有引文时只返回法规名 + 条号。"""
    head = f"《{law_name}》{article_no}"
    return f"{head}：{quote}" if quote else head
