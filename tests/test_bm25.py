"""BM25 分词与打分的最小测试。"""

from mini_harness.bm25 import BM25, tokenize


def test_tokenize_splits_chinese_into_bigrams():
    assert tokenize("试用期") == ["试用", "用期"]


def test_tokenize_keeps_single_character_and_words():
    assert sorted(tokenize("法 A1")) == ["a1", "法"]


def test_bm25_prefers_document_with_query_terms():
    index = BM25(["试用期最长不得超过一个月", "用人单位应当支付经济补偿"])
    scores = index.scores("试用期 一个月")
    assert scores[0] > scores[1]


def test_bm25_rare_term_outweighs_common_term():
    # "a b" 出现在两条里，"c" 只出现在一条里；查 c 应只命中那一条
    index = BM25(["a b", "a b c"])
    scores = index.scores("c")
    assert scores[1] > 0
    assert scores[0] == 0


def test_bm25_empty_query_all_zero():
    index = BM25(["试用期", "经济补偿"])
    assert index.scores("") == [0.0, 0.0]


def test_bm25_length_normalization():
    # 同样的命中词，短文本不应该被长文本压过太多
    short = "经济补偿"
    long = "经济补偿" + "无关内容" * 20
    index = BM25([short, long])
    scores = index.scores("经济补偿")
    assert scores[0] >= scores[1]
