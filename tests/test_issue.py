"""争点识别的测试。"""

import pytest

from mini_harness.issue import detect_issues, get_playbook, load_playbooks


def ids(text: str) -> list[str]:
    return [match.id for match in detect_issues(text)]


def test_loads_eight_playbooks():
    playbooks = load_playbooks()
    assert len(playbooks) == 8
    for playbook in playbooks:
        assert {"id", "name", "keywords", "evidence", "actions"} <= set(playbook)


def test_wage_arrears():
    assert "wage_arrears" in ids("公司拖欠工资三个月")


def test_overtime():
    assert "overtime" in ids("加班没有加班费")


def test_illegal_termination():
    assert "illegal_termination" in ids("公司违法辞退我")


def test_probation():
    assert "probation" in ids("试用期被辞退")


def test_work_injury():
    assert "work_injury" in ids("上班受伤算工伤吗")


def test_social_insurance():
    assert "social_insurance" in ids("公司一直没交社保")


def test_non_compete():
    assert "non_compete" in ids("竞业限制补偿没给")


def test_female_protection():
    assert "female_protection" in ids("怀孕后被辞退")


def test_multi_issue():
    result = ids("怀孕后被辞退，还拖欠工资")
    assert "female_protection" in result
    assert "illegal_termination" in result
    assert "wage_arrears" in result


def test_no_match_returns_empty():
    assert detect_issues("今天天气不错") == []


def test_get_playbook_by_id():
    playbook = get_playbook("wage_arrears")
    assert playbook["name"] == "欠薪"
    assert playbook["evidence"]


def test_unknown_playbook_raises():
    with pytest.raises(KeyError):
        get_playbook("nope")
