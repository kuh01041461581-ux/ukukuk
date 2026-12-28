"""저장·백업·엑셀 읽기 기본 동작 시험 (창 없이). 실행: python expense-tracker/tests/test_api.py"""
import json, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import openpyxl
import app

d = Path(tempfile.mkdtemp())
a = app.Api(d)
assert a.load_state() == ""
assert a.save_state('{"a":1}')["ok"] and a.save_state('{"a":2}')["ok"]
assert not a.save_state("깨진 내용")["ok"]
assert json.loads(a.load_state()) == {"a": 2}
assert list((d / "backups").glob("data-*.json"))

wb = openpyxl.Workbook(); ws = wb.active; ws.title = "사무관리비"
ws["A2"] = "2026.11.06.기준"
ws["A4"] = "사무관리비"
ws["A5"], ws["B5"], ws["C5"], ws["E5"], ws["H5"] = 1, "문화유적지 보존관리", 18800000, 17404350, "비고"
x = d / "t.xlsx"; wb.save(x)
import base64
r = app.Api(d).import_xlsx_data("t.xlsx", base64.b64encode(x.read_bytes()).decode(), 2026)
assert "util" not in r and r["lines"][0]["budget"] == 18800000 and r["lines"][0]["spent"] == 17404350 and r["asOf"] == "2026-11-06"
bad = app.Api(d).import_xlsx_data("t.xlsx", base64.b64encode(b"not excel").decode(), 2026)
assert "error" in bad

# 통계목별 조회: 집행액은 당해예산만 읽고, 이월 행은 따로 돌려준다(결산 점검용)
def ledger(rows, extra=()):
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = "통계목별조회"
    ws.append(["부서명", "세부사업", "통계목", None, "예산구분", *extra, "예산현액", "원인행위누계액", "결의누계액", "지급누계액", "집행누계액"])
    for row in rows:
        ws.append(row)
    p = d / "ledger.xlsx"; wb.save(p)
    return app.Api(d).import_xlsx_data("ledger.xlsx", base64.b64encode(p.read_bytes()).decode(), 2026)["ledger"]


led = ledger([["가상과", "유적 정비", "40101", "시설비", "당해예산", 100, 90, 80, 70, 60],
              ["가상과", "유적 정비", "40101", "시설비", "명시이월", 50, 40, 30, 20, 10],
              ["가상과", "유적 정비", "20101", "사무관리비", "사고이월", 9, 8, 7, 6, 5]])
assert [(e["code"], e["budget"], e["paid"]) for e in led["entries"]] == [("40101", 100, 60)] and led["skipped"] == 2 and led["dept"] == "가상과"
assert [(c["kind"], c["code"], c["budget"], c["commit"], c["resolved"], c["paid"]) for c in led["carry"]] == [("명시이월", "40101", 50, 40, 30, 10), ("사고이월", "20101", 9, 8, 7, 5)]
assert led["funds"] == []

# 재원 열이 있으면 재원별 금액을 따로 모으고, 같은 사업·통계목은 한 줄로 합친다
led = ledger([["가상과", "유적 정비", "40101", "시설비", "당해예산", "국비", 70, 70, 60, 60, 50],
              ["가상과", "유적 정비", "40101", "시설비", "당해예산", "시비", 30, 30, 20, 20, 10],
              ["가상과", "유적 정비", "20101", "사무관리비", "당해예산", "국비", 7, 7, 7, 7, 7]], extra=["재원구분"])
assert [(e["code"], e["budget"], e["commit"], e["resolved"], e["paid"], e["order"]) for e in led["entries"]] == [("40101", 100, 100, 80, 60, 80), ("20101", 7, 7, 7, 7, 7)]
assert [(f["code"], f["src"], f["budget"], f["paid"]) for f in led["funds"]] == [("40101", "국비", 70, 50), ("40101", "시비", 30, 10), ("20101", "국비", 7, 7)]
print("OK")
