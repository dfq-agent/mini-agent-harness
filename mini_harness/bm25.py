"""纯 Python 实现的 BM25（Okapi），不依赖第三方库。

为什么要 BM25：2-gram 计数打分把"出现次数多"当成"相关"，长条文天然占优；
BM25 用「逆文档频率 + 长度归一化」压住常见词和长文本，是检索的经典基线。

分词沿用中文 2 字滑窗（法律术语短、专有名词多，2-gram 比单字稳）。
"""

from __future__ import annotations

from collections import Counter
import math
import re
from typing import Sequence

_WORD = re.compile(r"[A-Za-z0-9]+")
_CJK = re.compile(r"[一-鿿]+")


def tokenize(text: str) -> list[str]:
    """英文/数字按整词小写，中文按 2 字滑窗；单字中文保留。"""
    tokens = [word.lower() for word in _WORD.findall(text)]
    for chunk in _CJK.findall(text):
        if len(chunk) == 1:
            tokens.append(chunk)
        else:
            tokens.extend(chunk[i : i + 2] for i in range(len(chunk) - 1))
    return tokens


class BM25:
    """对一组文档建索引，按查询给每个文档打分。"""

    def __init__(
        self,
        documents: Sequence[str],
        k1: float = 1.5,
        b: float = 0.75,
    ) -> None:
        self.k1 = k1
        self.b = b
        self.tokens = [tokenize(text) for text in documents]
        self.term_freq = [Counter(tokens) for tokens in self.tokens]
        self.lengths = [len(tokens) for tokens in self.tokens]
        self.size = len(self.tokens)
        self.avg_length = sum(self.lengths) / self.size if self.size else 0.0

        doc_freq: Counter[str] = Counter()
        for tokens in self.tokens:
            doc_freq.update(set(tokens))
        self.idf = {
            term: math.log(1 + (self.size - freq + 0.5) / (freq + 0.5))
            for term, freq in doc_freq.items()
        }

    def scores(self, query: str) -> list[float]:
        """返回与文档顺序一一对应的分数；没有命中的文档为 0。"""
        terms = tokenize(query)
        results: list[float] = []
        for index, freq in enumerate(self.term_freq):
            length = self.lengths[index]
            norm = self.k1 * (1 - self.b + self.b * length / self.avg_length) if self.avg_length else self.k1
            score = 0.0
            for term in terms:
                count = freq.get(term, 0)
                if count:
                    score += self.idf.get(term, 0.0) * count * (self.k1 + 1) / (count + norm)
            results.append(score)
        return results
