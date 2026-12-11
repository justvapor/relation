"""수집된 부고(data/obituaries.jsonl)를 그래프 데이터(js/data.obit.js)로 변환한다.

규칙
- 같은 장례가 여러 언론사에 실린 경우 하나로 합친다(고인 이름이 같고 유족 이름이 절반 이상 겹치며 7일 이내).
- 같은 이름이고 소속이 같으면 같은 사람으로 본다. 기존 관계도(js/data.js) 인물과도 이렇게 맞춘다.
- 공인(직함 필터 통과)은 이름과 직함을 그대로 쓴다.
- 공인이 아니어도 소속이 있고 서로 다른 부고 2건 이상에 나와 두 집안을 잇는 사람은 "비공개 연결 인물"로 넣는다.
  이름, 직함, 기사 링크는 출력에 남기지 않는다.
- 고인은 유족을 잇는 중심 노드다. 고인 본인이 공인이면 그 사람 노드와 합친다.
- 공인이 2명 이상 들어 있는 연결망만 남기고, 아무것도 잇지 않는 고인, 비공개 노드는 뺀다.
- 결혼 소식(data/weddings*.jsonl)은 "부모 - 신랑 - 신부 - 부모" 로 잇는다. 신랑신부가 공인이 아니면
  결혼 1건마다 비공개 노드로 넣어 두 집안만 이어 준다.
- 네이버 뉴스 라이브러리(1999년 이전 지면) 부음과 결혼 기사도 같은 규칙으로 넣는다.

사용: python3 scripts/build_obit_graph.py
"""
import json
import re
import sys
from datetime import date
from collections import Counter
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from obit_parse import parse_article  # noqa: E402
from wedding_parse import parse_wedding_text  # noqa: E402

SRC = ROOT / "data" / "obituaries.jsonl"
# 부고: 언론사 부고면, 네이버 뉴스 라이브러리, 중앙일보 사이트맵(파트별 파일 포함)
SRCS = [SRC] + sorted((ROOT / "data").glob("obituaries_*.jsonl"))
WED_SRCS = [ROOT / "data" / "weddings.jsonl"] + sorted((ROOT / "data").glob("weddings_*.jsonl"))
OUT = ROOT / "js" / "data.obit.js"

POSITION_END = re.compile(r"(대표이사|대표|부회장|회장|부사장|사장|전무|상무|이사장|이사|부행장|행장|총장|학장|원장|"
                          r"장관|차관|청장|처장|국회의원|의원|국장|주필|대사|시장|도지사|군수|구청장|교육감|검사장|법원장|"
                          r"CEO|CFO|CTO)$")
PREFIX = {"전", "前", "현", "現", "겸", "및", "명예"}
# 단독으로는 기관을 가리키지 못해 다음 단어와 붙여야 하는 앞단어
JOIN_NEXT = {"법무법인", "사단법인", "재단법인", "학교법인", "사회복지법인", "의료법인", "회계법인", "세무법인",
             "특허법인", "도서출판", "주식회사", "(주)", "㈜", "주", "유한회사", "합자회사"}
# 지역, 나라 이름으로 시작하면 기관을 특정할 수 없어 소속으로 쓰지 않는다
PLACES = set("서울 부산 대구 인천 광주 대전 울산 세종 경기 강원 충북 충남 전북 전남 경북 경남 제주 "
             "수원 성남 고양 용인 창원 청주 천안 전주 포항 김해 서산 미국 한국 일본 중국 호주 영국 캐나다 독일 프랑스".split())


