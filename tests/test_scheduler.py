import json
import os
import unittest
from datetime import datetime, timedelta

from scheduler import ReminderTask, TaskStore, due_tasks, next_daily_run, next_weekly_run
from ui_model import build_task_rows, parse_repeat_minutes
from app_config import APP_TITLE, ICON_FILENAME
from tray_state import TrayState


TEST_TMP = os.path.join(os.path.dirname(__file__), "_tmp")


class SchedulerTests(unittest.TestCase):
    def setUp(self):
        os.makedirs(TEST_TMP, exist_ok=True)

    def test_returns_enabled_task_when_run_time_has_passed(self):
        now = datetime(2026, 6, 15, 9, 0, 0)
        task = ReminderTask(
            task_id="a",
            title="Meeting",
            content="Daily standup",
            run_at=now - timedelta(minutes=1),
        )

        self.assertEqual(due_tasks([task], now), [task])

    def test_ignores_disabled_task_even_when_run_time_has_passed(self):
        now = datetime(2026, 6, 15, 9, 0, 0)
        task = ReminderTask(
            task_id="a",
            title="Meeting",
            content="Daily standup",
            run_at=now - timedelta(minutes=1),
            enabled=False,
        )

        self.assertEqual(due_tasks([task], now), [])

    def test_acknowledge_disables_one_time_task(self):
        now = datetime(2026, 6, 15, 9, 0, 0)
        task = ReminderTask(
            task_id="a",
            title="One time",
            content="Only once",
            run_at=now,
        )

        task.acknowledge(now)

        self.assertFalse(task.enabled)
        self.assertEqual(task.run_at, now)

    def test_acknowledge_moves_repeating_task_forward_from_now(self):
        now = datetime(2026, 6, 15, 9, 0, 0)
        task = ReminderTask(
            task_id="a",
            title="Stretch",
            content="Take a break",
            run_at=now - timedelta(minutes=20),
            schedule_type="interval",
            repeat_minutes=30,
        )

        task.acknowledge(now)

        self.assertTrue(task.enabled)
        self.assertEqual(task.run_at, now + timedelta(minutes=30))

    def test_next_daily_run_uses_today_when_time_is_future(self):
        now = datetime(2026, 6, 15, 9, 0, 0)

        self.assertEqual(next_daily_run(now, "10:30:00"), datetime(2026, 6, 15, 10, 30, 0))

    def test_next_daily_run_uses_tomorrow_when_time_has_passed(self):
        now = datetime(2026, 6, 15, 11, 0, 0)

        self.assertEqual(next_daily_run(now, "10:30:00"), datetime(2026, 6, 16, 10, 30, 0))

    def test_next_weekly_run_uses_next_selected_weekday(self):
        monday = datetime(2026, 6, 15, 11, 0, 0)

        self.assertEqual(next_weekly_run(monday, "10:30:00", [2, 4]), datetime(2026, 6, 17, 10, 30, 0))

    def test_acknowledge_moves_daily_task_to_next_day(self):
        now = datetime(2026, 6, 15, 11, 0, 0)
        task = ReminderTask(
            task_id="daily",
            title="Daily",
            content="Every day",
            run_at=now - timedelta(minutes=1),
            schedule_type="daily",
            time_of_day="10:30:00",
        )

        task.acknowledge(now)

        self.assertTrue(task.enabled)
        self.assertEqual(task.run_at, datetime(2026, 6, 16, 10, 30, 0))

    def test_acknowledge_moves_weekly_task_to_next_selected_weekday(self):
        monday = datetime(2026, 6, 15, 11, 0, 0)
        task = ReminderTask(
            task_id="weekly",
            title="Weekly",
            content="Every week",
            run_at=monday - timedelta(minutes=1),
            schedule_type="weekly",
            time_of_day="10:30:00",
            weekdays=[2, 4],
        )

        task.acknowledge(monday)

        self.assertTrue(task.enabled)
        self.assertEqual(task.run_at, datetime(2026, 6, 17, 10, 30, 0))

    def test_store_round_trips_tasks_as_json(self):
        original = ReminderTask(
            task_id="a",
            title="Water",
            content="Drink water",
            run_at=datetime(2026, 6, 15, 10, 30, 0),
            schedule_type="interval",
            repeat_minutes=60,
        )
        path = os.path.join(TEST_TMP, "round_trip_tasks.json")
        store = TaskStore(path)

        store.save([original])
        loaded = store.load()

        self.assertEqual(loaded, [original])

    def test_store_returns_empty_list_when_file_is_missing(self):
        store = TaskStore(os.path.join(TEST_TMP, "missing.json"))

        self.assertEqual(store.load(), [])

    def test_store_raises_value_error_for_invalid_json_shape(self):
        path = os.path.join(TEST_TMP, "invalid_tasks.json")
        with open(path, "w", encoding="utf-8") as file:
            json.dump({"bad": "shape"}, file)

        store = TaskStore(path)

        with self.assertRaises(ValueError):
            store.load()

    def test_build_task_rows_adds_sequence_numbers_after_sorting_by_time(self):
        later = ReminderTask(
            task_id="later",
            title="Later",
            content="Second",
            run_at=datetime(2026, 6, 15, 11, 0, 0),
        )
        earlier = ReminderTask(
            task_id="earlier",
            title="Earlier",
            content="First",
            run_at=datetime(2026, 6, 15, 10, 0, 0),
            repeat_minutes=15,
        )

        rows = build_task_rows([later, earlier])

        self.assertEqual(rows[0].sequence, 1)
        self.assertEqual(rows[0].task_id, "earlier")
        self.assertEqual(rows[0].repeat_text, "每 15 分钟")
        self.assertEqual(rows[1].sequence, 2)
        self.assertEqual(rows[1].task_id, "later")

    def test_parse_repeat_minutes_returns_none_when_repeat_is_disabled(self):
        self.assertIsNone(parse_repeat_minutes(False, "30"))

    def test_parse_repeat_minutes_requires_positive_integer_when_repeat_is_enabled(self):
        self.assertEqual(parse_repeat_minutes(True, "45"), 45)
        with self.assertRaises(ValueError):
            parse_repeat_minutes(True, "0")
        with self.assertRaises(ValueError):
            parse_repeat_minutes(True, "abc")

    def test_app_config_uses_chinese_display_name_and_alarm_icon(self):
        self.assertEqual(APP_TITLE, "任务提醒工具")
        self.assertEqual(ICON_FILENAME, "alarm.ico")

    def test_close_button_hides_window_without_exiting(self):
        state = TrayState()

        state.hide_to_tray()

        self.assertFalse(state.window_visible)
        self.assertFalse(state.should_exit)

    def test_tray_exit_marks_application_for_shutdown(self):
        state = TrayState()

        state.request_exit()

        self.assertFalse(state.window_visible)
        self.assertTrue(state.should_exit)


if __name__ == "__main__":
    unittest.main()
