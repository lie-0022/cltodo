"""중립 바탕 창: 회색 + 옅은 사선 + 예시 글씨. 캐릭터 뒤가 투명한지 보이고, 개인 화면은 찍히지 않게 시험 동안 깐다.
  pythonw backdrop.py [초=60]   (클투두 창은 늘 위라 이 바탕 위에 뜬다)"""
import ctypes
import sys
import tkinter as tk

try:
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    pass
secs = float(sys.argv[1]) if len(sys.argv) > 1 else 60
r = tk.Tk()
r.overrideredirect(True)
W, H = r.winfo_screenwidth(), r.winfo_screenheight()
r.geometry(f"{W}x{H}+0+0")
cv = tk.Canvas(r, bg="#5b6b7d", highlightthickness=0)
cv.pack(fill="both", expand=True)
for k in range(-H, W, 28):
    cv.create_line(k, 0, k + H, H, fill="#64768a", width=2)
for i, y in enumerate(range(30, H, 46)):
    cv.create_text(24 + (i % 3) * 30, y, anchor="w", fill="#d4dde7", font=("Malgun Gothic", 13),
                   text="뒤 창 글씨 — 캐릭터 둘레로 이 글씨와 줄무늬가 보이면 투명이 된 거예요 · " * 4)
r.lift()
r.after(int(secs * 1000), r.destroy)
r.mainloop()
