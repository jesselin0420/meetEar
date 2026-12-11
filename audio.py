"""每個程式各自的音量（Windows Core Audio 的 audio session）。

Windows 是「一個程式一組音量」，不是一個視窗一組；同一個 Chrome 的所有分頁共用一組。
一個程式可能有好幾個 session，這裡用「程式代號」把它們綁在一起調：
  - 一般程式：執行檔名稱（小寫），例如 "zoom.exe"
  - 瀏覽器：用 MeetEar 另外開的那一個（獨立的使用者資料夾）是 "chrome.exe#bg"，
    平常用的是 "chrome.exe"。兩個是不同的程式，Windows 可以分開調音量。

COM 物件不能跨執行緒用：每個執行緒要先 comtypes.CoInitialize()，
而且每次都重新抓 session，不要把 session 存起來給別的執行緒用。
"""
import os
import subprocess
import winreg

import psutil
from pycaw.pycaw import AudioUtilities

BG = "#bg"
BROWSERS = ("chrome.exe", "msedge.exe")
# MeetEar 另外開的瀏覽器用的資料夾（裡面一個瀏覽器一個子資料夾）
BG_ROOT = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "MeetEar", "browser")

_keys = {}   # (pid, 啟動時間) → 程式代號：瀏覽器要查命令列，查一次就記住


def _is_bg_dir(path):
    try:
        full = os.path.normcase(os.path.abspath(path.strip('"')))
    except (TypeError, ValueError):
        return False
    root = os.path.normcase(BG_ROOT)
    return full == root or full.startswith(root + os.sep)


def app_key(p):
    """psutil.Process → 程式代號。"""
    name = p.name().lower()
    if name not in BROWSERS:
        return name
    ck = (p.pid, p.create_time())
    if ck in _keys:
        return _keys[ck]
    key = name
    try:
        # 出聲的是瀏覽器的子程式（音效服務），往上找到主程式，看它的 --user-data-dir
        root = p
        for _ in range(10):
            par = root.parent()
            if par is None or par.name().lower() != name:
                break
            root = par
        for arg in root.cmdline():
            if arg.lower().startswith("--user-data-dir=") and _is_bg_dir(arg.split("=", 1)[1]):
                key = name + BG
                break
    except psutil.Error:
        pass
    if len(_keys) > 500:
        _keys.clear()
    _keys[ck] = key
    return key


def sessions_by_app():
    """{程式代號: [session, ...]}，只列出有對應程式的 session。"""
    res = {}
    for s in AudioUtilities.GetAllSessions():
        p = s.Process
        if p is None:   # 系統音效
            continue
        try:
            key = app_key(p)
        except Exception:   # 程式剛好結束、或沒權限
            continue
        res.setdefault(key, []).append(s)
    return res


def get_volume(sessions):
    """0.0～1.0；好幾個 session 時回傳最大的那個。"""
    vols = []
    for s in sessions:
        try:
            vols.append(s.SimpleAudioVolume.GetMasterVolume())
        except Exception:
            pass
    return max(vols) if vols else None


def set_volume(sessions, v):
    v = max(0.0, min(1.0, float(v)))
    for s in sessions:
        try:
            s.SimpleAudioVolume.SetMasterVolume(v, None)
        except Exception:   # session 剛好消失
            pass


# ───────────── 另外開一個瀏覽器（背景會議用） ─────────────

def find_browser(exe):
    """從登錄檔（App Paths）找瀏覽器的完整路徑，找不到回傳 None。"""
    sub = r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths" + "\\" + exe
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            with winreg.OpenKey(hive, sub) as k:
                path = winreg.QueryValue(k, None)
            if path and os.path.exists(path.strip('"')):
                return path.strip('"')
        except OSError:
            pass
    guesses = {
        "chrome.exe": [r"%ProgramFiles%\Google\Chrome\Application\chrome.exe",
                       r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe",
                       r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"],
        "msedge.exe": [r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe",
                       r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe"],
    }
    for g in guesses.get(exe, []):
        path = os.path.expandvars(g)
        if os.path.exists(path):
            return path
    return None


def launch_bg_browser(exe, path=None, url=None):
    """開一個獨立的瀏覽器（自己的使用者資料夾 → Windows 當成另一個程式）。
    回傳 None 表示成功，否則是錯誤訊息。"""
    path = path or find_browser(exe)
    if not path:
        return f"找不到 {exe}，請在設定檔的 bg_browser_path 填完整路徑"
    data_dir = os.path.join(BG_ROOT, os.path.splitext(exe)[0])
    os.makedirs(data_dir, exist_ok=True)
    args = [path, f"--user-data-dir={data_dir}", "--no-first-run", "--no-default-browser-check", "--new-window"]
    if url:
        args.append(url)
    try:
        subprocess.Popen(args, close_fds=True)
    except OSError as e:
        return f"開不了 {path}：{e}"
    return None
