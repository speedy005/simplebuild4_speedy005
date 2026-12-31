"""Custom s4 footer widget — unified across all screens, clickable."""

from textual.widgets import Static
from textual.containers import Horizontal
from translation import t

# Left side: F-key menu items (key, label, action, available_on_screens)
# available_on = None means available everywhere
FOOTER_LEFT = [
    ("F1", "settings_nav", "action_s4_settings", None),
    ("F2", "targets_nav", "action_open_targets", None),
    ("F3", "repositories_nav", "action_open_repository", None),
    ("F4", "toolchains_nav", "action_open_toolchains", None),
    ("F5", "build", "action_build", {"main", "toolchains"}),
    ("F6", "customize", "action_customize", {"toolchains"}),
    ("F7", "automation_nav", "action_open_automation", None),
    ("Ctrl+F8", "backup", "action_data_backup", None),
]

# Which screen each F-key navigates to (for highlighting)
SCREEN_MAP = {
    "F1": "settings",
    "F2": "main",
    "F3": "repository",
    "F4": "toolchains",
    "F7": "automation",
}

# Screens where Add/Remove are available
ADD_REMOVE_SCREENS = {"main", "repository"}
ADD_SCREENS = {"main", "repository", "target_edit", "automation"}
REMOVE_SCREENS = {"main", "repository", "toolchains", "target_edit", "automation"}
UPDATE_SCREENS = {"toolchains", "target_edit", "automation"}


class FooterItem(Static):
    """A single clickable footer item."""

    DEFAULT_CSS = """
    FooterItem {
        height: 1;
        width: auto;
    }
    FooterItem:hover {
        background: $primary-lighten-1;
    }
    FooterItem.disabled {
        opacity: 0.3;
    }
    FooterItem.disabled:hover {
        background: $primary;
    }
    """

    def __init__(self, key: str, label: str, action: str, disabled: bool = False, active: bool = False, **kwargs):
        super().__init__(**kwargs)
        self._key = key
        self._label = label
        self._action = action
        self._disabled = disabled
        self._active = active
        if disabled:
            self.add_class("disabled")

    @property
    def _label(self):
        return self._caption

    @_label.setter
    def _label(self, value):
        self._caption=value
        if self.is_mounted and isinstance(self.parent,S4Footer):
            self.parent.call_after_refresh(self.parent.arrange_keys)

    def render(self) -> str:
        caption = self._label
        label = (" " + caption) if caption else ""
        if self._active:
            return f" [bold #071629 on #82d6ff]{self._key}{label}[/] "
        if self._disabled:
            return f" {self._key}{label} "
        return f" [bold]{self._key}[/bold]{label} "

    def on_click(self) -> None:
        if not self._disabled and self._action:
            method = getattr(self.app, self._action, None)
            if method:
                method()
            else:
                self.app.notify(f"Action not found: {self._action}", severity="error")


class FooterSpacer(Static):
    """Flexible spacer between left and right items."""

    DEFAULT_CSS = """
    FooterSpacer {
        height: 1;
        width: 1fr;
    }
    """

    def render(self) -> str:
        return ""


class BuildTimerWidget(Static):
    """Centered build/library-update elapsed-time display.

    Reads its state from the App-level timer (S4App.build_timer_*).
    Resets automatically when mounted on a different screen than the
    one that started the timer.
    """

    DEFAULT_CSS = """
    BuildTimerWidget {
        height: 1;
        width: auto;
        content-align: center middle;
        padding: 0 1;
    }
    """

    def __init__(self, screen_name: str, **kwargs):
        super().__init__(**kwargs)
        self._screen_name = screen_name
        self._interval = None

    def on_mount(self) -> None:
        app = self.app
        # If the timer was started on a different screen and is still running, clear it.
        # A stopped timer (build finished) is kept so the elapsed time stays visible
        # even after a screen refresh (e.g. toolchains _refresh pop/push cycle).
        if getattr(app, "_timer_screen", None) and app._timer_screen != self._screen_name:
            if getattr(app, "_timer_stopped_at", None) is None:
                try:
                    app.build_timer_reset()
                except Exception:
                    pass
        self.refresh_display()
        # Tick every second so a running timer counts up live
        self._interval = self.set_interval(1.0, self.refresh_display)

    def refresh_display(self) -> None:
        app = self.app
        # Skip while the app is suspended (e.g. menuconfig running) — any
        # write to a suspended terminal raises an exception that flashes
        # briefly under the ncurses overlay.
        if getattr(app, "_suspended", False):
            return
        try:
            text = app.build_timer_format()
            running = getattr(app, "_timer_stopped_at", None) is None and getattr(app, "_timer_start", None) is not None
        except Exception:
            text = ""
            running = False
        try:
            if self.display != bool(text):
                self.display=bool(text)
                self.parent.call_after_refresh(self.parent.arrange_keys)
            if not text:
                self.update("")
                return
            from ui.icons import is_ascii
            if is_ascii():
                if running:
                    self.update(f"{text}")
                else:
                    self.update(f"{text} [dim]done[/dim]")
            else:
                if running:
                    self.update(f"⏱  {text}")
                else:
                    self.update(f"⏱  {text} ⏹")
        except Exception:
            pass


