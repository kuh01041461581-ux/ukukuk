# -*- coding: utf-8 -*-
"""고른 표를 칸 그대로 읽어 양식으로 옮기기: 한글의 HWPML 읽기, 양식의 같은 표에 채우기, 본문의 표로 넣기."""
import copy
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

from hwpgen import framefill, hwpml, package as P, registry, tablefill  # noqa: E402
from hwpgen.package import HH, HP, own_text  # noqa: E402
from hwpml_sample import export, text_lines  # noqa: E402
from test_render import ROOTS, check_package  # noqa: E402


ALIGNS = ("Justify", "Left", "Center", "Right", "DistributeSpace")


def xml(body):
    head = "<HEAD><MAPPINGTABLE><PARASHAPELIST>%s</PARASHAPELIST></MAPPINGTABLE></HEAD>" % "".join("<PARASHAPE Id='%d' Align='%s'/>" % x for x in enumerate(ALIGNS))
    return '\ufeff<?xml version="1.0" encoding="UTF-16" standalone="no" ?><HWPML Version="2.9">%s<BODY><SECTION Id="0">%s</SECTION></BODY><TAIL/></HWPML>' % (head, body)


def p(text, align="Justify"):
    return "<P ParaShape='%d'><TEXT CharShape='0'><CHAR>%s</CHAR></TEXT></P>" % (ALIGNS.index(align), text)


def cell(r, c, text, rs=1, cs=1, w=1000, align="Justify"):
    return "<CELL RowAddr='%d' ColAddr='%d' RowSpan='%d' ColSpan='%d' Width='%d'><PARALIST>%s</PARALIST></CELL>" % (r, c, rs, cs, w, "".join(p(x, align) for x in text.split("\n")))


def tbl(*rows):
    return "<P><TEXT CharShape='0'><TABLE><SHAPEOBJECT/>%s</TABLE><CHAR/></TEXT></P>" % "".join("<ROW>%s</ROW>" % "".join(r) for r in rows)


def shape(g):
    return [(c.r, c.c, c.rs, c.cs, "/".join(c.lines)) for c in g.cells]


