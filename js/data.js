// 관계 데이터
// 원칙: 공인(기업 창업주, 경영인 등)과 공개 보도된 사실만 수록합니다.
// node.kind: "person" | "org"
// node.cluster: 색상 그룹
// link.type: "family" | "management" | "deal" | "peer"
window.RELATION_DATA = {
  nodes: [
    // 삼성 / CJ / 신세계
    { id: "lbc", kind: "person", name: "이병철", cluster: "samsung", title: "삼성그룹 창업주", years: "1910-1987" },
    { id: "lkh", kind: "person", name: "이건희", cluster: "samsung", title: "삼성그룹 전 회장", years: "1942-2020" },
    { id: "hrh", kind: "person", name: "홍라희", cluster: "samsung", title: "전 리움미술관 관장", years: "1945-" },
    { id: "ljy", kind: "person", name: "이재용", cluster: "samsung", title: "삼성전자 회장", years: "1968-" },
    { id: "lbj", kind: "person", name: "이부진", cluster: "samsung", title: "호텔신라 대표이사 사장", years: "1970-" },
    { id: "lsh", kind: "person", name: "이서현", cluster: "samsung", title: "이건희 전 회장 차녀", years: "1973-" },
    { id: "lmh", kind: "person", name: "이맹희", cluster: "cj", title: "이병철 창업주 장남", years: "1931-2015" },
    { id: "ljh", kind: "person", name: "이재현", cluster: "cj", title: "CJ그룹 회장", years: "1960-" },
    { id: "lmhe", kind: "person", name: "이명희", cluster: "shinsegae", title: "신세계그룹 총괄회장", years: "1943-" },
    { id: "jyj", kind: "person", name: "정용진", cluster: "shinsegae", title: "신세계그룹 회장", years: "1968-" },
    { id: "jje", kind: "person", name: "정재은", cluster: "shinsegae", title: "신세계그룹 명예회장" },
    { id: "jyk", kind: "person", name: "정유경", cluster: "shinsegae", title: "(주)신세계 회장", years: "1972-" },

    // 현대
    { id: "jjy", kind: "person", name: "정주영", cluster: "hyundai", title: "현대그룹 창업주", years: "1915-2001" },
    { id: "jmk", kind: "person", name: "정몽구", cluster: "hyundai", title: "현대자동차그룹 명예회장", years: "1938-" },
    { id: "jmj", kind: "person", name: "정몽준", cluster: "hyundai", title: "아산재단 이사장, 전 국회의원", years: "1951-" },
    { id: "jes", kind: "person", name: "정의선", cluster: "hyundai", title: "현대자동차그룹 회장", years: "1970-" },

    // LG
    { id: "kih", kind: "person", name: "구인회", cluster: "lg", title: "LG그룹 창업주", years: "1907-1969" },
    { id: "kjk", kind: "person", name: "구자경", cluster: "lg", title: "LG그룹 명예회장", years: "1925-2019" },
    { id: "kbm", kind: "person", name: "구본무", cluster: "lg", title: "LG그룹 전 회장", years: "1945-2018" },
    { id: "kbn", kind: "person", name: "구본능", cluster: "lg", title: "희성그룹 회장", years: "1949-" },
    { id: "kgm", kind: "person", name: "구광모", cluster: "lg", title: "LG그룹 회장", years: "1978-" },
    { id: "kjh", kind: "person", name: "구자학", cluster: "lg", title: "아워홈 전 회장", years: "1930-2022" },
    { id: "lsk", kind: "person", name: "이숙희", cluster: "samsung", title: "이병철 창업주 차녀", years: "1935-" },

    // SK
    { id: "cjg", kind: "person", name: "최종건", cluster: "sk", title: "SK그룹 창업주", years: "1926-1973" },
    { id: "cjh", kind: "person", name: "최종현", cluster: "sk", title: "SK그룹 전 회장", years: "1929-1998" },
    { id: "ctw", kind: "person", name: "최태원", cluster: "sk", title: "SK그룹 회장", years: "1960-" },

    // 롯데
    { id: "sgh", kind: "person", name: "신격호", cluster: "lotte", title: "롯데그룹 창업주", years: "1921-2020" },
    { id: "sdb", kind: "person", name: "신동빈", cluster: "lotte", title: "롯데그룹 회장", years: "1955-" },
    { id: "sdj", kind: "person", name: "신동주", cluster: "lotte", title: "전 일본 롯데홀딩스 부회장", years: "1954-" },

    // IT / 스타트업
    { id: "lhj", kind: "person", name: "이해진", cluster: "tech", title: "네이버 창업자", years: "1967-" },
    { id: "kbs", kind: "person", name: "김범수", cluster: "tech", title: "카카오 창업자", years: "1966-" },
    { id: "kjj", kind: "person", name: "김정주", cluster: "tech", title: "넥슨 창업자", years: "1968-2022" },
    { id: "ktj", kind: "person", name: "김택진", cluster: "tech", title: "엔씨소프트 창업자", years: "1967-" },
    { id: "jbk", kind: "person", name: "장병규", cluster: "tech", title: "크래프톤 이사회 의장", years: "1973-" },
    { id: "ljw", kind: "person", name: "이재웅", cluster: "tech", title: "다음커뮤니케이션 창업자", years: "1968-" },
    { id: "lsg", kind: "person", name: "이승건", cluster: "tech", title: "비바리퍼블리카(토스) 창업자", years: "1982-" },
    { id: "kbj", kind: "person", name: "김봉진", cluster: "tech", title: "우아한형제들(배달의민족) 창업자", years: "1976-" },
    { id: "kbsk", kind: "person", name: "김범석", cluster: "tech", title: "쿠팡 창업자", years: "1978-" },

    // 기관 / 기업
    { id: "o_samsung", kind: "org", name: "삼성", cluster: "samsung", title: "기업집단" },
    { id: "o_cj", kind: "org", name: "CJ", cluster: "cj", title: "기업집단" },
    { id: "o_ssg", kind: "org", name: "신세계", cluster: "shinsegae", title: "기업집단" },
    { id: "o_hmg", kind: "org", name: "현대자동차그룹", cluster: "hyundai", title: "기업집단" },
    { id: "o_hyundai", kind: "org", name: "현대그룹(창업)", cluster: "hyundai", title: "1947 현대토건사 설립에서 출발" },
    { id: "o_lg", kind: "org", name: "LG", cluster: "lg", title: "기업집단" },
    { id: "o_sk", kind: "org", name: "SK", cluster: "sk", title: "기업집단" },
    { id: "o_lotte", kind: "org", name: "롯데", cluster: "lotte", title: "기업집단" },
    { id: "o_naver", kind: "org", name: "네이버", cluster: "tech", title: "1999 설립" },
    { id: "o_hangame", kind: "org", name: "한게임", cluster: "tech", title: "1998 설립, 2000 네이버와 합병(NHN)" },
    { id: "o_kakao", kind: "org", name: "카카오", cluster: "tech", title: "2006 아이위랩으로 설립" },
    { id: "o_daum", kind: "org", name: "다음커뮤니케이션", cluster: "tech", title: "1995 설립, 2014 카카오와 합병" },
    { id: "o_nexon", kind: "org", name: "넥슨", cluster: "tech", title: "1994 설립" },
    { id: "o_nc", kind: "org", name: "엔씨소프트", cluster: "tech", title: "1997 설립" },
    { id: "o_krafton", kind: "org", name: "크래프톤", cluster: "tech", title: "2007 블루홀스튜디오로 설립" },
    { id: "o_neowiz", kind: "org", name: "네오위즈", cluster: "tech", title: "1997 설립" },
    { id: "o_1noon", kind: "org", name: "첫눈", cluster: "tech", title: "2005 설립 검색엔진, 2006 NHN 인수" },
    { id: "o_bon", kind: "org", name: "본엔젤스", cluster: "vc", title: "2007 설립 초기투자사" },
    { id: "o_toss", kind: "org", name: "비바리퍼블리카(토스)", cluster: "tech", title: "2013 설립" },
    { id: "o_woowa", kind: "org", name: "우아한형제들", cluster: "tech", title: "2010 설립" },
    { id: "o_dh", kind: "org", name: "딜리버리히어로", cluster: "vc", title: "독일 음식배달 플랫폼 기업" },
    { id: "o_coupang", kind: "org", name: "쿠팡", cluster: "tech", title: "2010 설립, 2021 NYSE 상장" },
    { id: "o_softbank", kind: "org", name: "소프트뱅크", cluster: "vc", title: "일본 투자지주회사" }
  ],

  links: [
    // ---- 가족 ----
    { source: "lbc", target: "lkh", type: "family", label: "부자", note: "이건희는 이병철의 3남" },
    { source: "lbc", target: "lmh", type: "family", label: "부자", note: "이맹희는 이병철의 장남" },
    { source: "lbc", target: "lmhe", type: "family", label: "부녀", note: "이명희는 이병철의 막내딸" },
    { source: "lkh", target: "lmh", type: "family", label: "형제" },
    { source: "lkh", target: "lmhe", type: "family", label: "남매" },
    { source: "lkh", target: "hrh", type: "family", label: "배우자" },
    { source: "lkh", target: "ljy", type: "family", label: "부자", note: "이재용은 이건희의 장남" },
    { source: "lkh", target: "lbj", type: "family", label: "부녀", note: "이부진은 이건희의 장녀" },
    { source: "lkh", target: "lsh", type: "family", label: "부녀", note: "이서현은 이건희의 차녀" },
    { source: "hrh", target: "ljy", type: "family", label: "모자" },
    { source: "lmh", target: "ljh", type: "family", label: "부자", note: "이재현은 이맹희의 장남" },
    { source: "lmhe", target: "jyj", type: "family", label: "모자", note: "정용진은 이명희의 장남" },
    { source: "lmhe", target: "jje", type: "family", label: "배우자" },
    { source: "jje", target: "jyj", type: "family", label: "부자" },
    { source: "lmhe", target: "jyk", type: "family", label: "모녀" },
    { source: "jyj", target: "jyk", type: "family", label: "남매" },
    { source: "jyk", target: "o_ssg", type: "management", label: "회장", note: "2024 (주)신세계 회장 승진" },
    { source: "ljy", target: "ljh", type: "family", label: "사촌" },
    { source: "ljy", target: "jyj", type: "family", label: "고종사촌" },

    { source: "jjy", target: "jmk", type: "family", label: "부자", note: "정몽구는 정주영의 차남" },
    { source: "jjy", target: "jmj", type: "family", label: "부자", note: "정몽준은 정주영의 6남" },
    { source: "jmk", target: "jmj", type: "family", label: "형제" },
    { source: "jmk", target: "jes", type: "family", label: "부자" },

    { source: "kih", target: "kjk", type: "family", label: "부자", note: "구자경은 구인회의 장남" },
    { source: "kjk", target: "kbm", type: "family", label: "부자", note: "구본무는 구자경의 장남" },
    { source: "kjk", target: "kbn", type: "family", label: "부자" },
    { source: "kbm", target: "kbn", type: "family", label: "형제" },
    { source: "kbm", target: "kgm", type: "family", label: "양부자", note: "2004년 구본무 회장의 양자로 입적" },
    { source: "kbn", target: "kgm", type: "family", label: "친부자", note: "구광모의 생부" },
    { source: "kih", target: "kjh", type: "family", label: "부자" },
    { source: "kjk", target: "kjh", type: "family", label: "형제" },
    { source: "lbc", target: "lsk", type: "family", label: "부녀" },
    { source: "kjh", target: "lsk", type: "family", label: "배우자", note: "삼성가와 LG가의 혼맥" },

    { source: "cjg", target: "cjh", type: "family", label: "형제", note: "최종현은 최종건의 동생" },
    { source: "cjh", target: "ctw", type: "family", label: "부자" },

    { source: "sgh", target: "sdj", type: "family", label: "부자", note: "신동주는 신격호의 장남" },
    { source: "sgh", target: "sdb", type: "family", label: "부자", note: "신동빈은 신격호의 차남" },
    { source: "sdj", target: "sdb", type: "family", label: "형제", note: "2015년 이후 경영권 분쟁" },

    // ---- 창업 / 경영 ----
    { source: "lbc", target: "o_samsung", type: "management", label: "창업", note: "1938 삼성상회 설립" },
    { source: "lkh", target: "o_samsung", type: "management", label: "회장", note: "1987 회장 취임" },
    { source: "ljy", target: "o_samsung", type: "management", label: "회장", note: "2022 삼성전자 회장 취임" },
    { source: "ljh", target: "o_cj", type: "management", label: "회장" },
    { source: "lmhe", target: "o_ssg", type: "management", label: "총괄회장" },
    { source: "jyj", target: "o_ssg", type: "management", label: "회장", note: "2024 회장 승진" },
    { source: "jjy", target: "o_hyundai", type: "management", label: "창업" },
    { source: "jmk", target: "o_hmg", type: "management", label: "초대 회장", note: "2000 현대자동차그룹 출범" },
    { source: "jes", target: "o_hmg", type: "management", label: "회장", note: "2020 회장 취임" },
    { source: "kih", target: "o_lg", type: "management", label: "창업", note: "1947 락희화학공업사 설립" },
    { source: "kbm", target: "o_lg", type: "management", label: "회장", note: "1995 회장 취임" },
    { source: "kgm", target: "o_lg", type: "management", label: "회장", note: "2018 회장 취임" },
    { source: "cjg", target: "o_sk", type: "management", label: "창업", note: "1953 선경직물 설립" },
    { source: "cjh", target: "o_sk", type: "management", label: "회장" },
    { source: "ctw", target: "o_sk", type: "management", label: "회장", note: "1998 회장 취임" },
    { source: "sgh", target: "o_lotte", type: "management", label: "창업" },
    { source: "sdb", target: "o_lotte", type: "management", label: "회장" },

    { source: "lhj", target: "o_naver", type: "management", label: "창업", note: "삼성SDS 사내벤처에서 출발, 1999 분사" },
    { source: "kbs", target: "o_hangame", type: "management", label: "창업", note: "1998 한게임커뮤니케이션 설립" },
    { source: "kbs", target: "o_kakao", type: "management", label: "창업", note: "2006 아이위랩 설립, 2010 카카오톡 출시" },
    { source: "ljw", target: "o_daum", type: "management", label: "창업", note: "1995 다음커뮤니케이션 설립" },
    { source: "kjj", target: "o_nexon", type: "management", label: "창업", note: "1994 넥슨 설립" },
    { source: "ktj", target: "o_nc", type: "management", label: "창업", note: "1997 엔씨소프트 설립" },
    { source: "jbk", target: "o_neowiz", type: "management", label: "공동창업", note: "1997 네오위즈 공동창업" },
    { source: "jbk", target: "o_1noon", type: "management", label: "창업", note: "2005 첫눈 설립" },
    { source: "jbk", target: "o_bon", type: "management", label: "설립", note: "2007 본엔젤스벤처파트너스 설립" },
    { source: "jbk", target: "o_krafton", type: "management", label: "창업/의장", note: "2007 블루홀스튜디오 설립" },
    { source: "lsg", target: "o_toss", type: "management", label: "창업", note: "2013 비바리퍼블리카 설립, 2015 토스 출시" },
    { source: "kbj", target: "o_woowa", type: "management", label: "창업", note: "2010 우아한형제들 설립" },
    { source: "kbsk", target: "o_coupang", type: "management", label: "창업", note: "2010 쿠팡 설립" },

    // ---- 거래 / 투자 / 인수 / 분리 ----
    { source: "o_samsung", target: "o_ssg", type: "deal", label: "계열분리", note: "1990년대 삼성그룹에서 계열분리" },
    { source: "o_samsung", target: "o_cj", type: "deal", label: "계열분리", note: "1990년대 삼성그룹에서 계열분리(제일제당)" },
    { source: "o_hyundai", target: "o_hmg", type: "deal", label: "계열분리", note: "2000 현대자동차 소그룹 분리" },
    { source: "o_hangame", target: "o_naver", type: "deal", label: "합병", note: "2000 합병, NHN 출범" },
    { source: "o_daum", target: "o_kakao", type: "deal", label: "합병", note: "2014 다음카카오 출범" },
    { source: "o_1noon", target: "o_naver", type: "deal", label: "인수", note: "2006 NHN이 첫눈 인수" },
    { source: "o_nexon", target: "o_nc", type: "deal", label: "지분 인수/매각", note: "2012 넥슨이 지분 약 14.7% 인수, 2015 전량 매각" },
    { source: "o_bon", target: "o_woowa", type: "deal", label: "초기 투자", note: "2011 우아한형제들 첫 기관 투자" },
    { source: "o_dh", target: "o_woowa", type: "deal", label: "인수", note: "2019 인수 합의, 2020 공정위 조건부 승인" },
    { source: "o_softbank", target: "o_coupang", type: "deal", label: "투자", note: "2015 10억달러, 2018 비전펀드 20억달러 투자" },

    // ---- 학연 / 동료 ----
    { source: "lhj", target: "kbs", type: "peer", label: "학교 동기, NHN 공동대표", note: "서울대 86학번 동기, 삼성SDS 입사 동기" },
    { source: "lhj", target: "kjj", type: "peer", label: "KAIST 대학원 룸메이트" }
  ]
};

window.RELATION_META = {
  clusters: {
    samsung:   { label: "삼성",       color: "#3b6fd8" },
    cj:        { label: "CJ",         color: "#e0662f" },
    shinsegae: { label: "신세계",     color: "#c0392b" },
    hyundai:   { label: "현대",       color: "#1f9e89" },
    lg:        { label: "LG",         color: "#b5338a" },
    sk:        { label: "SK",         color: "#d4a017" },
    lotte:     { label: "롯데",       color: "#8e5cd9" },
    tech:      { label: "IT/스타트업", color: "#2b9348" },
    vc:        { label: "투자사/해외", color: "#6c7a89" },
    obit:      { label: "부고 수집",  color: "#a0785a" },
    anon:      { label: "비공개 연결", color: "#9aa0a6" }
  },
  linkTypes: {
    family:     { label: "가족",       color: "#d9534f", dash: null },
    management: { label: "창업/경영",  color: "#4a6fa5", dash: null },
    deal:       { label: "투자/인수/분리", color: "#e09f3e", dash: "6 4" },
    peer:       { label: "학연/동료",  color: "#2a9d8f", dash: "2 4" },
    share:      { label: "주주/지분(DART)", color: "#7b61c9", dash: "4 3" }
  }
};
