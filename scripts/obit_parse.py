"""부고 기사 본문을 구조화된 레코드로 바꾸는 파서.

언론사별로 표기가 조금씩 다르다.
  연합뉴스/한국경제  ▲ 박종윤씨 별세, 김창완(태권도신문 대표)씨 모친상 = 2일, ...
  조선일보           ▲김정락 대목장 별세, 강연순 남편상, 노환도·나재희 MBC 조명감독 장인상=29일...
  중앙일보           ▶김경한씨(전 대전 MBC 상무이사) 별세, 김욱동·혁동·명동씨 부친상=9일 ...
  매일경제           ▲허정씨 별세, 허승호(전 한국신문잉크 사장) 허호진(SMR효상 전무) 허보희씨(한온시스템 사외이사) 부친상=...
"""
import html
import re
from dataclasses import dataclass, field, asdict

# "X상"의 X 로 상주 역할(고인 기준)을 정한다.
REL_ROLE = {
    "부친": "자녀", "모친": "자녀", "선친": "자녀", "부모": "자녀", "아버지": "자녀", "어머니": "자녀",
    "장인": "사위", "장모": "사위", "빙부": "사위", "빙모": "사위",
    "시부": "며느리", "시모": "며느리", "시부모": "며느리", "시아버지": "며느리", "시어머니": "며느리",
    "남편": "배우자", "부군": "배우자", "부인": "배우자", "아내": "배우자", "배우자": "배우자", "처": "배우자",
    "조부": "손주", "조모": "손주", "외조부": "외손주", "외조모": "외손주",
    "형": "형제자매", "형님": "형제자매", "오빠": "형제자매", "언니": "형제자매", "누나": "형제자매",
    "누님": "형제자매", "동생": "형제자매", "남동생": "형제자매", "여동생": "형제자매",
    "형제": "형제자매", "자매": "형제자매", "남매": "형제자매",
    "처남": "인척", "매형": "인척", "매부": "인척", "시숙": "인척", "처형": "인척", "처제": "인척",
    "제수": "인척", "형수": "인척", "올케": "인척", "시누이": "인척",
    "아들": "부모", "딸": "부모", "자부": "시부모", "며느리": "시부모", "사위": "장인장모",
}
REL_RE = re.compile(r"(" + "|".join(sorted(REL_ROLE, key=len, reverse=True)) + r")상$")

# 공인 필터
PUBLIC_TITLES = [
    "대통령", "국무총리", "총리", "국회의장", "총재", "당대표", "원내대표",
    "국회의원", "시의원", "도의원", "구의원", "군의원", "장관", "차관", "청장", "처장", "도지사", "지사", "시장", "군수",
    "구청장", "교육감", "대사", "총영사", "비서관", "수석비서관",
    "대법관", "대법원장", "헌법재판관", "법원장", "검찰총장", "고검장", "지검장", "검사장",
    "회장", "부회장", "사장", "부사장", "대표", "행장", "부행장", "전무", "상무", "사외이사", "감사위원",
    "CEO", "CFO", "CTO",
    "국장", "주필", "논설주간", "편집인", "발행인",
    "총장", "학장", "이사장", "기관장",
]
NOT_PUBLIC = ["부장", "차장", "과장", "대리", "팀장", "사원", "회사원", "주무관", "부국장"]
PRIVATE_PLACES = ["한의원", "치과", "내과", "외과", "의원 원장", "학원", "어린이집", "유치원", "미용", "약국",
                  "센터 대표", "센터대표", "지국", "보급소", "가판", "후보", "클리닉", "의학과", "의원 대표"]
PUBLIC_RE = re.compile("|".join(sorted(PUBLIC_TITLES, key=len, reverse=True)))

NAME = r"[가-힣]{2,4}"
AGE_RE = re.compile(r"^\(?\s*(향년\s*)?\d{1,3}\s*(세)?\s*\)?$")


@dataclass
class Person:
    name: str
    title: str = ""
    role: str = ""
    public: bool = False
    rel: str = ""          # 원문의 관계어 (부친, 장인 ...)


