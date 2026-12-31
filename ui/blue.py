from textual.theme import Theme

blue = Theme(name="s4-blue", dark=True, primary="#2874d0", secondary="#164587",
             accent="#79d6ff", foreground="#ecf6ff", background="#071426",
             surface="#10243e", panel="#18365c", success="#40daa9",
             warning="#ffd479", error="#ff8096")


# Optional palette based on delpiero's SimpleBuild4 mod.
delpiero = Theme(name="s4-delpiero", dark=True, primary="#4c1d95",
                 secondary="#2e1065", accent="#00d2ff", foreground="#ffffff",
                 background="#100923", surface="#211338", panel="#30204b",
                 warning="#fde047", success="#40daa9", error="#ff8096")

# Terminal branding. Only the interactive launcher probes stdin, before Textual.
import os
import re
import shutil
import subprocess
import sys
import time
from functools import lru_cache
from pathlib import Path
from textual.widgets import Static

ROOT = Path(__file__).resolve().parents[1]
ASCII = ("  ____  __ __ ", " / __/ / // / ", " _\\ \\ /__  /  ", "/___/   /_/   ")
cell = None


def windows_image(size=0):
    """Use S3's WPF splash on Windows. The timer starts on ContentRendered."""
    if not os.getenv("WSL_DISTRO_NAME") or os.getenv("SSH_CONNECTION"):
        return ""
    ps = shutil.which("powershell.exe")
    if not ps:
        return ""
    try:
        helper = ROOT / "support/s4-logo.ps1"
        path = subprocess.check_output(["wslpath", "-w", str(helper)], timeout=2,
                                       stderr=subprocess.DEVNULL).decode().strip()
        result = subprocess.run([ps, "-NoLogo", "-NoProfile", "-NonInteractive", "-STA",
                                 "-File", path, "-S4Size", str(size)], check=True,
                                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, timeout=12)
        return result.stdout.decode("ascii").strip()
    except (OSError, UnicodeError, subprocess.SubprocessError):
        return ""


def graphics():
    """Probe once before Textual takes the terminal, as in S3."""
    import select
    import termios
    import tty
    mode = os.getenv("S4_LOGO", "auto")
    if mode == "ascii" or os.getenv("TMUX") or os.getenv("STY") or os.getenv("TERM")=="dumb":
        return None
    size = (8,16)
    enabled = mode == "sixel" or bool(os.getenv("WT_SESSION")) or "sixel" in os.getenv("TERM","")
    fd = sys.stdin.fileno()
    saved = termios.tcgetattr(fd)
    try:
        tty.setcbreak(fd, termios.TCSANOW)
        if not select.select([fd],[],[],0)[0]:
            sys.stdout.write("\033[16t\033[c")
            sys.stdout.flush()
            end = time.monotonic()+.35
            reply = b""
            while len(reply)<256 and select.select([fd],[],[],max(0,end-time.monotonic()))[0]:
                char = os.read(fd,1)
                if not char:break
                reply += char
                if char==b"c":break
            attrs = re.search(rb"\x1b\[\?([0-9;]+)c",reply)
            if attrs and mode!="sixel":
                enabled = b"4" in attrs[1].split(b";")
            metrics = re.search(rb"\x1b\[6;(\d+);(\d+)t",reply)
            if metrics and 3<=int(metrics[2])<=64 and 6<=int(metrics[1])<=128:
                size = int(metrics[2]),int(metrics[1])
    finally:
        termios.tcsetattr(fd,termios.TCSANOW,saved)
    return size if enabled else None


