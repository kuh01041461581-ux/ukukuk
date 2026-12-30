# -*- coding: utf-8 -*-
"""간부회의 현안업무 보고: '□ 추 진 방 향' 3칸 표의 고정 내용, 이미 쓴 간부회의 자료를 골라 양식으로 옮기기."""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

from hwpgen import boxes, framefill, registry, textfmt as T  # noqa: E402
from hwpgen.package import HP, own_text  # noqa: E402
from test_render import ROOTS, check_package  # noqa: E402

FIXED = [("백제왕도 핵심유적 보존관리", ["백제왕도 핵심유적 발굴조사", "학술 고증연구", "체계적인 보수정비"]),
         ("고도지구 역사문화환경 조성", ["백제왕궁 금마저 역사문화공간", "서동생가터 정비 및 조성", "고도이미지 찾기"]),
         ("문화유산 미래가치 창출", ["국가유산 활용 콘텐츠 확대", "금마 고도지구 관광명소화", "춘포 역사마을 관광 콘텐츠"])]

HEAD = ["현안업무(7)", "", " 가야 옛길 명소화 및 생태쉼터 조성", "(관광과)"]
# 한글은 표를 칸마다 줄을 바꿔 글로 내준다: 첫 줄 칸들(제목) → 둘째 줄 칸들(세부), 사이의 좁은 빈 칸은 빈 줄
BOX_LINES = ["옛길 보존관리", "", "옛길 환경 조성", "", "옛길 미래가치 창출",
             "- 옛길 발굴조사", "- 고증연구", "", "- 쉼터 조성", "- 나무 심기", "- 안내판 정비", "- 의자 설치", "", "- 걷기 행사 확대"]
BOXES = [("옛길 보존관리", ["옛길 발굴조사", "고증연구"]), ("옛길 환경 조성", ["쉼터 조성", "나무 심기", "안내판 정비", "의자 설치"]),
         ("옛길 미래가치 창출", ["걷기 행사 확대"])]
BODY = ["□ 지난주 실적", " ▪ 옛길 환경 조성", "  ◦ 부시장 현장행정 쉼터 조성 추진상황점검\t",
        "    ▸일시/장소\t: 2026. 12. 15.(화) 09:20 ~ 10:05 / 옛길 쉼터", "    ▸주요내용\t: 주요사업 추진상황 점검",
        " ▪ 옛길 미래가치 창출", "  ◦ 2026 제3회 겨울마켓 개최\t", "    ▸기     간\t: 2026. 12. 18.(금) ~ 12. 25.(금) 17:00 ~ 22:00",
        "   ※경관조성  : 2026. 12. 18.(금) ~ 2027. 1. 10.(일) / 점등식 : 12. 18.(금) 19:00", "    ▸장     소\t: 옛길 광장 일원",
        "□ 금 후 계 획", "  ◦ 겨울밤 청년파티「따뜻한 옛길」", "    ▸ 일시/장소 : 2026. 12. 24.(목) 18:00 ~ 24:00 / 옛길 숲",
        "    ▸ 대    상 : 청년 100명 내외", "       ※ 문화기획자 양성사업 고도화 일환"]
SOURCE = "\r\n".join(HEAD + ["□ 추 진 방 향", ""] + BOX_LINES + BODY + ["", "", ""])


def table(pkg):
    """만든 문서의 추진방향 표 → [(칸 제목, [세부 …])]"""
    t = next(x for x in pkg.section(0).iter(HP + "tbl") if x.get("rowCnt") == "2" and x.get("colCnt") != "4")
    cells = {(int(c.find(HP + "cellAddr").get("rowAddr")), int(c.find(HP + "cellAddr").get("colAddr"))):
             [own_text(p) for p in c.iter(HP + "p")] for c in t.iter(HP + "tc")}
    out = []
    for c in range(0, int(t.get("colCnt")), 2):
        out.append(("".join(cells[0, c]), [x[2:].strip() for x in cells[1, c] if x.strip()]))
        for x in cells[1, c]:
            assert not x.strip() or x.startswith("- ") and x[2:].strip(), x
    return out


def lines(pkg):
    """표 밖의 줄"""
    return [own_text(p) for p in pkg.section(0).findall(HP + "p") if not list(p.iter(HP + "tbl"))]


