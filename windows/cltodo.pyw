#!/usr/bin/env python3
"""클투두 — 화면 위에 늘 떠 있는 작은 할일 창 (윈도우·리눅스용, Tkinter).

맥용 앱(Sources/main.swift)과 같은 데이터 파일(todos.json)을 쓴다. 파이썬만 있으면 돌고 따로 깔 것이 없다.
데이터는 1초마다 다시 읽고, 고칠 때는 todo.py 와 같은 잠금을 잡고 「다시 읽기 → 그 항목만 고치기 → 한 번에 쓰기」.

  pythonw cltodo.pyw            켜기
  python  cltodo.pyw --selftest 시험(시험용 데이터에서만: CLTODO_DATA 지정 필요)

화면 모양·여백·색·움직임은 docs/DESIGN.md(맥 실측)를 따른다. 고칠 때는 맥·윈도우·그 문서를 같이 고친다.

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
from tkinter import font as tkfont   # noqa: E402

WIN = os.name == "nt"
# 캐릭터를 따로 띄운 창에 그릴지(윈도우: 투명 창). 리눅스 시험에서 같은 흐름을 돌려 보려면 CLTODO_PETWIN=1
PETWIN = WIN or os.environ.get("CLTODO_PETWIN") == "1"
FONT = "Malgun Gothic" if WIN else ("Apple SD Gothic Neo" if sys.platform == "darwin" else "Noto Sans CJK KR")
UI_FILE = os.path.join(core.SUPPORT, "ui.json")
STATUS_LABEL = {"todo": "할 일", "doing": "하는 중", "waiting": "답 기다림", "done": "끝"}

# ---- 화면 명세: docs/DESIGN.md 와 같은 값(맥 실측). 바꾸면 그 문서와 맥 코드도 같이 바꾼다.
SPEC = dict(
    default_w=360, min_w=260, min_h=80, mini_min_h=24, pet=76,
    header_px=14, header_top=11, header_bottom=9, mini_top=8, mini_bottom=8, header_gap=7,
    icon_w=20, icon_h=18, icon_pt=12, urgent_chip_px=7, urgent_chip_py=2,
    body_px=9, body_py=9, compact_py=8, section_gap=10,
    urgent_pad=6, urgent_radius=10, urgent_title_px=6, urgent_title_py=2, urgent_title_gap=5,
    empty_px=8, empty_py=6, more_px=8, more_py=5,
    band_px=7, band_py=5, band_radius=7, chev_w=12, chev_pt=11, band_gap=6, plus_w=22, plus_h=20, plus_pt=13,
    empty_py2=5,
    row_py=7, row_px=6, check=17, check_gap=8, title_gap=4, line2_gap=4, tag_gap=5, chip_px=6, chip_py=1.5,
    line_inset=31, title_lines=3, memo_lines=2, line_extra=1.5,
    edit_pad=9, edit_radius=9, edit_py=3, edit_gap=7,
    anim_ms=200, wheel_step=60, sb_w=5,
)
# (크기 pt, 굵기). 맥 semibold·heavy → bold, medium → normal
FONTS = dict(
    headerTitle=(16, "bold"), headerDate=(13.5, "normal"), section=(14, "bold"),
    count=(12, "normal"), countBold=(12, "bold"), title=(14, "bold"), titleRegular=(14, "normal"),
    memo=(12.5, "normal"), memoBold=(12.5, "bold"), small=(11.5, "normal"), smallBold=(11.5, "bold"),
)
COLORS = {
    "light": dict(bg="#ffffff", fg="#242424", memo="#616161", line="#e5e5e5", section="#f2f2f2", icon="#6b6b6b",
                  check="#8c8c8c", faint="#9c9c9c", tag="#e8e8e8", tagfg="#404040", red="#c72121", orange="#b35c00",
                  blue="#005cd1", green="#1f8033", gray="#666666", due="#4d4d4d", urgentbg="#fbefef",
                  urgentline="#f2cdcd", urgentrow="#e4d9d9", urgentcount="#d04747", urgentchip="#f8e2e2", doingbg="#d9e7f8",
                  waitbg="#f4e7d9", editbg="#e9f5ff", editbg_u="#e5e5f0", editline="#99caff", accent="#0088ff",
                  sb="#c4c4c4"),
    "dark": dict(bg="#1e1e1e", fg="#dfdfdf", memo="#a9a9a9", line="#343434", section="#292929", icon="#9a9a9a",
                 check="#7f7f7f", faint="#757575", tag="#333333", tagfg="#c0c0c0", red="#ff736e", orange="#ffb84d",
                 blue="#73b8ff", green="#66d173", gray="#b8b8b8", due="#a5a5a5", urgentbg="#2e2424",
                 urgentline="#513130", urgentrow="#413838", urgentcount="#d86460", urgentchip="#3b2929", doingbg="#2b3540",
                 waitbg="#403525", editbg="#1c2830", editbg_u="#2a2d36", editline="#124e78", accent="#0091ff",
                 sb="#5a5a5a"),
}
# SF Symbols 대신 윈도우 아이콘 글꼴(Segoe Fluent Icons·MDL2 Assets, 같은 번호). 글자처럼 매끄럽게 그려진다.
ICON_GLYPHS = dict(chevron_up="\ue70e", chevron_down="\ue70d", chevron_open="\ue70d", chevron_right="\ue76c",
                   minus="\ue738", plus="\ue710", ellipsis="\ue712",
                   expand="\uece7",        # 세로선 + 위아래 꺾쇠(맥 rectangle.expand.vertical 에 가장 가까움, 12/8 윈도우 글리프 확인표)
                   circle="\uea3a",        # CircleRing. E739 는 「체크 상자(네모)」라 둥글게에서도 체크가 네모로 나왔다(12/8 윈도우 실기)
                   check_fill="\uec61")    # CompletedSolid(초록 원 + 체크)


def icon_font_family(root):
    try:
        fams = set(tkfont.families(root))
    except tk.TclError:
        return None
    for f in ("Segoe Fluent Icons", "Segoe MDL2 Assets"):
        if f in fams:
            return f
    return None


def enable_dpi_awareness():
    """윈도우 화면 배율(125·150%)에서 글씨가 뿌옇게 늘어나지 않게 실제 픽셀로 그린다"""
    if not WIN:
        return
    try:
        import ctypes
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)      # 시스템 DPI
        except Exception:
            ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


def scale_geometry(geo, k):
    """예전에 저장한 "WxH+X+Y"(흐린 모드 좌표)를 실제 픽셀로"""
    try:
        import re
        m = re.match(r"(\d+)x(\d+)([+-]-?\d+)([+-]-?\d+)", geo)
        w, h, x, y = (int(v) for v in m.groups())
        return f"{round(w * k)}x{round(h * k)}+{round(x * k)}+{round(y * k)}"
    except Exception:
        return geo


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
    """(글자, 색 이름, 굵게?) — 맥 DueBadge 와 같게: 밀림 red·오늘 orange(둘 다 굵게), 내일 blue, 그 밖 due"""
    if not due:
        return "", "memo", False
    try:
        d = dt.date.fromisoformat(due)
    except ValueError:
        return due, "memo", False
    t = dt.date.fromisoformat(today)
    if d < t:
        return f"{core.pretty(d)} 밀림", "red", True
    if d == t:
        return "오늘", "orange", True
    if d == t + dt.timedelta(days=1):
        return "내일", "blue", False
    return core.pretty(d), "due", False


DEBUG_LOG = os.path.join(core.SUPPORT, "debug.log")
SHOW_FILE = os.path.join(core.SUPPORT, "show.signal")   # 두 번째로 켜진 것이 남기는 「보여 줘」 신호


def startup_link():
    return os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Windows\Start Menu\Programs\Startup", "클투두.lnk")


def startup_on():
    return WIN and os.path.exists(startup_link())


def set_startup(on):
    """시작프로그램 바로 가기를 만들거나 지운다(install.ps1 이 만드는 것과 같은 것)"""
    if not WIN:
        return False
    lnk = startup_link()
    try:
        if not on:
            if os.path.exists(lnk):
                os.remove(lnk)
            return True
        import subprocess
        exe = sys.executable
        pyw = os.path.join(os.path.dirname(exe), "pythonw.exe")
        target = pyw if os.path.exists(pyw) else exe
        me = os.path.abspath(__file__)
        ps = ("$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:CL_LNK);"
              "$s.TargetPath=$env:CL_EXE;$s.Arguments='\"'+$env:CL_PYW+'\" --keepalive';"
              "$s.WorkingDirectory=$env:CL_DIR;$s.Description='클투두 — 떠 있는 할일 창';$s.Save()")
        env = dict(os.environ, CL_LNK=lnk, CL_EXE=target, CL_PYW=me, CL_DIR=os.path.dirname(me))
        subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps], env=env,
                       creationflags=0x08000000, timeout=20, check=True)   # CREATE_NO_WINDOW
        return os.path.exists(lnk)
    except Exception:
        return False
_log_on = True


def dlog(msg):
    """창 크기·모드 기록(맥 debug.log 와 같은 자리·같은 형식). 1MB 넘으면 지우고 새로. 시험 때는 안 씀."""
    if not _log_on:
        return
    try:
        if os.path.exists(DEBUG_LOG) and os.path.getsize(DEBUG_LOG) > 1_000_000:
            os.remove(DEBUG_LOG)
        with open(DEBUG_LOG, "a", encoding="utf-8") as f:
            f.write(dt.datetime.now().strftime("%m-%d %H:%M:%S.%f")[:-3] + " " + msg + "\n")
    except OSError:
        pass


def dlog_exc(where, etype, value, tb):
    """잡히지 않은 오류를 debug.log 에 남긴다. pythonw 는 stderr 가 없어 그냥 두면 흔적 없이 사라진다(12/8 실제로 그랬음)."""
    import traceback
    dlog(f"오류({where}): " + "".join(traceback.format_exception(etype, value, tb)).rstrip())


def keepalive():
    """윈도우 자동 실행용 지킴이. 위젯을 자식으로 띄우고, 비정상으로 끝나면 다시 띄운다.
    맥 LaunchAgent 의 KeepAlive(SuccessfulExit=false)와 같은 규칙: 메뉴로 끄거나 이미 떠 있어서 끝나면(코드 0) 그대로 둔다.
    계속 죽는 경우를 막으려고 5분 안에 5번 죽으면 그만 띄운다."""
    import subprocess
    me = os.path.abspath(__file__)
    deaths = []
    while True:
        started = time.time()
        try:
            code = subprocess.Popen([sys.executable, me], cwd=HERE).wait()
        except OSError as e:
            dlog(f"지킴이: 위젯을 못 띄움 ({e})")
            return 1
        if code == 0:
            dlog("지킴이: 위젯이 스스로 끝남(종료 메뉴·이미 떠 있음) → 다시 안 켬")
            return 0
        now = time.time()
        deaths = [t for t in deaths if now - t < 300] + [now]
        dlog(f"지킴이: 위젯이 비정상 종료(코드 {code}, {int(now - started)}초 돌았음) → 3초 뒤 다시 켬 "
             f"(5분 안에 {len(deaths)}번째)")
        if len(deaths) >= 5:
            dlog("지킴이: 5분 안에 5번 죽어서 그만 켬")
            return 1
        time.sleep(3)


def on_some_screen(x, y, w, h):
    """창이 어느 모니터에든 걸쳐 있으면 True(맥: 바깥 모니터에 둔 위치를 그대로 둔다). 윈도우가 아니면 늘 True."""
    if not WIN:
        return True
    try:
        import ctypes
        from ctypes import wintypes
        rect = wintypes.RECT(x, y, x + max(w, 1), y + max(h, 1))
        return bool(ctypes.windll.user32.MonitorFromRect(ctypes.byref(rect), 0))   # MONITOR_DEFAULTTONULL
    except Exception:
        return True


# ---- 작업 표시줄·알림 영역 (윈도우만) — 맥은 독에 안 뜨고 메뉴 막대에 할일 아이콘(+급한 일 수)만 있다.
#      윈도우도 같게: 작업 표시줄엔 안 뜨고(이름표도 「클투두」), 알림 영역에 아이콘 + 빨간 숫자, 누르면 숨기기·보이기, 오른쪽 클릭 메뉴.
APP_ID = "io.github.lie-0022.cltodo"
DIGITS = {   # 3×5 픽셀 숫자(알림 영역 아이콘의 빨간 배지용)
    "0": ["111", "101", "101", "101", "111"], "1": ["010", "110", "010", "010", "111"],
    "2": ["111", "001", "111", "100", "111"], "3": ["111", "001", "111", "001", "111"],
    "4": ["101", "101", "111", "001", "001"], "5": ["111", "100", "111", "001", "111"],
    "6": ["111", "100", "111", "101", "111"], "7": ["111", "001", "010", "010", "010"],
    "8": ["111", "101", "111", "101", "111"], "9": ["111", "101", "111", "001", "111"],
    "+": ["000", "010", "111", "010", "000"],
}


def _seg_dist(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    t = 0 if dx == dy == 0 else max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def tray_icon_pixels(size, count, fg):
    """맥 메뉴 막대 「checklist」 아이콘을 닮은 그림(체크 + 줄 세 개) + 급한 일이 있으면 빨간 배지 숫자.
    size×size RGBA 목록. 모서리는 4×4 표본으로 부드럽게(외부 라이브러리 없이)."""
    u = size / 32.0
    fr, fg_, fb = (int(fg[i:i + 2], 16) for i in (1, 3, 5))
    strokes = []
    for cy in (8, 16, 24):
        strokes += [((4, cy, 6.6, cy + 2.6), 1.25), ((6.6, cy + 2.6, 11, cy - 2.4), 1.25), ((15, cy, 28, cy), 1.4)]
    badge = None
    if count > 0:
        badge = (23.5, 8.5, 8.5)          # 가운데 x, y, 반지름
    px = []
    for y in range(size):
        for x in range(size):
            cov_fg = cov_badge = 0
            for sy in range(4):
                for sx in range(4):
                    X, Y = (x + (sx + 0.5) / 4) / u, (y + (sy + 0.5) / 4) / u
                    if badge and math.hypot(X - badge[0], Y - badge[1]) <= badge[2]:
                        cov_badge += 1
                    elif any(_seg_dist(X, Y, *s) <= w for s, w in strokes):
                        cov_fg += 1
            a_fg, a_b = cov_fg / 16, cov_badge / 16
            if a_b:
                px.append((219, 41, 41, int(255 * min(1, a_b + a_fg))))
            else:
                px.append((fr, fg_, fb, int(255 * a_fg)))
    if badge:   # 배지 안 흰 숫자(3×5 픽셀 글꼴, 크기에 맞춰 키움)
        text = str(count) if count < 10 else "9+"
        diam = 2 * badge[2] * u                                   # 원 지름(px)에 맞춰 글자 배수를 고른다
        k = max(1, min(int(diam / (len(text) * 4 + 1)), int(diam / 7)))
        tw, th = (len(text) * 4 - 1) * k, 5 * k
        ox, oy = int(round(badge[0] * u - tw / 2)), int(round(badge[1] * u - th / 2))
        for ci, ch in enumerate(text):
            for ry, row in enumerate(DIGITS[ch]):
                for rx, bit in enumerate(row):
                    if bit == "1":
                        for dy in range(k):
                            for dx in range(k):
                                X, Y = ox + (ci * 4 + rx) * k + dx, oy + ry * k + dy
                                if 0 <= X < size and 0 <= Y < size:
                                    px[Y * size + X] = (255, 255, 255, 255)
    return px


def write_ico(path, count, fg, sizes=(16, 20, 24, 32, 48)):
    """여러 크기를 담은 .ico(32비트 BMP 방식)를 쓴다 — 윈도우가 화면 배율에 맞는 크기를 고른다"""
    import struct
    images = []
    for s in sizes:
        px = tray_icon_pixels(s, count, fg)
        rows = []
        for y in range(s - 1, -1, -1):       # BMP 는 아래 줄부터
            rows.append(b"".join(struct.pack("BBBB", b, g, r, a) for r, g, b, a in px[y * s:(y + 1) * s]))
        xor = b"".join(rows)
        and_mask = b"\x00" * (((s + 31) // 32) * 4 * s)
        header = struct.pack("<IiiHHIIiiII", 40, s, s * 2, 1, 32, 0, len(xor) + len(and_mask), 0, 0, 0, 0)
        images.append(header + xor + and_mask)
    out = struct.pack("<HHH", 0, 1, len(images))
    offset = 6 + 16 * len(images)
    for s, data in zip(sizes, images):
        out += struct.pack("<BBBBHHII", s % 256, s % 256, 0, 0, 1, 32, len(data), offset)
        offset += len(data)
    with open(path, "wb") as f:
        f.write(out + b"".join(images))


def taskbar_light():
    """작업 표시줄이 밝은 색인지(아이콘 색을 맞추려고). 윈도우 11 기본은 어두움"""
    try:
        import winreg
        k = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize")
        return winreg.QueryValueEx(k, "SystemUsesLightTheme")[0] == 1
    except Exception:
        return False


def win_setup_process():
    """켜자마자: 작업 표시줄 이름표를 파이썬이 아닌 클투두로, 위젯 전용으로 딸려 뜬 콘솔 창은 숨김(직접 연 터미널은 그대로)"""
    if not WIN:
        return
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
        k32 = ctypes.windll.kernel32
        hwnd = k32.GetConsoleWindow()
        if hwnd:
            buf = (ctypes.c_uint * 4)()
            if k32.GetConsoleProcessList(buf, 4) == 1:     # 이 콘솔을 쓰는 건 위젯 하나뿐 → 위젯이 띄운 콘솔
                ctypes.windll.user32.ShowWindow(hwnd, 0)
    except Exception:
        pass


def win_tool_window(root):
    """창이 작업 표시줄·Alt+Tab 에 안 잡히게(도구 창). Tk 도 제목 줄 없는 창을 도구 창으로 만들지만 한 번 더 못 박는다"""
    if not WIN:
        return
    try:
        import ctypes
        u = ctypes.windll.user32
        hwnd = u.GetParent(root.winfo_id()) or root.winfo_id()
        GWL_EXSTYLE, WS_EX_TOOLWINDOW, WS_EX_APPWINDOW = -20, 0x80, 0x40000
        ex = u.GetWindowLongW(hwnd, GWL_EXSTYLE)
        u.SetWindowLongW(hwnd, GWL_EXSTYLE, (ex | WS_EX_TOOLWINDOW) & ~WS_EX_APPWINDOW)
    except Exception:
        pass


def _win_api():
    import ctypes
    from ctypes import wintypes as W
    u = ctypes.windll.user32
    u.GetParent.argtypes = [W.HWND]
    u.GetParent.restype = W.HWND
    u.GetWindowLongW.argtypes = [W.HWND, ctypes.c_int]
    u.GetWindowLongW.restype = ctypes.c_long
    u.SetWindowLongW.argtypes = [W.HWND, ctypes.c_int, ctypes.c_long]
    u.SetWindowLongW.restype = ctypes.c_long
    u.SetLayeredWindowAttributes.argtypes = [W.HWND, W.DWORD, ctypes.c_ubyte, W.DWORD]
    return u


def win_color_key(w, key, alpha=1.0):
    """창을 겹침 창(WS_EX_LAYERED)으로 만들고 key 색을 투명하게 — Tk 의 -transparentcolor 와 같은 일을 한 번 더 확실히"""
    if not WIN:
        return
    try:
        u = _win_api()
        hwnd = u.GetParent(w.winfo_id()) or w.winfo_id()
        u.SetWindowLongW(hwnd, -20, u.GetWindowLongW(hwnd, -20) | 0x80000)          # GWL_EXSTYLE, WS_EX_LAYERED
        r_, g_, b_ = (int(key[i:i + 2], 16) for i in (1, 3, 5))
        u.SetLayeredWindowAttributes(hwnd, r_ | (g_ << 8) | (b_ << 16), int(alpha * 255 + 0.5), 0x1 | 0x2)  # COLORKEY|ALPHA
    except Exception as ex:
        dlog(f"투명색 직접 지정 실패: {ex!r}")


def win_exstyle(w):
    """기록용: 창의 확장 스타일(겹침 0x80000 · 도구 창 0x80 들어 있는지)"""
    if not WIN:
        return ""
    try:
        u = _win_api()
        hwnd = u.GetParent(w.winfo_id()) or w.winfo_id()
        return f"exstyle=0x{u.GetWindowLongW(hwnd, -20) & 0xFFFFFFFF:x}"
    except Exception:
        return ""


class Tray:
    """알림 영역 아이콘(맥 메뉴 막대 아이콘과 같은 구실). 왼쪽 클릭 = 위젯 숨기기·보이기, 오른쪽 클릭 = 맥 메뉴 막대와 같은 메뉴.
    윈도우 API(Shell_NotifyIcon)를 ctypes 로 직접 부른다 — 따로 깔 것 없음. 실패하면 조용히 빠진다(위젯은 그대로)."""
    WM_TRAY = 0x8000 + 1

    def __init__(self, app):
        import ctypes
        from ctypes import wintypes as W
        self.app, self.ct, self.W = app, ctypes, W
        self.count, self.light, self.icon = None, None, None
        u, k32, sh = ctypes.windll.user32, ctypes.windll.kernel32, ctypes.windll.shell32
        self.u, self.sh = u, sh
        LRESULT = ctypes.c_ssize_t
        self.WNDPROC = ctypes.WINFUNCTYPE(LRESULT, W.HWND, W.UINT, W.WPARAM, W.LPARAM)

        class WNDCLASSW(ctypes.Structure):
            _fields_ = [("style", W.UINT), ("lpfnWndProc", self.WNDPROC), ("cbClsExtra", ctypes.c_int),
                        ("cbWndExtra", ctypes.c_int), ("hInstance", W.HINSTANCE), ("hIcon", W.HICON),
                        ("hCursor", W.HANDLE), ("hbrBackground", W.HANDLE), ("lpszMenuName", W.LPCWSTR),
                        ("lpszClassName", W.LPCWSTR)]

        class NOTIFYICONDATAW(ctypes.Structure):
            _fields_ = [("cbSize", W.DWORD), ("hWnd", W.HWND), ("uID", W.UINT), ("uFlags", W.UINT),
                        ("uCallbackMessage", W.UINT), ("hIcon", W.HICON), ("szTip", W.WCHAR * 128),
                        ("dwState", W.DWORD), ("dwStateMask", W.DWORD), ("szInfo", W.WCHAR * 256),
                        ("uVersion", W.UINT), ("szInfoTitle", W.WCHAR * 64), ("dwInfoFlags", W.DWORD),
                        ("guidItem", ctypes.c_ubyte * 16), ("hBalloonIcon", W.HICON)]
        self.NID = NOTIFYICONDATAW
        u.DefWindowProcW.argtypes = [W.HWND, W.UINT, W.WPARAM, W.LPARAM]
        u.DefWindowProcW.restype = LRESULT
        u.CreateWindowExW.argtypes = [W.DWORD, W.LPCWSTR, W.LPCWSTR, W.DWORD, ctypes.c_int, ctypes.c_int,
                                      ctypes.c_int, ctypes.c_int, W.HWND, W.HMENU, W.HINSTANCE, W.LPVOID]
        u.CreateWindowExW.restype = W.HWND
        u.LoadImageW.argtypes = [W.HINSTANCE, W.LPCWSTR, W.UINT, ctypes.c_int, ctypes.c_int, W.UINT]
        u.LoadImageW.restype = W.HANDLE
        u.CreatePopupMenu.restype = W.HMENU
        u.AppendMenuW.argtypes = [W.HMENU, W.UINT, ctypes.c_size_t, W.LPCWSTR]
        u.TrackPopupMenu.argtypes = [W.HMENU, W.UINT, ctypes.c_int, ctypes.c_int, ctypes.c_int, W.HWND, W.LPVOID]
        u.DestroyMenu.argtypes = [W.HMENU]
        u.DestroyIcon.argtypes = [W.HICON]
        u.SetForegroundWindow.argtypes = [W.HWND]
        u.PostMessageW.argtypes = [W.HWND, W.UINT, W.WPARAM, W.LPARAM]
        sh.Shell_NotifyIconW.argtypes = [W.DWORD, ctypes.POINTER(NOTIFYICONDATAW)]
        k32.GetModuleHandleW.restype = W.HMODULE
        self.taskbar_created = None                     # 창 만드는 도중에도 메시지가 와서 미리 둔다
        self.proc = self.WNDPROC(self._wndproc)          # 붙잡아 둔다(사라지면 튕김)
        hinst = k32.GetModuleHandleW(None)
        wc = WNDCLASSW()
        wc.lpfnWndProc = self.proc
        wc.hInstance = hinst
        wc.lpszClassName = "ClTodoTray"
        u.RegisterClassW(ctypes.byref(wc))               # 이미 있으면 실패해도 괜찮다
        self.hwnd = u.CreateWindowExW(0, "ClTodoTray", "클투두", 0, 0, 0, 0, 0, None, None, hinst, None)
        if not self.hwnd:
            raise OSError("트레이 창을 못 만듦")
        self.taskbar_created = u.RegisterWindowMessageW("TaskbarCreated")   # 탐색기가 다시 켜지면 아이콘을 다시 단다
        self.added = False
        self.update(len(app.store.urgent()))

    def _nid(self):
        n = self.NID()
        n.cbSize = self.ct.sizeof(self.NID)
        n.hWnd = self.hwnd
        n.uID = 1
        n.uFlags = 0x1 | 0x2 | 0x4                          # NIF_MESSAGE | NIF_ICON | NIF_TIP
        n.uCallbackMessage = self.WM_TRAY
        n.hIcon = self.icon
        n.szTip = self.tip
        return n

    def update(self, count, force=False):
        """급한 일 수가 바뀌면 아이콘(빨간 숫자)·설명을 바꾼다(맥 메뉴 막대 숫자)"""
        light = taskbar_light()
        if not force and count == self.count and light == self.light and self.added:
            return
        self.count, self.light = count, light
        path = os.path.join(core.SUPPORT, f"tray-{min(count, 10)}-{'l' if light else 'd'}.ico")
        if not os.path.exists(path):
            os.makedirs(core.SUPPORT, exist_ok=True)
            write_ico(path, count, "#1f1f1f" if light else "#ffffff")
        sz = self.u.GetSystemMetrics(49)                     # SM_CXSMICON(화면 배율 반영)
        icon = self.u.LoadImageW(None, path, 1, sz, sz, 0x10)   # IMAGE_ICON, LR_LOADFROMFILE
        old, self.icon = self.icon, icon
        self.tip = f"클투두 — 오늘·밀림 {count}" if count else "클투두"
        n = self._nid()
        ok = self.sh.Shell_NotifyIconW(1 if self.added else 0, self.ct.byref(n))   # NIM_MODIFY / NIM_ADD
        if not ok and self.added:                            # 탐색기가 다시 켜져 사라졌으면 다시 단다
            ok = self.sh.Shell_NotifyIconW(0, self.ct.byref(n))
        self.added = bool(ok) or self.added
        if old:
            self.u.DestroyIcon(old)

    def _wndproc(self, hwnd, msg, wparam, lparam):
        """창 메시지. 모르는 건 늘 DefWindowProc 로(창 만들 때 오는 WM_NCCREATE 를 0으로 돌려주면 창이 안 만들어진다)"""
        try:
            if msg == self.WM_TRAY:
                ev = lparam & 0xFFFF
                if ev == 0x0202:                             # WM_LBUTTONUP → 숨기기·보이기
                    self.app.root.after(0, self.app.toggle_visible)
                elif ev in (0x0205, 0x007B):                 # WM_RBUTTONUP · WM_CONTEXTMENU → 메뉴
                    self.app.root.after(0, self.menu)
                return 0
            if self.taskbar_created and msg == self.taskbar_created:
                self.added = False
                self.app.root.after(0, lambda: self.update(self.count or 0, force=True))
                return 0
        except Exception:
            pass
        return self.u.DefWindowProcW(hwnd, msg, wparam, lparam)

    def menu(self):
        """맥 메뉴 막대 메뉴와 같은 항목·같은 순서(AppController.menuNeedsUpdate)"""
        a, u, ct = self.app, self.u, self.ct
        items = {}

        def add(h, label, fn, checked=False):
            i = len(items) + 1
            items[i] = fn
            u.AppendMenuW(h, 0x8 if checked else 0, i, label)     # MF_CHECKED
        m = u.CreatePopupMenu()
        visible = a.win().state() != "withdrawn"
        add(m, "위젯 숨기기" if visible else "위젯 보이기", a.toggle_visible)
        comp = a.base == "compact" if a.mode in ("mini", "pet") else a.mode == "compact"
        add(m, "펴기 (전체 보기)" if comp else "접기 (오늘·밀린 것만)",
            lambda: a.set_mode("full" if (a.mode == "compact" or (a.mode == "mini" and a.base == "compact")) else "compact"))
        add(m, "바 펴기" if a.mode == "mini" else "바로 줄이기 (맨 위 한 줄만)",
            lambda: a.set_mode(a.base if a.mode == "mini" else "mini"))
        add(m, "캐릭터 펴기 (전체 보기)" if a.mode == "pet" else "캐릭터로 줄이기 (가장 작게)",
            lambda: a.set_mode("full" if a.mode == "pet" else "pet"))
        fs = u.CreatePopupMenu()
        for v in (0.9, 1.0, 1.15, 1.3, 1.5):
            add(fs, f"{round(v * 100)}%", lambda v=v: a.set_scale(v), abs(v - a.s) < 0.01)
        u.AppendMenuW(m, 0x10, fs, "글자 크기 (Ctrl+= Ctrl+- Ctrl+0)")     # MF_POPUP: 하위 메뉴
        op = u.CreatePopupMenu()
        cur = float(a.ui.get("opacity", 1.0))
        for v in (1.0, 0.85, 0.7):
            add(op, f"{round(v * 100)}%", lambda v=v: a.set_opacity(v), abs(v - cur) < 0.01)
        u.AppendMenuW(m, 0x10, op, "투명도")
        sm = u.CreatePopupMenu()
        for v, label in (("round", "둥글게 (기본)"), ("square", "네모 (개발자 도구)")):
            add(sm, label, lambda v=v: a.set_style(v), a.ui.get("style", "round") == v)
        u.AppendMenuW(m, 0x10, sm, "모양")
        add(m, "위치 처음으로", a.reset_position)
        add(m, "데이터 파일 보기", a.open_folder)
        u.AppendMenuW(m, 0x800, 0, None)                    # 구분선
        add(m, "로그인 때 자동 실행", a.toggle_startup, startup_on())
        u.AppendMenuW(m, 0x800, 0, None)
        add(m, "클투두 종료", a.quit)
        pt = self.W.POINT()
        u.GetCursorPos(ct.byref(pt))
        u.SetForegroundWindow(self.hwnd)                    # 이래야 메뉴 밖을 누르면 메뉴가 닫힌다(윈도우 규칙)
        cmd = u.TrackPopupMenu(m, 0x100 | 0x2, pt.x, pt.y, 0, self.hwnd, None)   # TPM_RETURNCMD | TPM_RIGHTBUTTON
        u.PostMessageW(self.hwnd, 0, 0, 0)
        u.DestroyMenu(m)
        if cmd in items:
            a.root.after(0, items[cmd])

    def remove(self):
        try:
            if self.added:
                self.sh.Shell_NotifyIconW(2, self.ct.byref(self._nid()))   # NIM_DELETE
                self.added = False
            if self.icon:
                self.u.DestroyIcon(self.icon)
                self.icon = None
            self.u.DestroyWindow(self.hwnd)
        except Exception:
            pass


class Tip:
    """마우스를 올리면 잠깐(0.6초) 뒤 뜨는 설명(맥 .help 와 같은 구실). 캔버스 위 그림마다 쓸 수 있다."""

    def __init__(self, app):
        self.app, self.tw, self.job, self.text = app, None, None, None

    def want(self, widget, text, x, y):
        if text == self.text and (self.tw or self.job):
            return
        self.hide()
        self.text = text
        self.job = widget.after(600, lambda: self._show(x, y))

    def hide(self):
        if self.job:
            try:
                self.app.root.after_cancel(self.job)
            except tk.TclError:
                pass
            self.job = None
        if self.tw:
            self.tw.destroy()
            self.tw = None
        self.text = None

    def _show(self, x, y):
        self.job = None
        if not self.text:
            return
        a, c = self.app, self.app.c
        self.tw = tw = tk.Toplevel(a.root)
        tw.overrideredirect(True)
        tw.attributes("-topmost", True)
        tk.Label(tw, text=self.text, bg=c["section"], fg=c["fg"], font=a.font("small"), justify="left",
                 padx=a.I(6), pady=a.I(3), relief="solid", bd=1).pack()
        tw.geometry(f"+{x + a.I(10)}+{y + a.I(16)}")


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

    def add(self, cat, title, due=None, memo="", status="todo"):
        iid = uuid.uuid4().hex[:6]

        def f(d):
            d["items"].append({"id": iid, "cat": cat, "title": title, "due": due, "status": status, "memo": memo,
                               "created": core.now_iso(), "done_at": core.now_iso() if status == "done" else None})
        self.mutate(f)
        return iid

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

    @staticmethod
    def _order(i):
        """맥과 같은 순서: 마감 빠른 순(마감 없는 건 뒤), 같으면 먼저 만든 순, 그것도 같으면 파일 순서(정렬이 안정적)"""
        return (i.get("due") or "9999-12-31", i.get("created") or "")

    def urgent(self):
        t = self.today
        return sorted([i for i in self.open_items() if i.get("due") and i["due"] <= t], key=self._order)

    def cats(self):
        """분류 순서 + 목록에 없는 분류(손으로 넣은 것)는 가나다순으로 뒤에(맥과 같게)"""
        cs = list(self.data.get("categories") or [])
        extra = sorted({i.get("cat") for i in self.data["items"] if i.get("cat") and i.get("cat") not in cs})
        return cs + extra

    def in_cat(self, c):
        return sorted([i for i in self.open_items() if i.get("cat") == c], key=self._order)

    def recent_done(self):
        """끝낸 날(날짜만)이 7일 안인 것(맥과 같게 날짜로 자른다)"""
        cut = (dt.date.today() - dt.timedelta(days=7)).isoformat()
        xs = [i for i in self.data["items"] if is_done(i) and (i.get("done_at") or "")[:10] >= cut]
        return sorted(xs, key=lambda i: i.get("done_at") or "", reverse=True)


class App:
    """화면. docs/DESIGN.md 의 값(SPEC·FONTS·COLORS)대로 캔버스에 직접 그린다 — 맥과 같은 모양·같은 여백."""

    def __init__(self, selftest=False, demo=False):
        global _log_on
        self.selftest = selftest
        self.demo = demo             # 시연(영상 찍기): 저장은 안 하지만 움직임은 진짜처럼
        _log_on = not selftest
        self.store = Store()
        # base: 바·캐릭터에서 돌아갈 모드(full/compact). 맥은 접힘과 바가 따로라 바를 펴면 접힘으로 돌아간다
        self.ui = {"mode": "full", "base": "full", "scale": 1.0, "geometry": None, "collapsed": [],
                   "done_open": False, "opacity": 1.0}
        if not selftest:
            try:
                with open(UI_FILE, encoding="utf-8") as f:
                    self.ui.update(json.load(f))
            except Exception:
                pass
        enable_dpi_awareness()                  # 화면 배율 125·150%에서 글씨가 흐리지 않게(Tk 만들기 전에)
        if not (selftest or demo):
            win_setup_process()                 # 작업 표시줄 이름표 「클투두」, 딸려 뜬 콘솔 숨김
        r = self.root = tk.Tk()
        self.k = max(1.0, r.winfo_fpixels("1i") / 96.0) if WIN else 1.0   # 화면 DPI 배율
        if self.ui.get("geometry") and not self.ui.get("dpi_px"):
            self.ui["geometry"] = scale_geometry(self.ui["geometry"], self.k)   # 예전(흐린 모드) 크기 → 실제 픽셀
        self.ui["dpi_px"] = True
        self.iconfont = icon_font_family(r)
        self._fonts = {}
        self._dark = system_dark()
        self.c = COLORS["dark" if self._dark else "light"]
        self.full_h = 600
        self.editing = None          # (구역, id) — 그 자리에서 고치는 중인 항목
        self.new_in = None           # 새 항목을 쓰고 있는 분류
        self.editor = None
        self._actions = {}
        self._n_action = 0
        self._sy_target = None
        self._anim = None
        self._last_size = None
        self._last_w = None
        self._geo_pending = None
        self._geo_token = 0
        self.petwin = None           # (윈도우) 캐릭터 전용 투명 창
        self._pet_shown = False      # 지금 캐릭터 창이 떠 있는지(그럼 위치·크기는 그 창 기준)
        self._pet_entering = False   # 목록 창이 캐릭터 크기로 줄어드는 중(다 줄면 캐릭터 창으로 바꿈)

        r.title("클투두")
        r.attributes("-topmost", True)          # 다른 창보다 늘 위
        if WIN:
            r.overrideredirect(True)            # 제목 줄 없이(작업 표시줄에도 안 뜸)
        try:
            r.attributes("-alpha", float(self.ui.get("opacity", 1.0)))
        except tk.TclError:
            pass
        r.configure(bg=self.c["line"])
        if self.ui.get("geometry"):
            r.geometry(self.ui["geometry"])
        else:
            self.place_default()
        r.update_idletasks()
        if not on_some_screen(r.winfo_x(), r.winfo_y(), r.winfo_width(), r.winfo_height()):
            dlog(f"저장된 위치가 어느 화면에도 없음({r.winfo_x()},{r.winfo_y()}) → 오른쪽 위로")
            self.place_default()               # 모니터를 뺐을 때만 화면 안으로(맥과 같게)
            r.update_idletasks()
        self.full_h = max(r.winfo_height(), self.I(200))
        if self.mode == "pet":
            side = self.I(SPEC["pet"])
            px, py = self.ui.get("pet_xy") or [r.winfo_x() + r.winfo_width() - side, r.winfo_y()]
            self.ui["pre_pet_w"] = self.ui.get("pre_pet_w") or r.winfo_width()
            self.set_geo(px, py, side, side)

        self.round_corners()
        c = self.c
        self.outer = tk.Frame(r, bg=c["bg"])
        self.outer.pack(fill="both", expand=True, padx=1, pady=1)
        self.hc = tk.Canvas(self.outer, bg=c["bg"], highlightthickness=0, bd=0, height=10)
        self.hc.pack(fill="x")
        self.div = tk.Frame(self.outer, bg=c["line"], height=1)
        self.problem = tk.Label(self.outer, text="", bg=c["bg"], fg=c["red"], anchor="w", justify="left")
        self.cv = tk.Canvas(self.outer, bg=c["bg"], highlightthickness=0, bd=0, yscrollincrement=1)
        self.div.pack(fill="x")
        self.cv.pack(fill="both", expand=True)
        for cv in (self.hc, self.cv):
            cv.bind("<Button-1>", self._click)
            cv.bind("<B1-Motion>", self._drag)
            cv.bind("<ButtonRelease-1>", self._release)
            cv.bind("<Button-3>", self._rclick)
            cv.bind("<Double-Button-1>", self._dclick)
            cv.bind("<Motion>", self._motion)
            cv.bind("<Leave>", lambda e: self.tip.hide())
        self.cv.bind("<Configure>", self._on_canvas)
        self.tip = Tip(self)
        r.bind_all("<MouseWheel>", self._wheel)
        r.bind_all("<Button-4>", lambda e: self._wheel(e, 120))
        r.bind_all("<Button-5>", lambda e: self._wheel(e, -120))
        for key in ("<Control-equal>", "<Control-plus>", "<Control-KP_Add>"):
            r.bind(key, lambda e: self.step_scale(+1))
        for key in ("<Control-minus>", "<Control-KP_Subtract>"):
            r.bind(key, lambda e: self.step_scale(-1))
        r.bind("<Control-0>", lambda e: self.set_scale(1.0))
        # 제목 줄 없는 창은 눌러도 키보드를 안 받을 때가 있다 → 누르면 키보드를 받게(맥: 누르면 키 창이 됨)
        r.bind_all("<ButtonPress-1>", self._take_focus, add="+")
        r.bind("<Configure>", self._on_root_configure, add="+")
        self.tray = None
        if WIN:
            try:   # 창 아이콘도 파이썬 깃털 대신 클투두 아이콘(혹시 어딘가에 창이 잡혀도 클투두로 보이게)
                ico = os.path.join(core.SUPPORT, "cltodo.ico")
                if not os.path.exists(ico):
                    os.makedirs(core.SUPPORT, exist_ok=True)
                    write_ico(ico, 0, "#2b2b2b")
                r.iconbitmap(default=ico)
            except Exception:
                pass
            if not (selftest or demo):
                try:
                    self.tray = Tray(self)
                except Exception as ex:
                    dlog(f"알림 영역 아이콘 못 만듦: {ex!r}")
        self.render()
        win_tool_window(r)
        r.after(1000, self.tick)
        r.protocol("WM_DELETE_WINDOW", self.quit)
        dlog(f"켜짐 모드={self.mode} 창={r.winfo_width()}x{r.winfo_height()}+{r.winfo_x()}+{r.winfo_y()} "
             f"배율={self.s} DPI={self.k:.2f} 아이콘글꼴={self.iconfont}")

    # ---- 크기·글꼴 도우미 (명세의 pt × 글자 배율 × DPI 배율)
    @property
    def s(self):
        return float(self.ui.get("scale", 1.0))

    def P(self, n):
        return n * self.s * self.k

    def I(self, n):
        return int(round(self.P(n)))

    # ---- 창 위치·크기: Tk는 크기를 바꾸라고 한 직후엔 옛 크기를 알려 준다(위치만 바로 바뀜).
    #      그 옛 값으로 다시 계산하면 방금 바꾼 크기를 되돌려 버린다(12/8 시험에서 잡힘:
    #      캐릭터에서 펼친 폭이 틀어짐, 전체↔바를 오가면 높이 600이 남음). → 바꾸라고 한 값을 직접 기억한다.
    def win(self):
        """지금 보이는 창: 캐릭터 창이 떠 있으면 그 창, 아니면 목록 창"""
        return self.petwin if self._pet_shown and self.petwin is not None else self.root

    def geo(self):
        """[x, y, w, h] — 아직 적용 안 된 요청까지 반영한 지금 창"""
        if self._geo_pending:
            return list(self._geo_pending)
        r = self.win()
        return [r.winfo_x(), r.winfo_y(), r.winfo_width(), r.winfo_height()]

    def set_geo(self, x=None, y=None, w=None, h=None):
        g = self.geo()
        for i, v in enumerate((x, y, w, h)):
            if v is not None:
                g[i] = int(round(v))
        self._geo_pending = g
        self.win().geometry(f"{g[2]}x{g[3]}+{g[0]}+{g[1]}")
        self._geo_token += 1
        tok = self._geo_token
        self.root.after(120, lambda: self._geo_settle(tok))

    def _geo_settle(self, tok):
        if tok == self._geo_token:          # 마지막 요청 뒤 0.12초 → 적용됐다고 보고 실제 값을 쓴다
            self._geo_pending = None

    def font(self, name, strike=False):
        size, weight = FONTS[name]
        key = (name, strike, self.s, self.k)
        f = self._fonts.get(key)
        if f is None:
            f = tkfont.Font(root=self.root, family=FONT, size=-max(8, int(round(self.P(size)))), weight=weight,
                            overstrike=1 if strike else 0)
            f.pt = size
            self._fonts[key] = f
        return f

    def lh(self, f):
        """한 줄 높이. 맑은 고딕은 SF Pro보다 줄 간격이 넓어 맥 비율(글자 크기×1.22)로 줄인다"""
        return min(f.metrics("linespace"), int(round(self.P(f.pt) * 1.22)))

    def yoff(self, f):
        """줄 높이를 줄인 만큼 글자를 위로(위아래 남는 칸을 반씩 덜어 가운데 맞춤)"""
        return (self.lh(f) - f.metrics("linespace")) / 2

    def ifont(self, pt):
        key = ("icon", pt, self.s, self.k)
        f = self._fonts.get(key)
        if f is None:
            f = tkfont.Font(root=self.root, family=self.iconfont or FONT, size=-max(8, int(round(self.P(pt)))))
            self._fonts[key] = f
        return f

    @property
    def mode(self):
        return self.ui.get("mode", "full")

    @property
    def base(self):
        b = self.ui.get("base", "full")
        return b if b in ("full", "compact") else "full"

    # ---- 클릭 처리: 그린 것마다 붙인 꼬리표(tag) → 할 일
    def action(self, left=None, right=None, tip=None, drag=False, double=None):
        self._n_action += 1
        tag = f"a{self._n_action}"
        self._actions[tag] = dict(left=left, right=right, tip=tip, drag=drag, double=double)
        return tag

    def _hit(self, e):
        cv = e.widget
        for item in reversed(cv.find_overlapping(e.x - 1, cv.canvasy(e.y) - 1, e.x + 1, cv.canvasy(e.y) + 1)
                             if cv is self.cv else cv.find_overlapping(e.x - 1, e.y - 1, e.x + 1, e.y + 1)):
            for t in cv.gettags(item):
                if t in self._actions:
                    return self._actions[t]
        return None

    def _click(self, e):
        self.tip.hide()
        side = self.edge_at(e.x_root, e.y_root)
        if side:
            self._press = None
            self._resize_start(e, side)
            return
        a = self._hit(e)
        g = self.geo()
        self._press = (e.x_root, e.y_root, g[0], g[1], a)
        self._moved = False

    def _drag(self, e):
        if getattr(self, "_rs", None):
            self._resize(e)
            return
        if not getattr(self, "_press", None):
            return
        x0, y0, rx, ry, a = self._press
        if e.widget is self.hc or (a and a.get("drag")) or self.mode == "pet":
            if abs(e.x_root - x0) + abs(e.y_root - y0) > 3:
                self._moved = True
                self.set_geo(x=rx + e.x_root - x0, y=ry + e.y_root - y0)

    def _release(self, e):
        if getattr(self, "_rs", None):
            self._resize_end()
            return
        p, self._press = getattr(self, "_press", None), None
        if not p:
            return
        if self._moved:
            self._remember()
            return
        a = p[4]
        if a and a.get("left"):
            a["left"]()

    def _rclick(self, e):
        a = self._hit(e)
        if a and a.get("right"):
            a["right"](e)

    def _dclick(self, e):
        a = self._hit(e)
        if a and a.get("double"):
            a["double"]()
        elif e.widget is self.hc and self.mode == "mini" and not (a and a.get("left")):
            self.set_mode(self.base)           # 바 머리줄 두 번 누르기 → 펴기(맥과 같게)

    def _motion(self, e):
        side = self.edge_at(e.x_root, e.y_root)
        want = self.CURSORS[side] if side else ""
        if e.widget.cget("cursor") != want:
            e.widget.configure(cursor=want)
        if side:
            self.tip.hide()
            return
        a = self._hit(e)
        tip = a.get("tip") if a else None
        if tip:
            self.tip.want(e.widget, tip, e.x_root, e.y_root)
        else:
            self.tip.hide()

    def _take_focus(self, e):
        try:
            if e.widget.winfo_toplevel() is self.root and self.root.focus_get() is None:
                self.root.focus_force()
        except (tk.TclError, KeyError, AttributeError):
            pass

    # ---- 그리기 도우미
    @property
    def square(self):
        """모양 「네모(개발자 도구)」인지 — 모서리 각지게, 체크 네모, 캐릭터 예전 윈도우 모양(docs/DESIGN.md 「모양 두 가지」)"""
        return self.ui.get("style") == "square"

    def corner(self, r):
        return 0 if self.square else r

    def rrect(self, cv, x0, y0, x1, y1, r, fill, outline="", tags=()):
        return cv.create_polygon(rr_points(x0, y0, x1, y1, self.corner(r)), fill=fill, outline=outline, tags=tags)

    def wrap(self, text, font, width, max_lines):
        """글자 폭을 재서 줄을 나눈다(띄어쓰기 기준, 긴 낱말은 글자 단위). 넘치면 마지막 줄 끝에 …"""
        width = max(10, width)
        out, cur = [], ""
        for para in (text or "").split("\n"):
            words = para.split(" ")
            cur = ""
            for w in words:
                cand = w if not cur else cur + " " + w
                if font.measure(cand) <= width:
                    cur = cand
                    continue
                if cur:
                    out.append(cur)
                    cur = ""
                while font.measure(w) > width:          # 한 낱말이 한 줄보다 길면 글자 단위로
                    k = len(w)
                    while k > 1 and font.measure(w[:k]) > width:
                        k -= 1
                    out.append(w[:k])
                    w = w[k:]
                cur = w
            out.append(cur)
        if len(out) > max_lines:
            last = out[max_lines - 1]
            while last and font.measure(last + "…") > width:
                last = last[:-1]
            out = out[:max_lines - 1] + [last + "…"]
        return out or [""]

    def ellipsize(self, text, font, width):
        if font.measure(text) <= width:
            return text
        while text and font.measure(text + "…") > width:
            text = text[:-1]
        return text + "…" if text else ""

    def icon(self, cv, name, cx, cy, pt, color, tags=()):
        """SF Symbols 대신 윈도우 아이콘 글꼴(Segoe Fluent Icons / MDL2). 없으면 도형으로 그린다."""
        glyph = ICON_GLYPHS.get(name)
        if self.iconfont and glyph:
            return cv.create_text(cx, cy, text=glyph, font=self.ifont(pt), fill=color, anchor="center", tags=tags)
        a = self.P(pt) * 0.32
        w = max(1, self.P(pt) * 0.12)
        if name in ("chevron_up", "chevron_down", "chevron_right", "chevron_open"):
            pts = {"chevron_up": [cx - a, cy + a / 2, cx, cy - a / 2, cx + a, cy + a / 2],
                   "chevron_down": [cx - a, cy - a / 2, cx, cy + a / 2, cx + a, cy - a / 2],
                   "chevron_open": [cx - a, cy - a / 2, cx, cy + a / 2, cx + a, cy - a / 2],
                   "chevron_right": [cx - a / 2, cy - a, cx + a / 2, cy, cx - a / 2, cy + a]}[name]
            return cv.create_line(pts, fill=color, width=w, capstyle="round", joinstyle="round", tags=tags)
        if name == "minus":
            return cv.create_line(cx - a, cy, cx + a, cy, fill=color, width=w, capstyle="round", tags=tags)
        if name == "plus":
            cv.create_line(cx - a, cy, cx + a, cy, fill=color, width=w, capstyle="round", tags=tags)
            return cv.create_line(cx, cy - a, cx, cy + a, fill=color, width=w, capstyle="round", tags=tags)
        if name == "ellipsis":
            for dx in (-a, 0, a):
                cv.create_oval(cx + dx - w, cy - w, cx + dx + w, cy + w, fill=color, outline="", tags=tags)
            return None
        if name == "expand":
            cv.create_rectangle(cx - a, cy - a * 0.45, cx + a, cy + a * 0.45, outline=color, width=w, tags=tags)
            return None
        rad = self.P(pt) / 2 - w
        if name == "circle":
            return cv.create_oval(cx - rad, cy - rad, cx + rad, cy + rad, outline=color, width=w * 1.1, tags=tags)
        if name == "check_fill":
            cv.create_oval(cx - rad, cy - rad, cx + rad, cy + rad, fill=color, outline="", tags=tags)
            return cv.create_line(cx - rad * .45, cy, cx - rad * .1, cy + rad * .38, cx + rad * .5, cy - rad * .35,
                                  fill=self.c["bg"], width=w * 1.2, capstyle="round", joinstyle="round", tags=tags)
        if name == "excl_fill":
            cv.create_oval(cx - rad, cy - rad, cx + rad, cy + rad, fill=color, outline="", tags=tags)
            return cv.create_text(cx, cy, text="!", fill=self.c["bg"], font=self.font("smallBold"), tags=tags)
        return None

    def chip(self, cv, x, y, text, font, fg, bg, tags=()):
        """알약 모양 칩. (x,y)=왼쪽 위. 폭을 돌려준다."""
        w = font.measure(text) + 2 * self.P(SPEC["chip_px"])
        h = self.lh(font) + 2 * self.P(SPEC["chip_py"])
        self.rrect(cv, x, y, x + w, y + h, h / 2, bg, tags=tags)
        cv.create_text(x + self.P(SPEC["chip_px"]), y + h / 2, text=text, font=font, fill=fg, anchor="w", tags=tags)
        return w

    # ---- 전체 그리기
    def render(self):
        self._actions.clear()
        self._n_action = 0
        if self.mode == "pet":
            self.show_pet(True)
            if self.tray:
                self.tray.update(len(self.store.urgent()))
            return
        self.show_pet(False)
        W = max(self.geo()[2] - 2, self.I(SPEC["min_w"]) - 2)
        hh = self.draw_header(W)
        mini = self.mode == "mini"
        # 쌓는 순서: 머리줄 · (문제 알림) · 선 · 본문 — 모드가 바뀔 때만 다시 쌓는다
        want = ("p" if self.store.problem else "") + ("" if mini else "b")
        if getattr(self, "_stack", None) != want:
            for w in (self.problem, self.div, self.cv):
                w.pack_forget()
            if self.store.problem:
                self.problem.pack(fill="x", padx=self.I(14), pady=(0, self.I(5)))
            if not mini:
                self.div.pack(fill="x")
                self.cv.pack(fill="both", expand=True)
            self._stack = want
        if self.store.problem:
            self.problem.configure(text=self.store.problem, bg=self.c["bg"], fg=self.c["red"],
                                   font=self.font("smallBold"))
        body_h = 0 if mini else self.draw_body(W)
        self.fit(hh, body_h)
        if self.tray:
            self.tray.update(len(self.store.urgent()))

    def draw_header(self, W):
        cv, c, S = self.hc, self.c, SPEC
        cv.delete("all")
        mini = self.mode == "mini"
        urgent = self.store.urgent()
        top, bottom = (S["mini_top"], S["mini_bottom"]) if mini else (S["header_top"], S["header_bottom"])
        ft, fd, fs, fsb = self.font("headerTitle"), self.font("headerDate"), self.font("small"), self.font("smallBold")
        chip_h = self.lh(fsb) + 2 * self.P(S["urgent_chip_py"])
        content = max(self.lh(ft), self.P(S["icon_h"]), chip_h)
        H = int(round(self.P(top) + content + self.P(bottom)))
        cy = self.P(top) + content / 2
        cv.configure(height=H, bg=c["bg"])
        gap = self.P(S["header_gap"])
        drag = self.action(drag=True)
        cv.create_rectangle(0, 0, W, H, fill=c["bg"], outline="", tags=(drag,))
        # 오른쪽부터
        x = W - self.P(S["header_px"])
        iw, ih = self.P(S["icon_w"]), self.P(S["icon_h"])

        def btn(name, fn, tip):
            nonlocal x
            tag = self.action(left=fn, tip=tip)
            cv.create_rectangle(x - iw, cy - ih / 2, x, cy + ih / 2, fill=c["bg"], outline="", tags=(tag,))
            self.icon(cv, name, x - iw / 2, cy, S["icon_pt"], c["icon"], tags=(tag,))
            x -= iw + gap

        if mini:
            btn("minus", lambda: self.set_mode("pet"), "더 줄이기 (캐릭터만)")
            btn("expand", lambda: self.set_mode(self.base), "바 펴기")
        else:
            if WIN:   # 맥은 메뉴 막대에 있는 메뉴
                btn("ellipsis", self.menu, "메뉴 (글자 크기·투명도·자동 실행…)")
            btn("minus", lambda: self.set_mode("mini"), "바로 줄이기 (맨 위 한 줄만)")
            comp = self.mode == "compact"
            btn("chevron_down" if comp else "chevron_up",
                lambda: self.set_mode("full" if self.mode == "compact" else "compact"),
                "펴기 (전체 보기)" if comp else "접기 (오늘·밀린 것만)")
            t = f"전체 {len(self.store.open_items())}"
            cv.create_text(x, cy, text=t, font=fs, fill=c["memo"], anchor="e", tags=(drag,))
            x -= fs.measure(t) + gap
        utip = "\n".join("· " + i.get("title", "") for i in urgent)
        if urgent:
            t = str(len(urgent)) if mini else f"오늘·밀림 {len(urgent)}"
            cw = fsb.measure(t) + 2 * self.P(S["urgent_chip_px"])
            tag = self.action(tip=utip, drag=True)
            self.rrect(cv, x - cw, cy - chip_h / 2, x, cy + chip_h / 2, chip_h / 2, c["urgentchip"], tags=(tag,))
            cv.create_text(x - cw / 2, cy, text=t, font=fsb, fill=c["red"], anchor="center", tags=(tag,))
            x -= cw + gap
        # 왼쪽
        lx = self.P(S["header_px"])
        cv.create_text(lx, cy, text="할일", font=ft, fill=c["fg"], anchor="w", tags=(drag,))
        lx += ft.measure("할일") + gap
        d = core.pretty(dt.date.today())
        cv.create_text(lx, cy, text=d, font=fd, fill=c["memo"], anchor="w", tags=(drag,))
        lx += fd.measure(d) + gap
        if mini and urgent:   # 바: 가장 급한 일 하나, 넘치면 …
            fm = self.font("memoBold")
            room = x - lx
            if room > fm.measure("…") + 4:
                tag = self.action(tip=utip, drag=True)
                cv.create_text(lx, cy, text=self.ellipsize(urgent[0].get("title", ""), fm, room), font=fm,
                               fill=c["red"], anchor="w", tags=(tag,))
        return H

    def draw_body(self, W):
        cv, S = self.cv, SPEC
        y_view = cv.canvasy(0)
        if self.editor:
            self.editor.placed = False       # 이번에 다시 그려지면 True(안 그려지면 닫는다)
        cv.delete("all")
        x0, x1 = self.P(S["body_px"]), W - self.P(S["body_px"])
        if self.mode == "compact":
            y = self.P(S["compact_py"])
            y = self.draw_urgent(x0, x1, y, limit=8, title=False)
            total = y + self.P(S["compact_py"])
        else:
            y = self.P(S["body_py"])
            y = self.draw_urgent(x0, x1, y)
            for cat in self.store.cats():
                y += self.P(S["section_gap"])
                y = self.draw_category(cat, x0, x1, y)
            y += self.P(S["section_gap"])
            y = self.draw_done(x0, x1, y)
            total = y + self.P(S["body_py"])
        self._total = total
        cv.configure(scrollregion=(0, 0, W, total))
        if self.editor and not self.editor.placed:
            self.editor.close()
            self.editor = None
        view = cv.winfo_height()
        if self.mode == "full" and view > 1:
            cv.yview_moveto(max(0, min(y_view, total - view)) / max(total, 1))
        self.draw_scrollbar()
        return total

    def draw_urgent(self, x0, x1, y, limit=None, title=True):
        cv, c, S = self.cv, self.c, SPEC
        items = self.store.urgent()
        shown = items[:limit] if limit else items
        bg = self.rrect(cv, x0, y, x1, y + 10, self.P(S["urgent_radius"]), c["urgentbg"], c["urgentline"])
        pad = self.P(S["urgent_pad"])
        ix0, ix1, iy = x0 + pad, x1 - pad, y + pad
        if title:
            fsec, fcnt = self.font("section"), self.font("countBold")
            ty = iy + self.P(S["urgent_title_py"])
            lh = self.lh(fsec)
            tx = ix0 + self.P(S["urgent_title_px"])
            self.icon(cv, "excl_fill", tx + self.P(14) / 2, ty + lh / 2, 14, c["red"])
            tx += self.P(14) + self.P(S["urgent_title_gap"])
            cv.create_text(tx, ty + lh / 2, text="오늘·밀린 것", font=fsec, fill=c["red"], anchor="w")
            tx += fsec.measure("오늘·밀린 것") + self.P(S["urgent_title_gap"])
            cv.create_text(tx, ty + lh / 2 + self.P(0.5), text=str(len(items)), font=fcnt,
                           fill=c["urgentcount"], anchor="w")
            iy = ty + lh + self.P(S["urgent_title_py"])
        if not items:
            fm = self.font("memo")
            cv.create_text(ix0 + self.P(S["empty_px"]), iy + self.P(S["empty_py"]) + self.yoff(fm),
                           text="오늘·밀린 일 없음", font=fm, fill=c["memo"], anchor="nw")
            iy += 2 * self.P(S["empty_py"]) + self.lh(fm)
        for it in shown:
            iy = self.draw_row(it, "urgent", ix0, ix1, iy, show_cat=True, bg=c["urgentbg"])
        if len(items) > len(shown):
            fs = self.font("small")
            tag = self.action(left=lambda: self.set_mode("full"))
            t = f"외 {len(items) - len(shown)}개 — 펴서 보기"
            cv.create_text(ix0 + self.P(S["more_px"]), iy + self.P(S["more_py"]) + self.yoff(fs), text=t, font=fs,
                           fill=c["blue"], anchor="nw", tags=(tag,))
            iy += 2 * self.P(S["more_py"]) + self.lh(fs)
        y1 = iy + pad
        cv.coords(bg, *self._rr_points(x0, y, x1, y1, self.P(S["urgent_radius"])))
        cv.tag_lower(bg)
        return y1

    def _rr_points(self, x0, y0, x1, y1, r):
        return rr_points(x0, y0, x1, y1, self.corner(r))

    def band(self, x0, x1, y, text, count, is_open, on_toggle, on_plus=None, dim=False):
        """분류·끝낸 것 머리 띠(둥근 7, 화살표·이름·개수·＋)"""
        cv, c, S = self.cv, self.c, SPEC
        fsec, fcnt = self.font("section"), self.font("count")
        lh = self.lh(fsec)
        h = 2 * self.P(S["band_py"]) + max(lh, self.P(S["plus_h"]))
        tag = self.action(left=on_toggle)
        self.rrect(cv, x0, y, x1, y + h, self.P(S["band_radius"]), c["section"], tags=(tag,))
        cy = y + h / 2
        x = x0 + self.P(S["band_px"])
        self.icon(cv, "chevron_open" if is_open else "chevron_right", x + self.P(S["chev_w"]) / 2, cy,
                  S["chev_pt"], c["icon"], tags=(tag,))
        x += self.P(S["chev_w"]) + self.P(S["band_gap"])
        cv.create_text(x, cy, text=text, font=fsec, fill=c["memo"] if dim else c["fg"], anchor="w", tags=(tag,))
        x += fsec.measure(text) + self.P(S["band_gap"])
        cv.create_text(x, cy + self.P(0.5), text=str(count), font=fcnt, fill=c["memo"], anchor="w", tags=(tag,))
        if on_plus:
            pw, ph = self.P(S["plus_w"]), self.P(S["plus_h"])
            px1 = x1 - self.P(S["band_px"])
            ptag = self.action(left=on_plus, tip=f"{text}에 추가")
            cv.create_rectangle(px1 - pw, cy - ph / 2, px1, cy + ph / 2, fill=c["section"], outline="", tags=(ptag,))
            self.icon(cv, "plus", px1 - pw / 2, cy, S["plus_pt"], c["icon"], tags=(ptag,))
        return y + h

    def draw_category(self, cat, x0, x1, y):
        cv, S = self.cv, SPEC
        items = self.store.in_cat(cat)
        is_open = cat not in self.ui.get("collapsed", [])
        y = self.band(x0, x1, y, cat, len(items), is_open, lambda k=cat: self.toggle_cat(k),
                      on_plus=lambda k=cat: self.start_new(k))
        if not is_open:
            return y
        if self.new_in == cat:
            y = self.draw_editor(None, cat, ("new", cat), x0, x1, y)
        for it in items:
            y = self.draw_row(it, cat, x0, x1, y, show_cat=False, bg=self.c["bg"])
        if not items and self.new_in != cat:
            fs = self.font("small")
            cv.create_text(x0 + self.P(S["line_inset"]), y + self.P(S["empty_py2"]) + self.yoff(fs),
                           text="비어 있음 — + 로 추가", font=fs, fill=self.c["faint"], anchor="nw")
            y += 2 * self.P(S["empty_py2"]) + self.lh(fs)
        return y

    def draw_done(self, x0, x1, y):
        done = self.store.recent_done()
        op = bool(self.ui.get("done_open"))
        y = self.band(x0, x1, y, "끝낸 것 (최근 7일)", len(done), op, self.toggle_done_open, dim=True)
        if op:
            for it in done:
                y = self.draw_row(it, "done", x0, x1, y, show_cat=True, bg=self.c["bg"])
        return y

    def draw_row(self, it, ctx, x0, x1, y, show_cat, bg):
        """항목 한 줄. 맥 ItemRow 와 같은 배치."""
        if self.editing == (ctx, it["id"]):
            return self.draw_editor(it, it.get("cat"), (ctx, it["id"]), x0, x1, y)
        cv, c, S = self.cv, self.c, SPEC
        done = is_done(it)
        tag = self.action(left=lambda i=it, k=ctx: self.start_edit(k, i), right=lambda e, i=it: self.item_menu(e, i))
        rect = cv.create_rectangle(x0, y, x1, y + 10, fill=bg, outline="", tags=(tag,))
        ft = self.font("title", strike=done)
        ls_t = self.lh(ft)
        top = y + self.P(S["row_py"])
        cx = x0 + self.P(S["row_px"])
        tx = cx + self.P(S["check"]) + self.P(S["check_gap"])
        right = x1 - self.P(S["row_px"])
        # 마감(제목 첫 줄과 같은 높이, 오른쪽)
        txt, col, bold = due_badge(it.get("due"), self.store.today)
        dw = 0
        if txt:
            fdue = self.font("smallBold" if bold and not done else "small")
            dw = fdue.measure(txt)
            base = top + self.yoff(ft) + ft.metrics("ascent")      # 제목 첫 줄과 글자 바닥선을 맞춘다
            cv.create_text(right, base - fdue.metrics("ascent"), text=txt, font=fdue,
                           fill=c["memo"] if done else c[col], anchor="ne", tags=(tag,))
        # 체크
        ck = self.action(left=lambda i=it: self.toggle_done(i), tip="안 끝난 걸로 되돌리기" if done else "끝냄")
        csz = self.P(S["check"])
        ccy = top + ls_t / 2 + self.P(0.5)
        cv.create_rectangle(cx - 2, ccy - csz / 2 - 2, cx + csz + 2, ccy + csz / 2 + 2, fill=bg, outline="", tags=(ck,))
        if self.square:   # 네모(개발자 도구): 체크 칸도 네모
            b = csz * 0.78
            bx0, by0 = cx + (csz - b) / 2, ccy - b / 2
            if done:
                cv.create_rectangle(bx0, by0, bx0 + b, by0 + b, fill=c["green"], outline=c["green"], tags=(ck,))
                cv.create_line(bx0 + b * .22, by0 + b * .52, bx0 + b * .42, by0 + b * .72, bx0 + b * .78, by0 + b * .3,
                               fill=c["bg"], width=max(1.5, self.P(1.8)), capstyle="round", joinstyle="round", tags=(ck,))
            else:
                cv.create_rectangle(bx0, by0, bx0 + b, by0 + b, outline=c["check"], width=max(1, self.P(1.3)), tags=(ck,))
        else:
            self.icon(cv, "check_fill" if done else "circle", cx + csz / 2, ccy, S["check"],
                      c["green"] if done else c["check"], tags=(ck,))
        # 제목(최대 3줄)
        tw = right - tx - (dw + self.P(S["title_gap"]) if dw else 0)
        lines = self.wrap(it.get("title") or "(제목 없음)", ft, tw, S["title_lines"])
        ty = top
        for ln in lines:
            cv.create_text(tx, ty + self.yoff(ft), text=ln, font=ft, fill=c["memo"] if done else c["fg"], anchor="nw",
                           tags=(tag,))
            ty += ls_t + self.P(S["line_extra"])
        ty -= self.P(S["line_extra"])
        # 아래 줄: 분류 칩 · @프로젝트 칩 · 상태 칩 · 메모
        st = it.get("status")
        chips = []
        if show_cat and it.get("cat"):
            chips.append((it["cat"], c["tagfg"], c["tag"], "small"))
        if it.get("project"):
            chips.append(("@" + it["project"], c["tagfg"], c["tag"], "small"))
        if not done and st in ("doing", "waiting"):
            chips.append((STATUS_LABEL[st], c["blue" if st == "doing" else "orange"],
                          c["doingbg" if st == "doing" else "waitbg"], "smallBold"))
        memo = (it.get("memo") or "").strip()
        if chips or memo:
            ty += self.P(S["line2_gap"])
            fsm = self.font("small")
            chip_h = self.lh(fsm) + 2 * self.P(S["chip_py"])
            fm = self.font("memo")
            ls_m = self.lh(fm)
            line_h = max(chip_h if chips else 0, ls_m)
            x = tx
            for text, fg, cbg, fname in chips:
                x += self.chip(cv, x, ty + (line_h - chip_h) / 2, text, self.font(fname), fg, cbg, tags=(tag,))
                x += self.P(S["tag_gap"])
            h2 = line_h
            if memo:
                mlines = self.wrap(memo, fm, right - x, S["memo_lines"])
                my = ty + (line_h - ls_m) / 2
                for ln in mlines:
                    cv.create_text(x, my + self.yoff(fm), text=ln, font=fm, fill=c["memo"], anchor="nw", tags=(tag,))
                    my += ls_m + self.P(S["line_extra"])
                h2 = max(line_h, my - self.P(S["line_extra"]) - ty)
            ty += h2
        y1 = ty + self.P(S["row_py"])
        cv.coords(rect, x0, y, x1, y1)
        cv.tag_lower(rect)
        # 맥 선은 반투명(primary .09)이라 붉은 띠 위에선 띠 색이 비친다 → 띠 안에서는 urgentrow
        cv.create_line(x0 + self.P(S["line_inset"]), y1 - 0.5, x1, y1 - 0.5,
                       fill=c["urgentrow"] if bg == c["urgentbg"] else c["line"])
        return y1

    def draw_editor(self, it, cat, key, x0, x1, y):
        """그 자리 편집 칸(맥 EditRow). 쓰는 중인 글이 지워지지 않게 같은 칸을 다시 쓴다."""
        cv, c, S = self.cv, self.c, SPEC
        if not self.editor or self.editor.key != key:
            if self.editor:
                self.editor.close()
            self.editor = Editor(self, it, cat, key)
        ed = self.editor
        y += self.P(S["edit_py"])
        pad = self.P(S["edit_pad"])
        w = int(x1 - x0 - 2 * pad)
        # 틀에 width 를 주면 Tk가 요구 높이를 1로 되돌려(12/8 가상 화면 시험에서 잡힘: 두 번째 그릴 때 편집 칸이
        # 아래 항목 위에 겹침) — 폭은 캔버스 창(create_window width=)으로만 준다
        ed.frame.update_idletasks()
        h = ed.frame.winfo_reqheight()
        bg = self.rrect(cv, x0, y, x1, y + 2 * pad + h, self.P(S["edit_radius"]), ed.ec.bg, c["editline"])
        cv.create_window(x0 + pad, y + pad, window=ed.frame, anchor="nw", width=w)
        ed.placed = True
        cv.tag_lower(bg)
        return y + 2 * pad + h + self.P(S["edit_py"])

    # ---- 스크롤(부드럽게) · 얇은 막대
    def _wheel(self, e, delta=None):
        try:
            if e.widget.winfo_toplevel() is not self.root or self.mode != "full":
                return
        except (tk.TclError, AttributeError):
            return
        d = delta if delta is not None else e.delta
        view = self.cv.winfo_height()
        total = getattr(self, "_total", view)
        if total <= view:
            return
        cur = self.cv.canvasy(0)
        base = self._sy_target if self._sy_target is not None else cur
        step = self.P(SPEC["wheel_step"]) * (d / 120.0)
        self._sy_target = max(0, min(total - view, base - step))
        if not getattr(self, "_scrolling", False):
            self._scrolling = True
            self._scroll_step()

    def _scroll_step(self):
        cur = self.cv.canvasy(0)
        tgt = self._sy_target
        if tgt is None or abs(tgt - cur) < 1:
            if tgt is not None:
                self.cv.yview_moveto(tgt / max(self._total, 1))
            self._sy_target = None
            self._scrolling = False
            self.draw_scrollbar()
            return
        nxt = cur + (tgt - cur) * 0.35          # 남은 거리의 35%씩 → 끝에서 느려짐(약 0.12초)
        self.cv.yview_moveto(nxt / max(self._total, 1))
        self.draw_scrollbar()
        self.root.after(15, self._scroll_step)

    def draw_scrollbar(self):
        cv = self.cv
        cv.delete("sb")
        view = cv.winfo_height()
        total = getattr(self, "_total", 0)
        if self.mode != "full" or total <= view + 1 or view < 20:
            return
        top = cv.canvasy(0)
        w = self.P(SPEC["sb_w"])
        x1 = cv.winfo_width() - self.EDGE - self.P(2)     # 오른쪽 가장자리 손잡이에 안 가리게
        h = max(self.P(24), view * view / total)
        y0 = top + (view - h) * (top / max(1, total - view))
        tag = self.action(drag=False)
        self.rrect(cv, x1 - w, y0, x1, y0 + h, w / 2, self.c["sb"], tags=("sb", tag))
        cv.tag_bind("sb", "<B1-Motion>", self._sb_drag)
        cv.tag_bind("sb", "<Button-1>", self._sb_press)

    def _sb_press(self, e):
        self._sb0 = (e.y, self.cv.canvasy(0))

    def _sb_drag(self, e):
        y0, top0 = self._sb0
        view, total = self.cv.winfo_height(), self._total
        nt = top0 + (e.y - y0) * total / max(view, 1)
        self.cv.yview_moveto(max(0, min(total - view, nt)) / total)
        self.draw_scrollbar()

    # ---- 창 높이
    def fit(self, header_h=None, body_h=0):
        """접힘·바는 창 높이를 내용에 맞춘다(그린 값으로 바로 계산 — 맥처럼 재는 순서가 엇갈릴 일이 없다)"""
        r = self.root
        if header_h is None:
            self.render()
            return
        if getattr(self, "_rs", None) or self._anim:   # 끄는 중·움직이는 중에는 건드리지 않는다
            return
        extra = self.problem.winfo_reqheight() + self.I(5) if self.store.problem else 0
        if self.mode == "full":
            h = self.full_h
        elif self.mode == "mini":
            h = header_h + extra + 2
        else:
            h = min(header_h + 1 + extra + int(round(body_h)) + 2, int(r.winfo_screenheight() * 0.85))
        h = max(int(h), self.I(SPEC["mini_min_h"]))
        cur = self.geo()[3]
        if cur != h:
            dlog(f"높이 맞춤 모드={self.mode} {cur} → {h}")
            self.set_geo(h=h)

    def place_default(self):
        """화면 오른쪽 위(맥 「위치 처음으로」와 같게)"""
        r = self.root
        w = min(self.I(SPEC["default_w"]), r.winfo_screenwidth() - 24)
        h = min(self.I(600), r.winfo_screenheight() - 80)
        if hasattr(self, "_geo_token"):
            self.set_geo(r.winfo_screenwidth() - w - self.I(12), self.I(8), w, h)
        else:
            r.geometry(f"{w}x{h}+{r.winfo_screenwidth() - w - self.I(12)}+{self.I(8)}")

    def _on_canvas(self, e):
        if self._last_w != e.width:          # 폭이 바뀌면 줄바꿈이 바뀌니 다시 그린다(잠깐 모아서)
            self._last_w = e.width
            if getattr(self, "_rjob", None):
                self.root.after_cancel(self._rjob)
            self._rjob = self.root.after(30, self.render)
        else:
            self.draw_scrollbar()

    def _on_root_configure(self, e):
        if e.widget is not self.root:
            return
        sz = (self.root.winfo_width(), self.root.winfo_height())
        if sz != self._last_size:
            dlog(f"창 크기 {self._last_size} → {sz} (모드={self.mode})")
            self._last_size = sz

    # ---- 가장자리 끌어 크기 조절(맥처럼 왼쪽·오른쪽·아래·아래 모서리 어디서나).
    #      손잡이를 그리지 않는다(12/8: 흰 손잡이가 급한 띠 모서리·내용을 가림) — 가장자리 5px 안이면 커서만 바뀐다
    EDGE = 5
    CORNER = 14
    CURSORS = {"e": "sb_h_double_arrow", "w": "sb_h_double_arrow", "s": "sb_v_double_arrow",
               "se": "size_nw_se" if WIN else "bottom_right_corner", "sw": "size_ne_sw" if WIN else "bottom_left_corner"}

    def edge_at(self, x_root, y_root):
        """화면 좌표가 창 가장자리(왼·오른·아래, 아래 모서리) 안이면 그 쪽 이름. 캐릭터·위쪽은 없음"""
        if self.mode == "pet" or getattr(self, "_rs", None):
            return None
        x, y, w, h = self.geo()
        dx, dy = x_root - x, y_root - y
        if not (0 <= dx < w and 0 <= dy < h):
            return None
        E, C = self.EDGE * self.k, self.CORNER * self.k
        bottom = dy >= h - E and self.mode != "mini"
        if bottom and dx < C:
            return "sw"
        if bottom and dx >= w - C:
            return "se"
        if dx < E:
            return "w"
        if dx >= w - E:
            return "e"
        return "s" if bottom else None

    def _resize_start(self, e, side):
        self._rs = (side, e.x_root, e.y_root, *self.geo())

    def _resize(self, e):
        if not getattr(self, "_rs", None):
            return
        side, x0, y0, rx, ry, rw, rh = self._rs
        dx, dy = e.x_root - x0, e.y_root - y0
        minw = self.I(SPEC["min_w"])
        x, w, h = rx, rw, rh
        if "e" in side:
            w = max(minw, rw + dx)
        if "w" in side:
            w = max(minw, rw - dx)
            x = rx + rw - w                  # 오른쪽 변은 그대로
        if "s" in side:
            h = max(self.I(SPEC["min_h"]), rh + dy)
        if self.mode == "mini":
            h = rh                           # 바는 높이가 내용으로 정해진다
        self.set_geo(x, ry, w, h)

    def _resize_end(self, _=None):
        self._rs = None
        g = self.geo()
        dlog(f"끌어서 크기 조절 끝 {g[2]}x{g[3]} 모드={self.mode}")
        if self.mode == "full":
            self.full_h = g[3]
        self.root.update_idletasks()
        self.render()                        # 접힘·바는 손을 떼면 내용 높이로(맥과 같게)
        self._remember()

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
        x, y, gw, gh = self.geo()
        if self.mode == "pet":   # 캐릭터: 위치만 기억(펼쳤을 때의 크기로 적어 둔다)
            w = int(self.ui.get("pre_pet_w") or self.I(SPEC["default_w"]))
            self.ui["geometry"] = f"{w}x{self.full_h}+{x}+{y}"
            self.ui["pet_xy"] = [x, y]
        elif self.mode == "full":
            self.full_h = gh
            self.ui["geometry"] = f"{gw}x{gh}+{x}+{y}"
        else:   # 접힘·바에서는 위치·폭만 기억하고 높이는 펼친 높이를 둔다
            self.ui["geometry"] = f"{gw}x{self.full_h}+{x}+{y}"
        self.save_ui()

    # ---- 모드·배율
    KEY = "#010203"   # 윈도우에서 투명하게 뚫을 색

    def set_mode(self, m):
        r, old = self.root, self.mode
        if m == old:
            return
        x, y, w, h = self.geo()
        right = x + w / 2 > r.winfo_screenwidth() / 2     # 화면 오른쪽에 있으면 오른쪽 위를 붙잡고 줄이고 편다
        dlog(f"모드 바꿈 {old} → {m} 창={w}x{h}")
        self.close_editor()
        if m in ("full", "compact"):
            self.ui["base"] = m
        elif old in ("full", "compact"):
            self.ui["base"] = old            # 바·캐릭터에서 돌아올 곳
        self.ui["mode"] = m
        if m == "pet":                       # 캐릭터로: 캐릭터를 먼저 보이고 창을 부드럽게 줄인다
            side = self.I(SPEC["pet"])
            self.ui["pre_pet_w"] = w
            self._pet_entering = PETWIN      # 윈도우: 목록 창이 다 줄고 나서 투명 캐릭터 창으로 바꾼다

            def entered():
                self._pet_entering = False
                if PETWIN:
                    self._show_petwin()
                self._remember()
            self.render()
            self.animate((x, y, w, h), (x + w - side if right else x, y, side, side), done=entered)
        elif old == "pet":                   # 캐릭터에서: 목록을 그리고 창을 부드럽게 편다
            nw = int(self.ui.get("pre_pet_w") or self.I(SPEC["default_w"]))
            nw = max(nw, self.I(SPEC["min_w"]))
            nx = x + w - nw if right else x
            nx = max(0, min(nx, r.winfo_screenwidth() - nw))
            self._last_w = None
            self.render()                    # 목록을 먼저 보이고(맥: 캐릭터 꾸밈을 먼저 걷음)
            self.animate((x, y, w, h), (nx, y, nw, self.full_h), done=self.render)
        else:
            self.render()
        self.save_ui()

    def animate(self, a, b, ms=None, done=None):
        """창 크기를 a → b 로 부드럽게(맥 setFrame animate, 약 0.2초, 끝에서 느려짐)"""
        if self.selftest and not self.demo:
            self.set_geo(*b)
            if done:
                done()
            return
        if self._anim:
            self.root.after_cancel(self._anim)
        ms = ms or SPEC["anim_ms"]
        t0 = time.perf_counter()

        def step():
            t = min(1.0, (time.perf_counter() - t0) * 1000 / ms)
            e = 1 - (1 - t) ** 3
            g = [int(round(a[i] + (b[i] - a[i]) * e)) for i in range(4)]
            self.set_geo(*g)
            if t < 1:
                self._anim = self.root.after(12, step)
            else:
                self._anim = None
                if done:
                    done()
        step()

    def step_scale(self, d):
        steps = [0.9, 1.0, 1.15, 1.3, 1.5]
        i = min(range(len(steps)), key=lambda k: abs(steps[k] - self.s))
        self.set_scale(steps[max(0, min(len(steps) - 1, i + d))])

    def set_scale(self, v):
        """글자 배율. 창도 같은 비율로(화면 오른쪽에 붙어 있으면 오른쪽 위 기준)"""
        old = self.s
        if abs(old - v) < 0.001:
            return
        r = self.root
        self.ui["scale"] = v
        if self.mode == "pet":
            self.ui["pre_pet_w"] = int((self.ui.get("pre_pet_w") or self.geo()[2]) * v / old)
            side = self.I(SPEC["pet"])
            self.set_geo(w=side, h=side)
            self.save_ui()
            self.render()
            return
        x, _, w, _ = self.geo()
        right = x + w / 2 > r.winfo_screenwidth() / 2
        nw = max(self.I(SPEC["min_w"]), int(round(w * v / old)))
        self.full_h = max(self.I(120), int(round(self.full_h * v / old)))
        nx = x + w - nw if right else x
        self.set_geo(x=nx, w=nw)
        self._last_w = None
        self.save_ui()
        r.update_idletasks()
        self.render()
        self._remember()

    # ---- 캐릭터 (직접 그린 그림)
    def _make_pet_canvas(self, parent):
        cv = tk.Canvas(parent, highlightthickness=0, bd=0, cursor="hand2")
        cv.bind("<Button-1>", self._pet_down)
        cv.bind("<B1-Motion>", self._pet_move)
        cv.bind("<ButtonRelease-1>", self._pet_up)
        cv.bind("<Motion>", lambda e: self.tip.want(
            cv, "\n".join("· " + i.get("title", "") for i in self.store.urgent()) or "눌러서 펴기", e.x_root, e.y_root))
        cv.bind("<Leave>", lambda e: self.tip.hide())
        return cv

    def show_pet(self, on):
        if PETWIN:
            # 윈도우: 캐릭터는 따로 만든 투명 창에 그린다(12/8 「캐릭터 뒤 흰 네모」). 예전엔 목록 창을 떠 있는 채로
            # 투명 방식으로 바꿨는데, 둥근 모서리 설정과 겹쳐 투명이 안 먹고 바탕이 네모로 남았다.
            if on:
                if not self._pet_entering:   # 줄어드는 움직임 중이면 다 줄고 나서 바꾼다
                    self._show_petwin()
            else:
                self._hide_petwin()
            return
        r = self.root   # 리눅스(시험용 가상 화면): 같은 창 안에 그린다
        if on:
            self.outer.pack_forget()
            if not getattr(self, "pet", None):
                self.pet = self._make_pet_canvas(r)
            self.pet.configure(bg=self.c["bg"])
            r.configure(bg=self.c["bg"])
            if not self.pet.winfo_ismapped():
                self.pet.pack(fill="both", expand=True)
            if not getattr(self, "_pet_job", None):
                self.draw_pet()
        else:
            self._stop_pet()
            if getattr(self, "pet", None):
                self.pet.pack_forget()
            r.configure(bg=self.c["line"])
            if not self.outer.winfo_ismapped():
                self.outer.pack(fill="both", expand=True, padx=1, pady=1)

    def _stop_pet(self):
        if getattr(self, "_pet_job", None):
            self.root.after_cancel(self._pet_job)
            self._pet_job = None

    def _show_petwin(self):
        """(윈도우) 캐릭터 창을 지금 창 자리에 띄우고 목록 창은 숨긴다. 투명색은 처음 띄우기 전에 정해 둔다."""
        r, side = self.root, self.I(SPEC["pet"])
        alpha = float(self.ui.get("opacity", 1.0))
        if self.petwin is None:
            pw = self.petwin = tk.Toplevel(r)
            pw.withdraw()
            pw.overrideredirect(True)
            pw.attributes("-topmost", True)
            pw.configure(bg=self.KEY)
            if WIN:
                try:
                    pw.attributes("-transparentcolor", self.KEY)
                except tk.TclError as ex:
                    dlog(f"캐릭터 창 투명색 실패: {ex!r}")
            self.pet = self._make_pet_canvas(pw)
            self.pet.configure(bg=self.KEY)
            self.pet.pack(fill="both", expand=True)
        pw = self.petwin
        try:
            pw.attributes("-alpha", alpha)
        except tk.TclError:
            pass
        if not self._pet_shown:
            x, y, _, _ = self.geo()                 # 목록 창(이 줄어든) 자리
            self._geo_pending = None
            pw.geometry(f"{side}x{side}+{x}+{y}")
            pw.deiconify()
            pw.lift()
            pw.attributes("-topmost", True)
            pw.update_idletasks()
            win_tool_window(pw)
            win_color_key(pw, self.KEY, alpha)
            r.withdraw()
            self._pet_shown = True
            key = pw.attributes("-transparentcolor") if WIN else "(리눅스 시험)"
            dlog(f"캐릭터 창 보임 {side}x{side}+{x}+{y} 투명색={key!r} {win_exstyle(pw)}")
        if not getattr(self, "_pet_job", None):
            self.draw_pet()

    def _hide_petwin(self):
        """(윈도우) 캐릭터 창을 숨기고 목록 창을 그 자리에서 다시 보인다(펴는 움직임은 set_mode 가)"""
        if not self._pet_shown:
            return
        x, y, w, h = self.geo()
        self._stop_pet()
        self._pet_shown = False
        self._geo_pending = None
        r = self.root
        self.set_geo(x, y, w, h)
        r.deiconify()
        r.lift()
        r.attributes("-topmost", True)
        win_tool_window(r)
        self.round_corners(True)
        self.petwin.withdraw()
        dlog("캐릭터 창 숨김 → 목록 창")

    def _pet_down(self, e):
        self.tip.hide()
        self._pet_moved = False
        self._px, self._py = e.x_root, e.y_root
        g = self.geo()
        self._pdx, self._pdy = e.x_root - g[0], e.y_root - g[1]

    def _pet_move(self, e):
        if abs(e.x_root - self._px) + abs(e.y_root - self._py) > 4:
            self._pet_moved = True
            self.set_geo(x=e.x_root - self._pdx, y=e.y_root - self._pdy)

    def _pet_up(self, e):
        if self._pet_moved:
            g = self.geo()
            dlog(f"캐릭터 옮김 → {g[0]},{g[1]}")
            self._remember()
        else:
            self.set_mode("full")      # 누르면 쫙 펼친다(맥: 접힘·바도 풀고 전체로)

    def draw_pet(self, t=None):
        """숨 쉬듯 통통 뛰고, 눈을 깜빡이고, 두리번거린다. 급한 일이 있으면 빨간 숫자를 단다."""
        cv = self.pet
        once = t is not None
        if not once and not cv.winfo_viewable():   # 숨겨 둔 동안은 그리지 않는다
            self._pet_job = self.root.after(250, self.draw_pet)
            return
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

        boxy = self.square

        def rr(x0, y0, x1, y1, rad, fill):
            if boxy:   # 네모(개발자 도구): 예전 윈도우 캐릭터 그대로(2차 곡선 — 모서리가 반만 둥글다)
                cv.create_polygon(tk_smooth_points(x0, y0, x1, y1, rad), smooth=True, fill=fill, outline="")
            else:      # 둥글게: 맥 Buddy 와 같은 원호
                cv.create_polygon(rr_points(x0, y0, x1, y1, rad), fill=fill, outline="")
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
        if not boxy:   # 맥과 같은 은은한 윗빛(흰색 10%) — 네모 모양은 평평하게
            rr(cx - bw / 2 + 3 * u, top + 2 * u, cx + bw / 2 - 9 * u, top + bh - 8 * u, 10 * u, "#dd8568")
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
                           cx + dx * 1.8 * u + 3.5 * u + look * 0.5, ey + 10 * u, fill="#f6947f", outline="")
        if n:
            r0 = 9 * u
            bx, by = side - r0 - 3 * u, r0 + 3 * u
            (cv.create_rectangle if boxy else cv.create_oval)(bx - r0, by - r0, bx + r0, by + r0, fill="#db2929",
                                                             outline="white", width=max(1, round(1.5 * u)))
            cv.create_text(bx, by, text=str(n), fill="white", font=(FONT, -max(9, round(11 * u)), "bold"))
        if not once:
            self._pet_job = self.root.after(33, self.draw_pet)

    # ---- 동작
    def toggle_cat(self, cat):
        col = set(self.ui.get("collapsed", []))
        col.symmetric_difference_update({cat})
        self.ui["collapsed"] = sorted(col)
        self.save_ui()
        self.render()

    def toggle_done_open(self):
        self.ui["done_open"] = not self.ui.get("done_open")
        self.save_ui()
        self.render()

    def toggle_done(self, it):
        dlog(f"체크 {it['id']} → {'안 끝남' if is_done(it) else '끝냄'}")
        self.store.set_fields(it["id"], status="todo" if is_done(it) else "done")
        self.render()

    def start_edit(self, ctx, it):
        dlog(f"편집 칸 열림 {ctx}|{it['id']}")
        self.new_in = None
        self.editing = (ctx, it["id"])
        self.render()

    def start_new(self, cat):
        dlog(f"새 항목 칸 열림 {cat}")
        col = set(self.ui.get("collapsed", []))
        col.discard(cat)
        self.ui["collapsed"] = sorted(col)
        self.editing = None
        self.new_in = cat
        self.render()

    def close_editor(self, rerender=False):
        self.editing = None
        self.new_in = None
        if self.editor:
            self.editor.close()
            self.editor = None
        if rerender:
            self.render()

    def item_menu(self, e, it):
        """맥 오른쪽 클릭 메뉴와 같은 순서·같은 말"""
        m = tk.Menu(self.root, tearoff=0)
        m.add_command(label="할 일로", command=lambda: self.act(it, status="todo"))
        m.add_command(label="하는 중으로", command=lambda: self.act(it, status="doing"))
        m.add_command(label="답 기다림으로", command=lambda: self.act(it, status="waiting"))
        m.add_separator()
        t = dt.date.today()
        m.add_command(label="마감: 오늘", command=lambda: self.act(it, due=t.isoformat()))
        m.add_command(label="마감: 내일", command=lambda: self.act(it, due=(t + dt.timedelta(days=1)).isoformat()))
        m.add_command(label="마감 없애기", command=lambda: self.act(it, due=None))
        m.add_separator()
        m.add_command(label="안 끝난 걸로" if is_done(it) else "끝냄",
                      command=lambda: self.act(it, status="todo" if is_done(it) else "done"))
        m.add_command(label="고치기", command=lambda: self.start_edit(it.get("cat"), it))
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

    def menu(self):
        m = tk.Menu(self.root, tearoff=0)
        if self.tray:   # 숨겨도 알림 영역 아이콘으로 다시 부를 수 있을 때만
            m.add_command(label="위젯 숨기기 (알림 영역 아이콘으로 다시 보기)", command=self.toggle_visible)
            m.add_separator()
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
        cur = float(self.ui.get("opacity", 1.0))
        for v in (1.0, 0.85, 0.7):
            op.add_command(label=f"{round(v * 100)}%" + ("  ✓" if abs(v - cur) < 0.01 else ""),
                           command=lambda v=v: self.set_opacity(v))
        m.add_cascade(label="투명도", menu=op)
        st = tk.Menu(m, tearoff=0)
        for v, label in (("round", "둥글게 (기본)"), ("square", "네모 (개발자 도구)")):
            st.add_command(label=label + ("  ✓" if self.ui.get("style", "round") == v else ""),
                           command=lambda v=v: self.set_style(v))
        m.add_cascade(label="모양", menu=st)
        m.add_command(label="위치 처음으로", command=self.reset_position)
        m.add_command(label="데이터 파일 보기", command=self.open_folder)
        if WIN:
            m.add_separator()
            m.add_command(label="로그인 때 자동 실행" + ("  ✓" if startup_on() else ""), command=self.toggle_startup)
        m.add_separator()
        m.add_command(label="클투두 종료", command=self.quit)
        m.tk_popup(self.root.winfo_pointerx(), self.root.winfo_pointery())

    def set_style(self, v):
        """모양: round(둥글게, 맥 기본) / square(네모 · 개발자 도구). 다음에 켤 때도 기억"""
        if self.ui.get("style", "round") == v:
            return
        dlog(f"모양 바꿈 → {v}")
        self.ui["style"] = v
        self.close_editor()          # 편집 칸 단추·입력 칸도 새 모양으로 다시 만들게
        self.save_ui()
        self.render()

    def reset_position(self):
        dlog("위치 처음으로")
        if self.mode == "pet":
            self.set_mode("full")
        self.place_default()
        self.full_h = self.geo()[3]
        self.render()
        self._remember()

    def toggle_startup(self):
        if not set_startup(not startup_on()):
            dlog("자동 실행 바꾸기 실패")

    def set_opacity(self, v):
        self.ui["opacity"] = v
        for w_ in (self.root, self.petwin):
            if w_ is not None:
                try:
                    w_.attributes("-alpha", v)
                except tk.TclError:
                    pass
        self.save_ui()

    def open_folder(self):
        """데이터 파일을 탐색기에서 골라 둔 채로 연다(맥 「데이터 파일 보기」와 같게)"""
        try:
            import subprocess
            if WIN:
                subprocess.Popen(["explorer", "/select,", os.path.normpath(self.store.path)])
            else:
                subprocess.Popen(["open", "-R", self.store.path] if sys.platform == "darwin"
                                 else ["xdg-open", os.path.dirname(self.store.path)])
        except Exception:
            pass

    def tick(self):
        try:
            day_changed = getattr(self, "_day", None) != self.store.today
            self._day = self.store.today
            self._ticks = getattr(self, "_ticks", 0) + 1
            if self._ticks % 5 == 0 and system_dark() != self._dark:   # 윈도우 다크·라이트를 바꾸면 따라간다(맥과 같게)
                self.apply_theme()
            if os.path.exists(SHOW_FILE):            # 한 번 더 켜면 떠 있는 위젯을 앞으로(맥과 같게)
                try:
                    os.remove(SHOW_FILE)
                except OSError:
                    pass
                w_ = self.win()
                w_.deiconify()
                w_.lift()
                w_.attributes("-topmost", True)
                win_tool_window(w_)
            if self.store.reload() or day_changed:
                if self.editing and not any(i.get("id") == self.editing[1] for i in self.store.data["items"]):
                    self.close_editor()               # 고치던 항목이 바깥에서 지워짐
                self.render()
        finally:
            self.root.after(1000, self.tick)

    def apply_theme(self):
        self._dark = system_dark()
        self.c = COLORS["dark" if self._dark else "light"]
        dlog(f"색 바꿈 dark={self._dark}")
        c = self.c
        self.root.configure(bg=c["line"])
        for w in (self.outer, self.hc, self.cv):
            w.configure(bg=c["bg"])
        self.div.configure(bg=c["line"])
        if self.editor:
            self.editor.restyle()
        self.render()

    def toggle_visible(self):
        """위젯 숨기기·보이기(맥 메뉴 막대 「위젯 숨기기/보이기」, 알림 영역 아이콘 왼쪽 클릭)"""
        r = self.win()
        if r.state() == "withdrawn":
            r.deiconify()
            r.lift()
            r.attributes("-topmost", True)
            win_tool_window(r)
            if r is self.root:
                self.round_corners(True)
            dlog("위젯 보이기")
        else:
            self.tip.hide()
            r.withdraw()
            dlog("위젯 숨기기")

    def quit(self):
        dlog("종료 메뉴로 끔")
        self._remember()
        if self.tray:
            self.tray.remove()
        self.root.destroy()


def mix(a, b, t):
    """색 a 에 색 b 를 t 만큼 섞는다(맥의 반투명 색을 바탕에 섞은 값으로 바꿀 때)"""
    pa = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    pb = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * t) for x, y in zip(pa, pb))


def rr_points(x0, y0, x1, y1, r):
    """둥근 네모 꼭짓점(모서리는 진짜 원호 — 맥 RoundedRectangle 과 같은 둥글기). r=0 이면 그냥 네모.
    예전엔 Tk 의 smooth(2차 곡선)를 썼는데, 그건 모서리가 반만 둥글어 맥보다 네모져 보였다(→ 「네모」 모양으로 남김)."""
    r = max(0, min(r, (x1 - x0) / 2, (y1 - y0) / 2))
    if r < 0.5:
        return [x0, y0, x1, y0, x1, y1, x0, y1]
    n = max(3, min(12, int(r / 1.5)))
    pts = []
    for cx, cy, a0 in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
        for i in range(n + 1):
            a = math.radians(a0 + 90 * i / n)
            pts += [cx + r * math.cos(a), cy + r * math.sin(a)]
    return pts


def tk_smooth_points(x0, y0, x1, y1, r):
    """「네모(개발자 도구)」 캐릭터: 예전 윈도우 모양 그대로(Tk smooth 2차 곡선 — 모서리가 r/2 만큼만 둥글다).
    맥도 같은 곡선 공식(Buddy.tkShape)으로 그려 두 쪽이 똑같다."""
    r = max(0, min(r, (x1 - x0) / 2, (y1 - y0) / 2))
    return [x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r, x1, y1 - r, x1, y1, x1 - r, y1, x0 + r, y1,
            x0, y1, x0, y1 - r, x0, y0 + r, x0, y0]


class EditColors:
    """편집 칸 색(맥 실측: 바탕 위에 반투명으로 얹힌 색을 섞은 값). docs/DESIGN.md 「그 자리 편집 칸」"""

    def __init__(self, c, dark, in_urgent):
        self.bg = c["editbg_u"] if in_urgent else c["editbg"]
        self.line = c["editline"]
        lift = "#ffffff" if dark else "#000000"
        self.btn = mix(self.bg, lift, 0.07)                 # 취소·삭제·분류 단추, 상태 단추줄 바탕
        self.btnfg = "#e2e2e4" if dark else "#202021"
        self.field = "#2a2a2c" if dark else "#ffffff"       # 입력 칸
        self.fieldline = mix(self.bg, lift, 0.22)
        self.accent = c["accent"]
        self.accent_off = mix(c["accent"], self.bg, 0.45)    # 저장 못 할 때
        self.seg_on = "#636366" if dark else "#ffffff"       # 상태 단추줄 고른 칸
        self.fg = c["fg"]
        self.memo = c["memo"]


class RoundButton(tk.Canvas):
    """둥근 단추(맥 Button). kind: plain(회색) · primary(파랑 흰 글씨)"""

    def __init__(self, parent, app, ec, text, cmd, kind="plain", pt_h=23, radius=6, padx=11):
        self.app, self.ec, self.text, self.cmd, self.kind = app, ec, text, cmd, kind
        self.enabled = True
        f = app.font("smallBold" if kind == "primary" else "small")
        self.f = f
        self.h = app.I(pt_h)
        self.w = int(f.measure(text) + 2 * app.P(padx))
        self.r = app.P(radius)
        super().__init__(parent, width=self.w, height=self.h, bg=ec.bg, highlightthickness=0, bd=0, cursor="hand2")
        self.bind("<Button-1>", lambda e: self.enabled and self.cmd())
        self.draw()

    def set_enabled(self, on):
        if on != self.enabled:
            self.enabled = on
            self.draw()

    def draw(self):
        ec = self.ec
        self.delete("all")
        if self.kind == "primary":
            fill, fg = (ec.accent, "#ffffff") if self.enabled else (ec.accent_off, mix(ec.accent_off, "#ffffff", 0.55))
        else:
            fill, fg = ec.btn, ec.btnfg
        self.create_polygon(rr_points(0, 0, self.w - 1, self.h - 1, self.app.corner(self.r)), fill=fill, outline="")
        self.create_text(self.w / 2, self.h / 2, text=self.text, font=self.f, fill=fg)


class RoundField(tk.Canvas):
    """둥근 테두리 입력 칸(맥 TextField .roundedBorder). 안에 Entry 나 Text 를 담는다. 누르면 테두리가 파래진다."""

    def __init__(self, parent, app, ec, make, padx=6, pady=3, radius=5, h_pt=None):
        """h_pt: 맥 실측 칸 높이(pt). 주면 글꼴 줄 간격과 상관없이 그 높이로 맞추고 글자를 가운데 둔다"""
        self.app, self.ec, self.h_pt = app, ec, h_pt
        self.px, self.py, self.r = app.I(padx), app.P(pady), app.P(radius)
        super().__init__(parent, bg=ec.bg, highlightthickness=0, bd=0, height=10)
        self.inner = make(self)
        self.inner.configure(bd=0, relief="flat", highlightthickness=0, bg=ec.field, fg=ec.fg,
                             insertbackground=ec.fg)
        self.win = self.create_window(self.px, self.py, window=self.inner, anchor="nw")
        self.focused = False
        self.inner.bind("<FocusIn>", lambda e: self._focus(True), add="+")
        self.inner.bind("<FocusOut>", lambda e: self._focus(False), add="+")
        self.bind("<Configure>", lambda e: self.draw())
        self.bind("<Button-1>", lambda e: self.inner.focus_set())
        self.fit()

    def fit(self):
        self.inner.update_idletasks()
        ih = self.inner.winfo_reqheight()
        if self.h_pt and not getattr(self, "_py_fixed", False):
            self.py = max(1, (self.app.I(self.h_pt) - ih) / 2)    # 처음 높이(제목 25·메모 2줄 38)에 맞춘 위아래 여백
            self._py_fixed = True
        self.configure(height=int(round(ih + 2 * self.py)))
        self.coords(self.win, self.px, self.py)
        self.draw()

    def _focus(self, on):
        self.focused = on
        self.draw()

    def draw(self):
        w, h = max(self.winfo_width(), 20), int(self.cget("height"))
        self.delete("shape")
        ec = self.ec
        self.create_polygon(rr_points(0.5, 0.5, w - 1.5, h - 1.5, self.app.corner(self.r)), fill=ec.field,
                            outline=ec.accent if self.focused else ec.fieldline, width=2 if self.focused else 1,
                            tags="shape")
        self.tag_lower("shape")
        self.itemconfigure(self.win, width=max(10, w - 2 * self.px), height=max(10, int(round(h - 2 * self.py))))


class CheckBox(tk.Canvas):
    """맥 체크 상자(□마감). 상자 14pt, 둥근 3.5, 켜지면 파랑 + 흰 체크"""

    def __init__(self, parent, app, ec, text, value, on_change):
        self.app, self.ec, self.text, self.value, self.on_change = app, ec, text, value, on_change
        self.f = app.font("small")
        self.box = app.P(14)
        self.h = app.I(21)
        self.w = int(self.box + app.P(5) + self.f.measure(text) + 2)
        super().__init__(parent, width=self.w, height=self.h, bg=ec.bg, highlightthickness=0, bd=0, cursor="hand2")
        self.bind("<Button-1>", lambda e: self.toggle())
        self.draw()

    def toggle(self):
        self.value = not self.value
        self.draw()
        self.on_change()

    def draw(self):
        ec, b = self.ec, self.box
        self.delete("all")
        y0 = (self.h - b) / 2
        if self.value:
            self.create_polygon(rr_points(0, y0, b, y0 + b, self.app.corner(self.app.P(3.5))), fill=ec.accent, outline="")
            u = b / 14
            self.create_line(3.5 * u, y0 + 7.2 * u, 6 * u, y0 + 9.8 * u, 10.6 * u, y0 + 4.4 * u, fill="#ffffff",
                             width=max(1.5, 1.8 * u), capstyle="round", joinstyle="round")
        else:
            self.create_polygon(rr_points(0.5, y0 + 0.5, b - 0.5, y0 + b - 0.5, self.app.corner(self.app.P(3.5))),
                                fill=ec.field, outline=ec.fieldline)
        self.create_text(b + self.app.P(5), self.h / 2, text=self.text, font=self.f, fill=ec.fg, anchor="w")


class Segmented(tk.Canvas):
    """맥 segmented Picker(할 일·하는 중·답 기다림·끝). 칸 폭은 글자에 맞춘다(맥 실측 약 280pt). 높이 24, 둥근 7"""

    def __init__(self, parent, app, ec, options, value, on_change):
        self.app, self.ec, self.options, self.value, self.on_change = app, ec, options, value, on_change
        self.f = app.font("small")
        self.h = app.I(24)
        pad = app.P(20)          # 맥 실측 폭 약 280pt(네 칸)
        self.widths = [self.f.measure(label) + 2 * pad for _, label in options]
        self.w = int(sum(self.widths))
        super().__init__(parent, width=self.w, height=self.h, bg=ec.bg, highlightthickness=0, bd=0, cursor="hand2")
        self.bind("<Button-1>", self._click)
        self.draw()

    def _click(self, e):
        x = 0
        for (k, _), w in zip(self.options, self.widths):
            if x <= e.x < x + w:
                self.set(k)
                self.on_change(k)
                return
            x += w

    def set(self, k):
        self.value = k
        self.draw()

    def draw(self):
        ec, a = self.ec, self.app
        self.delete("all")
        self.create_polygon(rr_points(0, 0, self.w - 1, self.h - 1, a.corner(a.P(7))), fill=ec.btn, outline="")
        x = 0
        for i, ((k, label), w) in enumerate(zip(self.options, self.widths)):
            if k == self.value:
                ins = a.P(2)
                self.create_polygon(rr_points(x + ins, ins, x + w - ins, self.h - 1 - ins, a.corner(a.P(5.5))),
                                    fill=ec.seg_on, outline="")
            elif i and self.options[i - 1][0] != self.value:
                self.create_line(x, self.h * 0.28, x, self.h * 0.72, fill=ec.fieldline)
            self.create_text(x + w / 2, self.h / 2, text=label, font=self.f, fill=ec.fg)
            x += w


class CatPicker(RoundButton):
    """분류 고르기 단추(맥 Picker 메뉴): 「회사 ⌄」를 누르면 분류 목록이 뜬다"""

    def __init__(self, parent, app, ec, cats, value):
        self.cats, self.value = cats, value
        RoundButton.__init__(self, parent, app, ec, self._label(value), self._open, kind="plain", pt_h=24, padx=14)

    @staticmethod
    def _label(v):
        return f"{v}  ⌄"

    def get(self):
        return self.value

    def set(self, v):
        self.value = v
        self.text = self._label(v)
        self.w = int(self.f.measure(self.text) + 2 * self.app.P(14))
        self.configure(width=self.w)
        self.draw()

    def _open(self):
        m = tk.Menu(self, tearoff=0)
        for c_ in self.cats:
            m.add_command(label=("✓ " if c_ == self.value else "    ") + c_, command=lambda v=c_: self.set(v))
        m.tk_popup(self.winfo_rootx(), self.winfo_rooty() + self.winfo_height())


class Editor:
    """그 자리 편집 칸(맥 EditRow 와 같은 칸·같은 순서·같은 높이: 제목 25 · 메모 2~8줄 · 마감 21 · 상태 24 · 분류 24 · 단추 23,
    사이 7). 바뀐 칸만 저장한다."""

    def __init__(self, app, it, cat, key):
        self.app, self.it, self.key, self.placed = app, it, key, False
        a = app
        ec = self.ec = EditColors(app.c, app._dark, key[0] == "urgent")
        self.frame = f = tk.Frame(app.cv, bg=ec.bg)
        gap = a.I(SPEC["edit_gap"])
        # 제목
        self.tf = RoundField(f, a, ec, lambda p: tk.Entry(p, font=a.font("titleRegular")), padx=6, h_pt=25)
        self.title = self.tf.inner
        self.title.insert(0, (it or {}).get("title", ""))
        self.tf.pack(fill="x")
        # 메모(2~8줄)
        self.mf = RoundField(f, a, ec, lambda p: tk.Text(p, font=a.font("memo"), height=2, wrap="word",
                                                         padx=0, pady=0, spacing2=a.I(1.5)), padx=6, h_pt=38)
        self.memo = self.mf.inner
        self.memo.insert("1.0", (it or {}).get("memo") or "")
        self.mf.pack(fill="x", pady=(gap, 0))
        self.memo.bind("<KeyRelease>", lambda e: self._grow(), add="+")
        # 마감: □마감 [12/8] 12/8(화) …… 오늘 내일
        row = tk.Frame(f, bg=ec.bg, height=a.I(21))
        row.pack(fill="x", pady=(gap, 0))
        due = (it or {}).get("due")
        self.cb = CheckBox(row, a, ec, "마감", bool(due), self._due_changed)
        self.cb.pack(side="left")
        self.df = RoundField(row, a, ec, lambda p: tk.Entry(p, font=a.font("small"), width=7), padx=5, radius=4,
                             h_pt=19)
        self.due = self.df.inner
        if due:
            dd = dt.date.fromisoformat(due)
            self.due.insert(0, f"{dd.month}/{dd.day}" if dd.year == dt.date.today().year else due)
        self.due.bind("<KeyRelease>", lambda e: self._due_label(), add="+")
        self.due_lab = tk.Label(row, text="", font=a.font("small"), bg=ec.bg, fg=ec.memo)
        for label, days in (("내일", 1), ("오늘", 0)):
            b = tk.Label(row, text=label, font=a.font("small"), bg=ec.bg, fg=ec.accent, cursor="hand2")
            b.pack(side="right", padx=(a.I(6), 0))
            b.bind("<Button-1>", lambda e, n=days: self._set_due(n))
        self._due_changed()
        # 상태 단추줄
        self.status = (it or {}).get("status", "todo")
        self.seg = Segmented(f, a, ec, [(k, STATUS_LABEL[k]) for k in ("todo", "doing", "waiting", "done")],
                             self.status, self._set_status_value)
        self.seg.pack(anchor="w", pady=(gap, 0))
        # 분류
        crow = tk.Frame(f, bg=ec.bg)
        crow.pack(fill="x", pady=(gap, 0))
        tk.Label(crow, text="분류", font=a.font("small"), bg=ec.bg, fg=ec.memo).pack(side="left")
        cats = a.store.cats()
        cur = (it or {}).get("cat") or cat or (cats or ["기타"])[0]
        if cur not in cats:
            cats = cats + [cur]
        self.cats = cats
        self.cat = CatPicker(crow, a, ec, cats, cur)
        self.cat.pack(side="left", padx=(a.I(6), 0))
        # 단추: 삭제 · (빈칸) · 취소 · 저장
        brow = tk.Frame(f, bg=ec.bg)
        brow.pack(fill="x", pady=(gap, 0))
        if it:
            RoundButton(brow, a, ec, "삭제", self.delete).pack(side="left")
        self.save_btn = RoundButton(brow, a, ec, "저장", self.save, kind="primary")
        self.save_btn.pack(side="right")
        RoundButton(brow, a, ec, "취소", self.cancel).pack(side="right", padx=(0, a.I(8)))
        for w in (self.title, self.due):
            w.bind("<Return>", lambda e: self.save())
        for w in (self.title, self.memo, self.due, f):
            w.bind("<Escape>", lambda e: self.cancel())
        self.title.bind("<KeyRelease>", lambda e: self._can_save(), add="+")
        self._can_save()
        app.root.after(30, self._focus)

    def _focus(self):
        try:
            self.app.root.focus_force()
            self.title.focus_set()
            self.title.icursor("end")
        except tk.TclError:
            pass

    def _grow(self):
        """메모 칸 높이 2~8줄(맥 lineLimit 2...8). 화면에 붙기 전에는 줄바꿈 수를 못 재서 실제 줄 수만 센다"""
        n = int(self.memo.index("end-1c").split(".")[0])
        if self.memo.winfo_ismapped() and self.memo.winfo_width() > 20:
            try:
                d = self.memo.count("1.0", "end", "displaylines")
                n = max(n, d[0] if isinstance(d, tuple) else int(d))
            except (tk.TclError, TypeError, ValueError):
                pass
        n = max(2, min(8, n))
        if int(self.memo.cget("height")) != n:
            self.memo.configure(height=n)
            self.mf.fit()
            if self.placed:
                self.app.root.after_idle(self.app.render)

    def _set_due(self, days):
        d = dt.date.today() + dt.timedelta(days=days)
        if not self.cb.value:
            self.cb.value = True
            self.cb.draw()
        self.due.delete(0, "end")
        self.due.insert(0, f"{d.month}/{d.day}")
        self._due_changed()

    def _due_changed(self):
        """마감을 끄면 날짜 칸을 숨긴다(맥: 체크해야 날짜 고르기가 보임)"""
        on = self.cb.value
        if on:
            if not self.due.get().strip():
                d = dt.date.today()
                self.due.insert(0, f"{d.month}/{d.day}")
            if not self.df.winfo_ismapped():
                self.df.pack(side="left", padx=(self.app.I(6), 0))
                self.due_lab.pack(side="left", padx=(self.app.I(6), 0))
        else:
            self.df.pack_forget()
            self.due_lab.pack_forget()
        self._due_label()

    def _due_label(self):
        if not self.cb.value:
            self.due_lab.configure(text="")
            return
        try:
            v = core.parse_due(self.due.get())
            self.due_lab.configure(text=core.pretty(dt.date.fromisoformat(v)) if v else "", fg=self.ec.memo)
        except (SystemExit, ValueError):
            self.due_lab.configure(text="날짜 형식?", fg=self.app.c["red"])

    def _set_status_value(self, k):
        self.status = k

    def _set_status(self, k):
        self.status = k
        self.seg.set(k)

    def _set_due_flag(self, on):
        self.cb.value = on
        self.cb.draw()
        self._due_changed()

    def _can_save(self):
        ok = bool(self.title.get().strip())
        self.save_btn.set_enabled(ok)
        return ok

    def save(self):
        if not self._can_save():
            return
        a = self.app
        t = self.title.get().strip()
        mv = self.memo.get("1.0", "end").strip()
        dv = None
        if self.cb.value:
            try:
                dv = core.parse_due(self.due.get())
            except SystemExit:
                self.due_lab.configure(text="날짜 형식?", fg=a.c["red"])
                return
        if self.it:   # 바뀐 칸만 쓴다(열었다 그대로 저장하면 파일을 안 건드림)
            dlog(f"편집 저장 {self.it['id']}")
            a.store.set_fields(self.it["id"], title=t, memo=mv, due=dv, status=self.status, cat=self.cat.get())
        else:
            dlog(f"새 항목 저장 {self.cat.get()}")
            a.store.add(self.cat.get(), t, dv, mv, status=self.status)
        a.close_editor(rerender=True)

    def cancel(self):
        dlog("편집 취소")
        self.app.close_editor(rerender=True)

    def delete(self):
        self.app.store.delete(self.it["id"])
        self.app.close_editor(rerender=True)

    def restyle(self):
        pass   # 색이 바뀌면 칸을 닫았다 다시 열면 새 색(쓰는 중인 글은 그대로 두려고 여기서는 안 바꾼다)

    def close(self):
        try:
            self.frame.destroy()
        except tk.TclError:
            pass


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
    """윈도우 PC에서 돌린다(맥에서 Tk 창 시험은 커서를 뺏어 하지 않는다). CLTODO_DATA 로 시험용 파일 필수.
    CLTODO_SHOT_WAIT=초 를 주면 끝에 그 모드로 잠깐 띄워 두고 GEOM x,y,w,h 를 찍는다(화면 캡처용)."""
    if not os.environ.get("CLTODO_DATA"):
        print("CLTODO_DATA 로 시험용 파일을 지정해야 해요(진짜 데이터 보호)")
        return 2
    app = App(selftest=True)
    out, ok = [], True
    r = app.root

    def check(name, cond):
        nonlocal ok
        ok = ok and bool(cond)
        out.append(f"  {'✓' if cond else '✗'} {name}")

    def near(v, target, tol=0.12):
        return abs(v - target) <= max(3, target * tol)
    st = app.store
    out.append(f"    DPI 배율 {app.k:.2f}, 아이콘 글꼴 {app.iconfont or '없음(도형으로 그림)'}")
    if WIN:
        check("아이콘 글꼴 있음(Segoe Fluent Icons 또는 MDL2)", app.iconfont)
    n0 = len(st.open_items())
    st.add(st.cats()[0], "시험 항목", dt.date.today().isoformat(), "메모")
    it = next(i for i in st.data["items"] if i["title"] == "시험 항목")
    check("추가", len(st.open_items()) == n0 + 1)
    check("오늘 마감 → 급한 일에 뜸", any(i["id"] == it["id"] for i in st.urgent()))
    with core.locked():
        d = core.load()
        next(i for i in d["items"] if i["id"] == it["id"])["memo"] = "바깥에서 고침"
        core.save(d)
    st.set_fields(it["id"], title="시험 항목 2")
    cur = next(i for i in core.load()["items"] if i["id"] == it["id"])
    check("바깥 수정 + 위젯 수정 둘 다 남음", cur["memo"] == "바깥에서 고침" and cur["title"] == "시험 항목 2")

    # 맥 실측과 크기 비교(100% 배율 pt × DPI): 머리줄 39, 바 35, 분류 띠 30
    app.set_mode("full")
    r.update()
    hh = app.hc.winfo_height()
    check(f"머리줄 높이 {hh}px ≈ 맥 39pt×{app.k:.2f}", near(hh, 39 * app.k))
    bands = [app.cv.bbox(i) for i in app.cv.find_all() if app.cv.type(i) == "polygon"
             and app.cv.itemcget(i, "fill") == app.c["section"]]
    if bands:
        bh = bands[0][3] - bands[0][1]
        check(f"분류 띠 높이 {bh}px ≈ 맥 30pt", near(bh, 30 * app.k))
    app.set_mode("mini")
    r.update()
    check(f"바 높이 {r.winfo_height()}px ≈ 맥 35pt", near(r.winfo_height(), 35 * app.k + 2))
    app.set_mode("compact")
    r.update()
    out.append(f"    접힘 높이 {r.winfo_height()}px (맥 예시 데이터 224pt — 데이터가 달라 참고만)")
    # 캐릭터 ↔ 펼침
    app.set_mode("pet")
    r.update()
    app.draw_pet(0.6)
    pg = app.geo()
    check(f"캐릭터 모드: 창이 정사각형으로 줄어듦 {pg[2]}x{pg[3]}", abs(pg[2] - app.I(SPEC["pet"])) <= 2
          and len(app.pet.find_all()) > 5)
    if PETWIN:
        check("캐릭터는 따로 띄운 창 · 목록 창은 숨김", app.petwin is not None and app.root.state() == "withdrawn"
              and app.petwin.state() != "withdrawn")
    if WIN:
        check("캐릭터 창 뒤가 투명(투명색 지정됨)", app.petwin.attributes("-transparentcolor") not in ("", None))
    app._pet_down(type("E", (), {"x_root": 10, "y_root": 10})())
    app._pet_up(None)
    r.update()
    check("캐릭터 누르면 전체로 펼쳐짐", app.mode == "full" and app.geo()[2] >= app.I(SPEC["min_w"])
          and (not PETWIN or (app.root.state() != "withdrawn" and app.petwin.state() == "withdrawn")))
    # 바 → 펴면 들어오기 전 모드(접힘)로
    app.set_mode("compact")
    app.set_mode("mini")
    app.set_mode(app.base)
    r.update()
    check("접힘 → 바 → 바 펴기 = 접힘으로 돌아옴", app.mode == "compact")
    # 접힘에서 아래로 끌었다 놓으면 내용 높이로
    h0 = r.winfo_height()
    app._resize_start(type("E", (), {"x_root": 0, "y_root": 0})(), "s")
    app._resize(type("E", (), {"x_root": 0, "y_root": 300})())
    app._resize_end()
    r.update()
    check(f"접힘에서 끌었다 놓으면 내용 높이로({h0}→{r.winfo_height()})", abs(r.winfo_height() - h0) <= 4)
    # 바를 여러 번 오가도 길어지지 않음
    hs = []
    for _ in range(5):
        app.set_mode("full")
        app.set_mode("mini")
        r.update()
        hs.append(r.winfo_height())
    check(f"전체↔바 5번: 바 높이 늘 같음 {hs}", len(set(hs)) == 1)
    # 왼쪽 가장자리로 줄이면 오른쪽 변 그대로
    app.set_mode("full")
    r.update()
    right0 = r.winfo_x() + r.winfo_width()
    app._resize_start(type("E", (), {"x_root": 0, "y_root": 0})(), "w")
    app._resize(type("E", (), {"x_root": 30, "y_root": 0})())
    app._resize_end()
    r.update()
    check("왼쪽 가장자리로 줄여도 오른쪽 변 그대로", abs(r.winfo_x() + r.winfo_width() - right0) <= 2)
    gx, gy, gw, gh = app.geo()
    zones = [app.edge_at(gx + 2, gy + gh // 2), app.edge_at(gx + gw - 2, gy + gh // 2), app.edge_at(gx + gw // 2, gy + gh - 2),
             app.edge_at(gx + 3, gy + gh - 2), app.edge_at(gx + gw - 3, gy + gh - 2), app.edge_at(gx + gw // 2, gy + gh // 2),
             app.edge_at(gx + gw // 2, gy + 2)]
    check(f"가장자리 구역(왼·오른·아래·아래 모서리 2, 가운데·위는 없음) {zones}",
          zones == ["w", "e", "s", "sw", "se", None, None])
    # 새 항목 상태 같이 저장, project 칸 유지
    nid = st.add(st.cats()[0], "시험 하는중", None, "", status="doing")
    check("새 항목 상태 같이 저장", next(i for i in core.load()["items"] if i["id"] == nid)["status"] == "doing")
    with core.locked():
        d = core.load()
        next(i for i in d["items"] if i["id"] == nid)["project"] = "시험프로젝트"
        core.save(d)
    st.reload(force=True)
    st.set_fields(nid, title="시험 하는중 2")
    check("위젯이 고쳐도 project 칸 남음", next(i for i in core.load()["items"] if i["id"] == nid).get("project") == "시험프로젝트")
    app.render()
    r.update()
    texts = [app.cv.itemcget(i, "text") for i in app.cv.find_all() if app.cv.type(i) == "text"]
    check("@프로젝트 칩이 그려짐", "@시험프로젝트" in texts)
    st.delete(nid)
    # 그 자리 편집: 열고 → 제목 바꾸고 저장 → 바뀐 칸만
    app.set_mode("full")
    app.start_edit(it["cat"], next(i for i in st.data["items"] if i["id"] == it["id"]))
    r.update()
    ed = app.editor
    check("항목 누르면 그 자리 편집 칸이 열림", ed is not None and ed.placed)
    ed.title.delete(0, "end")
    ed.title.insert(0, "시험 항목 3")
    ed.save()
    r.update()
    cur = next(i for i in core.load()["items"] if i["id"] == it["id"])
    check("편집 저장: 제목만 바뀌고 메모 그대로", cur["title"] == "시험 항목 3" and cur["memo"] == "바깥에서 고침")
    check("저장하면 편집 칸 닫힘", app.editor is None)
    app.start_new(st.cats()[0])
    r.update()
    app.editor.title.insert(0, "그 자리에서 새로")
    app.editor._set_status("waiting")
    app.editor._set_due(1)
    app.editor.save()
    new = next((i for i in core.load()["items"] if i["title"] == "그 자리에서 새로"), None)
    check("＋ 로 새 항목: 상태·마감 같이", new and new["status"] == "waiting"
          and new["due"] == (dt.date.today() + dt.timedelta(days=1)).isoformat())
    if new:
        st.delete(new["id"])
    st.set_fields(it["id"], status="done")
    check("끝냄 → done_at 기록", next(i for i in core.load()["items"] if i["id"] == it["id"])["done_at"])
    st.delete(it["id"])
    check("삭제", all(i["id"] != it["id"] for i in core.load()["items"]))
    # 모양: 네모(개발자 도구) ↔ 둥글게
    app.set_mode("full")
    app.set_style("square")
    r.update()
    polys = [len(app.cv.coords(i)) for i in app.cv.find_all() if app.cv.type(i) == "polygon"]
    check("네모 모양: 띠·칩이 꼭짓점 4개 네모", polys and all(n == 8 for n in polys))
    app.set_style("round")
    r.update()
    polys = [len(app.cv.coords(i)) for i in app.cv.find_all() if app.cv.type(i) == "polygon"]
    check("둥글게: 모서리가 원호(꼭짓점 많음)", polys and min(polys) > 8)
    # 글자 배율: 창 폭이 같은 비율로
    w0 = r.winfo_width()
    app.set_scale(1.15)
    r.update()
    check(f"글자 1.15배 → 폭 {w0}→{r.winfo_width()}", near(r.winfo_width(), w0 * 1.15, 0.03))
    app.set_scale(1.0)
    shot = os.environ.get("CLTODO_SHOT_WAIT")
    if shot:   # 화면 확인용: 잠깐 띄워 둔다(CLTODO_SHOT_STYLE=square 면 네모, CLTODO_SHOT_MODE=pet 이면 캐릭터)
        app.set_style(os.environ.get("CLTODO_SHOT_STYLE", "round"))
        app.set_mode(os.environ.get("CLTODO_SHOT_MODE", "full"))
        r.update()
        app.set_geo(x=app.I(160), y=app.I(160))      # 캐릭터 둘레까지 찍을 수 있게 화면 가장자리에서 띄운다
        w_ = app.win()                                  # 캐릭터면 따로 띄운 캐릭터 창
        w_.update()
        if app.mode == "pet":
            app.draw_pet(0.6)
            w_.update()
        print(f"GEOM {w_.winfo_rootx()},{w_.winfo_rooty()},{w_.winfo_width()},{w_.winfo_height()}", flush=True)
        r.after(int(float(shot) * 1000), r.destroy)
        r.mainloop()
    else:
        r.destroy()
    print("selftest:\n" + "\n".join(out))
    return 0 if ok else 1


def demo():
    """시연: 예시 데이터로 스크롤·편집 칸·접기·바·캐릭터 움직임을 차례로 보여 준다(영상 찍기용, 약 22초).
    시작하면 「REGION x,y,w,h」(찍을 화면 영역)를 찍고, 끝나면 「DONE」. CLTODO_DATA 필수(진짜 데이터 보호)."""
    if not os.environ.get("CLTODO_DATA"):
        print("CLTODO_DATA 로 시험용 파일을 지정해야 해요(진짜 데이터 보호)")
        return 2
    app = App(selftest=True, demo=True)
    app.ui["style"] = os.environ.get("CLTODO_DEMO_STYLE", "round")    # 네모(개발자 도구) 모양으로도 찍을 수 있게
    r = app.root
    W, H = app.I(SPEC["default_w"]), app.I(640)
    app.set_geo(40, 60, W, H)
    app.full_h = H
    r.update()
    app.render()
    r.update()
    print(f"REGION {r.winfo_rootx() - 1},{r.winfo_rooty() - 1},{W + 2},{H + 2}", flush=True)
    cats = app.store.cats()
    first = (app.store.urgent() or app.store.open_items() or [None])[0]
    wheel = lambda d: app._wheel(type("E", (), {"widget": app.cv, "delta": d})())   # noqa: E731

    def typing(text, i=0, base=None):
        """한 글자씩 덧붙여 친다(원래 제목 뒤에)"""
        if not app.editor:
            return
        if base is None:
            base = app.editor.title.get()
        if i <= len(text):
            app.editor.title.delete(0, "end")
            app.editor.title.insert(0, base + text[:i])
            app.editor._can_save()
            r.after(90, lambda: typing(text, i + 1, base))
    steps = [
        (1.5, lambda: wheel(-120)), (1.8, lambda: wheel(-120)), (2.1, lambda: wheel(-240)),
        (3.6, lambda: wheel(480)),
        (5.0, lambda: first and app.start_edit("urgent", first)),
        (5.6, lambda: typing(" — 오늘 저녁까지")),
        (9.2, lambda: app.close_editor(rerender=True)),
        (9.8, lambda: cats and app.start_new(cats[0])),
        (10.4, lambda: typing("새로 추가하는 할일")),
        (12.6, lambda: app.close_editor(rerender=True)),
        (13.2, lambda: cats and app.toggle_cat(cats[0])),
        (14.0, lambda: cats and app.toggle_cat(cats[0])),
        (15.0, lambda: app.set_mode("compact")),
        (16.5, lambda: app.set_mode("mini")),
        (18.0, lambda: app.set_mode("full")),
        (19.2, lambda: app.set_mode("pet")),
        (21.5, lambda: app.set_mode("full")),
        (23.5, lambda: (print("DONE", flush=True), r.destroy())),
    ]
    for t, fn in steps:
        r.after(int(t * 1000), fn)
    r.mainloop()
    return 0


def main():
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    if "--demo" in sys.argv:
        sys.exit(demo())
    if "--keepalive" in sys.argv:
        sys.exit(keepalive())
    if not take_instance_lock():
        try:   # 이미 떠 있음 → 그쪽에 「앞으로 나와」 신호만 남기고 끝낸다
            with open(SHOW_FILE, "w", encoding="utf-8") as f:
                f.write(str(time.time()))
        except OSError:
            pass
        return
    # 꺼진 이유를 남긴다: 파이썬 오류는 debug.log 에 traceback, 파이썬 밖(Tk 등)에서 죽으면 faulthandler 가 crash.log 에 스택을.
    # crash.log 를 따로 두는 건 열어 둔 채로는 윈도우에서 debug.log 를 1MB 때 지울 수 없어서
    try:
        import faulthandler
        crash = os.path.join(core.SUPPORT, "crash.log")
        if os.path.exists(crash) and os.path.getsize(crash) > 200_000:
            os.remove(crash)
        _fault_log = open(crash, "a", encoding="utf-8")
        _fault_log.write(dt.datetime.now().strftime("%m-%d %H:%M:%S") + f" 켜짐 pid={os.getpid()}\n")
        _fault_log.flush()
        faulthandler.enable(file=_fault_log)
    except Exception:
        pass
    sys.excepthook = lambda t, v, tb: dlog_exc("시작·종료", t, v, tb)
    dlog(f"켜짐 pid={os.getpid()}")
    app = App()
    # Tk 콜백 오류는 위젯을 죽이지 않지만(기본 동작 그대로) 흔적은 남긴다
    app.root.report_callback_exception = lambda t, v, tb: dlog_exc("화면 처리", t, v, tb)
    app.root.mainloop()


if __name__ == "__main__":
    main()