class ReadTests(unittest.TestCase):
    def test_paragraphs_and_table(self):
        got = hwpml.from_export(xml(p("□ 개요") + p("일시<TAB/>: 1.5.<LINEBREAK/>(화)<FWSPACE/>끝") + tbl([cell(0, 0, "구분"), cell(0, 1, "내용", cs=2)], [cell(1, 0, "가", rs=2), cell(1, 1, "나"), cell(1, 2, "다\n라")],
                                                                                                  [cell(2, 1, "마"), cell(2, 2, "")]) + p("끝")), "□ 개요\r\n일시\t: 1.5.\r\n(화) 끝\r\n구분\r\n내용")
        self.assertEqual([x for x in got if isinstance(x, str)], ["□ 개요", "일시\t: 1.5.", "(화) 끝", "끝"])
        g = got[3]
        self.assertEqual((g.rows, g.cols), (3, 3))
        self.assertEqual(shape(g), [(0, 0, 1, 1, "구분"), (0, 1, 1, 2, "내용"), (1, 0, 2, 1, "가"), (1, 1, 1, 1, "나"), (1, 2, 1, 1, "다/라"), (2, 1, 1, 1, "마"), (2, 2, 1, 1, "")])
        self.assertEqual(hwpml.lines(got), ["□ 개요", "일시\t: 1.5.", "(화) 끝", "구분", "내용", "가", "나", "다", "라", "마", "", "끝"])

    def test_no_table_or_lost_letters(self):
        """표가 없으면 글로 읽은 것을 쓰고(None), 글로 읽은 것보다 글자가 모자라면 쓰지 않고 알린다"""
        self.assertIsNone(hwpml.from_export(xml(p("글")), "글"))
        with self.assertRaises(ValueError):
            hwpml.from_export(xml(tbl([cell(0, 0, "가")])), "가\r\n나")
        for bad in ("", "<HWPML>", "글자만", None):
            with self.assertRaises(ValueError):
                hwpml.from_export(bad, "가")

    def test_text_box_only_when_needed(self):
        """글상자·각주의 글은 글로 읽은 것에 들어 있을 때만 넣는다"""
        box = "<P><TEXT CharShape='0'><RECTANGLE><SHAPEOBJECT/><DRAWINGOBJECT><DRAWTEXT><PARALIST>%s</PARALIST></DRAWTEXT></DRAWINGOBJECT></RECTANGLE><CHAR>본문</CHAR></TEXT></P>" % p("상자 글")
        doc = xml(box + tbl([cell(0, 0, "가")]))
        self.assertEqual(hwpml.lines(hwpml.from_export(doc, "본문\r\n가")), ["본문", "가"])
        self.assertEqual(sorted(hwpml.lines(hwpml.from_export(doc, "본문\r\n상자 글\r\n가"))), ["가", "본문", "상자 글"])

    def test_numbers_and_bullets_made_by_hangul(self):
        """자동 문단 번호·글머리표는 HWPML 의 글에 없다 → 글로 읽은 쪽에 있으면 그 줄에 되살린다. 표의 칸은 건드리지 않는다"""
        doc = xml(p("사업개요") + p("위치 : 미륵사지") + p("석탑 정비") + tbl([cell(0, 0, "계"), cell(0, 1, "위치")], [cell(1, 0, "발굴"), cell(1, 1, "3")]) + p("추진계획") + p("◦ 착공") + p("준공"))
        plain = "1. 사업개요\r\n◦ 위치 : 미륵사지\r\n  가. 석탑 정비\r\n계\r\n위치\r\n① 발굴\r\n3\r\nⅡ. 추진계획\r\n? 착공\r\n준공"
        self.assertEqual(hwpml.lines(hwpml.from_export(doc, plain)), ["1. 사업개요", "◦ 위치 : 미륵사지", "  가. 석탑 정비", "계", "위치", "① 발굴", "3", "Ⅱ. 추진계획", "◦ 착공", "준공"])
        doc = xml(p("합계") + tbl([cell(0, 0, "계"), cell(0, 1, "가")]))
        self.assertEqual(hwpml.lines(hwpml.from_export(doc, "합계\r\n계\r\n가")), ["합계", "계", "가"])

    def test_more_than_was_picked(self):
        """고른 곳은 몇 줄인데 문서 전체가 읽히면 쓰지 않는다(고르지 않은 글이 양식에 들어가지 않게)"""
        doc = xml(p("고른 줄") + tbl([cell(0, 0, "가"), cell(0, 1, "나")]) + "".join(p("고르지 않은 줄 %d" % k) for k in range(9)))
        with self.assertRaises(ValueError):
            hwpml.from_export(doc, "고른 줄\r\n가\r\n나")

    def test_notes_and_page_parts_only_when_needed(self):
        """각주·머리말의 글은 글로 읽은 것에 들어 있을 때만"""
        note = "<P ParaShape='0'><TEXT CharShape='0'><CHAR>본문</CHAR><FOOTNOTE><PARALIST>%s</PARALIST></FOOTNOTE></TEXT></P>" % p("각주 글")
        doc = xml("<P><TEXT><HEADER><PARALIST>%s</PARALIST></HEADER><CHAR>첫 줄</CHAR></TEXT></P>" % p("머리말 글") + note + tbl([cell(0, 0, "가")]))
        for plain, want in (("첫 줄\n본문\n가", {"첫 줄", "본문", "가"}), ("첫 줄\n본문\n각주 글\n가", {"첫 줄", "본문", "각주 글", "가"}),
                            ("머리말 글\n첫 줄\n본문\n가", {"머리말 글", "첫 줄", "본문", "각주 글", "가"})):
            self.assertEqual(set(hwpml.lines(hwpml.from_export(doc, plain))), want)

    def test_page_parts_are_not_body(self):
        """바탕쪽·머리말·문서 정보의 글은 본문이 아니다. 깨진 글자가 섞여도 읽는다"""
        f = registry.load_form("budget_ref_return", ROOTS)
        text, x = export(f.render({}, ""))
        got = "\n".join(hwpml.lines(hwpml.from_export(x.replace("</SECTION>", p("끝\x02\ud800") + "</SECTION>"), text)))
        self.assertNotRegex(got, "바탕쪽|머리말|만든 이")
        self.assertIn("끝", got)

    def test_picked_cells(self):
        """표의 칸 몇 개만 골라도 그 칸들이 첫 줄·첫 칸부터인 표가 된다"""
        g = hwpml.from_export(xml(tbl([cell(3, 2, "가"), cell(3, 3, "나")], [cell(4, 2, "다"), cell(4, 3, "라")])), "가\r\n나")[0]
        self.assertEqual((g.rows, g.cols, shape(g)[0][:2], shape(g)[-1][:2]), (2, 2, (0, 0), (1, 1)))

    def test_alignment_of_cells(self):
        """칸의 맞춤은 글이 있는 첫 문단의 것(정해진 네 가지만)"""
        two = cell(0, 4, "라").replace("<PARALIST>", "<PARALIST>" + p("", "Right"))
        g = hwpml.from_export(xml(tbl([cell(0, k, "가", align=a) for k, a in enumerate(("Left", "Center", "Right", "DistributeSpace"))] + [two, cell(0, 5, "")])), "가")[0]
        self.assertEqual([c.align for c in g.cells], ["LEFT", "CENTER", "RIGHT", None, "JUSTIFY", None])
        self.assertEqual([c.align for c in hwpml.from_export("<HWPML><BODY><SECTION>%s</SECTION></BODY></HWPML>" % tbl([cell(0, 0, "가")]), "가")[0].cells], [None])


