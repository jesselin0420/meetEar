"""設定檔 config.json（跟程式放在一起；第一次執行時自動建立）。"""
import json
import os

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")

DEFAULT = {
    # 哪些程式算會議軟體：執行檔名稱（小寫）→ 顯示名稱。
    # 不確定執行檔名稱的話，開會時跑 tools/list_sessions.py 看。
    "apps": {
        "ms-teams.exe": "Teams",
        "teams.exe": "Teams（舊版）",
        "zoom.exe": "Zoom",
        "ciscocollabhost.exe": "Webex",
        "atmgr.exe": "Webex（舊版）",
        "slack.exe": "Slack",
        "discord.exe": "Discord",
        "line.exe": "LINE",
        "chrome.exe": "Chrome",
        "msedge.exe": "Edge",
        "firefox.exe": "Firefox",
    },
    "main_volume": 1.0,          # 主會議的音量
    "background_volume": 0.15,   # 背景會議的音量
    "step": 0.05,                # 快速鍵每按一下調多少
    # 「開背景會議用的瀏覽器」：開哪一個、從哪個網址開始；路徑空白＝自動找
    "bg_browser": "chrome.exe",
    "bg_browser_path": "",
    "bg_url": "https://meet.google.com",
    "restore_on_exit": True,     # 結束時把會議軟體的音量都還原成 100%（Windows 會記住每個程式的音量）
    "hotkeys": {
        "swap": "ctrl+alt+m",          # 換下一個當主會議
        "background_up": "ctrl+alt+up",
        "background_down": "ctrl+alt+down",
    },
}


def load():
    cfg = json.loads(json.dumps(DEFAULT))   # 深複製
    if os.path.exists(PATH):
        with open(PATH, encoding="utf-8") as f:
            user = json.load(f)
        for k, v in user.items():
            if isinstance(v, dict) and isinstance(cfg.get(k), dict) and k != "apps":
                cfg[k].update(v)
            else:
                cfg[k] = v
        cfg["apps"] = {k.lower(): v for k, v in cfg["apps"].items()}
    else:
        save(cfg)
    return cfg


def save(cfg):
    with open(PATH, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
