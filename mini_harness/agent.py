"""最小 agent loop：模型决定调工具，代码执行并回填 tool_result。"""

from . import llm
from .tools import read_article, read_doc, run_calculator, search_law

SYSTEM = """你是一个劳动法规问答助手，服务对象是普通劳动者。

规则：
1. search_law 返回对象，候选条在 results 里；它只返回片段，在回答或引用某一条法条前，必须调用 read_article 读取该条全文。需要读整篇文档时用 read_doc。
2. 用户提到省份或城市时，把 jurisdiction（如 江苏/苏州）传给 search_law；计算时放进 run_calculator 的 inputs。
3. 如果 search_law 的 note 说当地规定未收录，回答必须只依据全国法，并提示用户拨打 12348/12333 核实地方标准。
4. 需要计算经济补偿、加班费、双倍工资、仲裁时效时，调用 run_calculator，不要自己算。
5. 回答必须给法条出处（法规名 + 条款）。
6. 没有法条依据时，直接说“文档里没有”，并建议拨打 12348 公共法律服务热线。
7. 用大白话解释；先给结论，再给法条。
8. 结尾加一句：法律信息仅供参考，不构成法律意见。
"""

TOOLS = [
    search_law.SCHEMA,
    read_article.SCHEMA,
    read_doc.SCHEMA,
    run_calculator.SCHEMA,
]
TOOL_HANDLERS = {
    "search_law": search_law.run,
    "read_article": read_article.run,
    "read_doc": read_doc.run,
    "run_calculator": run_calculator.run,
}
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