# 부고마다 줄임말과 정식 이름이 섞여 같은 기관이 둘로 갈리지 않도록 정식 이름으로 맞춘다
ORG_ALIAS = {
    "금융위": "금융위원회", "금감원": "금융감독원", "공정위": "공정거래위원회", "방통위": "방송통신위원회",
    "기재부": "기획재정부", "재경부": "재정경제부", "재정부": "기획재정부", "산업부": "산업통상자원부", "산자부": "산업자원부",
    "지경부": "지식경제부", "국토부": "국토교통부", "국토해양부": "국토해양부", "복지부": "보건복지부", "행안부": "행정안전부",
    "행자부": "행정자치부", "과기정통부": "과학기술정보통신부", "미래부": "미래창조과학부", "교육부": "교육부",
    "문체부": "문화체육관광부", "농식품부": "농림축산식품부", "해수부": "해양수산부", "고용부": "고용노동부",
    "노동부": "고용노동부", "중기부": "중소벤처기업부", "중기청": "중소기업청", "여가부": "여성가족부",
    "외통부": "외교통상부", "국세청": "국세청", "관세청": "관세청", "검찰청": "검찰청", "대검": "대검찰청",
    "서울중앙지검": "서울중앙지방검찰청", "헌재": "헌법재판소", "대법": "대법원", "감사원": "감사원",
    "국정원": "국가정보원", "한은": "한국은행", "산은": "한국산업은행", "수은": "한국수출입은행", "기은": "IBK기업은행",
    "예보": "예금보험공사", "캠코": "한국자산관리공사", "거래소": "한국거래소", "증권거래소": "한국거래소",
    "금투협": "금융투자협회", "전경련": "전국경제인연합회", "대한상의": "대한상공회의소", "경총": "한국경영자총협회",
    "KDI": "한국개발연구원", "한전": "한국전력공사", "한국전력": "한국전력공사", "LH": "한국토지주택공사",
}


def org_of(title: str) -> str:
    """'전 가나전자 대표이사' -> '가나전자', '법무법인 율촌 고문' -> '법무법인 율촌'"""
    toks = [t for t in re.split(r"[\s(),]+", title) if t]
    i = 0
    while i < len(toks):
        tok = toks[i]
        if tok in PREFIX or POSITION_END.search(tok):
            i += 1
            continue
        if tok in PLACES:
            return ""
        if tok in JOIN_NEXT:
            return f"{tok} {toks[i + 1]}" if i + 1 < len(toks) and not POSITION_END.search(toks[i + 1]) else ""
        return ORG_ALIAS.get(tok, tok)
    return ""


# 부고 속 소속을 기존 관계도의 기업집단 노드로 묶는 규칙
GROUP_ORG = {"현대자동차": "o_hmg", "현대차": "o_hmg", "현대자동차그룹": "o_hmg", "기아": "o_hmg", "현대모비스": "o_hmg",
             "네이버": "o_naver", "NAVER": "o_naver", "카카오": "o_kakao", "넥슨": "o_nexon", "엔씨소프트": "o_nc",
             "크래프톤": "o_krafton", "쿠팡": "o_coupang", "우아한형제들": "o_woowa", "비바리퍼블리카": "o_toss", "토스": "o_toss"}
GROUP_PREFIX = [("삼성", "o_samsung"), ("LG", "o_lg"), ("SK", "o_sk"), ("롯데", "o_lotte"), ("CJ", "o_cj"),
                ("신세계", "o_ssg"), ("이마트", "o_ssg"), ("카카오", "o_kakao")]


def norm_org(org: str) -> str:
    org = re.sub(r"^(\(주\)|㈜|주식회사|주)\s*|(\(주\)|㈜)$", "", org.strip())
    org = org.strip("·,.")
    return org if len(org) >= 2 else ""


def load_existing():
    text = (ROOT / "js" / "data.js").read_text(encoding="utf-8")
    nodes = re.findall(r'\{ id: "([^"]+)", kind: "person", name: "([^"]+)",[^}]*title: "([^"]*)"', text)
    return [{"id": i, "name": n, "title": t} for i, n, t in nodes]


