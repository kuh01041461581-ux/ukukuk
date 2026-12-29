#!/bin/bash
# 시장 얼굴·상체 조각만 다시 만든다(BODY=c 앱 드레스 / BODY=j PC 정장)
set -e
cd "$(dirname "$0")"
python3 -I gpt_import.py >/dev/null; python3 -I mayor_sheet.py >/dev/null; python3 -I portrait_sheet.py >/dev/null   # 마지막 줄이 파마 머리(fh6)를 새 그림으로 되돌린다
python3 -I bust_apply.py >/dev/null        # 새 흉상(assets/gpt/bust/use)으로 시장 조각을 덮어쓴다. 어긋나면 여기서 빌드가 멈춘다
python3 -I people_sheet.py >/dev/null; python3 -I scene_sheet.py photo >/dev/null   # portrait_sheet 가 덮어쓴 비서·등장인물 초상을 새 그림으로 되돌리고, 영정 사진의 작은 얼굴을 다시 넣는다
