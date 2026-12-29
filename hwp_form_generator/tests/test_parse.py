# -*- coding: utf-8 -*-
"""글 읽기(날짜·시각·기간·담당 부서·개요)가 사람이 쓰는 여러 꼴을 제대로 읽는지."""
import datetime
import itertools
import random
import os
import re
import sys
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from hwpgen import registry, textfmt as T, weekly as W  # noqa: E402
from hwpgen.package import HP, own_text, ptext  # noqa: E402

ROOTS = [os.path.join(ROOT, "forms")]
MON = datetime.date(2026, 12, 28)                       # 해가 바뀌는 주의 월요일(2026. 12. 28. ~ 2027. 1. 3.)


def when(value, base=2026):
    it = {"title": "t", "lines": []}
    W._fill_when(it, value, base)
    return it


class DateInputTests(unittest.TestCase):
    def test_many_ways_to_write_a_date(self):
        d = datetime.date(2026, 11, 9)
        for s in ("2026-11-09", "2026.11.9", "2026. 11. 9.", "2026. 11. 9.(월)", "2026. 11. 9. (월)", "2026. 11. 9 (월요일)", "2026/11/9",
                  "26. 11. 9.", "'26. 11. 9.", "’26. 11. 9.(월)", "2026년 11월 9일", "2026년 11월 9일(월)", "20261109", "261109",
                  "11. 9.", "11.9", "11/9", "11월 9일", "11월 9일(월)", " 11. 9.(월) "):
            self.assertEqual(T.parse_date(s, datetime.date(2026, 11, 1)), d, s)
        for s in ("", "bad", "2026-13-45", "11. 31.", "2026. 11. 9. 10:00", "13", "2026"):
            with self.assertRaises(ValueError, msg=s):
                T.parse_date(s, datetime.date(2026, 11, 1))

    def test_date_without_year_takes_nearest_year(self):
        self.assertEqual(T.parse_date("1. 5.", datetime.date(2026, 12, 29)), datetime.date(2027, 1, 5))
        self.assertEqual(T.parse_date("12. 30.", datetime.date(2027, 1, 3)), datetime.date(2026, 12, 30))
        self.assertEqual(T.parse_date("6. 1.", datetime.date(2026, 11, 1)), datetime.date(2026, 6, 1))
        self.assertEqual(T.parse_date("2. 29.", datetime.date(2027, 12, 1)), datetime.date(2028, 2, 29))

    def test_cover_period_has_year_when_it_changes(self):
        self.assertEqual(T.fmt_range_short(datetime.date(2026, 11, 9), datetime.date(2026, 11, 15)), "26. 11. 9. ~ 11. 15.")
        self.assertEqual(T.fmt_range_short(MON, datetime.date(2027, 1, 3)), "26. 12. 28. ~ 27. 1. 3.")


class TimeInputTests(unittest.TestCase):
    def test_times(self):
        for s, want in (("10:00", ("10:00", "")), ("9:30", ("09:30", "")), ("14시 30분", ("14:30", "")), ("14시", ("14:00", "")),
                        ("오후 2시", ("14:00", "")), ("오후 2시 30분", ("14:30", "")), ("오후 2시 반", ("14:30", "")), ("오전 10시 ~ 12시", ("10:00", "12:00")),
                        ("오후 2시~4시", ("14:00", "16:00")), ("오전 11시 ~ 오후 1시", ("11:00", "13:00")), ("오전 11시~1시", ("11:00", "13:00")),
                        ("낮 12시", ("12:00", "")), ("저녁 7시", ("19:00", "")), ("14:00~16:00", ("14:00", "16:00")), ("14:00 - 16:00", ("14:00", "16:00")),
                        ("오후 2:00 ~ 4:00", ("14:00", "16:00")), ("10시부터 12시까지", ("10:00", "12:00")), ("14 : 00", ("14:00", "")),
                        ("", ("", "")), ("미정", ("", "")), ("14시간", ("", "")), ("3:1", ("", "")), ("1:100", ("", "")), ("25:00", ("", ""))):
            self.assertEqual(T.read_times(s), want, s)

    def test_when_line_reads_korean_times(self):
        for s, want in (("2026. 11. 14.(토) 14시 30분", ("14:30", None)), ("2026. 11. 14.(토) 오후 2시", ("14:00", None)),
                        ("2026. 11. 14.(토) 오전 10시 ~ 12시", ("10:00", "12:00")), ("2026. 11. 14.(토) 14시", ("14:00", None)),
                        ("2026년 11월 14일(토) 오후 2시 / 시청", ("14:00", None))):
            it = when(s)
            self.assertEqual((it.get("date"), it.get("time"), it.get("end_time")), ("2026-11-14",) + want, s)

    def test_plan_and_schedule_are_sorted_by_real_time(self):
        items = [{"title": "나중", "date": "2026-11-10", "time": "10:00"}, {"title": "먼저", "date": "2026-11-10", "time": "9:30"},
                 {"title": "오후", "date": "2026-11-10", "time": "오후 2시"}, {"title": "시각 없음", "date": "2026-11-10"}]
        f = registry.load_form("weekly_plan", ROOTS)
        txt = ptext(f.render({"org": "국", "items": items}).section(0))
        self.assertEqual(sorted(("먼저", "나중", "오후 ", "시각 없음"), key=txt.index), ["먼저", "나중", "오후 ", "시각 없음"])
        self.assertIn("2026. 11. 10.(화) 09:30", txt)
        self.assertIn("2026. 11. 10.(화) 14:00", txt)
        self.assertEqual([(e["title"], e["time"]) for e in W.extract_events(items)],
                         [("먼저", "09:30"), ("나중", "10:00"), ("오후", "14:00"), ("시각 없음", "")])


class PeriodTests(unittest.TestCase):
    def test_slash_dates_are_not_taken_for_place(self):
        it = when("11/14(토)~11/16(월) 10:00")
        self.assertEqual((it["date"], it.get("end_date"), it.get("time"), it.get("place_from_when")), ("2026-11-14", "2026-11-16", "10:00", None))
        it = when("11/14(토) 10:00 / 예술의전당")
        self.assertEqual((it["date"], it.get("end_date"), it.get("time"), it.get("place_from_when")), ("2026-11-14", None, "10:00", "예술의전당"))
        it = when("11/14(토) ~ 11/16(월) / 예술의전당 1/2층")
        self.assertEqual((it.get("end_date"), it.get("place_from_when")), ("2026-11-16", "예술의전당 1/2층"))

    def test_two_digit_year_and_dot_forms(self):
        it = when("26. 11. 9.(월) 10:00 ~ 12:00")
        self.assertEqual((it["date"], it["time"], it["end_time"]), ("2026-11-09", "10:00", "12:00"))
        it = when("11. 7. 10:00")
        self.assertEqual((it["date"], it["time"], it.get("end_date")), ("2026-11-07", "10:00", None))
        it = when("11. 7. ~ 8. 10:00")
        self.assertEqual((it["date"], it["end_date"], it["time"]), ("2026-11-07", "2026-11-08", "10:00"))
        it = when("11. 7.(토) ~ 8.(일)")
        self.assertEqual(it["end_date"], "2026-11-08")

    def test_plan_keeps_the_end_of_a_period(self):
        """기간 일정은 주간업무계획에도 끝나는 날이 나와야 한다"""
        it = when("2026. 11. 14.(토) ~ 11. 16.(월) 10:00 ~ 18:00")
        self.assertEqual(W.when_text(it), "2026. 11. 14.(토) ~ 11. 16.(월) 10:00 ~ 18:00")
        it = when("2026. 11. 14.(토) 10:00 ~ 11. 16.(월) 18:00")
        self.assertEqual(W.when_text(it), "2026. 11. 14.(토) 10:00 ~ 11. 16.(월) 18:00")
        it = when("12. 30.(수) ~ 1. 3.(일)", MON)
        self.assertEqual((it["date"], it["end_date"]), ("2026-12-30", "2027-01-03"))
        self.assertEqual(W.when_text(it), "2026. 12. 30.(수) ~ 2027. 1. 3.(일)")

    def test_words_after_the_time_are_not_lost(self):
        it = when("2026. 11. 14.(토) 10:00 예정")
        self.assertEqual(dict(W.item_lines(it))["일시"], "2026. 11. 14.(토) 10:00 예정")
        it = when("11. 14.(토), 11. 21.(토) 10:00")                     # 날짜가 여럿이면 적은 그대로
        self.assertEqual(dict(W.item_lines(it))["일시"], "11. 14.(토), 11. 21.(토) 10:00")
        self.assertEqual((it["date"], it["time"]), ("2026-11-14", "10:00"))

    def test_invalid_dates_do_not_raise(self):
        for v in ("2026. 13. 45. 10:00", "2. 30.(월)", "99. 99.", "추후 공지"):
            it = when(v)
            self.assertIsNone(it.get("date"), v)
            self.assertIn(("일시", v), it["lines"])


class YearBoundaryTests(unittest.TestCase):
    TEXT = ("1 종무식 (문화유산과 홍길동 5708)\n◦ 일시 : 12. 31.(목) 17:00\n◦ 장소 : 시청\n"
            "2 해맞이 행사 (문화유산과 김철수 5709)\n◦ 일시 : 1. 1.(금) 07:00\n◦ 장소 : 미륵산\n"
            "3 기획전\n◦ 기간 : 12. 30. ~ 1. 3.\n")

    def _check(self, its):
        self.assertEqual([(i["title"], i["date"], i.get("end_date")) for i in its],
                         [("종무식", "2026-12-31", None), ("해맞이 행사", "2027-01-01", None), ("기획전", "2026-12-30", "2027-01-03")])
        ev = W.extract_events(its)
        sun = MON + datetime.timedelta(days=6)
        self.assertEqual(len([e for e in ev if MON <= W.safe_date(e["date"]) <= sun]), 3)

    def test_january_events_in_the_last_week_of_december(self):
        self._check(W.parse_plan_lines(self.TEXT.split("\n"), MON))
        self._check(W.parse_rough_plan(self.TEXT, "", "", "", MON))

    def test_year_does_not_leak_between_calls(self):
        """앞서 읽은 다른 해가 다음 읽기에 남지 않는다"""
        W.parse_plan_lines(["1 가 행사", "◦ 일시 : 11. 9."], 2023)
        self._check(W.parse_rough_plan(self.TEXT, "", "", "", MON))
        self.assertEqual(W.parse_rough_plan("1 가 행사\n◦ 일시 : 11. 9.\n◦ 장소 : 시청", "", "", "", 2026)[0]["date"], "2026-11-09")

    def test_december_events_in_the_first_week_of_january(self):
        its = W.parse_plan_lines(["1 전시", "◦ 기간 : 12. 30.(수) ~ 1. 5.(화)"], datetime.date(2027, 1, 4))
        self.assertEqual((its[0]["date"], its[0]["end_date"]), ("2026-12-30", "2027-01-05"))


class DeptInTitleTests(unittest.TestCase):
    def test_only_departments_move_to_dept_column(self):
        for tail, dept in (("문화유산과", "문화유산과"), ("문화유산과 홍길동 5708", "문화유산과"), ("관광팀", "관광팀"), ("보건소 김철수", "보건소"),
                           ("농업기술센터", "농업기술센터"), ("상설팀", "상설팀"), ("여성가족과", "여성가족과"), ("환경과", "환경과"), ("교통과", "교통과"),
                           ("여성과", "여성과"), ("안전과", "안전과"), ("민원봉사과", "민원봉사과"), ("홍보담당관", "홍보담당관"), ("감사위원회 이영희", "감사위원회"),
                           ("문화유산과 문화재활용계 홍길동", "문화유산과"), ("문화유산과·관광과", "문화유산과·관광과"), ("상하수도사업단", "상하수도사업단"),
                           ("왕도역사관 홍길동 5708", "왕도역사관"), ("예술의전당 홍길동", "예술의전당"), ("자치행정과 이 순신 1234", "자치행정과"),
                           ("도시재생과 외 3개 부서", "도시재생과 외"), ("문화재과, 관광과", "문화재과·관광과")):
            self.assertEqual(W._split_title_dept("백제 야행 (%s)" % tail), ("백제 야행", dept), tail)

    def test_other_parentheses_stay_in_the_title(self):
        for tail in ("1단계", "2차 보고회 결과", "중국", "명단", "4단계 3차분", "전국", "결과", "5개소", "12개소", "효과", "성과", "지붕 및 기단", "4개국",
                     "추진단계", "실시설계", "참석명단", "특별회계", "기대효과", "모현동 주민센터", "실내체육관", "시청 대회의실", "12개팀", "대표단", "중고장터"):
            title = "왕궁리 유적 정비 (%s)" % tail
            self.assertEqual(W._split_title_dept(title), (title, ""), tail)
            its = W.parse_plan_lines(["\U000f02ce " + title, "◦ 일시 : 2026. 11. 9."], 2026)
            self.assertEqual((its[0]["title"], its[0]["dept"]), (title, ""), tail)

    def test_header_line_keeps_who(self):
        its = W.parse_plan_lines(["\U000f02ce 패밀리마켓(중고장터) 시즌5 (문화유산과 홍길동 5802)", "◦ 일시 : 2026. 11. 9."], 2026)
        self.assertEqual([its[0][k] for k in ("title", "dept", "staff", "phone")], ["패밀리마켓(중고장터) 시즌5", "문화유산과", "홍길동", "5802"])


class TitleNumberTests(unittest.TestCase):
    def test_titles_that_start_with_a_number(self):
        for t in ("3.1절 기념행사", "5.18 민주화운동 기념식", "8.15 광복절 경축식", "2026 익산 방문의 해 선포식", "100인 토론회"):
            its = W.parse_rough_plan(t + "\n시민의 날 행사", "과", "", "", 2026)
            self.assertEqual([i["title"] for i in its], [t, "시민의 날 행사"], t)
        its = W.parse_rough_plan("3.1절 기념행사\n일시 2026. 3. 1. 10:00\n장소 시청", "과", "", "", 2026)
        self.assertEqual([(i["title"], i["date"]) for i in its], [("3.1절 기념행사", "2026-03-01")])
        its = W.parse_rough_plan("1. 시민 축제\n2) 음악회\n◦ 간담회", "과", "", "", 2026)
        self.assertEqual([i["title"] for i in its], ["시민 축제", "음악회", "간담회"])


class OneLineTests(unittest.TestCase):
    def test_date_title_and_place_on_one_line(self):
        its = W.parse_rough_plan("1월 1일(금) 07:00 해맞이 행사 / 미륵산\n신년 하례식 12. 30. 10:00 시청\n3/4분기 보고회\n10-20대 청년 간담회\n8.15 광복절 경축식", "과", "", "", MON)
        self.assertEqual([(i["title"], i.get("date"), i.get("time"), i.get("place", "")) for i in its],
                         [("해맞이 행사", "2027-01-01", "07:00", "미륵산"), ("신년 하례식", "2026-12-30", "10:00", "시청"), ("3/4분기 보고회", None, None, ""),
                          ("10-20대 청년 간담회", None, None, ""), ("8.15 광복절 경축식", None, None, "")])

    def test_title_then_date_and_place(self):
        its = W.parse_rough_plan("해넘이\n12.31~1.1 / 웅포\n\n시간 여행 축제\n일시: 12/30 14시\n장소: 고도리", "과", "", "", MON)
        self.assertEqual([(i["title"], i["date"], i.get("end_date"), i["place"]) for i in its],
                         [("해넘이", "2026-12-31", "2027-01-01", "웅포"), ("시간 여행 축제", "2026-12-30", None, "고도리")])


class AttendanceTests(unittest.TestCase):
    def test_market_is_not_the_mayor(self):
        for v, want in (("전통시장 상인회 30명", ("", "")), ("시장 상인", ("", "")), ("도시장식 관계자", ("", "")), ("북부시장 상인", ("", "")),
                        ("중앙시장, 매일시장 상인", ("", "")), ("문화원 사무국장 등", ("", "")),
                        ("시장님, 국장님", ("참석", "시장 참석")), ("부시장님 외", ("", "부시장 참석")), ("익산시장, 시의장", ("", "시장 참석")),
                        ("시장, 부시장, 국장", ("참석", "시장, 부시장 참석")), ("시장 및 시민 100명", ("", "시장 참석")), ("문화교육국장", ("참석", ""))):
            self.assertEqual(W._attendance({"lines": [("참석", v)]}), want, v)


class OutlineTests(unittest.TestCase):
    def test_clock_time_is_not_a_label(self):
        for s in ("14:00 ~ 15:00 개회식", "14:00 개회식", "비율 3:1 로 배분", "(12:30) 점심", "(사)한국예총 익산지회 주최", "(재)익산문화관광재단", "(11. 4.) 현장 점검"):
            self.assertEqual(T.parse_outline("◦ " + s), [("item1", s)], s)
        self.assertEqual(T.parse_outline("▸ 14:00 개회식"), [("item2", "14:00 개회식")])
        self.assertEqual(T.parse_outline("◦ 일시:14:00"), [("kv", "일시", "14:00")])
        self.assertEqual(T.parse_outline("◦ (일시) 2026. 11. 9."), [("kv", "일시", "2026. 11. 9.")])

    def test_empty_table_rows_and_cells_stay(self):
        self.assertEqual(T.parse_outline("| 가 | 나 | 다 |\n| | | |\n| | | |"), [("table", [["가", "나", "다"], ["", "", ""], ["", "", ""]])])
        self.assertEqual(T.parse_outline("||가|나|"), [("table", [["", "가", "나"]])])
        self.assertEqual(T.parse_outline("| 가 | 나 |\n|---|:-:|\n| 1 | 2 |"), [("table", [["가", "나"], ["1", "2"]])])

    def test_normalize_does_not_eat_dates(self):
        n = T.normalize_outline
        self.assertEqual(n("2026. 11. 4.(수) 13:00"), "◦ 2026. 11. 4.(수) 13:00")
        self.assertEqual(n("11. 4.(수) 13:00 시청"), "◦ 11. 4.(수) 13:00 시청")
        self.assertEqual(n("1. 사업개요\n2.추진계획\n3. 2026년 계획"), "□ 사업개요\n□ 추진계획\n□ 2026년 계획")
        self.assertEqual(n("1.5배 증가\n10. 5% 증가"), "◦ 1.5배 증가\n□ 5% 증가")
        self.assertEqual(n("가 나\n\t세부 글"), "◦ 가 나\n▸ 세부 글")


class ImportFromDocumentTests(unittest.TestCase):
    """계획과 주요일정 표가 한 문서에 있어도 표 칸 글('문화유산과', '(화)', '~ 11. 14.(토)')이 일정으로 섞이지 않는다"""
    MON = datetime.date(2026, 11, 9)
    TITLES = ["제석사 특별전 개막식", "가을 음악회", "문화재 점검"]

    @classmethod
    def setUpClass(cls):
        items = [
            {"title": "제석사 특별전 개막식", "dept": "문화유산과", "staff": "홍길동", "phone": "5708", "date": "2026-11-09", "time": "10:00",
             "place": "국립익산박물관", "extra": "주최: 익산시"},
            {"title": "가을 음악회", "dept": "문화관광산업과", "staff": "김하나", "phone": "5711", "date": "2026-11-11", "time": "19:00", "place": "예술의전당"},
            {"title": "문화재 점검", "dept": "문화유산과", "staff": "홍길동", "phone": "5708", "date": "2026-11-12", "end_date": "2026-11-14", "place": "관내 일원"}]
        cls.plan = lambda s, org="문화교육국": registry.load_form("weekly_plan", ROOTS).render({"org": org, "items": [dict(i) for i in items]})
        cls.sched = lambda s, org="문화교육국": registry.load_form("weekly_schedule", ROOTS).render(
            {"org": org, "start": "2026-11-09", "events": W.extract_events(items)})

    def whole(self, *pkgs):
        """한글이 돌려주는 전체 글(표 칸마다 한 줄) / 본문만 훑은 글"""
        every, body = [], []
        for pkg in pkgs:
            sec = pkg.section(0)
            in_tbl = {q for t in sec.iter(HP + "tbl") for q in t.iter(HP + "p")}
            for p in sec.iter(HP + "p"):
                t = W.own_text(p)
                every.append(t)
                if p not in in_tbl:
                    body.append(t)
        return "\r\n".join(body), "\r\n".join(every)

    def check(self, items, titles=None):
        self.assertEqual([i["title"] for i in items], titles or self.TITLES)
        self.assertEqual([i.get("place") for i in items[:3]], ["국립익산박물관", "예술의전당", "관내 일원"])
        for i in items:
            for _k, v in i["lines"]:
                self.assertTrue(v, i)
                self.assertNotIn("주요일정", v)

    def test_file_with_schedule_table(self):
        plan, sched = self.plan(), self.sched()
        for p in list(sched.section(0).findall(HP + "p")):
            plan.section(0).append(p)
        lines = W.plan_text_lines(plan)
        self.assertIn("문화교육국", lines)                                    # 표 안의 국 이름표는 남는다
        self.assertNotIn("(화)", lines)
        items, others = W.read_plan(lines, "문화교육국", self.MON)
        self.assertEqual(others, [])
        self.check(items)

    def test_open_document_with_schedule_table(self):
        body, whole = self.whole(self.plan(), self.sched())
        self.assertNotIn("문화교육국\r\n", body)                              # 본문만 훑으면 국 이름표가 없다
        self.check(W.read_plan(W.doc_lines(body, whole, "문화교육국"), "문화교육국", self.MON)[0])

    def test_open_document_takes_our_bureau(self):
        one = registry.load_form("weekly_plan", ROOTS)
        other = one.render({"org": "복지국", "items": [{"title": "복지 행사", "dept": "복지정책과", "staff": "가나다", "phone": "1", "date": "2026-11-10"}]})
        last = one.render({"org": "건설국", "items": [{"title": "도로 점검", "dept": "도로과", "staff": "라마바", "phone": "2", "date": "2026-11-10"}]})
        body, whole = self.whole(other, self.sched("복지국"), self.plan(), self.sched(), last)
        lines = W.doc_lines(body, whole, "문화교육국")
        self.check(W.read_plan(lines, "문화교육국", self.MON)[0])
        items, others = W.read_plan(lines, "녹색도시환경국", self.MON)
        self.assertEqual((items, others), ([], ["복지국", "문화교육국", "건설국"]))
        self.assertEqual(len(W.read_plan(lines, "녹색도시환경국", self.MON, every=True)[0]), 5)

    def test_text_read_two_ways_may_differ_a_little(self):
        """기호·빈칸이 다르게 읽혀도(전체 글에서는 ❶·◦ 가 '?' 로 바뀌기도 한다) 이름표 자리를 찾는다"""
        body, whole = self.whole(self.plan("복지국"), self.plan())
        whole = "".join("?" if ord(c) > 0xF0000 or c == "◦" else c for c in whole).replace("일    시", "일 시")
        items = W.read_plan(W.doc_lines(body, whole, "문화교육국"), "문화교육국", self.MON)[0]
        self.check(items)
        self.assertEqual(items[0]["dept"], "문화유산과")

    def test_only_one_reading_works(self):
        body, whole = self.whole(self.plan(), self.sched())
        self.assertEqual([i["title"] for i in W.read_plan(W.doc_lines(body, "", "문화교육국"), "문화교육국", self.MON)[0]], self.TITLES)
        self.check(W.read_plan(W.doc_lines("", whole, "문화교육국"), "문화교육국", self.MON)[0])       # 표 머리 칸의 '장소' · '비고' 도 줄로 붙지 않는다

    def test_items_written_inside_a_table_box(self):
        """항목을 표 상자 안에 쓴 문서: 본문에는 글이 없으니 전체 글로 읽는다"""
        whole = "문화교육국\r\n1. 가을 음악회 (문화유산과 홍길동 5708)\r\n◦ 일시 : 2026. 11. 10.(화) 14:00\r\n◦ 장소 : 시청\r\n"
        for body in ("", "\r\n\r\n", "작성 : 문화유산과\r\n"):
            items = W.read_plan(W.doc_lines(body, whole, "문화교육국"), "문화교육국", self.MON)[0]
            self.assertEqual([(i["title"], i["place"]) for i in items], [("가을 음악회", "시청")], body)

    def test_document_titles_are_not_items(self):
        keep = ["1. 가을 음악회 일정", "업무계획 보고회", "2026년 관광 마케팅 추진계획", "일시 : 2026. 11. 9.", "(11. 9. ~ 11. 15.)", "가을 여행 주간 일정 안내"]
        drop = ["주간업무계획", "주 간 업 무 계 획", "문화교육국 주간 주요일정", "문화유산과 주간업무계획", "【2026. 11. 9.(월) ~ 11. 15.(일)】", "순 서", "ㅍ", "……"]
        self.assertEqual(W.clean_plan_lines(keep + drop), keep)

    def test_who_line_belongs_to_the_item(self):
        """제목 아래에 따로 적은 '문화유산과 홍길동 5708' 은 내용이 아니라 담당 / 떨어져 있는 부서 이름은 그 아래 항목들의 부서"""
        r = W.parse_rough_plan("가을 음악회\n문화유산과 홍길동 5708\n11. 10. 14:00\n시청", year=self.MON)
        self.assertEqual([(i["title"], i["dept"], i["staff"], i["phone"], i["date"], i["place"], i["lines"]) for i in r],
                         [("가을 음악회", "문화유산과", "홍길동", "5708", "2026-11-10", "시청", [])])
        r = W.parse_rough_plan("문화유산과\n\n가을 음악회\n일시 11. 10. 14:00\n장소 시청\n\n문화재 점검\n일시 11. 12.\n\n관광과\n\n축제\n일시 11. 13.", year=self.MON)
        self.assertEqual([(i["title"], i["dept"]) for i in r], [("가을 음악회", "문화유산과"), ("문화재 점검", "문화유산과"), ("축제", "관광과")])
        r = W.parse_rough_plan("관광 캠페인\n일시 11. 10. 14:00\n관광과 협조\n장소 시청", year=self.MON)
        self.assertEqual((r[0]["dept"], r[0]["place"]), ("", "시청"))
        self.assertIn("관광과 협조", str(r[0]))


