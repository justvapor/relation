"""네이버 뉴스 라이브러리(1920~1999년 지면)에서 부음과 결혼 소식을 모은다.

  python3 scripts/collect_newslibrary.py --from-year 1960 --to-year 1999

- 검색 API(/api/search/article/json)는 기사 전문 대신 검색어 주변 약 250자를 돌려준다.
  그래서 검색어를 바꿔 가며 같은 기사의 여러 구간을 모으고, 앞뒤가 잘리지 않은 ▲ 문장만 남긴다.
- 부음은 data/obituaries_newslibrary.jsonl, 결혼 기사는 data/weddings_newslibrary.jsonl 에 쌓는다.
- 신문별 실제 수집 범위는 data/newslibrary_log.json 에 기록한다.
- 응답은 scratch 캐시에 저장해 두고, 다시 돌리면 이어서 받는다.
"""
import argparse
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

from collect_obits import KST, ROOT, UA
from wedding_parse import hangulize, parse_wedding_text

API = "https://newslibrary.naver.com/api/search/article/json"
OFFICES = {"00023": "조선일보", "00009": "매일경제", "00020": "동아일보", "00032": "경향신문", "00028": "한겨레"}
OBIT_KWS = ["부음", "부친상", "모친상", "별세", "장인상", "빙부상", "시부상", "남편상", "빙모상", "장모상", "시모상", "부인상"]
WED_KWS = ["화촉", "혼사", "사돈", "백년가약", "결혼", "결혼식", "장남", "장녀", "약혼"]
DETAIL = "11111000010000011100011011000100111100100101"
OUT_OBIT = ROOT / "data" / "obituaries_newslibrary.jsonl"
OUT_WED = ROOT / "data" / "weddings_newslibrary.jsonl"
LOG = ROOT / "data" / "newslibrary_log.json"
DELAY = 0.4


def query(cache: Path, kw, year, office, page):
    f = cache / f"{office}_{year}_{kw}_{page}.json"
    if f.exists():
        try:
            return json.loads(f.read_text(encoding="utf-8"))
        except ValueError:
            pass                      # 쓰다 만 캐시는 다시 받는다
    params = {"keyword": kw, "page": page, "startDate": f"{year}-01-01", "endDate": f"{year}-12-31", "order": "",
              "detailCode": DETAIL, "pageSize": 200, "officeId": office, "includeSectionId": ""}
    url = API + "?" + urllib.parse.urlencode(params)
    for i in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA,
                                                       "Referer": "https://newslibrary.naver.com/search/searchByKeyword.naver"})
            with urllib.request.urlopen(req, timeout=40) as r:
                data = json.loads(r.read().decode("utf-8"))
            time.sleep(DELAY)
            res = data.get("result") or {}
            arts = (res.get("articles") or {}).get("article") or []
            slim = {"count": int(res.get("articleCount") or 0),
                    "articles": [{k: a.get(k) for k in ("articleId", "publishDate", "translatedTitle", "translatedContent",
                                                         "editNo", "pageNo", "printNo", "publishType", "officeId")}
                                 for a in arts]}
            tmp = f.with_suffix(".tmp")
            tmp.write_text(json.dumps(slim, ensure_ascii=False), encoding="utf-8")
            tmp.replace(f)
            return slim
        except Exception as e:  # noqa: BLE001
            err = e
            time.sleep(5 * (i + 1))
    print(f"  실패: {office} {year} {kw} p{page} ({err})", file=sys.stderr)
    return {"count": 0, "articles": []}


def viewer_url(a):
    return ("https://newslibrary.naver.com/viewer/index.naver?" + urllib.parse.urlencode({
        "articleId": a["articleId"], "editNo": a["editNo"], "printCount": 1, "publishDate": a["publishDate"],
        "officeId": a["officeId"], "pageNo": a["pageNo"], "printNo": a["printNo"], "publishType": a["publishType"]}))


def complete_segments(title, content):
    """검색어 주변 구간에서 앞뒤가 잘리지 않은 ▲ 문장만 꺼낸다 (◆ 등 다른 머리표는 ▲로 맞춘다)."""
    t = hangulize(title or "").strip()
    c = hangulize(content or "").strip()
    c = re.sub(r"\s+", " ", c).replace("＝", "=")
    c = re.sub(r"[◆■●]", "▲", c)
    truncated = c.endswith("...") or c.endswith("…")
    c = c.rstrip(".… ")
    at_start = bool(t) and c.startswith(t[:4])
    pieces = re.split(r"(?=▲)", c)
    if not at_start:
        pieces = pieces[1:]
    if truncated and pieces:
        pieces = pieces[:-1]
    return [p.strip() for p in pieces if p.startswith("▲") and len(p) > 6]