def transparent_sixel(rgba,side):
    """Emit only covered dots. SIXEL P2=1 leaves the remaining dots untouched."""
    if len(rgba)!=4*side*side:
        return ""
    palette={}
    output=[f'"1;1;{side};{side}']
    for top in range(0,side,6):
        if top:
            output.append("-")
        bands={}
        for dy in range(min(6,side-top)):
            pos=(top+dy)*side*4
            for x in range(side):
                if rgba[pos+3]>=96:
                    rgb=rgba[pos:pos+3]
                    if rgb not in palette:
                        if len(palette)>=256:
                            return ""
                        palette[rgb]=len(palette)
                        r,g,b=((v*100+127)//255 for v in rgb)
                        output.append(f"#{palette[rgb]};2;{r};{g};{b}")
                    key=palette[rgb]
                    if key not in bands:
                        bands[key]=bytearray(side)
                    bands[key][x]|=1<<dy
                pos+=4
        for key,dots in bands.items():
            output.append(f"$#{key}")
            last=0
            for index in re.finditer(rb"[^\x00]+",bytes(dots)):
                gap=index.start()-last
                if gap:
                    output.append(f"!{gap}?" if gap>3 else "?"*gap)
                output.append("".join(chr(63+d) for d in index.group()))
                last=index.end()
    return "".join(output) if palette else ""


@lru_cache(maxsize=12)
def picture(side):
    """A complete square SIXEL image. Never substitute one sample per text cell."""
    if not 12<=side<=1254:
        return ""
    tool = shutil.which("magick") or shutil.which("convert")
    payload = ""
    if tool:
        try:
            result = subprocess.run(
                [tool,"png:-","-alpha","on",
                 "-filter","Lanczos","-resize",f"{side}x{side}","-unsharp","0x0.6+0.55+0.02",
                 "-channel","A","-threshold","37.5%","+channel",
                 "-dither","None","-colors","255","-depth","8","rgba:-"],
                input=(ROOT/"speedy_s4_icon.png").read_bytes(),
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=4, check=True)
            payload=transparent_sixel(result.stdout,side)
        except (OSError,UnicodeError,subprocess.SubprocessError):
            pass
    if not payload:
        payload=windows_image(side).removeprefix("SIXEL:")
    if not re.fullmatch(r'[ -~]+',payload) or not payload.startswith(f'"1;1;{side};{side}#'):
        return ""
    return "\033P0;1;0q"+payload+"\033\\"


def splash():
    global cell
    if not sys.stdout.isatty() or not sys.stdin.isatty():return
    try:
        cell=graphics()
    except (OSError,ValueError):
        cell=None
    if os.getenv("S4_LOGO")!="ascii" and windows_image()=="S4-DONE":
        return
    cols,rows=shutil.get_terminal_size()
    if rows<8 or cols<24:return
    image=""
    if cell:
        w,h=cell
        side=min(1254,(cols-4)*w,(rows-4)*h)//6*6
        image=picture(side)
    if image:
        x=max(1,(cols-(side+w-1)//w)//2+1)
        body=f"\033[{1+(rows-(side+h-1)//h)//2};{x}H{image}"
    else:
        body="\033[2;1H\033[1;94m"+"\r\n".join(line.center(cols-1) for line in ASCII+("SpeedyNitroS4",))+"\033[0m"
    try:
        print("\033[?1049h\033[2J"+body,end="",flush=True)
        time.sleep(3)
    finally:
        print("\033[?1049l",end="",flush=True)


class S4Brand(Static):
    DEFAULT_CSS = """
    S4Brand#s4-hex {
        dock: left; width: 18vw; min-width: 4; max-width: 36; height: 100%;
        background: transparent; color: #62bbff; text-style: bold;
        content-align: center middle; padding: 0; margin: 0;
    }
    """
    side = 0
    image = ""

    def fit(self,cols):
        width=max(4,min(36,cols//5,max(cols-76,cols//9)))
        if getattr(self,"_dock_width",None)!=width:
            self._dock_width=width
            self.styles.width=width

    def on_mount(self):
        self.fit(self.app.size.width)

    def _prepare_image(self,width,height):
        side=0
        if cell and height>=3 and not self.app.is_headless:
            w,h=cell
            side=max(0,min(1254,(width-1)*w,(height-2)*h)//6*6)
        if side!=self.side:
            self.side=side
            self.image=picture(side) if side else ""

    def on_resize(self,event):
        width,height=event.size
        self._prepare_image(width,height)
        label="" if self.image else ("\n".join(ASCII) if width>=14 else "S4")
        if getattr(self,"_logo_label",None)!=label:
            self._logo_label=label
            self.update(label)

    def frame(self):
        # A pushed screen can be displayed before its first Resize event.
        x,y,width,height=self.region
        if not self.visible:
            return None
        self._prepare_image(width,height)
        if not self.image:
            return None
        w,h=cell
        cols,rows=(self.side+w-1)//w,(self.side+h-1)//h
        if width<cols or height<rows or x<0 or y<0:
            return None
        return x+(width-cols)//2,y+(height-rows)//2,cols,rows,self.image


from textual._compositor import CompositorUpdate, LayoutUpdate, ChopsUpdate
from rich.control import Control


class LogoUpdate(CompositorUpdate):
    """Keep text out of the occupied SIXEL cells, including cached full layouts."""
    def __init__(self, app, update, frame):
        self.app,self.update,self.frame=app,update,frame

    @staticmethod
    def supports(update):
        return isinstance(update,(LayoutUpdate,ChopsUpdate))

    def render_segments(self, console):
        update=self.update
        left,top,cols,rows,image=self.frame
        right,bottom=left+cols,top+rows
        if self.app._logo_frame != self.frame:
            # One terminal write inside Textual's synchronized output. Paint the
            # background first so transparent pixels inherit the dock colour.
            text=update.render_segments(console)
            self.app._logo_frame=self.frame
            return text+f"\0337\033[{top+1};{left+1}H{image}\0338"
        # A dirty span may begin to the right of the image while its
        # cached strip begins at column zero. Only bypass clipping on
        # rows that cannot touch the graphic at all.
        if isinstance(update,ChopsUpdate) and all(
            y<top or y>=bottom for y,_,_ in update.spans
        ):
            return update.render_segments(console)

        parts=[]
        def emit(y,x,strip,start,end):
            if start>=end:
                return
            parts.append(Control.move_to(start,y).segment.text)
            if start!=x or end!=x+strip.cell_length:
                strip=strip.crop(start-x,end-x)
            parts.append(strip.render(console))

        def draw(y,x,strip,start,end):
            if top<=y<bottom and start<right and end>left:
                emit(y,x,strip,start,min(end,left))
                emit(y,x,strip,max(start,right),end)
            else:
                emit(y,x,strip,start,end)

        if isinstance(update,LayoutUpdate):
            for y,line in enumerate(update.strips,update.region.y):
                x=update.region.x
                for strip in line:
                    end=x+strip.cell_length
                    draw(y,x,strip,x,end)
                    x=end
        else:
            for y,start,end in update.spans:
                for x,strip in update.chops[y].items():
                    if strip is not None and x<end:
                        draw(y,x,strip,max(start,x),min(end,x+strip.cell_length))
        return "".join(parts)