class OtherStyleTests(unittest.TestCase):
    """다른 서식으로 쓴 글을 보고 양식의 □ ◦ ▸ - 단계로"""

    def check(self, src, want):
        self.assertEqual(T.normalize_outline(src).split("\n"), want.split("\n"))

    def test_official_numbers_become_levels(self):
        self.check("1. 추진 배경\n  가. 지역 먹거리 홍보\n  나. 시민 화합\n2. 사업 개요\n  가. 기간: 2027. 1. 7.(목) ~ 1. 9.(토)\n  나. 내용\n    1) 먹거리 부스\n    2) 체험 부스\n"
                   "      가) 공예\n      나) 놀이\n3. 향후 계획",
                   "□ 추진 배경\n◦ 지역 먹거리 홍보\n◦ 시민 화합\n□ 사업 개요\n◦ 기간: 2027. 1. 7.(목) ~ 1. 9.(토)\n◦ 내용\n▸ 먹거리 부스\n▸ 체험 부스\n- 공예\n- 놀이\n□ 향후 계획")
        self.check("1. 추진 배경\n1) 먹거리 홍보\n - 세부\n2) 시민 화합\n2. 예산", "□ 추진 배경\n◦ 먹거리 홍보\n- 세부\n◦ 시민 화합\n□ 예산")
        self.check("Ⅰ. 추진배경\n 1. 홍보\n  가. 신문\nⅡ. 추진계획\n ❍ 일시 : 1. 7.", "□ 추진배경\n◦ 홍보\n▸ 신문\n□ 추진계획\n◦ 일시 : 1. 7.")
        self.check("가. 배경\n 1) 홍보\n나. 계획", "□ 배경\n◦ 홍보\n□ 계획")
        self.check("가. 홍보\n나. 접수", "◦ 홍보\n◦ 접수")

    def test_numbers_under_marks(self):
        self.check("□ 추진 계획\n1. 홍보: 1. 4.(월)\n2. 접수\n□ 예산\n1. 총액 3,000만원", "□ 추진 계획\n◦ 홍보: 1. 4.(월)\n◦ 접수\n□ 예산\n◦ 총액 3,000만원")
        self.check("□ 안내\n ○ 참여 방법\n   1) 신청서 작성\n   2) 이메일 제출\n ○ 문의", "□ 안내\n◦ 참여 방법\n▸ 1) 신청서 작성\n▸ 2) 이메일 제출\n◦ 문의")     # 순서를 매긴 번호는 남긴다
        self.check("1. 안내\n ○ 참여 방법\n   1. 신청서 작성\n   2. 이메일 제출\n2. 예산", "□ 안내\n◦ 참여 방법\n▸ 1. 신청서 작성\n▸ 2. 이메일 제출\n□ 예산")

    def test_dash_and_dot(self):
        self.check("□ 배경\n ○ 홍보\n   - 세부\n     · 더 아래\n ○ 화합", "□ 배경\n◦ 홍보\n▸ 세부\n- 더 아래\n◦ 화합")
        self.check("□ 배경\n ○ 홍보\n   - 세부\n ○ 화합\n   · 점", "□ 배경\n◦ 홍보\n- 세부\n◦ 화합\n▸ 점")

    def test_table_lines_stay(self):
        self.check("□ 예산\n| 구분 | 금액 |\n| 부스 | 3,000만원 |\n구분\t금액\n○ 문의", "□ 예산\n| 구분 | 금액 |\n| 부스 | 3,000만원 |\n| 구분 | 금액 |\n◦ 문의")

    def test_empty_marks_stay(self):
        self.check("□ 추진 방향\n- \n-\n○ ", "□ 추진 방향\n- \n- \n◦ ")

    def test_headings_without_marks(self):
        """행사·사업 보고의 큰 제목 앞 □ 는 도형이라 글로 읽으면 사라진다 / 기호 없이 쓴 큰 제목"""
        src = " 사업개요\n ◦ 사업기간 : 2027. 1. 7.(목)\n    ▸세부\n      -더 아래\n 향후 계획\n ◦ 홍보"
        self.check(src, "□ 사업개요\n◦ 사업기간 : 2027. 1. 7.(목)\n▸ 세부\n- 더 아래\n□ 향후 계획\n◦ 홍보")
        self.assertEqual(T.split_title(src), ("", src))                                         # 첫 큰 제목을 보고서 제목으로 떼어 가지 않는다
        self.assertEqual(T.split_title("사업개요\n◦ 일시: 1. 7.")[0], "")
        self.assertEqual(T.split_title("Ⅰ. 추진배경\n1. 홍보")[0], "")
        self.assertEqual(T.split_title("가을 축제 추진계획\n○ 일시: 1. 7.\n○ 장소: 시청")[0], "가을 축제 추진계획")
        self.assertEqual(T.split_title("가을 축제 추진계획\n\n○ 일시: 1. 7.\n추진배경\n○ 홍보")[0], "가을 축제 추진계획")
        self.assertEqual(T.split_title("\U000f02ea 익산 고도보존\n사업개요\n  ◦ 홍보"), ("익산 고도보존", "사업개요\n  ◦ 홍보"))
        self.check("□ 배경\n먹거리 안내\n○ 홍보", "□ 배경\n◦ 먹거리 안내\n◦ 홍보")                      # □ 로 나눈 글의 맨 줄은 큰 제목이 아니다
        self.check("시민 화합을 위해 추진한다.\n○ 일시: 1. 7.", "◦ 시민 화합을 위해 추진한다.\n◦ 일시: 1. 7.")

    def test_a_report_moves_to_another_form_as_it_is(self):
        """보고 양식에 쓴 글을 문서에서 다시 읽으면 제목·단계가 그대로다"""
        def inner(el):
            for x in el:
                if x.tag == HP + "subList":
                    yield x
                else:
                    yield from inner(x)

        def lines(p):
            t = own_text(p)
            subs = [q for run in p.findall(HP + "run") for x in run for q in ([x] if x.tag == HP + "subList" else inner(x))]
            return ([t] if t.strip() or not subs else []) + [y for sub in subs for q in sub.findall(HP + "p") for y in lines(q)]
        body = "□ 추진 배경\n◦ 지역 먹거리 홍보\n▸ 신문·방송 안내\n- 1월 둘째 주\n◦ 시민 화합\n□ 식순\n□ 향후 계획\n◦ 결과 보고"
        for fid in ("report_event", "report_project", "report_mayor"):
            f = registry.load_form(fid, ROOTS)
            pkg = f.render({"title": "가을 축제 추진계획", "dept": "문화유산과", "team": "문화계", "date": "2027. 1. 7.", "head": "김하나", "lead": "이둘", "staff": "박셋"}, body)
            got, rest = T.extract_report("\r\n".join(y for p in pkg.section(0).findall(HP + "p") for y in lines(p)))
            self.assertEqual((got["title"], got["dept"], got["staff"]), ("가을 축제 추진계획", "문화유산과", "박셋"), fid)
            self.assertEqual([x for x in T.normalize_outline(rest).split("\n") if x], body.split("\n"), fid)

    def test_dates_and_names_are_not_numbers(self):
        self.check("1. 7.(목) 개회식\n1. 9.(토) 폐회식\n1.5배 확대\n(사)한국예총\n가.나.다 순", "◦ 1. 7.(목) 개회식\n◦ 1. 9.(토) 폐회식\n◦ 1.5배 확대\n◦ (사)한국예총\n◦ 가.나.다 순")
        self.check("1. 2027년 사업\n2. 3.1절 행사\n3. 8.15 광복절", "□ 2027년 사업\n□ 3.1절 행사\n□ 8.15 광복절")


