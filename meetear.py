"""MeetEar：同時開兩個會議時，一個當主會議（大聲）、其他當背景會議（小聲）。

工作列圖示的選單：每個正在出聲的會議軟體可以設成主會議、或直接調音量。
快速鍵（可在 config.json 改）：
  Ctrl+Alt+M      換下一個當主會議
  Ctrl+Alt+↑ / ↓  背景會議大聲一點 / 小聲一點

兩個會議都在 Chrome 時：選單「開背景會議用的 Chrome」另外開一個 Chrome，
背景會議在那裡開，Windows 就能把兩個 Chrome 分開調。

之後的第 2 階段：監聽背景會議有沒有人叫到你（見 README.md）。
"""
import logging
import os
import threading
import time

import comtypes
import pystray
from PIL import Image, ImageDraw

import audio
import config
from hotkey import Hotkeys

HERE = os.path.dirname(os.path.abspath(__file__))
logging.basicConfig(filename=os.path.join(HERE, "meetear.log"), level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(name)s: %(message)s", encoding="utf-8")
log = logging.getLogger("meetear")


class Controller:
    def __init__(self, cfg):
        self.cfg = cfg
        self.main = None   # 主會議的程式代號（見 audio.py）
        self.known = set()   # 上次看到在出聲的
        self.lock = threading.RLock()

    def name(self, key):
        exe, bg, _ = key.partition(audio.BG)
        name = self.cfg["apps"].get(exe, exe)
        return name + "（背景會議用）" if bg else name

    def active(self):
        """現在有聲音 session 的會議軟體：[(程式代號, sessions), ...]，照設定檔的順序。"""
        by = audio.sessions_by_app()
        res = []
        for exe in self.cfg["apps"]:
            for key in (exe, exe + audio.BG):
                if key in by:
                    res.append((key, by[key]))
        return res

    def tick(self):
        """每隔幾秒：新出現的會議套用音量。
        還沒設主會議、但背景會議用的瀏覽器在出聲：其他的自動當主會議。"""
        with self.lock:
            active = self.active()
            keys = [k for k, _ in active]
            new = [k for k in keys if k not in self.known]
            self.known = set(keys)
            if self.main is None:
                if any(k.endswith(audio.BG) for k in keys):
                    others = [k for k in keys if not k.endswith(audio.BG)]
                    if others:
                        self.set_main(others[0])
                return
            for k, sessions in active:
                if k in new and k != self.main:
                    audio.set_volume(sessions, self.cfg["background_volume"])

    def launch_bg_browser(self):
        exe = self.cfg.get("bg_browser", "chrome.exe").lower()
        err = audio.launch_bg_browser(exe, self.cfg.get("bg_browser_path") or None, self.cfg.get("bg_url") or None)
        if err:
            log.warning("%s", err)
        else:
            log.info("開了背景會議用的 %s", exe)
        return err

    def set_main(self, exe):
        with self.lock:
            self.main = exe
            self.apply()
            log.info("主會議：%s", self.name(exe))

    def apply(self):
        """主會議用 main_volume，其他會議用 background_volume。"""
        with self.lock:
            for exe, sessions in self.active():
                audio.set_volume(sessions, self.cfg["main_volume"] if exe == self.main
                                 else self.cfg["background_volume"])

    def swap(self):
        with self.lock:
            apps = [exe for exe, _ in self.active()]
            if not apps:
                return
            i = apps.index(self.main) if self.main in apps else -1
            self.set_main(apps[(i + 1) % len(apps)])

    def set_background(self, v):
        with self.lock:
            self.cfg["background_volume"] = round(max(0.0, min(1.0, v)), 2)
            config.save(self.cfg)
            if self.main is not None:
                self.apply()

    def nudge_background(self, sign):
        self.set_background(self.cfg["background_volume"] + sign * self.cfg["step"])

    def set_app_volume(self, exe, v):
        with self.lock:
            for e, sessions in self.active():
                if e == exe:
                    audio.set_volume(sessions, v)

    def restore(self):
        with self.lock:
            for _, sessions in self.active():
                audio.set_volume(sessions, 1.0)


def make_icon_image():
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse((4, 4, 60, 60), fill=(40, 120, 200, 255))
    d.rectangle((18, 24, 28, 40), fill="white")             # 喇叭
    d.polygon([(28, 24), (40, 14), (40, 50), (28, 40)], fill="white")
    d.arc((38, 20, 54, 44), -60, 60, fill="white", width=3)  # 聲波
    return img


def pct(v):
    return "—" if v is None else f"{round(v * 100)}%"


def do(f, *args):
    """選單動作：pystray 看參數個數決定怎麼呼叫，所以包成沒有參數的函式。"""
    return lambda: f(*args)


def build_menu(ctl, quit_cb, launch_cb):
    def items():
        active = ctl.active()
        if not active:
            yield pystray.MenuItem("（沒有偵測到會議軟體在出聲）", None, enabled=False)
        for exe, sessions in active:
            label = f"{ctl.name(exe)}  {pct(audio.get_volume(sessions))}" + ("  ★主會議" if exe == ctl.main else "")
            sub = [pystray.MenuItem("設為主會議", do(ctl.set_main, exe))]
            for v in (1.0, 0.5, 0.2, 0.0):
                sub.append(pystray.MenuItem(f"音量 {pct(v)}", do(ctl.set_app_volume, exe, v)))
            yield pystray.MenuItem(label, pystray.Menu(*sub))
        yield pystray.Menu.SEPARATOR
        browser = ctl.cfg["apps"].get(ctl.cfg.get("bg_browser", "chrome.exe").lower(), "瀏覽器")
        yield pystray.MenuItem(f"開背景會議用的 {browser}", launch_cb)
        bg = [pystray.MenuItem(pct(v), do(ctl.set_background, v),
                               checked=lambda item, v=v: abs(ctl.cfg["background_volume"] - v) < 0.001, radio=True)
              for v in (0.0, 0.05, 0.1, 0.15, 0.25, 0.4)]
        yield pystray.MenuItem(f"背景會議音量 {pct(ctl.cfg['background_volume'])}", pystray.Menu(*bg))
        yield pystray.MenuItem("開啟設定檔", do(os.startfile, config.PATH))
        yield pystray.MenuItem("結束", quit_cb)
    return pystray.Menu(items)


def main():
    cfg = config.load()
    ctl = Controller(cfg)
    icon = pystray.Icon("MeetEar", make_icon_image(), "MeetEar")
    stop = threading.Event()

    def refresh():
        comtypes.CoInitialize()   # 產生選單會用到 COM
        while not stop.wait(2):
            try:
                main_name = ctl.name(ctl.main) if ctl.main else "未設定"
                icon.title = f"MeetEar｜主會議：{main_name}｜背景 {pct(ctl.cfg['background_volume'])}"
                ctl.tick()
                icon.update_menu()
            except Exception:
                log.exception("更新選單失敗")

    hk = cfg["hotkeys"]
    hotkeys = Hotkeys([
        (hk["swap"], ctl.swap),
        (hk["background_up"], lambda: ctl.nudge_background(+1)),
        (hk["background_down"], lambda: ctl.nudge_background(-1)),
    ])

    def quit_cb(icon_, item=None):
        stop.set()
        hotkeys.stop()
        if cfg.get("restore_on_exit", True):
            ctl.restore()
        icon.stop()

    first_launch_flag = os.path.join(audio.BG_ROOT, ".used")

    def launch_cb():
        err = ctl.launch_bg_browser()
        if err:
            icon.notify(err, "MeetEar")
        elif not os.path.exists(first_launch_flag):
            open(first_launch_flag, "w").close()
            icon.notify("這是另一個獨立的瀏覽器：第一次要登入帳號。\n"
                        "建議換一個主題顏色，比較分得出哪個是背景會議。\n"
                        "背景會議在這裡開，主會議在平常的瀏覽器開。", "MeetEar")

    icon.menu = build_menu(ctl, quit_cb, launch_cb)

    def setup(icon_):
        icon_.visible = True
        hotkeys.start()
        hotkeys.wait_ready()
        threading.Thread(target=refresh, daemon=True, name="refresh").start()
        if hotkeys.failed:
            icon_.notify("這些快速鍵被別的程式用了：" + "、".join(hotkeys.failed) + "\n可以在設定檔改。", "MeetEar")

    log.info("啟動")
    icon.run(setup)
    log.info("結束")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        log.exception("程式錯誤")
        raise
