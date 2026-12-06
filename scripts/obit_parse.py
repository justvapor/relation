"""부고 기사 본문을 구조화된 레코드로 바꾸는 파서.

언론사 부고는 대체로 아래 형식을 따른다.
  ▲김철수씨 별세, 김영희(가나전자 대표)·김민수씨 부친상, 이준호(다라은행 부행장)씨 장인상 = 6일, 서울아산병원 장례식장, 발인 8일 오전 7시

한 기사에 여러 건이 ▲ 로 이어 붙어 있는 경우가 많으므로 ▲ 단위로 나눈 뒤 처리한다.
"""
import re
from dataclasses import dataclass, field, asdict

# "X상" 에서 X 가 고인과 상주의 관계를 말해 준다. 값은 상주(조문을 받는 사람)의 역할.
REL_ROLE = {
    "부친": "자녀", "모친": "자녀", "선친": "자녀", "부모": "자녀",
    "장인": "사위", "장모": "사위", "빙부": "사위", "빙모": "사위",
    "시부": "며느리", "시모": "며느리", "시부모": "며느리",
    "남편": "배우자", "부군": "배우자", "부인": "배우자", "아내": "배우자",
    "조부": "손주", "조모": "손주", "외조부": "외손주", "외조모": "외손주",
    "형": "형제자매", "형님": "형제자매", "오빠": "형제자매", "언니": "형제자매",
    "누나": "형제자매", "누님": "형제자매", "동생": "형제자매", "남동생": "형제자매",
    "여동생": "형제자매", "형제": "형제자매", "자매": "형제자매", "제수": "형제자매",
    "처남": "인척", "매형": "인척", "매부": "인척", "시숙": "인척", "처형": "인척", "처제": "인척",
    "아들": "부모", "딸": "부모", "자부": "시부모", "사위": "장인장모",
}
REL_RE = re.compile(r"(" + "|".join(sorted(REL_ROLE, key=len, reverse=True)) + r")상$")

# 공인 필터: 이 직위가 직함에 들어 있어야 그래프에 올린다.
PUBLIC_TITLES = [
    # 정치, 행정
    "국회의원", "의원", "장관", "차관", "청장", "처장", "도지사", "지사", "시장", "군수",
    "구청장", "교육감", "대사", "총영사", "비서관", "수석",
    # 사법
    "대법관", "대법원장", "헌법재판관", "법원장", "검찰총장", "고검장", "지검장", "검사장",
    # 기업
    "회장", "부회장", "사장", "부사장", "대표", "행장", "부행장", "전무", "상무", "사외이사", "감사위원", "CEO", "CFO", "CTO",
    # 언론
    "국장", "주필", "논설주간", "편집인", "발행인",
    # 학계, 공공기관
    "총장", "학장", "이사장", "원장", "기관장",
]
# 공인 직위를 포함하지만 실제로는 하위 직급인 표현
NOT_PUBLIC = ["부장", "차장", "과장", "대리", "팀장", "사원", "회사원", "주무관", "부국장"]
# 공인 직위 단어가 들어가도 사적 영역인 업장
PRIVATE_PLACES = ["한의원", "치과", "내과", "외과", "의원 원장", "학원", "어린이집", "유치원", "미용", "약국"]
PUBLIC_RE = re.compile("|".join(sorted(PUBLIC_TITLES, key=len, reverse=True)))

NAME_RE = re.compile(r"^([가-힣]{2,4})")


@dataclass
class Person:
    name: str
    title: str = ""
    role: str = ""          # 고인 기준 관계 (자녀, 사위 ...). 고인 본인은 "고인"
    public: bool = False


@dataclass
class Obituary:
    deceased: Person
    mourners: list = field(default_factory=list)
    detail: str = ""        # = 뒤의 빈소, 발인 정보
    raw: str = ""

    def to_dict(self):
        return asdict(self)


def is_public(title: str) -> bool:
    if not title or any(w in title for w in PRIVATE_PLACES):
        return False
    t = title.replace(" ", "")
    # "전 OO 사장" 처럼 과거 직함도 인정. 하위 직급 표현만 있으면 제외.
    for bad in NOT_PUBLIC:
        t_wo = t.replace(bad, "")
        if bad in t and not PUBLIC_RE.search(t_wo):
            return False
    return bool(PUBLIC_RE.search(t))


def split_top(text: str, seps: str) -> list:
    """괄호 안의 구분자는 무시하고 나눈다."""
    out, depth, buf = [], 0, []
    for ch in text:
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth = max(0, depth - 1)
        if ch in seps and depth == 0:
            out.append("".join(buf).strip())
            buf = []
        else:
            buf.append(ch)
    out.append("".join(buf).strip())
    return [s for s in out if s]


def parse_person(text: str) -> Person | None:
    text = text.strip().rstrip("씨").strip()
    text = re.sub(r"씨$", "", text).strip()
    m = NAME_RE.match(text)
    if not m:
        return None
    name = m.group(1)
    rest = text[len(name):].strip()
    title = ""
    pm = re.match(r"^\((.*)\)\s*씨?$", rest)
    if pm:
        title = pm.group(1).strip()
    elif rest:
        # "김영희 가나전자 대표" 처럼 괄호 없이 직함을 붙인 경우
        title = re.sub(r"씨$", "", rest).strip()
    return Person(name=name, title=title, public=is_public(title))


def parse_entry(entry: str) -> Obituary | None:
    entry = entry.strip().strip("▲").strip()
    if "별세" not in entry:
        return None
    people_part, _, detail = _split_detail(entry)

    chunks = split_top(people_part, ",")
    deceased, mourners, pending = None, [], ""
    for chunk in chunks:
        chunk = (pending + ", " + chunk) if pending else chunk
        chunk = chunk.strip().rstrip(".")
        if chunk.endswith("별세"):
            p = parse_person(chunk[: -len("별세")].strip())
            if p:
                p.role = "고인"
                deceased = p
            pending = ""
            continue
        m = REL_RE.search(chunk)
        if not m:
            pending = chunk        # 쉼표로 이어진 상주 목록의 앞부분
            continue
        role = REL_ROLE[m.group(1)]
        names = chunk[: m.start()].strip()
        for item in split_top(names, "·ㆍ,"):
            p = parse_person(item)
            if p:
                p.role = role
                mourners.append(p)
        pending = ""
    if not deceased:
        return None
    return Obituary(deceased=deceased, mourners=mourners, detail=detail.strip(), raw=entry)


def _split_detail(entry: str):
    m = re.search(r"\s*[=＝]\s*", entry)
    if not m:
        return entry, "", ""
    return entry[: m.start()], "=", entry[m.end():]


def parse_article(body: str) -> list:
    """기사 본문 전체에서 부고 레코드를 모두 뽑는다."""
    body = body.replace(" ", " ")
    parts = [p for p in re.split(r"▲", body) if "별세" in p]
    if not parts and "별세" in body:
        parts = [body]
    out = []
    for p in parts:
        ob = parse_entry(" ".join(p.split()))
        if ob:
            out.append(ob)
    return out