class NothingIsLostTests(unittest.TestCase):
    """적은 일정·날짜·내용이 말없이 사라지거나 다른 뜻으로 바뀌지 않는다"""
    MON = datetime.date(2027, 1, 4)
    ME = ("문화유산과", "홍길동", "5708")

    def both(self, text):
        """문서에서 가져올 때와 글을 선택해 바꿀 때 — 두 길로 읽은 결과"""
        return W.read_plan(text.split("\n"), "문화교육국", self.MON)[0], W.parse_rough_plan(text, *self.ME, self.MON)

    def events(self, its):
        return [(e["date"][5:], e["time"], e["title"], e["place"], e["dept"], e["note"]) for e in W.extract_events(its)]

    def test_titles_with_and_without_numbers(self):
        for sep in ("", "\n"):
            for its in self.both("1. 석탑 점검\n - 점검기간 : 2027. 1. 5.(화) ~ 1. 8.(금)\n - 장소 : 미륵사지\n" + sep +
                                 "주민설명회(관광과)\n일시 1. 6.(수) 14:00\n장소 금마면\n" + sep + "❸ 특별전 개막식\n ◦ 일시 : 1. 9.(토) 10:30\n ◦ 장소 : 박물관"):
                self.assertEqual([(i["title"], i["date"], i["place"], i["lines"]) for i in its],
                                 [("석탑 점검", "2027-01-05", "미륵사지", []), ("주민설명회", "2027-01-06", "금마면", []), ("특별전 개막식", "2027-01-09", "박물관", [])])
                self.assertEqual((its[1]["dept"], its[1]["staff"], its[1]["phone"]), ("관광과", "", ""))
        for its in self.both("자료 정리\n ◦ 일시 : 1. 5.(화)\n1. 가을 축제\n ◦ 일시 : 1. 6.(수)\n ◦ 장소 : 시청\n기록 점검\n ◦ 장소 : 기록관"):
            self.assertEqual([(i["title"], i.get("place") or "") for i in its], [("자료 정리", ""), ("가을 축제", "시청"), ("기록 점검", "기록관")])

    def test_department_line_above_the_titles(self):
        """'문화유산과' 만 적은 줄은 그 아래 제목들의 과 / 국 이름표·보고 머리글은 일정이 아니다"""
        t = "문화교육국\n보고자 홍길동\n\n문화유산과\n❶ 석탑 점검\n◦ 일시 : 1. 5.(화)\n◦ 장소 : 미륵사지\n❷ 설명회 (도로과 김하나 5711)\n◦ 일시 : 1. 6.(수)\n\n관광과\n❶ 축제\n◦ 일시 : 1. 7.(목)"
        for its in self.both(t):
            self.assertEqual([(i["title"], i["dept"]) for i in its], [("석탑 점검", "문화유산과"), ("설명회", "도로과"), ("축제", "관광과")])
        for its in self.both("❶ 축제\n관광과 김철수 5709\n◦ 일시 : 1. 7.(목)\n◦ 장소 : 시청"):
            self.assertEqual((its[0]["dept"], its[0]["staff"], its[0]["phone"]), ("관광과", "김철수", "5709"))

    def test_sub_lines_and_continued_lines(self):
        for its in self.both("1. 가을 축제\n ◦ 일시 : 1. 5.(화) 10:00\n     ※ 우천 시 1. 6.(수)\n ◦ 장소 : 금마면 행정복지센터\n        2층 회의실\n"
                             " ◦ 내용 : 부스 운영과\n        공연\n   - 먹거리 부스 10개\n   - 신청방법 : 온라인"):
            self.assertEqual((len(its), its[0]["date"], its[0]["place"]), (1, "2027-01-05", "금마면 행정복지센터 2층 회의실"))
            self.assertEqual(its[0]["lines"], [("내용", "※ 우천 시 1. 6.(수)"), ("내용", "부스 운영과 공연"), ("내용", "먹거리 부스 10개"), ("신청방법", "온라인")])

    def test_official_numbering(self):
        """공문서 항목 번호: 1. → 가. → 1)"""
        for its in self.both("1. 가을 축제\n  가. 일시 : 2027. 1. 7.(목) 14:00\n  나. 장소 : 시청\n  다. 내용\n    1) 먹거리 부스 운영\n    2) 체험 부스 운영\n"
                             "2. 겨울 축제\n  가. 일  시: 1. 8.(금) 14:00\n  나. 장  소: 도서관\n  다. 온라인 접수"):
            self.assertEqual([(i["title"], i["date"], i["time"], i["place"]) for i in its],
                             [("가을 축제", "2027-01-07", "14:00", "시청"), ("겨울 축제", "2027-01-08", "14:00", "도서관")])
            self.assertEqual(its[0]["lines"], [("내용", "1) 먹거리 부스 운영"), ("내용", "2) 체험 부스 운영")])
            self.assertEqual(its[1]["lines"], [("내용", "다. 온라인 접수")])

    def test_numbers_inside_the_content(self):
        for its in self.both("❶ 가을 축제(관광과)\n◦ 일시 : 1. 7.(목) 14:00\n◦ 내용\n① 개회식\n② 축하 공연\n◦ 장소 : 시청\n❷ 겨울 축제(관광과)\n◦ 일시 : 1. 8.(금) 14:00\n◦ 장소 : 시청"):
            self.assertEqual([(i["title"], i["place"]) for i in its], [("가을 축제", "시청"), ("겨울 축제", "시청")])
            self.assertEqual(its[0]["lines"], [("내용", "① 개회식"), ("내용", "② 축하 공연")])
        for its in self.both("❶ 축제\n◦ 일시 : 1. 7.(목)\n◦ 장소 : 시청\n1. 점검\n◦ 일시 : 1. 8.(금)\n2. 회의\n◦ 일시 : 1. 9.(토)"):       # 번호가 새로 시작해도 일시가 있으면 일정
            self.assertEqual([i["title"] for i in its], ["축제", "점검", "회의"])

    def test_event_day_wins_over_application_period(self):
        """'접수기간' 이 함께 있어도 일시는 행사일이고, 접수기간은 적은 이름 그대로 남는다"""
        a, b, c = " ◦ 일시 : 1. 7.(목) 14:00", " ◦ 접수기간 : 1. 4.(월) ~ 1. 6.(수)", " ◦ 장소 : 시청"
        for order in ([a, b, c], [b, a, c], [c, b, a]):
            for its in self.both("\n".join(["1. 시민 강좌"] + order)):
                self.assertEqual(W.item_lines(its[0]), [("일시", "2027. 1. 7.(목) 14:00"), ("장소", "시청"), ("접수기간", "1. 4.(월) ~ 1. 6.(수)")])
                self.assertEqual([e[:4] for e in self.events(its)], [("01-07", "14:00", "시민 강좌", "시청")])
        its = self.both("1. 시민 강좌\n ◦ 접수기간 : 1. 4.(월) ~ 1. 6.(수) / 민원실\n ◦ 운영기간 : 1. 7.(목) ~ 1. 9.(토)\n ◦ 장소 : 시청")[0]
        self.assertEqual(self.events(its), [("01-07", "", "시민 강좌", "시청", "", "~ 1. 9.(토)")])
        its = self.both("1. 수강생 모집\n ◦ 접수기간 : 1. 4.(월) ~ 1. 6.(수)\n ◦ 장소 : 시청")[0]                   # 접수기간뿐이면 그것이 일시
        self.assertEqual(self.events(its), [("01-04", "", "수강생 모집", "시청", "", "~ 1. 6.(수)")])

    def test_two_days_of_one_event(self):
        for its in self.both("1. 축제\n ◦ 일시 : 1. 5.(화) 10:00\n ◦ 일시 : 1. 7.(목) 14:00 / 도서관\n ◦ 장소 : 시청"):
            self.assertEqual(W.item_lines(its[0]), [("일시", "2027. 1. 5.(화) 10:00"), ("장소", "시청"), ("일시", "1. 7.(목) 14:00 / 도서관")])
            self.assertEqual([e[:4] for e in self.events(its)], [("01-05", "10:00", "축제", "시청"), ("01-07", "14:00", "축제", "도서관")])
        for when, days in (("1. 5.(화), 1. 7.(목) 10:00", [("01-05", "10:00"), ("01-07", "10:00")]),
                           ("1. 5.(화), 7.(목), 9.(토) 10:00", [("01-05", "10:00"), ("01-07", "10:00"), ("01-09", "10:00")]),
                           ("1. 5.(화) 10:00, 1. 7.(목) 14:00", [("01-05", "10:00"), ("01-07", "14:00")]),
                           ("1. 5.(화) ~ 1. 6.(수), 1. 8.(금)", [("01-05", ""), ("01-08", "")]),
                           ("1. 5.(화) ~ 1. 7.(목) 10:00", [("01-05", "10:00")])):
            its = self.both("1. 축제\n ◦ 일시 : %s\n ◦ 장소 : 시청" % when)[0]
            self.assertEqual([e[:2] for e in self.events(its)], days, when)
        here, other, _ = W.week_events(self.both("1. 축제\n ◦ 일시 : 1. 5.(화), 1. 12.(화) 10:00\n ◦ 장소 : 시청")[0], self.MON)
        self.assertEqual(([e["date"] for e in here], other), (["2027-01-05"], []))                    # 다음 주 날은 이 주 표에 없고, 빠졌다고 묻지도 않는다

    def test_own_line_replaces_the_date_only_when_it_is_the_same_day(self):
        it = {"title": "축제", "date": "2027-01-05", "time": "10:00", "place": "시청", "extra": "일시: 1. 5.(화) 10:00 (우천 시 연기)\n장소: 시청 대회의실"}
        self.assertEqual(W.item_lines(it), [("일시", "1. 5.(화) 10:00 (우천 시 연기)"), ("장소", "시청 대회의실")])
        it["extra"] = "일시: 매주 화요일\n장소: 도서관"
        self.assertEqual(W.item_lines(it), [("장소", "시청"), ("일시", "매주 화요일"), ("장소", "도서관")])

    def test_labels_keep_their_meaning(self):
        """'주관' 이 '주최' 로, '대상' 이 '참석' 으로 바뀌지 않는다"""
        for its in self.both("1. 시민 강좌\n◦ 일시 : 1. 7.(목) 14:00\n◦ 장소 : 시청\n◦ 주최 : 익산시\n◦ 주관 : 익산문화재단\n◦ 대 상 : 시민 누구나\n◦ 비고 : 우천 시 연기"):
            self.assertEqual(its[0]["lines"], [("주최", "익산시"), ("주관", "익산문화재단"), ("대상", "시민 누구나"), ("비고", "우천 시 연기")])
            self.assertEqual(self.events(its)[0][5], "우천 시 연기")

    def test_who_is_in_charge(self):
        base = "1. 시민 강좌\n◦ 일시 : 1. 7.(목) 14:00\n◦ 장소 : 시청\n◦ "
        for line, want in (("담당 : 관광과 김철수(5709)", ("관광과", "김철수", "5709")), ("담당자 : 김철수 5709", ("", "김철수", "5709")),
                           ("담당부서 : 관광과", ("관광과", "", "")), ("주관부서 : 관광과 김철수", ("관광과", "김철수", ""))):
            for its in self.both(base + line):
                self.assertEqual(tuple(its[0][k] for k in ("dept", "staff", "phone")), want, line)
                self.assertEqual(its[0]["lines"], [], line)
        r = W.parse_rough_plan("시민 음악회\n일시 1. 7.(목) 19:00\n담당자 김철수(5709)", *self.ME, self.MON)[0]
        self.assertEqual((r["dept"], r["staff"], r["phone"]), ("문화유산과", "김철수", "5709"))
        r = W.parse_rough_plan("시민 음악회\n관광과\n일시 1. 7.(목) 19:00\n장소 예술의전당", *self.ME, self.MON)[0]         # 다른 과 일정에 내 이름을 붙이지 않는다
        self.assertEqual((r["dept"], r["staff"], r["phone"]), ("관광과", "", ""))
        r = W.parse_rough_plan("시민 음악회\n김철수\n일시 1. 7.(목) 19:00\n장소 예술의전당", *self.ME, self.MON)[0]
        self.assertEqual((r["dept"], r["staff"], r["phone"], r["lines"]), ("문화유산과", "김철수", "", []))
        r = W.parse_rough_plan("시민 음악회\n전시회\n일시 1. 7.(목) 19:00", *self.ME, self.MON)[0]
        self.assertEqual((r["staff"], r["lines"]), ("홍길동", [("내용", "전시회")]))

    def test_fields_without_a_title(self):
        its = W.parse_rough_plan("일시 : 1. 7.(목) 14:00\n장소 : 시청", *self.ME, self.MON)
        self.assertEqual([(i["title"], i["date"], i["place"]) for i in its], [("(행사·업무명)", "2027-01-07", "시청")])

    def titles(self, text, want):
        for its in self.both(text):
            self.assertEqual([i["title"] for i in its], want)
        return self.both(text)

    def test_event_words_are_not_names(self):
        """'음악회' · '설명회' 는 담당자 이름이 아니다 / 제목 바로 아래의 진짜 이름·장소는 그대로 읽는다"""
        t = "가을 보고회\n○ 내용:부스 운영\n○ 일시: 1/4 14:00~16:00\n   - 현장 안내\n음악회\n - 일시 : 1월 4일 오후 2시\n - 장소:중앙체육관"
        for its in self.titles(t, ["가을 보고회", "음악회"]):
            self.assertEqual(its[0]["lines"], [("내용", "부스 운영"), ("내용", "현장 안내")])
            self.assertEqual(its[1]["place"], "중앙체육관")
            self.assertNotEqual(its[1].get("staff"), "음악회")
        for its in self.titles("가을 축제\n홍길동\n1. 5.(화) 10:00\n중앙체육관", ["가을 축제"]):
            self.assertEqual((its[0]["staff"], its[0]["place"]), ("홍길동", "중앙체육관"))
        for its in self.titles("가을 축제\n홍길동(문화유산과 5708)\n◦ 일시 : 1. 5.(화) 10:00", ["가을 축제"]):
            self.assertEqual((its[0]["dept"], its[0]["staff"], its[0]["phone"]), ("문화유산과", "홍길동", "5708"))
        for its in self.titles("가을 축제\n시청\n1. 5.(화) 10:00", ["가을 축제"]):
            self.assertEqual(its[0]["place"], "시청")
            self.assertNotEqual(its[0].get("staff"), "시청")

    def test_title_after_an_item_without_a_date(self):
        """일시를 안 적은 일정 다음의 번호 없는 제목도 새 일정이다"""
        t = "❷ 제3회 설명회 (관광과)\n - 장소 : 박물관\n - 주최:익산문화재단\n전시 개막 (문화유산과 홍길동 5708)\n◦ 일시:2027. 1. 6.(수)\n◦ 내용 : 균열 확인"
        for its in self.titles(t, ["제3회 설명회", "전시 개막"]):
            self.assertEqual([(i["dept"], i.get("place") or "", i.get("date") or "") for i in its], [("관광과", "박물관", ""), ("문화유산과", "", "2027-01-06")])
        t = "4. 축제 준비 (문화유산과 홍길동 5708)\n  일시 : 1/9 14:00~16:00\n봄맞이 정비 (관광과)\n  내용:부스 운영\n   - 현장 안내"
        for its in self.titles(t, ["축제 준비", "봄맞이 정비"]):
            self.assertEqual([(i["dept"], i.get("place") or "") for i in its], [("문화유산과", ""), ("관광과", "")])                 # 다음 제목이 앞 일정의 장소가 되지 않는다
        self.titles("가을 음악회\n - 일시 : 1/4 14:00~16:00\n - 내용:균열 확인\n간담회 (문화유산과 홍길동 5708)", ["가을 음악회", "간담회"])
        self.titles("가을 간담회\n○ 장소: 시청\n○ 내용: 회의\n봄 간담회\n  일시: 1. 9.(토) 10:00", ["가을 간담회", "봄 간담회"])
        self.titles("석탑 점검\n◦ 내용 : 배수로 정비 및\n주변 정리\n◦ 일시 : 1. 5.(화)", ["석탑 점검"])                                 # '및' 으로 끝난 줄은 다음 줄로 이어진다

    def test_own_labels_in_loose_text(self):
        for its in self.titles("가을 음악회\n - 일시: 1/4 14:00\n - 장소 : 박물관\n - 협조:익산문화재단\n\n설명회\n  ◦ 일시: 1. 6.(수)\n  ◦ 문의처 : 063-000-0000", ["가을 음악회", "설명회"]):
            self.assertEqual([i["lines"] for i in its], [[("협조", "익산문화재단")], [("문의처", "063-000-0000")]])

    def test_own_labels_without_marks(self):
        for its in self.titles("1. 설명회\n  장소 : 박물관\n  일시: 1. 6.(수)\n  협조 : 국립기관\n문의처: 문화계\n2. 간담회\n  일시 : 1. 5.(화)", ["설명회", "간담회"]):
            self.assertEqual([i["lines"] for i in its], [[("협조", "국립기관"), ("문의처", "문화계")], []])

    def test_own_label_right_after_the_title(self):
        for its in self.titles("1. 간담회\n  협조: 국립기관\n  일시:1/8 14:00\n2. 축제\n - 일시: 1/9", ["간담회", "축제"]):
            self.assertEqual((its[0]["lines"], its[0]["date"]), ([("협조", "국립기관")], "2027-01-08"))
        for its in self.titles("1. 보고회\n◦ 일시:1. 7.(목) 10:00\n◦ 장소:박물관\n축제 준비\n  ◦ 협조: 익산문화재단\n  ◦ 일시: 1/9 14:00", ["보고회", "축제 준비"]):
            self.assertEqual((its[1]["lines"], its[1]["date"]), ([("협조", "익산문화재단")], "2027-01-09"))
        for its in self.titles("정비공사 (관광과)\n○ 일시:1. 7.(목) 10:00\n시청", ["정비공사"]):
            self.assertEqual(its[0]["place"], "시청")
        self.titles("정비공사 (관광과)\n○ 일시:1. 7.(목) 10:00\n제3회 답사", ["정비공사", "제3회 답사"])

    def test_weekday_or_day_only(self):
        """'화요일 14:00' · '5일(화) 14:00' 은 작성하는 주의 그날"""
        for v, d, t, e in (("화요일 14:00", "2027-01-05", "14:00", ""), ("화요일 오후 2시 ~ 4시", "2027-01-05", "14:00", "16:00"), ("(목) 10:00", "2027-01-07", "10:00", ""),
                           ("5일(화) 14:00", "2027-01-05", "14:00", ""), ("10일 14:00", "2027-01-10", "14:00", "")):
            for its in self.both("❶ 석탑 점검\n◦ 일시 : %s\n◦ 장소 : 미륵사지" % v):
                self.assertEqual((its[0].get("date"), its[0].get("time") or "", its[0].get("end_time") or ""), (d, t, e), v)
        for its in self.both("❶ 석탑 점검\n◦ 점검기간 : 월요일 ~ 수요일\n❷ 회의\n◦ 일시 : 화요일, 목요일 10:00"):
            self.assertEqual((its[0]["date"], its[0]["end_date"]), ("2027-01-04", "2027-01-06"))
            self.assertEqual([e["date"] for e in W.extract_events(its) if e["title"] == "회의"], ["2027-01-05", "2027-01-07"])
        for v in ("매주 화요일 14:00", "다음주 화요일 14:00", "20일 14:00", "3일간", "추후 통보"):                      # 그 주의 날이 또렷하지 않으면 적은 그대로
            for its in self.both("❶ 석탑 점검\n◦ 일시 : %s\n◦ 장소 : 미륵사지" % v):
                self.assertFalse(its[0].get("date"), v)
                self.assertIn(("일시", v), its[0]["lines"])
        for its in self.titles("화요일 14:00 간담회 / 시청\n6일(수) 10:00 현장 점검 / 미륵사지", ["간담회", "현장 점검"]):
            self.assertEqual([(i["date"], i["time"], i["place"]) for i in its], [("2027-01-05", "14:00", "시청"), ("2027-01-06", "10:00", "미륵사지")])
        for its in self.titles("석탑 점검\n화요일 14:00\n미륵사지", ["석탑 점검"]):
            self.assertEqual((its[0]["date"], its[0]["time"], its[0]["place"]), ("2027-01-05", "14:00", "미륵사지"))
        self.titles("토요일 상설공연\n수요일은 문화가 있는 날", ["토요일 상설공연", "수요일은 문화가 있는 날"])                 # 시각이 없으면 이름의 일부
        for its in self.both("❶ 축제\n◦ 일시 : 1. 5.(화)\n◦ 내용 : 화요일 14:00 개막\n - 수요일 10:00 공연"):
            self.assertEqual([v for _l, v in its[0]["lines"]], ["화요일 14:00 개막", "수요일 10:00 공연"])               # 내용에 적은 말은 바꾸지 않는다

    def rows(self, text, want):
        both = self.titles(text, [w[0] for w in want])
        for its in both:
            self.assertEqual([(i["title"], (i.get("date") or "")[5:], i.get("time") or "", i.get("place") or "") for i in its], want)
        return both

    def test_times_listed_under_a_day(self):
        want = [("석탑 점검", "01-05", "10:00", "미륵사지"), ("간담회", "01-05", "14:00", "시청"), ("보고회", "01-06", "09:00", "회의실")]
        for d1, d2 in (("1. 5.(화)", "1. 6.(수)"), ("□ 1월 5일(화)", "□ 1월 6일(수)"), ("[화요일]", "[수요일]"), ("5일(화)", "6일(수)")):
            for b in ("- ", "", " ◦ "):
                self.rows("%s\n%s10:00 석탑 점검 / 미륵사지\n%s14:00 간담회 / 시청\n\n%s\n%s09:00 보고회 / 회의실" % (d1, b, b, d2, b), want)
        self.rows("1. 5.(화)\n- 10:00 석탑 점검\n   장소 : 미륵사지\n- 14:00 간담회 / 시청", want[:2])
        for its in self.both("❶ 축제\n◦ 일시 : 1. 5.(화)\n◦ 내용 : 행사 순서\n - 10:00 개막식\n - 14:00 공연"):                 # 한 행사의 시간표는 따로 된 일정이 아니다
            self.assertEqual([v for _l, v in its[0]["lines"]], ["행사 순서", "10:00 개막식", "14:00 공연"])
        self.rows("석탑 점검\n1. 5.(화)\n10:00\n미륵사지", want[:1])

    def test_day_and_time_on_two_lines(self):
        """'일자 : 1. 5.(화)' 와 '시간 : 10:00' 을 따로 적어도 날짜·시각이 모두 남는다"""
        for t in ("❶ 축제\n◦ 일자 : 1. 5.(화)\n◦ 시간 : 10:00 ~ 12:00\n◦ 장소 : 시청", "❶ 축제\n◦ 시간 : 10:00 ~ 12:00\n◦ 날짜 : 1. 5.(화)\n◦ 장소 : 시청",
                  "축제\n일자 1. 5.(화)\n시간 10:00 ~ 12:00\n장소 시청", "축제\n1. 5.(화)\n10:00 ~ 12:00\n시청"):
            for its in self.titles(t, ["축제"]):
                self.assertEqual(W.item_lines(its[0]), [("일시", "2027. 1. 5.(화) 10:00 ~ 12:00"), ("장소", "시청")], t)
                self.assertEqual([(e["date"], e["time"]) for e in W.extract_events(its)], [("2027-01-05", "10:00")], t)
        for its in self.both("❶ 전시\n◦ 기간 : 1. 5.(화) ~ 1. 7.(목)\n◦ 시간 : 오전 10시 ~ 오후 6시(2회)"):
            self.assertEqual(W.item_lines(its[0]), [("일시", "2027. 1. 5.(화) ~ 1. 7.(목) 10:00 ~ 18:00 (2회)")])
        for its in self.both("❶ 축제\n◦ 일시 : 1. 5.(화) 10:00\n◦ 시간 : 2시간"):
            self.assertEqual(W.item_lines(its[0]), [("일시", "2027. 1. 5.(화) 10:00"), ("시간", "2시간")])
        for its in self.both("❶ 회의\n◦ 시간 : 10:00\n◦ 장소 : 시청"):                                                            # 날짜를 안 적은 일정
            self.assertEqual(W.item_lines(its[0]), [("장소", "시청"), ("시간", "10:00")])
        old = {"title": "축제", "date": "2027-01-05", "place": "시청", "extra": "일시: 10:00 ~ 12:00\n내용: 공연"}                     # 옛 버전으로 가져와 저장해 둔 일정
        self.assertEqual(W.item_lines(old), [("일시", "2027. 1. 5.(화) 10:00 ~ 12:00"), ("장소", "시청"), ("내용", "공연")])
        self.assertEqual(W.extract_events([old])[0]["time"], "10:00")
        self.assertEqual(W.item_lines(dict(old, extra="일시: 매주 화요일"))[0], ("장소", "시청"))

    def test_one_line_events_between_labelled_ones(self):
        one, two = "1. 5.(화) 14:00 석탑 점검 / 미륵사지", "간담회\n◦ 일시 : 1. 6.(수) 10:00\n◦ 장소 : 시청"
        a, b = ("석탑 점검", "01-05", "14:00", "미륵사지"), ("간담회", "01-06", "10:00", "시청")
        self.rows(one + "\n\n" + two, [a, b])
        self.rows(two + "\n\n" + one, [b, a])
        self.rows(two + "\n" + one, [b, a])
        self.rows("❶ " + two + "\n\n" + one, [b, a])
        for its in self.both("❶ 축제\n◦ 일시 : 1. 5.(화)\n◦ 내용 : 공연\n - 1. 6.(수) 14:00 폐막식 / 시청"):
            self.assertEqual([len(its), its[0]["lines"][1][1]], [1, "1. 6.(수) 14:00 폐막식 / 시청"])

    def test_day_names_in_titles(self):
        """'3.1절' · '4.4만세운동' 은 행사 이름이지 날짜가 아니다"""
        two = ("간담회", "01-06", "10:00", "회의실")
        for name in ("3.1절 기념행사", "제108주년 3.1절 기념식", "8.15 광복절 경축식", "솜리 4.4만세운동 재현행사", "6.25전쟁 기념식", "5.18 민주화운동 기념식"):
            want = [(name, "01-05", "14:00", "시청"), two]
            self.rows("1. %s\n◦ 일시 : 1. 5.(화) 14:00\n◦ 장소 : 시청\n2. 간담회\n◦ 일시 : 1. 6.(수) 10:00\n◦ 장소 : 회의실" % name, want)
            self.rows("1. 5.(화) 14:00 %s / 시청\n1. 6.(수) 10:00 간담회 / 회의실" % name, want)
            self.rows("1. 5.(화)\n- 14:00 %s / 시청\n\n1. 6.(수)\n- 10:00 간담회 / 회의실" % name, want)
            self.rows("%s\n1. 5.(화) 14:00\n시청\n\n간담회\n1. 6.(수) 10:00\n회의실" % name, want)
        for s, want in (("12.5 절임배추 나눔", "12.5 "), ("11.20 운동회", "11.20 "), ("3. 1.(월) 3.1절 기념식", "3. 1.(월)"), ("1.3.14:00 간담회", "1.3."),
                        ("8. 15.(일) 광복절 경축식", "8. 15.(일)")):
            self.assertEqual([m[0] for m in T.DATE_RE.finditer(s)], [want], s)

    def test_labels_without_colon(self):
        for place in ("각 읍면동", "시청 대회의실", "신 청사", "각 마을 경로당"):
            self.rows("❶ 축제\n◦ 일시 1. 5.(화) 14:00\n◦ 장소 %s" % place, [("축제", "01-05", "14:00", place)])
            self.rows("축제\n일 시  1. 5.(화) 14:00\n장  소  %s" % place, [("축제", "01-05", "14:00", place)])
        self.rows("축제\n일시 및 장소 1. 5.(화) 14:00 / 시청", [("축제", "01-05", "14:00", "시청")])

    def test_titles_that_look_like_departments_or_labels(self):
        """'인사위원회' 는 부서가 아니라 회의, '3) 주관부서 회의' 는 항목 이름이 아니라 제목"""
        body = "%s%s\n◦ 일시 : 1. 5.(화) 14:00\n◦ 장소 : 시청%s\n%s간담회\n◦ 일시 : 1. 6.(수) 10:00\n◦ 장소 : 회의실"
        for name in ("인사위원회", "도시계획위원회", "주관부서 회의", "담당자 교육", "장소 협의", "대상 수상작 전시회", "내용 검토 회의"):
            for a, b in (("1) ", "2) "), ("1. ", "2. "), ("❶ ", "❷ "), ("", "")):
                for gap in ("", "\n"):
                    self.rows(body % (a, name, gap, b), [(name, "01-05", "14:00", "시청"), ("간담회", "01-06", "10:00", "회의실")])
        for its in self.both("❶ 축제(감사위원회)\n1) 일시 1. 5.(화) 14:00\n2) 장소 시청\n3) 주관부서 문화유산과"):               # 번호를 붙인 진짜 항목 이름
            self.assertEqual([(i["title"], i["date"], i["time"], i["place"], i["dept"]) for i in its], [("축제", "2027-01-05", "14:00", "시청", "문화유산과")])

    def test_date_line_before_the_title(self):
        """'1. 5.(화) 14:00' 을 먼저 적고 그 아래에 제목을 적은 글"""
        want = [("석탑 점검", "01-05", "14:00", "미륵사지"), ("간담회", "01-06", "10:00", "시청")]
        for gap in ("", "\n"):
            for t in ("1. 5.(화) 14:00\n석탑 점검\n미륵사지\n%s1. 6.(수) 10:00\n간담회\n시청", "1. 5.(화) 14:00\n석탑 점검\n장소 : 미륵사지\n%s1. 6.(수) 10:00\n간담회\n장소 : 시청",
                      "□ 1. 5.(화) 14:00\n ◦ 석탑 점검\n ◦ 장소 : 미륵사지\n%s□ 1. 6.(수) 10:00\n ◦ 간담회\n ◦ 장소 : 시청",
                      "[화요일 14:00]\n- 석탑 점검 / 미륵사지\n%s[수요일 10:00]\n- 간담회 / 시청"):
                self.rows(t % gap, want)
                self.rows("문화교육국 다음 주 일정(1. 4. ~ 1. 10.)\n" + t % gap, want)
        for b in ("- ", "", " ◦ ", "1. "):                                                                                   # 날짜만 적은 줄 아래의 제목은 모두 그날 일정
            self.rows("1. 5.(화)\n%s주관부서 회의\n%s간담회 / 시청\n1. 6.(수)\n%s보고회" % (b, b.replace("1", "2"), b),
                      [("주관부서 회의", "01-05", "", ""), ("간담회", "01-05", "", "시청"), ("보고회", "01-06", "", "")])
        self.rows("1. 5.(화)\n대상 수상작 전시회(관광과) / 시청\n3.1절 기념행사 준비\n - 장소 : 미륵사지\n1. 6.(수)\n1. 장소 협의 / 금마면\n2. 보고회",
                  [("대상 수상작 전시회", "01-05", "", "시청"), ("3.1절 기념행사 준비", "01-05", "", "미륵사지"), ("장소 협의", "01-06", "", "금마면"), ("보고회", "01-06", "", "")])
        for its in self.titles("1. 5.(화) 14:00\n석탑 점검(문화유산과 홍길동 5708)\n- 내용 : 보존상태 확인\n- 관계자 5명", ["석탑 점검"]):
            self.assertEqual((its[0]["dept"], its[0]["staff"], its[0]["lines"]), ("문화유산과", "홍길동", [("내용", "보존상태 확인"), ("내용", "관계자 5명")]))
        self.rows("2027. 1. 4.(월)\n석탑 점검\n일시 : 1. 5.(화) 14:00\n장소 : 미륵사지\n\n간담회\n일시 : 1. 6.(수) 10:00\n장소 : 시청", want)      # 맨 위의 날짜는 문서 날짜

    def test_document_date_is_not_the_date_of_every_item(self):
        """맨 위에 회의 날짜를 적은 업무 자료: 그 날짜를 항목마다 붙이지 않는다"""
        for cover in ("2027. 1. 4.(월)\n확대간부회의 자료\n", "2027. 1. 4.(월)\n", "2027. 1. 4.(월) 09:00\n상황실\n"):
            t = cover + "❶ 국가예산 확보 추진(문화유산과 홍길동 5708)\n ◦ 추진상황 : 부처 방문\n❷ 석탑 보수정비(관광과)\n ◦ 공정률 : 50%"
            for its in self.titles(t, ["국가예산 확보 추진", "석탑 보수정비"]):
                self.assertEqual([(i.get("date"), i["dept"], i["lines"]) for i in its], [(None, "문화유산과", [("추진상황", "부처 방문")]), (None, "관광과", [("공정률", "50%")])])
        for a, b in (("1. ", "2. "), ("□ ", "□ ")):
            t = "2027. 1. 4.(월)\n%s국가예산 확보 추진\n - 추진상황 : 부처 방문\n%s석탑 보수정비\n - 공정률 : 50%%" % (a, b)
            for its in self.titles(t, ["국가예산 확보 추진", "석탑 보수정비"]):
                self.assertEqual([i.get("date") for i in its], [None, None])
        for its in self.both("2027. 1. 4.(월)\n❶ 축제\n ◦ 일시 : 1. 5.(화) 14:00\n ◦ 장소 : 시청"):
            self.assertEqual([(i["title"], i["date"], i["place"]) for i in its], [("축제", "2027-01-05", "시청")])

    def test_cover_lines_are_not_events(self):
        for cover in ("2027. 1. 4.(월) 09:00\n상황실\n\n", "간부회의 자료\n2027. 1. 4.(월)\n\n", "간부회의 자료\n2027. 1. 4.(월)\n【문화교육국】\n\n", "2027. 1. 4.(월)\n2027. 1. 4.(월) 09:00\n상황실\n", "2027. 1. 4.(월) 09:00\n상황실\n\n2027. 1. 4.(월)\n", "2027. 1. 4.(월)\n간부회의 자료\n", "2027년 주요업무\n\n문화교육국\n", "1월 업무 추진계획\n", "주간업무계획\n2027. 1. 4. ~ 1. 10.\n\n"):
            for a, b in (("1. ", "2. "), ("❶ ", "❷ "), ("□ ", "□ "), ("", "")):
                t = cover + "%s석탑 보수정비(관광과)\n◦ 공정률 : 50%%\n◦ 일시 : 1. 5.(화) 14:00\n%s박물관 개관 준비(문화유산과)\n◦ 내용 : 보고회 개최\n◦ 일시 : 1. 6.(수) 10:00\n◦ 장소 : 박물관" % (a, b)
                self.rows(t, [("석탑 보수정비", "01-05", "14:00", ""), ("박물관 개관 준비", "01-06", "10:00", "박물관")])

        self.rows("2027. 1. 4.(월) 09:00\n상황실\n\n□ 문화재 야행 추진(관광과)\n◦ 내용 : 보고회 개최", [("문화재 야행 추진", "", "", "")])
        self.rows("간부회의 자료\n2027. 1. 4.(월)\n(1) 시민 음악회 개최\n◦ 장소 : 미륵사지\n◦ 사 업 비 : 1,200백만원", [("시민 음악회 개최", "", "", "미륵사지")])
        self.rows("2027. 1. 4.(월) 09:00\n상황실\n문화재 야행 추진(관광과)\n - 향후계획 : 1월 중 착공", [("문화재 야행 추진", "", "", "")])
        self.rows("2027. 1. 4.(월) 09:00\n상황실\n공모사업 신청(관광과)\n시민 음악회 개최(관광과)", [("공모사업 신청", "", "", ""), ("시민 음악회 개최", "", "", "")])
        self.rows("1. 5.(화) 14:00\n상황실\n간부회의\n1. 6.(수) 10:00\n시청 대회의실\n시민 간담회", [("간부회의", "01-05", "14:00", "상황실"), ("시민 간담회", "01-06", "10:00", "시청 대회의실")])
        self.rows("2027. 1. 4.(월) 09:00\n상황실\n주간업무계획\n2027. 1. 4. ~ 1. 10.\n\n1. 공모사업 신청(관광과)\n◦ 추진상황 : 부처 협의\n2. 시민 음악회\n◦ 일시 : 1. 6.(수) 14:00",
                  [("공모사업 신청", "", "", ""), ("시민 음악회", "01-06", "14:00", "")])
        self.rows("2027. 1. 4.(월) 09:00\n상황실\n1. 장소 협의(관광과)\n◦ 추진상황 : 부처 협의\n2. 시민 음악회", [("장소 협의", "", "", ""), ("시민 음악회", "", "", "")])
        self.rows("문화교육국\n9일(토) 11:00\n찾아가는 박물관\n - 장소 : 서울", [("찾아가는 박물관", "01-09", "11:00", "서울")])                                # 곳 이름처럼 끝나는 행사
        self.rows("[월요일 14:30]\n찾아가는 박물관\n - 장소 : 각 읍면동\n[화요일 12:00]\n석탑 점검", [("찾아가는 박물관", "01-04", "14:30", "각 읍면동"), ("석탑 점검", "01-05", "12:00", "")])
        for b in ("◦ ", " - ", "- "):                                                                                          # 날짜도 장소도 없는 업무 목록
            for its in self.titles("국가예산 확보 추진\n%s추진상황 : 부처 방문 협의\n석탑 보수정비\n%s공정률 : 50%%" % (b, b), ["국가예산 확보 추진", "석탑 보수정비"]):
                self.assertEqual([i["lines"] for i in its], [[("추진상황", "부처 방문 협의")], [("공정률", "50%")]])
        self.rows("- 석탑 점검 : 1. 5.(화) 14:00\n- 간담회 : 1. 6.(수) 10:00", [("석탑 점검", "01-05", "14:00", ""), ("간담회", "01-06", "10:00", "")])
        self.rows("1. 5.(화)\n1. 6.(수)\n- 보고회", [("보고회", "01-06", "", "")])                                                    # 일정이 없는 날

    def test_unknown_label_with_a_date_keeps_its_name(self):
        """'설계 심의 : 1. 7.(목)' 의 날짜는 일정표에 넣되, 계획에는 적은 이름 그대로 남긴다"""
        for its in self.both("❶ 석탑 보수정비(문화유산과)\n ◦ 공정률 : 50%\n ◦ 설계 심의 : 1. 7.(목) 14:00"):
            self.assertEqual(W.item_lines(its[0]), [("설계심의", "2027. 1. 7.(목) 14:00"), ("공정률", "50%")])
            self.assertEqual([(e["date"], e["time"]) for e in W.extract_events(its)], [("2027-01-07", "14:00")])
        for its in self.both("❶ 석탑 보수정비(문화유산과)\n ◦ 설계 심의 : 1. 7.(목)\n ◦ 일시 : 1. 8.(금) 10:00"):
            self.assertEqual(W.item_lines(its[0]), [("일시", "2027. 1. 8.(금) 10:00"), ("설계심의", "1. 7.(목)")])
        for its in self.both("❶ 석탑 보수정비(문화유산과)\n ◦ 일시 : 1. 8.(금)\n ◦ 사전점검 : 1. 8.(금)"):
            self.assertEqual(W.item_lines(its[0]), [("일시", "2027. 1. 8.(금)"), ("사전점검", "1. 8.(금)")])

    def test_titles_that_end_like_places(self):
        """'… 개장' · '… 용역' · '… 개관' 은 장소가 아니라 일정 이름"""
        for name in ("미륵사지 야간 개장", "종합정비계획 수립 용역", "어린이박물관 개관", "행사 담당", "마을 볼거리", "기간 연장", "하천 구역"):
            self.rows("1. 5.(화)\n석탑 점검\n%s\n1. 6.(수)\n보고회" % name, [("석탑 점검", "01-05", "", ""), (name, "01-05", "", ""), ("보고회", "01-06", "", "")])
        for place in ("솜리문화예술회관 공연장", "배산체육공원 운동장", "시청 회의장", "국립익산박물관", "중앙시장", "익산역", "경로당", "본관 3층"):
            self.rows("1. 5.(화)\n석탑 점검\n%s\n1. 6.(수)\n보고회" % place, [("석탑 점검", "01-05", "", place), ("보고회", "01-06", "", "")])

    def test_week_headers(self):
        one = [("석탑 점검", "01-05", "14:00", "미륵사지")]
        for head in ("1월 1주 주간업무계획", "1월 첫째 주 일정", "주간업무계획(1. 4. ~ 1. 10.)", "2027. 1. 4.(월) ~ 1. 10.(일)", "2027. 1. 4. ~ 1. 10. 주간 주요일정", "[다음 주 일정 : 1. 4.(월) ~ 1. 8.(금)]"):
            self.rows(head + "\n1. 5.(화) 14:00 석탑 점검 / 미륵사지", one)
            self.rows(head + "\n\n석탑 점검\n◦ 일시 : 1. 5.(화) 14:00\n◦ 장소 : 미륵사지", one)
        self.rows("[이번주 업무계획]\n\n장소 협의(관광과)\n 일시:1. 5.(화) 14:00\n 장소:시청", [("장소 협의", "01-05", "14:00", "시청")])
        for its in self.titles("문화유산과 다음 주 주요 일정\n석탑 점검\n◦ 일시 : 1. 5.(화) 14:00", ["석탑 점검"]):                             # 머리글에 적힌 과는 그 아래 일정의 과
            self.assertEqual(its[0]["dept"], "문화유산과")
        for t in ("주간업무 보고\n◦ 일시 : 1. 4.(월) 09:00\n◦ 장소 : 상황실", "주간업무 보고\n1. 4.(월) 09:00\n상황실"):                         # 머리글이 아니라 진짜 회의
            self.rows(t, [("주간업무 보고", "01-04", "09:00", "상황실")])

    def test_org_name_on_top_is_not_an_event(self):
        for head in ("문화교육국", "【문화교육국】", "■ 문화교육국", "문화교육국 주간업무계획", "문화교육국\n다음 주 주요 일정", "안녕하세요.\n문화교육국 일정입니다."):
            self.rows(head + "\n\n1. 5.(화) 14:00 석탑 점검 / 미륵사지", [("석탑 점검", "01-05", "14:00", "미륵사지")])
            self.rows(head + "\n석탑 점검\n◦ 일시 : 1. 5.(화) 14:00\n◦ 장소 : 미륵사지", [("석탑 점검", "01-05", "14:00", "미륵사지")])

    def test_greetings_and_headers_are_not_events(self):
        for head in ("다음주 일정입니다", "안녕하세요. 문화유산과입니다.\n다음 주 일정 보내드립니다.", "다음 주 주요 일정", "[이번주 업무계획]", "금주 행사 안내"):
            self.titles(head + "\n1. 5.(화) 14:00 석탑 점검 / 미륵사지\n1. 6.(수) 10:00 간담회 / 시청", ["석탑 점검", "간담회"])
            self.titles(head + "\n\n석탑 점검\n◦ 일시 : 1. 5.(화) 14:00\n◦ 장소 : 미륵사지", ["석탑 점검"])
        self.assertEqual([i["title"] for i in W.parse_rough_plan("가을 축제를 개최합니다", "", "", "", self.MON)], ["가을 축제"])     # 그것뿐이면 남긴다

    def test_title_with_nothing_under_it(self):
        for its in self.titles("축제 준비\n  ◦ 주최: 국립기관\n\n시민 보고회 (관광과)\n\n제3회 음악회\n  ◦ 내용:부스 운영\n  ◦ 일시: 1/7 14:00", ["축제 준비", "시민 보고회", "제3회 음악회"]):
            self.assertEqual([i.get("date") or "" for i in its], ["", "", "2027-01-07"])

    def test_unnumbered_title_under_a_bare_numbered_one(self):
        t = "❶ 전시 개막 (문화유산과 홍길동 5708)\n시민 간담회\n◦ 일시:1월 7일 오후 2시\n◦ 장소 : 박물관\n\n2. 보고회\n  내용:공연 관람"
        for its in self.both(t):
            self.assertIn("시민 간담회", repr(its))

    def test_lists_without_dates(self):
        """날짜·장소가 하나도 없는 제목 목록: 제목 아래의 '- 세부' 는 그 제목의 내용이고, 모두 같은 꼴이면 한 줄이 한 일정"""
        for its in self.titles("축제 준비 (관광과)\n   - 안전요원 배치\n   - 협조: 국립기관\n보고회", ["축제 준비", "보고회"]):
            self.assertEqual([i["lines"] for i in its], [[("내용", "안전요원 배치"), ("협조", "국립기관")], []])
        self.titles("- 가을 축제\n- 겨울 축제", ["가을 축제", "겨울 축제"])
        self.titles("가을 축제\n겨울 축제", ["가을 축제", "겨울 축제"])
        self.assertEqual([i["title"] for i in W.parse_rough_plan("다음 주 일정\n- 가을 축제\n- 겨울 축제", "", "", "", self.MON)][-2:], ["가을 축제", "겨울 축제"])

    def test_ways_people_write_a_schedule(self):
        """같은 두 일정을 사람마다 다르게 적은 글"""
        A, B = ("석탑 점검", "01-05", "14:00", "미륵사지"), ("시민 간담회", "01-06", "10:00", "시청 2층")
        for t in (
                "석탑 점검\n1. 5.(화) 14:00 미륵사지\n\n시민 간담회\n1. 6.(수) 10:00 시청 2층",
                "석탑 점검\n1. 5.(화) 14:00, 미륵사지\n시민 간담회\n1. 6.(수) 10:00, 시청 2층",
                "석탑 점검\n - 1. 5.(화) 14:00 / 미륵사지\n시민 간담회\n - 1. 6.(수) 10:00 / 시청 2층",
                "석탑 점검\n - 1. 5.(화) 14:00 미륵사지\n시민 간담회\n - 1. 6.(수) 10:00 시청 2층",
                "주요 업무\n1. 석탑 점검 1. 5.(화) 14:00 미륵사지\n2. 시민 간담회 1. 6.(수) 10:00 시청 2층",
                "1. 석탑 점검 : 1. 5.(화) 14:00, 미륵사지\n2. 시민 간담회 : 1. 6.(수) 10:00, 시청 2층",
                "1. 석탑 점검(1. 5.(화) 14:00, 미륵사지)\n2. 시민 간담회(1. 6.(수) 10:00, 시청 2층)",
                "❶ 석탑 점검 1. 5.(화) 14:00 / 미륵사지\n❷ 시민 간담회 1. 6.(수) 10:00 / 시청 2층",
                "1) 1. 5.(화) 14:00 석탑 점검 - 미륵사지\n2) 1. 6.(수) 10:00 시민 간담회 - 시청 2층",
                "1. 1. 5.(화) 14:00 석탑 점검 / 미륵사지\n2. 1. 6.(수) 10:00 시민 간담회 / 시청 2층",
                "○ 석탑 점검 : 1. 5.(화) 14:00 미륵사지\n○ 시민 간담회 : 1. 6.(수) 10:00 시청 2층",
                "○ 1. 5.(화) 14:00 석탑 점검(미륵사지)\n○ 1. 6.(수) 10:00 시민 간담회(시청 2층)",
                "- 1/5(화) 14시 석탑 점검, 미륵사지\n- 1/6(수) 10시 시민 간담회, 시청 2층",
                "□ 석탑 점검\n ○ 1. 5.(화) 14:00 / 미륵사지\n□ 시민 간담회\n ○ 1. 6.(수) 10:00 / 시청 2층",
                "□ 석탑 점검\n ○ (일시) 1. 5.(화) 14:00\n ○ (장소) 미륵사지\n□ 시민 간담회\n ○ (일시) 1. 6.(수) 10:00\n ○ (장소) 시청 2층",
                "□ 석탑 점검\n ○ 일시 : 1. 5.(화) 14:00, 미륵사지\n□ 시민 간담회\n ○ 일시 : 1. 6.(수) 10:00, 시청 2층",
                "□ 석탑 점검\n ○ 일시·장소 : 1. 5.(화) 14:00, 미륵사지\n□ 시민 간담회\n ○ 일시·장소 : 1. 6.(수) 10:00, 시청 2층",
                "화요일\n - 14:00 석탑 점검(미륵사지)\n수요일\n - 10:00 시민 간담회(시청 2층)",
                "5일(화) 14:00 석탑 점검(미륵사지)\n6일(수) 10:00 시민 간담회(시청 2층)",
                "1/5(화) 14:00 석탑 점검 미륵사지\n1/6(수) 10:00 시민 간담회 시청 2층",
                "석탑 점검(1.5. 14:00 / 미륵사지)\n시민 간담회(1.6. 10:00 / 시청 2층)",
                "석탑 점검\n일시 1. 5.(화) 14:00\n장소 미륵사지\n시민 간담회\n일시 1. 6.(수) 10:00\n장소 시청 2층",
                "석탑 점검\n1. 5.(화) 14:00\n미륵사지\n시민 간담회\n1. 6.(수) 10:00\n시청 2층",
                "○ 석탑 점검\n  1. 5.(화) 14:00\n  미륵사지\n○ 시민 간담회\n  1. 6.(수) 10:00\n  시청 2층",
                "석탑 점검 / 1. 5.(화) 14:00 / 미륵사지\n시민 간담회 / 1. 6.(수) 10:00 / 시청 2층",
                "석탑 점검, 1월 5일(화) 오후 2시, 미륵사지\n시민 간담회, 1월 6일(수) 오전 10시, 시청 2층",
                "❶ 석탑 점검\n ◦ 1. 5.(화) 14:00, 미륵사지\n❷ 시민 간담회\n ◦ 1. 6.(수) 10:00, 시청 2층",
                "1. 5.(화) 석탑 점검\n   14:00, 미륵사지\n1. 6.(수) 시민 간담회\n   10:00, 시청 2층",
                "1월 5일(화) 14시 미륵사지에서 석탑 점검\n1월 6일(수) 10시 시청 2층에서 시민 간담회",
                "❏ 석탑 점검\n • 일시: 1. 5.(화) 14:00\n • 장소: 미륵사지\n❏ 시민 간담회\n • 일시: 1. 6.(수) 10:00\n • 장소: 시청 2층",
                "Ⅰ. 석탑 점검\n - 일시: 1. 5.(화) 14:00\n - 장소: 미륵사지\nⅡ. 시민 간담회\n - 일시: 1. 6.(수) 10:00\n - 장소: 시청 2층",
                "☞석탑 점검 1/5 14:00 미륵사지\n☞시민 간담회 1/6 10:00 시청 2층",
                "화) 14:00 석탑 점검, 미륵사지\n수) 10:00 시민 간담회, 시청 2층",
                "화 14:00 석탑 점검(미륵사지)\n수 10:00 시민 간담회(시청 2층)"):
            with self.subTest(t):
                self.rows(t, [A, B])
        for t in ("1/5 석탑 점검\n1/6 시민 간담회", "화: 석탑 점검\n수: 시민 간담회", "석탑 점검(1/5)\n시민 간담회(1/6)"):                                    # 시각 없이 그 주의 날만
            self.rows(t, [("석탑 점검", "01-05", "", ""), ("시민 간담회", "01-06", "", "")])
        self.rows("3/4분기 실적 보고\n10-20대 간담회", [("3/4분기 실적 보고", "", "", ""), ("10-20대 간담회", "", "", "")])
        self.rows("1. 10대 뉴스 발표\n2. 1. 1.자 인사발령\n3. 1. 8.까지 공모 접수", [("10대 뉴스 발표", "", "", ""), ("1. 1.자 인사발령", "", "", ""), ("1. 8.까지 공모 접수", "", "", "")])
        self.rows("석탑 점검\n14:00\n미륵사지", [("석탑 점검", "", "", "미륵사지")])
        self.rows("석탑 점검\n1. 5.(화) 14:00 미륵사지", [A])
        for t in ("[문화유산과] 석탑 점검\n일시: 1. 5.(화) 14:00\n장소: 미륵사지", "(문화유산과) 석탑 점검 1. 5.(화) 14:00 미륵사지", "석탑 점검(문화유산과) 1. 5.(화) 14:00 미륵사지",
                  "❶ [문화유산과] 석탑 점검\n ◦ 일시 : 1. 5.(화) 14:00, 미륵사지", "석탑 점검\t1. 5.(화) 14:00\t미륵사지\t문화유산과", "1. 5.(화) 14:00 석탑 점검 / 미륵사지 / 문화유산과"):
            self.rows(t, [A])
            self.assertEqual([i["dept"] for i in W.read_plan(t.split("\n"), "문화교육국", self.MON)[0]], ["문화유산과"], t)
        for its in self.titles("❶ 석탑 점검\n ◦ 1. 5.(화) 14:00, 미륵사지\n ◦ 시장님 참석", ["석탑 점검"]):
            self.assertEqual((its[0]["place"], its[0]["lines"]), ("미륵사지", [("내용", "시장님 참석")]))
        self.rows("의회 업무보고 자료\n◦ 일시 : 1. 5.(화) 14:00\n◦ 장소 : 시청", [("의회 업무보고 자료", "01-05", "14:00", "시청")])                 # 머리글 같은 제목도 아래에 일시가 있으면 일정
        self.rows("주간업무 보고\n◦ 일시 : 1. 4.(월) 09:00\n◦ 장소 : 상황실\n\n1. 석탑 점검\n◦ 일시 : 1. 5.(화) 14:00", [("주간업무 보고", "01-04", "09:00", "상황실"), ("석탑 점검", "01-05", "14:00", "")])
        for its in self.titles("□ 석탑 점검\n ○ 1. 5.(화) 14:00 / 미륵사지 / 문화유산과\n□ 시민 간담회\n ○ 1. 6.(수) 10:00 / 시청 / 관광과", ["석탑 점검", "시민 간담회"]):
            self.assertEqual([(i["place"], i["dept"]) for i in its], [("미륵사지", "문화유산과"), ("시청", "관광과")])
        self.rows("1. 가을 음악회 1. 5.(화) 14:00 예정\n2. 공모사업 신청(1. 8.(금) 마감)", [("가을 음악회", "01-05", "14:00", ""), ("공모사업 신청", "01-08", "", "")])
        self.assertEqual(W.item_lines(self.both("1. 가을 음악회 1. 5.(화) 14:00 예정")[0][0]), [("일시", "2027. 1. 5.(화) 14:00 예정")])

    def test_headers_above_numbered_titles(self):
        """표지·머리글 아래에 번호 달린 제목이 이어지는 글"""
        for t in ("문화교육국\n문화유산과\n주간업무계획\n2027. 1. 4. ~ 1. 10.\n1. 종합정비계획 수립 용역\n", "문화유산과\n\n1. 종합정비계획 수립 용역", "문화유산과\n종합정비계획 수립 용역"):
            for its in self.titles(t, ["종합정비계획 수립 용역"]):
                self.assertEqual(its[0]["dept"], "문화유산과", t)
        self.rows("2027. 1. 4.(월) 14:00\n시청 4층 대회의실\n간부회의 자료\n2027. 1. 4.(월)\n1. 장소 협의\n\n2. 시민 음악회 개최(문화유산과 홍길동 5708)\n ◦ 일시 : 1. 8.(금) 14:00\n ◦ 장소 : 미륵사지",
                  [("장소 협의", "", "", ""), ("시민 음악회 개최", "01-08", "14:00", "미륵사지")])
        self.rows("2027. 1. 4.(월) 09:00\n상황실\n안녕하세요. 문화유산과입니다.\n\n□ 문화재 야행 추진", [("문화재 야행 추진", "", "", "")])
        self.rows("2027. 1. 4.(월) 14:00\n시청 4층 대회의실\n문화교육국\n\n1. 국가유산 보수공사 발주", [("국가유산 보수공사 발주", "", "", "")])

    def test_header_with_a_dept(self):
        """머리글에 적은 과는 아래 일정들의 주관부서"""
        for t in ("문화유산과 주간업무\n\n❶ 석탑 점검\n ◦ 일시 : 1. 5.(화) 14:00\n ◦ 장소 : 미륵사지", "문화유산과 주간업무\n석탑 점검 / 1. 5.(화) 14:00 / 미륵사지", "문화유산과 다음 주 주요 일정\n1. 석탑 점검 : 1. 5.(화) 14:00, 미륵사지",
                  "문화유산과 주간업무\n1. 5.(화) 14:00 석탑 점검(미륵사지)", "문화유산과 주간업무\n▷ 1. 5.(화)\n1) 석탑 점검 : 14:00, 미륵사지"):
            self.rows(t, [("석탑 점검", "01-05", "14:00", "미륵사지")])
            for its in self.both(t):
                self.assertEqual(its[0]["dept"], "문화유산과", t)

    def test_any_mark_before_a_field(self):
        """항목 줄 앞의 기호가 ■ ▶ ※ → 처럼 달라도 일시·장소로 읽는다"""
        for b in "▶■◆※→⇒☞✓◈◇★#□▷►❍◎◉●◆":
            for its in self.both("❶ 석탑 점검\n%s 일시 : 1. 5.(화) 14:00\n%s 장소 : 미륵사지\n%s 협조 : 익산문화재단\n%s 참석 : 시장님" % (b, b, b, b)):
                self.assertEqual([(i["title"], i["date"], i["time"], i["place"], i["lines"]) for i in its],
                                 [("석탑 점검", "2027-01-05", "14:00", "미륵사지", [("협조", "익산문화재단"), ("참석", "시장님")])], b)
            self.rows("%s 석탑 점검\n - 일시 : 1. 5.(화) 14:00\n - 장소 : 미륵사지\n%s 시민 간담회\n - 일시 : 1. 6.(수) 10:00\n - 장소 : 시청" % (b, b),
                      [("석탑 점검", "01-05", "14:00", "미륵사지"), ("시민 간담회", "01-06", "10:00", "시청")])
            self.rows("%s 행사명 : 석탑 점검 / 일시 : 1. 5.(화) 14:00 / 장소 : 미륵사지\n%s 행사명 : 시민 간담회 / 일시 : 1. 6.(수) 10:00 / 장소 : 시청" % (b, b),
                      [("석탑 점검", "01-05", "14:00", "미륵사지"), ("시민 간담회", "01-06", "10:00", "시청")])

    def test_numbered_items_under_a_day(self):
        """날짜 줄 아래에 번호를 매겨 늘어놓은 일정"""
        want = [("석탑 점검", "01-05", "14:00", "미륵사지"), ("시민 간담회", "01-05", "16:00", "시청"), ("용역 보고회", "01-08", "10:00", "상황실")]
        evs = (("석탑 점검", "14:00", "미륵사지"), ("시민 간담회", "16:00", "시청"), ("용역 보고회", "10:00", "상황실"))
        for nums in ("❶❷❸", "①②③", ("1.", "2.", "3."), ("1)", "2)", "3)"), ("1.", "2.", "1."), "❶❷❶"):
            for days in (("1. 5.(화)", "1. 8.(금)"), ("○ 1/5(화)", "○ 1/8(금)"), ("□ 1/5", "□ 1/8"), ("5일(화)", "8일(금)"), ("화요일", "금요일")):
                for st in ("%s %s - %s", "%s %s(%s)", "%s %s / %s", "%s %s, %s", "%s / %s / %s"):
                    a, b, c = (n + " " + st % (h, t, p) for n, (t, h, p) in zip(nums, evs))
                    self.rows("\n".join((days[0], a, b, days[1], c)), want)
                for st in ("%s(%s, %s)", "%s : %s, %s", "%s %s %s"):
                    a, b, c = (n + " " + st % (t, h, p) for n, (t, h, p) in zip(nums, evs))
                    self.rows("\n".join((days[0], a, b, days[1], c)), want)
        self.rows("○ 1/8\n1. 시민 간담회(15:00, 금마면 행정복지센터(2층))\n - 내용 : 추진상황 보고", [("시민 간담회", "01-08", "15:00", "금마면 행정복지센터(2층)")])

    def test_marked_one_line_items(self):
        """앞에 번호·글머리를 단 한 줄 일정과 그 아래의 '- 내용 : …' 줄"""
        want = [("석탑 점검", "01-05", "14:00", "미륵사지"), ("시민 간담회", "01-08", "16:00", "시청")]
        for a, b in (("1.", "2."), ("1)", "2)"), ("(1)", "(2)"), "①②", "❶❷", "--", "··", "○○", "◦◦", "□□", "■■", "▶▶", "ㅇㅇ"):
            for x, y in (("[1. 5.(화)] 14:00 석탑 점검 / 미륵사지", "[1. 8.(금)] 16:00 시민 간담회 / 시청"), ("5일(화) 14:00 석탑 점검(미륵사지)", "8일(금) 16:00 시민 간담회(시청)"),
                         ("1. 5.(화) 14:00 석탑 점검, 미륵사지", "1. 8.(금) 16:00 시민 간담회, 시청"), ("1. 5.(화)\t14:00\t석탑 점검\t미륵사지", "1. 8.(금)\t16:00\t시민 간담회\t시청"),
                         ("석탑 점검, 1. 5.(화) 14:00, 미륵사지", "시민 간담회, 1. 8.(금) 16:00, 시청"), ("석탑 점검 : 1. 5.(화) 14:00, 미륵사지", "시민 간담회 : 1. 8.(금) 16:00, 시청"),
                         ("'27. 1. 5.(화) 14:00 / 석탑 점검 / 미륵사지", "'27. 1. 8.(금) 16:00 / 시민 간담회 / 시청"), ("석탑 점검 '27. 1. 5.(화) 14:00 미륵사지", "시민 간담회 '27. 1. 8.(금) 16:00 시청")):
                self.rows("%s %s\n%s %s" % (a, x, b, y), want)
                for its in self.titles("%s %s\n - 내용 : 추진상황 보고\n%s %s\n - 참석 : 시장님" % (a, x, b, y), [w[0] for w in want]):
                    self.assertEqual([(i["title"], (i.get("date") or "")[5:], i.get("time") or "", i.get("place") or "") for i in its], want)
                    self.assertEqual([i["lines"] for i in its], [[("내용", "추진상황 보고")], [("참석", "시장님")]])

    def test_places_next_to_the_date(self):
        """제목 아래의 '날짜 시각 장소' 줄: 관·실·장으로 끝나지 않는 이름도 장소다"""
        for p in ("왕궁리유적", "금마면 행정복지센터(2층)", "온라인(Zoom)", "솜리마루", "각 읍면동", "보석박물관 주차장", "웅포 곰개나루", "예술의전당 대공연장", "시청 2층", "익산역 광장", "미륵사지"):
            for st in ("❶ 석탑 점검\n - 1. 5.(화) 14:00, %s", "❶ 석탑 점검\n1/5 14:00 %s\n - 내용 : 추진상황 보고", "석탑 점검\n - 1월 5일 14:00, %s", "석탑 점검\n1. 5.(화) 14:00 %s", "❶ 석탑 점검\n  : 1. 5.(화) 14:00, %s",
                       "❶ 석탑 점검\n ◦ 1월 5일 14:00 / %s", "석탑 점검\n1. 5.(화) 14:00\n%s\n - 내용 : 추진상황 보고", "· 석탑 점검\n일시 1. 5.(화) 14:00\n장소 %s\n - 내용 : 추진상황 보고", "1. 5.(화) 14:00 / 석탑 점검 / %s", "1. 5.(화) 14:00 / %s / 석탑 점검",
                       "석탑 점검(일시 : 1. 5.(화) 14:00, 장소 : %s)", "1) 석탑 점검(일시 : 1. 5.(화) 14:00, 장소 : %s)", "- 석탑 점검\n1. 5.(화) 14:00 %s\n- 간담회\n1. 6.(수) 10:00 시청"):
                for its in self.both(st % p):
                    self.assertEqual((its[0]["title"], its[0].get("date"), its[0].get("time"), its[0].get("place"), len(its)), ("석탑 점검", "2027-01-05", "14:00", p, 2 if "간담회" in st else 1), st % p)
        for v in ("예정", "우천 시 취소", "시장님 참석", "주민 30명", "집결", "2시간 소요", "이후", "변경 가능"):
            for st in ("❶ 석탑 점검\n - 1. 5.(화) 14:00, %s", "❶ 석탑 점검\n - 1. 5.(화) 14:00 %s\n - 장소 : 미륵사지"):
                for its in self.both(st % v):
                    self.assertEqual((its[0]["date"], its[0]["time"], its[0]["place"]), ("2027-01-05", "14:00", "미륵사지" if "장소" in st else ""), st % v)
        self.titles("찾아가는 박물관 교실\n찾아가는 문화마당\n직거래 장터\n시민 정원사 양성", ["찾아가는 박물관 교실", "찾아가는 문화마당", "직거래 장터", "시민 정원사 양성"])
        self.rows("1. 5.(화) 11:00 / 찾아가는 박물관 교실 / 왕궁리유적\n1. 6.(수) 15:00 / 왕궁리유적 / 10대 뉴스 발표", [("찾아가는 박물관 교실", "01-05", "11:00", "왕궁리유적"), ("10대 뉴스 발표", "01-06", "15:00", "왕궁리유적")])

    def test_jeonju_is_not_last_week(self):
        """'국립전주박물관' · '전주 한옥마을' 의 전주는 지난주가 아니다"""
        for p in ("국립전주박물관 강당", "전주 한옥마을", "전주시청", "전주"):
            for st in ("석탑 점검 : 화요일 14:00, %s", "❶ 석탑 점검\n ◦ 일시 : 화요일 14:00\n ◦ 장소 : %s", "❶ 석탑 점검\n ◦ 일시/장소 : 5일(화) 14:00 / %s", "- 화요일 14:00 석탑 점검(%s)", "❶ 석탑 점검\n - 화요일 14:00, %s", "석탑 점검 - 5일(화) 14:00, %s"):
                self.rows(st % p, [("석탑 점검", "01-05", "14:00", p)])
        for v in ("전주 화요일 14:00", "차주 화요일 14:00"):
            for its in self.both("❶ 석탑 점검\n ◦ 일시 : " + v):
                self.assertFalse(its[0].get("date"), v)
        for its in self.both("1. 8.(금) 16:00 보존처리 자문(국립전주박물관 강당)"):
            self.assertEqual((its[0]["title"], its[0]["place"]), ("보존처리 자문", "국립전주박물관 강당"))
            self.assertNotEqual((its[0]["dept"], its[0]["staff"]), ("국립전주박물관", "강당"))

    def test_titles_that_look_like_places(self):
        """'찾아가는 영화관' · '생활문화 한마당' 은 행사 이름 / '문화체육관광부(세종)' 은 장소"""
        for t in ("찾아가는 영화관", "생활문화동호회 한마당", "문화가 있는 날", "한복 입는 날", "백제문화 미디어아트"):
            for p in ("문화체육관광부(세종)", "본청 대회의실", "정부세종청사", "함열읍 행정복지센터"):
                for st in ("{1} / {0} / {2}", "{1} / {2} / {0}", "{0} / {1} / {2}", "{1}\t{0}\t{2}", "{1} {0}({2})", "{1} {0}, {2}", "{1} {0} - {2}", "{0} : {1}, {2}", "{0} ({1} / {2})", "1. {1} {0}({2})"):
                    self.rows(st.format(t, "1. 5.(화) 14:00", p), [(t, "01-05", "14:00", p)])
        # 제목·장소가 모두 낯선 말이면 다른 줄의 차례를 따른다
        self.rows("1. 5.(화) 14:00 / 본청 대회의실 / 석탑 점검\n1. 6.(수) 10:00 / 고스락 / 백제문화 미디어아트\n1. 7.(목) 10:00 / 서동생가터 / 별빛 산책",
                  [("석탑 점검", "01-05", "14:00", "본청 대회의실"), ("백제문화 미디어아트", "01-06", "10:00", "고스락"), ("별빛 산책", "01-07", "10:00", "서동생가터")])
        self.rows("1. 5.(화) 14:00 / 석탑 점검 / 본청 대회의실\n1. 6.(수) 10:00 / 별빛산책 / 함라 삼부잣집 마당", [("석탑 점검", "01-05", "14:00", "본청 대회의실"), ("별빛산책", "01-06", "10:00", "함라 삼부잣집 마당")])
        self.rows("❶ 별빛 산책\n10일(일) 12:00 아가페정원", [("별빛 산책", "01-10", "12:00", "아가페정원")])
        for a, b in (("1. 문화유산과", "2. 관광과"), ("□ 문화유산과", "□ 관광과"), ("① 문화유산과", "② 관광과"), ("○ 문화유산과", "○ 관광과"), ("[문화유산과]", "[관광과]"), ("【문화유산과】", "【관광과】"), ("<문화유산과>", "<관광과>"), ("문화유산과 :", "관광과 :"),
                     ("□ 문화유산과 주요일정", "□ 관광과 주요일정"), ("문화유산과", "관광과")):
            for x, y in (("1. 5.(화) 14:00 석탑 점검", "1. 6.(수) 10:00 시민 간담회"), ("- 석탑 점검 : 1. 5.(화) 14:00", "- 시민 간담회 : 1. 6.(수) 10:00"), (" - 1. 5.(화) 14:00 석탑 점검", " - 1. 6.(수) 10:00 시민 간담회"),
                         ("❶ 석탑 점검\n ◦ 일시 : 1. 5.(화) 14:00", "❷ 시민 간담회\n ◦ 일시 : 1. 6.(수) 10:00"), ("석탑 점검\n ◦ 일시 : 1. 5.(화) 14:00", "시민 간담회\n ◦ 일시 : 1. 6.(수) 10:00")):
                for sep in ("\n", "\n\n"):
                    t = a + "\n" + x + sep + b + "\n" + y
                    self.rows(t, [("석탑 점검", "01-05", "14:00", ""), ("시민 간담회", "01-06", "10:00", "")])
                    for its in self.both(t):
                        self.assertEqual([i["dept"] for i in its], ["문화유산과", "관광과"], t)

    def test_several_days_in_one_line(self):
        """'1. 5.(화), 1. 7.(목) 14:00 석탑 점검' 처럼 날짜를 여럿 적은 한 줄 — 날마다 주요일정 한 줄"""
        import datetime
        from hwpgen import weekly
        mon = datetime.date(2027, 1, 4)
        for days in ("1. 5.(화), 1. 7.(목) 14:00", "1. 5.(화), 7.(목) 14:00", "1. 5.(화)·1. 7.(목) 14:00", "1/5(화), 1/7(목) 14:00", "1. 5.(화) 및 1. 7.(목) 14:00"):
            for st in ("{0} 석탑 점검 / 미륵사지", "{0} 석탑 점검(미륵사지)", "{0} 석탑 점검, 미륵사지", "석탑 점검 : {0}, 미륵사지", "석탑 점검 {0} 미륵사지", "석탑 점검({0}, 미륵사지)", "석탑 점검 / {0} / 미륵사지",
                       "{0} / 석탑 점검 / 미륵사지", "{0}\t석탑 점검\t미륵사지", "석탑 점검\n{0}\n미륵사지", "{0}\n석탑 점검\n미륵사지", "석탑 점검\n{0}, 미륵사지", "❶ 석탑 점검\n ◦ 일시 : {0}\n ◦ 장소 : 미륵사지",
                       "1. 석탑 점검\n - {0}, 미륵사지"):
                one = st.format(days)
                two = "{0} / 시민 간담회 / 시청" if one.startswith(days) and " / " in one else "시민 간담회 / {0} / 시청" if " / " in one and "\n" not in one else st.replace("석탑 점검", "시민 간담회").replace("미륵사지", "시청")
                for t, n in ((one, 1), (one + "\n\n" + two.format("1. 6.(수) 10:00"), 2), (two.format("1. 6.(수) 10:00") + "\n\n" + one, 2)):
                    for its in self.both(t):
                        self.assertEqual(sorted(i["title"] for i in its), ["석탑 점검", "시민 간담회"][:n], t)
                        got = [(e["title"], e["date"], e["time"], e["place"]) for e in weekly.week_events(its, mon)[0]]
                        self.assertEqual(got, [("석탑 점검", "2027-01-05", "14:00", "미륵사지")] + [("시민 간담회", "2027-01-06", "10:00", "시청")] * (n - 1) + [("석탑 점검", "2027-01-07", "14:00", "미륵사지")], t)

    def test_rows_without_a_date(self):
        """칸으로 나눠 적은 줄들 가운데 날짜를 정하지 않은 줄도 사라지지 않는다"""
        for t in ("석탑 점검 / 매주 화요일 / 미륵사지\n시민 간담회 / 1. 6.(수) 10:00 / 시청", "시민 간담회 / 1. 6.(수) 10:00 / 시청\n석탑 점검 / 추후 확정 / 미륵사지", "시민 간담회\t1. 6.(수) 10:00\t시청\n석탑 점검\t미정\t미륵사지\n",
                  "1. 석탑 점검 / 일정 협의 중 / 미륵사지\n2. 시민 간담회 / 1. 6.(수) 10:00 / 시청"):
            for its in self.both(t):
                got = sorted((i["title"], i.get("date"), i.get("place")) for i in its)
                self.assertEqual(got, [("석탑 점검", None, "미륵사지"), ("시민 간담회", "2027-01-06", "시청")], t)
                self.assertEqual(len([i for i in its if i["title"] == "석탑 점검"][0]["lines"]), 1, t)
        self.rows("1. 6.(수) 10:00 / 시민 간담회 / 시청\n석탑 점검 1. 5.(화) 14:00 미륵사지\n1. 7.(목) 10:00 / 용역 보고회 / 상황실",
                  [("시민 간담회", "01-06", "10:00", "시청"), ("석탑 점검", "01-05", "14:00", "미륵사지"), ("용역 보고회", "01-07", "10:00", "상황실")])

    def test_short_dates(self):
        """'1/4~1/8' · '석탑 점검 (월)' · '월 - 석탑 점검' """
        for its in self.both("1/4~1/8 석탑 점검 미륵사지\n1/6 시민 간담회 시청"):
            self.assertEqual([(i["title"], i["date"], i.get("end_date"), i["place"]) for i in its],
                             [("석탑 점검", "2027-01-04", "2027-01-08", "미륵사지"), ("시민 간담회", "2027-01-06", None, "시청")])
        for t in ("석탑 점검 (월)\n시민 간담회 (화)\n용역 보고회 (수)", "석탑 점검(월)\n시민 간담회(화)\n용역 보고회(수)", "월 - 석탑 점검\n화 - 시민 간담회\n수 - 용역 보고회", "- 석탑 점검(월)\n- 시민 간담회(화)\n- 용역 보고회(수)"):
            self.rows(t, [("석탑 점검", "01-04", "", ""), ("시민 간담회", "01-05", "", ""), ("용역 보고회", "01-06", "", "")])

    def test_sentences(self):
        """'… 있습니다' · '… 입니다' 로 적은 일정과 맨 끝의 부탁 말"""
        want = [("석탑 점검", "01-05", "14:00", "미륵사지"), ("시민 간담회", "01-06", "10:00", "시청")]
        for a, b in (("1. 5.(화) 14:00 석탑 점검(미륵사지)입니다.", "1. 6.(수) 10:00 시민 간담회(시청)입니다."), ("1. 5.(화) 14:00 미륵사지에서 석탑 점검이 있습니다.", "1. 6.(수) 10:00 시청에서 시민 간담회가 있습니다."),
                     ("1. 5.(화) 14:00 미륵사지에서 석탑 점검 예정입니다", "1. 6.(수) 10:00 시청에서 시민 간담회 예정입니다"), ("화요일 14시 미륵사지에서 석탑 점검 있음", "수요일 10시 시청에서 시민 간담회 있음"),
                     ("석탑 점검을 실시합니다.\n1. 5.(화) 14:00\n미륵사지", "시민 간담회를 개최합니다.\n1. 6.(수) 10:00\n시청"), ("석탑 점검을 실시합니다.\n일시 : 1. 5.(화) 14:00\n장소 : 미륵사지", "시민 간담회를 개최합니다.\n일시 : 1. 6.(수) 10:00\n장소 : 시청")):
            for sep in ("\n", "\n\n"):
                self.rows(a + sep + b, want)
                self.rows("다음 주 일정 보내드립니다.\n" + a + sep + b + "\n확인 부탁드립니다.", want)
        self.rows("❶ 석탑 점검\n ◦ 일시 : 1. 5.(화) 14:00\n ◦ 장소 : 미륵사지\n\n많은 참석 바랍니다.", want[:1])

    def test_group_headings(self):
        """'□ 주요 행사' · '1. 이번 주 추진계획' · '[시장님 참석 행사]' 처럼 묶음 이름 아래에 늘어놓은 일정"""
        A, B, C = ("석탑 점검", "01-05", "14:00", "미륵사지"), ("시민 간담회", "01-06", "10:00", "시청"), ("용역 보고회", "01-07", "10:00", "상황실")
        when = {A[0]: "1. 5.(화) 14:00", B[0]: "1. 6.(수) 10:00", C[0]: "1. 7.(목) 10:00"}
        forms = ("○ {0}\n  - 일시 : {1}\n  - 장소 : {2}", "{n}. {0}\n  - 일시 : {1}\n  - 장소 : {2}", "{n}) {0}\n  - 일시 : {1}\n  - 장소 : {2}", "- {1} {0} / {2}", "○ {1} {0}({2})", "- {0} : {1}, {2}", "○ {0} / {1} / {2}",
                 "- {0}({1}, {2})", "○ {0}\n  - {1}, {2}", "○ {0} (일시 : {1}, 장소 : {2})", "{g}. {0}\n  - 일시 : {1}\n  - 장소 : {2}", "- {0}\n   · 일시 : {1}\n   · 장소 : {2}")
        heads = (("□ 주요 행사", "□ 이번 주 추진계획"), ("1. 주요 행사", "2. 주요 업무"), ("Ⅰ. 주요 행사", "Ⅱ. 기타 사항"), ("[시장님 참석 행사]", "[국장님 참석 행사]"), ("<시장님 참석>", "<국장님 참석>"), ("◆ 금주 주요업무", "◆ 차주 계획"),
                 ("가. 주요 행사", "나. 협조 사항"), ("■ 행사 일정", "■ 회의 일정"), ("❶ 주요 행사", "❷ 당면 현안"))
        for g1, g2 in heads:
            for st in forms:
                if st.startswith("{n}. ") and g1.startswith("1") or st.startswith("{g}") and g1.startswith("가"):
                    continue
                for ind in (" ", ""):
                    if not ind and st[0] in "-○" and st[0] == g1[0]:
                        continue

                    def item(e, n):
                        return "\n".join(ind + x for x in st.format(e[0], when[e[0]], e[3], n=n, g="가나다"[n - 1]).split("\n"))
                    for sep in ("\n", "\n\n"):
                        self.rows(g1 + "\n" + item(A, 1) + "\n" + item(B, 2) + sep + g2 + "\n" + item(C, 1), [A, B, C])
                    self.rows(g1 + "\n" + item(A, 1) + "\n" + item(B, 2), [A, B])
                    self.rows("문화유산과 주간업무\n\n" + g1 + "\n" + item(A, 1) + "\n" + item(B, 2) + "\n" + g2 + "\n" + item(C, 1), [A, B, C])

    def test_group_names_that_are_events(self):
        """바로 아래에 일시가 오면 묶음 이름이 아니라 행사 이름이다 / 날짜 없는 묶음은 그대로 둔다"""
        for g in ("□ 주간 업무", "1. 업무 추진 회의", "❶ 주요 업무 회의", "□ 주요 행사", "○ 추진계획"):
            for x in (" ◦ 일시 : 1. 5.(화) 14:00\n ◦ 장소 : 시청", " - 1. 5.(화) 14:00, 시청", " - 1. 5.(화) 14:00\n - 시청", " - 1. 5.(화) 14:00 / 시청"):
                for its in self.both(g + "\n" + x + "\n - 내용 : 추진상황 점검"):
                    self.assertEqual([(i["date"], i["time"], i["place"]) for i in its], [("2027-01-05", "14:00", "시청")], g + x)
                    self.assertEqual([re.sub(r"\W", "", i["title"]) for i in its], [re.sub(r"[^가-힣]", "", g)])
        self.rows("□ 주요 행사\n ○ 1. 5.(화)\n  - 14:00 석탑 점검 / 미륵사지\n  - 16:00 시민 간담회 / 시청\n ○ 1. 6.(수)\n  - 10:00 용역 보고회 / 상황실",
                  [("석탑 점검", "01-05", "14:00", "미륵사지"), ("시민 간담회", "01-05", "16:00", "시청"), ("용역 보고회", "01-06", "10:00", "상황실")])
        for a, b, c in (("□", "□", "○"), ("❶", "❷", "◦"), ("1.", "2.", "○"), ("1.", "2.", "-")):
            for name in ("추진계획", "향후계획", "세부 일정"):
                for its in self.both("%s 석탑 점검\n %s 일시 : 1. 5.(화) 14:00\n %s %s\n  - 1. 8.(금) 14:00 결과 보고\n  - 1. 11.(월) 10:00 현장 설명회\n%s 협조 사항\n - 홍보물 배부\n - 주차 안내" % (a, c, c, name, b)):
                    self.assertEqual([i["title"] for i in its], ["석탑 점검", "협조 사항"])
                    self.assertEqual(its[0]["date"], "2027-01-05")
                    self.assertEqual([v for _l, v in its[0]["lines"]][-2:], ["1. 8.(금) 14:00 결과 보고", "1. 11.(월) 10:00 현장 설명회"])
                    self.assertEqual([v for _l, v in its[1]["lines"]], ["홍보물 배부", "주차 안내"])

    def test_groups_in_dept_sections(self):
        """과 이름 아래에 묶음 이름, 그 아래에 일정을 늘어놓은 글 — 묶음 하나에 일정이 하나뿐이어도, 묶음 이름만 다른 과에 또 나와도"""
        A, B, C = ("석탑 점검", "01-05", "14:00", "미륵사지"), ("시민 간담회", "01-06", "10:00", "시청"), ("용역 보고회", "01-07", "10:00", "상황실")
        when = {A[0]: "1. 5.(화) 14:00", B[0]: "1. 6.(수) 10:00", C[0]: "1. 7.(목) 10:00"}
        for g1, g2 in (("□ 주요 행사", "□ 협조 사항"), ("1) 금주 주요업무", "2) 기타 사항"), ("【주요 회의】", "【협조 사항】"), ("[시장님 참석]", "[기타]"), ("주요 행사", "협조 사항"), ("Ⅰ. 주요 업무", "Ⅱ. 당면 현안")):
            for st in ("- {1} / {2} / {0}", "- {1} {0} / {2}", "○ {0}, {1}, {2}", "- 행사명 : {0} / 일시 : {1} / 장소 : {2}", "가. {1} / {2} / {0}", "○ {0}\n  - 일시 : {1}\n  - 장소 : {2}",
                       "- {0}\t{1}\t{2}", "- [{1}] {0} / {2}", "- {0}\n   - {1}, {2}"):
                a, b, c = (st.format(e[0], when[e[0]], e[3]) for e in (A, B, C))
                c = c.replace("가.", "나.")
                for head in ("", "다음 주 주요 일정\n", "문화유산과 주간업무\n\n", "안녕하세요. 다음 주 일정 보내드립니다.\n"):
                    for gap in ("\n", "\n\n"):
                        t = head + gap.join(("체육진흥과", g1 + "\n" + a + "\n   - 내용 : 추진상황 보고", "관광과", g1 + "\n" + b + "\n" + c, g2 + "\n - 홍보물 배부\n - 주차 안내"))
                        for its in self.both(t):
                            self.assertEqual([(i["title"], i["date"][5:], i["time"], i["place"], i["dept"], [v for _l, v in i["lines"]]) for i in its[:3]],
                                             [A + ("체육진흥과", ["추진상황 보고"]), B + ("관광과", []), C + ("관광과", [])], t)
                            self.assertEqual([(i.get("date"), [v for _l, v in i["lines"]]) for i in its[3:]], [(None, ["홍보물 배부", "주차 안내"])], t)

    def test_groups_with_events_and_tasks(self):
        """한 묶음에 칸을 나눠 적은 일정과 날짜 없는 할 일이 섞여 있어도 둘 다 남는다"""
        for g in ("□ 주요업무 추진계획", "[금주 주요업무]", "1. 주요 업무"):
            for st in ("- 1. 5.(화) 14:00 / 미륵사지 / 석탑 점검\n   - 내용 : 추진상황 보고\n - 1. 6.(수) 10:00 / 시청 / 시민 간담회", "- 석탑 점검 / 1. 5.(화) 14:00 / 미륵사지\n   - 추진상황 보고\n - 시민 간담회 / 1. 6.(수) 10:00 / 시청",
                       "- 1. 5.(화) 14:00 석탑 점검 / 미륵사지\n   - 추진상황 보고\n - 1. 6.(수) 10:00 시민 간담회 / 시청"):
                for its in self.titles(g + "\n " + st + "\n - 홍보물 배부 협조\n - 주차장 이용 안내", ["석탑 점검", "시민 간담회", "홍보물 배부 협조", "주차장 이용 안내"]):
                    self.assertEqual([(i.get("date"), i.get("time"), i.get("place") or "", [v for _l, v in i["lines"]]) for i in its],
                                     [("2027-01-05", "14:00", "미륵사지", ["추진상황 보고"]), ("2027-01-06", "10:00", "시청", []), (None, None, "", []), (None, None, "", [])], g + st)

    def test_messages_for_dates_that_do_not_exist(self):
        for s in ("2026. 2. 30.", "20260230", "26.13.45", "2026-04-31", "2. 30.", "13/45"):
            with self.assertRaisesRegex(ValueError, "없는 날짜예요"):
                T.parse_date(s)

    def test_long_documents_of_any_kind(self):
        """일정이 아닌 긴 글(설명 문장·과 이름과 머리글의 되풀이·빈칸)을 골라도 멈추거나 오류가 나지 않는다"""
        for t in ("문화유산과 업무 추진상황 보고 문단입니다. 세부 내용은 붙임과 같습니다.\n", "확인 부탁드립니다.\n", "주요 업무\n문화유산과\n", "□ 주요 행사\n ○ 기타 사항\n", "1. 주요 업무\n 가. 주요 행사\n  1) 협조 사항\n",
                  "주요 업무\n", "1. 5.(화), ", "- ", "[", "(", "석탑 점검 / ", "14:00 ", "문화유산과 ", "❶ "):
            started = time.time()
            self.both(t * 1500)
            self.assertLess(time.time() - started, 20, t)
        for t in ("", "\n \n", "- - - -", "ㅡㅡㅡ", "나) ▶ \n  시청", "①", "【】", "\u200b\n1. ", "※", "/ / /", "일시 :", "장소 :\n일시 :"):
            for its in self.both(t):
                self.assertTrue(all(i["title"].strip() for i in its), t)

    def test_sentences_after_the_last_event(self):
        """맨 끝의 인사·부탁 말은 빼고, 행사를 설명한 문장은 남긴다"""
        for tail, kept in (("확인 부탁드립니다.", []), ("많은 참석 바랍니다.\n감사합니다.", []), ("이상 보고드립니다.", []), ("궁금한 점은 연락 주세요~", []),
                           ("주민 300명이 참석할 것으로 예상됩니다.", ["주민 300명이 참석할 것으로 예상됩니다."]), ("참가자에게 기념품을 드립니다.\n확인 부탁드립니다.", ["참가자에게 기념품을 드립니다."])):
            for its in self.titles("석탑 점검\n - 일시 : 1. 5.(화) 14:00\n - 장소 : 미륵사지\n - 내용 : 추진상황 보고\n" + tail, ["석탑 점검"]):
                self.assertEqual([v for _l, v in its[0]["lines"]], ["추진상황 보고"] + kept)

    def test_everything_indented(self):
        """문서의 들여 쓴 부분만 고르거나 머리글·과 이름 아래에 모두 들여 쓴 글 — 맨 앞에서 시작하는 글과 똑같이 읽는다"""
        A, B, C = ("석탑 점검", "1. 5.(화) 16:30", "미륵사지"), ("시민 간담회", "1. 6.(수) 13:00", "시청"), ("용역 보고회", "1. 7.(목) 10:00", "상황실")
        want = [("석탑 점검", "01-05", "16:30", "미륵사지"), ("시민 간담회", "01-06", "13:00", "시청"), ("용역 보고회", "01-07", "10:00", "상황실")]
        for head in ("", "주요 일정\n", "다음 주 주요 일정\n", "문화유산과\n", "문화유산과 주간업무\n\n", "□ 주요 행사\n", "주요 일정\n문화유산과\n"):
            for marks in ("---", "○○○", ("", "", ""), ("가.", "나.", "다."), ("1.", "2.", "3.")):
                for st in ("{0} - {1}, {2}", "{1} {0} / {2}", "{1} / {2} / {0}", "{0} : {1}, {2}", "{0}\n{i}  - 일시 : {1}\n{i}  - 장소 : {2}", "{0}\n{i}{1}\n{i}{2}"):
                    for ind in (" ", "    ", "\t"):
                        a, b, c = (ind + (m + " " + st.format(*e, i=ind)).strip() for m, e in zip(marks, (A, B, C)))
                        self.rows(head + "\n".join((a, b, c)), want)
                        self.rows(head + "\n".join((a, ind + "  - 내용 : 추진상황 보고", b, c, ind + "  - 내용 : 추진상황 보고")), want)

    def test_attendance_and_request_lines(self):
        """일정 끝에 적은 '참석 : 국장님' · '시장님 참석' · '공지 : 참석 요청' 은 묶음 이름도 장소도 아니다"""
        want = [("석탑 점검", "01-05", "16:30", "미륵사지"), ("시민 간담회", "01-06", "13:00", "시청"), ("용역 보고회", "01-07", "10:00", "상황실")]
        ev = [("석탑 점검", "1. 5.(화) 16:30", "미륵사지"), ("시민 간담회", "1. 6.(수) 13:00", "시청"), ("용역 보고회", "1. 7.(목) 10:00", "상황실")]
        notes = ("참석 : 국장님", "참석 : 시장님, 부시장님", "기타 : 협조 사항", "공지 : 참석 요청", "내용 : 사업 추진계획", "시장님 참석", "국장님 참석 예정", "홍보 협조 요청")
        for marks, body, sub in ((("❶", "❷", "❸"), "일시 : {1}\n장소 : {2}", ""), (("❶", "❷", "❸"), " ◦ 일시 : {1}\n ◦ 장소 : {2}", "   "), (("1.", "2.", "3."), " - 일시 : {1}\n - 장소 : {2}", " - "),
                                 (("□",) * 3, "○ 일시 : {1}\n○ 장소 : {2}", "  "), (("가.", "나.", "다."), " - 일시 : {1}\n - 장소 : {2}", "  ")):
            for head in ("", "다음 주 주요 일정\n", "문화유산과\n"):
                for gap in ("\n", "\n\n"):
                    for note in notes:
                        for where in ((0,), (1,), (0, 1, 2)):
                            text = head + gap.join(marks[k] + " " + ("{0}\n" + body).format(*e) + ("\n" + sub + note if k in where else "") for k, e in enumerate(ev))
                            for items in self.rows(text, want):
                                said = [note.split(" : ")[-1] in " ".join(v for _l, v in i["lines"]) for i in items]
                                self.assertEqual(said, [k in where for k in range(3)], text)
        items = W.parse_rough_plan("❶ 석탑 점검\n일시 : 1. 5.(화) 16:30\n장소 : 미륵사지\n참석 : 국장님\n\n❷ 시민 간담회\n일시 : 1. 6.(수) 13:00\n장소 : 시청", "", "", "", self.MON)
        self.assertEqual([e["attend"] for e in W.week_events(items, self.MON)[0]], ["참석", ""])

    def test_date_and_time_on_two_lines_before_the_title(self):
        want = [("석탑 점검", "01-05", "14:00", "미륵사지"), ("시민 간담회", "01-06", "10:00", "시청")]
        for gap in ("\n", "\n\n"):
            self.rows("1. 5.(화)\n14:00\n석탑 점검\n미륵사지" + gap + "1. 6.(수)\n10:00\n시민 간담회\n시청", want)
            self.rows("1. 5.(화)\n14:00\n석탑 점검\n장소 : 미륵사지" + gap + "1. 6.(수)\n10:00\n시민 간담회\n장소 : 시청", want)
        self.rows("1. 5.(화)\n14:00\n석탑 점검\n미륵사지\n16:00\n시민 간담회\n시청", [want[0], ("시민 간담회", "01-05", "16:00", "시청")])
        self.rows("1. 5.(화)\n14:00\n석탑 점검\n미륵사지\n1. 6.(수) 10:00\n시민 간담회\n시청", want)
        self.rows("1. 5.(화) 14:00\n석탑 점검\n미륵사지\n1. 6.(수)\n10:00\n시민 간담회\n시청", want)
        self.rows("1. 5.(화)\n석탑 점검\n14:00\n미륵사지\n1. 6.(수)\n10:00\n시민 간담회\n시청", want)

    def test_label_cells_and_value_cells_on_separate_lines(self):
        """행사개요 표를 고르면 '일시' 와 '1. 5.(화) 14:00' 이 한 줄씩 나뉘어 온다"""
        events = [("석탑 점검", "1. 5.(화) 14:00", "미륵사지", ["추진상황 보고", "의견 수렴"], "관계 공무원 20명"), ("시민 간담회", "1. 6.(수) 10:00", "시청 대회의실", ["안건 설명", "질의응답"], "주민 50명")]
        want = [("석탑 점검", "2027-01-05", "14:00", "미륵사지"), ("시민 간담회", "2027-01-06", "10:00", "시청 대회의실")]
        for names in (("일시", "장소", "내용", "참석"), ("일 시", "장 소", "주요내용", "참석대상"), ("일시:", "장소:", "내용:", "대상:")):
            for title in ("{t}", "행사명\n{t}", "사 업 명\n{t}", "❶ {t}", "□ {t}", "{n}. {t}", "{n}\n{t}"):
                for mark in ("", "- ", "○ ", "가. "):
                    for order in ("WPCA", "WPC", "PWC", "CWP", "WP"):
                        text = "\n".join("\n".join([title.format(t=t, n=n)] + [{"W": names[0] + "\n" + w, "P": names[1] + "\n" + p, "C": "\n".join([names[2]] + [mark + x for x in c]), "A": names[3] + "\n" + a}[k] for k in order])
                                         for n, (t, w, p, c, a) in enumerate(events, 1))
                        for items in (W.parse_rough_plan(text, "", "", "", self.MON), W.read_plan(text.split("\n"), "문화교육국", self.MON)[0]):
                            self.assertEqual([(i["title"], i.get("date"), i.get("time"), i.get("place")) for i in items], want, text)
                            for item, (_t, _w, _p, c, a) in zip(items, events):
                                said = " ".join(v for _l, v in item["lines"])
                                for x in (c if "C" in order else []) + ([a] if "A" in order else []):
                                    self.assertIn(x, said, text)
        plan = "일정\n1. 5.(화) 14:00\n석탑 점검\n미륵사지"                 # 묶음 이름 아래의 날짜 줄은 값 칸이 아니다
        self.assertEqual(W._label_cells(plan.split("\n"), self.MON), plan.split("\n"))

    def test_date_time_title_and_place_each_on_its_own_line(self):
        events = [("석탑 점검", 1, "14:00", "미륵사지"), ("시민 간담회", 2, "10:00", "시청 대회의실"), ("주민 설명회", 4, "16:30", "금마면 행정복지센터(2층)")]
        marks = (lambda k, n: "", lambda k, n: "- ", lambda k, n: "" if k else "□ ", lambda k, n: "" if k else "%d. " % n, lambda k, n: " - " if k else "□ ", lambda k, n: "  " if k else "")
        for order in (("D", "H", "T", "P"), ("D", "T", "H", "P"), ("D", "T", "P", "H"), ("T", "D", "H", "P"), ("T", "D", "P", "H"), ("T", "P", "D", "H"), ("D", "T", "H, P"), ("D", "T", "H P"), ("T", "D", "H P"), ("D H", "T", "P"), ("T", "D H", "P")):
            for form in ("{0.month}. {0.day}.({1})", "{0.day}일({1})"):
                for mark, count, blank in itertools.product(marks, (1, 2, 3), ("", "\n")):
                    blocks = []
                    for n, (title, after, hour, place) in enumerate(events[:count], 1):
                        day = self.MON + datetime.timedelta(after)
                        cell = {"D": form.format(day, "월화수목금토일"[day.weekday()]), "H": hour, "T": title, "P": place}
                        blocks.append("\n".join(mark(k, n) + re.sub("[DHTP]", lambda m: cell[m[0]], x) for k, x in enumerate(order)))
                    text = ("\n" + blank).join(blocks)
                    want = [(t, (self.MON + datetime.timedelta(d)).isoformat(), h, p) for t, d, h, p in events[:count]]
                    for items in (W.parse_rough_plan(text, "", "", "", self.MON), W.read_plan(text.split("\n"), "문화교육국", self.MON)[0]):
                        self.assertEqual([(i["title"], i.get("date"), i.get("time"), i.get("place")) for i in items], want, text)

    def test_titles_that_start_with_a_number(self):
        """'1. 10주년 기념식' 의 '1. 10' 은 1월 10일이 아니고, 3월에 적은 '1. 9일(화)' 는 3월 9일이다"""
        titles = ("10주년 기념식", "10대 뉴스 발표", "1월 정례조회", "12월 문화가 있는 날", "3.1절 기념식", "2027년 신년인사회", "20명 위촉식", "1차 추경 심의", "1일 명예시장 위촉", "7일간의 역사여행", "5대 사업 점검", "석탑 점검")
        hours, places = ("14:00", "10:00", "16:30"), ("미륵사지", "시청 대회의실", "왕궁리유적")
        for monday in (datetime.date(2027, 1, 4), datetime.date(2027, 3, 8), datetime.date(2026, 11, 9)):
            days = [monday + datetime.timedelta(k) for k in (1, 3, 4)]
            for n in range(len(titles)):
                names = [titles[n], titles[(n + 5) % len(titles)], "용역 보고회"]
                want = [(names[k], days[k].isoformat(), hours[k], places[k]) for k in range(3)]
                for mark in ("%d. ", "%d ", "%d) "):
                    for form in ("{T}\n  {D} {H}\n  {P}\n - 내용 : 추진상황 보고", "{T}\n{D} {H}\n{P}", "{T}\n - 일시 : {D} {H}\n - 장소 : {P}", "{T} / {D} {H} / {P}", "{D} {H} {T} / {P}", "{T}({D} {H}, {P})"):
                        for day in ("{0.month}. {0.day}.({1})", "{0.day}일({1})"):
                            text = "\n".join(mark % (k + 1) + form.format(T=names[k], D=day.format(days[k], "월화수목금토일"[days[k].weekday()]), H=hours[k], P=places[k]) for k in range(3))
                            for items in (W.parse_rough_plan(text, "", "", "", monday), W.read_plan(text.split("\n"), "문화교육국", monday)[0]):
                                self.assertEqual([(i["title"], i.get("date"), i.get("time"), i.get("place")) for i in items], want, text)
        items = W.parse_rough_plan("❶ 석탑 점검\n일시 : 1. 5.(화) 14:00\n내용 : 추진 내용\n  1. 10주년 기념 전시\n  2. 20명 위촉", "", "", "", self.MON)
        self.assertEqual([v for _l, v in items[0]["lines"]], ["추진 내용", "1. 10주년 기념 전시", "2. 20명 위촉"])

    def test_schedule_table_read_back(self):
        """이 프로그램이 만든 주요일정 표를 고르거나 그 파일을 가져오면 같은 일정이 나온다"""
        ev = [dict(date="2027-01-05", time="14:00", title="석탑 점검", place="미륵사지", dept="문화유산과", staff="", phone="", lines=[("참석", "국장님")]),
              dict(date="2027-01-05", time="16:30", title="시민 간담회", place="시청 대회의실", dept="관광과", staff="", phone="", lines=[]),
              dict(date="2027-01-07", time="종일", end_date="2027-01-10", title="유물 이송", place="국립익산박물관", dept="문화유산과", staff="", phone="", lines=[("참석", "국장님")]),
              dict(date="2027-01-08", time="10:00", end_time="12:00", end_date="2027-01-09", title="해설사 교육", place="왕궁리유적", dept="문화예술과", staff="", phone="", lines=[]),
              dict(date="2027-01-10", time="", title="용역 보고회", place="상황실", dept="", staff="", phone="", lines=[("참석", "국장님")])]

        def rows(items):
            return sorted((e["title"], e["date"], e.get("time") or "", e.get("place") or "", e.get("dept") or "", e.get("attend") or "", e.get("note") or "") for e in W.week_events(items, self.MON)[0])
        want = rows([dict(e) for e in ev])
        pkg = registry.load_form("weekly_schedule", ROOTS).render({"org": "문화교육국", "start": self.MON.isoformat(), "events": W.week_events([dict(e) for e in ev], self.MON)[0]})
        cells = [own_text(p) for n in pkg.section_names() for p in pkg.xml(n).iter(HP + "p")]
        table = cells[cells.index("날 짜"):]
        tabs = []
        for tr in next(t for t in pkg.xml(pkg.section_names()[0]).iter(HP + "tbl") if W._is_schedule_table(t)).findall(HP + "tr"):
            tabs.append([""] * 7)
            for tc in tr.findall(HP + "tc"):
                tabs[-1][int(tc.find(HP + "cellAddr").get("colAddr"))] = ptext(tc)
        tabs = ["\t".join(t) for t in tabs]
        filled = [x for x in table if x.strip()]
        for name, lines in (("고른 표", table), ("빈 줄 없이", filled), ("문서 전체", cells), ("머리줄 없이", filled[7:]), ("탭", tabs), ("탭, 머리줄 없이", tabs[1:])):
            for items in self.both("\n".join(lines)):
                self.assertEqual(rows(items), want, name)
                self.assertEqual(len(items), len(ev), name)
        self.assertEqual(rows(W.read_plan(W.plan_text_lines(pkg), "문화교육국", self.MON)[0]), want)                   # 표만 있는 파일
        for whole in (cells, [x.replace("•", "?") for x in cells]):                                                 # 표만 있는 열린 문서
            lines = W.doc_lines("\r\n".join(cells[:cells.index("날 짜")]), "\r\n".join(whole), "문화교육국")
            self.assertEqual(rows(W.read_plan(lines, "문화교육국", self.MON)[0]), want)

        for lines in (filled, tabs):                                                                                # 표를 아무 데서나 잘라 골라도 멈추거나 오류가 나지 않는다
            for n in range(len(lines)):
                for part in (lines[n:], lines[:n], lines[n:n + 1] * 3, lines[n:n + 2] + lines[-1:]):
                    self.assertTrue(all(i["title"].strip() for items in self.both("\n".join(part)) for i in items), part)

        plan = registry.load_form("weekly_plan", ROOTS).render({"org": "문화교육국", "items": [dict(e) for e in ev]})      # 계획과 표가 함께 있으면 한 번씩만
        words = [own_text(p) for n in plan.section_names() for p in plan.xml(n).iter(HP + "p")]
        for lines in (words + cells, cells + words):
            for items in self.both("\n".join(lines)):
                self.assertEqual([i["title"] for i in items], [e["title"] for e in ev])
                self.assertEqual(rows(items), want)

    def test_lettered_lines_with_content(self):
        """'가. 1. 5.(화) 14:00 / 시청 / 위촉식' 아래에 내용 줄을 단 목록 — '나.' 도 따로 된 일정이다"""
        want = [("석탑 점검", "01-05", "14:00", "미륵사지"), ("시민 간담회", "01-06", "10:00", "시청"), ("용역 보고회", "01-07", "10:00", "상황실")]
        evs = (("석탑 점검", "1. 5.(화) 14:00", "미륵사지"), ("시민 간담회", "1. 6.(수) 10:00", "시청"), ("용역 보고회", "1. 7.(목) 10:00", "상황실"))
        for st in ("{1} / {2} / {0}", "{1} {0} / {2}", "{0} ({1} / {2})", "{0} | {1} | {2}", "{1} / {0} / {2}", "{0}, {1}, {2}"):
            a, b, c = (n + st.format(*e) for n, e in zip(("가. ", "나. ", "다. "), evs))
            for t in ("%s\n - 내용 : 추진상황 보고\n%s\n%s" % (a, b, c), "%s\n%s\n  - 추진상황 보고\n%s\n  - 추진상황 보고" % (a, b, c), "체육진흥과\n%s\n  - 내용 : 추진상황 보고\n%s\n%s" % (a, b, c)):
                self.rows(t, want)
        for its in self.titles("석탑 점검\n - 일시 : 1. 5.(화) 14:00\n가. 개요 : 석탑 상태 점검\n나. 1. 8.(금) 14:00 결과 보고", ["석탑 점검"]):
            self.assertEqual(its[0]["lines"], [("개요", "석탑 상태 점검"), ("내용", "나. 1. 8.(금) 14:00 결과 보고")])

    def test_numbers_inside_numbers(self):
        """한 일정의 내용에 두 가지 번호를 겹쳐 적은 글 — 안쪽 번호도 따로 된 일정이 아니다"""
        want = [("개요", "석탑 상태 점검"), ("내용", "추진 경과"), ("착수", "작년 12월"), ("준공", "올해 6월"), ("내용", "규모"), ("석탑", "2동"), ("향후계획", "보수 정비")]
        for top, a, b in (("❶❷", "①②③④", ("1)", "2)")), ("❶❷", ("1)", "2)", "3)", "4)"), "①②"), (("1.", "2."), ("1)", "2)", "3)", "4)"), "①②"), (("1.", "2."), "①②③④", ("(1)", "(2)"))):
            t = "%s 석탑 점검\n ◦ 일시 : 1. 5.(화) 14:00\n %s 개요 : 석탑 상태 점검\n %s 추진 경과\n  %s 착수 : 작년 12월\n  %s 준공 : 올해 6월\n %s 규모\n  %s 석탑 : 2동\n %s 향후 계획 : 보수 정비\n%s 시민 간담회\n ◦ 일시 : 1. 6.(수) 10:00" % (
                top[0], a[0], a[1], b[0], b[1], a[2], b[0], a[3], top[1])
            for its in self.titles(t, ["석탑 점검", "시민 간담회"]):
                self.assertEqual(([(k, re.sub(r"^(?:[①-⑳]|\d\))\s", "", v)) for k, v in its[0]["lines"]], its[1]["lines"]), (want, []), t)

    def test_lines_next_to_a_labelled_line(self):
        """'- 협조 : 관광과' 와 나란한 '- 홍보물 배부' 는 협조가 아니다 / 더 들여 쓴 줄은 그 항목에 딸린 줄이다"""
        for a, b, label in ((" - ", " - ", "내용"), (" ◦ ", " ◦ ", "내용"), (" ◦ ", " - ", "협조"), (" - ", "   - ", "협조"), (" ◦ ", "   ※ ", "협조")):
            for its in self.titles("❶ 석탑 점검\n ◦ 일시 : 1. 5.(화) 14:00\n" + a + "협조 : 관광과\n" + b + "홍보물 배부\n" + b + "주차 안내\n" + a + "규모 : 2동", ["석탑 점검"]):
                self.assertEqual([(k, v.lstrip("※ ")) for k, v in its[0]["lines"]], [("협조", "관광과"), (label, "홍보물 배부"), (label, "주차 안내"), ("규모", "2동")])

    def test_marked_titles_over_plain_lines(self):
        """제목에만 '- ' 를 달고 날짜·장소 줄은 그냥 적은 글"""
        want = [("3.1절 기념행사 준비", "01-04", "10:00", "온라인(Zoom)"), ("2027년 신년인사회", "01-07", "16:30", "상황실"), ("시민 간담회", "01-09", "09:30", "왕궁리유적")]
        for b in ("- ", "· ", "○ ", "ㅇ ", "◦ ", "□ ", "▶ ", ""):
            self.rows("{0}3.1절 기념행사 준비\n1월 4일(월) 10:00~12:00\n온라인(Zoom)\n{0}2027년 신년인사회\n1월 7일(목) 오후 4시 30분\n상황실\n{0}시민 간담회\n1월 9일(토) 09:30~11:00\n왕궁리유적".format(b), want)
        self.rows("□ 수요일\n(1) 11:00 주민 설명회(2차) - 미륵사지\n▷ 금요일\n(2) 13:00 공모사업 심사 - 익산역", [("주민 설명회(2차)", "01-06", "11:00", "미륵사지"), ("공모사업 심사", "01-08", "13:00", "익산역")])

    def test_dept_sections_with_marks(self):
        """과 이름 아래에 글머리·번호를 달아 늘어놓은 일정"""
        want = [("3.1절 기념행사 준비", "01-05", "14:00", "시청"), ("제3회 토론회", "01-06", "10:00", "솜리마루"), ("용역 보고회", "01-07", "16:00", "상황실")]
        evs = (("3.1절 기념행사 준비", "1. 5.(화)", "14:00", "시청"), ("제3회 토론회", "1. 6.(수)", "10:00", "솜리마루"), ("용역 보고회", "1. 7.(목)", "16:00", "상황실"))
        for nums in ("❶❷❸", "①②③", ("1.", "2.", "3."), ("1)", "2)", "1)"), "---", "ㅇㅇㅇ", "◦◦◦", "■■■", "▶▶▶", ("", "", "")):
            for st in ("{0} / {1} {2} / {3}", "{1} {2} / {0} / {3}", "{1} {2} / {3} / {0}", "행사명 : {0} / 일시 : {1} {2} / 장소 : {3}", "{0}(일시 : {1} {2}, 장소 : {3})", "{1}\t{2}\t{0}\t{3}", "{0} : {1} {2}, {3}"):
                a, b, c = ((n + " " + st.format(*e)).strip() for n, e in zip(nums, evs))
                for t in ("체육진흥과\n%s\n%s\n관광과\n%s" % (a, b, c), "체육진흥과\n%s\n%s\n\n관광과\n%s\n - 내용 : 추진상황 보고" % (a, b, c), "문화유산과 주간업무\n\n체육진흥과\n%s\n%s\n\n관광과\n%s\n감사합니다." % (a, b, c)):
                    self.rows(t, want)
                    for its in self.both(t):
                        self.assertEqual([i["dept"] for i in its], ["체육진흥과", "체육진흥과", "관광과"], t)
                for its in self.both("문화유산과 주간업무\n\n%s\n%s\n%s" % (a, b, c)):
                    self.assertEqual([(i["title"], i["date"][5:], i["time"], i["place"], i["dept"]) for i in its], [w + ("문화유산과",) for w in want], (st, nums))

    def test_fields_on_one_line(self):
        """'일시 : … / 장소 : …' 처럼 한 줄에 이어 적은 항목"""
        A, B = ("석탑 점검", "01-05", "14:00", "미륵사지"), ("시민 간담회", "01-06", "10:00", "시청 2층")
        for t in (
                "❶ 석탑 점검\n ◦ 일시 : 1. 5.(화) 14:00 / 장소 : 미륵사지\n❷ 시민 간담회\n ◦ 일시 : 1. 6.(수) 10:00 / 장소 : 시청 2층",
                "❶ 석탑 점검\n ◦ 일시 : 1. 5.(화) 14:00, 장소 : 미륵사지\n❷ 시민 간담회\n ◦ 일시 : 1. 6.(수) 10:00, 장소 : 시청 2층",
                "석탑 점검\n일시: 1. 5.(화) 14:00 장소: 미륵사지\n시민 간담회\n일시: 1. 6.(수) 10:00 장소: 시청 2층",
                "석탑 점검 (일시 : 1. 5.(화) 14:00, 장소 : 미륵사지)\n시민 간담회 (일시 : 1. 6.(수) 10:00, 장소 : 시청 2층)",
                "○ 석탑 점검 - 일 시 : 1. 5.(화) 14:00, 장 소 : 미륵사지\n○ 시민 간담회 - 일 시 : 1. 6.(수) 10:00, 장 소 : 시청 2층",
                "행사명 : 석탑 점검, 일시 : 1. 5.(화) 14:00, 장소 : 미륵사지\n행사명 : 시민 간담회, 일시 : 1. 6.(수) 10:00, 장소 : 시청 2층",
                "❶ 석탑 점검\n ◦ 장소 : 미륵사지 / 일시 : 1. 5.(화) 14:00\n❷ 시민 간담회\n ◦ 장소 : 시청 2층 / 일시 : 1. 6.(수) 10:00",
                "석탑 점검\n - 행사일시 : 1. 5.(화) 14:00\n - 행사장소 : 미륵사지\n시민 간담회\n - 행사일시 : 1. 6.(수) 10:00\n - 행사장소 : 시청 2층",
                "❶ 석탑 점검\n ◦ 일시/장소 : 1. 5.(화) 14:00 / 미륵사지\n❷ 시민 간담회\n ◦ 일시·장소:1. 6.(수) 10:00 / 시청 2층",
                "석탑 점검 - 일시/장소 : 1. 5.(화) 14:00 / 미륵사지\n시민 간담회 - 일시/장소 : 1. 6.(수) 10:00 / 시청 2층",
                "석탑 점검\n - 때 : 1. 5.(화) 14:00\n - 곳 : 미륵사지\n시민 간담회\n - 때 : 1. 6.(수) 10:00\n - 곳 : 시청 2층"):
            with self.subTest(t):
                self.rows(t, [A, B])
                self.assertEqual([i["lines"] for its in self.both(t) for i in its], [[]] * 4)
        for its in self.titles("❶ 석탑 점검\n ◦ 일시 : 1. 5.(화) 14:00 / 장소 : 미륵사지 / 참석 : 시장님 외 20명", ["석탑 점검"]):
            self.assertEqual((its[0]["place"], its[0]["lines"]), ("미륵사지", [("참석", "시장님 외 20명")]))
        for v in ("장소 : 미륵사지(시간 : 14:00 집결)", "내용 : 일시 : 추후 안내", "내용 : 사업 대상 : 100명, 사업 기간 : 1월", "협조 : 관광과 / 담당 : 홍길동"):                   # 나누면 안 되는 줄
            for its in self.titles("❶ 석탑 점검\n ◦ 일시 : 1. 5.(화) 14:00\n ◦ " + v, ["석탑 점검"]):
                self.assertIn(v.split(" : ", 1)[1], [its[0]["place"]] + [x for _l, x in its[0]["lines"]], v)

    def test_items_under_a_day(self):
        """날짜 아래에 시각·장소를 제목에 붙여 적은 목록"""
        rows = [("석탑 점검", "01-05", "14:00", "미륵사지"), ("시민 간담회", "01-05", "16:00", "시청 2층"), ("용역 보고회", "01-06", "10:00", "상황실")]
        for t in (
                "1. 5.(화)\n 1) 석탑 점검 : 14:00, 미륵사지\n 2) 시민 간담회 : 16:00, 시청 2층\n1. 6.(수)\n 1) 용역 보고회 : 10:00, 상황실",
                "○ 1. 5.(화)\n - 석탑 점검(14:00, 미륵사지)\n - 시민 간담회(16:00, 시청 2층)\n○ 1. 6.(수)\n - 용역 보고회(10:00, 상황실)",
                "< 1월 5일(화) >\n- 석탑 점검 (14:00, 미륵사지)\n- 시민 간담회 (16:00, 시청 2층)\n< 1월 6일(수) >\n- 용역 보고회 (10:00, 상황실)",
                "▷ 1/5(화)\n14:00 석탑 점검, 미륵사지\n16:00 시민 간담회, 시청 2층\n▷ 1/6(수)\n10:00 용역 보고회, 상황실",
                "1. 5.(화)\n석탑 점검 14:00 미륵사지\n시민 간담회 16:00 시청 2층\n\n1. 6.(수)\n용역 보고회 10:00 상황실",
                "화요일\n석탑 점검 14:00 미륵사지\n시민 간담회 16:00 시청 2층\n수요일\n용역 보고회 10:00 상황실",
                "[1/5 화] 14:00 석탑 점검(미륵사지)\n[1/5 화] 16:00 시민 간담회(시청 2층)\n[1/6 수] 10:00 용역 보고회(상황실)",
                "석탑 점검(화 14:00, 미륵사지)\n시민 간담회(화 16:00, 시청 2층)\n용역 보고회(수 10:00, 상황실)",
                "석탑 점검 화요일 14:00 미륵사지\n시민 간담회 화요일 16:00 시청 2층\n용역 보고회 수요일 10:00 상황실",
                "석탑 점검 - 5일(화) 14:00, 미륵사지\n시민 간담회 - 5일(화) 16:00, 시청 2층\n용역 보고회 - 6일(수) 10:00, 상황실",
                "석탑 점검 5일 14시 미륵사지\n시민 간담회 5일 16시 시청 2층\n용역 보고회 6일 10시 상황실",
                "1. 5.(화) 14:00 석탑 점검\n             미륵사지\n1. 5.(화) 16:00 시민 간담회\n             시청 2층\n1. 6.(수) 10:00 용역 보고회\n             상황실",
                "○ (석탑 점검) 1. 5.(화) 14:00, 미륵사지\n○ (시민 간담회) 1. 5.(화) 16:00, 시청 2층\n○ (용역 보고회) 1. 6.(수) 10:00, 상황실",
                "□ 석탑 점검\n  : 1. 5.(화) 14:00, 미륵사지\n□ 시민 간담회\n  : 1. 5.(화) 16:00, 시청 2층\n□ 용역 보고회\n  : 1. 6.(수) 10:00, 상황실"):
            with self.subTest(t):
                self.rows(t, rows)
        self.rows("석탑 점검(화 14:00, 미륵사지)\n - 참석 : 시장님\n시민 간담회(화 16:00, 시청 2층)\n - 참석 : 주민 30명", rows[:2])
        self.rows("< 1월 5일(화) >\n- 석탑 점검 (14:00, 미륵사지)\n- 시민 간담회(16:00, 시청 2층)", rows[:2])
        for its in self.titles("1. 5.(화) 14:00 석탑 점검\n - 미륵사지, 시장님 참석\n1. 6.(수) 10:00 시민 간담회\n - 시청, 주민 30명", ["석탑 점검", "시민 간담회"]):
            self.assertEqual([(i["place"], i["lines"]) for i in its], [("미륵사지", [("내용", "시장님 참석")]), ("시청", [("내용", "주민 30명")])])
        for its in self.titles("석탑 점검\n1. 5.(화) 14:00\n시장님 참석\n시민 간담회\n1. 6.(수) 10:00\n국장님 참석", ["석탑 점검", "시민 간담회"]):
            self.assertEqual([(i.get("place") or "", i["lines"]) for i in its], [("", [("내용", "시장님 참석")]), ("", [("내용", "국장님 참석")])])
        for its in self.titles("□ 석탑 점검\n  - 1. 5.(화) 14:00, 미륵사지\n  - 문화유산과 홍길동(5708)", ["석탑 점검"]):
            self.assertEqual([its[0][k] for k in ("dept", "staff", "phone", "place", "lines")], ["문화유산과", "홍길동", "5708", "미륵사지", []])
        self.rows("1. 5.(화) 14:00 진행 상황 보고회\n1. 6.(수) 10:00 실시설계 용역 보고회", [("진행 상황 보고회", "01-05", "14:00", ""), ("실시설계 용역 보고회", "01-06", "10:00", "")])

    def test_rows_and_sections(self):
        """칸을 나눠 적은 줄(칸 차례가 달라도) · 표에서 옮겨 온 줄 · 과 이름 아래에 묶어 적은 목록"""
        A, B = ("석탑 점검", "01-05", "14:00", "미륵사지"), ("시민 간담회", "01-06", "10:00", "시청 2층")
        for t in (
                "1. 5.(화) 14:00 / 미륵사지 / 석탑 점검 / 문화유산과\n1. 6.(수) 10:00 / 시청 2층 / 시민 간담회 / 관광과",
                "석탑 점검 / 1. 5.(화) 14:00 / 문화유산과 / 미륵사지\n시민 간담회 / 1. 6.(수) 10:00 / 관광과 / 시청 2층",
                "○ 문화유산과 / 1. 5.(화) 14:00 / 석탑 점검 / 미륵사지\n○ 관광과 / 1. 6.(수) 10:00 / 시민 간담회 / 시청 2층",
                "석탑 점검 | 1. 5.(화) 14:00 | 미륵사지 | 문화유산과\n시민 간담회 | 1. 6.(수) 10:00 | 시청 2층 | 관광과",
                "1. 5.(화)\t14:00\t석탑 점검\t미륵사지\t문화유산과\n1. 6.(수)\t10:00\t시민 간담회\t시청 2층\t관광과",
                "날짜\t시간\t행사명\t장소\t주관부서\n5일(화)\t14:00\t석탑 점검\t미륵사지\t문화유산과\n6일(수)\t10:00\t시민 간담회\t시청 2층\t관광과",
                "1\t석탑 점검\t1. 5.(화) 14:00\t미륵사지\t문화유산과\n2\t시민 간담회\t1. 6.(수) 10:00\t시청 2층\t관광과",
                "석탑 점검(1. 5. 14:00, 미륵사지, 문화유산과)\n시민 간담회(1. 6. 10:00, 시청 2층, 관광과)",
                "문화유산과\n - 석탑 점검 : 1. 5.(화) 14:00, 미륵사지\n관광과\n - 시민 간담회 : 1. 6.(수) 10:00, 시청 2층",
                "문화유산과\n - 1. 5.(화) 14:00 / 미륵사지 / 석탑 점검\n관광과\n - 1. 6.(수) 10:00 / 시청 2층 / 시민 간담회",
                "문화유산과 : 석탑 점검, 1. 5.(화) 14:00, 미륵사지\n관광과 : 시민 간담회, 1. 6.(수) 10:00, 시청 2층",
                "문화유산과\n석탑 점검\n1. 5.(화) 14:00\n미륵사지\n관광과\n시민 간담회\n1. 6.(수) 10:00\n시청 2층",
                "문화유산과\n1. 석탑 점검\n - 일시 : 1. 5.(화) 14:00\n - 장소 : 미륵사지\n관광과\n1. 시민 간담회\n - 일시 : 1. 6.(수) 10:00\n - 장소 : 시청 2층"):
            with self.subTest(t):
                self.rows(t, [A, B])
                for its in self.both(t):
                    self.assertEqual([i["dept"] for i in its], ["문화유산과", "관광과"])
        self.rows("문화유산과\n - 석탑 점검 : 1. 5.(화) 14:00, 미륵사지\n - 시민 간담회 : 1. 6.(수) 10:00, 시청 2층\n관광과\n - 음식 축제 : 1. 8.(금) 10:00", [A, B, ("음식 축제", "01-08", "10:00", "")])
        self.rows("❶ 석탑 점검 / 1. 5.(화) 14:00 / 미륵사지\n ◦ 내용 : 보수 현황\n❷ 시민 간담회 / 1. 6.(수) 10:00 / 시청 2층\n ◦ 내용 : 의견 수렴", [A, B])
        self.rows("1월 5일 화요일\n - 14:00 / 석탑 점검 / 미륵사지\n1월 6일 수요일\n - 10:00 / 시민 간담회 / 시청 2층", [A, B])
        self.rows("1. 5.(화) 14:00 / 석탑 점검\n1. 6.(수) 10:00 / 시민 간담회", [A[:3] + ("",), B[:3] + ("",)])
        for its in self.titles("1. 5.(화) 14:00 / 석탑 점검 / 솜리마루 / 시장님", ["석탑 점검"]):
            self.assertEqual((its[0]["place"], its[0]["lines"]), ("솜리마루", [("참석", "시장님")]))
        t = "❶ 국가유산 야행 운영(문화유산과)\n ◦ 일시 : 1. 8.(금) 18:00\n ◦ 장소 : 왕궁리 일원\n ◦ 세부일정\n   - 1. 8.(금) 19:00 / 특설무대 / 개막식\n   - 1. 10.(일) 21:00 / 특설무대 / 폐막식"
        self.rows(t, [("국가유산 야행 운영", "01-08", "18:00", "왕궁리 일원")])                       # 한 행사의 세부 일정은 따로 된 일정이 아니다
        for its in self.both(t):
            self.assertIn("1. 10.(일) 21:00 / 특설무대 / 폐막식", " ".join(v for _l, v in its[0]["lines"]))
        self.rows("1. 5.(화) 오전 석탑 점검\n1. 6.(수) 종일 직원 워크숍\n1. 7.(목) 시민 간담회", [("석탑 점검", "01-05", "오전", ""), ("직원 워크숍", "01-06", "종일", ""), ("시민 간담회", "01-07", "", "")])
        self.assertEqual(W.item_lines(self.both("석탑 점검\n일시 : 1. 5.(화) 오전")[0][0]), [("일시", "2027. 1. 5.(화) 오전")])
        for its in self.titles("석탑 점검 1. 5.(화) 14:00 미륵사지 (담당: 홍길동)", ["석탑 점검"]):
            self.assertEqual((its[0]["place"], its[0]["staff"]), ("미륵사지", "홍길동"))
        for its in self.titles("1. 석탑 점검\n - 1. 5.(화) 14:00\n - 미륵사지\n - 시장님 참석\n2. 시민 간담회\n - 1. 6.(수) 10:00\n - 시청 2층", ["석탑 점검", "시민 간담회"]):
            self.assertEqual([(i["place"], i["lines"]) for i in its], [("미륵사지", [("내용", "시장님 참석")]), ("시청 2층", [])])
            self.assertEqual([e["note"] for e in W.extract_events(its)], ["시장 참석", ""])
        for its in self.titles("석탑 점검 및 간담회(1. 5.(화), 1. 6.(수) 14:00)", ["석탑 점검 및 간담회"]):
            self.assertEqual([(e["date"][5:], e["time"]) for e in W.extract_events(its)], [("01-05", "14:00"), ("01-06", "14:00")])

    def test_work_reports_with_covers(self):
        """표지·머리글(회의 일시·장소·국 이름·작성하는 주)이 붙은 업무 자료: 적은 업무만, 적은 그대로 읽는다"""
        covers = ["간부회의 자료\n2027. 1. 4.(월)", "2027. 1. 4.(월) 09:00\n상황실\n간부회의 자료", "주간업무계획\n2027. 1. 4. ~ 1. 10.", "문화교육국\n문화유산과", "【문화교육국】", "1월 업무 추진계획",
                  "2027년 주요업무", "다음 주 주요 일정", "안녕하세요. 문화유산과입니다.", "2027. 1. 4.(월) 14:00\n시청 4층 대회의실\n\n주간업무계획\n2027. 1. 4. ~ 1. 10.", ""]
        titles = ["국가예산 확보 추진", "석탑 보수정비", "종합정비계획 수립 용역", "시민 음악회 개최", "2027년 공모사업 신청", "주간업무 보고회", "3.1절 기념행사 준비", "장소 협의", "주관부서 회의"]
        more = [("추진상황", "부처 방문 협의"), ("공정률", "50%"), ("사업비", "1,200백만원"), ("사업기간", "2027. 1. ~ 12."), ("향후계획", "1월 중 착공"), ("일시", "1. 5.(화) 14:00"), ("장소", "미륵사지"), ("설계심의", "1. 7.(목)")]
        whos = [("", ("", "", "")), ("(문화유산과 홍길동 5708)", ("문화유산과", "홍길동", "5708")), ("(관광과)", ("관광과", "", ""))]
        rnd = random.Random(11)
        for _ in range(300):
            two = rnd.sample(covers, 2)
            text, want, dept = "\n".join(two) + rnd.choice(["\n", "\n\n"]), [], "문화유산과" if any("\n문화유산과" in c for c in two) else ""
            num, mark = rnd.choice(["❶", "1.", "□", "", "(1)"]), rnd.choice([" ◦ ", " - ", "  ○ ", "◦ "])
            for n, t in enumerate(rnd.sample(titles, rnd.randint(2, 5))):
                tail, who = rnd.choice(whos)
                got = rnd.sample(more, rnd.randint(1, 4))
                text += {"❶": chr(0x2776 + n) + " ", "1.": "%d. " % (n + 1), "□": "□ ", "": "", "(1)": "(%d) " % (n + 1)}[num] + t + tail + "\n"
                text += "".join(mark + l + " : " + v + "\n" for l, v in got) + rnd.choice(["", "\n"])
                d = dict(got)
                want.append((t, who[0] or dept, who[1], who[2], "2027-01-05" if "일시" in d else "2027-01-07" if "설계심의" in d else "", d.get("장소", ""),
                             sorted(x for x in got if x[0] not in ("일시", "장소") and (x[0] != "설계심의" or "일시" in d))))
            for its in (W.read_plan(text.split("\n"), "문화교육국", self.MON)[0], W.parse_rough_plan(text, "", "", "", self.MON)):
                self.assertEqual([(i["title"], i.get("dept") or "", i.get("staff") or "", i.get("phone") or "", i.get("date") or "", i.get("place") or "", sorted(i["lines"])) for i in its], want, text)

    def test_whatever_is_written_is_read_back(self):
        """무작위로 만든 일정을 주간업무계획 글로 적고 다시 읽으면 그대로 돌아온다(문서에서 가져오기 · 선택한 글 바꾸기 · 입력 창의 '그 밖의 줄')"""
        titles = ["석탑 보수 현장 점검", "2027 백제문화유산 주간", "3.1절 기념행사 준비 회의", "문화재 야행(夜行) 평가회", "대상 수상작 전시회", "일정 조율 회의",
                  "고도보존 1단계 사업 설명회", "미륵사지 관광지 조성사업(2단계) 착수보고회"]
        places = ["국립익산박물관", "시청 4층 대회의실", "금마면 행정복지센터(2층)", "모현공원 1/2 구역", ""]
        who = [("문화유산과", "홍길동", "5708"), ("문화관광산업과", "김하나", "5711"), ("체육진흥과", "남궁민수", "5802"), ("", "", "")]
        more = [("주최", "익산시, 국립익산박물관"), ("주관", "(사)한국예총"), ("내용", "개막식 14:00, 관람 15:00"), ("내용", "비율 3:1 배분"), ("대상", "시민 누구나"),
                ("참석", "시장님, 국장님"), ("접수기간", "2026. 12. 28.(월) ~ 12. 31.(목)"), ("신청방법", "온라인"), ("비고", "우천 시 연기"), ("총사업비", "12억원")]
        rnd = random.Random(7)
        for _ in range(150):
            items, text = [], ["문화교육국", ""]
            for n in range(rnd.randint(1, 5)):
                d, (dept, staff, phone) = self.MON + datetime.timedelta(days=rnd.randint(-3, 10)), rnd.choice(who)
                it = {"title": rnd.choice(titles), "dept": dept, "staff": staff, "phone": phone, "date": d.isoformat(), "place": rnd.choice(places),
                      "lines": rnd.sample(more, rnd.randint(0, 4))}
                if rnd.random() < .7:
                    it["time"] = "%02d:30" % rnd.randint(7, 19)
                if rnd.random() < .3:
                    it["end_date"] = (d + datetime.timedelta(days=rnd.randint(1, 5))).isoformat()
                items.append(it)
                text.append("%s %s%s" % (chr(0xF02CE + n), it["title"], " (%s %s %s)" % (dept, staff, phone) if dept else ""))
                text += ["◦ %s : %s" % x for x in W.item_lines(it)] + [""]
                self.assertEqual(W.item_lines(dict(it, lines=[], extra="\n".join("%s: %s" % x for x in it["lines"]))), W.item_lines(it))
            for got in self.both("\n".join(text)):
                self.assertEqual([{k: v for k, v in g.items() if v} for g in got], [{k: v for k, v in i.items() if v} for i in items])

    def test_no_working_keys_are_left(self):
        for its in self.both("1. 강좌\n◦ 접수기간 : 1. 4. ~ 1. 6.\n◦ 일시 : 1. 7.(목)\n점검\n일시 1. 8.(금)"):
            self.assertFalse([k for i in its for k in i if k.startswith("_")])