def load_obits():
    """부고를 읽어 같은 장례끼리 합친다."""
    merged = []           # [{deceased, mourners{name: Person}, date, sources[]}]
    by_name, by_mourner, by_any = {}, {}, {}
    stats = {"articles": 0, "entries": 0}
    lines = [line for path in SRCS if path.exists() for line in path.read_text(encoding="utf-8").splitlines()]
    for line in lines:
        if not line.strip():
            continue
        art = json.loads(line)
        stats["articles"] += 1
        for ob in parse_article(art["body"].replace("\ufffd", " ")):
            stats["entries"] += 1
            names = {m.name for m in ob.mourners}
            d = date.fromisoformat(art["date"])
            target = None
            if ob.deceased.name:
                cands = by_name.get(ob.deceased.name, [])
            else:
                # 고인 이름 없이 상주만 적은 부고: 같은 상주가 같은 관계어로 나온 부고끼리 합친다
                rels = {(m.name, m.rel) for m in ob.mourners}
                cands = [c for m in ob.mourners for c in by_mourner.get(m.name, [])
                         if rels & {(x.name, x.rel) for x in c["mourners"].values()}]
            for cand in cands:
                other = set(cand["mourners"])
                small = min(len(names), len(other)) or 1
                if abs((cand["date"] - d).days) <= 7 and len(names & other) / small >= 0.5:
                    target = cand
                    break
            if target is None and ob.deceased.name:
                # 고인 이름 표기가 한 글자 다른 같은 장례(배순례/배순예): 성이 같고 상주가 겹치면 합친다
                for cand in {id(c): c for m in ob.mourners for c in by_any.get(m.name, [])}.values():
                    cn = cand["deceased"].name
                    if not similar_name(cn, ob.deceased.name):
                        continue
                    other = set(cand["mourners"])
                    small = min(len(names), len(other)) or 1
                    if abs((cand["date"] - d).days) <= 7 and len(names & other) >= 2 and len(names & other) / small >= 0.5:
                        target = cand
                        break
            src = {"press": art.get("press", ""), "date": art["date"], "url": art.get("url", ""),
                   "via": art.get("via", "")}
            if target is None:
                target = {"deceased": ob.deceased, "mourners": {}, "date": d, "sources": []}
                merged.append(target)
                by_name.setdefault(ob.deceased.name, []).append(target)
                if not ob.deceased.name:
                    for m in ob.mourners:
                        by_mourner.setdefault(m.name, []).append(target)
            for m in ob.mourners:
                if target not in by_any.setdefault(m.name, []):
                    by_any[m.name].append(target)
            if ob.deceased.name:
                target.setdefault("names", Counter())[ob.deceased.name] += 1
            elif ob.deceased.title and not target["deceased"].title:
                target["deceased"] = ob.deceased
            for m in ob.mourners:
                old = target["mourners"].get(m.name)
                if old is None or (m.title and not old.title):
                    target["mourners"][m.name] = m
            target["sources"].append(src)
    for t in merged:
        names_seen = t.pop("names", None)
        if names_seen and len(names_seen) > 1:
            best = names_seen.most_common(1)[0][0]
            if best != t["deceased"].name:
                t["deceased"] = replace(t["deceased"], name=best)
    return merged, stats


def similar_name(a, b):
    """성이 같고 길이가 같으며 이름 한 글자만 다르면 같은 사람의 다른 표기로 본다."""
    if not a or not b or a == b or len(a) != len(b) or len(a) < 3 or a[0] != b[0]:
        return False
    return sum(x != y for x, y in zip(a, b)) == 1


def load_weddings():
    """결혼 소식을 읽어 같은 결혼(신랑신부 이름이 같음)끼리 합친다."""
    out, seen = [], {}
    stats = {"wedding_articles": 0, "wedding_entries": 0}
    for path in WED_SRCS:
        if not path.exists():
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            art = json.loads(line)
            stats["wedding_articles"] += 1
            column = not art.get("via")       # 결혼란은 글 전체가 결혼 소식
            for w in parse_wedding_text(art["body"].replace("\ufffd", " "), column=column):
                stats["wedding_entries"] += 1
                key = tuple(sorted((w.a.child.name, w.b.child.name)))
                src = {"press": art.get("press", ""), "date": art.get("date", ""), "url": art.get("url", ""),
                       "via": art.get("via", "")}
                if key in seen:
                    seen[key]["sources"].append(src)
                    continue
                rec = {"w": w, "sources": [src]}
                seen[key] = rec
                out.append(rec)
    return out, stats


DART_SRCS = sorted((ROOT / "data").glob("dart_web_*.jsonl")) + sorted((ROOT / "data").glob("dart_hyslr_*.jsonl"))


