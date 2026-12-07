from __future__ import annotations

import json
from pathlib import Path

from scripts.lawlib import official_host_ok

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "data" / "laws_manifest.json"


def load() -> dict:
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def test_manifest_has_30_unique_laws():
    laws = load()["laws"]
    assert len(laws) == 30
    assert len({law["law_id"] for law in laws}) == 30
    assert len({law["short_name"] for law in laws}) == 30


def test_manifest_baseline_is_imported_and_sum_498():
    laws = load()["laws"]
    imported = {law["short_name"]: law for law in laws if law["import_status"] == "imported"}
    baseline = {
        "劳动合同法",
        "劳动法",
        "劳动争议调解仲裁法",
        "工伤保险条例",
        "社会保险法",
        "工资支付暂行规定",
        "劳动合同法实施条例",
        "女职工劳动保护特别规定",
    }
    assert baseline <= set(imported)
    assert sum(imported[name]["expected_article_count"] for name in baseline) == 498
    for law in imported.values():
        assert law["status"] == "有效"
        assert official_host_ok(law["source_url"])
        assert law["verified_at"]


def test_pending_laws_are_batched_1_to_7():
    laws = load()["laws"]
    pending = [law for law in laws if law["import_status"] == "pending"]
    assert len(pending) == len(laws) - sum(
        law["import_status"] == "imported" for law in laws
    )
    assert all(1 <= law["batch"] <= 7 for law in pending)


def test_official_host_whitelist():
    assert official_host_ok("https://www.gov.cn/zhengce/x.htm")
    assert official_host_ok("https://flk.npc.gov.cn/detail?id=1")
    assert official_host_ok("https://fswh.lncourt.gov.cn/a.shtml")
    assert not official_host_ok("https://www.163.com/news")
    assert not official_host_ok("ftp://www.gov.cn/a")
