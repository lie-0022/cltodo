#!/usr/bin/env python3
"""클투두 — 화면 위에 늘 떠 있는 작은 할일 창 (윈도우·리눅스용, Tkinter).

맥용 앱(Sources/main.swift)과 같은 데이터 파일(todos.json)을 쓴다. 파이썬만 있으면 돌고 따로 깔 것이 없다.
데이터는 1초마다 다시 읽고, 고칠 때는 todo.py 와 같은 잠금을 잡고 「다시 읽기 → 그 항목만 고치기 → 한 번에 쓰기」.

  pythonw cltodo.pyw            켜기
  python  cltodo.pyw --selftest 시험(시험용 데이터에서만: CLTODO_DATA 지정 필요)

모드: 전체 / 접힘(오늘·밀린 것만) / 바(맨 위 한 줄) / 캐릭터(가장 작게 — 누르면 전체로 펼쳐진다)
"""
import datetime as dt
import json
import math
import os
import time
import sys
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (HERE, os.path.join(HERE, "..", "scripts")):   # 설치본은 같은 폴더, 저장소에서는 ../scripts
    if os.path.exists(os.path.join(_p, "todo.py")):
        sys.path.insert(0, _p)
        break
import todo as core   # noqa: E402  (data_path·load·save·locked·parse_due 를 같이 쓴다)

import tkinter as tk   # noqa: E402
from tkinter import ttk   # noqa: E402

WIN = os.name == "nt"
FONT = "Malgun Gothic" if WIN else ("Apple SD Gothic Neo" if sys.platform == "darwin" else "Noto Sans CJK KR")
UI_FILE = os.path.join(core.SUPPORT, "ui.json")
STATUS_LABEL = {"todo": "할 일", "doing": "하는 중", "waiting": "답 기다림", "done": "끝"}

LIGHT = dict(bg="#fbfbfb", fg="#1c1c1e", memo="#5c5c61", line="#e3e3e6", sec="#f0f0f1", red="#c8191e",
             redbg="#fbeceb", blue="#0a5fd8", orange="#b85a00", green="#1f7a3a", chip="#e6e6e9")
DARK = dict(bg="#1f1f21", fg="#f2f2f4", memo="#b4b4ba", line="#3a3a3e", sec="#2b2b2e", red="#ff6b68",
            redbg="#3a2424", blue="#6aa8ff", orange="#ffa24a", green="#5fd083", chip="#3a3a3f")


def system_dark():
    if not WIN:
        return False
    try:
        import winreg
        k = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                           r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize")
        return winreg.QueryValueEx(k, "AppsUseLightTheme")[0] == 0
    except Exception:
        return False


def is_done(it):
    return it.get("status") == "done"


def due_badge(due, today):
    """(글자, 색 이름)"""
    if not due:
        return "", "memo"
    try:
        d = dt.date.fromisoformat(due)
    except ValueError:
        return due, "memo"
    t = dt.date.fromisoformat(today)
    if d < t:
        return f"{core.pretty(d)} 밀림", "red"
    if d == t:
        return "오늘", "orange"
    if d == t + dt.timedelta(days=1):
        return "내일", "blue"
    return core.pretty(d), "memo"


class Store:
    """데이터 파일 읽기·쓰기. 쓰기는 늘 잠금 안에서 최신 파일을 다시 읽고 한 항목만 고친다."""

    def __init__(self):
        self.path = core.DATA
        self.data = {"categories": list(core.DEFAULT_CATS), "items": []}
        self.problem = None
        self.stamp = None
        if not os.path.exists(self.path):
            with core.locked():
                if not os.path.exists(self.path):
                    core.save(self.data)
        self.reload(force=True)

    def _stamp(self):
        try:
            st = os.stat(self.path)
            return (st.st_mtime_ns, st.st_size)
        except OSError:
            return None

    def reload(self, force=False):
        """바뀌었으면 다시 읽고 True"""
        s = self._stamp()
        if not force and s == self.stamp:
            return False
        self.stamp = s
        try:
            self.data = core.load()
            if not isinstance(self.data.get("items"), list):
                raise ValueError("items")
            self.problem = None
        except Exception:
            self.problem = "데이터 파일 형식이 깨졌어요 — 고칠 때까지 저장하지 않아요"
        return True

    def mutate(self, fn):
        if self.problem:
            return
        with core.locked():
            d = core.load()
            if fn(d) is not False:
                core.save(d)
        self.reload(force=True)

    @staticmethod
    def _find(d, iid):
        return next((i for i in d["items"] if i.get("id") == iid), None)

    def set_fields(self, iid, **kw):
        def f(d):
            it = self._find(d, iid)
            if it is None:
                return False
            changed = False
            for k, v in kw.items():
                if it.get(k) != v:
                    it[k] = v
                    changed = True
                    if k == "status":
                        it["done_at"] = core.now_iso() if v == "done" else None
            return changed
        self.mutate(f)

    def add(self, cat, title, due=None, memo=""):
        def f(d):
            d["items"].append({"id": uuid.uuid4().hex[:6], "cat": cat, "title": title, "due": due,
                               "status": "todo", "memo": memo, "created": core.now_iso(), "done_at": None})
        self.mutate(f)

    def delete(self, iid):
        def f(d):
            n = len(d["items"])
            d["items"] = [i for i in d["items"] if i.get("id") != iid]
            return len(d["items"]) != n
        self.mutate(f)

    # ---- 보기용
    @property
    def today(self):
        return dt.date.today().isoformat()

    def open_items(self):
        return [i for i in self.data["items"] if not is_done(i)]

    def urgent(self):
        t = self.today
        return sorted([i for i in self.open_items() if i.get("due") and i["due"] <= t],
                      key=lambda i: (i["due"], i.get("title", "")))

    def cats(self):
        cs = list(self.data.get("categories") or [])
        for i in self.data["items"]:
            if i.get("cat") and i["cat"] not in cs:
                cs.append(i["cat"])
        return cs

    def in_cat(self, c):
        return sorted([i for i in self.open_items() if i.get("cat") == c],
                      key=lambda i: (i.get("due") or "9999", i.get("title", "")))

    def recent_done(self):
        cut = (dt.datetime.now().astimezone() - dt.timedelta(days=7)).isoformat()
        xs = [i for i in self.data["items"] if is_done(i) and (i.get("done_at") or "") >= cut]
        return sorted(xs, key=lambda i: i.get("done_at") or "", reverse=True)