def press(tc, form, text, blocks):
    """글을 골라 두고 양식 단추를 누른 결과(gui.make_report 의 차례)"""
    vals = {x["key"]: "" if x.get("default") in ("today", "target_monday") else x.get("default") or "" for x in form.fields}
    doc = framefill.read_doc(form, text, blocks)
    vals.update(doc.vals)
    pkg = form.render(vals, doc.outline, doc.tables)
    if not form.meta.get("has_body", True):
        framefill.fill_frame(pkg, doc.rest)
    return check_package(tc, pkg)


def again(tc, form, pkg):
    """만든 문서를 한글에서 골라 같은 양식 단추를 다시 누른 결과"""
    text, x = export(pkg)
    return press(tc, form, text, hwpml.from_export(x, text))


def words(pkg):
    return [re.sub(r"\s+", "", x) for x in text_lines(pkg.section(0).findall(HP + "p")) if x.strip()]


def shapes(pkg):
    return [[(x.r, x.c, x.rs, x.cs) for x in hwpml.grid_of(t).cells] for t in pkg.section(0).iter(HP + "tbl")]


def fill_tables(form, pkg, more=0):
    """양식 표의 빈 칸마다 '칸12'(다섯 칸마다 두 줄)을 적는다. more: 빈 줄을 그만큼 더한다(음수면 뺀다) → 적은 칸 수"""
    n, done = 0, []
    for _k, t, *_ in tablefill.frames(form):
        same = lambda g: all(x.own == y.own for x, y in zip(t.cells, g.cells) if not tablefill._KEY.search("".join(x.own)))     # noqa: E731
        tb = next(x for x in pkg.section(0).iter(HP + "tbl") for g in [hwpml.grid_of(x)] if x not in done and (g.rows, g.cols) == (t.rows, t.cols) and same(g))
        done.append(tb)
        named = {r for r, _c in tablefill._names(t)} | {x.r for x in t.cells if tablefill._KEY.search("".join(x.own)) or any(not isinstance(b, str) for b in x.blocks)}
        free = [r for r in range(t.rows) if r not in named and all(x.rs == 1 for x in t.cells if x.r <= r < x.r + x.rs)]
        trs = tb.findall(HP + "tr")
        if free:
            for _ in range(more):
                trs[free[max(0, len(free) - 2)]].addnext(copy.deepcopy(trs[free[max(0, len(free) - 2)]]))
            for r in free[:max(0, min(-more, len(free) - 1))]:
                tb.remove(trs[r])
        trs = tb.findall(HP + "tr")
        tb.set("rowCnt", str(len(trs)))
        for i, tr in enumerate(trs):
            for tc in tr.findall(HP + "tc"):
                tc.find(HP + "cellAddr").set("rowAddr", str(i))
        for x in hwpml.grid_of(tb).cells:
            if "".join(x.lines).strip():
                continue
            n += 1
            ps = x.el.find(HP + "subList").findall(HP + "p")
            for q in ps[1:]:
                q.getparent().remove(q)
            cp = ps[0].find(HP + "run").get("charPrIDRef")
            P.set_par_runs(ps[0], [(cp, "칸%d" % n)])
            if n % 5 == 0:
                ps[0].addnext(copy.deepcopy(ps[0]))
                P.set_par_runs(ps[0].getnext(), [(cp, "- 둘째 줄 %d" % n)])
    return n


