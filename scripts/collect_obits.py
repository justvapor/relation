"""언론사 부고 수집기.

  python3 scripts/collect_obits.py --since 2024-01-01 --until 2026-12-06

- 결과는 data/obituaries.jsonl 에 쌓인다(URL 기준 중복 제거). 부고 문장만 저장하고 기사 전문은 저장하지 않는다.
- 언론사별 실제 수집 범위(가장 오래된 기사와 가장 최근 기사 날짜)는 data/collection_log.json 에 기록한다.
- 요청 사이에 1초씩 쉰다.
"""
import argparse
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from datetime import date, datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "obituaries.jsonl"
LOG = ROOT / "data" / "collection_log.json"
UA = "relation-obit-collector/0.1 (personal research)"
KST = timezone(timedelta(hours=9))
DELAY = 1.0


def get(url, tries=3):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "ko-KR,ko"})
            with urllib.request.urlopen(req, timeout=30) as r:
                time.sleep(DELAY)
                return r.read().decode("utf-8", "replace")
        except Exception as e:  # noqa: BLE001
            err = e
            time.sleep(3 * (i + 1))
    print(f"  실패: {url} ({err})", file=sys.stderr)
    return None


def strip(s):
    import html
    return html.unescape(re.sub(r"<[^>]+>", "", s or "")).strip()


def obit_lines(text):
    """기사 본문에서 ▲/▶ 로 시작하는 부고 문장만 남긴다."""
    text = strip(re.sub(r"<br\s*/?>|</p>|</div>|</li>", "\n", text))
    keep = []
    for line in text.split("\n"):
        if "▲" in line or "▶" in line:
            keep += [seg.strip() for seg in re.split(r"(?=[▲▶])", line) if "별세" in seg and seg.strip()[:1] in "▲▶"]
    cleaned = []
    for seg in keep:
        seg = re.split(r"\(서울=연합뉴스\)|\([가-힣]+=연합뉴스\)|※|제보는|<저작권자", seg)[0]
        seg = " ".join(seg.split())
        if re.search(r'(\.\.\.|…)\s*["\']', seg) or seg in cleaned:   # 메타 태그 등에서 잘린 사본
            continue
        cleaned.append(seg)
    # 다른 문장의 앞부분만 잘라 놓은 사본은 버린다
    stems = [(c, c.rstrip(' ."\'…')) for c in cleaned]
    cleaned = [c for c, st in stems if not any(o != c and o.startswith(st) and len(o) > len(c) for o in cleaned)]
    return "\n".join(dict.fromkeys(cleaned))


# ---------------------------------------------------------------- 연합뉴스
def collect_yna(since, until):
    seen = 0
    for page in range(1, 40):
        html_ = get(f"https://www.yna.co.kr/people/obituary-notice/{page}")
        if not html_:
            break
        items = re.findall(r'href="(https://www.yna.co.kr/view/(AKR(\d{8})\d+))[^"]*"[^>]*>\s*<span class="title01">([^<]*)', html_)
        items = [(u, aid, d, t) for u, aid, d, t in items if "부고" in t]
        if not items:
            break
        dates = [d for _, _, d, _ in items]
        for url, aid, d, title in items:
            dt = datetime.strptime(d, "%Y%m%d").date()
            if not (since <= dt <= until):
                continue
            body = get(url)
            if body:
                seen += 1
                yield {"press": "연합뉴스", "date": dt.isoformat(), "url": url, "title": strip(title), "body": obit_lines(body)}
        if min(dates) < since.strftime("%Y%m%d"):
            break


# ---------------------------------------------------------------- 조선일보
def collect_chosun(since, until):
    offset, size = 0, 50
    while offset < 10000:
        q = {"includeContentTypes": "story", "includeSections": "/national/obituary-personnel",
             "offset": offset, "size": size}
        raw = get("https://www.chosun.com/pf/api/v3/content/fetch/story-feed?query=" + urllib.parse.quote(json.dumps(q)))
        if not raw:
            break
        els = json.loads(raw).get("content_elements", [])
        if not els:
            break
        oldest = None
        for a in els:
            dt = datetime.fromisoformat(a["display_date"].replace("Z", "+00:00")).astimezone(KST).date()
            oldest = dt
            title = a.get("headlines", {}).get("basic", "")
            if not (since <= dt <= until) or ("부음" not in title and "부고" not in title):
                continue
            text = "\n".join(c.get("content", "") for c in a.get("content_elements", []) if c.get("type") == "text")
            body = obit_lines(text)
            if body:
                yield {"press": "조선일보", "date": dt.isoformat(),
                       "url": "https://www.chosun.com" + a.get("canonical_url", ""), "title": title, "body": body}
        if oldest and oldest < since:
            break
        offset += size


