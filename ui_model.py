from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Optional

from scheduler import (
    SCHEDULE_DAILY,
    SCHEDULE_INTERVAL,
    SCHEDULE_ONCE,
    SCHEDULE_WEEKLY,
    TIME_FORMAT,
    ReminderTask,
)


WEEKDAY_NAMES = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]


@dataclass(frozen=True)
class TaskRow:
    sequence: int
    task_id: str
    title: str
    run_at_text: str
    repeat_text: str
    enabled_text: str


def parse_repeat_minutes(enabled: bool, value: str) -> Optional[int]:
    if not enabled:
        return None
    try:
        minutes = int(value)
    except ValueError as exc:
        raise ValueError("循环间隔必须是正整数分钟。") from exc
    if minutes <= 0:
        raise ValueError("循环间隔必须大于 0。")
    return minutes


def schedule_text(task: ReminderTask) -> str:
    if task.schedule_type == SCHEDULE_DAILY:
        return f"每天 {task.time_of_day or task.run_at.strftime('%H:%M:%S')}"
    if task.schedule_type == SCHEDULE_WEEKLY:
        days = "、".join(WEEKDAY_NAMES[index] for index in task.weekdays if 0 <= index <= 6)
        return f"每周 {days} {task.time_of_day or task.run_at.strftime('%H:%M:%S')}"
    if task.schedule_type == SCHEDULE_INTERVAL:
        return f"每 {task.repeat_minutes} 分钟" if task.repeat_minutes else "间隔循环"
    if task.schedule_type == SCHEDULE_ONCE:
        return "指定日期时间"
    return "不循环"


def build_task_rows(tasks: Iterable[ReminderTask]) -> list[TaskRow]:
    rows: list[TaskRow] = []
    for sequence, task in enumerate(sorted(tasks, key=lambda item: item.run_at), start=1):
        rows.append(
            TaskRow(
                sequence=sequence,
                task_id=task.task_id,
                title=task.title,
                run_at_text=task.run_at.strftime(TIME_FORMAT),
                repeat_text=schedule_text(task),
                enabled_text="启用" if task.enabled else "停用",
            )
        )
    return rows
