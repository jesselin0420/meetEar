"""全域快速鍵（Windows RegisterHotKey），在自己的執行緒裡跑訊息迴圈。"""
import ctypes
import ctypes.wintypes as wt
import logging
import threading

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

MODS = {"alt": 0x1, "ctrl": 0x2, "control": 0x2, "shift": 0x4, "win": 0x8}
MOD_NOREPEAT = 0x4000
WM_HOTKEY = 0x0312
WM_QUIT = 0x0012
KEYS = {"up": 0x26, "down": 0x28, "left": 0x25, "right": 0x27, "space": 0x20,
        "pageup": 0x21, "pagedown": 0x22, "home": 0x24, "end": 0x23}

log = logging.getLogger("hotkey")


def parse(spec):
    """"ctrl+alt+m" → (修飾鍵, 虛擬鍵碼)"""
    mods, vk = 0, None
    for part in spec.lower().replace(" ", "").split("+"):
        if part in MODS:
            mods |= MODS[part]
        elif part in KEYS:
            vk = KEYS[part]
        elif len(part) == 1 and part.isalnum():
            vk = ord(part.upper())
        elif part.startswith("f") and part[1:].isdigit() and 1 <= int(part[1:]) <= 24:
            vk = 0x70 + int(part[1:]) - 1
        else:
            raise ValueError("看不懂的按鍵：" + part)
    if vk is None:
        raise ValueError("快速鍵少了一般按鍵：" + spec)
    return mods, vk


class Hotkeys(threading.Thread):
    """bindings：[(\"ctrl+alt+m\", callback), ...]；callback 在這個執行緒裡被呼叫。"""

    def __init__(self, bindings):
        super().__init__(daemon=True, name="hotkeys")
        self.bindings = list(bindings)
        self.failed = []   # 註冊不了的（被別的程式佔走）
        self._tid = None
        self._ready = threading.Event()

    def run(self):
        import comtypes
        comtypes.CoInitialize()   # callback 會用到 COM（調音量）
        self._tid = kernel32.GetCurrentThreadId()
        for i, (spec, _) in enumerate(self.bindings):
            try:
                mods, vk = parse(spec)
            except ValueError as e:
                log.warning("%s", e)
                self.failed.append(spec)
                continue
            if not user32.RegisterHotKey(None, i + 1, mods | MOD_NOREPEAT, vk):
                log.warning("快速鍵 %s 註冊失敗（可能被別的程式用了）", spec)
                self.failed.append(spec)
        self._ready.set()
        msg = wt.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == WM_HOTKEY and 1 <= msg.wParam <= len(self.bindings):
                try:
                    self.bindings[msg.wParam - 1][1]()
                except Exception:
                    log.exception("快速鍵 %s 執行失敗", self.bindings[msg.wParam - 1][0])
        for i in range(len(self.bindings)):
            user32.UnregisterHotKey(None, i + 1)

    def wait_ready(self, timeout=2):
        self._ready.wait(timeout)

    def stop(self):
        if self._tid:
            user32.PostThreadMessageW(self._tid, WM_QUIT, 0, 0)
