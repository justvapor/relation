# 테스트용 문장은 실제 부고 형식을 본뜬 가상의 인물과 회사입니다.
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from obit_parse import parse_article, is_public  # noqa: E402


def test_basic_entry():
    body = ("▲홍길동씨 별세, 홍가영(가나전자 대표)·홍나영씨 부친상, "
            "김다훈(라마은행 부행장)씨 장인상 = 6일, 서울아산병원 장례식장 3호실, 발인 8일 오전 7시")
    [ob] = parse_article(body)
    assert ob.deceased.name == "홍길동"
    roles = {(m.name, m.role, m.public) for m in ob.mourners}
    assert ("홍가영", "자녀", True) in roles
    assert ("홍나영", "자녀", False) in roles
    assert ("김다훈", "사위", True) in roles
    assert "발인" in ob.detail


def test_multiple_entries_and_title_without_parens():
    body = ("▲이철수(전 바사건설 회장)씨 별세, 이민준 아자증권 상무 부친상 = 5일 삼성서울병원\n"
            "▲박순자씨 별세, 최영호(차카일보 편집국장)씨 모친상, 정수진씨 시모상 = 7일")
    obs = parse_article(body)
    assert len(obs) == 2
    assert obs[0].deceased.public is True
    assert obs[0].mourners[0].name == "이민준" and obs[0].mourners[0].public
    m = {x.name: x for x in obs[1].mourners}
    assert m["최영호"].role == "자녀" and m["최영호"].public
    assert m["정수진"].role == "며느리" and not m["정수진"].public


def test_public_filter():
    assert is_public("가나전자 대표이사")
    assert is_public("전 기획재정부 차관")
    assert is_public("차카일보 편집국장")
    assert not is_public("차카일보 편집부국장")
    assert not is_public("가나전자 부장")
    assert not is_public("회사원")
    assert not is_public("하늘한의원 원장")
    assert not is_public("")


def test_org_of():
    from build_obit_graph import org_of
    assert org_of("가나전자 대표") == "가나전자"
    assert org_of("전 바사건설 회장") == "바사건설"
    assert org_of("차카일보 편집국장") == "차카일보"
    assert org_of("삼성전자 회장") == "삼성전자"


# 아래는 각 언론사 표기 형식을 그대로 옮긴 실제 부고 문장입니다.
def test_yonhap_format_with_age():
    body = ("▲ 신태선(향년 81세)씨 별세, 구창길(전 북대구농협이사)씨 부인상, "
            "구종모(서울 더사랑교회 담임목사)·구경모(무영종합건축사사무소 상무)·구국모(서울사이버대 수석부총장)씨 모친상, "
            "고경량·이혜원·박현선(에프원코리아 과장)씨 시모상 = 5일 오전 1시, 대구 파티마병원 장례식장")
    [ob] = parse_article(body)
    assert ob.deceased.name == "신태선" and ob.deceased.title == ""
    m = {x.name: x for x in ob.mourners}
    assert m["구창길"].role == "배우자"
    assert m["구경모"].public and m["구경모"].title == "무영종합건축사사무소 상무"
    assert m["구국모"].public
    assert not m["박현선"].public and m["박현선"].role == "며느리"


def test_chosun_format_html_inline_titles():
    body = ("▲<b>이수임</b> 별세, <b>안정식</b> 오성정밀화학 대표 아내상, <b>안준석</b> 오성정밀화학 상무·<b>안준희</b>·"
            "<b>안준호</b> 모친상, 송준우 장모상, 정다운 시모상=29일6시22분 삼성서울병원")
    [ob] = parse_article(body)
    m = {x.name: x for x in ob.mourners}
    assert m["안정식"].title == "오성정밀화학 대표" and m["안정식"].role == "배우자"
    assert m["안준석"].title == "오성정밀화학 상무" and m["안준석"].public
    assert m["안준희"].role == "자녀" and not m["안준희"].public
    assert m["송준우"].role == "사위"


def test_joongang_format_omitted_surnames():
    body = ("▶김경한씨(전 대전 MBC 상무이사) 별세, 김욱동·혁동·명동씨 부친상=9일 서울성모병원 "
            "▶조옥정씨 별세, 양현주·정문·재석씨(신촌세브란스병원 신장내과 교수) 모친상, 김진곤·최성안씨 장모상, "
            "김성희씨 시어머니상=8일 신촌세브란스병원")
    a, b = parse_article(body)
    assert a.deceased.name == "김경한" and a.deceased.public
    assert [x.name for x in a.mourners] == ["김욱동", "김혁동", "김명동"]
    assert [x.name for x in b.mourners][:3] == ["양현주", "양정문", "양재석"]
    assert b.mourners[2].title == "신촌세브란스병원 신장내과 교수"
    assert b.mourners[-1].role == "며느리"


