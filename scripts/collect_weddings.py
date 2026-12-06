"""언론사 결혼란(화촉) 수집기.

  python3 scripts/collect_weddings.py --since 2000-01-01 --sources kbmaeil,kgnews,kookje,imaeil,medicaltimes,lawtimes,taxtimes

- 결과는 data/weddings.jsonl 에 쌓인다(URL 기준 중복 제거). 결혼 소식 문장만 저장한다.
- 매체별 실제 수집 범위는 data/collection_log.json 의 "weddings" 항목에 기록한다.
"""
import argparse
import html as htmlmod
import json
import re
import sys
import time
import urllib.request
from datetime import date, datetime

from collect_obits import KST, ROOT, UA

OUT = ROOT / "data" / "weddings.jsonl"
LOG = ROOT / "data" / "collection_log.json"
DELAY = 0.7


def fetch(url, tries=3):
    err = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "ko-KR,ko"})
            with urllib.request.urlopen(req, timeout=30) as r:
                raw = r.read()
            time.sleep(DELAY)
            for enc in ("utf-8", "euc-kr", "cp949"):
                try:
                    return raw.decode(enc)
                except UnicodeDecodeError:
                    continue
            return raw.decode("utf-8", "replace")
        except Exception as e:  # noqa: BLE001
            err = e
            time.sleep(3 * (i + 1))
    print(f"  실패: {url} ({err})", file=sys.stderr)
    return None


def text_of(fragment):
    fragment = re.sub(r"<script.*?</script>|<style.*?</style>", "", fragment or "", flags=re.S | re.I)
    fragment = re.sub(r"<br\s*/?>|</p>|</div>|</li>|</h\d>", "\n", fragment)
    t = htmlmod.unescape(re.sub(r"<[^>]+>", "", fragment)).replace("\xa0", " ")
    return "\n".join(" ".join(line.split()) for line in t.split("\n") if line.strip())


def wedding_lines(text):
    """결혼 소식 문장만 남긴다: 자녀 관계어와 군/양이 함께 있는 줄."""
    keep = []
    for line in text.split("\n"):
        if re.search(r"(장남|차남|삼남|아들|장녀|차녀|삼녀|딸|막내)", line) and re.search(r"[군양씨]", line):
            if len(line) < 600 and line not in keep:
                keep.append(line)
    return "\n".join(keep)


def in_range(d, since, until):
    return d and since <= d <= until


def parse_date(s):
    m = re.search(r"(20\d\d|19\d\d)[-./](\d{1,2})[-./](\d{1,2})", s or "")
    return date(int(m.group(1)), int(m.group(2)), int(m.group(3))) if m else None


# ---------------------------------------------------------------- 경북매일 (목록에 본문이 다 나온다)
def collect_kbmaeil(since, until):
    for page in range(1, 400):
        h = fetch(f"https://kbmaeil.com/list/110?page={page}")
        items = re.findall(r'<h3><a href="(/article/\d+)">(.*?)</a></h3>\s*<p class="description"><a[^>]*>(.*?)</a></p>\s*'
                           r'<p class="gisa_date">([\d-]+)</p>', h or "", re.S)
        if not items:
            break
        for path, title, desc, d in items:
            dt = parse_date(d)
            if in_range(dt, since, until):
                body = wedding_lines(text_of(desc))
                if body:
                    yield {"press": "경북매일", "date": dt.isoformat(), "url": "https://kbmaeil.com" + path,
                           "title": text_of(title), "body": body}
        if min(parse_date(d) for *_, d in items) < since:
            break


# ---------------------------------------------------------------- 경기신문, 디지털세정신문 (같은 기사관리 시스템)
def _section_list(base, press, since, until):
    for page in range(1, 1000):
        h = fetch(f"{base}/news/section_list_all.html?sec_no={press[1]}&page={page}")
        items = re.findall(r'<a href="(/news/article\.html\?no=\d+)">\s*<h2[^>]*>(.*?)</h2>\s*<p[^>]*>(.*?)</p>.*?'
                           r'<li class="date">([^<]+)</li>', h or "", re.S)
        if not items:
            break
        for path, title, desc, d in items:
            dt = parse_date(d)
            if not in_range(dt, since, until):
                continue
            body = wedding_lines(text_of(desc))
            if body and ("…" in desc or "..." in desc[-6:]):
                art = fetch(base + path)
                m = re.search(r'<div[^>]+id="news_body_area"[^>]*>(.*?)</div>', art or "", re.S)
                body = wedding_lines(text_of(m.group(1))) if m else body
            if body:
                yield {"press": press[0], "date": dt.isoformat(), "url": base + path, "title": text_of(title), "body": body}
        if min(parse_date(d) or date.max for *_, d in items) < since:
            break