# ---------------------------------------------------------------- 중앙일보
def collect_joongang(since, until):
    for page in range(1, 400):
        html_ = get(f"https://www.joongang.co.kr/people/death?page={page}")
        if not html_:
            break
        cards = re.findall(r'<h2 class="headline">\s*<a href="(https://www.joongang.co.kr/article/\d+)"[^>]*>(.*?)</a>\s*</h2>'
                           r'\s*<p class="description">(.*?)</p>.*?<p class="date">([\d.]+)', html_, re.S)
        if not cards:
            break
        oldest = None
        for url, title, desc, d in cards:
            dt = datetime.strptime(d, "%Y.%m.%d").date()
            oldest = dt
            if not (since <= dt <= until):
                continue
            body = obit_lines(desc)
            if not body:
                continue
            # 목록 요약이 잘렸을 수 있으므로 끝이 '…' 면 기사 본문을 받는다
            if desc.strip().endswith(("…", "...")):
                art = get(url)
                m = art and re.search(r'<div class="article_body[^"]*"[^>]*>(.*?)</div>', art, re.S)
                if m:
                    body = obit_lines(m.group(1)) or body
            yield {"press": "중앙일보", "date": dt.isoformat(), "url": url, "title": strip(title), "body": body}
        if oldest and oldest < since:
            break


# ---------------------------------------------------------------- 매일경제 (목록 첫 화면만 제공)
def collect_mk(since, until):
    html_ = get("https://www.mk.co.kr/news/society/movements-obituary")
    if not html_ or "news_node" not in html_ and "부음" not in html_:
        return
    for url in sorted(set(re.findall(r'href="(https://www.mk.co.kr/news/society/\d+)"', html_))):
        art = get(url)
        if not art:
            continue
        t = re.search(r"<title>(.*?)</title>", art, re.S)
        title = strip(t.group(1)).replace(" - 매일경제", "") if t else ""
        if "부음" not in title and "부고" not in title:
            continue
        d = re.search(r'"datePublished"\s*:\s*"(\d{4}-\d{2}-\d{2})', art) or re.search(r"(\d{4})\.(\d{2})\.(\d{2})", art)
        dt = date.fromisoformat(d.group(1)) if d and d.lastindex == 1 else date(*map(int, d.groups())) if d else None
        if not dt or not (since <= dt <= until):
            continue
        m = re.search(r'<div class="news_cnt_detail_wrap"[^>]*>(.*?)</div>', art, re.S)
        body = obit_lines(m.group(1)) if m else ""
        if body:
            yield {"press": "매일경제", "date": dt.isoformat(), "url": url, "title": title, "body": body}


# ---------------------------------------------------------------- 한국경제 (목록이 최근분만 제공)
def collect_hankyung(since, until):
    seen = set()
    for page in range(1, 6):
        html_ = get(f"https://www.hankyung.com/people?page={page}")
        if not html_:
            break
        for url, title in re.findall(r'<a href="(https://www.hankyung.com/article/\d+[A-Z]?)">([^<]*)', html_):
            if url in seen or "부고" not in title:
                continue
            seen.add(url)
            art = get(url)
            if not art:
                continue
            d = re.search(r'"datePublished"\s*:\s*"(\d{4}-\d{2}-\d{2})', art)
            dt = date.fromisoformat(d.group(1)) if d else None
            if not dt or not (since <= dt <= until):
                continue
            m = re.search(r'<div class="article-body"[^>]*>(.*?)</div>', art, re.S)
            body = obit_lines(m.group(1)) if m else ""
            if body:
                yield {"press": "한국경제", "date": dt.isoformat(), "url": url, "title": strip(title), "body": body}


SOURCES = {"yna": collect_yna, "chosun": collect_chosun, "joongang": collect_joongang,
           "mk": collect_mk, "hankyung": collect_hankyung}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", required=True)
    ap.add_argument("--until", default=date.today().isoformat())
    ap.add_argument("--sources", default=",".join(SOURCES))
    args = ap.parse_args()
    since, until = date.fromisoformat(args.since), date.fromisoformat(args.until)

    OUT.parent.mkdir(exist_ok=True)
    existing = {}
    if OUT.exists():
        for line in OUT.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                existing[r["url"]] = r
    log = json.loads(LOG.read_text(encoding="utf-8")) if LOG.exists() else {"sources": {}}

    for key in args.sources.split(","):
        fn = SOURCES[key]
        print(f"[{key}] {since} ~ {until} 수집 시작")
        n, dates = 0, []
        for rec in fn(since, until):
            existing[rec["url"]] = rec
            n += 1
            dates.append(rec["date"])
            if n % 50 == 0:
                print(f"  {n}건, 현재 {rec['date']}")
        prev = log["sources"].get(key, {})
        all_dates = [r["date"] for r in existing.values() if r["press"] == rec_press(key)]
        log["sources"][key] = {
            "press": rec_press(key),
            "requested": {"since": min(args.since, prev.get("requested", {}).get("since", args.since)),
                          "until": max(args.until, prev.get("requested", {}).get("until", args.until))},
            "collected_from": min(all_dates) if all_dates else None,
            "collected_to": max(all_dates) if all_dates else None,
            "articles": len(all_dates),
            "last_run": datetime.now(KST).strftime("%Y-%m-%d %H:%M"),
            "last_run_new": n,
        }
        print(f"[{key}] 이번 실행 {n}건, 누적 {len(all_dates)}건 ({log['sources'][key]['collected_from']} ~ {log['sources'][key]['collected_to']})")
        OUT.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in
                                 sorted(existing.values(), key=lambda r: (r["date"], r["url"]))) + "\n", encoding="utf-8")
        LOG.write_text(json.dumps(log, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def rec_press(key):
    return {"yna": "연합뉴스", "chosun": "조선일보", "joongang": "중앙일보", "mk": "매일경제", "hankyung": "한국경제"}[key]


if __name__ == "__main__":
    main()
