#!/usr/bin/env python3
"""맥 그림(docs/measure_mac.py 가 뽑은 2배 그림)과 윈도우 위젯 그림(run.sh 가 찍은 1배)을 나란히 붙인다. Pillow 필요.
  python3 windows/devtest/compare.py 맥그림폴더 윈도우그림폴더 결과폴더"""
import os
import sys

from PIL import Image, ImageDraw, ImageFont

mac, win, out = sys.argv[1:4]
os.makedirs(out, exist_ok=True)
try:
    font = ImageFont.truetype("/System/Library/Fonts/AppleSDGothicNeo.ttc", 15)
except OSError:
    font = ImageFont.load_default()
PANELS = {
    "전체": [("full", "맥 · 라이트"), ("full", "윈도우 코드 · 라이트"), ("fulld", "맥 · 다크"), ("fulld", "윈도우 코드 · 다크")],
    "편집칸": [("edit", "맥 (입력 칸은 노란 칸으로 그려짐)"), ("edit", "윈도우 코드"), ("new", "맥 · 새 항목"), ("new", "윈도우 코드 · 새 항목")],
    "접힘·바": [("compact", "맥 · 접힘"), ("compact", "윈도우 코드 · 접힘"), ("mini", "맥 · 바"), ("mini", "윈도우 코드 · 바")],
    "모양-네모": [("fullsq", "맥 · 네모(개발자 도구)"), ("fullsq", "윈도우 코드 · 네모"), ("compactsq", "맥 · 네모 접힘"),
               ("compactsq", "윈도우 코드 · 네모 접힘")],
    "캐릭터": [("pet", "맥 · 둥글게"), ("pet", "윈도우 코드 · 둥글게"), ("petsq", "맥 · 네모"), ("petsq", "윈도우 코드 · 네모")],
}
for title, cells in PANELS.items():
    ims = []
    for i, (name, label) in enumerate(cells):
        p = os.path.join(mac if i % 2 == 0 else win, name + ".png")
        if not os.path.exists(p):
            ims = None
            break
        im = Image.open(p).convert("RGBA")
        if i % 2 == 0:                       # 맥 그림은 2배 → 1배로
            im = im.resize((im.width // 2, im.height // 2), Image.LANCZOS)
        # 캐릭터는 둘 다 바탕이 투명 → 바탕화면 색(#5b6b7d) 위에 놓아 흰 네모가 없는지 보이게
        flat = Image.new("RGBA", im.size, (91, 107, 125, 255) if title == "캐릭터" else (255, 255, 255, 255))
        flat.alpha_composite(im)
        im = flat.convert("RGB")
        if title == "캐릭터":                # 작으니 3배로 키워 본다
            im = im.resize((im.width * 3, im.height * 3), Image.NEAREST)
        if title == "편집칸":
            im = im.crop((0, 0, im.width, min(im.height, 520)))
        ims.append((im, label))
    if not ims:
        continue
    pad, top = 14, 30
    W = sum(im.width for im, _ in ims) + pad * (len(ims) + 1)
    H = max(im.height for im, _ in ims) + top + pad
    sheet = Image.new("RGB", (W, H), "#9aa3ad")
    d = ImageDraw.Draw(sheet)
    x = pad
    for im, label in ims:
        sheet.paste(im, (x, top))
        d.text((x, 8), label, fill="#111", font=font)
        x += im.width + pad
    path = os.path.join(out, f"비교-{title}.png")
    sheet.save(path)
    print(path)
