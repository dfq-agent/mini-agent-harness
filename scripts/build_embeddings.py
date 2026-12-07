"""为每条条文预计算向量，保存到 corpus/index/embeddings.npy。

用法：
    python scripts/build_embeddings.py

首次运行会下载 BGE 中文小模型（约 100MB），之后走本地缓存。
语料变动后要重新运行，否则 retrieval 会判定向量过期并拒绝使用。
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from mini_harness import embeddings, retrieval  # noqa: E402


def main() -> None:
    articles = retrieval.load_articles()
    texts = [article.text for article in articles]

    started = time.perf_counter()
    vectors = embeddings.embed(texts)
    elapsed = time.perf_counter() - started

    target = retrieval.VECTORS_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    np.save(target, vectors)
    target.touch()

    meta = target.with_name("embeddings.meta.json")
    meta.write_text(
        json.dumps(
            {
                "signature": embeddings.signature(),
                "count": int(vectors.shape[0]),
                "dim": int(vectors.shape[1]),
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    print(
        f"已写入 {target}：{vectors.shape[0]} 条 × {vectors.shape[1]} 维，"
        f"耗时 {elapsed:.1f}s，大小 {target.stat().st_size / 1024 / 1024:.1f} MB，"
        f"后端 {embeddings.signature()}"
    )


if __name__ == "__main__":
    main()
