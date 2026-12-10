"""네이버 뉴스 검색으로 여러 언론사의 부고와 결혼 기사를 모은다.

- 검색: s.search.naver.com 뉴스 탭 더보기 API. 검색어 하나에 1,000건까지만 넘겨주므로
  기간을 주(부고)나 달(결혼) 단위로 자르고, 그래도 1,000건이 차면 기간을 반으로 나눈다.
- 부고: 검색어 '부고', '부음'. 제목에 부고, 부음이 든 기사만 본다.
- 결혼: 검색어 '화촉 장남', '화촉 장녀', '결혼 장남', '결혼 장녀'. 본문에서 양가 혼주가 읽히는 기사만 남긴다.
- 본문은 네이버 뉴스(n.news.naver.com)에 실린 기사에서 읽는다. 한자 이름은 한글로 읽는다.
- 결과: data/obituaries_naver[_파트].jsonl, data/weddings_naver[_파트].jsonl
"""
import argparse
import html
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from hanja_ko import to_hangul  # noqa: E402
from wedding_parse import parse_wedding_text  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / ".cache" / "naver"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"
API = "https://s.search.naver.com/p/newssearch/4/api/tab/more?"
DELAY = 1.0
KINDS = {
    "obit": {"queries": ["부고", "부음"], "step": 7, "title": re.compile(r"부고|부음|訃")},
    "wed": {"queries": ["화촉 장남", "화촉 장녀", "결혼 장남", "결혼 장녀"], "step": 31,
            "title": re.compile(r"화촉|결혼|혼사|혼례|장남|장녀|차남|차녀")},
    # 결혼란이 드문 해에 쓰는 넓은 검색어: 재벌, 고위 인사 집안의 결혼식 기사를 잡는다
    "wedx": {"queries": ["결혼식 장남", "결혼식 차남", "결혼식 장녀", "결혼식 차녀",
                         "결혼 차남", "결혼 차녀", "화촉 차남", "화촉 차녀"], "step": 31,
             "title": re.compile(r"화촉|결혼|혼사|혼례|장남|장녀|차남|차녀")},
}


def get(url, tries=6):
    # 네이버는 가끔 응답 없이 연결을 붙잡고 있어, 짧게 끊고 바로 다시 요청한다
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": "https://search.naver.com/"})
            with urllib.request.urlopen(req, timeout=8) as r:
                return r.read().decode("utf-8", "ignore")
        except Exception as e:  # noqa: BLE001
            if "404" in str(e):
                return None
            # 403은 요청이 많다는 뜻이므로 충분히 쉬었다가 다시 요청한다
            time.sleep(60 * (i + 1) if "403" in str(e) else 1 + i)
    # 끝내 못 받으면 예외로 올려, 그 구간을 완료로 표시하지 않게 한다
    raise RuntimeError(f"요청 실패: {url[:120]}")


def search_page(q, ds: date, de: date, start):
    nso = f"so:dd,p:from{ds:%Y%m%d}to{de:%Y%m%d},a:all"
    url = API + urllib.parse.urlencode({"de": f"{de:%Y.%m.%d}", "ds": f"{ds:%Y.%m.%d}", "field": 0, "nso": nso, "pd": 3,
                                         "query": q, "sort": 1, "ssc": "tab.news.all", "start": start})
    raw = get(url)
    time.sleep(DELAY)
    if not raw:
        return []
    try:
        h = "".join(c.get("html", "") for c in json.loads(raw).get("collection") or [])
    except ValueError:
        return []
    # 한 기사 묶음 안에서 제목(.tit)과 네이버뉴스 링크(.nav)를 짝짓는다
    out = []
    tits = [(m.start(), html.unescape(re.sub(r"<[^>]+>", "", m.group(1))).replace("새 창 열림", "").strip())
            for m in re.finditer(r'data-heatmap-target="\.tit"[^>]*>(.*?)</a>', h, re.S)]
    navs = [(m.start(), m.group(1)) for m in
            re.finditer(r'href="(https://n\.news\.naver\.com/mnews/article/\d+/\d+)[^"]*"[^>]*data-heatmap-target="\.nav"', h)]
    for i, (pos, title) in enumerate(tits):
        nxt = tits[i + 1][0] if i + 1 < len(tits) else len(h)
        prv = tits[i - 1][0] if i else 0
        link = next((u for p, u in navs if pos < p < nxt), None) or next((u for p, u in navs if prv < p < pos), None)
        out.append((title, link))
    return out


