"""争点识别：规则优先，按 playbook 关键词做多标签匹配。"""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

PLAYBOOK_DIR = Path(__file__).resolve().parent / "playbooks"


@dataclass(frozen=True)
class IssueMatch:
    id: str
    name: str
    score: int
    playbook: dict


@lru_cache(maxsize=1)
def load_playbooks() -> tuple[dict, ...]:
    """加载 8 个 playbook；缓存，避免每次识别都读盘。"""
    return tuple(
        json.loads(path.read_text(encoding="utf-8"))
        for path in sorted(PLAYBOOK_DIR.glob("*.json"))
    )


def detect_issues(text: str) -> list[IssueMatch]:
    """返回命中的争点，按命中关键词数降序；没有命中返回空列表。"""
    if not text or not text.strip():
        return []

    results: list[IssueMatch] = []
    for playbook in load_playbooks():
        score = sum(1 for keyword in playbook.get("keywords", []) if keyword in text)
        if score:
            results.append(
                IssueMatch(
                    id=playbook["id"],
                    name=playbook["name"],
                    score=score,
                    playbook=playbook,
                )
            )
    results.sort(key=lambda match: (-match.score, match.id))
    return results


def get_playbook(issue_id: str) -> dict:
    """按 id 取一个 playbook；不存在抛 KeyError。"""
    for playbook in load_playbooks():
        if playbook["id"] == issue_id:
            return playbook
    raise KeyError(f"未知争点：{issue_id}")
