"""결혼 소식(화촉, 결혼란, 혼맥 기사)에서 양가 부모와 신랑신부를 뽑는 파서.

지원 형식
  결혼란   △김광석(기아이동대리점 대표)·주정희씨 장남 우진군, 안명식(모터솔루션 대표)·박용희씨의 장녀 소민양 = 8일 ...
           ▲이병관(경기연구원 대외협력처장)·김병혜씨 장남 규현군과 이윤종·이미영씨 장녀 수진양= 14일 ...
           ▶홍무곤(전 부산상공회의소 이사) 김선애 씨 아들 지원 군, 탁효찬 안광숙 씨 딸 수빈 양 = 9일 ...
  기사     정몽구 현대정공회장의 장남인 의선씨(26)와 정도원 강원산업부회장의 장녀인 지선씨(23)가 29일 ... 결혼.
"""
import re
from dataclasses import dataclass, field

from obit_parse import PUBLIC_RE, Person, is_public, parse_person, split_people

CHILD_RELS = ["막내아들", "외아들", "외동아들", "맏아들", "큰아들", "둘째아들", "셋째아들", "장남", "차남", "삼남", "사남",
              "오남", "아들", "막내딸", "외동딸", "외딸", "맏딸", "큰딸", "둘째딸", "셋째딸", "장녀", "차녀", "삼녀", "사녀",
              "오녀", "딸", "막내", "장손", "손자", "손녀", "외손자", "외손녀"]
SIDE_RE = re.compile(
    r"(?P<parents>[^=]*?)\s*(?:씨|님)?\s*의?\s*"
    r"(?P<rel>" + "|".join(CHILD_RELS) + r")\s*(?:인\s*)?"
    r"(?P<child>[가-힣]{1,4}?)\s*(?:\((?P<ctitle>[^)]*)\))?\s*(?P<suf>군|양|씨)(?=[^가-힣]|과|와|가|이|은|는|$)"
    r"\s*(?:\((?P<ctitle2>[^)]*)\))?")
WEDDING_WORDS = re.compile(r"화촉|결혼|혼례|혼사|백년가약|사돈|웨딩|예식|=")
HANJA_PAIR = re.compile(r"[㐀-鿿豈-﫿]+\(([가-힣\s]+)\)")


@dataclass
class Side:
    parents: list = field(default_factory=list)   # [Person]
    rel: str = ""
    child: Person = None


@dataclass
class Wedding:
    a: Side
    b: Side
    raw: str = ""


def hangulize(text: str) -> str:
    """신문 아카이브의 '鄭夢九(정몽구)' 표기를 한글로."""
    text = re.sub(r"<[^>]+>", "", text)
    return HANJA_PAIR.sub(lambda m: m.group(1), text)


def _parents(text: str) -> list:
    text = re.split(r"[.…○〇?!\"'』」“”\n]", text)[-1]
    text = re.sub(r"^[\s,，、△▲▶■◆—-]*", "", text)
    text = re.sub(r"^(?:과|와|및)\s+", "", text).strip()
    text = re.sub(r"\s*(?:씨|님)\s*의?$|의$", "", text).strip()
    text = re.sub(r"^\[[^\]]*\]\s*", "", text)
    out = []
    for item in split_people(text):
        item = item.strip()
        toks = item.split()
        # "탁효찬 안광숙" 처럼 이름만 띄어 쓴 부모
        if len(toks) > 1 and all(re.fullmatch(r"[가-힣]{2,4}(?:씨)?", t) for t in toks):
            out.extend(parse_person(t) for t in toks)
            continue
        p = parse_person(item)
        # "노태우대통령", "신명수회장" 처럼 이름과 직함을 붙여 쓴 옛 표기
        glued = re.fullmatch(r"([가-힣]{3})([가-힣A-Za-z]{2,}(?:\s[가-힣A-Za-z]+)*)", item)
        if (not p or len(p.name) < 2) and glued and PUBLIC_RE.search(glued.group(2)):
            p = Person(name=glued.group(1), title=glued.group(2), public=is_public(glued.group(2)))
        # "동방유량 신명수회장": 앞이 이름 같지 않고 끝 낱말이 이름+직함이면 끝 낱말을 사람으로
        last = re.fullmatch(r"([가-힣]{3})([가-힣]{2,})", toks[-1]) if len(toks) > 1 else None
        if (last and not re.fullmatch(r"[가-힣]{3}", toks[0]) and "(" not in item
                and PUBLIC_RE.search(last.group(2))):
            title = " ".join(toks[:-1]) + " " + last.group(2)
            p = Person(name=last.group(1), title=title, public=is_public(title))
        if p:
            out.append(p)
    merged = []
    for p in out:
        if not p:
            continue
        # "박기억(성령교회) 목사" 의 '목사' 처럼 이름 자리에 온 직함은 앞사람 직함에 붙인다
        if re.fullmatch(r"(목사|신부|스님|장로|권사|집사|교수|박사|원장|변호사|의원|위원|회장|사장|대표)", p.name):
            if merged:
                merged[-1].title = (merged[-1].title + " " + p.name).strip()
                merged[-1].public = is_public(merged[-1].title)
            continue
        merged.append(p)
    out = [p for p in merged if 2 <= len(p.name) <= 4]
    return out[:2]


def parse_wedding_text(text: str, column: bool = False) -> list:
    """column=True 는 결혼란처럼 글 전체가 결혼 소식인 경우 (결혼, 화촉 같은 낱말이 없어도 받는다)."""
    text = re.sub(r"[ \t]{2,}", "\n", hangulize(text))
    text = "\n".join(" ".join(line.split()) for line in text.split("\n"))
    out = []
    for entry in re.split(r"(?=[△▲▶■◆])", text):
        head = entry.split("=")[0]
        sides = []
        last = 0
        for m in SIDE_RE.finditer(head):
            parents = _parents(head[last:m.start("rel")])
            last = m.end()
            child_name = m.group("child")
            ctitle = (m.group("ctitle") or m.group("ctitle2") or "").strip()
            if re.fullmatch(r"\d{1,3}(세)?", ctitle):
                ctitle = ""
            sur = parents[0].name[0] if parents else ""
            if sur and (len(child_name) == 1 or (len(child_name) == 2 and child_name[0] != sur)):
                child_name = sur + child_name
            child = Person(name=child_name, title=ctitle, public=is_public(ctitle), role="신랑신부")
            sides.append(Side(parents=parents, rel=m.group("rel"), child=child))
        if len(sides) < 2 or not (column or WEDDING_WORDS.search(entry)):
            continue
        pairs = [(sides[i], sides[i + 1]) for i in range(len(sides) - 1)]
        best = ([p for p in pairs if p[0].parents and p[1].parents] or
                [p for p in pairs if p[0].parents or p[1].parents])
        if best:
            a, b = best[0]
            out.append(Wedding(a=a, b=b, raw=entry.strip()[:300]))
    return out
