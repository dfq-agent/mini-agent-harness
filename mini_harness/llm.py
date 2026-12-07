"""模型客户端：加载环境、发消息、取文本。

只做三件事：
1. 从 .env 读 key / base_url / model
2. 发 messages
3. 从 response 里取 text
"""

import os
from pathlib import Path

from anthropic import Anthropic
from dotenv import load_dotenv, find_dotenv

# 优先找最近的 .env；找不到就回退到项目上一级的 lcc/.env
_ENV_PATH = find_dotenv() or str(Path(__file__).resolve().parents[2] / ".env")
load_dotenv(_ENV_PATH, override=True)

# 如果用了兼容 Anthropic 协议的第三方 base_url，去掉 auth token，避免冲突
if os.getenv("ANTHROPIC_BASE_URL"):
    os.environ.pop("ANTHROPIC_AUTH_TOKEN", None)

MODEL = os.environ.get("MODEL_ID")
if not MODEL:
    raise RuntimeError("缺少 MODEL_ID，请在 .env 里设置 MODEL_ID")

_client = Anthropic(base_url=os.getenv("ANTHROPIC_BASE_URL"))


def text_of(response) -> str:
    """把 response.content 里的 text block 拼成一个字符串。"""
    return "".join(
        block.text
        for block in response.content
        if getattr(block, "type", None) == "text"
    ).strip()


def ping() -> str:
    """最小连通性测试：只让模型回 pong。"""
    response = _client.messages.create(
        model=MODEL,
        max_tokens=200,
        messages=[{"role": "user", "content": "请只回复：pong"}],
    )
    return text_of(response)


def chat(
    messages: list,
    tools: list | None = None,
    system: str | None = None,
    temperature: float | None = None,
    max_tokens: int = 2000,
):
    """发一次请求。tools/system/temperature 为空时不传，保持请求干净。"""
    kwargs = {"model": MODEL, "max_tokens": max_tokens, "messages": messages}
    if tools:
        kwargs["tools"] = tools
    if system:
        kwargs["system"] = system
    if temperature is not None:
        kwargs["temperature"] = temperature
    return _client.messages.create(**kwargs)