class DirectionTableTests(unittest.TestCase):
    def setUp(self):
        self.form = registry.load_form("meeting_issue", ROOTS)

    def field(self):
        return next(f for f in self.form.fields if f.get("type") == "boxes")

    def test_fixed_text_is_there(self):
        """양식 단추만 눌러도 추진방향 표에 원본의 고정 내용이 들어 있다(빈 칸이 아니다)"""
        for vals in ({"no": "5", "title": "T", "dept": "과"}, {"no": "5", "title": "T", "dept": "과", self.field()["key"]: self.field()["default"]}):
            pkg = check_package(self, self.form.render(vals, self.form.meta["starter"]))
            self.assertEqual(table(pkg), FIXED)

    def test_other_text(self):
        """표 내용을 바꾸면 그 글로 들어가고, 세부 줄 수가 달라도 빈 '-' 줄이나 옛 글이 남지 않는다"""
        text = boxes.to_text(BOXES)
        pkg = check_package(self, self.form.render({"no": "7", "title": "T", "dept": "과", self.field()["key"]: text}, "□ 지난주 실적\n◦ 가"))
        self.assertEqual(table(pkg), BOXES)

    def test_empty_frame(self):
        """표 칸을 비우면 빈 틀만 들어간다"""
        pkg = check_package(self, self.form.render({"no": "7", "title": "T", "dept": "과", self.field()["key"]: ""}, "□ 지난주 실적\n◦ 가"))
        t = next(x for x in pkg.section(0).iter(HP + "tbl") if x.get("rowCnt") == "2")
        self.assertEqual({own_text(p).strip() for p in t.iter(HP + "p")}, {"", "-"})


