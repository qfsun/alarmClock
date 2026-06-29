from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from datetime import datetime, time, timedelta
from typing import Iterable, List, Optional


TIME_FORMAT = "%Y-%m-%d %H:%M:%S"
DAY_SECONDS = 24 * 60 * 60
SCHEDULE_ONCE = "once"
SCHEDULE_INTERVAL = "interval"
SCHEDULE_DAILY = "daily"
SCHEDULE_WEEKLY = "weekly"


def parse_time_of_day(value: str) -> time:
    return datetime.strptime(value, "%H:%M:%S").time()


def next_daily_run(now: datetime, time_of_day: str) -> datetime:
    selected = parse_time_of_day(time_of_day)
    candidate = datetime.combine(now.date(), selected)
    if candidate <= now:
        candidate += timedelta(days=1)
    return candidate


def next_weekly_run(now: datetime, time_of_day: str, weekdays: list[int]) -> datetime:
    if not weekdays:
        raise ValueError("每周执行至少需要选择一个星期。")
    selected = parse_time_of_day(time_of_day)
    normalized = sorted(set(weekdays))
    for days_ahead in range(8):
        candidate_date = now.date() + timedelta(days=days_ahead)
        if candidate_date.weekday() not in normalized:
            continue
        candidate = datetime.combine(candidate_date, selected)
        if candidate > now:
            return candidate
    raise ValueError("无法计算下一次每周执行时间。")


@dataclass(eq=True)
class ReminderTask:
    task_id: str
    title: str
    content: str
    run_at: datetime
    enabled: bool = True
    repeat_minutes: Optional[int] = None
    schedule_type: str = SCHEDULE_ONCE
    time_of_day: Optional[str] = None
    weekdays: list[int] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.repeat_minutes and self.schedule_type == SCHEDULE_ONCE:
            self.schedule_type = SCHEDULE_INTERVAL
        if self.schedule_type in (SCHEDULE_DAILY, SCHEDULE_WEEKLY) and not self.time_of_day:
            self.time_of_day = self.run_at.strftime("%H:%M:%S")

    def is_due(self, now: datetime) -> bool:
        return self.enabled and self.run_at <= now

    def acknowledge(self, now: datetime) -> None:
        if self.schedule_type == SCHEDULE_INTERVAL and self.repeat_minutes and self.repeat_minutes > 0:
            self.run_at = now + timedelta(minutes=self.repeat_minutes)
            self.enabled = True
            return
        if self.schedule_type == SCHEDULE_DAILY and self.time_of_day:
            self.run_at = next_daily_run(now, self.time_of_day)
            self.enabled = True
            return
        if self.schedule_type == SCHEDULE_WEEKLY and self.time_of_day:
            self.run_at = next_weekly_run(now, self.time_of_day, self.weekdays)
            self.enabled = True
            return
        self.enabled = False

    def to_dict(self) -> dict:
        return {
            "id": self.task_id,
            "title": self.title,
            "content": self.content,
            "run_at": self.run_at.strftime(TIME_FORMAT),
            "enabled": self.enabled,
            "repeat_minutes": self.repeat_minutes,
            "schedule_type": self.schedule_type,
            "time_of_day": self.time_of_day,
            "weekdays": self.weekdays,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "ReminderTask":
        repeat_minutes = data.get("repeat_minutes")
        schedule_type = data.get("schedule_type")
        if not schedule_type:
            schedule_type = SCHEDULE_INTERVAL if repeat_minutes else SCHEDULE_ONCE
        return cls(
            task_id=str(data["id"]),
            title=str(data["title"]),
            content=str(data.get("content", "")),
            run_at=datetime.strptime(str(data["run_at"]), TIME_FORMAT),
            enabled=bool(data.get("enabled", True)),
            repeat_minutes=repeat_minutes,
            schedule_type=str(schedule_type),
            time_of_day=data.get("time_of_day"),
            weekdays=[int(day) for day in data.get("weekdays", [])],
        )


def due_tasks(tasks: Iterable[ReminderTask], now: datetime) -> List[ReminderTask]:
    return [task for task in tasks if task.is_due(now)]


class TaskStore:
    def __init__(self, path: str) -> None:
        self.path = path

    def load(self) -> List[ReminderTask]:
        if not os.path.exists(self.path):
            return []
        with open(self.path, "r", encoding="utf-8") as file:
            data = json.load(file)
        if not isinstance(data, list):
            raise ValueError("Task file must contain a JSON array.")
        return [ReminderTask.from_dict(item) for item in data]

    def save(self, tasks: Iterable[ReminderTask]) -> None:
        folder = os.path.dirname(self.path)
        if folder:
            os.makedirs(folder, exist_ok=True)
        with open(self.path, "w", encoding="utf-8") as file:
            json.dump([task.to_dict() for task in tasks], file, ensure_ascii=False, indent=2)
