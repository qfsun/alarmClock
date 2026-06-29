# ClarkTimer Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a small Windows personal reminder tool with scheduled and repeating reminders.

**Architecture:** Keep scheduling and persistence in pure Python modules, then build a thin Tkinter interface on top. Reminder windows are regular top-level Tk windows placed at the lower-right corner and kept visible until the user closes them.

**Tech Stack:** Python 3 standard library, Tkinter, JSON, unittest.

---

### Task 1: Core Model And Scheduler

**Files:**
- Create: `ClarkTimer/scheduler.py`
- Create: `ClarkTimer/tests/test_scheduler.py`

- [x] Define reminder task data fields: id, title, content, run_at, enabled, repeat_minutes.
- [x] Write tests for one-time due tasks, disabled tasks, repeating next-run calculation, and JSON round-tripping.
- [x] Implement the minimal scheduler and storage helpers.

### Task 2: Tkinter Application

**Files:**
- Create: `ClarkTimer/app.py`

- [x] Build a main window for title, content, run time, repeating interval, task list, and actions.
- [x] Check due tasks periodically with `after()`.
- [x] Show a lower-right always-on-top reminder window that closes only after the user clicks the acknowledge button.
- [x] Persist tasks to `tasks.json`.

### Task 3: Documentation And Verification

**Files:**
- Create: `ClarkTimer/README.md`

- [x] Document how to run the app and how to package it later.
- [x] Run `python -m unittest discover -s tests -v`.
- [x] Run Python compilation checks.
