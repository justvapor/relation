# 대한민국 관계도

대한민국 기업인과 기업 사이의 관계(가족, 창업/경영, 투자/인수/계열분리, 학연/동료)를 그래프로 그리고 찾아보는 정적 웹사이트입니다.

## 기능

- 인물과 기업을 노드로 표시하는 포스 레이아웃 그래프 (드래그, 확대/축소)
- 이름 검색 및 노드 선택 시 직접 연결된 관계 강조, 상세 패널에 관계 목록과 근거 메모 표시
- 두 인물 사이 최단 연결 경로 찾기 (예: 구광모 -> 정용진)
- 관계 종류별 필터
- `index.html#이재용` 형태의 URL로 특정 인물 바로 열기
- 모바일 화면 대응, 다크 모드 대응

## 실행

빌드 과정이 없습니다. `index.html`을 브라우저로 열거나 간단한 정적 서버를 띄우면 됩니다.

```bash
python3 -m http.server 8000
```

GitHub Pages에 그대로 올려도 동작합니다. D3는 `js/d3.v7.9.0.min.js`로 저장소에 포함되어 있어 외부 CDN이 필요 없습니다.

## 데이터 추가

모든 데이터는 `js/data.js` 한 파일에 있습니다.

```js
// 노드
{ id: "ljy", kind: "person", name: "이재용", cluster: "samsung", title: "삼성전자 회장", years: "1968-" }
// 관계
{ source: "lkh", target: "ljy", type: "family", label: "부자", note: "이재용은 이건희의 장남" }
```

- `kind`: `person` 또는 `org`
- `cluster`: `RELATION_META.clusters`의 키 (색상 그룹)
- `type`: `family`, `management`, `deal`, `peer`
- `note`: 연도, 근거 등 짧은 메모

## 수록 원칙

- 기업 창업주, 경영인 등 공적 활동을 하는 인물만 수록합니다.
- 언론 보도, 공시, 회사 연혁 등 공개된 사실만 관계로 기록합니다.
- 사생활 영역(공인이 아닌 가족 구성원의 신상 등)은 수록하지 않습니다. 개인정보 보호법과 명예훼손 관련 법령을 고려한 기준입니다.

## 부고 기반 관계 수집

언론사 부고에서 고인과 상주의 관계, 상주의 소속과 직함을 뽑아 관계도에 더합니다.

- `scripts/obit_parse.py`: 부고 문장 파서. 부친상, 장인상, 시모상 같은 표현을 고인 기준 관계(자녀, 사위, 며느리 등)로 바꿉니다.
- `scripts/build_obit_graph.py`: `data/obituaries.jsonl`을 읽어 `js/data.obit.js`를 생성합니다.
- 공인 필터: 기업 대표, 상무 이상 임원, 은행장과 부행장, 장차관, 국회의원, 지자체장, 검사장급 이상, 언론사 국장 이상, 대학 총장과 학장, 공공기관장만 노드로 올립니다. 한 부고에 공인이 2명 이상 있을 때만 반영하고, 나머지 가족은 저장하지 않습니다.
- 관계마다 언론사, 날짜, 기사 링크를 남깁니다.

`data/obituaries.jsonl`의 한 줄 형식은 `data/obituaries.sample.jsonl`을 보면 됩니다.

```bash
python3 scripts/build_obit_graph.py
```

```bash
python3 -m pytest -q tests
```
