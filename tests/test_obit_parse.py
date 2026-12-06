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
