"""Tests for JinlanTaskAgent."""
from agents.jinlan_task_agent import JinlanTaskAgent


def test_create_and_update_task(tmp_path):
    agent = JinlanTaskAgent(storage_path=tmp_path / "ledger.json")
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


def test_list_filters_by_status_and_keyword(tmp_path):
    agent = JinlanTaskAgent(
        [
            {"id": "1", "title": "财务审计", "owner": "李娜", "status": "progress"},
            {"id": "2", "title": "年终战略规划", "owner": "张明", "status": "done"},
        ],
        storage_path=tmp_path / "ledger.json",
    )
    result = agent.run({"action": "list", "status": "done", "keyword": "张明"})
    assert result["count"] == 1
    assert result["tasks"][0]["title"] == "年终战略规划"


def test_summary_calculates_completion_rate(tmp_path):
    agent = JinlanTaskAgent(
        [
            {"id": "1", "title": "任务一", "owner": "张明", "status": "done"},
            {"id": "2", "title": "任务二", "owner": "李娜", "status": "todo"},
        ],
        storage_path=tmp_path / "ledger.json",
    )
    result = agent.run({"action": "summary"})
    assert result["summary"] == {
        "total": 2,
        "todo": 1,
        "progress": 0,
        "done": 1,
        "completion_rate": 50.0,
    }


def test_invalid_create_inputs(tmp_path):
    agent = JinlanTaskAgent(storage_path=tmp_path / "ledger.json")
    assert agent.run({"action": "create", "title": "", "owner": ""})["status"] == "error"
    assert agent.run(
        {
            "action": "create",
            "title": "任务",
            "owner": "张明",
            "due_date": "2027/01/20",
        }
    )["status"] == "error"


def test_entity_trademark_authorization_and_task_persist(tmp_path):
    ledger_path = tmp_path / "nested" / "ledger.json"
    agent = JinlanTaskAgent(storage_path=ledger_path)
    entity = agent.run(
        {
            "action": "register_entity",
            "name": "锦澜商业管理有限公司",
            "license_number": "91310000TEST000001",
        }
    )["entity"]
    trademark = agent.run(
        {
            "action": "register_trademark",
            "name": "锦澜生活",
            "registration_number": "TM-001",
            "classes": [35, 36],
            "expiry_date": "2030-06-30",
        }
    )["trademark"]
    link = agent.run(
        {
            "action": "link_trademark",
            "entity_id": entity["id"],
            "trademark_id": trademark["id"],
            "scope": "线上零售运营",
            "end_date": "2028-12-31",
        }
    )
    task = agent.run(
        {
            "action": "create",
            "title": "锦澜生活线上店铺运营",
            "owner": "王磊",
            "entity_id": entity["id"],
            "trademark_id": trademark["id"],
        }
    )

    assert link["status"] == "ok"
    assert task["status"] == "ok"
    reloaded = JinlanTaskAgent(storage_path=ledger_path).run({"action": "ledger"})
    assert reloaded["counts"] == {
        "entities": 1,
        "trademarks": 1,
        "authorizations": 1,
        "tasks": 1,
    }
    assert reloaded["entities"][0]["trademarks"][0]["name"] == "锦澜生活"
    assert reloaded["tasks"][0]["entity_id"] == entity["id"]


def test_rejects_duplicate_registration_and_unlinked_task(tmp_path):
    agent = JinlanTaskAgent(storage_path=tmp_path / "ledger.json")
    entity = agent.run(
        {"action": "register_entity", "name": "锦澜一号", "license_number": "CREDIT-001"}
    )["entity"]
    trademark = agent.run(
        {
            "action": "register_trademark",
            "name": "锦澜商标",
            "registration_number": "TM-001",
        }
    )["trademark"]
    duplicate_entity = agent.run(
        {"action": "register_entity", "name": "锦澜二号", "license_number": "CREDIT-001"}
    )
    duplicate_trademark = agent.run(
        {"action": "register_trademark", "name": "重复注册号", "registration_number": "TM-001"}
    )
    assert duplicate_entity["status"] == "error"
    assert duplicate_trademark["status"] == "error"

    result = agent.run(
        {
            "action": "create",
            "title": "未授权任务",
            "owner": "李娜",
            "entity_id": entity["id"],
            "trademark_id": trademark["id"],
        }
    )
    assert result["status"] == "error"


def test_syncs_task_to_github_issue_and_updates_state(tmp_path, monkeypatch):
    agent = JinlanTaskAgent(
        tasks=[
            {
                "id": "1",
                "title": "商标线上运营",
                "owner": "王磊",
                "department": "运营管理部",
                "due_date": "2027-02-01",
                "status": "progress",
                "description": "维护官方店铺",
            }
        ],
        storage_path=tmp_path / "ledger.json",
        github_token="test-token",
        github_repository="jinlan/example",
        auto_sync_github=True,
    )
    calls = []

    def fake_request(method, path, payload):
        calls.append((method, path, payload))
        if method == "POST":
            return {
                "number": 42,
                "html_url": "https://github.com/jinlan/example/issues/42",
                "state": "open",
            }
        return {
            "number": 42,
            "html_url": "https://github.com/jinlan/example/issues/42",
            "state": payload["state"],
        }

    monkeypatch.setattr(agent, "_github_request", fake_request)
    created_issue = agent.run({"action": "sync_task_to_github", "task_id": "1"})
    assert created_issue["status"] == "ok"
    assert calls[0][0:2] == ("POST", "/repos/jinlan/example/issues")
    assert "负责人：王磊" in calls[0][2]["body"]

    agent.run({"action": "update_status", "task_id": "1", "status": "done"})
    assert calls[-1][0] == "PATCH"
    assert calls[-1][2]["state"] == "closed"
    assert calls[-1][1].endswith("/42")
    reloaded = JinlanTaskAgent(storage_path=tmp_path / "ledger.json")
    assert reloaded.tasks["1"]["github_issue_number"] == 42


def test_github_sync_requires_credentials(tmp_path, monkeypatch):
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    monkeypatch.delenv("GITHUB_REPOSITORY", raising=False)
    agent = JinlanTaskAgent(
        tasks=[{"id": "1", "title": "任务", "owner": "李娜", "status": "todo"}],
        storage_path=tmp_path / "ledger.json",
        github_token=None,
        github_repository="jinlan/example",
    )
    result = agent.run({"action": "sync_task_to_github", "task_id": "1"})
    assert result["status"] == "error"
    assert "GITHUB_TOKEN" in result["message"]


def test_github_sync_rejects_invalid_repository(tmp_path):
    agent = JinlanTaskAgent(
        tasks=[{"id": "1", "title": "任务", "owner": "李娜", "status": "todo"}],
        storage_path=tmp_path / "ledger.json",
        github_token="test-token",
        github_repository="../invalid",
    )
    result = agent.run({"action": "sync_task_to_github", "task_id": "1"})
    assert result["status"] == "error"
    assert "owner/repository" in result["message"]
