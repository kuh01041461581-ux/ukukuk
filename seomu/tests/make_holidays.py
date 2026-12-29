#!/usr/bin/env python3
"""저장소의 holidays_kr.py 규칙으로 2024~2030 공휴일 표를 만들어 seomu/shared/holidays.js 에 쓴다.
2026년부터 공휴일이 된 노동절과 제헌절은 여기에서 더한다(holidays_kr.py 는 탁상달력이 쓰는 것이라 고치지 않는다)."""
import json, pathlib, sys
root = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root))
import holidays_kr
FROM_2026 = {(5, 1): "노동절", (7, 17): "제헌절"}  # 공휴일에 관한 법률 제2조(2026년 개정). 대체공휴일도 준다
holidays_kr.SUBSTITUTABLE = set(holidays_kr.SUBSTITUTABLE) | set(FROM_2026.values())
FIXED = dict(holidays_kr.FIXED)
out = {}
for y in range(2024, 2031):
    holidays_kr.FIXED = {**FIXED, **(FROM_2026 if y >= 2026 else {})}
    for d, n in sorted(holidays_kr.holidays(y).items()):
        out[d.isoformat()] = n
js = "/* 공휴일(자동 생성: seomu/tests/make_holidays.py). 임시공휴일은 알려진 것만 */\nvar SEOMU_HOLIDAYS = " + json.dumps(out, ensure_ascii=False) + ";\n"
(root / "seomu/shared/holidays.js").write_text(js, encoding="utf-8")
print(len(out), "days")
