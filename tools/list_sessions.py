"""測試 1：列出現在每個程式的聲音（開會時跑，確認兩個會議能不能分開調）。

    .venv\\Scripts\\python tools\\list_sessions.py          列一次
    .venv\\Scripts\\python tools\\list_sessions.py --watch  每 2 秒列一次（Ctrl+C 結束）

看結果：兩個會議如果出現在不同的「執行檔」，就能分開調；
新版 Teams 的聲音如果出現在 msedgewebview2.exe，要把它加進 config.json 的 apps。
"""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from pycaw.pycaw import AudioUtilities  # noqa: E402

STATES = {0: "閒置", 1: "出聲中", 2: "已結束"}


def dump():
    print(f"{'PID':>7}  {'執行檔':<28} {'狀態':<6} {'音量':>5}  名稱")
    for s in AudioUtilities.GetAllSessions():
        p = s.Process
        try:
            exe = p.name() if p else "(系統音效)"
        except Exception:
            exe = "?"
        try:
            vol = f"{round(s.SimpleAudioVolume.GetMasterVolume() * 100)}%"
        except Exception:
            vol = "?"
        print(f"{s.ProcessId:>7}  {exe:<28} {STATES.get(s.State, s.State):<6} {vol:>5}  {s.DisplayName or ''}")


if __name__ == "__main__":
    if "--watch" in sys.argv:
        while True:
            os.system("cls")
            dump()
            time.sleep(2)
    else:
        dump()
