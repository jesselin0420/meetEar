"""測試 2：看會議軟體的字幕讀不讀得到（UI Automation）。

先在會議裡打開字幕（Teams：⋯ → 語言與語音 → 顯示即時字幕；Zoom：字幕 → 顯示字幕），
有人講話時執行：

    .venv\\Scripts\\python tools\\dump_uia.py Teams          把標題含 "Teams" 的視窗所有文字寫到 uia_dump.txt
    .venv\\Scripts\\python tools\\dump_uia.py Teams --watch  每秒印出「新出現」的文字（Ctrl+C 結束）

看結果：如果看得到字幕句子，而且旁邊有發言人名字，就能知道「誰叫你」。
注意：uia_dump.txt 會有會議內容，看完就刪掉，不要傳出去。
"""
import sys
import time

import uiautomation as auto

MAX_DEPTH = 40


def find_windows(keyword):
    kw = keyword.lower()
    return [w for w in auto.GetRootControl().GetChildren() if kw in (w.Name or "").lower()]


def walk(ctrl, depth=0):
    """(深度, 控制項類型, 名稱/文字)"""
    if depth > MAX_DEPTH:
        return
    text = ctrl.Name or ""
    try:
        vp = ctrl.GetValuePattern()
        if vp and vp.Value:
            text = text + " | " + vp.Value if text else vp.Value
    except Exception:
        pass
    yield depth, ctrl.ControlTypeName, text
    try:
        children = ctrl.GetChildren()
    except Exception:
        return
    for c in children:
        yield from walk(c, depth + 1)


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return
    wins = find_windows(sys.argv[1])
    if not wins:
        print("找不到標題含", sys.argv[1], "的視窗。現在的視窗有：")
        for w in auto.GetRootControl().GetChildren():
            if w.Name:
                print("  ", w.Name)
        return
    print("找到：", [w.Name for w in wins])

    if "--watch" in sys.argv:
        seen = set()
        while True:
            for w in wins:
                for _, typ, text in walk(w):
                    if text and text not in seen:
                        seen.add(text)
                        print(time.strftime("%H:%M:%S"), f"[{typ}]", text)
            time.sleep(1)
    else:
        with open("uia_dump.txt", "w", encoding="utf-8") as f:
            for w in wins:
                for depth, typ, text in walk(w):
                    f.write("  " * depth + f"[{typ}] {text}\n")
        print("寫到 uia_dump.txt")


if __name__ == "__main__":
    with auto.UIAutomationInitializerInThread():
        main()