class S4Footer(Horizontal):
    """Unified clickable footer with left F-keys and right actions."""

    DEFAULT_CSS = """
    S4Footer {
        dock: bottom;
        width: 100%;
        height: 1;
        background: $primary;
        color: $text;
        text-style: bold;
    }
    """

    def __init__(self, active_screen: str = "main", **kwargs):
        super().__init__(**kwargs)
        self._active_screen = active_screen

    def on_resize(self,event):
        self.arrange_keys()

    def arrange_keys(self):
        from rich.cells import cell_len
        width=self.size.width
        if not width:return
        x=y=0
        for item in [*self.query(FooterItem),*self.query(BuildTimerWidget)]:
            if isinstance(item,FooterItem):
                item.tooltip=item._label
                length=cell_len(item._key+" "+item._label)+2
            else:
                if not item.display:continue
                length=20
            if x and x+length>width:
                x=0
                y+=1
            item.styles.position="absolute"
            item.styles.width=min(length,width)
            item.styles.offset=(x,y)
            x+=length
        self.styles.height=y+1

    def compose(self):
        # Left: F-keys
        for key, label_key, action, available_on in FOOTER_LEFT:
            is_active = SCREEN_MAP.get(key) == self._active_screen
            is_available = available_on is None or self._active_screen in available_on
            # Repository screen re-purposes F5/F6 for Patch/Download actions;
            # enabled state is managed live by the screen based on tab + config.
            if self._active_screen == "repository":
                if key == "F5":
                    label_key = "patch"
                    action = "action_patch"
                    is_available = True
                elif key == "F6":
                    label_key = "download"
                    action = "action_download"
                    is_available = True
            yield FooterItem(
                key=key,
                label=t(label_key),
                action=action,
                disabled=not is_available,
                active=is_active,
            )

        # Spacer + centered build timer + spacer
        yield BuildTimerWidget(screen_name=self._active_screen)

        # Right: F9 Update/Run, F10 Add, F11 Remove
        f9_disabled = self._active_screen not in UPDATE_SCREENS
        f9_label = t("run") if self._active_screen == "automation" else t("update")
        yield FooterItem(key="F9", label=f9_label, action="action_tc_update", disabled=f9_disabled)

        add_disabled = self._active_screen not in ADD_SCREENS
        yield FooterItem(key="F10", label=t("add"), action="action_add", disabled=add_disabled)

        # F11 starts disabled on screens that decide context-dependently
        # (toolchains: only when a removable local item is selected;
        # target_edit: only on the Options tab). They flip it on via
        # their own update routines.
        remove_disabled = self._active_screen not in REMOVE_SCREENS
        if self._active_screen in ("toolchains", "target_edit"):
            remove_disabled = True
        yield FooterItem(key="F11", label=t("remove"), action="action_remove", disabled=remove_disabled)

        # Right: Save
        save_screens = {"settings", "repository_edit", "target_edit", "automation"}
        save_disabled = self._active_screen not in save_screens
        yield FooterItem(key="F12", label=t("save"), action="action_save_action", disabled=save_disabled)

        # Right: Esc Quit/Back
        esc_label = t("quit") if self._active_screen == "main" else t("back")
        yield FooterItem(key="Esc", label=esc_label, action="action_esc")
