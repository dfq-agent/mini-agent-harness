"""在 VSCode 里点右上角 Run：让 Agent 真实回答一个劳动法问题。

这一步会调用 DeepSeek（读取项目 .env），可能需要几秒到几十秒。
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from mini_harness.agent import run  # noqa: E402


if __name__ == "__main__":
    question = "试用期最长可以多久？请先查法条，再回答，并给出法条出处。"
    print(f"问题：{question}\n")
    print(run(question))