class PressDraftTests(unittest.TestCase):
    """보도자료 초안: 적은 사실이 빠지거나 바뀌지 않고, 조사가 맞아야 한다"""

    def draft(self, text, **k):
        from hwpgen import press
        r = press.draft_full(text, **k)
        return r, "\n".join(r["paras"])

    def test_period_keeps_end(self):
        r, t = self.draft("가을 문화제\n기간: 2026. 11. 20.(금) ~ 11. 22.(일)\n장소: 익산역 광장")
        self.assertIn("익산시는 11월 20일(금)부터 22일(일)까지 익산역 광장에서 ‘가을 문화제’를 개최한다고 밝혔다.", t)
        self.assertEqual(r["sub1"], "– 11월 20일(금)~22일(일) 익산역 광장 개최 –")
        _, t = self.draft("겨울 전시\n기간: 2026. 12. 28. ~ 2027. 1. 3.\n장소: 미술관")
        self.assertIn("12월 28일(월)부터 2027년 1월 3일(일)까지", t)
        _, t = self.draft("전시\n기간: 2026. 11. 28. ~ 12. 2.\n장소: 미술관")
        self.assertIn("11월 28일(토)부터 12월 2일(수)까지", t)

    def test_times(self):
        for when, want in (("2026. 11. 21.(토) 14:00 ~ 16:00", "11월 21일(토) 오후 2시부터 4시까지"),
                           ("2026. 11. 21.(토) 10:30 ~ 16:00", "11월 21일(토) 오전 10시 30분부터 오후 4시까지"),
                           ("2026. 11. 20. ~ 11. 22. 10:00 ~ 18:00", "11월 20일(금)부터 22일(일)까지 매일 오전 10시부터 오후 6시까지"),
                           ("2026. 11. 14. 10:00 ~ 11. 16. 18:00", "11월 14일(토) 오전 10시부터 16일(월) 오후 6시까지"),
                           ("2026-11-21 14:00", "11월 21일(토) 오후 2시"),
                           ("2026. 11. 21.(토) 12:00", "11월 21일(토) 낮 12시"),
                           ("매주 토요일 14:00", "매주 토요일 14:00"),
                           ("11월 중", "11월 중")):
            _, t = self.draft("가을 음악회\n일시: %s\n장소: 시청" % when)
            self.assertIn("익산시는 %s 시청에서 ‘가을 음악회’를" % want, t, when)

    def test_split_date_and_time_lines(self):
        _, t = self.draft("가을 음악회\n일자: 2026. 11. 21.(토)\n시간: 14:00\n장소: 시청")
        self.assertIn("11월 21일(토) 오후 2시 시청에서", t)
        self.assertNotIn("14:00", t)

    def test_labels(self):
        r, t = self.draft("제목: 가을 음악회\n일시 및 장소: 2026. 11. 21.(토) 14:00 / 시청\n주최/주관: 익산시 / 문화재단")
        self.assertEqual(r["title"], "가을 음악회")
        self.assertIn("11월 21일(토) 오후 2시 시청에서", t)
        self.assertIn("익산시가 주최하고 문화재단이 주관한다", t)
        r, t = self.draft("가을 음악회\n일시 2026. 11. 21.(토) 14:00\n장소 익산예술의전당\n문의 063-859-5710")
        self.assertEqual(r["title"], "가을 음악회")
        self.assertIn("11월 21일(토) 오후 2시 익산예술의전당에서", t)
        self.assertIn("063-859-5710으로 문의하면 된다", t)
        r, _ = self.draft("대상 수상작 전시회\n일시: 2026. 11. 21.\n장소: 미술관")                     # 항목 이름과 같은 말로 시작하는 제목
        self.assertEqual(r["title"], "대상 수상작 전시회")

    def test_host_is_not_organizer(self):
        _, t = self.draft("가을 음악회\n일시: 2026. 11. 21.\n장소: 시청\n주최: 익산시")
        self.assertIn("익산시가 주최한다", t)
        self.assertNotIn("주관", t)

    def test_place_is_not_cut(self):
        _, t = self.draft("교통안전 지원사업\n기간: 2026. 11. 2. ~ 11. 13.\n장소: 익산경찰서")
        self.assertIn("지원 기간은 11월 2일(월)부터 13일(금)까지이며, 장소는 익산경찰서다.", t)

    def test_everyone_and_apply(self):
        _, t = self.draft("문화해설사 모집\n기간: 2026. 11. 2. ~ 11. 13.\n대상: 시민 누구나\n신청: 이메일")
        self.assertIn("시민 누구나 참여할 수 있으며, 신청은 이메일로 하면 된다.", t)

    def test_josa(self):
        _, t = self.draft("가을 음악회\n장소: 시청", org="익산문화재단", dept="문화유산과", tel="063-859-5708")
        self.assertIn("익산문화재단은 시청에서", t)
        self.assertNotIn("시는 ", t)
        self.assertIn("문화유산과(063-859-5708)로 문의하면 된다", t)

    def test_support_is_not_a_program(self):
        _, t = self.draft("청년 월세 지원\n내용: 월 20만원 지원\n내용: 최대 12개월")
        self.assertIn("주요 내용은 △월 20만원 지원 △최대 12개월 등이다.", t)

    def test_time_written_twice(self):
        for when in ("2026. 11. 21.(토) 14:00 / 시청", "2026. 11. 21.(토) / 시청"):
            _, t = self.draft("가을 음악회\n일시 및 장소: %s\n시간: 14:00" % when)
            self.assertIn("익산시는 11월 21일(토) 오후 2시 시청에서 ‘가을 음악회’를", t)
            self.assertNotIn("14:00", t)

    def test_one_sentence_request(self):
        """AI 에게 부탁하듯 한 문장으로 적은 글(화면의 예문) — AI 를 쓰지 못하면 이 글로 초안을 만든다"""
        r, t = self.draft("11월 20일 금요일 오후 2시 중앙체육관에서 열리는 익산 푸드 페스티벌 보도자료. 시민 누구나 참여,\n먹거리 부스 30개와 체험행사, 지역 가수 공연. 담당 문화관광과")
        self.assertEqual(r["title"], "익산 푸드 페스티벌")
        self.assertRegex(t, r"익산시는 11월 20일\(.\) 오후 2시 중앙체육관에서 ‘익산 푸드 페스티벌’을 개최한다고 밝혔다\.")
        self.assertIn("먹거리 부스 30개와 체험행사, 지역 가수 공연", t)
        self.assertIn("시민 누구나 참여할 수 있다.", t)
        self.assertIn("문화관광과로 문의하면 된다", t)
        self.assertNotIn("보도자료", t)
        self.assertEqual(self.draft("익산 음악회 보도자료 써줘")[0]["title"], "익산 음악회")

    def test_report_text(self):
        """보고서 글을 골라 보도자료로: 묶음 제목은 내용이 아니고, 달만 적은 기간도 문장이 된다"""
        r, t = self.draft("□ 사업개요\n ◦ 사 업 명 : 미륵사지 야간경관 조성\n ◦ 사업기간 : 2026. 1. ~ 12.\n ◦ 사 업 비 : 500백만원\n ◦ 사업내용 : 경관조명 설치\n"
                          "□ 추진상황\n ◦ 2026. 3. : 실시설계 완료\n□ 기대효과\n ◦ 야간 관광 활성화")
        self.assertEqual(r["title"], "미륵사지 야간경관 조성")
        self.assertIn("추진 기간은 2026년 1월부터 12월까지다.", t)
        self.assertIn("야간 관광 활성화로 이어질 것으로 기대하고 있다", t)
        self.assertNotIn("추진상황", t)

    def test_open_verb(self):
        _, t = self.draft("익산시립도서관 개관")
        self.assertIn("익산시는 ‘익산시립도서관’을 개관한다고 밝혔다.", t)

    def test_long_items_are_listed(self):
        _, t = self.draft("가을 문화제\n- 개막식\n- 길놀이 공연과 시민 참여 퍼레이드가 어우러지는 거리 행진 프로그램\n- 전시")
        self.assertIn("주요 프로그램은 △개막식 △길놀이 공연과 시민 참여 퍼레이드가 어우러지는 거리 행진 프로그램 △전시 등으로 구성된다.", t)

    def test_extra_note_is_kept(self):
        _, t = self.draft("가을 음악회\n일시: 2026. 11. 21.(토) 14:00 (우천 시 취소)\n장소: 시청")
        self.assertIn("우천 시 취소", t)