def search_window(q, ds, de, title_re, depth=0):
    """한 기간의 검색 결과를 모두 넘긴다. 1,000건 한도에 닿으면 기간을 반으로 나눈다."""
    found, start = [], 1
    while start <= 991:
        rows = search_page(q, ds, de, start)
        if not rows:
            break
        found.extend(rows)
        start += 10
    if start > 991 and (de - ds).days >= 1 and depth < 6:
        mid = ds + timedelta(days=(de - ds).days // 2)
        return search_window(q, ds, mid, title_re, depth + 1) + search_window(q, mid + timedelta(days=1), de, title_re, depth + 1)
    return [(t, u) for t, u in found if u and title_re.search(t)]


def article(url):
    oid_aid = "_".join(url.rstrip("/").split("/")[-2:])
    f = CACHE / "art" / f"{oid_aid}.json"
    if f.exists():
        try:
            return json.loads(f.read_text(encoding="utf-8"))
        except ValueError:
            pass
    try:
        h = get(url)
    except RuntimeError:
        return None
    time.sleep(DELAY)
    if not h:
        return None
    m = re.search(r'<article id="dic_area"[^>]*>(.*?)</article>', h, re.S)
    press = re.search(r'<meta name="twitter:creator" content="([^"]*)"', h)
    dt = re.search(r'data-date-time="(\d{4}-\d{2}-\d{2})', h)
    title = re.search(r'<meta property="og:title" content="([^"]*)"', h)
    if not (m and dt):
        return None
    body = re.sub(r"<br\s*/?>|</p>|</div>", "\n", m.group(1))
    body = html.unescape(re.sub(r"<[^>]+>", " ", body))
    body = to_hangul(body)
    body = "\n".join(" ".join(x.split()) for x in body.split("\n") if x.strip())
    rec = {"press": press.group(1).strip() if press else "", "date": dt.group(1), "url": url,
           "title": to_hangul(html.unescape(title.group(1))) if title else "", "body": body}
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(rec, ensure_ascii=False), encoding="utf-8")
    tmp.replace(f)
    return rec


SINGLE = re.compile(r"^\s*[\[<(【]?\s*(?:부고|부음|訃)\s*[\]>)】]?\s*(.+?(?:별세|[가-힣]{1,3}상))\s*$")


def title_only(kind, url, title, ds):
    """한 사람만 다룬 부고 제목("[부음] 주낙영(경북도 경제통상실장)씨 부친상")은 제목이 곧 본문이다.
    여러 건을 묶은 기사(外, 등)나 결혼 기사는 본문을 연다."""
    if kind != "obit" or re.search(r"外|외$|외\s|등$|\d+일|\d+월", title):
        return None
    m = SINGLE.match(title)
    if not m:
        return None
    oid = url.rstrip("/").split("/")[-2]
    return {"press": OID_PRESS.get(oid, ""), "date": None, "url": url, "title": to_hangul(title),
            "body": "▲" + to_hangul(m.group(1)) + "=", "_ds": ds.isoformat()}


