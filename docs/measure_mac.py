#!/usr/bin/env python3
"""맥 클투두 화면 실측: 예시 데이터로 `--snapshot` 그림을 뽑아(창이 뜨지 않음) docs/DESIGN.md 의 색·높이를 다시 잰다.

  python3 docs/measure_mac.py [앱 실행 파일]   (기본: build/클투두.app)
그림은 임시 폴더에 남기고 경로를 알려 준다. Pillow 필요.
"""
import json
import os
import subprocess
import sys
import tempfile
from collections import Counter

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from demo_data import demo   # noqa: E402  (윈도우 시험과 같은 예시 데이터)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "build/클투두.app/Contents/MacOS/ClTodo")


def hx(p):
    return "#%02x%02x%02x" % p[:3]


def main():
    work = tempfile.mkdtemp(prefix="cltodo-measure-")
    data = os.path.join(work, "demo.json")
    with open(data, "w", encoding="utf-8") as f:
        json.dump(demo(), f, ensure_ascii=False)
    shots = {"full": [], "fulld": ["--dark"], "compact": ["--compact"], "mini": ["--mini"],
             "edit": ["--edit", "urgent|a2"], "new": ["--new", "회사"],   # 편집 칸: 입력 칸·단추는 노란 칸으로 그려짐(자리·크기만)
             "fullsq": ["--square"], "compactsq": ["--compact", "--square"], "pet": ["--pet"], "petsq": ["--pet", "--square"]}
    for name, flags in shots.items():
        subprocess.run([APP, "--snapshot", os.path.join(work, name + ".png"), *flags],
                       env=dict(os.environ, CLTODO_DATA=data), check=True, capture_output=True)
    for name in ("full", "fulld"):
        im = Image.open(os.path.join(work, name + ".png")).convert("RGB")
        px = im.load()
        print(f"== {name} ({im.size[0] // 2}×{im.size[1] // 2}pt)")
        col = [hx(px[30, y]) for y in range(im.size[1])]
        runs, s = [], 0
        for y in range(1, len(col)):
            if col[y] != col[y - 1]:
                runs.append((s // 2, (y + 1) // 2, col[s]))
                s = y
        print("  x=15pt 세로 띠(시작pt, 끝pt, 색):", [r for r in runs if r[1] - r[0] >= 1])
        dom = lambda box: Counter(hx(p) for p in im.crop(box).getdata()).most_common(2)   # noqa: E731
        print("  bg", hx(px[700, 20]), "urgent", hx(px[300, 300]), "section", hx(px[400, 525]))
        print("  제목 글씨", dom((100, 170, 260, 200)), "메모", dom((170, 210, 290, 235)), "날짜", dom((98, 28, 196, 56)))
    for name in ("compact", "mini", "edit", "new"):
        im = Image.open(os.path.join(work, name + ".png"))
        print(f"== {name}: {im.size[0] // 2}×{im.size[1] // 2}pt")
    print("그림:", work)


if __name__ == "__main__":
    main()
