"""在 VSCode 点 Run：看几段描述命中了哪些争点。"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from mini_harness.issue import detect_issues  # noqa: E402


def main() -> None:
    samples = [
        "公司拖欠工资三个月，还把我开除了，也没签合同",
    ]
    for text in samples:
        matches = detect_issues(text)
        names = [f"{match.name}({match.score})" for match in matches]
        print(f"{text} -> {names or '未命中'}")


if __name__ == "__main__":
    main()