class ReadSourceTests(unittest.TestCase):
    """이미 쓴 간부회의 자료를 골라 '간부회의 현안업무 보고' 를 누르면 표까지 제 칸에 들어간다"""

    def make(self, src, fid="meeting_issue"):
        f = registry.load_form(fid, ROOTS)
        vals = {x["key"]: x.get("default") or "" for x in f.fields}
        got, outline = framefill.read_source(f, src)
        vals.update(got)
        return check_package(self, f.render(vals, outline)), vals

    def test_whole_page(self):
        pkg, vals = self.make(SOURCE)
        self.assertEqual((vals["no"], vals["title"], vals["dept"]), ("7", "가야 옛길 명소화 및 생태쉼터 조성", "관광과"))
        self.assertEqual(table(pkg), BOXES)
        self.assertEqual(len(list(pkg.section(0).iter(HP + "tbl"))), 2)          # 제목 상자·추진방향 표뿐(탭이 든 줄이 표가 되지 않는다)
        flat = [" ".join(x.split()) for x in lines(pkg) if x.strip()]
        self.assertEqual(flat, ["□ 추 진 방 향", "□ 지난주 실적", "▪ 옛길 환경 조성", "◦ 부시장 현장행정 쉼터 조성 추진상황점검",
                                "▸일시/장소 : 2026. 12. 15.(화) 09:20 ~ 10:05 / 옛길 쉼터", "▸ 주요내용 : 주요사업 추진상황 점검",
                                "▪ 옛길 미래가치 창출", "◦ 2026 제3회 겨울마켓 개최", "▸기 간 : 2026. 12. 18.(금) ~ 12. 25.(금) 17:00 ~ 22:00",
                                "※ 경관조성 : 2026. 12. 18.(금) ~ 2027. 1. 10.(일) / 점등식 : 12. 18.(금) 19:00", "▸장 소 : 옛길 광장 일원",
                                "□ 금 후 계 획", "◦ 겨울밤 청년파티「따뜻한 옛길」", "▸일시/장소 : 2026. 12. 24.(목) 18:00 ~ 24:00 / 옛길 숲",
                                "▸ 대 상 : 청년 100명 내외", "※ 문화기획자 양성사업 고도화 일환"])

    def test_ways_the_table_text_can_arrive(self):
        """표가 글로 나오는 꼴이 달라도(빈 칸 줄이 없거나, 칸이 탭으로 나뉘거나, 제목마다 세부를 이어 쓴 글이어도) 같은 표가 된다"""
        even = [("가", ["ㄱ1", "ㄱ2"]), ("나", ["ㄴ1", "ㄴ2"]), ("다", ["ㄷ1", "ㄷ2"])]
        ways = {
            "빈 줄 없음": ["가", "나", "다", "- ㄱ1", "- ㄱ2", "- ㄴ1", "- ㄴ2", "- ㄷ1", "- ㄷ2"],
            "탭": ["가\t\t나\t\t다", "- ㄱ1", "- ㄱ2\t\t- ㄴ1", "- ㄴ2\t\t- ㄷ1", "- ㄷ2"],
            "제목마다": ["가", "- ㄱ1", "- ㄱ2", "나", "- ㄴ1", "- ㄴ2", "다", "- ㄷ1", "- ㄷ2"],
            "글머리": [" ◦ 가", "   - ㄱ1", "   - ㄱ2", " ◦ 나", "   - ㄴ1", "   - ㄴ2", " ◦ 다", "   - ㄷ1", "   - ㄷ2"],
        }
        for name, ls in ways.items():
            for title in ("□ 추 진 방 향", "□ 추진방향", "■추진 방향"):
                with self.subTest(name=name, title=title):
                    pkg, _ = self.make("\r\n".join(HEAD + [title] + ls + ["□ 지난주 실적", "◦ 점검"]))
                    self.assertEqual(table(pkg), even)
                    self.assertEqual([x.strip() for x in lines(pkg) if x.strip()], ["□ 추 진 방 향", "□ 지난주 실적", "◦ 점검"])

    def test_part_only(self):
        """표를 빼고 아래 부분만 고르면 표에는 고정 내용이 그대로 있고, 번호·제목은 기본값"""
        pkg, vals = self.make("\r\n".join(BODY))
        self.assertEqual(table(pkg), FIXED)
        self.assertEqual(vals["no"], "5")
        self.assertIn("고도 익산", vals["title"])

    def test_direction_written_as_plain_list(self):
        """표로 나눌 수 없는 추진방향 글은 잃지 않고 본문에 두고, 틀의 고정 표와 겹쳐 넣지 않는다"""
        pkg, _ = self.make("\r\n".join(HEAD + ["□ 추진방향", " ◦ 옛길 원형을 살려 천천히 정비한다", "□ 지난주 실적", " ◦ 점검"]))
        got = [" ".join(x.split()) for x in lines(pkg) if x.strip()]
        self.assertEqual(got, ["□ 추진방향", "◦ 옛길 원형을 살려 천천히 정비한다", "□ 지난주 실적", "◦ 점검"])
        self.assertEqual(len(list(pkg.section(0).iter(HP + "tbl"))), 1)

    def test_head_of_other_meeting_pages(self):
        """쟁점·민원, 참고 쪽도 제목 상자의 번호·제목·과를 본문으로 흘리지 않는다"""
        body = ["□ 개    요", "◦ 위    치 : 옛길 일원"]
        pkg, vals = self.make("\r\n".join(["쟁점·민원(4)", "", " 옛길 주차장 확보", "(교통과)"] + body), "issue_card")
        self.assertEqual((vals["no"], vals["title"], vals["dept"]), ("4", "옛길 주차장 확보", "교통과"))
        self.assertEqual([" ".join(x.split()) for x in lines(pkg) if x.strip()], ["□ 개 요", "◦ 위 치 : 옛길 일원"])
        pkg, vals = self.make("\r\n".join(["참 고", "", " 3", "□ 사업개요", "◦ 위    치 : 옛길 일원"]), "ref_std")
        self.assertEqual(vals["no"], "3")
        self.assertEqual([" ".join(x.split()) for x in lines(pkg) if x.strip()], ["□ 사업개요", "◦ 위 치 : 옛길 일원"])

    def test_title_and_dept_go_to_other_forms(self):
        """간부회의 자료를 사업 보고 양식으로 옮겨도 제목 칸에 '현안업무(7)' 이 들어가지 않는다"""
        got, outline = framefill.read_source(registry.load_form("report_project", ROOTS), SOURCE)
        self.assertEqual((got["title"], got["dept"]), ("가야 옛길 명소화 및 생태쉼터 조성", "관광과"))
        self.assertNotIn("관광과", outline)
        self.assertNotIn("현안업무", outline)
        self.assertIn("◦ 옛길 환경 조성\n- 쉼터 조성\n- 나무 심기", outline)          # 표가 없는 양식에는 칸 제목마다 세부를 이어서

    def test_ordinary_titles_are_left_alone(self):
        """제목 상자가 없는 글은 지금까지처럼 첫 줄이 제목"""
        for first in ("현안업무 추진계획 보고", "2027년 현안업무(안)", "석탑 점검 계획"):
            got, outline = framefill.read_source(registry.load_form("report_project", ROOTS), first + "\n□ 개요\n◦ 일시: 2027. 1. 5.")
            self.assertEqual(got.get("title"), first)
            self.assertEqual(outline, "□ 개요\n◦ 일시: 2027. 1. 5.")


    def test_org_box_above(self):
        """맨 위에 국 이름 상자가 있는 자료, 번호·과가 비어 있는 자료, 제목이 두 줄인 자료"""
        body = ["□ 지난주 실적", "◦ 점검"]
        for head, want in ((["문화교육국"] + HEAD, ("7", "가야 옛길 명소화 및 생태쉼터 조성", "관광과")),
                           (["현안업무(7)", "가야 옛길 명소화"], ("7", "가야 옛길 명소화", "")),
                           (["현안업무( 7 )", "가야 옛길 명소화", "및 쉼터 조성", "( 관광과 )"], ("7", "가야 옛길 명소화 및 쉼터 조성", "관광과")),
                           (["현안업무(7)\t\t 가야 옛길 명소화\t(관광과)"], ("7", "가야 옛길 명소화", "관광과"))):
            with self.subTest(head=head):
                pkg, vals = self.make("\r\n".join(head + body))
                self.assertEqual((vals["no"], vals["title"], vals["dept"]), want)
                self.assertEqual([x.strip() for x in lines(pkg) if x.strip()], ["□ 추 진 방 향", "□ 지난주 실적", "◦ 점검"])

    def test_frame_only_forms(self):
        """틀만 있는 양식(이월 조서·목록)도 같은 양식으로 쓴 글이면 제 칸의 값을 읽는다. 맨 앞 문서 이름을 사업명으로 넣지 않는다"""
        for fid, src, want in (
                ("carry_acc", ["사고이월 사업현황", "", "담당부서", "관광과", "행정전화", "1234", "담당자", "", "이월액", "", "", "1", "", " 사업명 : 옛길 정비", "□ 사업개요"], {"title": "옛길 정비"}),
                ("nbud_meet_list", ["당면업무(3)", "", "옛길 국비 확보", "(국소단)", "사 업 목 록"], {"no": "3", "title": "옛길 국비 확보", "scope": "국소단"}),
                ("issue_ref", ["참 고", "", " 3"], {"no": "3"}), ("issue_ref", ["[참고 3]"], {"no": "3"}),
                ("issue_list", ["당면업무", "", "쟁점ㆍ민원 사업현황", "(관광과)", "추진목적"], {"dept": "관광과"}),
                ("carry_acc", ["옛길 정비", "□ 사업개요", "◦ 사 업 량: 1식"], {"title": "옛길 정비"}),
                ("carry_acc", ["□ 사업개요", "◦ 사 업 량: 1식"], {})):
            with self.subTest(fid=fid, src=src[0]):
                self.assertEqual(framefill.read_frame(registry.load_form(fid, ROOTS), "\r\n".join(src)), want)

    def test_two_values_on_one_line(self):
        """'번호. 사업명 신규' 처럼 한 줄에 여러 칸이 있는 양식"""
        for line, want in (("3. 옛길 정비 사업 신규", ("3", "옛길 정비 사업", "신규")), ("3. 옛길 정비 사업", ("3", "옛길 정비 사업", None))):
            got, outline = framefill.read_source(registry.load_form("policy_item", ROOTS), "정책질의서\n%s\n□ 질의 취지\n◦ 가" % line)
            self.assertEqual((got["no"], got["title"], got.get("kind")), want)
            self.assertEqual(outline, "□ 질의 취지\n◦ 가")
        got, _ = framefill.read_source(registry.load_form("budget_ref_detail", ROOTS), "옛길 정비\n 　[김담당 1234]\n□ 사업개요\n◦ 가")
        self.assertEqual(got, {"title": "옛길 정비", "staff": "김담당 1234"})


