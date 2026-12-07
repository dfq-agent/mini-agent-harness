"""检索评测报告的统计测试：报告头必须是活数据，不能再写死旧语料规模。"""

from eval import run_retrieval_eval as eval_report
from mini_harness import retrieval


def _fake_report() -> dict:
    return {
        "method": "hybrid_rewrite",
        "hit@1": 0.5,
        "hit@k": 0.9,
        "mrr": 0.7,
        "p50_ms": 1.0,
        "failures": [],
        "by_law": {"劳动合同法": 1.0},
        "total": 2,
    }


def test_corpus_stats_matches_runtime_index():
    articles = retrieval.load_articles()
    stats = eval_report.corpus_stats()

    assert stats["articles"] == len(articles)
    assert stats["laws"] == len({article.law_name for article in articles})
    assert stats["national_articles"] + stats["local_articles"] == stats["articles"]
    assert stats["national_laws"] + stats["local_laws"] == stats["laws"]


def test_render_uses_live_counts_and_has_no_stale_259():
    stats = eval_report.corpus_stats()
    cases = [{"law": "劳动合同法"}, {"law": "劳动法"}]

    text = eval_report.render([_fake_report()], 5, cases=cases)

    assert f"{stats['laws']} 部法规 / {stats['articles']} 条" in text
    assert "评测覆盖法规：2 部" in text
    assert "259" not in text
