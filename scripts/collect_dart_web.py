"""DART 공시 화면(dart.fss.or.kr)에서 사업보고서의 '최대주주 및 그 특수관계인의 주식소유 현황' 표를 받는다.

인증키 없이 공개 화면을 읽는다. 사업보고서 목록을 접수 월별로 훑고, 보고서마다
'주주에 관한 사항' 장을 열어 첫 표를 읽는다.
출력: data/dart_web_{접수연도}.jsonl (보고서 하나에 한 줄)
이미 받은 보고서(rcpNo)는 건너뛰므로 끊겨도 다시 돌리면 이어서 받는다.

예: python3 scripts/collect_dart_web.py --year 2025
"""
import argparse
import html
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://dart.fss.or.kr"
DELAY = 1.0


def fetch(path, data=None):
    url = BASE + path
    body = urllib.parse.urlencode(data).encode() if data else None
    for attempt in range(6):
        try:
            req = urllib.request.Request(url, data=body)
            with urllib.request.urlopen(req, timeout=40) as r:
                text = r.read().decode("utf-8", "replace")
            time.sleep(DELAY)
            return text
        except Exception as e:
            print(f"  재시도 {attempt + 1}: {e}", flush=True)
            time.sleep(10 * (attempt + 1))
    return None


def clean(s):
    s = re.sub(r"<br\s*/?>", " ", s, flags=re.I)
    s = html.unescape(re.sub(r"<[^>]+>", " ", s))
    return re.sub(r"\s+", " ", s).strip()


def list_reports(year, month):
    """한 달 동안 접수된 사업보고서 목록."""
    last = [31, 29 if year % 4 == 0 else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][month - 1]
    out, page = [], 1
    while True:
        s = fetch("/dsab007/detailSearch.ax", {
            "currentPage": page, "maxResults": 100, "maxLinks": 10, "sort": "date", "series": "asc",
            "publicType": "A001", "startDate": f"{year}{month:02d}01", "endDate": f"{year}{month:02d}{last}"})
        if s is None:
            print(f"  목록 {year}-{month:02d} p{page} 실패", flush=True)
            return out, False
        for tr in re.findall(r"<tr>(.*?)</tr>", s, re.S):
            m = re.search(r"rcpNo=(\d+)", tr)
            if not m:
                continue
            tds = re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)
            cls = re.search(r'tagCom_\w+" title="([^"]+)"', tr)
            corp = re.search(r"openCorpInfoNew\('(\d+)'", tr)
            out.append({"rcpNo": m.group(1), "corp_code": corp.group(1) if corp else "",
                        "corp_name": clean(re.search(r"<a [^>]*openCorpInfoNew[^>]*>(.*?)</a>", tr, re.S).group(1)),
                        "corp_cls": cls.group(1) if cls else "", "report": clean(tds[2]) if len(tds) > 2 else "",
                        "date": clean(tds[4]).replace(".", "-") if len(tds) > 4 else ""})
        pm = re.search(r"\[(\d+)/(\d+)\]", s)
        if not pm or int(pm.group(1)) >= int(pm.group(2)):
            return out, True
        page += 1


def holder_table(rcp):
    """보고서에서 최대주주 및 특수관계인 표의 행 목록. 장이나 표가 없으면 []."""
    main = fetch(f"/dsaf001/main.do?rcpNo={rcp}")
    if main is None:
        return None
    sec = None
    for block in re.split(r"var node\d+ = \{\};", main):
        t = re.search(r"\['text'\] = \"([^\"]*)\"", block)
        if t and "주주에 관한 사항" in t.group(1):
            get = lambda k: (re.search(r"\['" + k + r"'\] = \"([^\"]*)\"", block) or [None, ""])[1]
            sec = {k: get(k) for k in ("dcmNo", "eleId", "offset", "length", "dtd")}
            break
    if not sec or not sec["dcmNo"]:
        return []
    doc = fetch("/report/viewer.do?" + urllib.parse.urlencode({"rcpNo": rcp, **sec}))
    if doc is None:
        return None
    pos = doc.find("특수관계인")
    if pos < 0:
        return []
    for tbl in re.findall(r"<table.*?</table>", doc[pos:pos + 200000], re.S | re.I)[:4]:
        rows = []
        for tr in re.findall(r"<tr.*?</tr>", tbl, re.S | re.I):
            tds = [clean(x) for x in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S | re.I)]
            if len(tds) >= 7 and tds[0] and tds[0] not in ("계", "합 계", "합계"):
                rows.append({"nm": tds[0], "relate": tds[1], "kind": tds[2], "bsis_cnt": tds[3],
                             "bsis_rt": tds[4], "end_cnt": tds[5], "end_rt": tds[6],
                             "rm": tds[7] if len(tds) > 7 else ""})
        if rows:
            return rows
    return []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--year", type=int, required=True, help="접수 연도")
    ap.add_argument("--months", nargs="*", type=int, default=list(range(1, 13)))
    ap.add_argument("--limit", type=int, default=0, help="시험용: 보고서 수 제한")
    args = ap.parse_args()
    path = ROOT / "data" / f"dart_web_{args.year}.jsonl"
    done = set()
    if path.exists():
        done = {json.loads(l)["rcpNo"] for l in path.read_text(encoding="utf-8").splitlines() if l.strip()}
    n = n_rows = 0
    with path.open("a", encoding="utf-8") as f:
        for month in args.months:
            reps, ok = list_reports(args.year, month)
            print(f"[{args.year}-{month:02d}] 사업보고서 {len(reps)}건{'' if ok else ' (목록 일부 실패)'}", flush=True)
            for r in reps:
                if r["rcpNo"] in done:
                    continue
                rows = holder_table(r["rcpNo"])
                if rows is None:
                    print(f"  건너뜀 {r['rcpNo']} {r['corp_name']}", flush=True)
                    continue
                f.write(json.dumps({**r, "rows": rows}, ensure_ascii=False) + "\n")
                f.flush()
                done.add(r["rcpNo"])
                n += 1
                n_rows += len(rows)
                if n % 100 == 0:
                    print(f"  누적 보고서 {n}, 행 {n_rows}", flush=True)
                if args.limit and n >= args.limit:
                    print(f"[{args.year}] 시험 끝: 보고서 {n}, 행 {n_rows}", flush=True)
                    return
    print(f"[{args.year}] 완료: 보고서 {n}, 행 {n_rows}", flush=True)


if __name__ == "__main__":
    main()
