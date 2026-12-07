"""引用审计 v1：抽引用 → 查存在性 → 比引文 → 可选 judge → 门禁。

设计原则：
- 存在性和引文匹配是确定性的，离线可测；
- 支撑性（claim 是否被条文支持）规则判断不了，没 judge 时标 uncertain，不假装；
- 顶层不 import llm：llm.py 在缺少 MODEL_ID 时会抛异常，judge 必须懒加载。
"""

from __future__ import annotations

from dataclasses import dataclass
from difflib import SequenceMatcher
import json
import re
from typing import Callable, Literal

from . import retrieval
from .retrieval import Article, ArticleNotFound

_NUM = r"[0-9０-９一二三四五六七八九十百千零〇两]+"
CITATION_RE = re.compile(
    rf"《(?P<law>[^》\n]{{2,40}})》\s*第\s*(?P<article>{_NUM})\s*条"
    rf"(?:\s*第\s*(?P<paragraph>{_NUM})\s*款)?"
)
_CLAIM_RE = re.compile(r"[^。！？!?；;\n]+[。！？!?；;\n]?")
_QUOTE_STRIP = re.compile(r"[\s，。；：、（）()“”\"'‘’《》!?！？,;:·\-—]")
_SUPPORT_VALUES = {"supported", "unsupported", "uncertain"}

QuoteMatch = Literal["exact", "normalized", "none", "not_provided"]
Support = Literal["supported", "unsupported", "uncertain"]
Gate = Literal["pass", "degrade", "block"]


@dataclass(frozen=True)
class Citation:
    raw: str
    law_name: str
    article_no: str
    article_num: int | None
    paragraph: int | None
    quote: str
    start: int
    end: int


@dataclass(frozen=True)
class CitationCheck:
    citation: Citation
    exists: bool
    article: Article | None
    quote_match: QuoteMatch
    issues: tuple[str, ...]


@dataclass(frozen=True)
class ClaimAudit:
    claim: str
    start: int
    citations: tuple[CitationCheck, ...]
    support: Support
    reasons: tuple[str, ...]


@dataclass(frozen=True)
class AuditResult:
    claims: tuple[ClaimAudit, ...]
    gate: Gate


def _parse_number(value: str | None) -> int | None:
    if not value:
        return None
    try:
        return retrieval.parse_article_no(value)
    except ValueError:
        return None


def _quote_after(text: str, end: int) -> str:
    """同一句内、引用后 80 字内若紧跟一句引文，返回引文内容。"""
    tail = text[end : end + 80]
    tail = re.split(r"[。！？；\n]", tail, maxsplit=1)[0]
    match = re.search(r"[“\"]([^”\"\n]{2,300})[”\"]", tail)
    return match.group(1).strip() if match else ""


def extract_citations(text: str) -> tuple[Citation, ...]:
    """抽取《法规》第X条[第X款]；不判断是否存在。"""
    citations: list[Citation] = []
    for match in CITATION_RE.finditer(text):
        article_token = match.group("article")
        citations.append(
            Citation(
                raw=match.group(0),
                law_name=retrieval.normalize_law_name(match.group("law")),
                article_no=f"第{article_token}条",
                article_num=_parse_number(article_token),
                paragraph=_parse_number(match.group("paragraph")),
                quote=_quote_after(text, match.end()),
                start=match.start(),
                end=match.end(),
            )
        )
    return tuple(citations)


def _claims_with_offsets(text: str) -> list[tuple[str, int]]:
    claims: list[tuple[str, int]] = []
    for match in _CLAIM_RE.finditer(text):
        raw = match.group(0)
        claim = raw.strip()
        if not claim:
            continue
        leading = len(raw) - len(raw.lstrip())
        claims.append((claim, match.start() + leading))
    return claims


def extract_claims(text: str) -> tuple[str, ...]:
    """按中文句号/分号/问号/感叹号/换行切句；只保留非空句。"""
    return tuple(claim for claim, _start in _claims_with_offsets(text))


def _normalize_quote(text: str) -> str:
    return _QUOTE_STRIP.sub("", text)


def _quote_match(quote: str, article_text: str) -> QuoteMatch:
    if not quote.strip():
        return "not_provided"

    normalized_quote = _normalize_quote(quote)
    normalized_article = _normalize_quote(article_text)
    if not normalized_quote:
        return "not_provided"
    if normalized_quote in normalized_article:
        return "exact"

    # 近似匹配：统计引文里被原文匹配到的字符占比（允许一两处错字）。
    matcher = SequenceMatcher(None, normalized_quote, normalized_article)
    matched = sum(block.size for block in matcher.get_matching_blocks())
    if matched / len(normalized_quote) >= 0.85:
        return "normalized"
    return "none"


def check_citation(citation: Citation) -> CitationCheck:
    """查条文是否存在，并在给了引文时做原文匹配。"""
    if citation.article_num is None:
        return CitationCheck(
            citation=citation,
            exists=False,
            article=None,
            quote_match="not_provided",
            issues=("无法解析条号",),
        )

    try:
        article = retrieval.read_article(citation.law_name, citation.article_no)
    except (ArticleNotFound, ValueError):
        return CitationCheck(
            citation=citation,
            exists=False,
            article=None,
            quote_match="not_provided",
            issues=("语料中不存在该条文",),
        )

    issues: list[str] = []
    if citation.paragraph is not None:
        paragraph_count = len(article.paragraphs)
        if citation.paragraph < 1 or citation.paragraph > paragraph_count:
            issues.append(f"该条只有 {paragraph_count} 款")

    quote_match = _quote_match(citation.quote, article.text)
    if quote_match == "none":
        issues.append("引文未在条文原文中找到")

    return CitationCheck(
        citation=citation,
        exists=True,
        article=article,
        quote_match=quote_match,
        issues=tuple(issues),
    )


