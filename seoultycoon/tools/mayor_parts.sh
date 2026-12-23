#!/bin/bash
# 시장 얼굴·상체 조각만 다시 만든다(BODY=c 앱 드레스 / BODY=j PC 정장)
set -e
cd "$(dirname "$0")"
python3 -I gpt_import.py >/dev/null; python3 -I mayor_sheet.py >/dev/null
