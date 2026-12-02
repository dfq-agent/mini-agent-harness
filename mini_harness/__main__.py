"""CLI：python -m mini_harness --ping 或 python -m mini_harness "问题" """

import argparse

from . import agent, llm


def main() -> None:
    parser = argparse.ArgumentParser(description="劳动法规 Guided Agent")
    parser.add_argument("question", nargs="?", help="要问的劳动法问题")
    parser.add_argument("--ping", action="store_true", help="测试模型连接")
    args = parser.parse_args()

    if args.ping:
        print(llm.ping())
        return

    if not args.question:
        parser.error('请提供问题，例如：python -m mini_harness "试用期最长可以多久？"')

    print(agent.run(args.question))


if __name__ == "__main__":
    main()
