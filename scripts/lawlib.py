"""法规抓取/切分/校验的纯函数库（只用标准库）。

设计目标：
- 把官方 HTML 洗成「一行一段」的文本；
- 从文本里切出 `第X条`，并做 1..N 连续性、重复、冲突校验；
- 生成与现有 corpus 完全一致的 Markdown；
- 提供「正文必须逐字出现在官方文本里」的包含校验。

不负责联网；联网在 import_national_laws.py。
"""

from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
from html import unescape
from html.parser import HTMLParser
import json
from pathlib import Path
import re

CN_DIGITS = {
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
CN_UNITS = {"十": 10, "百": 100, "千": 1000}

ARTICLE_RE = re.compile(
    r"^(第[0-9〇零一二三四五六七八九十百千两]+条)(?:[\s　]*(.*))?$"
)
CHAPTER_RE = re.compile(r"^第[0-9〇零一二三四五六七八九十百千两]+[章节]")
SUPPLEMENTARY_RE = re.compile(r"^第[0-9〇零一二三四五六七八九十百千两]+条之[一二三四五六七八九十]+")
FOOTER_WORDS = (
    "附件下载", "关闭", "相关文档", "扫一扫", "责任编辑",
    "上一条", "下一条", "打印本页", "网站地图", "联系我们",
    "版权所有", "ICP备", "公网安备",
)
OFFICIAL_SUFFIXES = ("gov.cn", "npc.gov.cn", "court.gov.cn")

SKIP_TAGS = {
    "script", "style", "noscript", "nav", "header", "footer", "aside",
    "form", "iframe", "svg", "button", "select", "textarea",
}
BLOCK_TAGS = {
    "p", "div", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6",
    "section", "article", "blockquote", "pre", "br", "hr",
}
CHROME_RE = re.compile(
    r"(?:^|[-_\s])(nav|menu|breadcrumb|crumb|footer|header|sidebar|side|"
    r"share|related|recommend|print|pagination|pagenav|pager|toolbar|"
    r"copyright|qrcode|comment|search|login|banner|advert|ad)(?:$|[-_\s])",
    re.I,
)
ZERO_WIDTH = dict.fromkeys(map(ord, "​‌‍﻿"), None)


class ExtractionError(ValueError):
    """法规文本抽取失败（缺号、重复冲突、含附加条等）。"""


def decode_html(raw: bytes) -> str:
    """按 BOM / meta charset / utf-8 / gb18030 的顺序解码。"""
    for bom, encoding in (
        (b"\xef\xbb\xbf", "utf-8-sig"),
        (b"\xff\xfe", "utf-16-le"),
        (b"\xfe\xff", "utf-16-be"),
    ):
        if raw.startswith(bom):
            return raw.decode(encoding, errors="replace")

    head = raw[:4096].decode("ascii", errors="ignore")
    match = re.search(r"charset\s*=\s*[\"']?([\w-]+)", head, re.I)
    encodings = []
    if match:
        encodings.append(match.group(1).lower())
    encodings.extend(["utf-8", "gb18030"])

    for encoding in encodings:
        try:
            return raw.decode(encoding)
        except (LookupError, UnicodeDecodeError):
            continue
    return raw.decode("utf-8", errors="replace")


def normalize_ws(text: str) -> str:
    text = text.translate(ZERO_WIDTH)
    text = text.replace("\xa0", " ").replace("　", " ")
    return re.sub(r"\s+", " ", text).strip()


def normalize_for_match(text: str) -> str:
    """逐字包含校验用：只去掉空白和零宽字符，保留标点。"""
    return re.sub(r"\s+", "", text.translate(ZERO_WIDTH))


def cn_to_int(token: str) -> int:
    """把「一百零二」或「102」转成 102。"""
    value = token.strip()
    if value.isdigit():
        return int(value)

    total = current = 0
    for char in value:
        if char in CN_DIGITS:
            current = CN_DIGITS[char]
        elif char in CN_UNITS:
            total += (current or 1) * CN_UNITS[char]
            current = 0
        else:
            raise ExtractionError(f"无法解析条号：{token}")
    return total + current


def int_to_chinese(number: int) -> str:
    """1 -> 一，10 -> 十，102 -> 一百零二；用于输出中文条号。"""
    if number <= 0:
        raise ExtractionError(f"条号必须为正：{number}")
    if number < 10:
        return "零一二三四五六七八九"[number]

    digits = "零一二三四五六七八九"
    units = ["", "十", "百", "千"]
    text = ""
    pending_zero = False
    for index, char in enumerate(str(number)):
        digit = int(char)
        position = len(str(number)) - 1 - index
        if digit == 0:
            pending_zero = True
            continue
        if pending_zero and text:
            text += "零"
        pending_zero = False
        text += digits[digit] + units[position]
    if text.startswith("一十"):
        text = text[1:]
    return text


class _TextParser(HTMLParser):
    """HTML -> 行文本。跳过脚本、导航、页脚、相关推荐等非正文区域。"""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.lines: list[str] = []
        self._buffer: list[str] = []
        self._skip: list[str] = []

    @staticmethod
    def _hidden(attrs: dict[str, str]) -> bool:
        style = (attrs.get("style") or "").replace(" ", "").lower()
        if "display:none" in style or "visibility:hidden" in style:
            return True
        return (attrs.get("aria-hidden") or "").lower() == "true"

    @staticmethod
    def _chrome(attrs: dict[str, str]) -> bool:
        marker = f"{attrs.get('class', '')} {attrs.get('id', '')}"
        return bool(CHROME_RE.search(marker))

    def _is_skip(self, tag: str, attrs: dict[str, str]) -> bool:
        return tag in SKIP_TAGS or self._hidden(attrs) or self._chrome(attrs)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        mapping = {key: value or "" for key, value in attrs}
        if self._skip:
            if self._is_skip(tag, mapping):
                self._skip.append(tag)
            return
        if self._is_skip(tag, mapping):
            self._skip.append(tag)
            return
        if tag in BLOCK_TAGS:
            self._flush()
        elif tag in ("td", "th"):
            self._buffer.append(" ")

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    def handle_endtag(self, tag: str) -> None:
        if self._skip:
            if tag == self._skip[-1]:
                self._skip.pop()
            elif tag in self._skip:
                while self._skip and self._skip[-1] != tag:
                    self._skip.pop()
                if self._skip:
                    self._skip.pop()
            return
        if tag in BLOCK_TAGS:
            self._flush()

    def handle_data(self, data: str) -> None:
        if not self._skip:
            self._buffer.append(data)

    def _flush(self) -> None:
        text = normalize_ws("".join(self._buffer))
        self._buffer = []
        if text:
            self.lines.append(text)

    def close(self) -> None:
        self._flush()
        super().close()


def html_to_lines(markup: str) -> list[str]:
    parser = _TextParser()
    parser.feed(markup)
    parser.close()
    return parser.lines


@dataclass
class ArticleDraft:
    number: int
    body: str
    heading: str = ""

    def to_markdown(self) -> str:
        return f"## {self.heading or ('第' + int_to_chinese(self.number) + '条')}\n\n{self.body}".strip()


@dataclass
class ExtractionResult:
    articles: list[ArticleDraft]
    expected: int | None
    warnings: list[str] = field(default_factory=list)


def _clean_body(lines: list[str]) -> str:
    kept: list[str] = []
    for line in lines:
        if CHAPTER_RE.match(line):
            continue
        # 页脚词只过滤很短的独立行；否则「依法予以关闭」这类正文会被误删。
        if len(line) < 15 and any(word in line for word in FOOTER_WORDS):
            continue
        kept.append(line)
    return "\n\n".join(part for part in kept if part).strip()


def extract_articles(lines: list[str], expected: int | None = None) -> ExtractionResult:
    """从行文本中切出条文，并校验条号。

    expected 为空时，取「从第 1 条开始的最长连续段」作为 N；之后的多余条号
    只记 warning。expected 给定时，条号必须严格等于 1..N。
    """
    raw: list[tuple[int, list[str]]] = []
    current: int | None = None
    buffer: list[str] = []

    for line in lines:
        line = line.strip()
        if not line:
            continue
        if SUPPLEMENTARY_RE.match(line):
            raise ExtractionError(f"暂不支持附加条：{line[:30]}")

        match = ARTICLE_RE.match(line)
        if match:
            if current is not None:
                raw.append((current, buffer))
            current = cn_to_int(match.group(1)[1:-1])
            head = (match.group(2) or "").strip()
            buffer = [head] if head else []
            continue

        if current is not None:
            buffer.append(line)

    if current is not None:
        raw.append((current, buffer))

    if not raw:
        raise ExtractionError("没有切出任何条文（页面可能不是正文页或需要分页）")

    # 目录/导航造成的空条或极短条：正文为空或只有标点，直接丢弃。
    by_number: dict[int, list[str]] = {}
    for number, body_lines in raw:
        body = _clean_body(body_lines)
        if len(normalize_for_match(body)) < 2:
            continue
        by_number.setdefault(number, []).append(body)

    warnings: list[str] = []
    chosen: dict[int, str] = {}
    for number, bodies in by_number.items():
        if len(bodies) == 1:
            chosen[number] = bodies[0]
            continue
        bodies = sorted(bodies, key=len, reverse=True)
        if len(normalize_for_match(bodies[0])) >= 20 and len(normalize_for_match(bodies[1])) >= 20:
            if normalize_for_match(bodies[0]) != normalize_for_match(bodies[1]):
                raise ExtractionError(f"第{number}条出现多个不同正文，无法判断哪个是官方文本")
        chosen[number] = bodies[0]
        warnings.append(f"第{number}条重复出现，已取正文最长的一条")

    if expected is None:
        numbers = sorted(chosen)
        last = 0
        for number in range(1, max(numbers) + 1):
            if number not in chosen:
                break
            last = number
        if last == 0:
            raise ExtractionError("条号不是从第 1 条开始")
        extras = [number for number in numbers if number > last]
        if extras:
            warnings.append(f"忽略第 {last} 条之后的多余条号：{extras[:10]}")
            for number in extras:
                chosen.pop(number, None)
        expected = last
    else:
        extras = sorted(number for number in chosen if number > expected)
        if extras:
            # 相关链接里的假条号通常正文很短；若正文较长则不放过。
            long_extras = [n for n in extras if len(normalize_for_match(chosen[n])) >= 20]
            if long_extras:
                raise ExtractionError(f"出现超出期望条数的正文：{long_extras[:10]}")
            warnings.append(f"忽略超出期望条数的短条号：{extras[:10]}")
            for number in extras:
                chosen.pop(number, None)

    numbers = sorted(chosen)
    wanted = list(range(1, expected + 1))
    missing = [number for number in wanted if number not in chosen]
    extra = [number for number in numbers if number > expected]
    if missing or extra:
        raise ExtractionError(
            f"条号不连续：期望 1..{expected}，缺 {missing[:10]}，多 {extra[:10]}"
        )

    articles = [
        ArticleDraft(number=number, body=chosen[number], heading=f"第{int_to_chinese(number)}条")
        for number in wanted
    ]
    return ExtractionResult(articles=articles, expected=expected, warnings=warnings)


def verify_containment(articles: list[ArticleDraft], source_text: str) -> list[str]:
    """正文的每一行（去空白后）都必须能在官方文本里逐字找到。

    按行而不是整段比对：结构清洗可能过滤掉正文中的极短页脚行，
    整段拼接后会因为少了一行而误报。
    """
    source = normalize_for_match(source_text)
    problems: list[str] = []
    for article in articles:
        for line in article.body.splitlines():
            body = normalize_for_match(line)
            if body and body not in source:
                problems.append(
                    f"第{article.number}条有一行未在官方文本中逐字找到：{line[:30]}"
                )
    return problems


def article_digest(article: ArticleDraft) -> str:
    return hashlib.sha256(normalize_ws(article.body).encode("utf-8")).hexdigest()


def five_samples(articles: list[ArticleDraft]) -> list[dict[str, object]]:
    """固定抽 5 条（首、1/4、1/2、3/4、末），记录条号、字符数和 SHA256。"""
    if not articles:
        return []
    indices = sorted({0, len(articles) // 4, len(articles) // 2, (3 * len(articles)) // 4, len(articles) - 1})
    return [
        {
            "article_no": articles[index].heading,
            "number": articles[index].number,
            "chars": len(articles[index].body),
            "sha256": article_digest(articles[index]),
        }
        for index in indices
    ]


def official_host_ok(url: str) -> bool:
    if not url.startswith(("http://", "https://")):
        return False
    host = url.split("://", 1)[1].split("/", 1)[0].split(":", 1)[0].lower()
    return any(host == suffix or host.endswith("." + suffix) for suffix in OFFICIAL_SUFFIXES)


def law_to_spec(law: dict) -> dict:
    """把 manifest 条目映射成 import_law.render 需要的 spec。"""
    short_name = law["short_name"]
    return {
        "file": law.get("law_id", short_name),
        "output": f"{short_name}.md",
        "law_id": law["law_id"],
        "short_name": short_name,
        "law_name": law["law_name"],
        "issuer": law.get("issuer", ""),
        "promulgated": law.get("promulgated", ""),
        "effective": law.get("effective", ""),
        "revised": law.get("revised", ""),
        "version_note": law.get("version_note", ""),
        "source_url": law["source_url"],
        "mirror_url": law.get("mirror_url", ""),
        "verified_at": law.get("verified_at", ""),
        "scope": law.get("scope", "全国"),
    }


def load_manifest(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def law_id_by_name(manifest: dict) -> dict[str, dict]:
    return {law["short_name"]: law for law in manifest.get("laws", [])}
