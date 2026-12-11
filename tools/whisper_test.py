"""測試 3：語音辨識聽不聽得出你的名字。

錄一段有人叫你名字的會議聲音存成 .wav（例如用 Windows 的「錄音機」，或請同事唸），然後：

    .venv\\Scripts\\python tools\\whisper_test.py 錄音.wav 林家宏 家宏 Jesse

第一次會下載模型（small 約 500MB）。可以加 --model medium 換更準但更慢的模型，
有 NVIDIA 顯示卡加 --gpu。

看結果：每一句的文字、花了多少時間、哪幾句比對到你的名字。
跑的時間比錄音長度短很多，才來得及即時提醒。
"""
import argparse
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from faster_whisper import WhisperModel  # noqa: E402

from namematch import NameMatcher  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("wav")
    ap.add_argument("names", nargs="+", help="你的名字、綽號、英文名")
    ap.add_argument("--model", default="small")
    ap.add_argument("--gpu", action="store_true")
    ap.add_argument("--lang", default=None, help="zh / en；不給就自動判斷（中英混合時不要給）")
    a = ap.parse_args()

    t0 = time.time()
    model = WhisperModel(a.model, device="cuda" if a.gpu else "cpu",
                         compute_type="float16" if a.gpu else "int8")
    print(f"載入模型 {time.time() - t0:.1f} 秒")

    # 把名字放進提示，辨識時比較會寫成正確的字
    prompt = "會議中可能會提到：" + "、".join(a.names) + "。"
    matcher = NameMatcher(a.names)

    t0 = time.time()
    segments, info = model.transcribe(a.wav, language=a.lang, initial_prompt=prompt, vad_filter=True)
    hits = 0
    for seg in segments:
        found = matcher.find(seg.text)
        mark = "  ← 叫到你：" + "、".join(found) if found else ""
        hits += bool(found)
        print(f"[{seg.start:6.1f}–{seg.end:6.1f}] {seg.text.strip()}{mark}")
    took = time.time() - t0
    print(f"\n語言 {info.language}，錄音 {info.duration:.1f} 秒，辨識花 {took:.1f} 秒"
          f"（{info.duration / max(took, 0.01):.1f} 倍速），比對到 {hits} 句")


if __name__ == "__main__":
    main()
