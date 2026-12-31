"""Custom s4 header widget."""

from textual.widgets import Static
from textual.containers import Horizontal

def _get_version() -> str:
    from pathlib import Path
    return (Path(__file__).resolve().parents[1] / "VERSION").read_text().strip()


DEVELOPER = "WXbet · mod by speedy005"
DEDICATION = "in memory of gorgone"
ICON = " SpeedyNitroS4 "


class S4HeaderIcon(Static):
    """Clickable icon on the left side of the header."""

    DEFAULT_CSS = """
    S4HeaderIcon {
        width: auto;
        height: 1;
        background: $primary-darken-2;
        color: $text;
        text-style: bold;
    }
    S4HeaderIcon:hover {
        background: $primary-lighten-1;
    }
    """

    def render(self) -> str:
        return " SpeedyNitroS4 · delpiero " if self.app.theme == "s4-delpiero" else ICON

    def on_click(self) -> None:
        self.app.action_command_palette()


class S4HeaderBar(Static):
    """Center title."""

    DEFAULT_CSS = """
    S4HeaderBar {
        width: 1fr;
        height: 1;
        background: $primary;
        color: $text;
        text-style: bold;
        content-align: center middle;
    }
    """

    def render(self) -> str:
        credits = f"{DEVELOPER} · {DEDICATION}"
        for prefix in ("OSCam Build Tool   /   ", ""):
            if len(prefix + credits) <= self.size.width:
                return prefix + credits
        return f"{DEVELOPER}\n{DEDICATION}"

    def on_resize(self, event):
        lines = 1 if event.size.width >= len(DEVELOPER + " · " + DEDICATION) else 2
        if getattr(self, "_credit_lines", 1) != lines:
            self._credit_lines = lines
            self.styles.height = lines
            self.parent.styles.height = lines
        self.refresh()


class S4HeaderVersion(Static):
    """Right-aligned clickable version — opens update modal."""

    DEFAULT_CSS = """
    S4HeaderVersion {
        width: auto;
        height: 1;
        background: $primary-darken-2;
        color: $text;
        text-style: bold;
        padding: 0 1;
    }
    S4HeaderVersion:hover {
        background: $primary-lighten-1;
    }
    """

    def render(self) -> str:
        return _get_version()

    def on_click(self) -> None:
        self.app.action_s4_update_modal()


class S4Header(Horizontal):
    """Composite header with icon, title, and version."""

    DEFAULT_CSS = """
    S4Header {
        dock: top;
        width: 100%;
        height: 1;
        margin-bottom: 1;
    }
    """

    def compose(self):
        yield S4HeaderIcon()
        yield S4HeaderBar()
        yield S4HeaderVersion()
