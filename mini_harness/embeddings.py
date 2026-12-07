"""向量检索用的 embedding，两种后端可切换：

- local（默认）：BGE 中文小模型 + ONNX（fastembed），不需要 torch，离线可用；
- zhipu：智谱 embedding API，需要 ZHIPU_API_KEY，不占本地算力。

切换方式：在 .env 里设 EMBEDDING_PROVIDER=zhipu 或 local。
换后端必须重建向量文件（scripts/build_embeddings.py），否则维度/语义不一致。
"""

from __future__ import annotations

from functools import lru_cache
import json
import os
from pathlib import Path
import time
import urllib.error
import urllib.request

import numpy as np

LOCAL_MODEL = "BAAI/bge-small-zh-v1.5"
ZHIPU_URL = "https://open.bigmodel.cn/api/paas/v4/embeddings"
ZHIPU_BATCH = 64
CACHE_DIR = Path.home() / ".cache" / "fastembed"


def provider() -> str:
    return os.environ.get("EMBEDDING_PROVIDER", "local").strip().lower()


def model_name() -> str:
    if provider() == "zhipu":
        return os.environ.get("ZHIPU_EMBEDDING_MODEL", "embedding-3")
    return LOCAL_MODEL


def signature() -> str:
    """标识当前向量空间；换 provider/model/维度都要重建向量。"""
    return f"{provider()}:{model_name()}"


@lru_cache(maxsize=1)
def _local_model():
    os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
    from fastembed import TextEmbedding

    return TextEmbedding(model_name=LOCAL_MODEL, cache_dir=str(CACHE_DIR))


def _normalize(vectors: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    return vectors / np.clip(norms, 1e-12, None)


def _embed_local(texts: list[str]) -> np.ndarray:
    return np.array(list(_local_model().embed(texts)), dtype="float32")


def _api_key() -> str:
    """读取 ZHIPU_API_KEY；缺失时尝试从工作区根目录的 .env 加载（不打印 key）。"""
    key = os.environ.get("ZHIPU_API_KEY", "").strip()
    if key:
        return key
    try:
        from dotenv import find_dotenv, load_dotenv

        fallback = Path(__file__).resolve().parents[2] / ".env"
        load_dotenv(find_dotenv(usecwd=False) or fallback, override=False)
    except Exception:  # noqa: BLE001 - 没装 dotenv 或没有 .env 都按“没有 key”处理
        return ""
    return os.environ.get("ZHIPU_API_KEY", "").strip()


def _embed_zhipu(texts: list[str]) -> np.ndarray:
    key = _api_key()
    if not key:
        raise RuntimeError(
            "EMBEDDING_PROVIDER=zhipu 需要 ZHIPU_API_KEY；请在 .env 里自行添加这一行（不要把 key 贴到对话里）"
        )

    vectors: list[list[float]] = []
    for start in range(0, len(texts), ZHIPU_BATCH):
        batch = texts[start : start + ZHIPU_BATCH]
        payload = json.dumps(
            {
                "model": model_name(),
                "input": batch,
                "dimensions": int(os.environ.get("ZHIPU_DIMENSIONS", "1024")),
            },
            ensure_ascii=False,
        ).encode("utf-8")
        request = urllib.request.Request(
            ZHIPU_URL,
            data=payload,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {key}",
            },
            method="POST",
        )
        for attempt in range(3):
            try:
                with urllib.request.urlopen(request, timeout=60) as response:
                    body = json.loads(response.read().decode("utf-8"))
                break
            except urllib.error.HTTPError as exc:
                if exc.code == 429 and attempt < 2:
                    time.sleep(2 * (attempt + 1))
                    continue
                raise RuntimeError(f"智谱 embedding 请求失败：HTTP {exc.code}") from exc
        ordered = sorted(body["data"], key=lambda item: item["index"])
        vectors.extend(item["embedding"] for item in ordered)

    return np.array(vectors, dtype="float32")


def embed(texts: list[str]) -> np.ndarray:
    """返回 L2 归一化后的向量矩阵，余弦相似度退化成点积。"""
    if not texts:
        return np.zeros((0, 1), dtype="float32")
    raw = _embed_zhipu(texts) if provider() == "zhipu" else _embed_local(texts)
    return _normalize(raw)


def embed_one(text: str) -> np.ndarray:
    return embed([text])[0]
