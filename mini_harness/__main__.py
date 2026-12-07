"""CLI：python -m mini_harness --ping 或 python -m mini_harness "问题" """

import argparse
import json

from . import agent, citation, llm
from .tools import run_calculator


def main() -> None:
    parser = argparse.ArgumentParser(description="劳动法规 Guided Agent")
    parser.add_argument("question", nargs="?", help="要问的劳动法问题")
    parser.add_argument("--ping", action="store_true", help="测试模型连接")
    parser.add_argument(
        "--calc",
        choices=["severance", "overtime", "double_wage", "limitation"],
        help="运行确定性计算器",
    )
    parser.add_argument("--json", default="{}", help="计算器参数 JSON")
    parser.add_argument(
        "--audit",
        action="store_true",
        help="回答后做引用存在性/引文审计",
    )
    args = parser.parse_args()

    if args.calc:
        try:
            inputs = json.loads(args.json)
        except json.JSONDecodeError as exc:
            parser.error(f"--json 不是合法 JSON：{exc}")
        print(run_calculator.run(args.calc, inputs))
        return

    if args.ping:
        print(llm.ping())
        return

    if not args.question:
        parser.error('请提供问题，例如：python -m mini_harness "试用期最长可以多久？"')

    answer = agent.run(args.question)
    print(answer)

    if args.audit:
        report = citation.audit_text(answer)
        print("\n=== 引用审计（存在性 + 引文匹配）===")
        print(citation.apply_gate(answer, report))


if __name__ == "__main__":
    main()
