"""法条检索：把 corpus/ 下的 Markdown 法条解析成「条文」，并提供精确读取和关键词检索。

这一层不调用 LLM。它是引用校验的地基：
- read_article：按「法规名 + 第 X 条」精确取原文；
- search_law：按关键词找候选条文（先做可解释的关键词基线，后面再换 BM25/向量）。
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import json
from pathlib import Path
import re

from . import bm25
from . import jurisdiction as jurisdiction_mod
from .rewrite import rewrite_variants

# retrieval.py 在 mini-harness/mini_harness/ 下
# parents[0]=mini_harness, [1]=mini-harness
ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / "corpus"
INDEX_PATH = CORPUS / "index" / "articles.jsonl"
VECTORS_PATH = CORPUS / "index" / "embeddings.npy"
CANDIDATES = 50  # 混合检索时每一路先取多少条候选

# 匹配 Markdown 里的条文标题，例如：## 第十九条
ARTICLE_HEADING = re.compile(r"^##\s+(第[一二三四五六七八九十百千零〇两]+条)\s*$")
# 匹配 Markdown 的一级标题，例如：# 中华人民共和国劳动合同法（节选）
LAW_TITLE = re.compile(r"^#\s+(.+)$")

_DIGITS = {
    "零": 0,
    "〇": 0,
    "一": 1,
    "二": 2,
    "两": 2,
    "三": 3,
    "四": 4,
    "五": 5,
    "六": 6,
    "七": 7,
    "八": 8,
    "九": 9,
}
_UNITS = {"十": 10, "百": 100, "千": 1000}


class ArticleNotFound(LookupError):
    """找不到指定法规或条文。"""


@dataclass(frozen=True)
class Article:
    """一条法条。frozen=True 表示创建后不可改，避免检索结果被意外修改。"""

    law_name: str
    article_no: str
    article_num: int
    text: str
    source_path: Path
    law_id: str = ""
    source_url: str = ""
    effective_date: str = ""
    paragraphs: tuple[str, ...] = ()
    scope: str = "全国"


def infer_scope(source_path: Path, declared: str = "") -> str:
    """推断条文地域：frontmatter 的 scope 优先，其次看 corpus/local/<省>/ 路径。"""
    if declared.strip():
        return declared.strip()

    parts = Path(source_path).parts
    if "local" in parts:
        index = parts.index("local")
        if index + 1 < len(parts):
            return parts[index + 1]
    return "全国"


def chinese_to_int(value: str) -> int:
    """把「第十九条」这类中文条号转成整数 19。

    只处理 0–9999 的常见条号；调用方传阿拉伯数字时请用 parse_article_no。
    """
    text = value.strip().removeprefix("第").removesuffix("条")
    if not text:
        raise ValueError("条号为空")

    total = 0
    current = 0
    for char in text:
        if char in _DIGITS:
            current = _DIGITS[char]
        elif char in _UNITS:
            unit = _UNITS[char]
            if current == 0:
                current = 1
            total += current * unit
            current = 0
        else:
            raise ValueError(f"无法解析条号：{value}")
    return total + current


def parse_article_no(value: str) -> int:
    """兼容「第十九条」「十九」「19」三种写法。"""
    text = value.strip().removeprefix("第").removesuffix("条")
    if text.isdigit():
        return int(text)
    return chinese_to_int(text)


def normalize_law_name(name: str) -> str:
    """把「中华人民共和国劳动合同法（节选）」规范成「劳动合同法」。

    去掉国家前缀和非条号性的括号说明；但保留「（一）」「（二）」这类
    中文数字括号，否则司法解释（一）和（二）会撞成同一个名字。
    """
    result = name.strip().removeprefix("中华人民共和国")

    def repl(match: re.Match[str]) -> str:
        inner = match.group(1).strip()
        if re.fullmatch(r"[一二三四五六七八九十百零〇]+", inner):
            return match.group(0)
        return ""

    result = re.sub(r"[（(]([^）)]*)[）)]", repl, result)
    return result.strip()


def parse_frontmatter(lines: list[str]) -> tuple[dict[str, str], list[str]]:
    """解析文件头部的 `---` 元数据块；没有则返回空字典和原始行。"""
    if not lines or lines[0].strip() != "---":
        return {}, lines

    meta: dict[str, str] = {}
    for index in range(1, len(lines)):
        line = lines[index].strip()
        if line == "---":
            return meta, lines[index + 1 :]
        if ":" in line:
            key, _, value = line.partition(":")
            meta[key.strip()] = value.strip()
    return {}, lines


def parse_law_file(path: Path) -> list[Article]:
    """把一个 Markdown 法条文件解析成 Article 列表。"""
    lines = path.read_text(encoding="utf-8").splitlines()
    meta, lines = parse_frontmatter(lines)

    # short_name 是语料的规范名（可区分「解释（一）」「解释（二）」）；
    # 没有时才回退到一级标题。
    title = meta.get("short_name") or meta.get("law_name") or path.stem
    if not meta.get("short_name"):
        for line in lines:
            match = LAW_TITLE.match(line.strip())
            if match:
                title = match.group(1).strip()
                break
    law_name = normalize_law_name(title)

    articles: list[Article] = []
    current_no: str | None = None
    current_lines: list[str] = []

    def flush() -> None:
        if current_no is None:
            return
        text = "\n".join(current_lines).strip()
        paragraphs = tuple(p.strip() for p in text.split("\n\n") if p.strip())
        articles.append(
            Article(
                law_name=law_name,
                article_no=current_no,
                article_num=chinese_to_int(current_no),
                text=text,
                source_path=path,
                law_id=meta.get("law_id", ""),
                source_url=meta.get("source_url", ""),
                effective_date=meta.get("effective", ""),
                paragraphs=paragraphs,
                scope=meta.get("scope", "") or infer_scope(path),
            )
        )

    for line in lines:
        match = ARTICLE_HEADING.match(line.strip())
        if match:
            flush()
            current_no = match.group(1)
            current_lines = []
        elif current_no is not None:
            current_lines.append(line)

    flush()
    return articles


def _load_prebuilt_index() -> tuple[Article, ...] | None:
    """读取 scripts/build_index.py 生成的索引；缺失或过期时返回 None。"""
    if not INDEX_PATH.exists():
        return None

    newest_corpus = max(
        (path.stat().st_mtime for path in CORPUS.rglob("*.md") if "index" not in path.parts),
        default=0.0,
    )
    if INDEX_PATH.stat().st_mtime < newest_corpus:
        return None

    articles: list[Article] = []
    with INDEX_PATH.open(encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            record = json.loads(line)
            text = record["text"]
            articles.append(
                Article(
                    law_name=record["law_name"],
                    article_no=record["article_no"],
                    article_num=record["article_num"],
                    text=text,
                    source_path=ROOT / record["source_path"],
                    law_id=record.get("law_id", ""),
                    source_url=record.get("source_url", ""),
                    effective_date=record.get("effective_date", ""),
                    paragraphs=tuple(p.strip() for p in text.split("\n\n") if p.strip()),
                    scope=record.get("scope", "")
                    or infer_scope(ROOT / record["source_path"]),
                )
            )
    return tuple(articles)


@lru_cache(maxsize=1)
def load_articles() -> tuple[Article, ...]:
    """优先读预建索引；没有或过期时扫描 corpus/ 下所有 .md 现解析。"""
    prebuilt = _load_prebuilt_index()
    if prebuilt is not None:
        return prebuilt

    articles: list[Article] = []
    for path in sorted(CORPUS.rglob("*.md")):
        if "index" in path.parts:
            continue
        articles.extend(parse_law_file(path))
    return tuple(articles)


def read_article(law_name: str, article_no: str) -> Article:
    """按法规名 + 条号精确读取一条法条。

    注意：这里不是按用户给的路径读文件，而是在已解析的条文里查找。
    所以模型传 ../.env 之类的字符串只会「找不到」，不会读到文件。
    """
    target_law = normalize_law_name(law_name)
    target_no = parse_article_no(article_no)

    for article in load_articles():
        if article.law_name == target_law and article.article_num == target_no:
            return article

    raise ArticleNotFound(
        f"未找到《{target_law}》第 {target_no} 条；"
        f"当前语料包含：{sorted({a.law_name for a in load_articles()})}"
    )


def query_terms(query: str) -> list[str]:
    """把查询切成可匹配的片段：中文按 2 字滑窗，英文/数字按整词。"""
    # 去重但保持顺序，避免同一个词重复加分
    return list(dict.fromkeys(bm25.tokenize(query)))


def _score(article: Article, terms: list[str], raw_query: str) -> float:
    """最简单的关键词打分：命中一次加 1 分，重复命中递减；整句命中额外加分。"""
    text = f"{article.law_name}\n{article.text}".lower()
    score = 0.0
    for term in terms:
        count = text.count(term)
        if count:
            score += 1.0 + (count - 1) * 0.2
    if raw_query.strip() and raw_query.strip().lower() in text:
        score += 3.0
    return score


@lru_cache(maxsize=1)
def bm25_index() -> bm25.BM25:
    """用全量条文正文建一次 BM25 索引；语料变化后需重启进程或清缓存。"""
    return bm25.BM25([article.text for article in load_articles()])


@lru_cache(maxsize=1)
def vector_index():
    """读取预计算的条文向量；缺失、条数对不上或过期时返回 None。"""
    if not VECTORS_PATH.exists():
        return None

    import numpy as np

    from .embeddings import signature

    vectors = np.load(VECTORS_PATH)
    if vectors.shape[0] != len(load_articles()):
        return None

    meta_path = VECTORS_PATH.with_name("embeddings.meta.json")
    if not meta_path.exists():
        return None
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    if meta.get("signature") != signature():
        return None  # 换了 embedding 后端/模型，必须重建

    newest_corpus = max(
        (path.stat().st_mtime for path in CORPUS.rglob("*.md") if "index" not in path.parts),
        default=0.0,
    )
    if VECTORS_PATH.stat().st_mtime < newest_corpus:
        return None
    return vectors


def rrf_fuse(rankings: list[list[int]], k: int = 60) -> list[tuple[int, float]]:
    """倒数排名融合（RRF）：在每一路里排得越前，加的分越多。"""
    fused: dict[int, float] = {}
    for ranking in rankings:
        for rank, index in enumerate(ranking):
            fused[index] = fused.get(index, 0.0) + 1.0 / (k + rank + 1)
    return sorted(fused.items(), key=lambda item: (-item[1], item[0]))


def _ranked_indices(scores, limit: int = CANDIDATES) -> list[int]:
    pairs = sorted(enumerate(scores), key=lambda item: (-item[1], item[0]))
    return [index for index, score in pairs[:limit] if score > 0]


def _mask_scores(
    scores: list[float],
    articles: tuple[Article, ...] | list[Article],
    scopes: frozenset[str],
) -> list[float]:
    """把不在允许地域内的条文分数置 0；保持长度和下标不变。"""
    return [
        score if article.scope in scopes else 0.0
        for score, article in zip(scores, articles)
    ]


def _method_scores(
    query: str,
    method: str,
    scopes: frozenset[str] | None = None,
) -> list[float]:
    """按方法给全部条文打分；长度与 load_articles() 一一对应。"""
    articles = load_articles()

    if method == "bm25":
        scores = bm25_index().scores(query)
    elif method in ("vector", "hybrid"):
        vectors = vector_index()
        if vectors is None:
            raise RuntimeError(
                "向量索引不存在或已过期，请先运行：python scripts/build_embeddings.py"
            )
        from .embeddings import embed_one

        similarity = (vectors @ embed_one(query)).tolist()
        if method == "vector":
            scores = similarity
        else:
            fused = rrf_fuse(
                [_ranked_indices(bm25_index().scores(query)), _ranked_indices(similarity)]
            )
            scores = [0.0] * len(articles)
            for index, score in fused:
                scores[index] = score
    else:
        terms = query_terms(query)
        scores = [_score(article, terms, query) for article in articles]

    if scopes is None:
        return scores
    return _mask_scores(scores, articles, scopes)


def _allowed_scopes(
    jurisdiction_name: str | None,
) -> tuple[frozenset[str], str | None, tuple[str, ...], str]:
    """返回 (允许的 scope 集合, 规范地区, 展示用 scope 元组, 降级说明)。

    没传地区时只查全国法；传了但解析不了也退回全国法，不猜。
    """
    national = jurisdiction_mod.NATIONAL
    if jurisdiction_name is None:
        return frozenset({national}), None, (national,), ""

    resolved = jurisdiction_mod.resolve(jurisdiction_name)
    if resolved is None:
        return (
            frozenset({national}),
            None,
            (national,),
            jurisdiction_mod.fallback_note(None),
        )

    if resolved == national:
        return (
            frozenset({national}),
            national,
            (national,),
            jurisdiction_mod.fallback_note(national),
        )

    coverage = jurisdiction_mod.coverage(resolved)
    if coverage is not None and coverage.has_local_docs:
        scopes = (national, resolved)
        return frozenset(scopes), resolved, scopes, jurisdiction_mod.fallback_note(resolved)

    return (
        frozenset({national}),
        resolved,
        (national,),
        jurisdiction_mod.fallback_note(resolved),
    )


@dataclass(frozen=True)
class SearchOutcome:
    """带地域元信息的检索结果；给工具层用，eval 仍可直接用 search_law。"""

    results: tuple[tuple[Article, float], ...]
    resolved: str | None
    scopes: tuple[str, ...]
    note: str


def search_law(
    query: str,
    top_k: int = 5,
    method: str = "2gram",
    rewrite: bool = False,
    jurisdiction: str | None = None,
) -> list[tuple[Article, float]]:
    """检索条文。method: 2gram / bm25 / vector / hybrid；rewrite 开启查询改写。

    jurisdiction 传省或城市（如 江苏/苏州）；不传时只查全国法。
    """
    if not query.strip():
        return []

    articles = load_articles()
    scopes, _resolved, _scope_names, _note = _allowed_scopes(jurisdiction)
    variants = rewrite_variants(query) if rewrite else [query]

    if len(variants) == 1:
        scores = _method_scores(query, method, scopes)
        ranked = _ranked_indices(scores)
        return [(articles[index], scores[index]) for index in ranked[:top_k]]

    rankings = [
        _ranked_indices(_method_scores(variant, method, scopes))
        for variant in variants
    ]
    fused = rrf_fuse(rankings)
    return [(articles[index], score) for index, score in fused[:top_k]]


def search_law_with_meta(
    query: str,
    top_k: int = 5,
    method: str = "2gram",
    rewrite: bool = False,
    jurisdiction: str | None = None,
) -> SearchOutcome:
    """search_law 的带元信息版本：工具层用它把“地方细则未收录”传给模型。"""
    _scopes, resolved, scope_names, note = _allowed_scopes(jurisdiction)
    results = search_law(
        query,
        top_k=top_k,
        method=method,
        rewrite=rewrite,
        jurisdiction=jurisdiction,
    )
    return SearchOutcome(
        results=tuple(results),
        resolved=resolved,
        scopes=scope_names,
        note=note,
    )
