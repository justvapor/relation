"""중앙일보 하루 단위 사이트맵(1995년~)에서 옛 부고와 결혼 기사를 모은다.

- 사이트맵: https://www.joongang.co.kr/sitemap/articles/YYYY/YYYYMMDD (기사 주소와 제목)
- 제목에 부고, 부음이 들어간 기사는 부고로, 화촉, 결혼, 혼사가 들어간 인물 소식은 결혼 기사로 본다.
- 한자로만 적힌 옛 이름은 hanja_ko 로 한글로 읽는다.
- 결과: data/obituaries_joongang_archive[_파트].jsonl, data/weddings_joongang_archive[_파트].jsonl
"""
import argparse
import html
import json
import re
import sys
import time
import urllib.request
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from hanja_ko import to_hangul  # noqa: E402
from wedding_parse import parse_wedding_text  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / ".cache" / "joongang"
UA = "Mozilla/5.0 (relation-obit-collector; personal research)"
OBIT_T = re.compile(r"\[(부고|부음)\]|^부음|^부고|訃")
WED_T = re.compile(r"\[(화촉|결혼|혼사)\]|화촉|백년가약|혼사")


def get(url, tries=3):
    for i in range(tries):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=30).read().decode("utf-8", "ignore")
        except Exception:  # noqa: BLE001
            time.sleep(3 * (i + 1))
    return None


def sitemap(d: date):
    f = CACHE / f"{d:%Y%m%d}.json"
    if f.exists():
        try:
            return json.loads(f.read_text(encoding="utf-8"))
        except ValueError:
            pass
    h = get(f"https://www.joongang.co.kr/sitemap/articles/{d:%Y}/{d:%Y%m%d}")
    if h is None:
        return []
    rows = [[loc, html.unescape(html.unescape(t))] for loc, t in
            re.findall(r"<loc>([^<]*)</loc>.*?<news:title><!\[CDATA\[(.*?)\]\]>", h, re.S)]
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    tmp.replace(f)
    time.sleep(0.3)
    return rows


def body_of(url):
    a = get(url)
    time.sleep(0.4)
    if not a:
        return ""
    m = re.search(r'<div class="article_body[^"]*"[^>]*>(.*?)</div>', a, re.S)
    if not m:
        return ""
    t = re.sub(r"<br\s*/?>|</p>", "\n", m.group(1))
    t = html.unescape(re.sub(r"<[^>]+>", " ", t))
    t = to_hangul(t)
    # 옛 지면의 이름 나열 "남백현.규현" 을 가운뎃점으로 맞춘다 (괄호 밖, 한글 사이)
    out, depth = [], 0
    for i, ch in enumerate(t):
        if ch in "(（":
            depth += 1
        elif ch in ")）":
            depth = max(0, depth - 1)
        if ch == "." and depth == 0 and 0 < i < len(t) - 1 and re.match(r"[가-힣)]", t[i - 1]) and re.match(r"[가-힣]", t[i + 1]):
            ch = "·"
        out.append(ch)
    t = "".join(out)
    t = re.sub(r"[ \t]+", " ", t)
    return "\n".join(x.strip() for x in t.split("\n") if x.strip())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", default="1995-01-01")
    ap.add_argument("--until", default="2013-01-07")
    ap.add_argument("--part", default="")
    args = ap.parse_args()
    CACHE.mkdir(parents=True, exist_ok=True)
    sfx = f"_{args.part}" if args.part else ""
    out_o = ROOT / "data" / f"obituaries_joongang_archive{sfx}.jsonl"
    out_w = ROOT / "data" / f"weddings_joongang_archive{sfx}.jsonl"
    seen = set()
    for p in (out_o, out_w):
        if p.exists():
            seen |= {json.loads(x)["url"] for x in p.read_text(encoding="utf-8").splitlines() if x.strip()}
    fo, fw = out_o.open("a", encoding="utf-8"), out_w.open("a", encoding="utf-8")
    d, end = date.fromisoformat(args.since), date.fromisoformat(args.until)
    n_o = n_w = 0
    while d <= end:
        for loc, title in sitemap(d):
            if loc in seen:
                continue
            kind = "obit" if OBIT_T.search(title) else "wed" if WED_T.search(title) else None
            if not kind:
                continue
            seen.add(loc)
            body = body_of(loc)
            if not body:
                continue
            rec = {"press": "중앙일보", "via": "중앙일보 사이트맵", "date": d.isoformat(), "url": loc,
                   "title": to_hangul(title), "body": body if kind == "obit" else body[:1500]}
            if kind == "obit":
                fo.write(json.dumps(rec, ensure_ascii=False) + "\n")
                n_o += 1
            elif parse_wedding_text(body):
                fw.write(json.dumps(rec, ensure_ascii=False) + "\n")
                n_w += 1
        if d.day == 1:
            fo.flush()
            fw.flush()
            print(f"  {d:%Y-%m} 부고 {n_o}건, 결혼 {n_w}건", flush=True)
        d += timedelta(days=1)
    fo.close()
    fw.close()
    print(f"완료 {args.since} ~ {args.until}: 부고 {n_o}건, 결혼 {n_w}건", flush=True)


if __name__ == "__main__":
    main()