class BlockToolTests(unittest.TestCase):
    """글 다듬기: 바꾸라고 한 것만 바꾼다(날짜·전화번호·소수·음수는 그대로)"""

    def check(self, fn, pairs):
        for a, b in pairs:
            self.assertEqual(fn(a), b, a)

    def test_comma_add(self):
        from hwpgen import blocktools as BT
        same = ("2026.11.20", "2026. 11. 20.", "2026-11-20", "2026년", "2026학년도", "(문화유산과 홍길동 5708)", "제1234호", "063-859-5708", "1503호", "0123", "010 1234 5678")
        self.check(BT.comma_add, [(x, x) for x in same] + [
            ("1234", "1,234"), ("2000명", "2,000명"), ("2026년 3000명", "2026년 3,000명"), ("30000천원", "30,000천원"), ("12345.678", "12,345.678"),
            ("2026.11.20 예산 5000000원", "2026.11.20 예산 5,000,000원"), ("304441020원(2026)", "304,441,020원(2026)")])

    def test_comma_del(self):
        from hwpgen import blocktools as BT
        self.check(BT.comma_del, [("1,234,567", "1234567"), ("2026,2027", "2026,2027"), ("3,000원, 5,000원", "3000원, 5000원"), ("1,2,3", "1,2,3")])

    def test_money_korean(self):
        from hwpgen import blocktools as BT
        self.check(BT.money_korean, [
            ("금113,560원", "금일십일만삼천오백육십원"),                                  # 공문서 규정(시행규칙 제2조)의 예시
            ("2026. 11. 20. 지급 30,000원", "2026. 11. 20. 지급 삼만원"), ("30,000천원", "삼천만원"), ("250백만원", "이억오천만원"), ("3.5억원", "삼억오천만원"),
            ("3건 5,000원", "3건 오천원"), ("1억 2,000만원", "일억이천만원"), ("10%", "10%"), ("1.234원", "1.234원"), ("30,000\n50,000", "삼만\n오만")])

    def test_spoken_money(self):
        from hwpgen import blocktools as BT
        self.check(BT.parse_money, [("1억2천", 120000000), ("3억 5천", 350000000), ("3억 5천만", 350000000), ("2억 3천5백", 235000000), ("1억", 100000000),
                                    ("1억 2,000원", 100002000), ("5천원", 5000), ("304,441,020원", 304441020), ("250백만원", 250000000), ("억 단위", None)])
        self.check(BT.money_korean, [("1억 2천원", "1억 2천원"), ("1억 2천만원", "일억이천만원")])

    def test_strip_bullets(self):
        from hwpgen import blocktools as BT
        same = ("10.5% 증가", "2026. 11. 1. 다", "11. 20. 행사", "-5도", "네. 알겠습니다", "ㅇㅇㅇ 과장", "○○○ 시장", "3.1절 행사", "8.15 광복절", "12:30 점심")
        self.check(BT.strip_bullets, [(x, x) for x in same] + [
            ("◦ 가", "가"), ("1. 나", "나"), ("2.제목", "제목"), ("- 하위", "하위"), ("-하위", "하위"), ("(1) 제목", "제목"), ("❶ 제목", "제목"), ("가. 제목", "제목"),
            ("1. 2026년 예산", "2026년 예산"), ("1. 5.2% 증가", "5.2% 증가"), ("ㅇ 과장", "과장"), ("2) 제목", "제목"), ("① 제목", "제목")])

    def test_number_lines(self):
        from hwpgen import blocktools as BT
        self.check(lambda t: BT.number_lines(t, "1."), [("10.5% 증가\n- 나", "1. 10.5% 증가\n2. 나")])

    def test_date_fmt(self):
        from hwpgen import blocktools as BT
        self.check(BT.date_fmt, [("2026-11-20(금요일)", "2026. 11. 20.(금)"), ("’26. 11. 20.", "2026. 11. 20.(금)"), ("2026.11.20~11.22", "2026. 11. 20.(금) ~ 11. 22.(일)"),
                                 ("2026. 11. 20.(금) ~ 11. 22.(일)", "2026. 11. 20.(금) ~ 11. 22.(일)"), ("2026.11.20 14:00", "2026. 11. 20.(금) 14:00"),
                                 ("2026-11-20 및", "2026. 11. 20.(금) 및"), ("2026-13-20", "2026-13-20"), ("2026년 11월 20일 금요일", "2026. 11. 20.(금)"), ("2026.11.20.1", "2026.11.20.1"), ("2026.11.20~2027.1.3", "2026. 11. 20.(금) ~ 2027. 1. 3.(일)"),
                                 ("2026.11.20~22", "2026. 11. 20.(금)~22")])

    def test_join_and_sort(self):
        from hwpgen import blocktools as BT
        self.check(BT.join_lines, [("가\n나\n\n다", "가 나\n\n다"), ("◦ 가\n  이어짐\n◦ 나", "◦ 가 이어짐\n◦ 나")])
        self.check(BT.sort_lines, [("10. 나\n2. 가", "2. 가\n10. 나"), ("나\n가", "가\n나")])


if __name__ == "__main__":
    unittest.main()
