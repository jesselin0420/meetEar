"""每個程式各自的音量（Windows Core Audio 的 audio session）。

Windows 是「一個程式一組音量」，不是一個視窗一組；同一個瀏覽器開兩個會議分不開。
一個程式可能有好幾個 session（例如瀏覽器），這裡用執行檔名稱把它們綁在一起調。

COM 物件不能跨執行緒用：每個執行緒要先 comtypes.CoInitialize()，
而且每次都重新抓 session，不要把 session 存起來給別的執行緒用。
"""
from pycaw.pycaw import AudioUtilities


def sessions_by_app():
    """{執行檔名稱（小寫）: [session, ...]}，只列出有對應程式的 session。"""
    res = {}
    for s in AudioUtilities.GetAllSessions():
        p = s.Process
        if p is None:   # 系統音效
            continue
        try:
            name = p.name().lower()
        except Exception:   # 程式剛好結束、或沒權限
            continue
        res.setdefault(name, []).append(s)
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