class OwnTableTests(unittest.TestCase):
    def forms(self):
        for fid, _folder, meta in registry.list_forms(ROOTS):
            if meta["kind"] == "report" and "cover" not in fid and meta.get("style", {}).get("body_mode") != "plain":
                yield fid, registry.load_form(fid, ROOTS)

    def make(self, form):
        vals = {x["key"]: "2026-12-%02d" % (10 + i) if x.get("type") == "date" else x.get("default") or {"no": "3"}.get(x["key"], "값%s 글" % "가나다라마바사아자차카타"[i % 12])
                for i, x in enumerate(form.fields)}
        n = [0]

        def put(m):
            n[0] += 1
            return m[0].rstrip() + " 내용 %d" % n[0]
        body = re.sub(r"(?m)^(?:[◦▸▪\-].*[:：]\s*|[◦▸▪\-]\s*)$", put, form.meta.get("starter") or "")
        return form.render(vals, body if form.meta.get("has_body", True) else "")

    def check(self, more):
        cells = 0
        for fid, form in self.forms():
            pkg = self.make(form)
            cells += fill_tables(form, pkg, more)
            with self.subTest(form=fid, more=more):
                got = again(self, form, pkg)
                self.assertEqual(words(got), words(pkg))
                self.assertEqual(shapes(got), shapes(pkg))
        return cells

    def test_filled_tables_come_back(self):
        """양식의 표를 채운 문서를 골라 같은 양식을 누르면 모든 양식에서 칸의 글이 그 자리에 그대로 들어간다"""
        self.assertGreater(self.check(0), 1000)

    def test_rows_added_or_removed(self):
        """표에 줄을 더하거나 뺀 문서도 그대로"""
        self.check(3)
        self.check(-1)

    def test_other_order_and_headings(self):
        """같은 꼴의 표가 여럿인 양식에서 뒤의 표만 골라도 위의 글이 같은 표로 들어간다"""
        form = registry.load_form("audit_i06", ROOTS)
        tables = [t for t in tablefill.frames(form) if t[1].cols == 7]
        self.assertEqual(len(tables), 2)
        self.assertNotEqual(tables[0][2][-1], tables[1][2][-1])
        pkg = self.make(form)
        fill_tables(form, pkg)
        ps = pkg.section(0).findall(HP + "p")
        k = [i for i, q in enumerate(ps) if any(t.get("colCnt") == "7" for t in q.iter(HP + "tbl"))][1]
        text, x = "\r\n".join(text_lines(ps[k - 1:k + 1])), None
        from hwpml_sample import hwpml as to_xml
        x = to_xml(ps[k - 1:k + 1])
        got = [hwpml.grid_of(t) for t in press(self, form, text, hwpml.from_export(x, text)).section(0).iter(HP + "tbl")]
        first, second = [g for g in got if g.cols == 7]
        self.assertFalse(any(y.startswith("칸") for y in hwpml.lines([first])))
        self.assertTrue(any(y.startswith("칸") for y in hwpml.lines([second])))

    def test_cells_merged_by_hand(self):
        """양식의 표에서 칸을 합쳐 쓴 문서: 합친 칸 그대로"""
        form = registry.load_form("audit_i14", ROOTS)
        t = next(t for _k, t, *_ in tablefill.frames(form) if t.cols == 6 and "조례명" in "".join(hwpml.lines([t])))
        head = [cell(0, x.c, "".join(x.own)) for x in t.by_row()[0]]
        xm = xml(tbl(head, [cell(1, 0, "1", rs=2)] + [cell(1, c, "가%d" % c) for c in range(1, 6)], [cell(2, 1, "나", cs=3), cell(2, 4, "나4"), cell(2, 5, "나5")]))
        text = "\n".join("".join(x.own) for x in t.by_row()[0])
        pkg = press(self, form, text, hwpml.from_export(xm, text))
        g = next(g for g in map(hwpml.grid_of, pkg.section(0).iter(HP + "tbl")) if g.cols == 6 and "조례명" in "".join(hwpml.lines([g])))
        self.assertEqual([x for x in shape(g) if x[0]], [(1, 0, 2, 1, "1"), (1, 1, 1, 1, "가1"), (1, 2, 1, 1, "가2"), (1, 3, 1, 1, "가3"), (1, 4, 1, 1, "가4"), (1, 5, 1, 1, "가5"),
                                                         (2, 1, 1, 3, "나"), (2, 4, 1, 1, "나4"), (2, 5, 1, 1, "나5")])


