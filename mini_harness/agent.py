"""最小 agent loop：模型决定调工具，代码执行并回填 tool_result。"""

from . import llm
from .tools import read_doc

SYSTEM = """你是一个劳动法规问答助手，服务对象是普通劳动者。

规则：
1. 回答劳动法问题前，先调用 read_doc 读取 corpus/ 里的相关法规。
2. 回答必须给法条出处（法规名 + 条款）。
3. 没有法条依据时，直接说“文档里没有”，并建议拨打 12348 公共法律服务热线。
4. 用大白话解释；先给结论，再给法条。
5. 结尾加一句：法律信息仅供参考，不构成法律意见。
"""

TOOLS = [read_doc.SCHEMA]
TOOL_HANDLERS = {"read_doc": read_doc.run}
MAX_STEPS = 6


def run(question: str) -> str:
    messages = [{"role": "user", "content": question}]

    for _ in range(MAX_STEPS):
        response = llm.chat(messages, tools=TOOLS, system=SYSTEM)
        messages.append({"role": "assistant", "content": response.content})

        tool_calls = [
            block
            for block in response.content
            if getattr(block, "type", None) == "tool_use"
        ]
        if not tool_calls:
            return llm.text_of(response)

        results = []
        for call in tool_calls:
            print(f"[tool] {call.name}({call.input})")
            handler = TOOL_HANDLERS.get(call.name)
            try:
                output = (
                    handler(**call.input)
                    if handler
                    else f"Unknown tool: {call.name}. Available: {list(TOOL_HANDLERS)}"
                )
            except Exception as exc:
                output = f"Error: {exc}"

            results.append(
                {
                    "type": "tool_result",
                    "tool_use_id": call.id,
                    "content": str(output),
                }
            )

        messages.append({"role": "user", "content": results})

    return "达到最大步数，未能完成。请把问题拆小一点，或直接拨打 12348。"