def collect_kgnews(since, until):
    yield from _section_list("https://www.kgnews.co.kr", ("경기신문", 259), since, until)


def collect_taxtimes(since, until):
    yield from _section_list("https://taxtimes.co.kr", ("디지털세정신문", 431), since, until)


# ---------------------------------------------------------------- 국제신문 화촉 게시판
# 게시판에 게시일이 없다. 날짜는 비워 두고(date=""), 수집 범위는 글 번호로 기록한다.
# 부모 직함이 괄호로 붙은 글(공인일 가능성이 있는 글)만 본문을 연다.
def collect_kookje(since, until):
    for page in range(1, 2000):
        h = fetch(f"https://www.kookje.co.kr/bbs/event_list_2.asp?code=2150&page={page}")
        ids = re.findall(r"event_view_2\.asp\?code=2150&id=(\d+)'\)\">(.*?)</a>", h or "", re.S)
        if not ids:
            break
        for vid, title in ids:
            title = text_of(title)
            if "(" not in title:
                continue
            url = f"https://www.kookje.co.kr/bbs/event_view_2.asp?code=2150&id={vid}"
            art = fetch(url)
            if not art:
                continue
            t = text_of(art)
            body = wedding_lines("\n".join(l for l in t.split("\n") if "=" in l and l.startswith(("▶", "▲", "△"))))
            if body:
                yield {"press": "국제신문", "date": "", "post_id": int(vid), "url": url, "title": title, "body": body}


# ---------------------------------------------------------------- 매일신문 인사·화촉·모임·부음
def collect_imaeil(since, until):
    for page in range(1, 1000):
        h = fetch(f"https://www.imaeil.com/the_report?page={page}")
        items = re.findall(r'<a href="(https://www\.imaeil\.com/page/view/(\d{8})\d+)"[^>]*>([^<]*)</a>', h or "")
        if not items:
            break
        dates = []
        for url, d, title in dict.fromkeys(items):
            dt = date(int(d[:4]), int(d[4:6]), int(d[6:8]))
            dates.append(dt)
            if "화촉" not in title or not in_range(dt, since, until):
                continue
            art = fetch(url)
            m = re.search(r'<div[^>]+(?:id="articlebody"|class="[^"]*article_content[^"]*")[^>]*>(.*?)</div>', art or "", re.S | re.I)
            body = wedding_lines(text_of(m.group(1) if m else art or ""))
            if body:
                yield {"press": "매일신문", "date": dt.isoformat(), "url": url, "title": text_of(title), "body": body}
        if dates and min(dates) < since:
            break


# ---------------------------------------------------------------- 메디칼타임즈 화촉
def collect_medicaltimes(since, until):
    base = "https://medicaltimes.com/Main/News/"
    for page in range(1, 500):
        h = fetch(f"{base}InformList.php?informrType=4&page={page}")
        ids = list(dict.fromkeys(re.findall(r'InformView\.html\?ID=(\d+)[^>]*>([^<]+)<', h or "")))
        if not ids:
            break
        dates = []
        for vid, title in ids:
            url = f"{base}InformView.html?ID={vid}"
            art = fetch(url)
            if not art:
                continue
            m = re.search(r"\[Contents\] =>(.*?)\[_Action\]", art, re.S)
            d = re.search(r"입력:\s*([\d-]+)", art)
            dt = parse_date(d.group(1)) if d else None
            if dt:
                dates.append(dt)
            body = " ".join(text_of(m.group(1)).split()) if m else ""
            if in_range(dt, since, until) and body:
                yield {"press": "메디칼타임즈", "date": dt.isoformat(), "url": url, "title": text_of(title), "body": body}
        if dates and min(dates) < since:
            break


