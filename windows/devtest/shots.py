"""(컨테이너 안) 예시 데이터로 위젯을 띄우고 모드별 그림을 찍는다: full·compact·mini·edit·new·fulld·compactd.
python3 shots.py /src/windows/cltodo.pyw /w/demo.json /w/out"""
import importlib.machinery
import importlib.util
import os
import shutil
import subprocess
import sys

src, demo, out = sys.argv[1], sys.argv[2], sys.argv[3]
os.makedirs(out, exist_ok=True)
shutil.copy(demo, "/w/shot.json")
os.environ["CLTODO_DATA"] = "/w/shot.json"
os.environ["CLTODO_PETWIN"] = "1"      # 윈도우처럼 캐릭터를 따로 띄운 창에(그 창의 투명색 #010203 은 찍은 뒤 뺀다)
loader = importlib.machinery.SourceFileLoader("cltodo", src)
spec = importlib.util.spec_from_loader("cltodo", loader)
m = importlib.util.module_from_spec(spec)
loader.exec_module(m)

app = m.App(selftest=True)
r = app.root
W = app.I(m.SPEC["default_w"])


def snap(name, h=None):
    app.set_geo(0, 0, W, h or app.geo()[3])
    r.update()
    app.render()
    for _ in range(6):
        r.update()
        r.after(40)
    x, y, w, hh = r.winfo_rootx(), r.winfo_rooty(), r.winfo_width(), r.winfo_height()
    subprocess.run(["import", "-window", "root", "-crop", f"{w}x{hh}+{x}+{y}", "+repage",
                    os.path.join(out, name + ".png")], check=True)
    print(name, w, hh, flush=True)


def mode(m_):
    app.set_mode(m_)
    r.update()


app.full_h = app.I(738)
mode("full")
snap("full", app.I(738))
mode("compact")
snap("compact")
mode("mini")
snap("mini")
mode("full")
first = next(i for i in app.store.urgent() if i["id"] == "a2")        # 맥 --edit "urgent|a2" 와 같은 항목
app.start_edit("urgent", first)
snap("edit", app.I(738))
app.close_editor()
app.start_new(app.store.cats()[0])                                     # 맥 --new 회사
snap("new", app.I(738))
app.close_editor()
# 모양 「네모(개발자 도구)」
app.set_style("square")
mode("full")
snap("fullsq", app.I(738))
mode("compact")
snap("compactsq")
mode("full")


def snap_pet(name):
    side = app.I(m.SPEC["pet"])
    app.set_mode("pet")
    r.update()
    app.set_geo(0, 0, side, side)      # 캐릭터 창(app.win())
    w_ = app.win()
    w_.update()
    app._stop_pet()
    app.draw_pet(0.6)                 # 맥 --snapshot --pet 과 같은 순간(phase 0.6)
    w_.update()
    x, y = w_.winfo_rootx(), w_.winfo_rooty()
    path = os.path.join(out, name + ".png")
    # 윈도우는 창에서 #010203 을 투명하게 뚫는다 — 리눅스 가상 화면엔 그 기능이 없어 찍은 뒤 같은 색을 뺀다
    subprocess.run(["import", "-window", "root", "-crop", f"{side}x{side}+{x}+{y}", "+repage",
                    "-transparent", m.App.KEY, path], check=True)
    print(name, side, side, flush=True)


snap_pet("petsq")
app.set_style("round")
snap_pet("pet")
app.set_mode("full")
m.system_dark = lambda: True
app.apply_theme()
snap("fulld", app.I(738))
mode("compact")
snap("compactd")
r.destroy()
