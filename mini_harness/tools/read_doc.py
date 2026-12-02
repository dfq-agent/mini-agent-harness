"""read_doc：读取 corpus/ 内的法规文档。

安全边界：只能读 corpus/ 里的文件，不能读 ../.env 之类。
"""

from pathlib import Path

# read_doc.py 在 mini-harness/mini_harness/tools/ 下
# parents[0]=tools, [1]=mini_harness, [2]=mini-harness
ROOT = Path(__file__).resolve().parents[2]
CORPUS = ROOT / "corpus"

SCHEMA = {
    "name": "read_doc",
    "description": "读取 corpus/ 目录下的一篇法规文档，返回全文。path 是相对于 corpus/ 的路径。",
    "input_schema": {
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "例如：劳动合同法（节选）.md",
            }
        },
        "required": ["path"],
    },
}


def run(path: str) -> str:
    file = (CORPUS / path).resolve()
    if not file.is_relative_to(CORPUS.resolve()):
        return "Error: 只能读取 corpus/ 目录内的文件"
    if not file.exists():
        return f"Error: 文件不存在：{path}"
    if not file.is_file():
        return f"Error: 不是文件：{path}"
    return file.read_text(encoding="utf-8")
