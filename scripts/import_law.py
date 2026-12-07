"""把官方网页上的法规全文转换成 corpus/ 下的 Markdown（带来源与版本元数据）。

用法：
    python scripts/import_law.py --html-dir <下载目录> --out corpus

约定：
- 输入是人工下载的官方页面 HTML（见 SPEC 里的 mirror_url），脚本只做格式转换；
- 输出正文格式固定为 `# 法规名` + `## 第X条`，供 retrieval.py 解析；
- 转换后必须核对条号连续性（脚本会打印 1..N 的检查结果）。
"""

from __future__ import annotations

import argparse
import html
import re
from pathlib import Path

CN = {"零": 0, "〇": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4,
      "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}
UNITS = {"十": 10, "百": 100, "千": 1000}
DIGITS = "零〇一二三四五六七八九十百千两"

ARTICLE = re.compile(rf"^(第[{DIGITS}]+条)[\s　]*(.*)$")
CHAPTER = re.compile(rf"^第[{DIGITS}]+[章节]")
FOOTER = ("附件下载", "关闭", "相关文档", "扫一扫", "责任编辑", "上一条", "下一条", "打印本页")

SPEC = [
    {
        "file": "contract.html",
        "output": "劳动合同法.md",
        "law_id": "labor_contract",
        "short_name": "劳动合同法",
        "law_name": "中华人民共和国劳动合同法",
        "issuer": "全国人民代表大会常务委员会",
        "promulgated": "2007-06-29",
        "effective": "2008-01-01",
        "revised": "2012-12-28",
        "version_note": "2007-06-29 通过；2012-12-28 修正（劳务派遣条款），修正案 2013-07-01 施行",
        "source_url": "https://flk.npc.gov.cn/detail?title=%E4%B8%AD%E5%8D%8E%E4%BA%BA%E6%B0%91%E5%85%B1%E5%92%8C%E5%9B%BD%E5%8A%B3%E5%8A%A8%E5%90%88%E5%90%8C%E6%B3%95&id=2c909fdd678bf17901678bf74d7106b3",
        "mirror_url": "http://rst.fj.gov.cn/fw/xzqlyx/bssxyj/201912/t20191212_5149303.htm",
        "verified_at": "2026-12-06",
        "scope": "全国",
        "max_article": 98,
    },
    {
        "file": "labor.html",
        "output": "劳动法.md",
        "law_id": "labor_law",
        "short_name": "劳动法",
        "law_name": "中华人民共和国劳动法",
        "issuer": "全国人民代表大会常务委员会",
        "promulgated": "1994-07-05",
        "effective": "1995-01-01",
        "revised": "2018-12-29",
        "version_note": "1994-07-05 通过；2009-08-27、2018-12-29 两次修正",
        "source_url": "https://flk.npc.gov.cn/detail?title=%E4%B8%AD%E5%8D%8E%E4%BA%BA%E6%B0%91%E5%85%B1%E5%92%8C%E5%9B%BD%E5%8A%B3%E5%8A%A8%E6%B3%95&id=ff8080816f135f46016f20f16ee11737",
        "mirror_url": "https://rlsbt.zj.gov.cn/art/2021/4/9/art_1229506656_2267331.html",
        "verified_at": "2026-12-06",
        "scope": "全国",
        "max_article": 107,
    },
    {
        "file": "dispute.html",
        "output": "劳动争议调解仲裁法.md",
        "law_id": "labor_dispute",
        "short_name": "劳动争议调解仲裁法",
        "law_name": "中华人民共和国劳动争议调解仲裁法",
        "issuer": "全国人民代表大会常务委员会",
        "promulgated": "2007-12-29",
        "effective": "2008-05-01",
        "revised": "",
        "version_note": "2007-12-29 通过，2008-05-01 施行；未修正",
        "source_url": "https://flk.npc.gov.cn/detail?title=%E4%B8%AD%E5%8D%8E%E4%BA%BA%E6%B0%91%E5%85%B1%E5%92%8C%E5%9B%BD%E5%8A%B3%E5%8A%A8%E4%BA%89%E8%AE%AE%E8%B0%83%E8%A7%A3%E4%BB%B2%E8%A3%81%E6%B3%95&id=2c909fdd678bf17901678bf64f28039d",
        "mirror_url": "https://rst.qinghai.gov.cn/zfxxgk/gkzcfggjfl/query/6693.html",
        "verified_at": "2026-12-06",
        "scope": "全国",
        "max_article": 54,
    },
    {
        "file": "injury.html",
        "output": "工伤保险条例.md",
        "law_id": "work_injury_insurance",
        "short_name": "工伤保险条例",
        "law_name": "工伤保险条例",
        "issuer": "国务院",
        "promulgated": "2010-12-20",
        "effective": "2011-01-01",
        "revised": "2010-12-20",
        "version_note": "2003-04-27 国务院令第375号公布；2010-12-20 国务院令第586号修订，2011-01-01 施行",
        "source_url": "https://rlsbj.cq.gov.cn/zwgk_182/fdzdgknr/lzyj/xzfg/202103/t20210305_8968657.html",
        "mirror_url": "https://www.gov.cn/",
        "verified_at": "2026-12-06",
        "scope": "全国",
        "max_article": 67,
    },
    {
        "file": "insurance.html",
        "output": "社会保险法.md",
        "law_id": "social_insurance",
        "short_name": "社会保险法",
        "law_name": "中华人民共和国社会保险法",
        "issuer": "全国人民代表大会常务委员会",
        "promulgated": "2010-10-28",
        "effective": "2011-07-01",
        "revised": "2018-12-29",
        "version_note": "2010-10-28 通过，2011-07-01 施行；2018-12-29 修正",
        "source_url": "https://rlsbj.cq.gov.cn/zwgk_182/fdzdgknr/lzyj/falv/202103/t20210305_8968543.html",
        "mirror_url": "https://www.mohrss.gov.cn/",
        "verified_at": "2026-12-06",
        "scope": "全国",
        "max_article": 98,
    },
    {
        "file": "wage.html",
        "output": "工资支付暂行规定.md",
        "law_id": "wage_payment",
        "short_name": "工资支付暂行规定",
        "law_name": "工资支付暂行规定",
        "issuer": "劳动部",
        "promulgated": "1994-12-06",
        "effective": "1995-01-01",
        "revised": "",
        "version_note": "劳部发〔1994〕489号，1995-01-01 施行，现行有效",
        "source_url": "https://www.gov.cn/zhengce/2022-08/31/content_5711284.htm",
        "mirror_url": "https://rlsbj.cq.gov.cn/",
        "verified_at": "2026-12-06",
        "scope": "全国",
        "max_article": 20,
    },
    {
        "file": "contract_reg.html",
        "output": "劳动合同法实施条例.md",
        "law_id": "labor_contract_reg",
        "short_name": "劳动合同法实施条例",
        "law_name": "中华人民共和国劳动合同法实施条例",
        "issuer": "国务院",
        "promulgated": "2008-09-18",
        "effective": "2008-09-18",
        "revised": "",
        "version_note": "国务院令第535号，2008-09-18 公布并施行",
        "source_url": "https://www.gov.cn/zhengce/content/2008-09/19/content_6630.htm",
        "mirror_url": "https://rlsbj.cq.gov.cn/",
        "verified_at": "2026-12-06",
        "scope": "全国",
        "max_article": 38,
    },
    {
        "file": "female.html",
        "output": "女职工劳动保护特别规定.md",
        "law_id": "female_protection_reg",
        "short_name": "女职工劳动保护特别规定",
        "law_name": "女职工劳动保护特别规定",
        "issuer": "国务院",
        "promulgated": "2012-04-28",
        "effective": "2012-04-28",
        "revised": "",
        "version_note": "国务院令第619号，2012-04-28 公布并施行；废止 1988 年《女职工劳动保护规定》",
        "source_url": "https://www.gov.cn/zhengce/2012-05/07/content_2602602.htm",
        "mirror_url": "https://rlsbj.cq.gov.cn/",
        "verified_at": "2026-12-06",
        "scope": "全国",
        "max_article": 16,
    },
]


def cn_to_int(value: str) -> int:
    total = current = 0
    for char in value:
        if char in CN:
            current = CN[char]
        elif char in UNITS:
            total += (current or 1) * UNITS[char]
            current = 0
        else:
            raise ValueError(f"无法解析条号：{value}")
    return total + current


def read_lines(path: Path) -> list[str]:
    raw = path.read_bytes()
    text = None
    for encoding in ("utf-8", "gb18030"):
        try:
            text = raw.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        raise SystemExit(f"无法解码：{path}")

    text = re.sub(r"<script.*?</script>", "", text, flags=re.S | re.I)
    text = re.sub(r"<style.*?</style>", "", text, flags=re.S | re.I)
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.I)
    text = re.sub(r"</(p|div|tr|li|h\d)>", "\n", text, flags=re.I)
    text = re.sub(r"<[^>]+>", "", text)
    text = html.unescape(text).replace("\xa0", " ").replace("　", " ")
    return [line.strip() for line in text.splitlines() if line.strip()]