class BodyTableTests(unittest.TestCase):
    ODD = "a|b ** 1인당 ** <br> c\\n끝"

    def doc(self, *parts):
        text = "\n".join(re.sub(r"<TAB/>", "\t", re.sub(r"</CHAR>", "\n", x)) for x in parts)
        return re.sub(r"<[^>]+>", "", text).replace("&lt;", "<"), xml("".join(parts))

    def body(self, fid, *parts):
        text, x = self.doc(*parts)
        return press(self, registry.load_form(fid, ROOTS), text, hwpml.from_export(x, text))

    def test_table_stays_a_table(self):
        """본문의 표는 어느 보고 양식에서나 합친 칸·칸 너비 비율·글자 그대로 표로 들어간다"""
        odd = self.ODD.replace("<", "&lt;")
        t = tbl([cell(0, 0, "구분", rs=2, w=4000), cell(0, 1, "예산", cs=2, w=8000), cell(0, 3, "비고", rs=2, w=12000)], [cell(1, 1, "국비", w=6000), cell(1, 2, "시비", w=2000)],
                [cell(2, 0, "석탑", w=4000), cell(2, 1, "1,000", w=6000), cell(2, 2, "500", w=2000), cell(2, 3, odd + "\n둘째 줄", w=12000)])
        want = [(0, 0, 2, 1, "구분"), (0, 1, 1, 2, "예산"), (0, 3, 2, 1, "비고"), (1, 1, 1, 1, "국비"), (1, 2, 1, 1, "시비"), (2, 0, 1, 1, "석탑"), (2, 1, 1, 1, "1,000"), (2, 2, 1, 1, "500"),
                (2, 3, 1, 1, self.ODD + "/둘째 줄")]
        for fid in ("report_project", "report_event", "report_mayor", "ref_std", "budget_project", "meeting_issue", "policy_item"):
            with self.subTest(form=fid):
                pkg = self.body(fid, p("석탑 정비 계획"), p("□ 예산 현황"), p("(단위 : 백만원)"), t, p("□ 향후계획"), p("◦ 착공"))
                tb = next(x for x in pkg.section(0).iter(HP + "tbl") if "국비" in hwpml.lines([hwpml.grid_of(x)]) and not any(True for c in x.iter(HP + "tbl") if c is not x))
                g = hwpml.grid_of(tb)
                self.assertEqual(shape(g), want)
                w = g.widths()
                self.assertEqual([round(x * 12 / sum(w)) for x in w], [2, 3, 1, 6])
                self.assertEqual([int(c.el.find(HP + "cellSz").get("width")) for c in g.cells if c.cs == 2], [w[1] + w[2]])
                got = words(pkg)
                k = got.index("구분")
                self.assertEqual(got[k - 1], "(단위:백만원)")
                self.assertIn("예산현황", got[k - 2])
                self.assertIn("향후계획", got[got.index("둘째줄") + 1])
                unit = next(q for q in pkg.section(0).iter(HP + "p") if "단위" in own_text(q) and "백만원" in own_text(q))
                shape_of = {x.get("id"): x.find(HH + "align").get("horizontal") for x in pkg.header().iter(HH + "paraPr")}
                self.assertEqual(shape_of[unit.get("paraPrIDRef")], "RIGHT")

    def test_widths_and_alignment_follow_the_source(self):
        """양식의 표 견본과 칸 수가 같아도 칸 너비와 글 맞춤은 고른 표의 것(견본의 좁은 첫 칸에 긴 글이 몰리지 않게)"""
        want = ["CENTER", "CENTER", "CENTER", "LEFT", "RIGHT", "JUSTIFY"]
        t = tbl([cell(0, 0, "정비 내용", w=6000, align="Center"), cell(0, 1, "금액", w=2000, align="Center"), cell(0, 2, "비고", w=4000, align="Center")],
                [cell(1, 0, "- 발굴조사\n- 고증연구", w=6000, align="Left"), cell(1, 1, "1,000", w=2000, align="Right"), cell(1, 2, "계속", w=4000)])
        for fid in ("report_project", "report_event", "ref_std", "budget_project", "meeting_issue"):
            with self.subTest(form=fid):
                pkg = self.body(fid, p("석탑 정비 계획"), p("□ 예산 현황"), t)
                tb = next(x for x in pkg.section(0).iter(HP + "tbl") if hwpml.lines([hwpml.grid_of(x)])[:2] == ["정비 내용", "금액"])
                g, shapes_ = hwpml.grid_of(tb), {x.get("id"): x.find(HH + "align").get("horizontal") for x in pkg.header().iter(HH + "paraPr")}
                w = g.widths()
                self.assertEqual([round(x * 12 / sum(w)) for x in w], [6, 2, 4])
                self.assertEqual(sum(w), int(tb.find(HP + "sz").get("width")))
                for x, a in zip(g.cells, want):
                    self.assertEqual({shapes_[q.get("paraPrIDRef")] for q in x.el.iter(HP + "p")}, {a})

    def test_table_without_widths(self):
        """너비를 알 수 없는 표는 본문 너비에 고르게"""
        t = tbl([cell(0, 0, "가", w=0), cell(0, 1, "나", w=0)], [cell(1, 0, "다", w=0, cs=2)])
        pkg = self.body("report_project", p("제목"), p("□ 표"), t)
        w = next(g for g in map(hwpml.grid_of, pkg.section(0).iter(HP + "tbl")) if hwpml.lines([g]) == ["가", "나", "다"]).widths()
        self.assertGreater(sum(w), 30000)
        self.assertLess(abs(w[0] - w[1]), 10)

    def test_only_a_table_or_two_in_a_row(self):
        one, two = tbl([cell(0, 0, "가"), cell(0, 1, "나")], [cell(1, 0, "다"), cell(1, 1, "라")]), tbl([cell(0, 0, "마"), cell(0, 1, "바")], [cell(1, 0, "사"), cell(1, 1, "아")])
        for parts, want in (([one], ["가나다라"]), ([p("□ 표"), one, two], ["가나다라", "마바사아"]), ([p("□ 표"), one, p(""), two, p("◦ 끝")], ["가나다라", "마바사아"])):
            pkg = self.body("report_project", *parts)
            got = ["".join(hwpml.lines([hwpml.grid_of(x)])) for x in pkg.section(0).iter(HP + "tbl")]
            self.assertEqual([x for x in got if x in ("가나다라", "마바사아")], want)

    def test_title_box_and_frames_are_read_as_lines(self):
        """본문 앞의 제목 상자는 제목으로, 글 전체를 담은 큰 틀은 본문으로 읽는다. 본문 뒤의 한 칸 상자는 상자 그대로"""
        box = tbl([cell(0, 0, "석탑 야간 조명 정비")])
        pkg = self.body("report_project", box, p("□ 개요"), p("◦ 위치: 미륵사지"), tbl([cell(0, 0, "추진상황 : 정상")]))
        self.assertIn("석탑야간조명정비", words(pkg))
        self.assertEqual(words(pkg).count("석탑야간조명정비"), 1)
        self.assertIn([(0, 0, 1, 1)], shapes(pkg)[1:])
        self.assertIn("추진상황:정상", words(pkg))
        frame = tbl([cell(0, 0, "□ 개요\n◦ 위치: 미륵사지\n◦ 기간: 2027년\n□ 향후계획\n◦ 착공")])
        doc = framefill.read_doc(registry.load_form("report_project", ROOTS), *(lambda t, x: (t, hwpml.from_export(x, t)))(*self.doc(p("석탑 정비"), frame)))
        self.assertEqual(doc.outline.split("\n"), ["□ 개요", "◦ 위치: 미륵사지", "◦ 기간: 2027년", "□ 향후계획", "◦ 착공"])
        self.assertEqual((doc.vals["title"], doc.tables.body), ("석탑 정비", []))

    def test_unit_line_without_a_table(self):
        """입력창에 적은 '(단위 : 천원)' 도 항목이 아니라 오른쪽 맞춤 한 줄"""
        pkg = check_package(self, registry.load_form("report_project", ROOTS).render({"title": "T"}, "□ 예산\n(단위 : 천원)\n| 가 | 나 |\n| 1 | 2 |"))
        self.assertIn("(단위:천원)", words(pkg))

    def test_frame_only_form_reads_label_cells(self):
        """틀만 있는 양식: 같은 표가 없으면 '이름 | 값' 칸이나 이름 줄 아래의 값을 읽어 항목에 채운다"""
        form = registry.load_form("carry_item", ROOTS)
        for t in (tbl([cell(0, 0, "사 업 명"), cell(0, 1, "석탑 정비")], [cell(1, 0, "사업기간"), cell(1, 1, "2027. 1. ~ 12.")], [cell(2, 0, "이월사유"), cell(2, 1, "설계 변경")]),
                  tbl([cell(0, 0, "사업명"), cell(0, 1, "사업기간"), cell(0, 2, "이월사유")], [cell(1, 0, "석탑 정비"), cell(1, 1, "2027. 1. ~ 12."), cell(1, 2, "설계 변경")])):
            text, x = self.doc(t)
            got = "\n".join(words(press(self, form, text, hwpml.from_export(x, text))))
            for want in ("사업명:석탑정비", "사업기간:2027.1.~12.", "◦설계변경"):
                self.assertIn(want, got)