def audit_text(
    text: str,
    judge: Callable[[str, tuple[CitationCheck, ...]], str] | None = None,
) -> AuditResult:
    """审计一段答案。只审计“含至少一个引用”的句子。"""
    claims: list[ClaimAudit] = []

    for claim, start in _claims_with_offsets(text):
        citations = extract_citations(claim)
        if not citations:
            continue

        checks = tuple(check_citation(citation) for citation in citations)
        missing = any(not check.exists for check in checks)
        bad_quote = any(check.quote_match == "none" for check in checks)

        if missing:
            support: Support = "unsupported"
            reasons = ("存在语料中找不到的引用",)
        elif bad_quote:
            support = "unsupported"
            reasons = ("引文与条文原文不匹配",)
        elif judge is not None:
            verdict = judge(claim, checks)
            support = verdict if verdict in _SUPPORT_VALUES else "uncertain"
            reasons = (f"judge: {support}",)
        else:
            support = "uncertain"
            reasons = ("引用真实存在，但规则无法判断是否支持该结论",)

        claims.append(
            ClaimAudit(
                claim=claim,
                start=start,
                citations=checks,
                support=support,
                reasons=reasons,
            )
        )

    if not claims:
        return AuditResult(claims=(), gate="degrade")
    if any(
        not check.exists
        for claim in claims
        for check in claim.citations
    ):
        gate: Gate = "block"
    elif all(claim.support == "supported" for claim in claims):
        gate = "pass"
    else:
        gate = "degrade"
    return AuditResult(claims=tuple(claims), gate=gate)


def _audit_footer(result: AuditResult) -> list[str]:
    if not result.claims:
        return ["【引用审计】全文未发现可核验引用。"]

    lines: list[str] = []
    for claim in result.claims:
        if claim.support == "supported":
            continue
        lines.append(f"- {claim.claim[:100]}")
        for check in claim.citations:
            if not check.exists:
                lines.append(
                    f"  · 语料中找不到《{check.citation.law_name}》"
                    f"{check.citation.article_no}"
                )
            elif check.quote_match == "none":
                lines.append("  · 引文与条文原文不匹配")
            for issue in check.issues:
                if issue not in ("语料中不存在该条文", "引文未在条文原文中找到"):
                    lines.append(f"  · {issue}")
        for reason in claim.reasons:
            lines.append(f"  · {reason}")
    return lines


def apply_gate(answer: str, result: AuditResult) -> str:
    """按审计结果降级：缺失引用就地标注；不通过时加前缀和审计说明。"""
    text = answer

    if result.gate == "block":
        replacements: set[tuple[int, int, str]] = set()
        for claim in result.claims:
            for check in claim.citations:
                if not check.exists:
                    replacements.add(
                        (
                            claim.start + check.citation.start,
                            claim.start + check.citation.end,
                            check.citation.raw,
                        )
                    )
        for start, end, raw in sorted(replacements, reverse=True):
            text = text[:start] + f"{raw}（未在语料中核实）" + text[end:]
        text = "【未通过引用校验】\n" + text

    if result.gate != "pass":
        footer = ["", "【引用审计】"]
        footer.extend(_audit_footer(result))

        if "法律信息仅供参考" not in text:
            footer.append("法律信息仅供参考，不构成法律意见。")
        text = text.rstrip() + "\n" + "\n".join(footer)

    if "法律信息仅供参考" not in text:
        text = text.rstrip() + "\n\n法律信息仅供参考，不构成法律意见。"

    return text


def parse_verdict(raw: str) -> tuple[str, str]:
    """从 judge 输出里解析 {"verdict": ..., "reason": ...}。"""
    match = re.search(r"\{.*?\}", raw, re.S)
    if not match:
        return "uncertain", "judge 输出不是 JSON"

    try:
        data = json.loads(match.group(0))
    except json.JSONDecodeError:
        return "uncertain", "judge 输出不是合法 JSON"

    verdict = str(data.get("verdict", "")).strip().lower()
    reason = str(data.get("reason", "")).strip()
    if verdict not in _SUPPORT_VALUES:
        return "uncertain", reason or "judge 返回未知判定"
    return verdict, reason


def make_llm_judge(
    chat: Callable[[list, str], str] | None = None,
) -> Callable[[str, tuple[CitationCheck, ...]], str]:
    """构造一个 judge：输入 claim + 已核实的引用，输出 support 判定。

    chat 参数用于测试注入；不传时才懒加载 llm，避免无 key 环境 import 失败。
    """
    judge_chat = chat

    def judge(claim: str, checks: tuple[CitationCheck, ...]) -> str:
        nonlocal judge_chat
        if judge_chat is None:
            from . import llm

            def _chat(messages: list, system: str) -> str:
                response = llm.chat(
                    messages,
                    system=system,
                    temperature=0.0,
                    max_tokens=300,
                )
                return llm.text_of(response)

            judge_chat = _chat

        sources = "\n\n".join(
            f"《{check.citation.law_name}》{check.citation.article_no}：{check.article.text}"
            for check in checks
            if check.article is not None
        )
        prompt = (
            "判断下面的结论是否被引用的法条原文支持。只输出 JSON："
            '{"verdict":"supported|unsupported|uncertain","reason":"一句话"}。\n\n'
            f"结论：{claim}\n\n引用条文：\n{sources}"
        )
        raw = judge_chat(
            [{"role": "user", "content": prompt}],
            "你是严格的法律引用校验器，只判断条文是否支持结论，不补充新法条。",
        )
        verdict, _reason = parse_verdict(raw)
        return verdict

    return judge
