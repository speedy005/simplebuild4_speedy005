from textual.theme import Theme

blue = Theme(name="s4-blue", dark=True, primary="#2874d0", secondary="#164587",
             accent="#79d6ff", foreground="#ecf6ff", background="#071426",
             surface="#10243e", panel="#18365c", success="#40daa9",
             warning="#ffd479", error="#ff8096")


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
        body="\033[2;1H\033[1;94m"+"\r\n".join(line.center(cols-1) for line in ASCII+("SimpleBuild 4",))+"\033[0m"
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
    dirty_image = False
    image = ""

    def fit(self,cols):
        self.styles.width=max(4,min(36,cols//5,max(cols-76,cols//9)))

    def on_mount(self):
        self.fit(self.app.size.width)

    def on_resize(self,event):
        width=event.size.width
        height=event.size.height
        self.image=""
        if cell and height>=3 and not self.app.is_headless:
            w,h=cell
            self.side=min(1254,(width-1)*w,(height-2)*h)//6*6
            self.image=picture(self.side)
        self.dirty_image=True
        self.update("" if self.image else ("\n".join(ASCII) if width>=14 else "S4"))

    def render_line(self, y):
        self.dirty_image = True
        return super().render_line(y)

    def paint(self, driver):
        if not self.image or not self.dirty_image or not driver or not self.visible:
            return
        x, y, width, height = self.region
        w, h = cell
        if height*h < self.side or width*w < self.side or y < 0:
            return
        self.dirty_image = False
        left = x + (width-(self.side+w-1)//w)//2 + 1
        y+=max(0,(height-(self.side+h-1)//h)//2)
        driver.write(f"\0337\033[{y+1};{left}H{self.image}\0338")
        driver.flush()
