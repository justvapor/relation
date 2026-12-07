"""한자 이름을 한글로 읽는다.

읽기 표(hanja_map.json)는 네이버 뉴스 라이브러리 지면의 "鄭夢九(정몽구)" 같은 한자와 한글 쌍에서
글자 위치별로 가장 많이 쓰인 읽기를 모아 만든 것이다. first 는 낱말 첫 글자(대개 성), rest 는 나머지 글자의 읽기.
"""
import json
import re
import unicodedata
from pathlib import Path

H = "㐀-鿿豈-﫿"
HAN_RE = re.compile(f"[{H}]+")
_MAP = json.loads((Path(__file__).with_name("hanja_map.json")).read_text(encoding="utf-8"))
FIRST, REST = _MAP["first"], _MAP["rest"]
REST.update({"樂": "락"})   # 이름에서는 음악의 "악"보다 "락"으로 읽는다

# 두음법칙: 이름 첫 글자의 ㄹ, ㄴ 소리를 바꾼다 (락 -> 낙, 려 -> 여, 녀 -> 여)
_YI = {2, 6, 12, 17, 20, 7}   # ㅑ ㅕ ㅛ ㅠ ㅣ ㅖ (중성 번호)


def _initial_law(ch: str) -> str:
    code = ord(ch) - 0xAC00
    if not 0 <= code < 11172:
        return ch
    cho, jung, jong = code // 588, (code % 588) // 28, code % 28
    if cho == 5:        # ㄹ
        cho = 11 if jung in _YI else 2
    elif cho == 2 and jung in _YI:   # ㄴ
        cho = 11
    else:
        return ch
    return chr(0xAC00 + cho * 588 + jung * 28 + jong)


def _read(c: str, primary: dict, secondary: dict) -> str:
    return primary.get(c) or secondary.get(c) or c


def read_word(w: str) -> str:
    """세 글자 이상은 성+이름으로, 한두 글자는 성을 뺀 이름(형제 나열 '朴珠煥.樂煥')으로 읽는다."""
    if len(w) >= 3:
        return _read(w[0], FIRST, REST) + "".join(_read(c, REST, FIRST) for c in w[1:])
    s = "".join(_read(c, REST, FIRST) for c in w)
    return _initial_law(s[0]) + s[1:] if s else s


def to_hangul(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)
    # "鄭夢九(정몽구)" 처럼 한글이 같이 적힌 곳은 한글만 남긴다
    text = re.sub(rf"[{H}]+\(([가-힣]+)\)", r"\1", text)
    return HAN_RE.sub(lambda m: read_word(m.group(0)), text)