def dart_api_norm(r):
    """Open DART API(hyslrSttus) 한 줄을 공시 화면 수집 형식으로 맞춘다."""
    rows = r.get("rows") or []
    if not rows:
        return None
    return {"rcpNo": rows[0].get("rcept_no", ""), "corp_code": r["corp_code"], "corp_name": r["corp_name"],
            "report": f"사업보고서 ({r['year']}.12)",
            "rows": [{"nm": x.get("nm") or "", "relate": x.get("relate") or "",
                      "end_rt": x.get("trmend_posesn_stock_qota_rt") or ""} for x in rows]}
DART_SELF = {"본인", "최대주주", "최대주주본인", "최대주주 본인", "본 인", "최대 주주", "최대주주(본인)"}
DART_KIN = [  # (관계어 목록, 링크 label = 그 사람이 최대주주에게 누구인지)
    ({"배우자", "처", "부인", "남편", "배우자(처)"}, "배우자"),
    ({"자", "자녀", "아들", "딸", "장남", "차남", "삼남", "장녀", "차녀", "삼녀", "자(子)", "녀"}, "자녀"),
    ({"부", "모", "부친", "모친", "부모"}, "부모"),
    ({"형", "제", "형제", "자매", "누나", "누이", "동생", "남동생", "여동생", "형제자매", "오빠", "언니", "매"}, "형제자매"),
    ({"손자", "손녀", "손주", "외손자", "외손녀"}, "손주"),
    ({"사위"}, "사위"),
    ({"며느리", "자부"}, "며느리"),
    ({"조카", "질"}, "조카"),
    ({"친인척", "친족", "친척", "혈족", "인척", "6촌 이내의 혈족", "4촌 이내의 인척", "6촌이내 혈족",
      "4촌이내 인척", "처남", "매제", "매형", "제부", "형부", "시숙", "처제", "동서", "올케", "제수", "형수"}, "친인척"),
]
DART_PERSON = re.compile(r"[가-힣]{2,4}")
DART_CORP_JUNK = re.compile(r"\(주\)|㈜|주식회사|\(유\)|\s+")


def dart_kin(relate):
    r = re.sub(r"^(최대주주의|최대주주|본인의)\s*", "", relate.replace(" ", "")).strip()
    r = re.sub(r"\(.*?\)$", "", r)
    for words, label in DART_KIN:
        if r in {w.replace(" ", "") for w in words}:
            return label
    return None


def load_dart():
    """DART 사업보고서 '최대주주 및 특수관계인' 표: 회사마다 사업연도별 최신 보고서를 쓴다."""
    latest = {}
    for path in DART_SRCS:
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                r = json.loads(line)
            except json.JSONDecodeError:   # 수집 중인 파일의 마지막 줄
                continue
            if "year" in r and "rcpNo" not in r:
                r = dart_api_norm(r)
                if r is None:
                    continue
            m = re.search(r"\((\d{4})\.\d{2}\)", r.get("report", ""))
            if not m or not r.get("rows"):
                continue
            key = (r.get("corp_code") or r["corp_name"], m.group(1))
            if key not in latest or r["rcpNo"] > latest[key]["rcpNo"]:
                latest[key] = {**r, "fy": m.group(1)}
    out = []
    for r in latest.values():
        corp = DART_CORP_JUNK.sub("", r["corp_name"])
        clean = lambda n: re.sub(r"\(.*?\)|\[.*?\]|\s|\*|주\d+\)?$", "", n)  # noqa: E731
        selfs = [clean(x["nm"]) for x in r["rows"] if x["relate"].replace(" ", "") in {w.replace(" ", "") for w in DART_SELF}]
        selfs = [n for n in selfs if DART_PERSON.fullmatch(n)]
        holders = {}
        for x in r["rows"]:
            nm = clean(x["nm"])
            if not DART_PERSON.fullmatch(nm):
                continue
            h = holders.setdefault(nm, {"name": nm, "relate": x["relate"], "rt": 0.0})
            try:
                h["rt"] += float(x["end_rt"].replace(",", "").replace("%", ""))
            except ValueError:
                pass
        out.append({"corp": corp, "fy": r["fy"], "rcpNo": r["rcpNo"], "self": selfs[0] if selfs else None,
                     "holders": list(holders.values())})
    return out