class OutlineLineTests(unittest.TestCase):
    def test_doubled_circle_is_a_word(self):
        """'○○과 협의' 의 ○○ 은 글머리가 아니라 이름을 가린 글자다"""
        self.assertEqual(T.normalize_outline("○ 가\n○ ○○과 협의\n○○과 협의\n□□동 주민 설명회"), "◦ 가\n◦ ○○과 협의\n◦ ○○과 협의\n◦ □□동 주민 설명회")
        self.assertEqual(T.parse_outline("○○과 협의\n□□동 설명회"), [("item1", "○○과 협의"), ("item1", "□□동 설명회")])

    def test_tab_before_colon_is_not_a_table(self):
        """'▸일시<탭>: 값' 은 항목 줄이다(쌍점을 탭으로 맞춘 글). 진짜 표 줄은 그대로 표"""
        for s in ("▸일시/장소\t: 1. 5.(화) / 시청", "▸일시/장소 :\t1. 5.(화) / 시청", "▸일시/장소\t:\t1. 5.(화) / 시청"):
            self.assertEqual(T.normalize_outline(s), "▸ 일시/장소 : 1. 5.(화) / 시청")
        self.assertEqual(T.normalize_outline("시 간\t내 용\n10:00\t개회"), "| 시 간 | 내 용 |\n| 10:00 | 개회 |")

    def test_note_line(self):
        """'※' 줄은 앞에 ▸ 를 붙이지 않고 ※ 줄로 남는다"""
        self.assertEqual(T.normalize_outline("◦ 가\n   ※경관조성 : 12. 18."), "◦ 가\n※ 경관조성 : 12. 18.")
        for fid in ("meeting_issue", "report_event", "report_project", "report_mayor", "issue_card"):
            f = registry.load_form(fid, ROOTS)
            pkg = check_package(self, f.render({}, "□ 계획\n◦ 가\n※ 우천 시 취소"))
            line = next(x for x in (own_text(p) for p in pkg.section(0).iter(HP + "p")) if "우천" in x)
            self.assertEqual(line.strip(), "※ 우천 시 취소", fid)


if __name__ == "__main__":
    unittest.main()