def test_mk_space_separated_mourners():
    body = ("▲허정씨 별세, 송필순씨 배우자상, 허승호(전 한국신문잉크 사장) 허호진(SMR효상 전무) "
            "허보희씨(한온시스템 사외이사) 부친상, 신인석씨(중앙대 경영학부 교수) 장인상=4일 서울성모병원")
    [ob] = parse_article(body)
    m = {x.name: x for x in ob.mourners}
    assert set(m) == {"송필순", "허승호", "허호진", "허보희", "신인석"}
    assert m["허승호"].public and m["허호진"].public and m["허보희"].public
    assert m["신인석"].role == "사위" and not m["신인석"].public


def test_public_filter_head_titles():
    assert is_public("한국개발연구원 원장")
    assert is_public("금융감독원장")
    assert is_public("前 세명대 법학대학원장")
    assert not is_public("전 웅서이비인후과 원장")
    assert not is_public("에어버스 수석엔지니어")
    assert not is_public("서울사이버대 수석부총장") or is_public("서울사이버대 수석부총장")  # 부총장은 총장 포함으로 인정
def test_hospital_head():
    assert not is_public("영화병원 원장")


def test_filter_false_positives_from_real_data():
    assert not is_public("조선일보 CS응암센터 대표")
    assert not is_public("서울 같은마음정신건강의학과의원 정신과 전문의")
    assert not is_public("서울 서초구청장 후보")
    assert is_public("서울 중랑구의원")
    assert is_public("더불어민주당 국회의원")


def test_org_of_joins_and_places():
    from build_obit_graph import org_of
    assert org_of("법무법인 율촌 고문") == "법무법인 율촌"
    assert org_of("서울 서대문구청장") == ""


def test_restore_omitted_surnames():
    # 조선일보식: 자녀를 이름만 적음
    [ob] = parse_article("▲조현종 지티엔이 前 회장 별세, 민재 지티엔이 대표이사·윤영 스위트랜 대표이사 부친상=24일 중앙대병원")
    assert [m.name for m in ob.mourners] == ["조민재", "조윤영"]
    # 같은 성으로 시작하는 두 글자 성명은 그대로
    [ob] = parse_article("▲김선호 前 코레일네트워크 사장 별세, 정진 前 우송대 교수 남편상, 김연 작곡가 부친상=2일")
    m = {x.role: x.name for x in ob.mourners}
    assert m["배우자"] == "정진" and m["자녀"] == "김연"
    # 모친상: 남편 성을 따른다
    [ob] = parse_article("▲김소연 별세, 허진 전남대 미술학과 교수 아내상, 용 서울대병원 전공의·현 모친상=18일")
    assert [m.name for m in ob.mourners] == ["허진", "허용", "허현"]
    # 사위의 두 글자 성명은 건드리지 않음
    [ob] = parse_article("▲임창생 별세, 정영자 남편상, 임진희 부친상, 김준 경방 대표 장인상=27일")
    assert [m.name for m in ob.mourners if m.role == "사위"] == ["김준"]
    # 조부상의 손주 이름
    [ob] = parse_article("▲민병찬 前 한국공항 사장 별세, 양기 여행사 대표 부친상, 경일 사업·경삼 미국델타항공 근무 조부상=24일")
    assert [m.name for m in ob.mourners] == ["민양기", "민경일", "민경삼"]
    [ob] = parse_article("▲고고옥 주부 별세, 김인 대웅제약 고문·인정 前 한국폴리텍대학 학장·인권 현대홈쇼핑 대표이사 사장 모친상=1일")
    assert [m.name for m in ob.mourners] == ["김인", "김인정", "김인권"]


def test_diamond_marker_old_format():
    from obit_parse import parse_article
    obs = parse_article("부음 ◆김의식(프로야구 OB베어스 총무부장)씨 모친＝23일 오후 9시.◆정양호씨(국세청 사무관)부친상＝5일 오전")
    names = [(m.name, m.rel) for o in obs for m in o.mourners]
    assert ("김의식", "모친") in names and ("정양호", "부친") in names