@dataclass
class Obituary:
    deceased: Person
    mourners: list = field(default_factory=list)
    detail: str = ""
    raw: str = ""

    def to_dict(self):
        return asdict(self)


def is_public(title: str) -> bool:
    if not title or any(w in title.replace("대학원", "") for w in PRIVATE_PLACES):
        return False
    t = title.replace(" ", "")
    for bad in NOT_PUBLIC:
        if bad in t and not PUBLIC_RE.search(t.replace(bad, "")):
            return False
    if PUBLIC_RE.search(t):
        return True
    # 원장은 연구원, 감독원, 대학원 같은 기관의 장일 때만 인정 (개인 병원, 학원 원장 제외)
    return bool(re.search(r"(연구원|진흥원|감독원|개발원|정보원|평가원|심사원|대학원|국정원|감사원|공단|공사)\s*(원장|장)$", t)
                or re.search(r"(?<!병)원원장$", t))


def split_top(text: str, seps: str) -> list:
    """괄호 밖의 구분자로만 나눈다."""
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


def split_people(text: str) -> list:
    """상주 목록을 사람 단위로 나눈다. · , 와 함께 ') 이름' 형태의 공백 구분도 처리."""
    items = []
    for part in split_top(text, "·ㆍ,"):
        # 매일경제: "허승호(A) 허호진(B) 허보희씨(C)"
        items.extend(s.strip() for s in re.split(r"(?<=\))\s+(?=" + NAME + r")", part) if s.strip())
    return items


def parse_person(text: str):
    text = text.strip()
    # 이름 뒤의 '씨' 제거: "김경한씨(전 ...)", "김창완(...)씨", "홍나영씨"
    m = re.match(r"^([가-힣]{1,4}?)(?=씨|\s|\(|$)", text)
    if not m:
        return None
    name, rest = m.group(1), text[m.end():].strip()
    rest = re.sub(r"^씨\s*", "", rest)
    rest = re.sub(r"\s*씨$", "", rest).strip()
    title = ""
    if rest.startswith("("):
        pm = re.match(r"^\((.*?)\)\s*씨?\s*(.*)$", rest)
        if pm:
            title = pm.group(1).strip()
            tail = pm.group(2).strip()
            if AGE_RE.match(title):          # (59), (향년 81세)
                title = tail
            elif tail:
                title = title + " " + tail
    else:
        title = rest
    title = re.sub(r"\s*씨$", "", title).strip()
    if AGE_RE.match(title):
        title = ""
    return Person(name=name, title=title, public=is_public(title))


def parse_group(text: str, role: str, rel: str = "") -> list:
    out, surname = [], ""
    for item in split_people(text):
        p = parse_person(item)
        if not p:
            continue
        # 중앙일보식 "김욱동·혁동·명동씨": 앞사람이 세 글자 이름이고 뒤가 두 글자면 성을 붙인다.
        if surname and len(p.name) == 2 and out:
            p.name = surname + p.name
        if len(p.name) == 3:
            surname = p.name[0]
        p.role = role
        p.rel = rel
        out.append(p)
    return out


MALE_RELS = {"부친", "아버지", "선친", "시부", "시아버지", "장인", "빙부", "남편", "부군", "조부", "외조부"}
FEMALE_RELS = {"모친", "어머니", "시모", "시어머니", "장모", "빙모", "아내", "부인", "처", "조모", "외조모"}


