"""锦澜控股任务智能体。"""
import json
import os
import re
from collections.abc import Iterable
from datetime import date
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .base import BaseAgent


class JinlanTaskAgent(BaseAgent):
    """负责锦澜集团任务的创建、查询、状态更新与进度汇总。"""

    VALID_STATUSES = {"todo", "progress", "done"}

    def __init__(
        self,
        tasks: Iterable[dict] | None = None,
        storage_path: str | Path | None = None,
        github_token: str | None = None,
        github_repository: str | None = None,
        auto_sync_github: bool = False,
    ) -> None:
        super().__init__(
            "jinlan_task_agent",
            system_prompt="You are the Jinlan Holding task management assistant.",
        )
        self.storage_path = Path(storage_path).expanduser() if storage_path else (
            Path.home() / ".jinlan-task" / "ledger.json"
        )
        self.github_token = github_token or os.getenv("GITHUB_TOKEN")
        self.github_repository = github_repository or os.getenv("GITHUB_REPOSITORY")
        self.auto_sync_github = auto_sync_github
        self.entities: dict[str, dict[str, Any]] = {}
        self.trademarks: dict[str, dict[str, Any]] = {}
        self.authorizations: list[dict[str, Any]] = []
        self.tasks: dict[str, dict[str, Any]] = {}
        if self.storage_path.exists():
            self._load()
        else:
            for task in tasks or []:
                task_copy = dict(task)
                if "id" not in task_copy:
                    task_copy["id"] = self._next_id(self.tasks)
                self.tasks[str(task_copy["id"])] = task_copy

    @staticmethod
    def _next_id(collection: dict[str, Any]) -> str:
        if not collection:
            return "1"
        numeric_ids = [int(item_id) for item_id in collection if item_id.isdigit()]
        return str(max(numeric_ids, default=0) + 1)

    def _load(self) -> None:
        with self.storage_path.open(encoding="utf-8") as ledger_file:
            data = json.load(ledger_file)
        self.entities = {str(item["id"]): item for item in data.get("entities", [])}
        self.trademarks = {str(item["id"]): item for item in data.get("trademarks", [])}
        self.authorizations = data.get("authorizations", [])
        self.tasks = {str(item["id"]): item for item in data.get("tasks", [])}

    def _save(self) -> None:
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "entities": list(self.entities.values()),
            "trademarks": list(self.trademarks.values()),
            "authorizations": self.authorizations,
            "tasks": list(self.tasks.values()),
        }
        temporary_path = self.storage_path.with_suffix(f"{self.storage_path.suffix}.tmp")
        with temporary_path.open("w", encoding="utf-8") as ledger_file:
            json.dump(data, ledger_file, ensure_ascii=False, indent=2)
            ledger_file.write("\n")
        temporary_path.replace(self.storage_path)

    def run(self, input_data: dict) -> dict[str, Any]:
        action = str(input_data.get("action", "summary")).strip().lower()
        handlers = {
            "create": self.create_task,
            "list": self.list_tasks,
            "update_status": self.update_status,
            "summary": self.get_summary,
            "register_entity": self.register_entity,
            "list_entities": self.list_entities,
            "register_trademark": self.register_trademark,
            "list_trademarks": self.list_trademarks,
            "link_trademark": self.link_trademark,
            "unlink_trademark": self.unlink_trademark,
            "ledger": self.get_ledger,
            "sync_task_to_github": self.sync_task_to_github,
            "sync_all_to_github": self.sync_all_to_github,
        }
        handler = handlers.get(action)
        if handler is None:
            return {"status": "error", "message": f"不支持的操作：{action}"}
        return handler(input_data)

    def create_task(self, input_data: dict) -> dict[str, Any]:
        title = str(input_data.get("title", "")).strip()
        owner = str(input_data.get("owner", "")).strip()
        if not title or not owner:
            return {"status": "error", "message": "任务名称和负责人不能为空"}

        status = str(input_data.get("status", "todo")).strip()
        if status not in self.VALID_STATUSES:
            return {"status": "error", "message": f"无效任务状态：{status}"}

        due_date = str(input_data.get("due_date", "")).strip()
        if due_date:
            try:
                date.fromisoformat(due_date)
            except ValueError:
                return {"status": "error", "message": "截止日期格式应为 YYYY-MM-DD"}

        task_id = self._next_id(self.tasks)
        entity_id = str(input_data.get("entity_id", "")).strip()
        trademark_id = str(input_data.get("trademark_id", "")).strip()
        if entity_id and entity_id not in self.entities:
            return {"status": "error", "message": f"营业执照主体不存在：{entity_id}"}
        if trademark_id and trademark_id not in self.trademarks:
            return {"status": "error", "message": f"商标不存在：{trademark_id}"}
        if entity_id and trademark_id and not self._has_authorization(entity_id, trademark_id):
            return {"status": "error", "message": "该主体与商标尚未建立运营授权关系"}

        task = {
            "id": task_id,
            "title": title,
            "department": str(input_data.get("department", "集团办公室")).strip(),
            "owner": owner,
            "due_date": due_date,
            "status": status,
            "description": str(input_data.get("description", "")).strip(),
            "entity_id": entity_id or None,
            "trademark_id": trademark_id or None,
        }
        self.tasks[task_id] = task
        self._save()
        self.update_context("last_task", task)
        result = {"status": "ok", "task": task}
        if self.auto_sync_github:
            sync_result = self._sync_task(task)
            if sync_result["status"] != "ok":
                return {"status": "partial", "task": task, "sync_error": sync_result["message"]}
            result["github_issue"] = sync_result["issue"]
        return result

    def list_tasks(self, input_data: dict) -> dict[str, Any]:
        status = str(input_data.get("status", "all")).strip()
        if status != "all" and status not in self.VALID_STATUSES:
            return {"status": "error", "message": f"无效任务状态：{status}"}

        tasks = list(self.tasks.values())
        if status != "all":
            tasks = [task for task in tasks if task.get("status") == status]

        keyword = str(input_data.get("keyword", "")).strip().lower()
        if keyword:
            tasks = [
                task
                for task in tasks
                if keyword in str(task.get("title", "")).lower()
                or keyword in str(task.get("owner", "")).lower()
                or keyword in str(task.get("department", "")).lower()
            ]
        return {"status": "ok", "tasks": tasks, "count": len(tasks)}

    def update_status(self, input_data: dict) -> dict[str, Any]:
        task_id = str(input_data.get("task_id", "")).strip()
        status = str(input_data.get("status", "")).strip()
        task = self.tasks.get(task_id)
        if task is None:
            return {"status": "error", "message": f"任务不存在：{task_id}"}
        if status not in self.VALID_STATUSES:
            return {"status": "error", "message": f"无效任务状态：{status}"}

        task["status"] = status
        self._save()
        self.update_context("last_task", task)
        result = {"status": "ok", "task": task}
        if self.auto_sync_github:
            sync_result = self._sync_task(task)
            if sync_result["status"] != "ok":
                return {"status": "partial", "task": task, "sync_error": sync_result["message"]}
            result["github_issue"] = sync_result["issue"]
        return result

    def get_summary(self, input_data: dict) -> dict[str, Any]:
        del input_data
        counts = {status: 0 for status in ("todo", "progress", "done")}
        for task in self.tasks.values():
            status = task.get("status")
            if status in counts:
                counts[status] += 1

        total = len(self.tasks)
        completion_rate = round(counts["done"] * 100 / total, 1) if total else 0.0
        return {
            "status": "ok",
            "summary": {
                "total": total,
                "todo": counts["todo"],
                "progress": counts["progress"],
                "done": counts["done"],
                "completion_rate": completion_rate,
            },
        }

    def register_entity(self, input_data: dict) -> dict[str, Any]:
        name = str(input_data.get("name", "")).strip()
        if not name:
            return {"status": "error", "message": "营业执照主体名称不能为空"}
        license_number = str(input_data.get("license_number", "")).strip()
        if license_number and any(
            item.get("license_number") == license_number for item in self.entities.values()
        ):
            return {"status": "error", "message": "该统一社会信用代码已登记"}

        entity_id = str(input_data.get("id") or self._next_id(self.entities)).strip()
        if entity_id in self.entities:
            return {"status": "error", "message": f"主体编号已存在：{entity_id}"}
        entity = {
            "id": entity_id,
            "name": name,
            "license_number": license_number,
            "legal_representative": str(input_data.get("legal_representative", "")).strip(),
            "status": str(input_data.get("status", "active")).strip(),
        }
        self.entities[entity_id] = entity
        self._save()
        return {"status": "ok", "entity": entity}

    def list_entities(self, input_data: dict) -> dict[str, Any]:
        del input_data
        entities = []
        for entity in self.entities.values():
            entity_copy = dict(entity)
            entity_copy["trademarks"] = [
                self.trademarks[link["trademark_id"]]
                for link in self.authorizations
                if link["entity_id"] == entity["id"]
                and link["trademark_id"] in self.trademarks
            ]
            entities.append(entity_copy)
        return {"status": "ok", "entities": entities, "count": len(entities)}

    def register_trademark(self, input_data: dict) -> dict[str, Any]:
        name = str(input_data.get("name", "")).strip()
        if not name:
            return {"status": "error", "message": "商标名称不能为空"}
        registration_number = str(input_data.get("registration_number", "")).strip()
        if registration_number and any(
            item.get("registration_number") == registration_number
            for item in self.trademarks.values()
        ):
            return {"status": "error", "message": "该商标注册号已登记"}
        expiry_date = str(input_data.get("expiry_date", "")).strip()
        if expiry_date:
            try:
                date.fromisoformat(expiry_date)
            except ValueError:
                return {"status": "error", "message": "商标有效期格式应为 YYYY-MM-DD"}

        trademark_id = str(input_data.get("id") or self._next_id(self.trademarks)).strip()
        if trademark_id in self.trademarks:
            return {"status": "error", "message": f"商标编号已存在：{trademark_id}"}
        trademark = {
            "id": trademark_id,
            "name": name,
            "registration_number": registration_number,
            "classes": input_data.get("classes", []),
            "expiry_date": expiry_date,
            "status": str(input_data.get("status", "active")).strip(),
        }
        self.trademarks[trademark_id] = trademark
        self._save()
        return {"status": "ok", "trademark": trademark}

    def list_trademarks(self, input_data: dict) -> dict[str, Any]:
        del input_data
        trademarks = []
        for trademark in self.trademarks.values():
            trademark_copy = dict(trademark)
            trademark_copy["operating_entities"] = [
                self.entities[link["entity_id"]]
                for link in self.authorizations
                if link["trademark_id"] == trademark["id"]
                and link["entity_id"] in self.entities
            ]
            trademarks.append(trademark_copy)
        return {"status": "ok", "trademarks": trademarks, "count": len(trademarks)}

    def link_trademark(self, input_data: dict) -> dict[str, Any]:
        entity_id = str(input_data.get("entity_id", "")).strip()
        trademark_id = str(input_data.get("trademark_id", "")).strip()
        if entity_id not in self.entities:
            return {"status": "error", "message": f"营业执照主体不存在：{entity_id}"}
        if trademark_id not in self.trademarks:
            return {"status": "error", "message": f"商标不存在：{trademark_id}"}
        if self._has_authorization(entity_id, trademark_id):
            return {"status": "error", "message": "该主体与商标的运营关系已登记"}

        start_date = str(input_data.get("start_date", "")).strip()
        end_date = str(input_data.get("end_date", "")).strip()
        for field_name, field_value in (("start_date", start_date), ("end_date", end_date)):
            if field_value:
                try:
                    date.fromisoformat(field_value)
                except ValueError:
                    return {"status": "error", "message": f"{field_name} 格式应为 YYYY-MM-DD"}
        if start_date and end_date and end_date < start_date:
            return {"status": "error", "message": "授权结束日期不能早于开始日期"}

        link = {
            "entity_id": entity_id,
            "trademark_id": trademark_id,
            "authorization_type": str(input_data.get("authorization_type", "运营使用")).strip(),
            "scope": str(input_data.get("scope", "")).strip(),
            "start_date": start_date,
            "end_date": end_date,
            "status": str(input_data.get("status", "active")).strip(),
        }
        self.authorizations.append(link)
        self._save()
        return {"status": "ok", "authorization": link}

    def unlink_trademark(self, input_data: dict) -> dict[str, Any]:
        entity_id = str(input_data.get("entity_id", "")).strip()
        trademark_id = str(input_data.get("trademark_id", "")).strip()
        original_count = len(self.authorizations)
        self.authorizations = [
            link for link in self.authorizations
            if (link["entity_id"], link["trademark_id"]) != (entity_id, trademark_id)
        ]
        if len(self.authorizations) == original_count:
            return {"status": "error", "message": "未找到该主体与商标的运营关系"}
        self._save()
        return {"status": "ok", "entity_id": entity_id, "trademark_id": trademark_id}

    def get_ledger(self, input_data: dict) -> dict[str, Any]:
        del input_data
        return {
            "status": "ok",
            "entities": self.list_entities({})["entities"],
            "trademarks": self.list_trademarks({})["trademarks"],
            "authorizations": list(self.authorizations),
            "tasks": list(self.tasks.values()),
            "counts": {
                "entities": len(self.entities),
                "trademarks": len(self.trademarks),
                "authorizations": len(self.authorizations),
                "tasks": len(self.tasks),
            },
        }

    def _has_authorization(self, entity_id: str, trademark_id: str) -> bool:
        return any(
            link["entity_id"] == entity_id and link["trademark_id"] == trademark_id
            for link in self.authorizations
        )

    def sync_task_to_github(self, input_data: dict) -> dict[str, Any]:
        task_id = str(input_data.get("task_id", "")).strip()
        task = self.tasks.get(task_id)
        if task is None:
            return {"status": "error", "message": f"任务不存在：{task_id}"}
        return self._sync_task(task)

    def sync_all_to_github(self, input_data: dict) -> dict[str, Any]:
        del input_data
        synced = []
        errors = []
        for task in self.tasks.values():
            result = self._sync_task(task)
            if result["status"] == "ok":
                synced.append(result["issue"])
            else:
                errors.append({"task_id": task["id"], "message": result["message"]})
        return {
            "status": "error" if errors else "ok",
            "synced": synced,
            "errors": errors,
            "count": len(synced),
        }

    def _sync_task(self, task: dict[str, Any]) -> dict[str, Any]:
        if not self.github_token or not self.github_repository:
            return {
                "status": "error",
                "message": "请配置 GITHUB_TOKEN 和 GITHUB_REPOSITORY 后再同步",
            }
        repository_segment = r"[A-Za-z0-9](?:[A-Za-z0-9_.-]*[A-Za-z0-9])?"
        repository_pattern = f"{repository_segment}/{repository_segment}"
        if not re.fullmatch(repository_pattern, self.github_repository):
            return {
                "status": "error",
                "message": "GITHUB_REPOSITORY 格式应为 owner/repository",
            }

        payload = {"title": task["title"], "body": self._issue_body(task)}
        try:
            if task.get("github_issue_number"):
                issue = self._github_request(
                    "PATCH",
                    f"/repos/{self.github_repository}/issues/{task['github_issue_number']}",
                    {**payload, "state": "closed" if task["status"] == "done" else "open"},
                )
            else:
                issue = self._github_request(
                    "POST", f"/repos/{self.github_repository}/issues", payload
                )
                task["github_issue_number"] = issue["number"]
                task["github_issue_url"] = issue["html_url"]
                self._save()
                if task["status"] == "done":
                    issue = self._github_request(
                        "PATCH",
                        f"/repos/{self.github_repository}/issues/{issue['number']}",
                        {"state": "closed"},
                    )
        except (HTTPError, URLError, TimeoutError, OSError, RuntimeError) as error:
            return {"status": "error", "message": f"GitHub Issue 同步失败：{error}"}

        task["github_issue_number"] = issue["number"]
        task["github_issue_url"] = issue["html_url"]
        self._save()
        return {
            "status": "ok",
            "issue": {
                "number": issue["number"],
                "url": issue["html_url"],
                "state": issue["state"],
            },
        }

    def _issue_body(self, task: dict[str, Any]) -> str:
        entity = self.entities.get(str(task.get("entity_id") or ""), {})
        trademark = self.trademarks.get(str(task.get("trademark_id") or ""), {})
        lines = [
            "此 Issue 由锦澜控股本地运营台账同步生成。",
            "",
            f"- 状态：{task['status']}",
            f"- 负责人：{task.get('owner', '')}",
            f"- 部门：{task.get('department', '')}",
            f"- 截止日期：{task.get('due_date', '') or '未设置'}",
            f"- 营业执照主体：{entity.get('name', '未关联')}",
            f"- 商标：{trademark.get('name', '未关联')}",
        ]
        description = str(task.get("description", "")).strip()
        if description:
            lines.extend(["", "任务说明：", description])
        return "\n".join(lines)

    def _github_request(self, method: str, path: str, payload: dict) -> dict[str, Any]:
        request = Request(
            f"https://api.github.com{path}",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {self.github_token}",
                "X-GitHub-Api-Version": "2022-11-28",
                "Content-Type": "application/json",
            },
            method=method,
        )
        try:
            with urlopen(request, timeout=15) as response:
                return json.loads(response.read().decode("utf-8"))
        except HTTPError as error:
            details = error.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"HTTP {error.code}: {details}") from error
