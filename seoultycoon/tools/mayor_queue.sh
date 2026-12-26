#!/bin/bash
# 시장 그림을 차례로 뽑는다(3장씩 동시에). 이미 있는 그림은 건너뛰므로 한도가 풀릴 때마다 같은 명령을 다시 돌리면 이어진다.
#   tools/mayor_queue.sh <작업 폴더> [한 번에 시도할 묶음 수, 기본 99]      끝나면 0, 한도에 걸리면 2(풀리는 시각 출력)
# 원본 저장: assets/gpt/bust/v2/<시장>_<이름>.png   순서: 기준 → 웃음·화남 → 대머리·폭탄머리 → 성형(여자·남자1 먼저, 남자2 나중)
D=$(mkdir -p "$1" && cd "$1" && pwd); N=${2:-99}; cd "$(dirname "$0")/.."; V=$PWD/assets/gpt/bust/v2; mkdir -p "$V" "$D/out"; python3 -I tools/mayor_prompts.py "$D" >/dev/null
cp assets/gpt/bust/f_v1_bighead.png "$D/f_v1.png"; cp assets/gpt/bust/m0_base.png "$D/m0_v1.png"; cp assets/gpt/bust/m2_base.png "$D/m2_v1.png"
Q="f_base m0_base m2_base  f_happy f_angry m0_happy  m0_angry m2_happy m2_angry  f_thin f_perm m0_thin  m0_perm m2_thin m2_perm"
for w in f m0 m2; do for s in s3 s4 s5; do Q="$Q ${w}_${s}_calm ${w}_${s}_happy ${w}_${s}_angry"; done; done
one() { n=$1; w=${n%%_*}; if [ "${n#*_}" = base ]; then r=$D/${w}_v1.png; p=$D/${w}_redo.txt; else r=$V/${w}_base.png; p=$D/$n.txt; fi
  [ -f "$r" ] || { echo "$n: 기준 그림 없음"; return; }; ( cd "$D" && rm -f out/$n.png && timeout 600 codex exec --skip-git-repo-check -s workspace-write -i "$r" - < "$p" > $n.log 2>&1 ); [ -f "$D/out/$n.png" ] && cp "$D/out/$n.png" "$V/$n.png" && echo "$n 완료" || echo "$n 실패"; }
T=(); for n in $Q; do [ -f "$V/$n.png" ] || T+=($n); done; echo "남은 그림 ${#T[@]}장"
for ((i = 0; i < ${#T[@]} && N > 0; i += 3, N--)); do for n in "${T[@]:i:3}"; do one $n & done; wait
  for n in "${T[@]:i:3}"; do if grep -q "usage limit" "$D/$n.log" 2>/dev/null; then grep -o "try again at [^.]*" "$D/$n.log" | tail -1 | sed 's/$/ (UTC)/'; exit 2; fi; done; done
