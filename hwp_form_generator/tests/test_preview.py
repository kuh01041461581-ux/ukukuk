# -*- coding: utf-8 -*-
"""넣기 전 미리보기: 한컴 전용 기호·칸 안의 표·그림이 빈칸으로 나오지 않는지."""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from PIL import Image, ImageDraw  # noqa: E402

from hwpgen import preview, recipe, registry  # noqa: E402


def filled(fid):
    f = registry.load_form(fid)
    return f.render({x["key"]: x.get("sample") or x["label"] for x in f.fields}, f.meta.get("starter", ""))


class PreviewTests(unittest.TestCase):
    def ink(self, ch, bold=False):
        im = Image.new("RGB", (60, 60), "white")
        preview._pen(30, bold).draw(ImageDraw.Draw(im), 10, 8, ch, (0, 0, 0))
        return sum(1 for v in im.convert("L").tobytes() if v < 128)

    def test_every_symbol_shows(self):
        used = "\U000F012B\U000F02EA▸‣►∙․☐☑㊞◦□■▣ㅇ①❶·△※"                      # 양식에 쓰인 한컴 기호와 자주 쓰는 기호
        used += "".join(chr(0xF02CD + n) for n in range(1, 11)) + "樂"              # 간부회의 동그라미 숫자, 글꼴에 없는 한자(네모로라도)
        for ch in used:
            for bold in (False, True):
                self.assertGreater(self.ink(ch, bold), 0, "U+%05X 이 빈칸으로 나온다" % ord(ch))
        self.assertEqual(self.ink(" "), 0)
        self.assertNotEqual(self.ink("\U000F02CE"), self.ink("\U000F02CF"))            # 1 과 2 는 달라야 한다

    def test_wrap_keeps_every_letter(self):
        text = "가나다 라마바사\U000F012B 아자차카 타파하 " * 6
        lines = preview._pen(14).wrap(text, 120)
        self.assertGreater(len(lines), 3)
        self.assertEqual("".join(lines), text)
        self.assertEqual(preview._pen(14).wrap("", 100), [""])

    def test_table_inside_a_cell(self):
        pkg = filled("meeting_card")

        def inner(steps):
            return [p for s in steps if s["k"] == "tbl" for c in s["cells"] for p in c["paras"] if p["k"] == "tbl"]
        self.assertEqual(len(inner(recipe.extract(pkg, nested=True)[0]["steps"])), 1)
        self.assertEqual(inner(recipe.extract(pkg)[0]["steps"]), [])                    # 엔진이 쓰는 읽기는 그대로

    def test_pictures_are_drawn(self):
        page = preview.render_pages(filled("report_mayor"))[0].convert("HSV")
        head = page.crop((0, 0, page.width, page.height // 5))                          # 머리 표의 시 로고: 색이 있는 그림
        self.assertGreater(sum(1 for v in head.getchannel("S").tobytes() if v > 120), 300)

    def test_rows_grow_with_their_content(self):
        cv = preview._Canvas(None)
        cv.images = {}
        para = {"k": "p", "para": {"ls": 160}, "runs": [{"text": "긴 글 " * 60, "cs": {"h": 1000}}]}
        t = {"k": "tbl", "colw": [10000, 10000], "rowh": [1500, 1500],
             "cells": [{"r": r, "c": c, "rs": 1, "cs": 1, "paras": [para] if (r, c) == (0, 0) else []} for r in (0, 1) for c in (0, 1)]}
        cv.fit_rows(t)
        self.assertGreater(t["rowh"][0], 8000)
        self.assertEqual(t["rowh"][1], 1500)


if __name__ == "__main__":
    unittest.main()
