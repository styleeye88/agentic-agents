"""锦澜控股任务智能体。"""
from collections.abc import Iterable
from datetime import date
from typing import Any

from .base import BaseAgent


class JinlanTaskAgent(BaseAgent):
    """负责锦澜集团任务的创建、查询、状态更新与进度汇总。"""

    VALID_STATUSES = {"todo", "progress", "done"}

    def __init__(self, tasks: Iterable[dict] | None = None) -> None:
        super().__init__(
            "jinlan_task_agent",
            system_prompt="You are the Jinlan Holding task management assistant.",
        )
        self.tasks: dict[str, dict[str, Any]] = {}
        for task in tasks or []:
            task_copy = dict(task)
            if "id" not in task_copy:
                task_copy["id"] = self._next_id()
            self.tasks[str(task_copy["id"])] = task_copy

    def _next_id(self) -> str:
        if not self.tasks:
            return "1"
        return str(max((int(task_id) for task_id in self.tasks), default=0) + 1)

    def run(self, input_data: dict) -> dict[str, Any]:
        action = str(input_data.get("action", "summary")).strip().lower()
        handlers = {
            "create": self.create_task,
            "list": self.list_tasks,
            "update_status": self.update_status,
            "summary": self.get_summary,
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

        task_id = self._next_id()
        task = {
            "id": task_id,
            "title": title,
            "department": str(input_data.get("department", "集团办公室")).strip(),
            "owner": owner,
            "due_date": due_date,
            "status": status,
            "description": str(input_data.get("description", "")).strip(),
        }
        self.tasks[task_id] = task
        self.update_context("last_task", task)
        return {"status": "ok", "task": task}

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
        self.update_context("last_task", task)
        return {"status": "ok", "task": task}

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
