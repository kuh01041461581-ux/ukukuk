# -*- coding: utf-8 -*-
"""글 조각(탭·묶음빈칸 뒤 글), 표, 저장 파일이 이상해도 양식이 만들어지고 프로그램이 열리는지."""
import json
import os
import re
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)

from hwpgen import package as P, registry  # noqa: E402
from hwpgen.package import HP, Package  # noqa: E402
from test_render import check_package  # noqa: E402

FORMS = os.path.join(ROOT, "forms")
ROOTS = [FORMS]
NS = ' xmlns:hp="http://www.hancom.co.kr/hwpml/2011/paragraph"'


def para(inner):
    return P.parse_xml(('<hp:p%s id="0" paraPrIDRef="0" styleIDRef="0"><hp:run charPrIDRef="0">%s</hp:run></hp:p>' % (NS, inner)).encode("utf-8"))


def body_forms():
    return [(fid, m) for fid, _, m in registry.list_forms(ROOTS) if m["kind"] == "report" and m.get("has_body", True)]


class TextPieceTests(unittest.TestCase):
    def test_text_after_tab_is_read(self):
        p = para('<hp:t>◦ 사업<hp:tab width="4000" leader="0" type="1"/>기간<hp:fwSpace/>: 2026<hp:lineBreak/>년</hp:t>')
        self.assertEqual(P.own_text(p), "◦ 사업\t기간\u3000: 2026\n년")
        self.assertEqual(P.ptext(p), P.own_text(p))

    def test_paragraph_with_text_only_after_a_tab_is_not_blank(self):
        p = para('<hp:t><hp:tab width="4000" leader="0" type="1"/>끝줄</hp:t>')
        self.assertFalse(P._is_blank_para(p))
        self.assertTrue(P._has_content(p))

    def test_set_t_replaces_everything(self):
        t = para('<hp:t>가<hp:tab/>나<hp:fwSpace/>다</hp:t>').find(".//" + HP + "t")
        P.set_t(t, "새\t글\n둘째 줄")
        self.assertEqual([P.local(c) for c in t], ["tab", "lineBreak"])
        self.assertEqual(P.t_text(t), "새\t글\n둘째 줄")
        P.set_t(t, "")
        self.assertEqual((len(t), P.t_text(t)), (0, ""))

    def test_import_keeps_place_after_a_wide_space(self):
        from hwpgen import weekly
        pk = Package.load(os.path.join(FORMS, "weekly_plan", "template.hwpx"))
        sec = pk.section(0)
        for x in ('<hp:t>1 가을 음악회 (문화유산과 홍길동 5708)</hp:t>', '<hp:t>◦ 일시 :<hp:fwSpace/>2026. 11. 20.(금) 14:00</hp:t>', '<hp:t>◦ 장소 :<hp:fwSpace/>시청 대강당</hp:t>'):
            sec.append(para(x))
        it = weekly.parse_plan_lines(weekly.plan_text_lines(pk), 2026)[0]
        self.assertEqual((it["date"], it["time"], it["place"]), ("2026-11-20", "14:00", "시청 대강당"))

    def test_no_raw_tab_or_newline_in_made_files(self):
        """입력에 탭·줄바꿈이 있으면 한글이 쓰는 요소로 바꿔 넣는다"""
        for fid, folder, meta in registry.list_forms(ROOTS):
            if meta["kind"] != "report":
                continue
            f = registry.load_form(fid, ROOTS)
            vals = {x["key"]: "가\t나\n다" for x in f.fields}
            pkg = f.render(vals, "□ 제\t목\n◦ 일시:\t2026\t오전\n◦ 글\t글\n| 가\t나 | 다 |" if meta.get("has_body", True) else "")
            sec = Package.load(pkg.to_bytes()).section(0)
            for t in sec.iter(HP + "t"):
                for s in [t.text or ""] + [c.tail or "" for c in t]:
                    self.assertNotRegex(s, r"[\t\n\r]", fid)

    def test_frame_fill_keeps_the_label(self):
        """이월 조서의 '◦ 사업기간<탭> : ' 칸에 값을 채워도 이름과 쌍점이 남는다"""
        from hwpgen import framefill
        pkg = registry.load_form("carry_item", ROOTS).render({}, "")
        before = [P.own_text(p) for p in pkg.section(0).iter(HP + "p")]
        n = framefill.fill_frame(pkg, "◦ 사업명: 미륵사지 정비\n◦ 사업기간: 2026. 1. ~ 12.\n◦ 이월액: 100백만원\n◦ 사업비: 300백만원\n◦ 사업위치: 금마면")
        after = [P.own_text(p) for p in pkg.section(0).iter(HP + "p")]
        self.assertGreater(n, 0)
        for a, b in zip(before, after):
            self.assertTrue(b.startswith(a.rstrip()), (a, b))