# ---------------------------------------------------------------- 법률신문 결혼
def collect_lawtimes(since, until):
    base = "https://www.lawtimes.co.kr/news/"
    seen = set()
    for page in range(1, 500):
        h = fetch(f"{base}articleList.html?sc_serial_code=SRN31&view_type=sm&page={page}")
        ids = [i for i in dict.fromkeys(re.findall(r"articleView\.html\?idxno=(\d+)", h or "")) if i not in seen]
        if not ids:
            break
        seen.update(ids)
        dates = []
        for vid in ids:
            url = f"{base}articleView.html?idxno={vid}"
            art = fetch(url)
            if not art or "결혼" not in (re.search(r'<meta name="Classification" content="([^"]*)"', art) or [None, ""])[1]:
                continue
            d = re.search(r'"datePublished"\s*:\s*"([\d-]+)', art) or re.search(r'article:published_time" content="([\d-]+)', art)
            dt = parse_date(d.group(1)) if d else None
            if dt:
                dates.append(dt)
            m = re.search(r'<article[^>]+id="article-view-content-div"[^>]*>(.*?)</article>', art, re.S)
            t = re.search(r'<meta name="title" content="([^"]*)"', art)
            body = " ".join(text_of(m.group(1)).split()) if m else ""
            if in_range(dt, since, until) and body:
                yield {"press": "법률신문", "date": dt.isoformat(), "url": url,
                       "title": htmlmod.unescape(t.group(1)).replace(" - 법률신문", "") if t else "", "body": body[:600]}
        if dates and min(dates) < since:
            break


SOURCES = {"kbmaeil": collect_kbmaeil, "kgnews": collect_kgnews, "kookje": collect_kookje, "imaeil": collect_imaeil,
           "medicaltimes": collect_medicaltimes, "lawtimes": collect_lawtimes, "taxtimes": collect_taxtimes}
PRESS = {"kbmaeil": "경북매일", "kgnews": "경기신문", "kookje": "국제신문", "imaeil": "매일신문",
         "medicaltimes": "메디칼타임즈", "lawtimes": "법률신문", "taxtimes": "디지털세정신문"}


def load_out():
    existing = {}
    if OUT.exists():
        for line in OUT.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                existing[r["url"]] = r
    return existing


def save(existing, log):
    OUT.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in
                             sorted(existing.values(), key=lambda r: (r["date"] or "0", r["url"]))) + "\n", encoding="utf-8")
    LOG.write_text(json.dumps(log, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def update_log(log, key, press, since, until, existing, n):
    log.setdefault("weddings", {})
    prev = log["weddings"].get(key, {})
    all_dates = [r["date"] for r in existing.values() if r["press"] == press and r["date"]]
    ids = [r["post_id"] for r in existing.values() if r["press"] == press and r.get("post_id")]
    log["weddings"][key] = {
        "press": press,
        "requested": {"since": min(since, prev.get("requested", {}).get("since", since)),
                      "until": max(until, prev.get("requested", {}).get("until", until))},
        "collected_from": min(all_dates) if all_dates else None,
        "collected_to": max(all_dates) if all_dates else None,
        "articles": sum(1 for r in existing.values() if r["press"] == press),
        **({"post_ids": f"{min(ids)} ~ {max(ids)} (게시일 없는 게시판, 글 번호 기준)"} if ids else {}),
        "last_run": datetime.now(KST).strftime("%Y-%m-%d %H:%M"),
        "last_run_new": n,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", required=True)
    ap.add_argument("--until", default=date.today().isoformat())
    ap.add_argument("--sources", default=",".join(SOURCES))
    args = ap.parse_args()
    since, until = date.fromisoformat(args.since), date.fromisoformat(args.until)
    existing = load_out()
    for key in args.sources.split(","):
        print(f"[{key}] {since} ~ {until} 수집 시작", flush=True)
        n = 0
        for rec in SOURCES[key](since, until):
            existing[rec["url"]] = rec
            n += 1
            if n % 50 == 0:
                print(f"  {n}건, 현재 {rec['date']}", flush=True)
                log = json.loads(LOG.read_text(encoding="utf-8"))
                update_log(log, key, PRESS[key], args.since, args.until, existing, n)
                save(existing, log)
        log = json.loads(LOG.read_text(encoding="utf-8"))
        update_log(log, key, PRESS[key], args.since, args.until, existing, n)
        save(existing, log)
        w = log["weddings"][key]
        print(f"[{key}] 이번 실행 {n}건, 누적 {w['articles']}건 ({w['collected_from']} ~ {w['collected_to']})", flush=True)


if __name__ == "__main__":
    main()
