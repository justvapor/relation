# 테스트용 문장은 실제 결혼란, 부음 형식을 본뜬 가상의 인물과 회사입니다.
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from obit_parse import parse_article  # noqa: E402
from wedding_parse import parse_wedding_text  # noqa: E402


def sides(text, column=True):
    [w] = parse_wedding_text(text, column=column)
    f = lambda s: (s.rel, [(p.name, p.title, p.public) for p in s.parents], s.child.name)  # noqa: E731
    return f(w.a), f(w.b)


def test_column_middle_dot_parents():
    a, b = sides("▲홍길동(가나전자 대표)·김영희씨 장남 민수군과 이철수·박미자씨 장녀 수진양= 14일(토) 오후 1시")
    assert a == ("장남", [("홍길동", "가나전자 대표", True), ("김영희", "", False)], "홍민수")
    assert b == ("장녀", [("이철수", "", False), ("박미자", "", False)], "이수진")


def test_column_space_separated_parents_and_child_title():
    a, b = sides("▶최대한(전 다라상공회의소 이사) 정미숙 씨 아들 지원 군, 윤병호 한숙자 씨 딸 수빈 양 = 9일")
    assert a[1][0] == ("최대한", "전 다라상공회의소 이사", False)
    assert a[2] == "최지원" and b[2] == "윤수빈"
    a, b = sides("△오세훈(마바건설 대표)·주정희씨 장남 우진(사아병원 홍보팀)군, 안명식(자차솔루션 대표)·박용희씨의 장녀 소민양. 12월 8일")
    assert a[2] == "오우진" and b[1][0] == ("안명식", "자차솔루션 대표", True)


def test_column_requires_two_sides():
    assert parse_wedding_text("신소형(가나신문 사장)·지혜란 씨 장녀 신은경 양과 전구수 군 = 5월 2일", column=True) == []


def test_archive_article_with_hanja():
    text = ("○…洪吉童(홍길동) 가나정공회장의 장남인 民秀(민수)씨(26)와 李哲洙(이철수) 다라산업부회장의 "
            "장녀인 秀珍(수진)씨(23)가 29일 정동 제일감리교회에서 결혼.")
    a, b = sides(text, column=False)
    assert a == ("장남", [("홍길동", "가나정공회장", True)], "홍민수")
    assert b == ("장녀", [("이철수", "다라산업부회장", True)], "이수진")


def test_archive_glued_name_title():
    text = ("화촉  노갑수대통령의 외아들 재헌군(26)과 가나유량 신명철회장의 맏딸 정화양(22)이 20일 결혼식을 올렸다.")
    a, b = sides(text, column=False)
    assert a == ("외아들", [("노갑수", "대통령", True)], "노재헌")
    assert b == ("맏딸", [("신명철", "가나유량 회장", True)], "신정화")


def test_archive_needs_wedding_word():
    assert parse_wedding_text("홍길동 가나정공회장의 장남인 민수씨와 이철수 다라산업부회장의 장녀인 수진씨가 만났다.") == []


def test_old_obituary_format_without_deceased_name():
    body = ("▲이상태씨(가나통신공사 기획실부장)부친상=30일오후6시 자택서\n"
            "▲문명식씨(국무총리실비서관)·문명호씨(다라물산 상무)부친상=1일\n"
            "▲김수빈씨(마바피혁대표)별세=3일오전2시")
    obs = parse_article(body)
    assert [o.deceased.name for o in obs] == ["", "", "김수빈"]
    assert [(m.name, m.role, m.public) for m in obs[1].mourners] == [("문명식", "자녀", True), ("문명호", "자녀", True)]