class TableTests(unittest.TestCase):
    def test_any_table_in_any_body_form(self):
        """표 견본이 없는 양식·칸 수가 다른 표도 양식 전체가 멈추지 않고 표로 들어간다"""
        rows = {1: "| 한칸 |", 2: "| 구분 | 내용 |\n| 가 | 나 |", 3: "| 하나 | 둘 | 셋 |", 4: "| ㄱ1 | ㄱ2 | ㄱ3 | ㄱ4 |\n| ㄴ1 | ㄴ2 |", 5: "| a1 | a2 | a3 | a4 | **a5** |\n| b1 | b2 | b3 | b4 | b5 |",
                9: "|" + "|".join("c%d" % i for i in range(9)) + "|"}
        for fid, meta in body_forms():
            if meta["style"].get("body_mode") == "plain":
                continue
            f = registry.load_form(fid, ROOTS)
            for n, tb in rows.items():
                pkg = f.render({x["key"]: "값" for x in f.fields}, "□ 개요\n◦ 위 줄\n%s\n◦ 아래 줄" % tb)
                pk2 = check_package(self, pkg)
                txt = P.ptext(pk2.section(0))
                for cell in re.findall(r"[^|\s*]+", tb):
                    self.assertIn(cell, txt, (fid, n))
                tbls = [t for t in pk2.section(0).iter(HP + "tbl") if re.findall(r"[^|\s*]+", tb)[0] in P.ptext(t)]
                t = min(tbls, key=lambda x: len(P.ptext(x)))
                self.assertEqual(len(t.findall(HP + "tr")), tb.count("\n") + 1, (fid, n))
                w = int(t.find(HP + "sz").get("width"))
                for tr in t.findall(HP + "tr"):                      # 줄마다 칸 너비의 합이 표 너비와 같다
                    self.assertEqual(sum(int(c.find(HP + "cellSz").get("width")) for c in tr.findall(HP + "tc")), w, (fid, n))

    def test_event_starter_keeps_blank_rows(self):
        """행사 보고의 기본 틀에 있는 빈 표 줄(본 행사 아래 두 줄)이 사라지지 않는다"""
        f = registry.load_form("report_event", ROOTS)
        pkg = f.render({}, f.meta["starter"])
        t = next(t for t in pkg.section(0).iter(HP + "tbl") if "폐회사" in P.ptext(t) and "등록" in P.ptext(t))
        self.assertEqual(len(t.findall(HP + "tr")), f.meta["starter"].count("\n|"))

    def test_object_ids_are_unique(self):
        for fid, folder, meta in registry.list_forms(ROOTS):
            f = registry.load_form(fid, ROOTS)
            pkg = {"weekly_cover": lambda: f.render({"start": "2026-11-09"}), "weekly_plan": lambda: f.render({"org": "국", "items": []}),
                   "weekly_schedule": lambda: f.render({"org": "국", "start": "2026-11-09", "events": []})}.get(fid, lambda: f.render({}, ""))()
            ids = [e.get("id") for e in Package.load(pkg.to_bytes()).section(0).iter() if isinstance(e.tag, str) and P.local(e) in P._ID_TAGS and e.get("id")]
            self.assertEqual(len(ids), len(set(ids)), fid)


