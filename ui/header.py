"""Custom s4 header widget."""

from textual.widgets import Static
from textual.containers import Horizontal

def _get_version() -> str:
    from pathlib import Path
    return (Path(__file__).resolve().parents[1] / "VERSION").read_text().strip()


DEVELOPER = "WXbet"
DEDICATION = "in memory of gorgone"
ICON = " /// S4 "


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
        return ICON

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
        if self.app.size.width < 94:
            return " OSCam Build Tool"
        return f" SimpleBuild4  >>  OSCam Build Tool   /   {DEVELOPER}  {DEDICATION}"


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
