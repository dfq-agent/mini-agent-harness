"""按 manifest 分批导入国家法规。

用法：
    python scripts/import_national_laws.py --batch 1 --dry-run
    python scripts/import_national_laws.py --batch 1 --write
    python scripts/import_national_laws.py --sync

默认 dry-run；只有 --write 才写 corpus 和 manifest 状态。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

try:  # 脚本方式运行
    from import_law import render  # noqa: E402
    from lawlib import (  # noqa: E402
        ExtractionError,
        extract_articles,
        five_samples,
        html_to_lines,
        law_to_spec,
        official_host_ok,
        verify_containment,
    )
    import flk_client  # noqa: E402
except ImportError:  # 包方式导入
    from .import_law import render  # type: ignore
    from .lawlib import (  # type: ignore
        ExtractionError,
        extract_articles,
        five_samples,
        html_to_lines,
        law_to_spec,
        official_host_ok,
        verify_containment,
    )
    from . import flk_client  # type: ignore

MANIFEST_PATH = ROOT / "data" / "laws_manifest.json"
STATE_PATH = ROOT / "data" / "laws_manifest.state.json"
CORPUS = ROOT / "corpus" / "national"
WORK_DIR = ROOT / ".work" / "laws"
TODAY = "2026-12-06"
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
)


def load_manifest() -> dict:
    return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))


def save_manifest(manifest: dict) -> None:
    manifest["updated_at"] = TODAY
    MANIFEST_PATH.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def fetch(url: str) -> tuple[bytes, str]:
    last_error: Exception | None = None
    for attempt in range(3):
        try:
            request = Request(url, headers={"User-Agent": UA})
            with urlopen(request, timeout=45) as response:
                return response.read(), response.headers.get_content_type()
        except (HTTPError, URLError, TimeoutError) as error:
            last_error = error
            if attempt == 2:
                break
    raise RuntimeError(f"抓取失败：{url}（{last_error}）")


def pdf_to_text(raw: bytes) -> str:
    handle = tempfile.NamedTemporaryFile(suffix=".pdf", delete=False)
    try:
        handle.write(raw)
        handle.close()
        result = subprocess.run(
            ["pdftotext", "-layout", "-enc", "UTF-8", handle.name, "-"],
            capture_output=True,
            timeout=90,
        )
        return result.stdout.decode("utf-8", errors="replace")
    finally:
        os.unlink(handle.name)


def read_source(law: dict) -> tuple[list[str], str]:
    urls = [url for url in (law.get("text_urls") or []) if url]
    if not urls:
        raise RuntimeError("manifest 未配置 text_urls")
    for url in urls:
        if not official_host_ok(url):
            raise RuntimeError(f"非官方域名：{url}")

    all_lines: list[str] = []
    raw_chunks: list[str] = []
    for url in urls:
        raw, content_type = fetch(url)
        WORK_DIR.mkdir(parents=True, exist_ok=True)
        suffix = ".pdf" if ("pdf" in content_type or url.lower().endswith(".pdf")) else ".html"
        (WORK_DIR / f"{law['law_id']}{suffix}").write_bytes(raw)

        if suffix == ".pdf":
            text = pdf_to_text(raw)
            if len(text.strip()) < 200:
                raise RuntimeError("PDF 提取字符过少（可能是扫描件），请改用官方 HTML")
            page_lines = [line.strip() for line in text.splitlines() if line.strip()]
            raw_chunks.append(text)
        else:
            from lawlib import decode_html

            page_lines = html_to_lines(decode_html(raw))
            raw_chunks.append("\n".join(page_lines))
        all_lines.extend(page_lines)
    return all_lines, "\n".join(raw_chunks)


def sync(manifest: dict) -> None:
    for law in manifest["laws"]:
        if law["import_status"] != "pending":
            continue
        print(f"[sync] {law['short_name']} ...", end=" ")
        try:
            row = flk_client.find_current_law(law["law_name"])
        except Exception as error:  # noqa: BLE001
            print(f"flk 查询失败：{error}")
            continue
        if row is None:
            print("flk 未收录，需手工元数据")
            continue

        law["flk_bbbs"] = row["bbbs"]
        law["status"] = "有效"
        law["status_source"] = "flk"
        law["status_source_url"] = flk_client.official_detail_url(row["bbbs"], row["title"])
        law["source_url"] = law["status_source_url"]
        law["promulgated"] = row.get("gbrq") or law.get("promulgated", "")
        law["effective"] = row.get("sxrq") or law.get("effective", "")
        if not law.get("issuer"):
            law["issuer"] = row.get("zdjgName") or ""
        if not law.get("version_note"):
            law["version_note"] = (
                f"flk 公布 {law['promulgated'] or 'unknown'}，"
                f"施行 {law['effective'] or 'unknown'}"
            )

        try:
            details = flk_client.law_details(row["bbbs"])
            count, missing = flk_client.count_articles_from_tree(details)
        except Exception as error:  # noqa: BLE001
            print(f"详情查询失败：{error}")
            continue
        if count:
            law["expected_article_count"] = count
            law["count_basis"] = "flk_tree"
            suffix = f"，缺号 {missing[:5]}" if missing else ""
            print(f"{count} 条{suffix}")
        else:
            print("条号树为空，需从官方正文确认条数")


def select_laws(manifest: dict, batch: int | None, only: str | None) -> list[dict]:
    laws = [law for law in manifest["laws"] if law["import_status"] == "pending"]
    if only:
        laws = [law for law in laws if law["short_name"] == only or law["law_id"] == only]
    if batch is not None:
        laws = [law for law in laws if law["batch"] == batch]
    return laws


def process_law(law: dict, manifest: dict, state: dict, write: bool) -> bool:
    print(f"\n[{law['short_name']}]")
    if not law.get("source_url"):
        print("  ✗ 缺少官方 source_url（先 --sync 或手工补）")
        return False
    if not official_host_ok(law["source_url"]):
        print(f"  ✗ source_url 非官方域名：{law['source_url']}")
        return False
    if not law.get("text_urls"):
        print("  ✗ manifest 未配置 text_urls")
        return False
    if not law.get("expected_article_count"):
        print("  ✗ 缺少 expected_article_count（先 --sync 或从官方正文确认）")
        return False

    try:
        lines, source_text = read_source(law)
    except Exception as error:  # noqa: BLE001
        print(f"  ✗ 抓取/解码失败：{error}")
        return False

    try:
        result = extract_articles(lines, expected=law["expected_article_count"])
    except ExtractionError as error:
        print(f"  ✗ 切分失败：{error}")
        return False

    problems = verify_containment(result.articles, source_text)
    if problems:
        print("  ✗ 逐字核验失败：")
        for problem in problems[:5]:
            print(f"    - {problem}")
        return False

    samples = five_samples(result.articles)
    law["verified_at"] = TODAY
    law["mirror_url"] = law["text_urls"][0]
    spec = law_to_spec(law)
    markup = render(spec, [(article.heading, article.body) for article in result.articles])
    digest = hashlib.sha256(markup.encode("utf-8")).hexdigest()

    print(f"  ✓ {len(result.articles)} 条，1..{result.expected} 连续，逐字核验通过")
    if result.warnings:
        for warning in result.warnings[:5]:
            print(f"    ! {warning}")
    print(f"    样本：{', '.join(str(sample['number']) for sample in samples)}")
    print(f"    SHA256：{digest[:16]}…")

    state[law["law_id"]] = {
        "detected_count": len(result.articles),
        "expected": result.expected,
        "sha256": digest,
        "samples": samples,
        "warnings": result.warnings,
        "text_urls": law["text_urls"],
        "verified_at": TODAY,
    }

    if not write:
        print("    dry-run：未写入")
        return True

    target = CORPUS / f"{law['short_name']}.md"
    if target.exists() and law["import_status"] != "imported":
        print(f"  ✗ 目标已存在且非基线文件：{target.name}（需要 --force）")
        return False
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(".md.tmp")
    temporary.write_text(markup, encoding="utf-8")
    temporary.replace(target)

    law["import_status"] = "imported"
    law["status"] = "有效"
    print(f"    已写入 {target.relative_to(ROOT)}")
    return True


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, default=MANIFEST_PATH)
    parser.add_argument("--batch", type=int, default=None)
    parser.add_argument("--law", default=None, help="short_name 或 law_id")
    parser.add_argument("--sync", action="store_true", help="用 flk 补元数据")
    parser.add_argument("--write", action="store_true", help="真正写入 corpus")
    args = parser.parse_args()

    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))

    if args.sync:
        sync(manifest)
        save_manifest(manifest)
        print("\nmanifest 已更新。请检查 text_urls 后再导入。")
        return

    state = json.loads(STATE_PATH.read_text(encoding="utf-8")) if STATE_PATH.exists() else {}
    laws = select_laws(manifest, args.batch, args.law)
    if not laws:
        print("没有匹配的待导入法规。")
        return

    results = [process_law(law, manifest, state, args.write) for law in laws]
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    STATE_PATH.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.write:
        save_manifest(manifest)

    ok = sum(results)
    print(f"\n完成 {ok}/{len(results)} 部（{'写入' if args.write else 'dry-run'}）")
    if ok != len(results):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