class HeadTests(unittest.TestCase):
    """다른 양식의 제목 상자를 읽었을 때"""
    ISSUE = "현안업무(5)\n옛길 정비\n(문화유산과)\n□ 개요\n◦ 위치 : 옛길"

    def test_number_of_another_kind_is_not_copied(self):
        """'현안업무(5)' 의 5 는 '참고 5' 나 '쟁점·민원(5)' 이 아니다. 같은 현안업무 번호 칸에는 넣는다"""
        for fid, no in (("ref_std", None), ("issue_card", None), ("meeting_card", "5"), ("meeting_issue", "5")):
            self.assertEqual(framefill.read_doc(registry.load_form(fid, ROOTS), self.ISSUE).vals.get("no"), no, fid)
        self.assertEqual(framefill.read_doc(registry.load_form("issue_ref", ROOTS), "참 고\n4\n□ 개요\n◦ 가").vals["no"], "4")

    def test_title_without_a_title_field(self):
        """제목 칸이 없는 양식에서는 읽은 제목을 본문의 첫 줄로 남긴다"""
        for fid in ("ref_std", "budget_project"):
            doc = framefill.read_doc(registry.load_form(fid, ROOTS), self.ISSUE)
            self.assertEqual(doc.outline.split("\n"), ["□ 옛길 정비", "□ 개요", "◦ 위치 : 옛길"], fid)
        self.assertEqual(framefill.read_doc(registry.load_form("report_project", ROOTS), self.ISSUE).outline.split("\n"), ["□ 개요", "◦ 위치 : 옛길"])