def restore_surnames(deceased, mourners):
    """'최두식씨 별세, 두식·영식 부친상' 처럼 성을 뺀 이름에 집안 성을 붙인다.

    형제자매는 고인의 성, 자녀와 친손주는 집안의 성(고인이 남성이면 고인 성, 여성이면 남편이나 자녀들의 성).
    배우자, 사위, 며느리, 외손주는 성이 다를 수 있어 손대지 않는다.
    """
    rels = {m.rel for m in mourners}
    own = deceased.name[0]
    if rels & MALE_RELS:
        family = own
    elif rels & FEMALE_RELS:
        husband = [m.name for m in mourners if m.rel in ("아내", "부인", "처") and len(m.name) >= 2]
        kids = [m.name[0] for m in mourners if m.role == "자녀" and len(m.name) == 3]
        listed = [m.name for m in mourners if m.role == "자녀"]
        family = (husband[0][0] if husband else max(set(kids), key=kids.count) if kids
                  # 남편도, 성까지 적힌 자녀도 없으면 맨 앞 자녀의 성 ("김인·인정·인권 모친상")
                  else listed[0][0] if len(listed) >= 2 and len(listed[0]) >= 2 else "")
    else:
        family = ""
    keep = []
    for m in mourners:
        want = own if m.role == "형제자매" else family if m.role in ("자녀", "손주") else ""
        if len(m.name) == 1:               # "용·현 모친상" 처럼 외자 이름만 적은 경우
            if not want:
                continue
            m.name = want + m.name
        elif len(m.name) == 2 and want and m.name[0] != want:
            m.name = want + m.name
        keep.append(m)
    mourners[:] = keep


def _split_detail(entry: str):
    m = re.search(r"\s*[=＝]\s*", entry)
    if not m:
        return entry, ""
    return entry[: m.start()], entry[m.end():]


def parse_entry(entry: str):
    entry = entry.strip().lstrip("▲▶■◆").strip()
    entry = re.sub(r"별세\s*\.\s*", "별세, ", entry).replace("＝", "=")
    # 한겨레 옛 지면은 "◆김의식(OB베어스 총무부장)씨 모친=" 처럼 '상'을 생략한다
    entry = re.sub(r"(씨\)?\s*(?:" + "|".join(sorted(REL_ROLE, key=len, reverse=True)) + r"))\s*(?==)", r"\1상", entry)
    # 옛 지면(1990년대 이전)은 고인 이름 없이 "▲신구범씨(농림수산부 축산국장)부친상=" 처럼 상주만 적는다
    entry = re.sub(r"(상)\s*[,·]?\s*(?=[가-힣]{2,4}씨)", r"\1, ", entry)
    if "별세" not in entry and not REL_RE.search(_split_detail(entry)[0].strip()):
        return None
    people_part, detail = _split_detail(entry)
    deceased, mourners, pending = None, [], ""
    for chunk in split_top(people_part, ","):
        chunk = (pending + ", " + chunk) if pending else chunk
        chunk = chunk.strip().rstrip(".")
        if chunk.endswith("별세"):
            p = parse_person(chunk[: -len("별세")].strip())
            if p and len(p.name) >= 2:
                p.role = "고인"
                deceased = p
            pending = ""
            continue
        m = REL_RE.search(chunk)
        if not m:
            pending = chunk
            continue
        mourners.extend(parse_group(chunk[: m.start()].strip(), REL_ROLE[m.group(1)], m.group(1)))
        pending = ""
    if not deceased:
        if "별세" in entry or not mourners:
            return None
        deceased = Person(name="", role="고인")      # 이름이 적히지 않은 고인
        return Obituary(deceased=deceased, mourners=mourners, detail=detail.strip(), raw=entry)
    restore_surnames(deceased, mourners)
    return Obituary(deceased=deceased, mourners=mourners, detail=detail.strip(), raw=entry)


def clean(body: str) -> str:
    body = re.sub(r"<br\s*/?>", "\n", body)
    body = re.sub(r"<[^>]+>", "", body)
    return html.unescape(body).replace(" ", " ")


def parse_article(body: str) -> list:
    body = clean(body)
    body = body.replace("＝", "=")
    parts = [p for p in re.split(r"[▲▶◆■]", body) if "별세" in p or re.search(r"상=|씨\)?\s*[가-힣]{1,3}=", p.replace(" ", ""))]
    out = []
    for p in parts:
        ob = parse_entry(" ".join(p.split()))
        if ob:
            out.append(ob)
    return out
