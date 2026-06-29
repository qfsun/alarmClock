from __future__ import annotations

import os
import sys
import threading
import uuid
from datetime import datetime
import tkinter as tk
from tkinter import messagebox, ttk
import pystray
from PIL import Image

from app_config import (
    APP_BG,
    APP_TITLE,
    BORDER,
    ICON_FILENAME,
    PANEL_BG,
    PRIMARY_BLUE,
    PRIMARY_BLUE_DARK,
    SELECT_BG,
    SKY_BLUE,
    TEXT_DARK,
    TEXT_MUTED,
)
from scheduler import (
    SCHEDULE_DAILY,
    SCHEDULE_INTERVAL,
    SCHEDULE_ONCE,
    SCHEDULE_WEEKLY,
    TIME_FORMAT,
    ReminderTask,
    TaskStore,
    due_tasks,
    next_daily_run,
    next_weekly_run,
)
from ui_model import WEEKDAY_NAMES, build_task_rows, parse_repeat_minutes
from tray_state import TrayState


if getattr(sys, "frozen", False):
    APP_DIR = os.path.dirname(os.path.abspath(sys.executable))
    RESOURCE_DIR = getattr(sys, "_MEIPASS", APP_DIR)
else:
    APP_DIR = os.path.dirname(os.path.abspath(__file__))
    RESOURCE_DIR = APP_DIR

TASK_FILE = os.path.join(APP_DIR, "tasks.json")
ICON_PATH = os.path.join(RESOURCE_DIR, "assets", ICON_FILENAME)
CHECK_INTERVAL_MS = 1000
FONT = ("Microsoft YaHei UI", 10)

MODE_LABELS = {
    SCHEDULE_ONCE: "指定日期时间",
    SCHEDULE_DAILY: "每天执行",
    SCHEDULE_WEEKLY: "每周执行",
    SCHEDULE_INTERVAL: "间隔循环",
}


def apply_icon(window: tk.Tk | tk.Toplevel) -> None:
    if os.path.exists(ICON_PATH):
        try:
            window.iconbitmap(ICON_PATH)
        except tk.TclError:
            pass


def configure_styles(root: tk.Tk) -> None:
    root.configure(bg=APP_BG)
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure(".", font=FONT, background=APP_BG, foreground=TEXT_DARK)
    style.configure("Panel.TFrame", background=PANEL_BG)
    style.configure("PanelTitle.TLabel", background=PANEL_BG, foreground=TEXT_DARK, font=("Microsoft YaHei UI", 12, "bold"))
    style.configure("Muted.TLabel", background=PANEL_BG, foreground=TEXT_MUTED)
    style.configure("Field.TLabel", background=PANEL_BG, foreground=TEXT_DARK)
    style.configure("TEntry", fieldbackground="white", bordercolor=BORDER, lightcolor=BORDER, darkcolor=BORDER, padding=6)
    style.configure("TSpinbox", fieldbackground="white", bordercolor=BORDER, lightcolor=BORDER, darkcolor=BORDER, padding=5)
    style.configure("Primary.TButton", background=PRIMARY_BLUE, foreground="white", borderwidth=0, focusthickness=0, padding=(16, 8))
    style.map("Primary.TButton", background=[("active", PRIMARY_BLUE_DARK), ("pressed", PRIMARY_BLUE_DARK)])
    style.configure("Soft.TButton", background=SKY_BLUE, foreground=PRIMARY_BLUE_DARK, borderwidth=0, padding=(14, 8))
    style.map("Soft.TButton", background=[("active", "#d9ecff"), ("pressed", "#c7e2ff")])
    style.configure("Danger.TButton", background="#fff1f0", foreground="#c0392b", borderwidth=0, padding=(14, 8))
    style.map("Danger.TButton", background=[("active", "#ffe0dc")])
    style.configure("Treeview", background="white", fieldbackground="white", foreground=TEXT_DARK, rowheight=34, bordercolor=BORDER, borderwidth=1)
    style.configure("Treeview.Heading", background=SKY_BLUE, foreground=TEXT_DARK, font=("Microsoft YaHei UI", 10, "bold"), padding=(8, 8))
    style.map("Treeview", background=[("selected", SELECT_BG)], foreground=[("selected", TEXT_DARK)])