class App:
    def __init__(self, selftest=False):
        self.selftest = selftest
        self.store = Store()
        self.ui = {"mode": "full", "scale": 1.0, "geometry": None, "collapsed": [], "done_open": False,
                   "opacity": 1.0}
        if not selftest:
            try:
                with open(UI_FILE, encoding="utf-8") as f:
                    self.ui.update(json.load(f))
            except Exception:
                pass
        self.c = DARK if system_dark() else LIGHT
        self.full_h = 600

        r = self.root = tk.Tk()
        r.title("클투두")
        r.attributes("-topmost", True)          # 다른 창보다 늘 위
        if WIN:
            r.overrideredirect(True)            # 제목 줄 없이(작업 표시줄에도 안 뜸)
        try:
            r.attributes("-alpha", float(self.ui.get("opacity", 1.0)))
        except tk.TclError:
            pass
        r.configure(bg=self.c["line"])
        w, h = int(360 * self.s), 600
        geo = self.ui.get("geometry")
        if geo:
            r.geometry(geo)
        else:
            r.geometry(f"{w}x{h}+{r.winfo_screenwidth() - w - 16}+40")
        r.update_idletasks()
        self.full_h = max(r.winfo_height(), 200)
        if self.mode == "pet":
            side = round(self.PET * self.s)
            px, py = self.ui.get("pet_xy") or [r.winfo_x() + r.winfo_width() - side, r.winfo_y()]
            self.ui["pre_pet_w"] = self.ui.get("pre_pet_w") or r.winfo_width()
            r.geometry(f"{side}x{side}+{px}+{py}")

        self.round_corners()
        self.outer = tk.Frame(r, bg=self.c["bg"])
        self.outer.pack(fill="both", expand=True, padx=1, pady=1)
        self.header = tk.Frame(self.outer, bg=self.c["bg"])
        self.header.pack(fill="x")
        self.body_wrap = tk.Frame(self.outer, bg=self.c["bg"])
        self.canvas = tk.Canvas(self.body_wrap, bg=self.c["bg"], highlightthickness=0)
        self.scroll = ttk.Scrollbar(self.body_wrap, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.scroll.set)
        self.body = tk.Frame(self.canvas, bg=self.c["bg"])
        self.body_id = self.canvas.create_window((0, 0), window=self.body, anchor="nw")
        self.body.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", self._on_canvas)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.scroll.pack(side="right", fill="y")
        r.bind_all("<MouseWheel>", lambda e: self.canvas.yview_scroll(-1 * (e.delta // 120 or (1 if e.delta > 0 else -1)), "units"))
        r.bind("<Control-equal>", lambda e: self.step_scale(+1))
        r.bind("<Control-minus>", lambda e: self.step_scale(-1))
        r.bind("<Control-0>", lambda e: self.set_scale(1.0))

        self.grip = tk.Label(self.outer, text="◢", bg=self.c["bg"], fg=self.c["line"], cursor="size_nw_se" if WIN else "bottom_right_corner",
                             font=(FONT, 8))
        self.grip.bind("<B1-Motion>", self._resize)
        self.grip.bind("<ButtonRelease-1>", lambda e: self._remember())
        self._wrap_width = 300
        self.render()
        r.after(1000, self.tick)
        r.protocol("WM_DELETE_WINDOW", self.quit)

    def round_corners(self, on=True):
        """윈도우 11: 틀 없는 창의 모서리를 둥글게 + 그림자(DWM). 윈도우 10 이하는 그냥 네모로 둔다."""
        if not WIN:
            return
        try:
            import ctypes
            self.root.update_idletasks()
            hwnd = ctypes.windll.user32.GetParent(self.root.winfo_id()) or self.root.winfo_id()
            pref = ctypes.c_int(2 if on else 1)      # DWMWCP_ROUND / DWMWCP_DONOTROUND
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 33, ctypes.byref(pref), ctypes.sizeof(pref))
        except Exception:
            pass

    # ---- 작은 도우미
    @property
    def s(self):
        return float(self.ui.get("scale", 1.0))

    def f(self, size, weight="normal"):
        return (FONT, max(7, round(size * self.s)), weight)

    def px(self, n):
        return round(n * self.s)

    @property
    def mode(self):
        return self.ui.get("mode", "full")

    def save_ui(self):
        if self.selftest:
            return
        try:
            os.makedirs(core.SUPPORT, exist_ok=True)
            with open(UI_FILE, "w", encoding="utf-8") as f:
                json.dump(self.ui, f, ensure_ascii=False)
        except OSError:
            pass

    def _remember(self):
        if self.mode == "pet":   # 캐릭터: 위치만 기억(펼쳤을 때의 크기로 적어 둔다)
            w = int(self.ui.get("pre_pet_w") or 360 * self.s)
            self.ui["geometry"] = f"{w}x{self.full_h}+{self.root.winfo_x()}+{self.root.winfo_y()}"
            self.ui["pet_xy"] = [self.root.winfo_x(), self.root.winfo_y()]
        elif self.mode == "full":
            self.full_h = self.root.winfo_height()
            self.ui["geometry"] = self.root.geometry()
        else:   # 접힘·바에서는 위치·폭만 기억하고 높이는 펼친 높이를 둔다
            self.ui["geometry"] = f"{self.root.winfo_width()}x{self.full_h}+{self.root.winfo_x()}+{self.root.winfo_y()}"
        self.save_ui()

    # ---- 창 옮기기·크기
    def _drag_start(self, e):
        self._dx, self._dy = e.x_root - self.root.winfo_x(), e.y_root - self.root.winfo_y()

    def _drag(self, e):
        self.root.geometry(f"+{e.x_root - self._dx}+{e.y_root - self._dy}")

    def _resize(self, e):
        w = max(self.px(260), e.x_root - self.root.winfo_x())
        h = max(120, e.y_root - self.root.winfo_y())
        self.root.geometry(f"{w}x{h}")

    def _on_canvas(self, e):
        self.canvas.itemconfigure(self.body_id, width=e.width)
        ww = max(120, e.width - self.px(140))
        if abs(ww - self._wrap_width) > 8:
            self._wrap_width = ww
            self.render_body()

    def bind_drag(self, w):
        w.bind("<Button-1>", self._drag_start)
        w.bind("<B1-Motion>", self._drag)
        w.bind("<ButtonRelease-1>", lambda e: self._remember())
        w.bind("<Double-Button-1>", lambda e: self.mode == "mini" and self.set_mode("full"))

    # ---- 모드·배율
    PET = 76          # 캐릭터 모드 창 한 변
    KEY = "#010203"   # 윈도우에서 투명하게 뚫을 색

    def set_mode(self, m):
        r, old = self.root, self.mode
        if m == old:
            return
        x, y, w = r.winfo_x(), r.winfo_y(), r.winfo_width()
        right = x + w / 2 > r.winfo_screenwidth() / 2     # 화면 오른쪽에 있으면 오른쪽 위를 붙잡고 줄이고 편다
        self.ui["mode"] = m
        if m == "pet":
            side = self.px(self.PET)
            self.ui["pre_pet_w"] = w
            r.geometry(f"{side}x{side}+{x + w - side if right else x}+{y}")
        elif old == "pet":
            nw = int(self.ui.get("pre_pet_w") or 360 * self.s)
            nx = x + w - nw if right else x
            nx = max(0, min(nx, r.winfo_screenwidth() - nw))
            r.geometry(f"{nw}x{self.full_h}+{nx}+{y}")
        self.save_ui()
        self.render()

    # ---- 캐릭터 (직접 그린 그림)
    def show_pet(self, on):
        r = self.root
        if on:
            self.outer.pack_forget()
            bg = self.KEY if WIN else self.c["bg"]
            if not getattr(self, "pet", None):
                self.pet = tk.Canvas(r, highlightthickness=0, bd=0, cursor="hand2")
                self.pet.bind("<Button-1>", self._pet_down)
                self.pet.bind("<B1-Motion>", self._pet_move)
                self.pet.bind("<ButtonRelease-1>", self._pet_up)
            self.pet.configure(bg=bg)
            r.configure(bg=bg)
            self.round_corners(False)
            if WIN:
                try:
                    r.attributes("-transparentcolor", self.KEY)
                except tk.TclError:
                    pass
            self.pet.pack(fill="both", expand=True)
            if not getattr(self, "_pet_job", None):
                self.draw_pet()
        else:
            if getattr(self, "_pet_job", None):
                r.after_cancel(self._pet_job)
                self._pet_job = None
            if getattr(self, "pet", None):
                self.pet.pack_forget()
            if WIN:
                try:
                    r.attributes("-transparentcolor", "")
                except tk.TclError:
                    pass
            r.configure(bg=self.c["line"])
            self.round_corners(True)
            if not self.outer.winfo_ismapped():
                self.outer.pack(fill="both", expand=True, padx=1, pady=1)

    def _pet_down(self, e):
        self._pet_moved = False
        self._px, self._py = e.x_root, e.y_root
        self._drag_start(e)

    def _pet_move(self, e):
        if abs(e.x_root - self._px) + abs(e.y_root - self._py) > 4:
            self._pet_moved = True
            self._drag(e)

    def _pet_up(self, e):
        if self._pet_moved:
            self._remember()
        else:
            self.set_mode("full")      # 누르면 쫙 펼친다

    def draw_pet(self, t=None):
        """숨 쉬듯 통통 뛰고, 눈을 깜빡이고, 두리번거린다. 급한 일이 있으면 빨간 숫자를 단다."""
        cv = self.pet
        once = t is not None
        t = time.time() if t is None else t
        cv.delete("all")
        side = max(cv.winfo_width(), 40)
        u = side / 76
        n = len(self.store.urgent())
        speed = 3.4 if n else 2.2
        hop = math.sin(t * speed)
        lift = max(0, hop) * 4.5 * u
        sq = 1 - max(0, -hop) * 0.07
        cx, ground = side / 2, side - 9 * u
        bw, bh = 46 * u / sq, 40 * u * sq
        top = ground - 7 * u - bh - lift
        skin, dark = "#d97757", "#291f1c"

        def rr(x0, y0, x1, y1, rad, fill):   # 둥근 네모
            pts = [x0 + rad, y0, x1 - rad, y0, x1, y0, x1, y0 + rad, x1, y1 - rad, x1, y1,
                   x1 - rad, y1, x0 + rad, y1, x0, y1, x0, y1 - rad, x0, y0 + rad, x0, y0]
            cv.create_polygon(pts, smooth=True, fill=fill, outline="")
        sw = (34 - lift / u * 1.6) * u
        cv.create_oval(cx - sw / 2, ground - 2 * u, cx + sw / 2, ground + 3 * u, fill="#8a8f98", outline="")
        for i, dx in enumerate((-10, 10)):
            k = math.sin(t * speed + (math.pi if i else 0)) * 1.6 * u
            fy = ground - 8 * u - lift * 0.5 + k
            rr(cx + dx * u - 5 * u, fy, cx + dx * u + 5 * u, fy + 8 * u, 3.5 * u, skin)
        for dx in (-1, 1):
            wave = math.sin(t * speed + (0.8 if dx > 0 else 0)) * 3 * u
            ax = cx + dx * (bw / 2 + 1 * u)
            rr(ax - 4 * u, top + bh * 0.48 + wave, ax + 4 * u, top + bh * 0.48 + wave + 12 * u, 4 * u, skin)
        rr(cx - bw / 2, top, cx + bw / 2, top + bh, 15 * u, skin)
        blink = (t % 3.7) < 0.14
        look = math.sin(t * 0.6) * 2.4 * u
        ey = top + bh * 0.42
        for dx in (-9, 9):
            ex = cx + dx * u + look
            if n or blink:
                h = 1.6 * u if blink else 9 * u
                cv.create_oval(ex - 3 * u, ey - h / 2, ex + 3 * u, ey + h / 2, fill=dark, outline="")
            else:      # 급한 일 없음 → 눈웃음
                cv.create_arc(ex - 4 * u, ey - 2 * u, ex + 4 * u, ey + 6 * u, start=20, extent=140,
                              style="arc", outline=dark, width=max(2, round(2.6 * u)))
            cv.create_oval(cx + dx * 1.8 * u - 3.5 * u + look * 0.5, ey + 6 * u,
                           cx + dx * 1.8 * u + 3.5 * u + look * 0.5, ey + 10 * u, fill="#f29a8c", outline="")
        if n:
            r0 = 9 * u
            bx, by = side - r0 - 3 * u, r0 + 3 * u
            cv.create_oval(bx - r0, by - r0, bx + r0, by + r0, fill="#db2929", outline="white", width=max(1, round(1.5 * u)))
            cv.create_text(bx, by, text=str(n), fill="white", font=(FONT, max(7, round(8 * u)), "bold"))
        if not once:
            self._pet_job = self.root.after(50, self.draw_pet)

    def step_scale(self, d):
        steps = [0.9, 1.0, 1.15, 1.3, 1.5]
        i = min(range(len(steps)), key=lambda k: abs(steps[k] - self.s))
        self.set_scale(steps[max(0, min(len(steps) - 1, i + d))])

    def set_scale(self, v):
        old = self.s
        if abs(old - v) < 0.001:
            return
        self.ui["scale"] = v
        w = round(self.root.winfo_width() * v / old)
        self.full_h = round(self.full_h * v / old)
        self.root.geometry(f"{w}x{self.root.winfo_height()}")
        self.save_ui()
        self.render()

    # ---- 그리기
    def render(self):
        if self.mode == "pet":
            self.show_pet(True)
            return
        self.show_pet(False)
        self.render_header()
        self.render_body()
        self.fit()

    def icon(self, parent, text, cmd, tip=None):
        b = tk.Label(parent, text=text, bg=self.c["bg"], fg=self.c["memo"], font=self.f(12, "bold"),
                     cursor="hand2", padx=self.px(4))
        b.bind("<Button-1>", lambda e: cmd())
        return b

    def render_header(self):
        c, h = self.c, self.header
        for w in h.winfo_children():
            w.destroy()
        mini = self.mode == "mini"
        urgent = self.store.urgent()
        pad = self.px(8 if mini else 10)
        title = tk.Label(h, text="할일", bg=c["bg"], fg=c["fg"], font=self.f(13, "bold"))
        title.pack(side="left", padx=(self.px(12), self.px(6)), pady=pad)
        date = tk.Label(h, text=core.pretty(dt.date.today()), bg=c["bg"], fg=c["memo"], font=self.f(11))
        date.pack(side="left")
        # 오른쪽부터 채운다
        if mini:
            self.icon(h, "—", lambda: self.set_mode("pet")).pack(side="right", padx=(0, self.px(8)))
            self.icon(h, "▢", lambda: self.set_mode("full")).pack(side="right")
        else:
            self.icon(h, "⋯", self.menu).pack(side="right", padx=(0, self.px(8)))
            self.icon(h, "—", lambda: self.set_mode("mini")).pack(side="right")
            self.icon(h, "▾" if self.mode == "compact" else "▴",
                      lambda: self.set_mode("full" if self.mode == "compact" else "compact")).pack(side="right")
            tk.Label(h, text=f"전체 {len(self.store.open_items())}", bg=c["bg"], fg=c["memo"],
                     font=self.f(9)).pack(side="right", padx=self.px(4))
        if urgent:
            tk.Label(h, text=str(len(urgent)) if mini else f"오늘·밀림 {len(urgent)}", bg=c["redbg"], fg=c["red"],
                     font=self.f(9, "bold"), padx=self.px(6)).pack(side="right", padx=self.px(4))
        top = None
        if mini and urgent:   # 바 모드: 가장 급한 일 하나
            top = tk.Label(h, text=urgent[0].get("title", ""), bg=c["bg"], fg=c["red"], font=self.f(10, "bold"),
                           anchor="w")
            top.pack(side="left", fill="x", expand=True, padx=self.px(8))
        for w in (h, title, date) + ((top,) if top else ()):
            self.bind_drag(w)
        if self.store.problem:
            tk.Label(self.outer, text=self.store.problem, bg=c["bg"], fg=c["red"], font=self.f(9, "bold"))

    def render_body(self):
        c, b = self.c, self.body
        for w in b.winfo_children():
            w.destroy()
        if self.mode == "mini":
            self.body_wrap.pack_forget()
            self.grip.place_forget()
            return
        self.body_wrap.pack(fill="both", expand=True)
        self.grip.place(relx=1.0, rely=1.0, anchor="se")
        tk.Frame(b, bg=c["line"], height=1).pack(fill="x")
        urgent = self.store.urgent()
        # 오늘·밀린 것
        box = tk.Frame(b, bg=c["redbg"])
        box.pack(fill="x", padx=self.px(8), pady=self.px(8))
        if self.mode == "full":
            tk.Label(box, text=f"● 오늘·밀린 것 {len(urgent)}", bg=c["redbg"], fg=c["red"],
                     font=self.f(11, "bold"), anchor="w").pack(fill="x", padx=self.px(8), pady=(self.px(5), 0))
        if not urgent:
            tk.Label(box, text="오늘·밀린 일 없음", bg=c["redbg"], fg=c["memo"], font=self.f(10),
                     anchor="w").pack(fill="x", padx=self.px(10), pady=self.px(6))
        for it in urgent[:8] if self.mode == "compact" else urgent:
            self.row(box, it, c["redbg"], show_cat=True)
        if self.mode == "compact":
            if len(urgent) > 8:
                more = tk.Label(box, text=f"외 {len(urgent) - 8}개 — 펴서 보기", bg=c["redbg"], fg=c["blue"],
                                font=self.f(9), cursor="hand2", anchor="w")
                more.pack(fill="x", padx=self.px(10), pady=self.px(4))
                more.bind("<Button-1>", lambda e: self.set_mode("full"))
            return
        # 분류별
        for cat in self.store.cats():
            items = self.store.in_cat(cat)
            folded = cat in self.ui.get("collapsed", [])
            head = tk.Frame(b, bg=c["sec"])
            head.pack(fill="x", padx=self.px(8), pady=(self.px(6), 0))
            name = tk.Label(head, text=f"{'▸' if folded else '▾'} {cat}  {len(items)}", bg=c["sec"], fg=c["fg"],
                            font=self.f(11, "bold"), anchor="w", cursor="hand2")
            name.pack(side="left", fill="x", expand=True, padx=self.px(8), pady=self.px(4))
            name.bind("<Button-1>", lambda e, k=cat: self.toggle_cat(k))
            plus = tk.Label(head, text="＋", bg=c["sec"], fg=c["memo"], font=self.f(11, "bold"), cursor="hand2")
            plus.pack(side="right", padx=self.px(8))
            plus.bind("<Button-1>", lambda e, k=cat: self.edit(None, k))
            if not folded:
                for it in items:
                    self.row(b, it, c["bg"])
        # 끝낸 것
        done = self.store.recent_done()
        op = self.ui.get("done_open")
        dh = tk.Label(b, text=f"{'▾' if op else '▸'} 끝낸 것 (최근 7일)  {len(done)}", bg=c["sec"], fg=c["memo"],
                      font=self.f(10, "bold"), anchor="w", cursor="hand2")
        dh.pack(fill="x", padx=self.px(8), pady=(self.px(8), self.px(2)), ipady=self.px(3), ipadx=self.px(8))
        dh.bind("<Button-1>", lambda e: self.toggle_done_open())
        if op:
            for it in done:
                self.row(b, it, c["bg"], show_cat=True)
        tk.Frame(b, bg=c["bg"], height=self.px(14)).pack(fill="x")

    def row(self, parent, it, bg, show_cat=False):
        c = self.c
        done = is_done(it)
        fr = tk.Frame(parent, bg=bg)
        fr.pack(fill="x", padx=self.px(8), pady=self.px(2))
        chk = tk.Label(fr, text="✔" if done else "○", bg=bg, fg=c["green"] if done else c["memo"],
                       font=self.f(13), cursor="hand2")
        chk.pack(side="left", anchor="n", padx=(self.px(2), self.px(6)))
        chk.bind("<Button-1>", lambda e, i=it: self.store.set_fields(i["id"], status="todo" if is_done(i) else "done") or self.render())
        right = tk.Frame(fr, bg=bg)
        right.pack(side="right", anchor="n")
        txt, col = due_badge(it.get("due"), self.store.today)
        if txt and not done:
            tk.Label(right, text=txt, bg=bg, fg=c[col], font=self.f(9, "bold")).pack(anchor="e")
        st = it.get("status")
        if st in ("doing", "waiting"):
            tk.Label(right, text=STATUS_LABEL[st], bg=c["chip"], fg=c["blue" if st == "doing" else "orange"],
                     font=self.f(8, "bold"), padx=self.px(4)).pack(anchor="e", pady=(self.px(1), 0))
        mid = tk.Frame(fr, bg=bg)
        mid.pack(side="left", fill="x", expand=True)
        widgets = [fr, mid]
        t = tk.Label(mid, text=it.get("title", ""), bg=bg, fg=c["memo"] if done else c["fg"],
                     font=self.f(11, "bold"), anchor="w", justify="left", wraplength=self._wrap_width)
        t.pack(fill="x")
        widgets.append(t)
        sub = " ".join(x for x in ((f"[{it.get('cat')}]" if show_cat and it.get("cat") else ""),
                                   (it.get("memo") or "").replace("\n", " ")) if x)
        if sub:
            if len(sub) > 90:
                sub = sub[:90] + "…"
            m = tk.Label(mid, text=sub, bg=bg, fg=c["memo"], font=self.f(9), anchor="w", justify="left",
                         wraplength=self._wrap_width)
            m.pack(fill="x")
            widgets.append(m)
        for w in widgets:
            w.bind("<Button-1>", lambda e, i=it: self.edit(i))
            w.bind("<Button-3>", lambda e, i=it: self.item_menu(e, i))

    def fit(self):
        """접힘·바 모드는 창 높이를 내용에 맞춘다"""
        r = self.root
        r.update_idletasks()
        w = r.winfo_width()
        if self.mode == "full":
            h = self.full_h
        elif self.mode == "mini":
            h = self.header.winfo_reqheight() + 2
        else:
            h = min(self.header.winfo_reqheight() + self.body.winfo_reqheight() + 4,
                    int(r.winfo_screenheight() * 0.85))
        r.geometry(f"{w}x{max(h, 24)}")

    # ---- 동작
    def toggle_cat(self, cat):
        col = set(self.ui.get("collapsed", []))
        col.symmetric_difference_update({cat})
        self.ui["collapsed"] = sorted(col)
        self.save_ui()
        self.render_body()

    def toggle_done_open(self):
        self.ui["done_open"] = not self.ui.get("done_open")
        self.save_ui()
        self.render_body()

    def item_menu(self, e, it):
        m = tk.Menu(self.root, tearoff=0)
        for k in ("todo", "doing", "waiting", "done"):
            m.add_command(label=STATUS_LABEL[k], command=lambda k=k: self.act(it, status=k))
        m.add_separator()
        t = dt.date.today()
        m.add_command(label="마감 오늘", command=lambda: self.act(it, due=t.isoformat()))
        m.add_command(label="마감 내일", command=lambda: self.act(it, due=(t + dt.timedelta(days=1)).isoformat()))
        m.add_command(label="마감 없음", command=lambda: self.act(it, due=None))
        m.add_separator()
        m.add_command(label="제목 복사", command=lambda: self.copy(it.get("title", "")))
        if it.get("memo"):
            m.add_command(label="제목·메모 복사", command=lambda: self.copy(it.get("title", "") + "\n" + it["memo"]))
        m.add_command(label="삭제", command=lambda: (self.store.delete(it["id"]), self.render()))
        m.tk_popup(e.x_root, e.y_root)

    def copy(self, text):
        self.root.clipboard_clear()
        self.root.clipboard_append(text)

    def act(self, it, **kw):
        self.store.set_fields(it["id"], **kw)
        self.render()

    def edit(self, it, cat=None):
        """it=None 이면 새 항목(cat 분류에)"""
        c = self.c
        d = tk.Toplevel(self.root)
        d.title("고치기" if it else "새 할일")
        d.attributes("-topmost", True)
        d.configure(bg=c["bg"], padx=self.px(12), pady=self.px(10))
        d.geometry(f"+{max(0, self.root.winfo_x() - self.px(40))}+{self.root.winfo_y() + self.px(60)}")

        def lab(t):
            tk.Label(d, text=t, bg=c["bg"], fg=c["memo"], font=self.f(9), anchor="w").pack(fill="x", pady=(self.px(6), 0))
        lab("제목")
        title = tk.Entry(d, font=self.f(11), width=38)
        title.insert(0, it.get("title", "") if it else "")
        title.pack(fill="x")
        lab("메모")
        memo = tk.Text(d, font=self.f(10), width=38, height=4, wrap="word")
        memo.insert("1.0", (it.get("memo") or "") if it else "")
        memo.pack(fill="x")
        lab("마감 (예: 12/7, 오늘, 내일, 없음)")
        due = tk.Entry(d, font=self.f(10), width=18)
        if it and it.get("due"):
            dd = dt.date.fromisoformat(it["due"])
            due.insert(0, f"{dd.month}/{dd.day}" if dd.year == dt.date.today().year else it["due"])
        due.pack(anchor="w")
        lab("상태 · 분류")
        rowf = tk.Frame(d, bg=c["bg"])
        rowf.pack(fill="x")
        st = ttk.Combobox(rowf, values=[STATUS_LABEL[k] for k in ("todo", "doing", "waiting", "done")],
                          state="readonly", width=10)
        st.set(STATUS_LABEL[(it or {}).get("status", "todo")])
        st.pack(side="left")
        ct = ttk.Combobox(rowf, values=self.store.cats(), state="readonly", width=18)
        ct.set((it or {}).get("cat") or cat or (self.store.cats() or ["기타"])[0])
        ct.pack(side="left", padx=self.px(8))
        err = tk.Label(d, text="", bg=c["bg"], fg=c["red"], font=self.f(9))
        err.pack(fill="x")

        def save(_=None):
            t = title.get().strip()
            if not t:
                err.config(text="제목을 써 주세요")
                return
            try:
                dv = core.parse_due(due.get())
            except SystemExit:
                err.config(text="마감 형식을 모르겠어요 (예: 12/7, 오늘, 없음)")
                return
            sk = next(k for k, v in STATUS_LABEL.items() if v == st.get())
            mv = memo.get("1.0", "end").strip()
            if it:
                self.store.set_fields(it["id"], title=t, memo=mv, due=dv, status=sk, cat=ct.get())
            else:
                self.store.add(ct.get(), t, dv, mv)
                if sk != "todo":
                    new = next((i for i in self.store.data["items"] if i.get("title") == t), None)
                    if new:
                        self.store.set_fields(new["id"], status=sk)
            d.destroy()
            self.render()
        btn = tk.Frame(d, bg=c["bg"])
        btn.pack(fill="x", pady=(self.px(6), 0))
        ttk.Button(btn, text="저장", command=save).pack(side="right")
        ttk.Button(btn, text="취소", command=d.destroy).pack(side="right", padx=self.px(6))
        title.bind("<Return>", save)
        d.bind("<Escape>", lambda e: d.destroy())
        title.focus_set()
        return d

    def menu(self):
        m = tk.Menu(self.root, tearoff=0)
        m.add_command(label="접기 (오늘·밀린 것만)" if self.mode != "compact" else "펴기 (전체 보기)",
                      command=lambda: self.set_mode("full" if self.mode == "compact" else "compact"))
        m.add_command(label="바로 줄이기 (맨 위 한 줄만)", command=lambda: self.set_mode("mini"))
        m.add_command(label="캐릭터로 줄이기 (가장 작게)", command=lambda: self.set_mode("pet"))
        fs = tk.Menu(m, tearoff=0)
        for v in (0.9, 1.0, 1.15, 1.3, 1.5):
            fs.add_command(label=f"{round(v * 100)}%" + ("  ✓" if abs(v - self.s) < 0.01 else ""),
                           command=lambda v=v: self.set_scale(v))
        m.add_cascade(label="글자 크기 (Ctrl+= Ctrl+- Ctrl+0)", menu=fs)
        op = tk.Menu(m, tearoff=0)
        for v in (1.0, 0.85, 0.7):
            op.add_command(label=f"{round(v * 100)}%", command=lambda v=v: self.set_opacity(v))
        m.add_cascade(label="투명도", menu=op)
        m.add_command(label="데이터 폴더 열기", command=self.open_folder)
        m.add_separator()
        m.add_command(label="클투두 종료", command=self.quit)
        m.tk_popup(self.root.winfo_pointerx(), self.root.winfo_pointery())

    def set_opacity(self, v):
        self.ui["opacity"] = v
        try:
            self.root.attributes("-alpha", v)
        except tk.TclError:
            pass
        self.save_ui()

    def open_folder(self):
        folder = os.path.dirname(self.store.path)
        try:
            if WIN:
                os.startfile(folder)   # noqa: S606
            else:
                import subprocess
                subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", folder])
        except Exception:
            pass

    def tick(self):
        try:
            day_changed = getattr(self, "_day", None) != self.store.today
            self._day = self.store.today
            if self.store.reload() or day_changed:
                self.render()
        finally:
            self.root.after(1000, self.tick)

    def quit(self):
        self._remember()
        self.root.destroy()


# ---- 하나만 실행: 잠금 파일을 잡은 채로 둔다(프로세스가 끝나면 저절로 풀림)
_instance_fd = None


def take_instance_lock():
    global _instance_fd
    os.makedirs(core.SUPPORT, exist_ok=True)
    fd = os.open(os.path.join(core.SUPPORT, "widget.lock"), os.O_CREAT | os.O_RDWR, 0o644)
    try:
        if WIN:
            import msvcrt
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        os.close(fd)
        return False
    _instance_fd = fd
    return True


def selftest():
    if not os.environ.get("CLTODO_DATA"):
        print("CLTODO_DATA 로 시험용 파일을 지정해야 해요(진짜 데이터 보호)")
        return 2
    app = App(selftest=True)
    out, ok = [], True

    def check(name, cond):
        nonlocal ok
        ok = ok and bool(cond)
        out.append(f"  {'✓' if cond else '✗'} {name}")
    st = app.store
    n0 = len(st.open_items())
    st.add(st.cats()[0], "시험 항목", dt.date.today().isoformat(), "메모")
    it = next(i for i in st.data["items"] if i["title"] == "시험 항목")
    check("추가", len(st.open_items()) == n0 + 1)
    check("오늘 마감 → 급한 일에 뜸", any(i["id"] == it["id"] for i in st.urgent()))
    # 바깥(todo.py)에서 다른 칸을 고친 뒤 위젯이 제목만 고쳐도 둘 다 남는지
    with core.locked():
        d = core.load()
        next(i for i in d["items"] if i["id"] == it["id"])["memo"] = "바깥에서 고침"
        core.save(d)
    st.set_fields(it["id"], title="시험 항목 2")
    cur = next(i for i in core.load()["items"] if i["id"] == it["id"])
    check("바깥 수정 + 위젯 수정 둘 다 남음", cur["memo"] == "바깥에서 고침" and cur["title"] == "시험 항목 2")
    app.set_mode("pet")
    app.root.update()
    app.draw_pet(0.6)
    check("캐릭터 모드: 창이 정사각형으로 줄어듦", abs(app.root.winfo_width() - app.px(App.PET)) <= 2
          and len(app.pet.find_all()) > 5)
    app._pet_down(type("E", (), {"x_root": 10, "y_root": 10})())
    app._pet_up(None)
    app.root.update()
    check("캐릭터 누르면 전체로 펼쳐짐", app.mode == "full" and app.root.winfo_width() >= app.px(260))
    for mode in ("compact", "mini", "full"):
        app.set_mode(mode)
        app.root.update()
        h = app.root.winfo_height()
        out.append(f"    모드 {mode}: 창 높이 {h}")
        if mode == "mini":
            check("바 모드 높이 60 이하", h <= 60 * app.s + 10)
    dlg = app.edit(it)
    app.root.update()
    check("고치기 창 열림", dlg.winfo_exists())
    dlg.destroy()
    st.set_fields(it["id"], status="done")
    check("끝냄 → done_at 기록", next(i for i in core.load()["items"] if i["id"] == it["id"])["done_at"])
    st.delete(it["id"])
    check("삭제", all(i["id"] != it["id"] for i in core.load()["items"]))
    shot = os.environ.get("CLTODO_SHOT_WAIT")
    if shot:   # 화면 확인용: 잠깐 띄워 둔다
        app.set_mode(os.environ.get("CLTODO_SHOT_MODE", "full"))
        app.root.geometry("+40+60")
        app.root.update()
        print(f"GEOM {app.root.winfo_rootx()},{app.root.winfo_rooty()},{app.root.winfo_width()},{app.root.winfo_height()}", flush=True)
        app.root.after(int(float(shot) * 1000), app.root.destroy)
        app.root.mainloop()
    else:
        app.root.destroy()
    print("selftest:\n" + "\n".join(out))
    return 0 if ok else 1


def main():
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    if not take_instance_lock():
        return   # 이미 떠 있음
    App().root.mainloop()


if __name__ == "__main__":
    main()
