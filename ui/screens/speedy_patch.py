"""F3 / F8 patch tools. All Git and filesystem operations run off the UI thread."""
import asyncio
from textual.screen import ModalScreen
from textual.containers import Vertical, VerticalScroll, Horizontal
from textual.widgets import Static, Input, Select, Button, Switch, RichLog
from core import patch_export as git, speedy

FIELDS=("author","project","branch","commit","camname","c_build","html_build")


class PatchBar(Horizontal):
    DEFAULT_CSS="""
    PatchBar { height: 3; background: #103868; }
    PatchBar Button { height: 3; width: 1fr; min-width: 1; padding: 0; background: #103868; color: #b6e5ff; }
    PatchBar.compact { height: 1; }
    PatchBar.compact Button { height: 1 !important; min-height: 1 !important; border: none !important; padding: 0 !important; }
    PatchBar Button:hover, PatchBar Button:focus { background: #82d6ff; color: #071629; }
    """
    def on_resize(self,event):
        self.set_class(self.app.size.height < 32,"compact")

    def compose(self):
        t=git.messages(self.app.settings.language)
        yield Button("F8  "+t["creation"],id="open-patch")
        yield Button("Shift+F8  oscam.c / status.html",id="open-metadata")

    def on_button_pressed(self,event):
        event.stop()
        self.screen.action_speedy("spatch" if event.button.id=="open-metadata" else "classic")


NAMES=("Deutsch","English","Български","Español","Français","Italiano","Nederlands","Polski","Português","Türkçe")


