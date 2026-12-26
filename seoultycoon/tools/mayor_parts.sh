#!/bin/bash
# 시장 얼굴·상체 조각만 다시 만든다(BODY=c 앱 드레스 / BODY=j PC 정장)
set -e
cd "$(dirname "$0")"
python3 -I gpt_import.py >/dev/null; python3 -I mayor_sheet.py >/dev/null; python3 -I portrait_sheet.py >/dev/null   # 마지막 줄이 파마 머리(fh6)를 새 그림으로 되돌린다
