"""RRF 融合的纯函数测试：不依赖模型，不依赖向量文件。"""

from mini_harness.retrieval import rrf_fuse


def test_item_in_both_lists_ranks_first():
    # 1 和 2 都在两路里出现，但 1 的名次更好，应排第一；
    # 0 只在一路里排第一，总分仍低于同时出现在两路的 1。
    fused = rrf_fuse([[0, 1, 2, 3], [1, 2, 4, 5]])
    assert fused[0][0] == 1


def test_single_list_keeps_order():
    fused = rrf_fuse([[5, 3, 9]])
    assert [index for index, _ in fused] == [5, 3, 9]


def test_empty_rankings_return_empty():
    assert rrf_fuse([]) == []


def test_scores_are_positive_and_descending():
    fused = rrf_fuse([[0, 1], [1, 2]])
    scores = [score for _, score in fused]
    assert all(score > 0 for score in scores)
    assert scores == sorted(scores, reverse=True)
