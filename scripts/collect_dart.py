"""Open DART 에서 상장사 사업보고서의 '최대주주 및 특수관계인 현황'을 받는다.

인증키는 환경 변수 DART_API_KEY 에서 읽는다.
출력: data/dart_hyslr_{연도}.jsonl (회사 하나에 한 줄, rows 에 공시 표 그대로)
받은 회사는 출력 파일에 이미 있으면 건너뛰므로 끊겨도 다시 돌리면 이어서 받는다.

예: python3 scripts/collect_dart.py --years 2024 2023
"""
import argparse
import io
import json
import os
import sys
import time
import urllib.parse
import urllib.request
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / ".cache" / "dart"
API = "https://opendart.fss.or.kr/api/"
DELAY = 0.7   # 하루 한도(약 2만 회)와 분당 접속량을 넘지 않게


def call(path, key, **params):
    params["crtfc_key"] = key
    url = API + path + "?" + urllib.parse.urlencode(params)
    for attempt in range(5):
        try:
            with urllib.request.urlopen(url, timeout=30) as r:
                return r.read()
        except Exception as e:  # 네트워크 오류는 잠시 쉬고 다시
            print(f"  재시도 {attempt + 1}: {e}", flush=True)
            time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"요청 실패: {path} {params.get('corp_code', '')}")


def listed_corps(key):
    """상장사(종목코드가 있는 회사) 목록. corpCode.xml 은 하루 한 번만 받는다."""
    CACHE.mkdir(parents=True, exist_ok=True)
    xml_path = CACHE / "corpCode.xml"
    if not xml_path.exists() and os.environ.get("DART_CORPS_FROM_WEB"):
        # corpCode.xml 내려받기가 매우 느릴 때: 공시 화면 수집분의 회사 코드를 쓴다
        seen = {}
        for p in sorted((ROOT / "data").glob("dart_web_*.jsonl")):
            for line in p.read_text(encoding="utf-8").splitlines():
                try:
                    d = json.loads(line)
                except ValueError:
                    continue
                seen.setdefault(d["corp_code"], {"corp_code": d["corp_code"],
                                                 "corp_name": d["corp_name"], "stock_code": ""})
        return list(seen.values())
    if not xml_path.exists() or time.time() - xml_path.stat().st_mtime > 86400:
        raw = call("corpCode.xml", key)
        if raw[:1] == b"{":
            sys.exit(f"회사 목록 받기 실패: {raw[:200].decode('utf-8', 'replace')}")
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            xml_path.write_bytes(z.read(z.namelist()[0]))
    out = []
    for el in ET.parse(xml_path).getroot().iter("list"):
        stock = (el.findtext("stock_code") or "").strip()
        if stock:
            out.append({"corp_code": el.findtext("corp_code").strip(),
                        "corp_name": el.findtext("corp_name").strip(), "stock_code": stock})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--years", nargs="+", type=int, required=True)
    ap.add_argument("--limit", type=int, default=0, help="시험용: 회사 수 제한")
    args = ap.parse_args()
    key = os.environ.get("DART_API_KEY", "").strip()
    if not key:
        sys.exit("DART_API_KEY 환경 변수가 비어 있습니다.")
    corps = listed_corps(key)
    if args.limit:
        corps = corps[:args.limit]
    print(f"상장사 {len(corps)}곳", flush=True)
    for year in args.years:
        path = ROOT / "data" / f"dart_hyslr_{year}.jsonl"
        done = set()
        if path.exists():
            for line in path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    done.add(json.loads(line)["corp_code"])
        n_new = n_rows = 0
        with path.open("a", encoding="utf-8") as f:
            for i, c in enumerate(corps):
                if c["corp_code"] in done:
                    continue
                res = json.loads(call("hyslrSttus.json", key, corp_code=c["corp_code"],
                                      bsns_year=str(year), reprt_code="11011"))
                status = res.get("status")
                if status == "020":
                    sys.exit(f"[{year}] 하루 요청 한도에 걸려 멈춤. 내일 다시 돌리면 이어서 받습니다.")
                if status not in ("000", "013"):
                    sys.exit(f"[{year}] 오류 {status}: {res.get('message')}")
                rows = res.get("list", []) if status == "000" else []
                f.write(json.dumps({**c, "year": year, "rows": rows}, ensure_ascii=False) + "\n")
                f.flush()
                n_new += 1
                n_rows += len(rows)
                if n_new % 200 == 0:
                    print(f"[{year}] {i + 1}/{len(corps)} 회사, 행 {n_rows}", flush=True)
                time.sleep(DELAY)
        print(f"[{year}] 완료: 새로 {n_new}곳, 행 {n_rows}", flush=True)


if __name__ == "__main__":
    main()