class SpeedyPatchScreen(ModalScreen):
    BINDINGS=[("escape","close","Back"),("ctrl+1","mode('classic')","CLASSIC"),
              ("ctrl+2","mode('compare')","COMPARE"),("ctrl+3","mode('spatch')","SPATCH")]
    DEFAULT_CSS="""
    SpeedyPatchScreen { align: center middle; }
    SpeedyPatchScreen > Vertical {
        width: 98%; max-width: 108; height: 98%; border: round $accent;
        background: $surface; padding: 0 1;
    }
    SpeedyPatchScreen Horizontal { height: 3; }
    SpeedyPatchScreen Button { width: 1fr; min-width: 1; padding: 0; }
    SpeedyPatchScreen #verify { width: 1.4fr; }
    SpeedyPatchScreen #create { width: 1.4fr; }
    SpeedyPatchScreen #apply { width: 1.8fr; }
    SpeedyPatchScreen Static { height: auto; color: $accent; }
    SpeedyPatchScreen #heading { color: #eaf6ff; text-style: bold; background: #10467e; text-align: center; }
    SpeedyPatchScreen VerticalScroll { height: 1fr; }
    SpeedyPatchScreen RichLog { height: 4; border: solid $primary; }
    SpeedyPatchScreen #skip-name { width: 1fr; margin-top: 1; }
    SpeedyPatchScreen #warning { color: $warning; }
    SpeedyPatchScreen .chosen { background: #145fa2; color: white; text-style: bold; }
    SpeedyPatchScreen Button:focus { background: #82d6ff; color: #071629; }
    """
    running=False
    exported=False

    def __init__(self,manager,options,language,page="classic",warning=""):
        super().__init__()
        self.manager=manager
        self.options=options
        self.lang=options.get("language") or language
        self.words=git.messages(self.lang)
        self.page=page
        self.warning=warning

    def compose(self):
        t=self.words
        with Vertical():
            yield Static(t["creation"],id="heading",markup=False)
            with Horizontal():
                for mode in ("classic","compare","spatch"):
                    yield Button(mode.upper(),id=mode)
            if self.warning:
                yield Static(self.warning,markup=False,id="warning")
            with VerticalScroll(id="fields"):
                yield Static("",id="description")
                for i,key in enumerate(FIELDS):
                    group="metadata" if i>=4 else ("classic-only" if i else "author-field")
                    if key=="camname":
                        yield Static(t["timing_label"],classes="metadata")
                        yield Select([(t[k],k) for k in ("checkout","after_repo_patch","manual")],
                            value=self.options["timing"],allow_blank=False,id="timing",classes="metadata")
                    yield Static(t[key]+(" · oscam.c" if key=="camname" else ""),classes=group)
                    yield Input(value=self.options[key],id=key,max_length=255,classes=group)
                with Horizontal(classes="metadata"):
                    yield Static(t["skip"],id="skip-name")
                    yield Switch(value=self.options["skip"],id="skip")
                yield Static(t["language"])
                yield Select([(t["inherit"],"auto")]+list(zip(NAMES,speedy.LANGUAGES)),
                    value=self.options["language"] or "auto",allow_blank=False,id="language")
            yield RichLog(id="report",wrap=True,markup=False,highlight=False)
            with Horizontal():
                yield Button(t["create_now"],id="create",variant="primary")
                yield Button(t["verify_patch"],id="verify")
                yield Button(t["save"],id="save")
                yield Button(t["apply"],id="apply",variant="primary")
                yield Button(t["back"],id="back")

    def on_mount(self):
        self.action_mode(self.page)
        for key in ("create","apply","verify","save"):
            self.query_one("#"+key).disabled=bool(self.warning)
        self.query_one("#report",RichLog).write(self.words["source"]+" · "+git.UPSTREAM)

    def action_mode(self,page):
        if self.running:return
        self.page=page
        meta=page=="spatch"
        for selector,show in ((".metadata",meta),("#apply",meta),("#create",not meta),
                              ("#verify",not meta),(".author-field",not meta),(".classic-only",page=="classic")):
            for widget in self.query(selector):widget.display=show
        for key in ("classic","compare","spatch"):
            self.query_one("#"+key).set_class(key==page,"chosen")
        repo=self.manager.repo_path.name if self.manager else ""
        title="oscam.c / status.html" if meta else self.words["creation"]
        self.query_one("#heading").update(title+"   /   "+repo)
        note=self.words[page]
        if page=="compare":note+=" · "+git.TARGET+" · "+git.BRANCH
        self.query_one("#description").update(note)
        self.query_one("#fields").scroll_home(animate=False)
        self.query_one("#"+page).focus()

    def action_close(self):
        if not self.running:
            self.dismiss(self.exported)

    def report(self,line):
        self.app.call_from_thread(self.query_one("#report",RichLog).write,str(line))

    def execute(self,action,opts,paths):
        token=git.labels.set(self.words)
        try:
            local=speedy.check_repo(self.manager,paths)
            if action=="verify":
                git.validate_file(local,paths.patches_dir/"oscam-emu.patch",self.report)
            elif action in ("classic","compare"):
                return bool(git.generate(paths,self.manager,action.upper(),opts,self.lang,self.report))
            elif action=="save":
                speedy.save(self.manager,opts)
                self.report(self.words["saved"]+" · "+str(speedy.config(self.manager)))
            elif action=="apply":
                speedy.apply_metadata(self.manager,paths,opts,self.report)
        except Exception as exc:
            self.report(self.words["error"]+" · "+git.describe(exc))
        finally:
            git.labels.reset(token)
        return False

    async def on_button_pressed(self,event):
        action=event.button.id
        if self.running:return
        if action=="back":
            self.action_close()
            return
        if action in ("classic","compare","spatch"):
            self.action_mode(action)
            return
        if self.warning or self.app._is_building():return
        if action=="create":action=self.page
        opts={**self.options,**{k:self.query_one("#"+k,Input).value for k in FIELDS}}
        language=self.query_one("#language",Select).value
        opts.update(timing=self.query_one("#timing",Select).value,
                    skip=self.query_one("#skip",Switch).value,language="" if language=="auto" else language)
        self.running=True
        for button in self.query(Button):button.disabled=True
        try:
            done=await asyncio.to_thread(self.execute,action,opts,self.app.paths)
            self.exported=self.exported or done
        finally:
            self.running=False
            for button in self.query(Button):button.disabled=False
            self.query_one("#back").focus()