def main():
    if not SRC.exists():
        print(f"{SRC} 가 없습니다. 먼저 수집기를 실행하세요.")
        return
    existing = load_existing()
    existing_ids = {e["id"] for e in existing}
    existing_org_ids = set(re.findall(r'\{ id: "(o_[^"]+)", kind: "org"', (ROOT / "js" / "data.js").read_text(encoding="utf-8")))

    def match_existing(name, title):
        org = org_of(title)
        for e in existing:
            if e["name"] == name and org and (org in e["title"] or org_of(e["title"]) in title):
                return e["id"]
        return None

    def identity(p):
        """사람을 부고 사이에서 같은 사람으로 이어 줄 열쇠. 확인할 수 없으면 None."""
        ex = match_existing(p.name, p.title)
        if ex:
            return ex
        org = org_of(p.title)
        if p.public:
            return f"ob_{p.name}_{org or p.title.replace(' ', '')}"
        if not p.public and org and len(p.title.split()) >= 2:
            return f"priv|{p.name}|{org}"
        return None

    obits, stats = load_obits()
    weddings, wstats = load_weddings()
    stats.update(wstats)
    curated_by_name = {}
    for e in existing:
        curated_by_name.setdefault(e["name"], []).append(e["id"])

    # 비공개 인물은 서로 다른 장례 2건 이상에 나올 때만 연결 인물로 쓴다
    occurrences = {}
    for i, ob in enumerate(obits):
        for m in ob["mourners"].values():
            k = identity(m)
            if k and k.startswith("priv|"):
                occurrences.setdefault(k, set()).add(i)
    for j, rec in enumerate(weddings):
        for side in (rec["w"].a, rec["w"].b):
            for p in side.parents:
                k = identity(p)
                if k and k.startswith("priv|"):
                    occurrences.setdefault(k, set()).add(("w", j))
    bridges = {k for k, v in occurrences.items() if len(v) >= 2}

    nodes, edges = {}, []     # edges: (person_key, hub_id, role, obit_index)
    kin = {}                  # (person_key, hub_id, obit_index) -> 원문 관계어 (고인이 상주에게 누구인지: 부친, 장모 ...)
    people = {}               # key -> Person (공인)
    for i, ob in enumerate(obits):
        parts = []
        for m in ob["mourners"].values():
            k = identity(m)
            if k and (not k.startswith("priv|") or k in bridges):
                parts.append((k, m))
        dk = identity(ob["deceased"]) if ob["deceased"].public else None
        if not parts and not dk:
            continue
        hub = dk or f"dec_{i}"
        if dk:
            people.setdefault(dk, ob["deceased"])
        for k, m in parts:
            if k == hub:
                continue
            if not k.startswith("priv|"):
                people.setdefault(k, m)
                if m.title and len(m.title) > len(people[k].title):
                    people[k] = m
            edges.append((k, hub, m.role, i))
            if m.rel:
                kin[(k, hub, i)] = m.rel

    # 결혼: 부모 - 신랑/신부 - 부모
    wed_edges = []          # (a, b, label, wedding_index)
    for j, rec in enumerate(weddings):
        w = rec["w"]
        kids = []
        for tag, side in (("a", w.a), ("b", w.b)):
            pk = [(identity(p), p) for p in side.parents]
            pk = [(k, p) for k, p in pk if k and (not k.startswith("priv|") or k in bridges)]
            c = side.child
            ck = identity(c) if c.public else None
            ids = curated_by_name.get(c.name, [])
            if not ck and len(ids) == 1 and any(not k.startswith("priv|") for k, _ in pk):
                ck = ids[0]          # 기존 관계도에 이미 있는 인물 (예: 정의선)
            if not ck:
                ck = f"wed_{j}_{tag}"
            elif not ck.startswith("priv|") and ck not in existing_ids:
                people.setdefault(ck, c)
            for k, p in pk:
                if not k.startswith("priv|"):
                    people.setdefault(k, p)
                    if p.title and len(p.title) > len(people[k].title):
                        people[k] = p
                wed_edges.append((k, ck, side.rel or "자녀", j))
            kids.append(ck)
        wed_edges.append((kids[0], kids[1], "배우자", j))

    # DART: 최대주주(사람)와 친족 관계, 사람 주주와 회사 지분
    dart = load_dart()
    pre_people = set(people) | existing_ids
    dart_kin_edges = {}     # (holder_key, self_key, label) -> (fy, corp, rcpNo)
    dart_share = {}         # (holder_key, corp) -> (fy, rt, rcpNo)
    from obit_parse import Person as _P

    def dart_key(name, corp):
        k = identity(_P(name=name, title=f"{corp} 주주", public=True))
        if k and not k.startswith("priv|") and k not in existing_ids:
            people.setdefault(k, _P(name=name, title=f"{corp} 주주", public=True))
        return k
    for rep in dart:
        sk = dart_key(rep["self"], rep["corp"]) if rep["self"] else None
        for h in rep["holders"]:
            label = None if h["name"] == rep["self"] else dart_kin(h["relate"])
            if h["name"] != rep["self"] and not label:
                continue
            hk = dart_key(h["name"], rep["corp"])
            if label and sk and hk != sk:
                key = (hk, sk, label)
                if key not in dart_kin_edges or rep["fy"] > dart_kin_edges[key][0]:
                    dart_kin_edges[key] = (rep["fy"], rep["corp"], rep["rcpNo"])
            sh = (hk, rep["corp"])
            if sh not in dart_share or rep["fy"] > dart_share[sh][0]:
                dart_share[sh] = (rep["fy"], h["rt"], rep["rcpNo"])
    stats.update(dart_reports=len(dart), dart_kin=len(dart_kin_edges), dart_share=len(dart_share))
    corp_oid = lambda c: GROUP_ORG.get(c) or next((v for pre, v in GROUP_PREFIX if c.startswith(pre)), None) or f"org_{c}"  # noqa: E731

    # 소속 기관 노드: 같은 기관에 속한 공인 2명 이상이면 기관 노드로 묶는다 (비공개 인물은 소속도 남기지 않음)
    org_members = {}
    for k, p in people.items():
        if k in existing_ids:
            continue
        org = norm_org(org_of(p.title))
        if org:
            org_members.setdefault(org, set()).add(k)
    org_edges = []
    for org, ms in org_members.items():
        oid = GROUP_ORG.get(org) or next((v for pre, v in GROUP_PREFIX if org.startswith(pre)), None) or f"org_{org}"
        if len(ms) >= 2 or oid in existing_org_ids:
            for k in ms:
                org_edges.append((k, oid, org))

    # 연결망 계산
    adj = {}
    for a, b, _ in org_edges:
        adj.setdefault(a, set()).add(b)
        adj.setdefault(b, set()).add(a)
    for a, b, _, _ in edges + wed_edges:
        adj.setdefault(a, set()).add(b)
        adj.setdefault(b, set()).add(a)
    for a, b, _ in dart_kin_edges:
        adj.setdefault(a, set()).add(b)
        adj.setdefault(b, set()).add(a)
    kin_people = {a for a, _, _ in dart_kin_edges} | {b for _, b, _ in dart_kin_edges}
    # 지분은 친족 관계가 있거나 부고, 결혼으로 이미 관계도에 있는 사람만 (회사와 대주주 한 쌍짜리 섬을 만들지 않는다)
    dart_share = {k: v for k, v in dart_share.items() if k[0] in kin_people or k[0] in pre_people}
    for a, c in dart_share:
        adj.setdefault(a, set()).add(corp_oid(c))
        adj.setdefault(corp_oid(c), set()).add(a)
    dart_orgs = {corp_oid(c) for _, c in dart_share}
    is_public = lambda k: k in existing_ids or k.startswith("ob_") or k in existing_org_ids or k in dart_orgs  # noqa: E731

    def prune(adj):
        changed = True
        while changed:
            changed = False
            for k in list(adj):
                if len(adj[k]) <= 1 and not is_public(k):
                    for o in adj.pop(k):
                        if o in adj:
                            adj[o].discard(k)
                    changed = True
        return adj

    adj = prune(adj)
    comp, keep = {}, set()
    for k in adj:
        if k in comp:
            continue
        stack, members = [k], []
        comp[k] = k
        while stack:
            cur = stack.pop()
            members.append(cur)
            for o in adj[cur]:
                if o not in comp:
                    comp[o] = k
                    stack.append(o)
        if sum(1 for m in members if is_public(m)) >= 2:
            keep.update(members)

    anon_ids, links, seen = {}, [], set()

    def node_for(k, i=None):
        if k in existing_ids:
            return k
        if k.startswith("priv|"):
            if k not in anon_ids:
                anon_ids[k] = f"anon_{len(anon_ids) + 1}"
                nodes[anon_ids[k]] = {"id": anon_ids[k], "kind": "person", "name": "비공개",
                                      "cluster": "anon", "title": "비공개 연결 인물", "anon": True}
            return anon_ids[k]
        if k.startswith("wed_"):
            nodes.setdefault(k, {"id": k, "kind": "person", "name": "비공개", "cluster": "anon",
                                 "title": "비공개 신랑신부", "anon": True})
            return k
        if k.startswith("dec_"):
            ob = obits[i]
            d = ob["deceased"]
            nodes.setdefault(k, {"id": k, "kind": "person", "name": d.name or "고인", "cluster": "obit",
                                 "title": "고인" + (", " + d.title if d.title else ""),
                                 "years": f"{ob['date'].year} 별세"})
            return k
        p = people[k]
        nodes.setdefault(k, {"id": k, "kind": "person", "name": p.name, "cluster": "obit", "title": p.title})
        return k

    for k, oid, org in org_edges:
        if k not in keep or oid not in keep:
            continue
        if oid not in existing_org_ids:
            nodes.setdefault(oid, {"id": oid, "kind": "org", "name": org, "cluster": "obit", "title": "소속 기관"})
        sa = node_for(k)
        links.append({"source": sa, "target": oid, "type": "management", "label": "소속",
                      "note": people[k].title})

    for a, b, role, i in edges:
        if a not in keep or b not in keep:
            continue
        sa, sb = node_for(a, i), node_for(b, i)
        if (sa, sb, role) in seen:
            continue
        seen.add((sa, sb, role))
        src = obits[i]["sources"][0]
        # label 은 source 가 target 에게 누구인지, kin 은 target 이 source 에게 누구인지
        link = {"source": sa, "target": sb, "type": "family", "label": role}
        if kin.get((a, b, i)):
            link["kin"] = kin[(a, b, i)]
        if not a.startswith("priv|"):
            via = f" ({src['via']})" if src.get("via") and src["via"] != f"{src['press']} 사이트맵" else ""
            link.update(note=f"{src['press']}{via} 부고 {src['date']}", url=src["url"])
        else:
            link.update(note="비공개 인물 경유 연결")
        links.append(link)

    wed_used = set()
    for a, b, label, j in wed_edges:
        if a not in keep or b not in keep:
            continue
        sa, sb = node_for(a), node_for(b)
        if (sa, sb, label) in seen:
            continue
        seen.add((sa, sb, label))
        wed_used.add(j)
        src = weddings[j]["sources"][0]
        when = src["date"][:4] if src["date"] else ""
        # 부모 -> 자녀로 모은 간선을 자녀 -> 부모로 뒤집어, label 이 source 의 역할을 뜻하도록 부고와 맞춘다
        link = {"source": sb, "target": sa, "type": "family", "label": label}
        if a.startswith("priv|"):
            link.update(note="비공개 인물 경유 연결")
        else:
            via = f" ({src['via']})" if src.get("via") and src["via"] != f"{src['press']} 사이트맵" else ""
            link.update(note=f"{src['press']}{via} 결혼 {src['date'] or ''}".strip(), url=src["url"])
        if when:
            link["year"] = when
        links.append(link)

    dart_url = lambda rcp: f"https://dart.fss.or.kr/dsaf001/main.do?rcpNo={rcp}"  # noqa: E731
    for (a, b, label), (fy, corp, rcp) in dart_kin_edges.items():
        if a not in keep or b not in keep:
            continue
        sa, sb = node_for(a), node_for(b)
        if (sa, sb, label) in seen:
            continue
        seen.add((sa, sb, label))
        links.append({"source": sa, "target": sb, "type": "family", "label": label, "src": "dart",
                      "note": f"DART {corp} 사업보고서 {fy} 최대주주 특수관계인", "url": dart_url(rcp)})
    for (a, corp), (fy, rt, rcp) in dart_share.items():
        oid = corp_oid(corp)
        if a not in keep or oid not in keep:
            continue
        if oid not in existing_org_ids:
            nodes.setdefault(oid, {"id": oid, "kind": "org", "name": corp, "cluster": "obit", "title": "DART 공시 회사"})
        sa = node_for(a)
        links.append({"source": sa, "target": oid, "type": "share", "label": f"주주 {rt:.2f}%",
                      "note": f"DART {corp} 사업보고서 {fy} 기말 지분율 {rt:.2f}%", "url": dart_url(rcp)})

    stats.update(weddings=len(weddings), weddings_used=len(wed_used))
    stats.update(obits=len(obits), used=len({e[3] for e in edges if e[0] in keep and e[1] in keep}),
                 bridges=len(anon_ids), nodes=len(nodes), links=len(links),
                 public=sum(1 for n in nodes.values() if n["cluster"] == "obit" and not n["title"].startswith("고인")))
    sizes = {}
    for k in keep:
        sizes[comp[k]] = sizes.get(comp[k], 0) + 1
    stats["largest"] = max(sizes.values()) if sizes else 0
    stats["components"] = len(sizes)

    log_path = ROOT / "data" / "collection_log.json"
    meta = json.loads(log_path.read_text(encoding="utf-8")) if log_path.exists() else {"sources": {}}
    meta["graph"] = stats
    nl = ROOT / "data" / "newslibrary_log.json"
    if nl.exists():
        meta["newslibrary"] = json.loads(nl.read_text(encoding="utf-8"))
    # 중앙일보 사이트맵(1995~2013년)과 네이버 뉴스 검색: 파트별 파일을 합쳐 언론사별 기간과 건수를 낸다
    def per_press(pattern):
        per = {}
        for f in (ROOT / "data").glob(pattern):
            for x in f.read_text(encoding="utf-8").splitlines():
                if x.strip():
                    r = json.loads(x)
                    per.setdefault(r.get("press") or "기타", []).append(r["date"])
        return {p: {"collected_from": min(d), "collected_to": max(d), "articles": len(d)}
                for p, d in sorted(per.items(), key=lambda kv: -len(kv[1]))}
    arch = {}
    for kind in ("obituaries", "weddings"):
        jo = per_press(f"{kind}_joongang_archive*.jsonl")
        if jo:
            arch[kind] = jo
        nv = per_press(f"{kind}_naver*.jsonl")
        if nv:
            meta.setdefault("naver", {})[kind] = nv
    if arch:
        meta["archive"] = arch
    # 게시 파일 크기(16MB 한도)를 줄이려고, 기존 관계도에 없는 노드 id 를 짧은 번호로 바꾼다
    short = {}
    for nid in nodes:
        if nid not in existing_ids:
            short[nid] = "n" + format(len(short), "x")
    for n in nodes.values():
        n["id"] = short.get(n["id"], n["id"])
    for l in links:
        l["source"] = short.get(l["source"], l["source"])
        l["target"] = short.get(l["target"], l["target"])
    payload = {"nodes": list(nodes.values()), "links": links, "meta": meta}
    OUT.write_text(
        "// scripts/build_obit_graph.py 가 생성한 파일. 직접 고치지 마세요.\n"
        "window.RELATION_DATA_OBIT = " + json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + ";\n",
        encoding="utf-8",
    )
    print(json.dumps(stats, ensure_ascii=False))
    # 섬 배치와 이름 붙이기 (Node.js 필요)
    import subprocess
    subprocess.run(["node", str(ROOT / "scripts" / "layout_islands.js")], check=True)


if __name__ == "__main__":
    main()
