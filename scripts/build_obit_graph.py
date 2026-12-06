"""수집된 부고(data/obituaries.jsonl)를 그래프 데이터(js/data.obit.js)로 변환한다.

규칙
- 한 부고에서 공인(직함 필터 통과)이 2명 이상일 때만 반영한다. 고인 본인이 공인이면 고인도 센다.
- 공인이 아닌 상주는 저장하지 않는다.
- 고인은 관계를 잇는 중심 노드로 넣는다. 고인 노드에는 이름, 직함, 별세일만 둔다.
- 같은 이름이고 직함의 소속이 겹치면 같은 사람으로 본다. 기존 관계도(js/data.js)의 인물과도 이렇게 맞춘다.

사용: python3 scripts/build_obit_graph.py
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from obit_parse import parse_article  # noqa: E402

SRC = ROOT / "data" / "obituaries.jsonl"
OUT = ROOT / "js" / "data.obit.js"

POSITION_END = re.compile(r"(대표이사|대표|부회장|회장|부사장|사장|전무|상무|이사장|이사|부행장|행장|총장|학장|원장|"
                          r"장관|차관|청장|처장|국회의원|의원|국장|주필|대사|시장|도지사|군수|구청장|교육감|검사장|법원장|"
                          r"CEO|CFO|CTO)$")
PREFIX = {"전", "前", "현", "現", "겸", "및", "명예"}


def org_of(title: str) -> str:
    """'전 가나전자 대표이사' -> '가나전자'"""
    for tok in title.replace("(", " ").replace(")", " ").split():
        if tok in PREFIX or POSITION_END.search(tok):
            continue
        return tok
    return ""


def load_existing():
    text = (ROOT / "js" / "data.js").read_text(encoding="utf-8")
    nodes = re.findall(r'\{ id: "([^"]+)", kind: "person", name: "([^"]+)",[^}]*title: "([^"]*)"', text)
    return [{"id": i, "name": n, "title": t} for i, n, t in nodes]


def main():
    existing = load_existing()
    nodes, links, seen_links = {}, [], set()
    stats = {"articles": 0, "entries": 0, "used": 0}

    def match_existing(name, title):
        org = org_of(title)
        for e in existing:
            if e["name"] == name and org and (org in e["title"] or org_of(e["title"]) in title):
                return e["id"]
        return None

    def person_id(name, title, deceased=False, date="", family=""):
        ex = match_existing(name, title)
        if ex:
            return ex
        # 고인은 같은 부고가 여러 언론사에 실려도 하나로 합쳐지도록 유족 이름 묶음으로 구분한다
        key = f"ob_{name}_{family}" if deceased else f"ob_{name}_{org_of(title)}"
        if key not in nodes:
            nodes[key] = {
                "id": key, "kind": "person", "name": name, "cluster": "obit",
                "title": ("고인" + (", " + title if title else "")) if deceased else title,
            }
            if deceased and date:
                nodes[key]["years"] = f"{date[:4]} 별세"
        return key

    if not SRC.exists():
        print(f"{SRC} 가 없습니다. 먼저 수집기를 실행하세요.")
        return

    for line in SRC.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        art = json.loads(line)
        stats["articles"] += 1
        for ob in parse_article(art["body"]):
            stats["entries"] += 1
            public = [m for m in ob.mourners if m.public]
            count = len(public) + (1 if ob.deceased.public else 0)
            if count < 2:
                continue
            stats["used"] += 1
            d = ob.deceased
            family = "".join(sorted(m.name for m in public))
            did = person_id(d.name, d.title, deceased=True, date=art.get("date", ""), family=family)
            for m in public:
                mid = person_id(m.name, m.title)
                k = (mid, did, m.role)
                if k in seen_links:
                    continue
                seen_links.add(k)
                links.append({
                    "source": mid, "target": did, "type": "family", "label": m.role,
                    "note": f"{art.get('press', '')} 부고 {art.get('date', '')}".strip(),
                    "url": art.get("url", ""),
                })

    log_path = ROOT / "data" / "collection_log.json"
    meta = json.loads(log_path.read_text(encoding="utf-8")) if log_path.exists() else {"sources": {}}
    meta["graph"] = {"articles": stats["articles"], "entries": stats["entries"], "used": stats["used"],
                     "nodes": len(nodes), "links": len(links)}
    payload = {"nodes": list(nodes.values()), "links": links, "meta": meta}
    OUT.write_text(
        "// scripts/build_obit_graph.py 가 생성한 파일. 직접 고치지 마세요.\n"
        "window.RELATION_DATA_OBIT = " + json.dumps(payload, ensure_ascii=False, indent=1) + ";\n",
        encoding="utf-8",
    )
    print(f"기사 {stats['articles']}건, 부고 {stats['entries']}건 중 {stats['used']}건 반영 "
          f"(노드 {len(nodes)}, 관계 {len(links)}) -> {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
