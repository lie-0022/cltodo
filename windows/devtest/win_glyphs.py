"""윈도우 아이콘 글꼴 후보를 실제로 그려 보는 표(클투두 아이콘 번호 확인용). GEOM 을 찍고 8초 뒤 닫힘."""
import ctypes
import tkinter as tk
from tkinter import font as tkfont

try:
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    pass
GROUPS = [("동그라미(끝냄 전)", ["ea3a", "ecca", "e91f", "f136", "e739"]),
          ("체크 원(끝냄)", ["ec61", "e930", "e73e"]),
          ("바 펴기 후보(맥: 네모 + 위아래 화살표)", ["e740", "e73f", "e8cb", "e8ab", "e9a6", "ece7", "e1d9", "e7ac"]),
          ("머리줄·분류", ["e70e", "e70d", "e76c", "e738", "e710", "e712"])]
r = tk.Tk()
r.overrideredirect(True)
r.attributes("-topmost", True)
fams = [f for f in ("Segoe Fluent Icons", "Segoe MDL2 Assets") if f in set(tkfont.families(r))]
cv = tk.Canvas(r, bg="white", highlightthickness=0)
cv.pack(fill="both", expand=True)
lab = tkfont.Font(family="Malgun Gothic", size=-13)
small = tkfont.Font(family="Consolas", size=-12)
gf = {f: tkfont.Font(family=f, size=-26) for f in fams}
y = 10
cv.create_text(10, y, text="글꼴: " + " | ".join(fams), font=lab, anchor="nw")
y += 26
for title, cps in GROUPS:
    cv.create_text(10, y, text=title, font=lab, anchor="nw")
    y += 22
    x = 10
    for cp in cps:
        cv.create_text(x + 30, y, text=cp.upper(), font=small, anchor="n")
        for i, f in enumerate(fams):
            cv.create_text(x + 30, y + 18 + i * 34, text=chr(int(cp, 16)), font=gf[f], anchor="n")
        x += 64
    y += 18 + 34 * max(1, len(fams)) + 10
W, H = max(560, 10 + 64 * 8 + 10), y
r.geometry(f"{W}x{H}+160+160")
r.update()
print(f"GEOM {r.winfo_rootx()},{r.winfo_rooty()},{W},{H}", flush=True)
r.after(8000, r.destroy)
r.mainloop()