class LeftOutTests(unittest.TestCase):
    def test_lines_without_a_place(self):
        """틀만 있는 양식에 옮길 때 넣을 자리가 없던 줄을 알려 준다(항목 이름·글머리·날짜만 있는 줄은 빼고)"""
        form = registry.load_form("carry_item", ROOTS)
        text = "◦ 사업명 : 석탑 정비\n◦ 사업기간 : 2027. 1. ~ 12.\n2026. 12. 21.(월)\n□ 이월사유\n◦ 설계 변경\n□ 그 밖의 일\n◦ 주민 설명회 열기\n◦ 담당 의견 : 찬성 많음\n-"
        doc = framefill.read_doc(form, text)
        pkg = form.render(doc.vals, "", doc.tables)
        framefill.fill_frame(pkg, doc.rest)
        self.assertEqual(framefill.left_out(pkg, doc.rest), ["□ 그 밖의 일", "◦ 주민 설명회 열기", "◦ 담당 의견 : 찬성 많음"])


class BoxTableTests(unittest.TestCase):
    """간부회의 '□ 추 진 방 향' 표를 칸 그대로"""
    BOXES = [("옛길 정비", ["발굴조사", "고증연구 및 자료 정리", "보수정비"]), ("옛길 활용", []), ("주민 참여", ["걷기 행사"]), ("안내 체계", ["안내판 정비", "의자 설치"])]

    def parts(self):
        gap = lambda r, c: cell(r, c, "", w=120)      # noqa: E731
        head = [x for k, (h, _i) in enumerate(self.BOXES) for x in ([gap(0, 2 * k - 1)] if k else []) + [cell(0, 2 * k, h, w=5000)]]
        items = ["- 발굴조사\n- 고증연구 및\n  자료 정리\n- 보수정비", "- ", "- 걷기 행사", "- 안내판 정비\n- 의자 설치"]
        below = [x for k, t in enumerate(items) for x in ([gap(1, 2 * k - 1)] if k else []) + [cell(1, 2 * k, t, w=5000)]]
        return [p("현안업무(4)"), p("옛길 정비"), p("(문화유산과)"), p("□ 추 진 방 향"), tbl(head, below), p("※ 부서 협의 완료"), p("□ 금 후 계 획"), p("◦ 착공")]

    def test_into_the_meeting_form(self):
        parts = self.parts()
        text = "\n".join(re.sub(r"<[^>]+>", "", x.replace("</CHAR>", "\n")) for x in parts)
        form = registry.load_form("meeting_issue", ROOTS)
        doc = framefill.read_doc(form, text, hwpml.from_export(xml("".join(parts)), text))
        from hwpgen import boxes
        self.assertEqual(boxes.parse(doc.vals["direction"]), self.BOXES)
        self.assertEqual(doc.outline.split("\n"), ["※ 부서 협의 완료", "□ 금 후 계 획", "◦ 착공"])
        got = words(press(self, form, text, hwpml.from_export(xml("".join(parts)), text)))
        self.assertEqual([got.count(x) for x in ("옛길활용", "-의자설치", "백제왕도핵심유적보존관리", "추진방향", "□추진방향")][:3], [1, 1, 0])

    def test_table_without_its_heading(self):
        """제목 줄('□ 추 진 방 향') 없이 표만(또는 표부터) 골라도 양식의 그 표로 들어가고 본문에 또 들어가지 않는다"""
        from hwpgen import boxes
        form, parts = registry.load_form("meeting_issue", ROOTS), self.parts()
        plain = lambda xs: "\n".join(re.sub(r"<[^>]+>", "", x.replace("</CHAR>", "\n")) for x in xs)       # noqa: E731
        for some, rest in ((parts[4:5], ""), (parts[4:], "※ 부서 협의 완료\n□ 금 후 계 획\n◦ 착공")):
            doc = framefill.read_doc(form, plain(some), hwpml.from_export(xml("".join(some)), plain(some)))
            self.assertEqual((boxes.parse(doc.vals["direction"]), doc.outline, doc.vals.get("title")), (self.BOXES, rest, None))
        fixed = boxes.parse(form.fields[-1]["default"])                       # 글로만 읽었을 때는 칸 제목이 양식의 것과 같은 표만
        text = "\n".join([h for h, _i in fixed] + ["- " + i for _h, items in fixed for i in items[:2]])
        for more, rest in (("", ""), ("\n□ 지난주 실적\n◦ 착공", "□ 지난주 실적\n◦ 착공")):
            doc = framefill.read_doc(form, text + more)
            self.assertEqual((boxes.parse(doc.vals["direction"]), doc.outline, doc.vals.get("title")), ([(h, items[:2]) for h, items in fixed], rest, None))
        t = tbl([cell(0, 0, "위치"), cell(0, 1, "내용")], [cell(1, 0, "- 미륵사지"), cell(1, 1, "- 보수")])      # 두 줄짜리 다른 표는 본문의 표
        doc = framefill.read_doc(form, plain([p("□ 현황"), t]), hwpml.from_export(xml(p("□ 현황") + t), plain([p("□ 현황"), t])))
        self.assertEqual((doc.vals.get("direction"), len(doc.tables.body), doc.outline.count("\ue0f0")), (None, 1, 1))

    def test_into_another_form(self):
        """그 표가 없는 양식에는 본문의 표로(사이의 좁은 빈 칸은 뺀다)"""
        parts = self.parts()
        text = "\n".join(re.sub(r"<[^>]+>", "", x.replace("</CHAR>", "\n")) for x in parts)
        pkg = press(self, registry.load_form("report_project", ROOTS), text, hwpml.from_export(xml("".join(parts)), text))
        self.assertIn([(r, c, 1, 1) for r in range(2) for c in range(4)], shapes(pkg))
        g = next(g for g in map(hwpml.grid_of, pkg.section(0).iter(HP + "tbl")) if (g.rows, g.cols) == (2, 4))
        self.assertLess(abs(sum(g.widths()) - (4 * 5000 + 3 * 120)), 5)


if __name__ == "__main__":
    unittest.main()
