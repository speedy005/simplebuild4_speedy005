import asyncio
from textual.screen import ModalScreen
from textual.containers import Vertical, Horizontal
from textual.widgets import Static, Button
from translation import t
from s4_update import PROJECT, BRANCH, ROOT, locked, plan, perform


def transaction(offer=None):
    with locked(ROOT) as store:
        if offer is None:
            return plan(ROOT, store)
        return perform(ROOT, store, offer)


class S4UpdateModal(ModalScreen):
    BINDINGS = [("escape", "cancel", "Cancel")]
    DEFAULT_CSS = """
    S4UpdateModal { align: center middle; }
    S4UpdateModal > Vertical {
        width: 90%; max-width: 62; height: auto; padding: 1 2;
        background: $surface; border: round $accent;
    }
    S4UpdateModal Horizontal { height: 3; align-horizontal: right; }
    S4UpdateModal Static { height: auto; margin-bottom: 1; }
    """
    applying = False
    offer = None

    def compose(self):
        with Vertical():
            yield Static(f"[b]GitHub  /  {PROJECT}  /  {BRANCH}[/b]")
            yield Static(t("s4_check"), id="report", markup=False)
            with Horizontal():
                yield Button(t("cancel"), id="cancel")
                yield Button(t("s4_apply"), variant="primary", id="install", disabled=True)

    def on_mount(self):
        self.query_one("#cancel").focus()
        self.run_worker(self.check())

    async def check(self):
        try:
            self.offer = await asyncio.to_thread(transaction)
            o = self.offer
            if o:
                self.query_one("#report", Static).update(
                    f"{o['source']}  →  {o['version']}\n{t('s4_files')}  {len(o['changes'])}   /   SHA-256 ✓\n{o['tip']}")
                self.query_one("#install").disabled = False
            else:
                self.query_one("#report", Static).update(t("s4_current"))
        except Exception as exc:
            self.query_one("#report", Static).update(t("s4_error") + "\n" + str(exc))

    def action_cancel(self):
        if not self.applying:
            self.dismiss()

    async def on_button_pressed(self, event):
        if event.button.id == "cancel":
            return self.action_cancel()
        if self.applying or not self.offer:
            return
        if any(self.app._check_busy_or_dirty()):
            self.notify(t("s4_stop"), severity="warning")
            return
        self.applying = True
        event.button.disabled = True
        try:
            await asyncio.to_thread(transaction, self.offer)
        except Exception as exc:
            self.query_one("#report", Static).update(t("s4_error") + "\n" + str(exc))
        else:
            self.app.notify(t("update_done_manual_restart"), timeout=20)
            self.dismiss()
        finally:
            self.applying = False
