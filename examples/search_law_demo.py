"""在 VSCode 里点右上角 Run：看法条检索 + 精确读取。"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from mini_harness.tools import read_article, search_law  # noqa: E402


def show(title: str, payload: str) -> None:
    print(f"\n=== {title} ===")
    try:
        print(json.dumps(json.loads(payload), ensure_ascii=False, indent=2))
    except json.JSONDecodeError:
        print(payload)


def main() -> None:
    show("1. 搜索：试用期 多久", search_law.run("试用期 多久", top_k=3))
    show("2. 精确读取：劳动合同法 第十九条", read_article.run("劳动合同法", "第十九条"))
    show("3. 越权路径应报错：../../.env", read_article.run("../../.env", "第一条"))


if __name__ == "__main__":
    main()
