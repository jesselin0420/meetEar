"""在一段文字裡找有沒有叫到你的名字。

中文轉成拼音再比（不管聲調），所以語音辨識寫成同音字也抓得到：
「林家宏」和「林佳鴻」都算。另外把台灣口音常混的音當成一樣：
zh/z、ch/c、sh/s、ing/in、eng/en。英文名不分大小寫、要整個字相同。

    m = NameMatcher(["林家宏", "家宏", "Jesse"])
    m.find("那家鴻你覺得呢")   → ["家宏"]
"""
import re

from pypinyin import lazy_pinyin

_TOKEN = re.compile(r"[㐀-鿿]+|[A-Za-z]+")


def _fuzzy(syl):
    for a, b in (("zh", "z"), ("ch", "c"), ("sh", "s")):
        if syl.startswith(a):
            syl = b + syl[len(a):]
            break
    if syl.endswith("ing"):
        syl = syl[:-1]
    elif syl.endswith("eng"):
        syl = syl[:-1]
    return syl


def tokens(text):
    """中文 → 一個字一個拼音音節；英文 → 一個字一個 token；全部小寫。"""
    out = []
    for m in _TOKEN.finditer(text):
        t = m.group()
        if t.isascii():
            out.append(t.lower())
        else:
            out.extend(_fuzzy(s) for s in lazy_pinyin(t))
    return out


class NameMatcher:
    def __init__(self, names):
        self.names = [(n, tokens(n)) for n in names if tokens(n)]

    def find(self, text):
        t = tokens(text)
        hits = []
        for name, nt in self.names:
            k = len(nt)
            if any(t[i:i + k] == nt for i in range(len(t) - k + 1)):
                hits.append(name)
        return hits