def extract_articles(lines: list[str], max_article: int) -> list[tuple[str, str]]:
    """返回 [(条号, 正文)]；遇到最后一篇后停止，避免把页脚收进正文。"""
    articles: list[tuple[str, str]] = []
    current_no: str | None = None
    current: list[str] = []

    def flush() -> None:
        nonlocal current_no, current
        if current_no is not None:
            body = "\n\n".join(p for p in current if p)
            articles.append((current_no, body.strip()))
        current_no, current = None, []

    for line in lines:
        match = ARTICLE.match(line)
        if match:
            flush()
            current_no = match.group(1)
            head = match.group(2).strip()
            if head:
                current.append(head)
            if cn_to_int(current_no[1:-1]) >= max_article:
                flush()
                break
            continue
        if current_no is None:
            continue
        if CHAPTER.match(line) or any(word in line for word in FOOTER):
            continue
        current.append(line)

    return articles


def render(spec: dict, articles: list[tuple[str, str]]) -> str:
    meta = "\n".join(
        [
            "---",
            f"law_id: {spec['law_id']}",
            f"short_name: {spec['short_name']}",
            f"law_name: {spec['law_name']}",
            f"issuer: {spec['issuer']}",
            f"promulgated: {spec['promulgated']}",
            f"effective: {spec['effective']}",
            f"revised: {spec['revised']}",
            f"version_note: {spec['version_note']}",
            f"source_url: {spec['source_url']}",
            f"mirror_url: {spec['mirror_url']}",
            f"verified_at: {spec['verified_at']}",
            f"scope: {spec['scope']}",
            "---",
        ]
    )
    body = [f"# {spec['law_name']}"]
    for number, text in articles:
        body.append(f"## {number}")
        body.append(text)
    return meta + "\n\n" + "\n\n".join(body) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--html-dir", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    html_dir = Path(args.html_dir)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    for spec in SPEC:
        source = html_dir / spec["file"]
        if not source.exists():
            print(f"[skip] 缺少输入：{source}")
            continue

        articles = extract_articles(read_lines(source), spec["max_article"])
        numbers = [cn_to_int(number[1:-1]) for number, _ in articles]
        missing = [n for n in range(1, spec["max_article"] + 1) if n not in set(numbers)]
        if missing:
            raise SystemExit(f"{spec['short_name']} 缺号：{missing[:20]}")

        target = out_dir / spec["output"]
        target.write_text(render(spec, articles), encoding="utf-8")
        print(f"[ok] {target.name}: {len(articles)} 条")


if __name__ == "__main__":
    main()
