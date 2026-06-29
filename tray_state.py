from dataclasses import dataclass


@dataclass
class TrayState:
    window_visible: bool = True
    should_exit: bool = False

    def hide_to_tray(self) -> None:
        self.window_visible = False

    def show_window(self) -> None:
        self.window_visible = True

    def request_exit(self) -> None:
        self.window_visible = False
        self.should_exit = True