# 네이버 뉴스 언론사 번호 (주요 일간지, 경제지, 통신사)
OID_PRESS = {"001": "연합뉴스", "002": "프레시안", "003": "뉴시스", "005": "국민일보", "008": "머니투데이", "009": "매일경제",
             "011": "서울경제", "014": "파이낸셜뉴스", "015": "한국경제", "016": "헤럴드경제", "018": "이데일리",
             "020": "동아일보", "021": "문화일보", "022": "세계일보", "023": "조선일보", "025": "중앙일보", "028": "한겨레",
             "032": "경향신문", "038": "한국일보", "081": "서울신문", "079": "노컷뉴스", "277": "아시아경제",
             "030": "전자신문", "031": "아이뉴스24", "029": "디지털타임스", "421": "뉴스1", "469": "한국일보",
             "052": "YTN", "055": "SBS", "056": "KBS", "214": "MBC", "437": "JTBC", "449": "채널A", "448": "TV조선",
             "092": "지디넷코리아", "123": "조세일보", "119": "데일리안", "047": "오마이뉴스", "006": "미디어오늘",
             "584": "동아사이언스", "366": "조선비즈", "215": "한국경제TV", "374": "SBS Biz", "417": "머니S", "629": "더팩트",
             "648": "비즈워치", "057": "MBN", "243": "이코노미스트", "053": "주간조선", "037": "주간동아"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", default="1990-01-01")
    ap.add_argument("--until", default=date.today().isoformat())
    ap.add_argument("--kinds", default="obit,wed")
    ap.add_argument("--part", default="")
    args = ap.parse_args()
    (CACHE / "art").mkdir(parents=True, exist_ok=True)
    (CACHE / "win").mkdir(parents=True, exist_ok=True)
    sfx = f"_{args.part}" if args.part else ""
    outs = {"obit": ROOT / "data" / f"obituaries_naver{sfx}.jsonl", "wed": ROOT / "data" / f"weddings_naver{sfx}.jsonl"}
    seen = set()
    for p in outs.values():
        if p.exists():
            seen |= {json.loads(x)["url"] for x in p.read_text(encoding="utf-8").splitlines() if x.strip()}
    files = {k: p.open("a", encoding="utf-8") for k, p in outs.items()}
    since, until = date.fromisoformat(args.since), date.fromisoformat(args.until)
    for kind in args.kinds.split(","):
        conf = KINDS[kind]
        n = 0
        ds = since
        while ds <= until:
            de = min(until, ds + timedelta(days=conf["step"] - 1))
            done = CACHE / "win" / f"{kind}_{ds:%Y%m%d}_{de:%Y%m%d}.done"
            if not done.exists():
              try:
                hits = {}
                for q in conf["queries"]:
                    for t, u in search_window(q, ds, de, conf["title"]):
                        hits.setdefault(u, t)
                for u, t in hits.items():
                    if u in seen:
                        continue
                    seen.add(u)
                    rec = title_only(kind, u, t, ds) or article(u)
                    if not rec or not rec["body"]:
                        continue
                    if kind == "obit":
                        if not re.search(r"별세|상\s*[=＝]", rec["body"]):
                            continue
                    else:
                        if not parse_wedding_text(rec["body"]):
                            continue
                        rec["body"] = rec["body"][:3000]
                    if rec.get("date") is None:     # 제목만 쓴 기사: 검색 구간의 첫날로 둔다
                        rec["date"] = rec.pop("_ds")
                    rec.pop("_ds", None)
                    rec["via"] = "네이버 뉴스"
                    files["obit" if kind == "obit" else "wed"].write(json.dumps(rec, ensure_ascii=False) + "\n")
                    n += 1
                files["obit" if kind == "obit" else "wed"].flush()
                done.write_text("")
              except RuntimeError as e:
                print(f"  [{kind}] {ds} 구간 건너뜀(다음 실행에서 재시도): {e}", flush=True)
            if ds.month != (ds - timedelta(days=conf["step"])).month and ds.month in (1, 4, 7, 10):
                print(f"  [{kind}] {ds:%Y-%m} 누적 {n}건", flush=True)
            ds = de + timedelta(days=1)
        print(f"[{kind}] {args.since} ~ {args.until} 완료, {n}건", flush=True)
    for fh in files.values():
        fh.close()


if __name__ == "__main__":
    main()