def collect(kws, years, offices, cache, on_article):
    for office in offices:
        for year in years:
            for kw in kws:
                page = 1
                while True:
                    res = query(cache, kw, year, office, page)
                    for a in res["articles"]:
                        on_article(office, kw, a)
                    if page * 200 >= res["count"] or not res["articles"]:
                        break
                    page += 1
            print(f"  {OFFICES[office]} {year} 완료", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--from-year", type=int, default=1960)
    ap.add_argument("--to-year", type=int, default=1999)
    ap.add_argument("--offices", default=",".join(OFFICES))
    ap.add_argument("--kinds", default="obit,wedding")
    ap.add_argument("--cache", default=str(ROOT / ".cache" / "newslibrary"))
    ap.add_argument("--out-dir", default="", help="병렬로 나눠 받을 때 결과를 따로 둘 곳 (캐시만 채우는 용도)")
    args = ap.parse_args()
    global OUT_OBIT, OUT_WED, LOG
    if args.out_dir:
        d = Path(args.out_dir)
        d.mkdir(parents=True, exist_ok=True)
        OUT_OBIT, OUT_WED, LOG = d / OUT_OBIT.name, d / OUT_WED.name, d / LOG.name
    cache = Path(args.cache)
    cache.mkdir(parents=True, exist_ok=True)
    years = range(args.from_year, args.to_year + 1)
    offices = args.offices.split(",")
    kinds = args.kinds.split(",")

    obits, weds = {}, {}

    def on_obit(office, kw, a):
        title = hangulize(a.get("translatedTitle") or "")
        if not re.search(r"부음|부고|訃", title):
            return
        rec = obits.setdefault(a["articleId"], {"press": OFFICES[office], "via": "네이버 뉴스 라이브러리",
                                                "date": a["publishDate"], "url": viewer_url(a),
                                                "title": title, "segs": []})
        for s in complete_segments(a.get("translatedTitle"), a.get("translatedContent")):
            if s not in rec["segs"] and not any(s in o for o in rec["segs"]):
                rec["segs"] = [o for o in rec["segs"] if o not in s] + [s]

    def on_wed(office, kw, a):
        text = hangulize(a.get("translatedContent") or "")
        if not parse_wedding_text(text):
            return
        rec = weds.setdefault(a["articleId"], {"press": OFFICES[office], "via": "네이버 뉴스 라이브러리",
                                               "date": a["publishDate"], "url": viewer_url(a),
                                               "title": hangulize(a.get("translatedTitle") or ""), "parts": []})
        if text not in rec["parts"]:
            rec["parts"].append(text)

    if "obit" in kinds:
        print("[부음] 수집 시작", flush=True)
        collect(OBIT_KWS, years, offices, cache, on_obit)
        rows = [{"press": r["press"], "via": r["via"], "date": r["date"], "url": r["url"], "title": r["title"],
                 "body": "\n".join(r["segs"])} for r in obits.values() if r["segs"]]
        rows.sort(key=lambda r: (r["date"], r["url"]))
        OUT_OBIT.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
        print(f"[부음] 기사 {len(rows)}건", flush=True)
    if "wedding" in kinds:
        print("[결혼] 수집 시작", flush=True)
        collect(WED_KWS, years, offices, cache, on_wed)
        rows = [{"press": r["press"], "via": r["via"], "date": r["date"], "url": r["url"], "title": r["title"],
                 "body": "\n".join(r["parts"])} for r in weds.values()]
        rows.sort(key=lambda r: (r["date"], r["url"]))
        OUT_WED.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
        print(f"[결혼] 기사 {len(rows)}건", flush=True)

    log = {}
    for kind, path in (("obituaries", OUT_OBIT), ("weddings", OUT_WED)):
        if not path.exists():
            continue
        per = {}
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                per.setdefault(r["press"], []).append(r["date"])
        log[kind] = {p: {"collected_from": min(d), "collected_to": max(d), "articles": len(d)} for p, d in per.items()}
    log["requested"] = {"from_year": args.from_year, "to_year": args.to_year, "offices": [OFFICES[o] for o in offices]}
    log["last_run"] = datetime.now(KST).strftime("%Y-%m-%d %H:%M")
    LOG.write_text(json.dumps(log, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
