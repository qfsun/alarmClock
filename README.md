# ClarkTimer

ClarkTimer 是一个 Windows 个人任务提醒工具，窗口显示名称为“任务提醒工具”，使用 Python 标准库和 Tkinter 实现。

## 功能

- 添加提醒标题、内容、执行时间。
- 支持四种执行方式：指定日期时间、每天执行、每周执行、间隔循环。
- 每天执行和每周执行只需要选择时、分、秒。
- 每周执行可勾选周一到周日中的一天或多天。
- 主界面采用天空蓝商务风，任务列表左侧显示序号。
- 双击已添加任务，或选中任务后点击“编辑任务”，可以修改标题、内容、执行时间、循环间隔等。
- 到时间后在屏幕右下角显示置顶提醒窗口。
- 提醒窗口必须点击“知道了”才会关闭。
- 支持一次性任务和按分钟间隔循环执行的任务。
- 支持启用/停用、删除任务。
- 任务保存到 exe 或源码同目录的 `tasks.json`，不需要登录和数据库。

## 运行源码

进入 `ClarkTimer` 目录后执行：

```powershell
python app.py
```

执行时间格式：

```text
YYYY-MM-DD HH:MM:SS
```

示例：

```text
2026-06-15 10:30:00
```

## 测试

```powershell
python -m unittest discover -s tests -v
```

## 打包 exe

本项目使用 PyInstaller 打包，文件名保持 `ClarkTimer.exe`：

```powershell
python -m PyInstaller --onefile --windowed --name ClarkTimer --icon assets\alarm.ico --add-data "assets\alarm.ico;assets" app.py
```

打包完成后，可执行文件位于：

```text
dist\ClarkTimer.exe
```
