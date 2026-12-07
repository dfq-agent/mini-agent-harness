"""在 VSCode 点 Run：看引导采集如何补齐案情，以及答错时如何要求重答。

每个槽位的第一条答案故意写得“不合格”，用来演示解析函数如何拒绝、调用方如何重问。
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from mini_harness.intake import apply_answer, new_profile, next_question  # noqa: E402


# 每个槽位准备一串“尝试”，第一条故意答错
ATTEMPTS = {
    "employment_status": ["在职"],
    "start_date": ["去年", "2022-01-01"],
    "monthly_wage": ["八千", "8000"],
    "contract_signed": ["是"],
    "termination_reason": ["公司拖欠工资"],
}


def main() -> None:
    profile = new_profile()
    pending = {slot: list(values) for slot, values in ATTEMPTS.items()}

    while True:
        question = next_question(profile)
        if question is None:
            break

        tries = pending.get(question.slot) or [""]
        raw = tries.pop(0)

        print(f"问：{question.text}")
        print(f"答：{raw}")

        try:
            profile = apply_answer(profile, question.slot, raw)
        except ValueError as exc:
            print(f"✗ 不合格：{exc}（重新提问）\n")
            if not tries:
                print("演示结束：这个槽位没有可用的备用答案了。")
                return
            continue

        print("✓ 已记录\n")

    print("采集完成，案情档案：")
    print(json.dumps(json.loads(profile.model_dump_json()), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
