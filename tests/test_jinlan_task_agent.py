"""Tests for JinlanTaskAgent."""
from agents.jinlan_task_agent import JinlanTaskAgent


def test_create_and_update_task():
    agent = JinlanTaskAgent()
    created = agent.run(
        {
            "action": "create",
            "title": "集团月度工作会议",
            "department": "集团办公室",
            "owner": "孙悦",
            "due_date": "2027-01-20",
            "status": "todo",
        }
    )
    assert created["status"] == "ok"
    assert created["task"]["id"] == "1"

    updated = agent.run(
        {"action": "update_status", "task_id": "1", "status": "done"}
    )
    assert updated["task"]["status"] == "done"


def test_list_filters_by_status_and_keyword():
    agent = JinlanTaskAgent(
        [
            {"id": "1", "title": "财务审计", "owner": "李娜", "status": "progress"},
            {"id": "2", "title": "年终战略规划", "owner": "张明", "status": "done"},
        ]
    )
    result = agent.run({"action": "list", "status": "done", "keyword": "张明"})
    assert result["count"] == 1
    assert result["tasks"][0]["title"] == "年终战略规划"


def test_summary_calculates_completion_rate():
    agent = JinlanTaskAgent(
        [
            {"id": "1", "title": "任务一", "owner": "张明", "status": "done"},
            {"id": "2", "title": "任务二", "owner": "李娜", "status": "todo"},
        ]
    )
    result = agent.run({"action": "summary"})
    assert result["summary"] == {
        "total": 2,
        "todo": 1,
        "progress": 0,
        "done": 1,
        "completion_rate": 50.0,
    }


def test_invalid_create_inputs():
    agent = JinlanTaskAgent()
    assert agent.run({"action": "create", "title": "", "owner": ""})["status"] == "error"
    assert agent.run(
        {
            "action": "create",
            "title": "任务",
            "owner": "张明",
            "due_date": "2027/01/20",
        }
    )["status"] == "error"
