#!/bin/zsh
# 윈도우 위젯을 맥에서 화면 없이 시험: 컨테이너 가상 화면에서 자체 시험 + 모드별 그림 + 시연 영상(+ 맥 그림과 비교).
# 사용자 커서를 뺏지 않는다(아무 창도 안 뜸). 도커(또는 colima) 필요.
#   windows/devtest/run.sh [결과폴더]            결과: selftest.txt · interact.txt · *.png · demo.mp4 · demo-square.mp4
#                                                (맥 그림이 있으면) 비교-*.png
#   MAC_SHOTS=맥그림폴더 windows/devtest/run.sh   맥 그림은 python3 docs/measure_mac.py 가 알려 주는 폴더
set -euo pipefail
cd "$(dirname "$0")/../.."
ROOT="$PWD"
OUT="${1:-$(mktemp -d -t cltodo-devtest)}"
IMG=cltodo-devtest:1
NAME=cltodo-devtest-$$
mkdir -p "$OUT"
docker image inspect $IMG >/dev/null 2>&1 || docker build -t $IMG windows/devtest
docker run -d --name $NAME -v "$ROOT":/src:ro $IMG sleep 600 >/dev/null
trap 'docker rm -f $NAME >/dev/null 2>&1 || true' EXIT
docker exec $NAME sh -c 'Xvfb :99 -screen 0 1600x1200x24 >/dev/null 2>&1 & sleep 1; mkdir -p /w/out; python3 /src/docs/demo_data.py /w/demo.json'
docker cp windows/devtest/shots.py $NAME:/w/shots.py
docker cp windows/devtest/rec.sh $NAME:/w/rec.sh
docker cp windows/devtest/interact.py $NAME:/w/interact.py
echo "== 자체 시험"
docker exec -e DISPLAY=:99 -e CLTODO_DATA=/w/data.json $NAME sh -c 'cp /w/demo.json /w/data.json; python3 /src/windows/cltodo.pyw --selftest' | tee "$OUT/selftest.txt"
echo "== 진짜 클릭·입력(xdotool)"
docker exec $NAME python3 /w/interact.py /src/windows/cltodo.pyw /w/demo.json | tee "$OUT/interact.txt" || true
echo "== 진짜 클릭·입력 — 윈도우처럼 캐릭터를 따로 띄운 창으로(CLTODO_PETWIN=1)"
docker exec -e CLTODO_PETWIN=1 $NAME python3 /w/interact.py /src/windows/cltodo.pyw /w/demo.json | tee "$OUT/interact-petwin.txt" || true
echo "== 모드별 그림"
docker exec -e DISPLAY=:99 $NAME python3 /w/shots.py /src/windows/cltodo.pyw /w/demo.json /w/out
echo "== 시연 영상(약 24초씩, 둥글게·네모)"
docker exec $NAME sh /w/rec.sh round
docker exec $NAME sh /w/rec.sh square
docker cp $NAME:/w/out/. "$OUT/"
if [[ -n "${MAC_SHOTS:-}" ]]; then
  python3 windows/devtest/compare.py "$MAC_SHOTS" "$OUT" "$OUT"
fi
echo "결과: $OUT"
