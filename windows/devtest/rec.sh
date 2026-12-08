#!/bin/sh
# (컨테이너 안) 회색 바탕 위에 --demo 를 띄우고 그 영역을 30fps로 녹화 → /w/out/demo.mp4 (네모 모양은 demo-square.mp4)
#   sh rec.sh [round|square]
STYLE="${1:-round}"
NAME=demo; [ "$STYLE" = square ] && NAME=demo-square
# CLTODO_PETWIN=1: 윈도우처럼 캐릭터를 따로 띄운 창에. 그 창의 투명색 #010203 은 녹화하면서 빼고 바탕화면 색을 깐다
export DISPLAY=:99 CLTODO_DATA=/w/rec.json CLTODO_DEMO_STYLE=$STYLE CLTODO_PETWIN=1
cp /w/demo.json /w/rec.json
rm -f /w/demo-out.txt
python3 -c "
import tkinter as tk
r=tk.Tk(); r.overrideredirect(True); r.geometry('1600x1200+0+0'); r.configure(bg='#5b6b7d'); r.lower(); r.after(40000, r.destroy); r.mainloop()
" &
BG=$!
sleep 0.8
python3 /src/windows/cltodo.pyw --demo > /w/demo-out.txt 2>&1 &
PID=$!
for i in $(seq 1 100); do grep -q "^REGION" /w/demo-out.txt 2>/dev/null && break; sleep 0.1; done
R=$(grep "^REGION" /w/demo-out.txt | head -1 | cut -d' ' -f2)
X=$(echo $R | cut -d, -f1); Y=$(echo $R | cut -d, -f2); W=$(echo $R | cut -d, -f3); H=$(echo $R | cut -d, -f4)
X=$((X>20?X-20:0)); Y=$((Y>20?Y-20:0)); W=$(( (W+40)/2*2 )); H=$(( (H+40)/2*2 ))
ffmpeg -y -loglevel error -f x11grab -framerate 30 -video_size ${W}x${H} -i :99+${X},${Y} \
  -f lavfi -i color=c=0x5b6b7d:s=${W}x${H}:r=30 -t 24 \
  -filter_complex "[0:v]colorkey=0x010203:0.02:0[k];[1:v][k]overlay=shortest=1,format=yuv420p[v]" -map "[v]" \
  -c:v libx264 -crf 18 -movflags +faststart /w/out/$NAME.mp4
wait $PID
kill $BG 2>/dev/null
grep -v "^REGION" /w/demo-out.txt
