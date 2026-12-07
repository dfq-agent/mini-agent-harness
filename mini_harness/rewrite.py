"""查询改写：把口语说法换成法条里的法定表述，再送去检索。

为什么需要：关键词和向量都受"说法的距离"影响。用户说"公司不给钱"，
法条写"拖欠劳动报酬"，字面不重合、语义也不够近，单靠检索救不回来。

当前用规则词表（可控、零成本、可解释）；LLM 改写作为 P1，思路相同：
改写必须保留原查询作为一路，避免改错把正确结果弄丢。
"""

from __future__ import annotations

# 越长的说法放前面，避免 "不给钱" 被 "给钱" 之类的短词先替换掉
SYNONYMS: dict[str, str] = {
    "不给钱": "拖欠劳动报酬",
    "不发工资": "拖欠劳动报酬",
    "拖欠工资": "拖欠劳动报酬",
    "拖工资": "拖欠劳动报酬",
    "工资没发": "拖欠劳动报酬",
    "扣工资": "克扣工资",
    "炒鱿鱼": "解除劳动合同",
    "让我走人": "解除劳动合同",
    "被开除": "解除劳动合同",
    "开除": "解除劳动合同",
    "辞退": "解除劳动合同",
    "被开了": "解除劳动合同",
    "把我开了": "解除劳动合同",
    "没签合同": "未订立书面劳动合同",
    "不签合同": "未订立书面劳动合同",
    "没签劳动合同": "未订立书面劳动合同",
    "加班费": "延长工作时间工资报酬",
    "社保": "社会保险",
    "五险一金": "社会保险",
    "赔钱": "赔偿金",
    "赔偿": "赔偿金",
    "产假": "产假",
    "竞业": "竞业限制",
    "工伤": "工伤",
}

_ORDERED = sorted(SYNONYMS, key=len, reverse=True)


def rewrite(query: str) -> str:
    """把口语词替换成法定表述；没有命中词表时原样返回。"""
    result = query
    for word in _ORDERED:
        if word in result:
            result = result.replace(word, SYNONYMS[word])
    return result


def rewrite_variants(query: str) -> list[str]:
    """返回 [原查询, 改写后查询]，去重保序；供多路检索融合使用。"""
    variants = [query]
    changed = rewrite(query)
    if changed != query:
        variants.append(changed)
    return variants