class BrokenFileTests(unittest.TestCase):
    """저장된 파일 하나가 깨졌다고 프로그램이 안 열리면 안 된다"""

    def setUp(self):
        self.old = os.environ.get("APPDATA")
        self.tmp = tempfile.TemporaryDirectory()
        os.environ["APPDATA"] = self.tmp.name

    def tearDown(self):
        if self.old is None:
            os.environ.pop("APPDATA", None)
        else:
            os.environ["APPDATA"] = self.old
        self.tmp.cleanup()

    def _write(self, rel, text):
        p = os.path.join(registry.user_dir(), rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(text)
        return p

    def test_broken_user_forms_are_skipped(self):
        n = len(registry.list_forms(ROOTS))
        for i, s in enumerate(("{깨짐", "", "[]", "null", '{"name": "아이디 없음"}', '{"id": "x"}', '{"id": "y", "name": "이름", "kind": "모르는종류"}')):
            self._write("forms/bad%d/form.json" % i, s)
        self.assertEqual(len(registry.list_forms()), n)
        self.assertEqual(len(registry.broken_forms()), 7)

    def test_broken_settings_do_not_stop_the_program(self):
        import datetime
        from hwpgen import profile as PR
        mon = datetime.date(2026, 11, 9)
        for s in ("[]", "{}", "null", "", "{깨짐", '{"items": null}', '{"items": [1, null, {"title": "정상"}]}', '{"items": {"a": 1}}'):
            self._write("weeks/2026-11-09.json", s)
            d = PR.load_week(mon)
            self.assertIsInstance(d["items"], list, s)
            self.assertTrue(all(isinstance(i, dict) for i in d["items"]), s)
            self._write("profile.json", s)
            self.assertTrue(all(isinstance(v, (str, bool)) for v in PR.load_profile().values()), s)
            self._write("ui.json", s)
            self.assertIsInstance(PR.load_ui(), dict, s)
        self._write("profile.json", '{"org": null, "dept": 3, "staff_name": "홍길동"}')
        p = PR.load_profile()
        self.assertEqual((p["org"], p["dept"], p["staff_name"]), ("문화교육국", "3", "홍길동"))
        PR.push_recent({"recent": None}, "recent", "a", 3)

    def test_broken_file_is_kept_aside(self):
        """깨진 주간 자료를 덮어써 버리지 않고 따로 남겨 둔다"""
        import datetime
        from hwpgen import profile as PR
        mon = datetime.date(2026, 11, 9)
        p = self._write("weeks/2026-11-09.json", '{"items": [{"title": "중요한 일정"')
        PR.load_week(mon)
        PR.save_week(mon, {"items": []})
        kept = [n for n in os.listdir(os.path.dirname(p)) if "broken" in n]
        self.assertEqual(len(kept), 1)
        with open(os.path.join(os.path.dirname(p), kept[0]), encoding="utf-8") as f:
            self.assertIn("중요한 일정", f.read())

    def test_failed_save_keeps_the_old_file(self):
        import datetime
        from hwpgen import profile as PR
        mon = datetime.date(2026, 11, 9)
        PR.save_week(mon, {"items": [{"title": "그대로"}]})
        with self.assertRaises(TypeError):
            PR.save_week(mon, {"items": [{"title": object()}]})           # 쓰다가 실패
        self.assertEqual(PR.load_week(mon)["items"][0]["title"], "그대로")
        self.assertEqual([n for n in os.listdir(os.path.join(registry.user_dir(), "weeks")) if n.endswith(".tmp")], [])
        with open(os.path.join(registry.user_dir(), "weeks", "2026-11-09.json"), encoding="utf-8") as f:
            json.load(f)


if __name__ == "__main__":
    unittest.main()