def center_on_screen(window: tk.Toplevel) -> None:
    window.update_idletasks()
    width = window.winfo_reqwidth()
    height = window.winfo_reqheight()
    x = max((window.winfo_screenwidth() - width) // 2, 20)
    y = max((window.winfo_screenheight() - height) // 2, 20)
    window.geometry(f"{width}x{height}+{x}+{y}")


class TaskFormDialog:
    def __init__(self, parent: tk.Tk | tk.Toplevel, title: str, task: ReminderTask | None = None) -> None:
        self.dialog = tk.Toplevel(parent)
        self.dialog.title(title)
        self.dialog.configure(bg=APP_BG)
        self.dialog.resizable(False, False)
        self.dialog.transient(parent)
        self.dialog.grab_set()
        apply_icon(self.dialog)

        now = datetime.now()
        base = task.run_at if task else now
        self.result: dict | None = None
        self.title_var = tk.StringVar(value=task.title if task else "")
        self.mode_var = tk.StringVar(value=task.schedule_type if task else SCHEDULE_ONCE)
        self.repeat_minutes_var = tk.StringVar(value=str(task.repeat_minutes if task and task.repeat_minutes else 30))
        self.year_var = tk.IntVar(value=base.year)
        self.month_var = tk.IntVar(value=base.month)
        self.day_var = tk.IntVar(value=base.day)
        self.hour_var = tk.IntVar(value=base.hour)
        self.minute_var = tk.IntVar(value=base.minute)
        self.second_var = tk.IntVar(value=base.second)
        self.weekday_vars = [tk.BooleanVar(value=task is not None and index in task.weekdays) for index in range(7)]

        self._build(task.content if task else "")
        self._sync_mode_visibility()
        center_on_screen(self.dialog)
        self.dialog.wait_window()

    def _build(self, content: str) -> None:
        shell = ttk.Frame(self.dialog, style="Panel.TFrame", padding=18)
        shell.grid(row=0, column=0, padx=12, pady=12, sticky="nsew")
        shell.columnconfigure(1, weight=1)

        ttk.Label(shell, text="任务信息", style="PanelTitle.TLabel").grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 12))
        ttk.Label(shell, text="标题", style="Field.TLabel").grid(row=1, column=0, padx=(0, 12), pady=8, sticky="w")
        ttk.Entry(shell, width=44, textvariable=self.title_var).grid(row=1, column=1, columnspan=2, pady=8, sticky="ew")

        ttk.Label(shell, text="执行方式", style="Field.TLabel").grid(row=2, column=0, padx=(0, 12), pady=8, sticky="w")
        mode_frame = ttk.Frame(shell, style="Panel.TFrame")
        mode_frame.grid(row=2, column=1, columnspan=2, pady=8, sticky="w")
        for mode, text in MODE_LABELS.items():
            ttk.Radiobutton(mode_frame, text=text, value=mode, variable=self.mode_var, command=self._sync_mode_visibility).pack(side="left", padx=(0, 14))

        ttk.Label(shell, text="时间", style="Field.TLabel").grid(row=3, column=0, padx=(0, 12), pady=8, sticky="nw")
        self.time_panel = ttk.Frame(shell, style="Panel.TFrame")
        self.time_panel.grid(row=3, column=1, columnspan=2, pady=8, sticky="w")
        self._picker_field(self.time_panel, "年", self.year_var, 2000, 2099, 0)
        self._picker_field(self.time_panel, "月", self.month_var, 1, 12, 1)
        self._picker_field(self.time_panel, "日", self.day_var, 1, 31, 2)
        self._picker_field(self.time_panel, "时", self.hour_var, 0, 23, 3)
        self._picker_field(self.time_panel, "分", self.minute_var, 0, 59, 4)
        self._picker_field(self.time_panel, "秒", self.second_var, 0, 59, 5)

        self.weekly_panel = ttk.Frame(shell, style="Panel.TFrame")
        self.weekly_panel.grid(row=4, column=1, columnspan=2, pady=4, sticky="w")
        for index, name in enumerate(WEEKDAY_NAMES):
            ttk.Checkbutton(self.weekly_panel, text=name, variable=self.weekday_vars[index]).pack(side="left", padx=(0, 10))

        self.interval_panel = ttk.Frame(shell, style="Panel.TFrame")
        self.interval_panel.grid(row=5, column=1, columnspan=2, pady=4, sticky="w")
        ttk.Label(self.interval_panel, text="循环间隔", style="Field.TLabel").pack(side="left", padx=(0, 8))
        ttk.Spinbox(self.interval_panel, from_=1, to=10080, width=9, textvariable=self.repeat_minutes_var).pack(side="left")
        ttk.Label(self.interval_panel, text="分钟", style="Muted.TLabel").pack(side="left", padx=(6, 0))

        ttk.Label(shell, text="内容", style="Field.TLabel").grid(row=6, column=0, padx=(0, 12), pady=8, sticky="nw")
        self.content_text = tk.Text(shell, width=58, height=6, wrap="word", bg="white", fg=TEXT_DARK, relief="solid", bd=1, highlightthickness=1, highlightbackground=BORDER, font=FONT)
        self.content_text.grid(row=6, column=1, columnspan=2, pady=8, sticky="ew")
        self.content_text.insert("1.0", content)

        buttons = ttk.Frame(shell, style="Panel.TFrame")
        buttons.grid(row=7, column=0, columnspan=3, pady=(18, 0), sticky="e")
        ttk.Button(buttons, text="保存", style="Primary.TButton", command=self._save).pack(side="left", padx=5)
        ttk.Button(buttons, text="取消", style="Soft.TButton", command=self.dialog.destroy).pack(side="left", padx=5)

    def _picker_field(self, parent: ttk.Frame, label: str, variable: tk.IntVar, start: int, end: int, column: int) -> None:
        box = ttk.Frame(parent, style="Panel.TFrame")
        box.grid(row=0, column=column, padx=(0, 10), sticky="w")
        ttk.Label(box, text=label, style="Muted.TLabel").pack(anchor="w", pady=(0, 3))
        tk.Spinbox(
            box,
            from_=start,
            to=end,
            width=6,
            textvariable=variable,
            bg="white",
            fg=TEXT_DARK,
            relief="solid",
            bd=1,
            highlightthickness=1,
            highlightbackground=BORDER,
            font=FONT,
        ).pack(anchor="w")

    def _sync_mode_visibility(self) -> None:
        mode = self.mode_var.get()
        for child in self.time_panel.winfo_children()[:3]:
            if mode in (SCHEDULE_DAILY, SCHEDULE_WEEKLY):
                child.grid_remove()
            else:
                child.grid()
        if mode == SCHEDULE_WEEKLY:
            self.weekly_panel.grid()
        else:
            self.weekly_panel.grid_remove()
        if mode == SCHEDULE_INTERVAL:
            self.interval_panel.grid()
        else:
            self.interval_panel.grid_remove()
        self._resize_to_content()

    def _resize_to_content(self) -> None:
        self.dialog.update_idletasks()
        width = self.dialog.winfo_reqwidth()
        height = self.dialog.winfo_reqheight()
        x = self.dialog.winfo_x()
        y = self.dialog.winfo_y()
        max_x = max(self.dialog.winfo_screenwidth() - width - 12, 12)
        max_y = max(self.dialog.winfo_screenheight() - height - 48, 12)
        self.dialog.geometry(f"{width}x{height}+{min(max(x, 12), max_x)}+{min(max(y, 12), max_y)}")

    def _time_of_day(self) -> str:
        return f"{self.hour_var.get():02d}:{self.minute_var.get():02d}:{self.second_var.get():02d}"

    def _selected_datetime(self) -> datetime:
        return datetime(
            self.year_var.get(),
            self.month_var.get(),
            self.day_var.get(),
            self.hour_var.get(),
            self.minute_var.get(),
            self.second_var.get(),
        )

    def _save(self) -> None:
        title = self.title_var.get().strip()
        if not title:
            messagebox.showwarning("缺少标题", "请填写提醒标题。", parent=self.dialog)
            return

        mode = self.mode_var.get()
        try:
            time_of_day = self._time_of_day()
            repeat_minutes = None
            weekdays: list[int] = []
            if mode == SCHEDULE_ONCE:
                run_at = self._selected_datetime()
            elif mode == SCHEDULE_INTERVAL:
                run_at = self._selected_datetime()
                repeat_minutes = parse_repeat_minutes(True, self.repeat_minutes_var.get())
            elif mode == SCHEDULE_DAILY:
                run_at = next_daily_run(datetime.now(), time_of_day)
            elif mode == SCHEDULE_WEEKLY:
                weekdays = [index for index, variable in enumerate(self.weekday_vars) if variable.get()]
                run_at = next_weekly_run(datetime.now(), time_of_day, weekdays)
            else:
                raise ValueError("未知执行方式。")
        except ValueError as exc:
            messagebox.showwarning("任务时间错误", str(exc), parent=self.dialog)
            return

        self.result = {
            "title": title,
            "content": self.content_text.get("1.0", "end").strip(),
            "run_at": run_at,
            "repeat_minutes": repeat_minutes,
            "schedule_type": mode,
            "time_of_day": time_of_day if mode in (SCHEDULE_DAILY, SCHEDULE_WEEKLY) else None,
            "weekdays": weekdays,
        }
        self.dialog.destroy()


class ClarkTimerApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title(APP_TITLE)
        self.root.geometry("940x560")
        self.root.minsize(840, 500)
        configure_styles(root)
        apply_icon(root)

        self.store = TaskStore(TASK_FILE)
        self.tasks = self._load_tasks()
        self.active_reminders: set[str] = set()
        self.tray_state = TrayState()
        self.tray_icon: pystray.Icon | None = None

        self._build_ui()
        self._refresh_task_list()
        self._setup_tray()
        self.root.protocol("WM_DELETE_WINDOW", self.hide_to_tray)
        self._schedule_check()

    def _load_tasks(self) -> list[ReminderTask]:
        try:
            return self.store.load()
        except Exception as exc:
            messagebox.showerror("读取任务失败", f"tasks.json 格式有误：\n{exc}")
            return []

    def _build_ui(self) -> None:
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)

        panel = ttk.Frame(self.root, style="Panel.TFrame", padding=18)
        panel.grid(row=0, column=0, padx=18, pady=18, sticky="nsew")
        panel.columnconfigure(0, weight=1)
        panel.rowconfigure(1, weight=1)
        ttk.Label(panel, text="任务列表", style="PanelTitle.TLabel").grid(row=0, column=0, sticky="w", pady=(0, 12))

        columns = ("seq", "title", "run_at", "repeat", "enabled")
        self.task_tree = ttk.Treeview(panel, columns=columns, show="headings", selectmode="browse")
        self.task_tree.heading("seq", text="序号")
        self.task_tree.heading("title", text="标题")
        self.task_tree.heading("run_at", text="下次执行")
        self.task_tree.heading("repeat", text="执行方式")
        self.task_tree.heading("enabled", text="状态")
        self.task_tree.column("seq", width=64, anchor="center", stretch=False)
        self.task_tree.column("title", width=300)
        self.task_tree.column("run_at", width=180, anchor="center")
        self.task_tree.column("repeat", width=220, anchor="center")
        self.task_tree.column("enabled", width=90, anchor="center")
        self.task_tree.grid(row=1, column=0, sticky="nsew")
        self.task_tree.bind("<Double-1>", self._handle_double_click)

        scrollbar = ttk.Scrollbar(panel, orient="vertical", command=self.task_tree.yview)
        scrollbar.grid(row=1, column=1, sticky="ns")
        self.task_tree.configure(yscrollcommand=scrollbar.set)

        action_frame = ttk.Frame(panel, style="Panel.TFrame")
        action_frame.grid(row=2, column=0, columnspan=2, pady=(14, 0), sticky="e")
        ttk.Button(action_frame, text="添加任务", style="Primary.TButton", command=self.add_task).pack(side="left", padx=4)
        ttk.Button(action_frame, text="编辑任务", style="Soft.TButton", command=self.edit_selected_task).pack(side="left", padx=4)
        ttk.Button(action_frame, text="启用/停用", style="Soft.TButton", command=self.toggle_selected_task).pack(side="left", padx=4)
        ttk.Button(action_frame, text="删除", style="Danger.TButton", command=self.delete_selected_task).pack(side="left", padx=4)

    def add_task(self) -> None:
        dialog = TaskFormDialog(self.root, "添加任务")
        if not dialog.result:
            return
        self.tasks.append(
            ReminderTask(
                task_id=str(uuid.uuid4()),
                title=dialog.result["title"],
                content=dialog.result["content"],
                run_at=dialog.result["run_at"],
                repeat_minutes=dialog.result["repeat_minutes"],
                schedule_type=dialog.result["schedule_type"],
                time_of_day=dialog.result["time_of_day"],
                weekdays=dialog.result["weekdays"],
            )
        )
        self._save_tasks()
        self._refresh_task_list()

    def edit_selected_task(self) -> None:
        task = self._selected_task()
        if not task:
            return
        dialog = TaskFormDialog(self.root, "编辑任务", task)
        if not dialog.result:
            return
        task.title = dialog.result["title"]
        task.content = dialog.result["content"]
        task.run_at = dialog.result["run_at"]
        task.repeat_minutes = dialog.result["repeat_minutes"]
        task.schedule_type = dialog.result["schedule_type"]
        task.time_of_day = dialog.result["time_of_day"]
        task.weekdays = dialog.result["weekdays"]
        task.enabled = True
        self.active_reminders.discard(task.task_id)
        self._save_tasks()
        self._refresh_task_list()

    def toggle_selected_task(self) -> None:
        task = self._selected_task()
        if not task:
            return
        task.enabled = not task.enabled
        if not task.enabled:
            self.active_reminders.discard(task.task_id)
        self._save_tasks()
        self._refresh_task_list()

    def delete_selected_task(self) -> None:
        task = self._selected_task()
        if not task:
            return
        if not messagebox.askyesno("删除任务", f"确定删除“{task.title}”？"):
            return
        self.tasks = [item for item in self.tasks if item.task_id != task.task_id]
        self.active_reminders.discard(task.task_id)
        self._save_tasks()
        self._refresh_task_list()

    def _handle_double_click(self, _event: tk.Event) -> None:
        if self.task_tree.selection():
            self.edit_selected_task()

    def _selected_task(self) -> ReminderTask | None:
        selected = self.task_tree.selection()
        if not selected:
            messagebox.showinfo("未选择任务", "请先在任务列表中选择一条任务。")
            return None
        task_id = selected[0]
        return next((task for task in self.tasks if task.task_id == task_id), None)

    def _refresh_task_list(self) -> None:
        for item in self.task_tree.get_children():
            self.task_tree.delete(item)
        for row in build_task_rows(self.tasks):
            self.task_tree.insert(
                "",
                "end",
                iid=row.task_id,
                values=(row.sequence, row.title, row.run_at_text, row.repeat_text, row.enabled_text),
            )

    def _schedule_check(self) -> None:
        now = datetime.now()
        for task in due_tasks(self.tasks, now):
            if task.task_id not in self.active_reminders:
                self.active_reminders.add(task.task_id)
                self._show_reminder(task)
        self.root.after(CHECK_INTERVAL_MS, self._schedule_check)

    def _show_reminder(self, task: ReminderTask) -> None:
        popup = tk.Toplevel(self.root)
        popup.title(f"{APP_TITLE}提醒")
        popup.configure(bg=APP_BG)
        popup.resizable(False, False)
        popup.attributes("-topmost", True)
        popup.protocol("WM_DELETE_WINDOW", lambda: None)
        apply_icon(popup)

        container = ttk.Frame(popup, style="Panel.TFrame", padding=16)
        container.grid(row=0, column=0, sticky="nsew")
        ttk.Label(container, text=task.title, style="PanelTitle.TLabel").grid(row=0, column=0, sticky="w")
        message = task.content if task.content else "到时间了。"
        ttk.Label(container, text=message, wraplength=320, justify="left", style="Muted.TLabel").grid(row=1, column=0, pady=(10, 16), sticky="w")
        ttk.Button(container, text="知道了", style="Primary.TButton", command=lambda: self._acknowledge_popup(task, popup)).grid(row=2, column=0, sticky="e")

        popup.update_idletasks()
        width = max(popup.winfo_reqwidth(), 360)
        height = popup.winfo_reqheight()
        x = popup.winfo_screenwidth() - width - 24
        y = popup.winfo_screenheight() - height - 64
        popup.geometry(f"{width}x{height}+{x}+{y}")
        popup.lift()
        popup.focus_force()

    def _acknowledge_popup(self, task: ReminderTask, popup: tk.Toplevel) -> None:
        task.acknowledge(datetime.now())
        self.active_reminders.discard(task.task_id)
        popup.destroy()
        self._save_tasks()
        self._refresh_task_list()

    def _save_tasks(self) -> None:
        try:
            self.store.save(self.tasks)
        except Exception as exc:
            messagebox.showerror("保存任务失败", str(exc))

    def _setup_tray(self) -> None:
        image = Image.open(ICON_PATH) if os.path.exists(ICON_PATH) else Image.new("RGBA", (64, 64), PRIMARY_BLUE)
        menu = pystray.Menu(
            pystray.MenuItem("显示主窗口", lambda _icon, _item: self.root.after(0, self.show_window)),
            pystray.MenuItem("退出", lambda _icon, _item: self.root.after(0, self.exit_application)),
        )
        self.tray_icon = pystray.Icon("ClarkTimer", image, APP_TITLE, menu)
        threading.Thread(target=self.tray_icon.run, daemon=True).start()

    def hide_to_tray(self) -> None:
        self.tray_state.hide_to_tray()
        self.root.withdraw()

    def show_window(self) -> None:
        self.tray_state.show_window()
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()

    def exit_application(self) -> None:
        self.tray_state.request_exit()
        if self.tray_icon:
            self.tray_icon.stop()
        self.root.destroy()


def main() -> None:
    root = tk.Tk()
    ClarkTimerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
