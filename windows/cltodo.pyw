#!/usr/bin/env python3
"""클투두 — 화면 위에 늘 떠 있는 작은 할일 창 (윈도우·리눅스용, Tkinter).

맥용 앱(Sources/main.swift)과 같은 데이터 파일(todos.json)을 쓴다. 파이썬만 있으면 돌고 따로 깔 것이 없다.
데이터는 1초마다 다시 읽고, 고칠 때는 todo.py 와 같은 잠금을 잡고 「다시 읽기 → 그 항목만 고치기 → 한 번에 쓰기」.

  pythonw cltodo.pyw              켜기
  pythonw cltodo.pyw --keepalive  지킴이로 켜기(시작프로그램·시작 메뉴 바로 가기): 비정상으로 꺼지면 다시 켠다(윈도우)
  python  cltodo.pyw --make-icon 경로.ico   바로 가기용 앱 아이콘만 쓰고 끝(설치 스크립트용, 창 없음)
  python  cltodo.pyw --selftest   시험(시험용 데이터에서만: CLTODO_DATA 지정 필요)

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
CRASH_LOG = os.path.join(core.SUPPORT, "crash.log")     # faulthandler 스택 + 지킴이의 「끝남」 줄
STDERR_LOG = os.path.join(core.SUPPORT, "stderr.log")   # 지킴이가 띄운 위젯이 stderr 로 낸 것(파이썬 치명 오류 글 등)
APP_ICON_FG = "#d97757"   # --make-icon(바로 가기 아이콘) 색: 밝은·어두운 시작 메뉴 둘 다에서 보이게 캐릭터 색


def start_menu_dir(*parts):
    """%APPDATA%\\Microsoft\\Windows\\Start Menu\\Programs 아래"""
    return os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Windows\Start Menu\Programs", *parts)


def startup_link():
    return start_menu_dir("Startup", "클투두.lnk")


def start_menu_link():
    """설치 스크립트가 만드는 시작 메뉴 「클투두」(꺼지거나 숨긴 위젯을 다시 여는 곳)"""
    return start_menu_dir("클투두.lnk")


# 작업 관리자 「시작 앱」·설정 > 앱 > 시작에서 끄면 윈도우는 바로 가기를 그대로 두고 여기에 「꺼짐」을 적는다
STARTUP_APPROVED = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\StartupFolder"


def startup_approved_value():
    """그 기록(바이트). 없으면 None(= 켜짐). 읽기만 한다."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, STARTUP_APPROVED) as k:
            v = winreg.QueryValueEx(k, os.path.basename(startup_link()))[0]
        return bytes(v) if isinstance(v, (bytes, bytearray)) else None
    except (OSError, ImportError):
        return None


def startup_disabled(v):
    """기록의 첫 바이트가 홀수(03·07…)면 꺼 둔 것. 짝수(02·06…)거나 기록이 없으면 켜짐"""
    return bool(v) and v[0] % 2 == 1


def startup_state():
    """로그인 때 자동 실행: "on" · "off"(바로 가기 없음) · "disabled"(바로 가기는 있는데 작업 관리자 등에서 꺼 둠)"""
    if not WIN or not os.path.exists(startup_link()):
        return "off"
    return "disabled" if startup_disabled(startup_approved_value()) else "on"


def startup_on():
    return startup_state() == "on"


def startup_label(state):
    return "로그인 때 자동 실행" + (" (작업 관리자에서 꺼짐)" if state == "disabled" else "")


def clear_startup_approved():
    """작업 관리자에서 꺼 둔 기록을 지운다 — 사용자가 메뉴로 직접 켤 때만(맥 turnOn 의 launchctl enable 과 같은 구실)"""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, STARTUP_APPROVED, 0, winreg.KEY_SET_VALUE) as k:
            winreg.DeleteValue(k, os.path.basename(startup_link()))
    except OSError:
        pass


def pythonw():
    """창 없는 파이썬(pythonw.exe)이 있으면 그것, 없으면 지금 파이썬"""
    pyw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    return pyw if os.path.exists(pyw) else sys.executable


def write_shortcut(lnk, target, args="", workdir="", desc="", icon=None):
    """바로 가기(.lnk)를 쓴다. IShellLinkW 를 ctypes 로 직접 불러서 한글·「—」 같은 글자도 그대로 남는다
    (WScript.Shell 은 ANSI 코드 페이지를 거쳐 「—」가 「?」로 바뀌고, 코드 페이지 밖 글자가 든 경로에선 아예 실패한다)."""
    import ctypes
    from ctypes import wintypes as W
    ole32 = ctypes.oledll.ole32          # HRESULT 가 실패면 OSError 로 올라온다

    class GUID(ctypes.Structure):
        _fields_ = [("d1", ctypes.c_uint32), ("d2", ctypes.c_uint16), ("d3", ctypes.c_uint16),
                    ("d4", ctypes.c_ubyte * 8)]

    def guid(s):
        g = GUID()
        ole32.CLSIDFromString(s, ctypes.byref(g))
        return g

    def vtbl(obj, i):
        return ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents[i]

    def call(obj, i, types, *args):   # COM 메서드: vtable 의 i 번째(0~2 는 IUnknown)
        return ctypes.WINFUNCTYPE(ctypes.HRESULT, ctypes.c_void_p, *types)(vtbl(obj, i))(obj, *args)

    try:
        ole32.CoInitializeEx(None, 0x2)   # COINIT_APARTMENTTHREADED. 이미 됐으면 S_FALSE(그래도 짝 맞춰 푼다)
        uninit = True
    except OSError:
        uninit = False                    # 다른 방식으로 이미 초기화됨 — 그대로 쓴다
    link, pf = ctypes.c_void_p(), ctypes.c_void_p()
    try:
        ole32.CoCreateInstance(ctypes.byref(guid("{00021401-0000-0000-C000-000000000046}")), None, 1,   # ShellLink
                               ctypes.byref(guid("{000214F9-0000-0000-C000-000000000046}")),            # IShellLinkW
                               ctypes.byref(link))
        call(link, 20, (W.LPCWSTR,), target)                       # SetPath
        call(link, 11, (W.LPCWSTR,), args)                         # SetArguments
        call(link, 9, (W.LPCWSTR,), workdir)                       # SetWorkingDirectory
        call(link, 7, (W.LPCWSTR,), desc)                          # SetDescription
        if icon:
            call(link, 17, (W.LPCWSTR, ctypes.c_int), icon, 0)     # SetIconLocation
        iid_pf = guid("{0000010B-0000-0000-C000-000000000046}")   # IPersistFile
        call(link, 0, (ctypes.POINTER(GUID), ctypes.POINTER(ctypes.c_void_p)), ctypes.byref(iid_pf), ctypes.byref(pf))
        call(pf, 6, (W.LPCWSTR, W.BOOL), lnk, True)                # IPersistFile::Save
    finally:
        for o in (pf, link):
            if o.value:
                ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(vtbl(o, 2))(o)   # Release
        if uninit:
            ctypes.windll.ole32.CoUninitialize()


def set_startup(on):
    """시작프로그램 바로 가기를 만들거나 지운다(install.ps1 이 만드는 것과 같은 것: 지킴이 --keepalive 로 켬).
    켤 때는 작업 관리자에서 꺼 둔 기록도 지운다(사용자가 메뉴로 직접 켠 것이므로)."""
    if not WIN:
        return False
    lnk = startup_link()
    try:
        if not on:
            if os.path.exists(lnk):
                os.remove(lnk)
            return True
        me = os.path.abspath(__file__)
        ico = os.path.join(HERE, "cltodo.ico")      # 설치 스크립트가 --make-icon 으로 만들어 둔 것
        os.makedirs(os.path.dirname(lnk), exist_ok=True)
        write_shortcut(lnk, pythonw(), f'"{me}" --keepalive', HERE, "클투두 — 떠 있는 할일 창",
                       ico if os.path.exists(ico) else None)
        clear_startup_approved()
        return os.path.exists(lnk)
    except Exception as ex:
        dlog(f"자동 실행 바꾸기 실패: {ex!r}")
        return False


def installed_copy(here=None, env=None):
    """설치본(%APPDATA%\\ClTodo\\bin)에서 시험용 환경 변수(CLTODO_HOME·CLTODO_DATA) 없이 도는지.
    「업데이트」는 이때만 — 저장소 사본·시험 인스턴스에서 누르면 get.ps1 이 진짜 설치본을 덮고 사용자의 위젯·지킴이를 껐다(12/10 검토).
    here·env 는 시험용(기본: 이 파일 폴더·지금 환경 변수)"""
    here = HERE if here is None else here
    env = os.environ if env is None else env
    if not WIN or env.get("CLTODO_HOME") or env.get("CLTODO_DATA") or not env.get("APPDATA"):
        return False
    want = os.path.join(env["APPDATA"], "ClTodo", "bin")

    def norm(p):          # 대소문자·끝 \·짧은 이름(ADMINI~1)·연결(junction)이 달라도 같은 곳이면 같게
        try:
            return os.path.normcase(os.path.realpath(p))
        except (OSError, ValueError):
            return os.path.normcase(os.path.abspath(p))
    return norm(here) == norm(want)


def update_script(here=None, env=None):
    """메뉴 「업데이트」가 부를 get.ps1(설치본 bin 에 있음). 설치본이 아니거나(저장소 사본·시험) 파일이 없으면 None"""
    here = HERE if here is None else here
    p = os.path.join(here, "get.ps1")
    return p if installed_copy(here, env) and os.path.exists(p) else None


UPDATE_MARKS = ("업데이트 실패", "업데이트(메뉴): 버전", "이미 설치·업데이트 중")   # get.ps1·install.ps1 이 debug.log 에 남기는 결과 줄
UPDATE_OWN = ("알림: ", "업데이트 시작:", "업데이트 띄움", "업데이트 지켜보기")     # 위젯 자신이 남기는 줄(결과로 보지 않음)
# 「업데이트(메뉴): 버전 …」 줄 가운데 실패인 것: 새 버전이 안 켜져 되돌림(·되돌리려 했지만 못 함) · 끝에 「— 문제: …」
UPDATE_BAD = ("되돌림", "되돌리", "안 켜져서", "— 문제:")


def debug_log_size():
    """debug.log 의 지금 크기(없으면 0) — 그 뒤에 붙는 줄만 보려고"""
    try:
        return os.path.getsize(DEBUG_LOG)
    except OSError:
        return 0


def update_result_line(pos, marks=UPDATE_MARKS):
    """debug.log 의 pos 바이트 뒤에 get.ps1·install.ps1 이 남긴 업데이트 결과 줄 중 마지막 것(앞 시각은 뺀 글). 없으면 None.
    위젯 자신이 남긴 줄(「알림: …」 등)은 뺀다. 그사이 debug.log 가 커서 debug.log.1 로 넘어갔으면(지금 크기가 pos 보다 작음)
    그 파일의 pos 뒤와 새 파일 전체를 본다"""
    chunks = []
    size = debug_log_size()
    for path, start in ((DEBUG_LOG + ".1", pos), (DEBUG_LOG, 0)) if size < pos else ((DEBUG_LOG, pos),):
        try:
            with open(path, "rb") as f:
                end = f.seek(0, os.SEEK_END)
                at = max(0, start, end - 64000)
                f.seek(at)
                raw = f.read()
        except OSError:
            continue
        if at > start:                                  # 중간에서 잘랐으면 반쪽 첫 줄은 버린다
            raw = raw.split(b"\n", 1)[-1]
        chunks.append(raw.decode("utf-8", "replace"))
    found = None
    for line in "\n".join(chunks).splitlines():
        parts = line.split(" ", 2)                      # 「MM-dd HH:mm:ss.fff 글」
        msg = (parts[2] if len(parts) == 3 else line).strip()
        if any(k in msg for k in marks) and not msg.startswith(UPDATE_OWN):
            found = msg
    return found


def update_outcome(msg, alive=False):
    """업데이트 결과 줄 → (머리줄 알림 글, 빨간색?) 또는 None. 실패·되돌림이면 「업데이트 실패: …」.
    alive: 「업데이트」를 누른 위젯이 아직 살아 있음(설치가 위젯을 못 껐음 — 새 판은 다시 켜야 보임)"""
    if not msg:
        return None
    if "업데이트 실패" in msg:
        return msg[msg.index("업데이트 실패"):][:200], True
    if "이미 설치·업데이트 중" in msg:
        return ("업데이트 실패: " + msg)[:200], True
    if "업데이트(메뉴): 버전" in msg:
        rest = msg.split("업데이트(메뉴): ", 1)[1]
        if any(k in rest for k in UPDATE_BAD):
            return ("업데이트 실패: " + rest)[:200], True
        return ("업데이트했어요: " + rest + (" — 다시 켜면 새 버전이에요" if alive else ""))[:200], False
    return None


_K32 = None


def _k32():
    """프로세스 핸들을 다룰 윈도우 함수(형은 한 번만 정한다. 따로 불러 다른 코드의 ctypes.windll 에 번지지 않게)"""
    global _K32
    if _K32 is None:
        import ctypes
        from ctypes import wintypes as W
        k = ctypes.WinDLL("kernel32")
        k.OpenProcess.argtypes = [W.DWORD, W.BOOL, W.DWORD]
        k.OpenProcess.restype = W.HANDLE
        k.WaitForSingleObject.argtypes = [W.HANDLE, W.DWORD]
        k.WaitForSingleObject.restype = W.DWORD
        k.GetExitCodeProcess.argtypes = [W.HANDLE, ctypes.POINTER(W.DWORD)]
        k.GetExitCodeProcess.restype = W.BOOL
        k.CloseHandle.argtypes = [W.HANDLE]
        k.CloseHandle.restype = W.BOOL
        _K32 = (ctypes, W, k)
    return _K32


def open_process(pid):
    """끝났는지 볼 수 있게 프로세스 핸들을 잡는다(띄운 직후 — pid 가 다른 프로세스에 다시 쓰이기 전에). 못 잡으면 None"""
    if not WIN or not pid:
        return None
    try:
        return _k32()[2].OpenProcess(0x00100000 | 0x1000, False, int(pid)) or None   # SYNCHRONIZE | QUERY_LIMITED_INFORMATION
    except Exception:
        return None


def process_exit_code(h):
    """핸들의 프로세스가 끝났으면 종료 코드, 아직 돌면(또는 모르면) None"""
    ct, W, k = _k32()
    if k.WaitForSingleObject(h, 0) != 0:          # WAIT_OBJECT_0 이 아니면 아직 돈다
        return None
    code = W.DWORD()
    return code.value if k.GetExitCodeProcess(h, ct.byref(code)) else None


def close_handle(h):
    try:
        _k32()[2].CloseHandle(h)
    except Exception:
        pass


def app_version():
    """설치 스크립트가 version.txt 에 적어 둔 버전 한 줄(예: 「2026-12-10 1a2b3c4」). 없으면 None"""
    try:
        with open(os.path.join(HERE, "version.txt"), "rb") as f:
            raw = f.read(400)
    except OSError:
        return None
    text = raw.decode("utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig", "replace").strip()
    if not text:
        return None
    return text.splitlines()[0].strip()[:60] or None


def user_notification_state():
    """윈도우 알림 상태(SHQueryUserNotificationState): 5 = 보통(알림 받음), 2 = 전체 화면 앱(작업 표시줄이 없거나 답이 없어도 2),
    3 = D3D 전체 화면, 4 = 발표 설정, 6 = 첫 로그인 뒤 조용한 시간(QUNS_QUIET_TIME), 7 = 스토어 앱, 1 = 화면 잠김 등. 모르면 0.
    탐색기 작업 표시줄에 보내는 동기 메시지라 탐색기가 바쁘면 최대 7초 멈춘다 — 자주 부르지 말 것(전체 화면 확인은
    fullscreen_app_beside 가 앞 창이 정말 모니터를 다 덮는 전체 화면 모양일 때만 부른다 — 제목 줄 있는 최대화 창은 빼고)"""
    if not WIN:
        return 0
    try:
        import ctypes
        st = ctypes.c_int(0)
        if ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(st)) == 0:
            return st.value
    except Exception:
        pass
    return 0


def tray_promoted():
    """(윈도우 11) 사용자가 클투두 알림 영역 아이콘을 ^ 밖(작업 표시줄)으로 꺼내 뒀는지. 레지스트리를 읽기만 한다."""
    if not WIN:
        return False
    try:
        import winreg
        exe = os.path.normcase(os.path.abspath(sys.executable))
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Control Panel\NotifyIconSettings") as root:
            for i in range(500):
                try:
                    name = winreg.EnumKey(root, i)
                except OSError:
                    break
                try:
                    with winreg.OpenKey(root, name) as k:
                        path = os.path.normcase(str(winreg.QueryValueEx(k, "ExecutablePath")[0]))
                        if path != exe and not (path.startswith("{") and exe.endswith(path.split("}", 1)[-1])):
                            continue
                        try:
                            if winreg.QueryValueEx(k, "UID")[0] != 1:
                                continue
                        except OSError:
                            pass
                        try:
                            return winreg.QueryValueEx(k, "IsPromoted")[0] == 1
                        except OSError:
                            return False
                except OSError:
                    continue
    except Exception:
        pass
    return False


_log_on = True


def rotate_log(path, limit):
    """path 가 limit 바이트를 넘으면 path.1 로 이름을 바꾼다(앞 판 하나는 남김 — 지우면 원인 흔적이 같이 사라졌다).
    다른 프로그램이 열고 있어 못 바꾸면 그대로 둔다(그래도 이어 쓴다). 바꿨으면 True"""
    try:
        if os.path.getsize(path) <= limit:
            return False
        os.replace(path, path + ".1")
        return True
    except OSError:
        return False


def dlog(msg):
    """창 크기·모드 기록(맥 debug.log 와 같은 자리·같은 형식). 1MB 넘으면 debug.log.1 로 넘기고 새로(윈도우만 — 맥은 지움).
    시험 때는 안 씀."""
    if not _log_on:
        return
    rotate_log(DEBUG_LOG, 1_000_000)
    try:
        with open(DEBUG_LOG, "a", encoding="utf-8") as f:
            f.write(dt.datetime.now().strftime("%m-%d %H:%M:%S.%f")[:-3] + " " + msg + "\n")
    except OSError:
        pass


def dlog_exc(where, etype, value, tb):
    """잡히지 않은 오류를 debug.log 에 남긴다. pythonw 는 stderr 가 없어 그냥 두면 흔적 없이 사라진다(12/8 실제로 그랬음)."""
    import traceback
    dlog(f"오류({where}): " + "".join(traceback.format_exception(etype, value, tb)).rstrip())


def install_log_hooks(where):
    """잡히지 않은 오류(excepthook)와, ctypes 콜백처럼 파이썬이 「놓친」 오류(unraisablehook)를 debug.log 에 남긴다"""
    sys.excepthook = lambda t, v, tb: dlog_exc(where, t, v, tb)

    def unraisable(u):
        try:
            what = f"{u.err_msg or '놓친 오류'}: {u.object!r}"[:200]
        except Exception:
            what = "놓친 오류"
        dlog_exc(f"{where} · {what}", u.exc_type, u.exc_value, u.exc_traceback)
    sys.unraisablehook = unraisable


# ---- 지킴이(--keepalive, 윈도우) 도우미
EXIT_NAMES = {   # 윈도우 종료 코드는 16진수로 봐야 뜻을 찾을 수 있다
    0xC0000005: "충돌·접근 위반", 0xC0000409: "충돌·버퍼 검사(fast fail)", 0xC00000FD: "충돌·스택 넘침",
    0x40010004: "로그오프·종료로 끝남", 0xC000013A: "Ctrl+C·콘솔 닫힘", 0xFFFFFFFF: "강제 종료",
    1: "파이썬 오류 또는 강제 종료", 3: "abort(파이썬 치명 오류)",
}


def exit_name(code):
    """종료 코드를 「0xC0000005(충돌·접근 위반)」처럼"""
    c = (code or 0) & 0xFFFFFFFF
    return f"0x{c:08X}" + (f"({EXIT_NAMES[c]})" if c in EXIT_NAMES else "")


def shutting_down():
    """윈도우가 로그오프·종료·다시 시작하는 중이면 True(SM_SHUTTINGDOWN)"""
    if not WIN:
        return False
    try:
        import ctypes
        return bool(ctypes.windll.user32.GetSystemMetrics(0x2000))
    except Exception:
        return False


def in_job():
    """이 프로세스가 job 객체 안에 있는지. Claude 앱이 띄우면 앱의 job 안이라 앱이 업데이트로 꺼질 때 같이 꺼진다(12/8 원인)."""
    if not WIN:
        return False
    try:
        import ctypes
        from ctypes import wintypes as W
        k32 = ctypes.windll.kernel32
        k32.GetCurrentProcess.restype = W.HANDLE
        k32.IsProcessInJob.argtypes = [W.HANDLE, W.HANDLE, ctypes.POINTER(W.BOOL)]
        res = W.BOOL()
        return bool(k32.IsProcessInJob(k32.GetCurrentProcess(), None, ctypes.byref(res)) and res.value)
    except Exception:
        return False


def spawn_outside_job(cmdline, cwd=None, hide=False):
    """명령을 WMI(Win32_Process.Create)로 띄운다. 부모가 WmiPrvSE 라 Claude 앱 등의 job 밖에서 돈다
    (job 안에서 띄우면 그 앱이 꺼질 때 같이 꺼지고, CREATE_BREAKAWAY_FROM_JOB 은 거부된다 — 12/10 확인).
    환경 변수는 물려받지 않는다(시험용 CLTODO_* 도 안 넘어감). hide=True 면 콘솔 창을 숨긴다. 띄운 pid, 못 띄우면 None."""
    import subprocess
    ps = ("$a = @{CommandLine = $env:CL_CMD};"
          "if ($env:CL_DIR) { $a.CurrentDirectory = $env:CL_DIR };"
          "if ($env:CL_HIDE) { $a.ProcessStartupInformation = New-CimInstance -ClientOnly "
          "-CimClass (Get-CimClass -ClassName Win32_ProcessStartup) -Property @{ShowWindow = [uint16]0} };"
          "$r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments $a;"
          "if ($r.ReturnValue -eq 0) { $r.ProcessId } else { 'ReturnValue=' + $r.ReturnValue }")
    env = dict(os.environ, CL_CMD=cmdline, CL_DIR=cwd or "", CL_HIDE="1" if hide else "")
    try:
        out = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps], env=env,
                             capture_output=True, text=True, errors="replace", timeout=60,
                             creationflags=0x08000000)   # CREATE_NO_WINDOW
    except (OSError, subprocess.SubprocessError) as ex:
        dlog(f"job 밖으로 띄우기 실패: {ex!r}")
        return None
    s = (out.stdout or "").strip()
    if s.isdigit():
        return int(s)
    dlog(f"job 밖으로 띄우기 실패: {(s or (out.stderr or '').strip())[:300]}")
    return None


def widget_running():
    """위젯이 이미 떠 있는지(하나만 실행 잠금 widget.lock 을 누가 잡고 있는지). 잠깐 잡아 보고 바로 놓는다."""
    try:
        fd = os.open(os.path.join(core.SUPPORT, "widget.lock"), os.O_RDWR)
    except OSError:
        return False
    try:
        if WIN:
            import msvcrt
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
            os.lseek(fd, 0, os.SEEK_SET)
            msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            fcntl.flock(fd, fcntl.LOCK_UN)
        return False
    except OSError:
        return True
    finally:
        os.close(fd)


def open_stderr_log():
    """위젯 stderr 를 받을 파일(200KB 넘으면 stderr.log.1 로 넘기고 새로 — 못 넘기면 비우고 새로).
    (파일, 이번 판이 시작하는 자리). 못 열면 (None, None) — 그 판 stderr 는 버려지므로 지킴이는 파일 꼬리를 옮기지 않는다
    (예전엔 (None, 0)이라 며칠 전 판의 오류 글을 이번 충돌의 것처럼 debug.log 에 옮겼다 — 12/10 2차)"""
    f = None
    try:
        os.makedirs(core.SUPPORT, exist_ok=True)
        rotate_log(STDERR_LOG, 200_000)
        big = os.path.exists(STDERR_LOG) and os.path.getsize(STDERR_LOG) > 200_000
        f = open(STDERR_LOG, "wb" if big else "ab")
        f.write((dt.datetime.now().strftime("%m-%d %H:%M:%S") + STDERR_MARK).encode("utf-8"))
        f.flush()
        return f, f.tell()
    except OSError:
        if f is not None:            # 열었는데 쓰기가 실패함 → 닫고 없는 것으로
            try:
                f.close()
            except OSError:
                pass
        return None, None


STDERR_MARK = " 지킴이가 위젯을 켬\n"     # open_stderr_log 가 판마다 앞에 쓰는 줄(앞에 「월-일 시:분:초」 14자)


def drop_stderr_mark(f, start):
    """위젯을 못 띄움(Popen 오류) → open_stderr_log 가 방금 쓴 「지킴이가 위젯을 켬」 줄을 지운다.
    실제로 안 켰는데 그 줄이 남으면, 계속 못 띄울 때 stderr.log 에 「켬」 줄만 쌓여 진단을 헷갈리게 한다(12/10 2차 R3 검증)"""
    if f is None or start is None:
        return
    mark = STDERR_MARK.encode("utf-8")
    n = len("00-00 00:00:00".encode("utf-8")) + len(mark)
    try:
        if start < n:
            return
        with open(STDERR_LOG, "rb") as r:     # 그 사이 누가 더 썼으면(다른 지킴이 등) 남의 글을 자르지 않게 확인
            r.seek(start - n)
            tail = r.read()
        if len(tail) == n and tail.endswith(mark):
            f.truncate(start - n)
    except OSError:
        pass                         # 못 지워도 지킴이는 그대로(그 줄 하나가 남을 뿐)


def log_tail(path, start, n=6):
    """path 의 start 바이트 뒤에서 마지막 n 줄(빈 줄 빼고)"""
    try:
        with open(path, "rb") as f:
            pos = max(start, f.seek(0, os.SEEK_END) - 4000)
            f.seek(pos)
            raw = f.read()
    except OSError:
        return []
    if pos > start:                     # 중간에서 잘랐으면 첫 줄(글자가 반쪽일 수 있음)은 버린다
        raw = raw.split(b"\n", 1)[-1]
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        text = raw.decode("mbcs" if WIN else "latin-1", "replace")
    return [s.rstrip() for s in text.splitlines() if s.strip()][-n:]


def crash_note(msg):
    """crash.log 에 한 줄. faulthandler 는 처리된 예외에도 스택을 찍으므로, 지킴이의 「끝남」 줄 바로 앞 스택만 그 판의 원인이다."""
    try:
        with open(CRASH_LOG, "a", encoding="utf-8") as f:
            f.write(dt.datetime.now().strftime("%m-%d %H:%M:%S") + " " + msg + "\n")
    except OSError:
        pass


def rest_for(secs):
    """secs 초 쉰다. 쉬는 동안이나 쉰 뒤에 윈도우가 꺼지기 시작했으면 False.
    시간은 time.monotonic 으로 잰다(시계를 맞추거나 서머타임이 바뀌어도 쉬는 시간이 늘거나 줄지 않게)"""
    end = time.monotonic() + secs
    while time.monotonic() < end:
        if shutting_down():
            return False
        time.sleep(max(0.05, min(1.0, end - time.monotonic())))
    return not shutting_down()


def persistent_env(name, reg=None):
    """이름의 영구 환경 변수 값(HKCU\\Environment 가 먼저, 없으면 HKLM Session Manager\\Environment). REG_EXPAND_SZ 는 펼친다.
    레지스트리는 읽기만 한다. 없으면 None. reg 는 시험용({이름: 값} — 주면 레지스트리 대신)"""
    if reg is not None:
        v = reg.get(name)
        return None if v is None else str(v)
    if not WIN:
        return None
    import winreg
    places = ((winreg.HKEY_CURRENT_USER, r"Environment"),
              (winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment"))
    for hive, sub in places:
        try:
            with winreg.OpenKey(hive, sub) as k:
                v, kind = winreg.QueryValueEx(k, name)
        except OSError:
            continue
        v = str(v)
        if kind == winreg.REG_EXPAND_SZ:
            v = expand_env(v)
        return v
    return None


def expand_env(s):
    """%변수% 를 펼친다(윈도우 ExpandEnvironmentStringsW, 안 되면 os.path.expandvars)"""
    if WIN:
        try:
            import ctypes
            buf = ctypes.create_unicode_buffer(32768)
            n = ctypes.windll.kernel32.ExpandEnvironmentStringsW(ctypes.c_wchar_p(s), buf, 32768)
            if 0 < n <= 32768:
                return buf.value
        except Exception:
            pass
    return os.path.expandvars(s)


def session_only_env(env=None, reg=None):
    """CLTODO_* 가운데 영구 환경 변수(사용자·시스템)와 값이 다른 것(= 이 세션에서만 준 시험용 값)의 이름 목록.
    WMI 로 job 밖에서 다시 띄우면 영구 값만 물려받으므로, 이런 값이 있으면 옮기면 안 된다(진짜 데이터로 켜질 수 있음)"""
    env = os.environ if env is None else env
    out = []
    for name in sorted(env):
        if not name.upper().startswith("CLTODO_"):
            continue
        keep = persistent_env(name, reg)
        if keep is None or os.path.normcase(keep.strip()) != os.path.normcase(str(env[name]).strip()):
            out.append(name)
    return out


def keepalive(cmd=None):
    """윈도우 자동 실행용 지킴이. 위젯을 자식으로 띄우고, 비정상으로 끝나면 다시 띄운다.
    맥 LaunchAgent 의 KeepAlive(SuccessfulExit=false)와 같은 규칙: 메뉴로 끄거나 이미 떠 있어서 끝나면(코드 0) 그대로 둔다.
    계속 죽으면 포기하지 않고 쉬는 시간을 늘린다(5분 안에 5번 → 5분 쉼, 또 그러면 30분씩). 위젯을 못 띄워도(Popen 오류)
    끝내지 않고 같은 쉼 규칙으로 다시 해 본다(기록은 「위젯을 못 띄움 (…) → N초 뒤 다시 해 봄」). 윈도우가 꺼지는 중이면 다시 안 켬.
    기록: debug.log(「지킴이:」 줄) · crash.log(끝날 때마다 한 줄) · stderr.log(위젯이 stderr 로 낸 것).
    cmd 는 시험용(위젯 대신 띄울 명령)."""
    import subprocess
    install_log_hooks("지킴이")
    me = os.path.abspath(__file__)
    job = in_job()
    dlog(f"지킴이: 시작 pid={os.getpid()} 부모={os.getppid()} job={'안' if job else '밖'}"
         + (" (job 밖에서 다시 띄운 것)" if "--escaped" in sys.argv else ""))
    if cmd is None and job and "--escaped" not in sys.argv:
        # job 안(예: Claude 앱이 띄움)이면 그 앱이 업데이트로 꺼질 때 지킴이·위젯이 같이 꺼진다 → job 밖에서 한 번 다시 띄우고 끝.
        # 이 세션에서만 준 CLTODO_* 가 있으면 안 옮긴다(WMI 로 띄우면 영구 환경 변수만 넘어가 진짜 데이터로 켜질 수 있음).
        # 영구 환경 변수(사용자·시스템)로 정해 둔 같은 값은 그대로 넘어가므로 옮겨도 된다.
        try:
            only = session_only_env()
        except Exception as ex:                 # 레지스트리를 못 읽음 → 안전하게 안 옮김
            only = [f"확인 실패 {ex!r}"[:80]]
        if only:
            dlog(f"지킴이: 시험용 환경 변수({', '.join(only)})가 있어 job 밖으로 안 옮김 — Claude 앱 업데이트 때 같이 꺼질 수 있음")
        else:
            pid = spawn_outside_job(subprocess.list2cmdline([pythonw(), me, "--keepalive", "--escaped"]), HERE)
            if pid:
                dlog(f"지킴이: job 밖에서 다시 띄움(pid {pid}) → 이건 끝")
                return 0
            dlog("지킴이: job 밖으로 못 옮김 → 여기서 그대로 지킴")
    cmd = cmd or [sys.executable, me]
    deaths, stage, first = [], 0, True
    while True:
        if not first and widget_running():      # 쉬는 동안 다른 지킴이·사용자가 이미 켬
            dlog("지킴이: 위젯이 이미 떠 있음 → 지킴이는 끝")
            return 0
        first = False
        started = time.monotonic()               # 시계가 바뀌어도 돈 시간·5분 창이 틀어지지 않게(쉼 계산은 모두 monotonic)
        err, start = open_stderr_log()
        p = spawn_err = None
        try:
            p = subprocess.Popen(cmd, cwd=HERE, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                 stderr=err or subprocess.DEVNULL)
        except OSError as e:
            # 못 띄움(메모리·데스크톱 힙 부족, 백신이 잠깐 막음 등 잠깐 실패일 수 있음) → 끝내지 않고 죽음과 같은 쉼 규칙으로 다시.
            # 예전엔 여기서 끝나 다음 로그인까지 위젯이 없었다(12/10 2차)
            spawn_err = e
            drop_stderr_mark(err, start)         # 안 켰으니 stderr.log 의 「지킴이가 위젯을 켬」 줄도 지운다
        finally:
            if err:
                err.close()
        if p is not None:
            code = p.wait()
            ran = int(time.monotonic() - started)
            crash_note(f"지킴이: pid {p.pid} 끝남 코드 {exit_name(code)} ({ran}초 돌았음)")
            if code == 0:
                dlog("지킴이: 위젯이 스스로 끝남(종료 메뉴·이미 떠 있음) → 다시 안 켬")
                return 0
            if shutting_down():
                dlog(f"지킴이: 윈도우가 꺼지는 중(코드 {exit_name(code)}) → 다시 안 켬")
                return 0
            if ran >= 600:                      # 10분 넘게 잘 돌았으면 처음부터 다시 센다
                deaths, stage = [], 0
        elif shutting_down():                   # pid 가 없으니 crash.log 「끝남」 줄은 없다
            dlog(f"지킴이: 위젯을 못 띄움 ({spawn_err}) — 윈도우가 꺼지는 중 → 다시 안 켬")
            return 0
        now = time.monotonic()
        deaths = [t for t in deaths if now - t < 300] + [now]
        if len(deaths) >= 5:                    # 계속 죽음(못 띄움 포함) → 쉬는 시간을 늘린다(맥 launchd 처럼 포기하지는 않음)
            rest, stage, deaths = (300 if stage == 0 else 1800), stage + 1, []
            when = f"{rest // 60}분 쉬고 다시 켬 (5분 안에 5번 죽음)"
        else:
            rest, when = 3, f"3초 뒤 다시 켬 (5분 안에 {len(deaths)}번째)"
        if p is None:
            # 「위젯이 비정상 종료(」라고 적지 않는다 — install.ps1 Wait-Running 이 그 줄을 「켜지자마자 꺼지기를 되풀이」로 읽는다
            dlog(f"지킴이: 위젯을 못 띄움 ({spawn_err}) → {rest}초 뒤 다시 해 봄")
        else:
            dlog(f"지킴이: 위젯이 비정상 종료(코드 {exit_name(code)}, {ran}초 돌았음) → {when}")
            if start is None:                   # stderr.log 를 못 열어 이번 판 stderr 는 버려졌다 — 예전 판 꼬리를 옮기지 않는다
                dlog("  stderr: (stderr.log 를 못 열어 이번 판 stderr 는 없음)")
            else:
                for line in log_tail(STDERR_LOG, start):
                    dlog("  stderr: " + line)
        if not rest_for(rest):
            dlog("지킴이: 쉬는 동안 윈도우가 꺼지기 시작 → 다시 안 켬")
            return 0


_MON = None


def _mon_api():
    """모니터·앞 창 조회에 쓸 윈도우 함수(형은 한 번만 정한다 — HWND 등은 c_void_p 라 64비트 창 번호도 그대로)"""
    global _MON
    if _MON is None:
        import ctypes
        import types
        from ctypes import wintypes as W

        class MONITORINFO(ctypes.Structure):
            _fields_ = [("cbSize", W.DWORD), ("rcMonitor", W.RECT), ("rcWork", W.RECT), ("dwFlags", W.DWORD)]
        u = ctypes.WinDLL("user32")          # 따로 불러 형 지정이 다른 코드(ctypes.windll)에 번지지 않게
        u.MonitorFromRect.argtypes = [ctypes.POINTER(W.RECT), W.DWORD]
        u.MonitorFromRect.restype = W.HMONITOR
        u.MonitorFromWindow.argtypes = [W.HWND, W.DWORD]
        u.MonitorFromWindow.restype = W.HMONITOR
        u.GetMonitorInfoW.argtypes = [W.HMONITOR, ctypes.POINTER(MONITORINFO)]
        u.GetMonitorInfoW.restype = W.BOOL
        u.GetForegroundWindow.argtypes = []
        u.GetForegroundWindow.restype = W.HWND
        u.GetClassNameW.argtypes = [W.HWND, W.LPWSTR, ctypes.c_int]
        u.GetClassNameW.restype = ctypes.c_int
        u.GetWindowRect.argtypes = [W.HWND, ctypes.POINTER(W.RECT)]
        u.GetWindowRect.restype = W.BOOL
        u.GetWindowThreadProcessId.argtypes = [W.HWND, ctypes.POINTER(W.DWORD)]
        u.GetWindowThreadProcessId.restype = W.DWORD
        u.GetWindowLongW.argtypes = [W.HWND, ctypes.c_int]
        u.GetWindowLongW.restype = ctypes.c_long
        u.IsZoomed.argtypes = [W.HWND]
        u.IsZoomed.restype = W.BOOL
        u.IsWindow.argtypes = [W.HWND]
        u.IsWindow.restype = W.BOOL
        u.GetParent.argtypes = [W.HWND]
        u.GetParent.restype = W.HWND
        u.SetForegroundWindow.argtypes = [W.HWND]
        u.SetForegroundWindow.restype = W.BOOL
        _MON = types.SimpleNamespace(ct=ctypes, W=W, u=u, MI=MONITORINFO)
    return _MON


def _monitor_of(x, y, w, h, flag=2):
    """창(x,y,w,h)이 가장 많이 걸친 모니터. flag 2 = 어디에도 없으면 가장 가까운 모니터, 0 = 없으면 None"""
    m = _mon_api()
    rect = m.W.RECT(int(x), int(y), int(x + max(w, 1)), int(y + max(h, 1)))
    return m.u.MonitorFromRect(m.ct.byref(rect), flag)


def on_some_screen(x, y, w, h):
    """창이 어느 모니터에든 걸쳐 있으면 True(맥: 바깥 모니터에 둔 위치를 그대로 둔다). 윈도우가 아니면 늘 True."""
    if not WIN:
        return True
    try:
        return bool(_monitor_of(x, y, w, h, 0))          # MONITOR_DEFAULTTONULL
    except Exception:
        return True


def monitor_work_area(x, y, w, h):
    """(윈도우) 창(x,y,w,h)이 있는 모니터 — 어디에도 없으면 가장 가까운 모니터 — 의 작업 영역(작업 표시줄 뺀 곳) (L, T, R, B).
    맥 panel.screen.visibleFrame 과 같은 구실. 못 구하면 None(그때는 주 화면 크기로)"""
    if not WIN:
        return None
    try:
        m = _mon_api()
        mi = m.MI()
        mi.cbSize = m.ct.sizeof(mi)
        hm = _monitor_of(x, y, w, h)
        if not hm or not m.u.GetMonitorInfoW(hm, m.ct.byref(mi)):
            return None
        r = mi.rcWork
        return (r.left, r.top, r.right, r.bottom) if r.right > r.left and r.bottom > r.top else None
    except Exception:
        return None


NOT_FULLSCREEN_CLASSES = ("Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd", "#32769")   # 바탕 화면·작업 표시줄
WS_POPUP, WS_CAPTION, WS_OVERLAPPEDWINDOW = 0x80000000, 0x00C00000, 0x00CF0000     # 창 스타일(GWL_STYLE)


def _fg_info():
    """(윈도우) 앞 창 정보 dict(hwnd, cls 클래스 이름, ours 우리 프로세스 창인지, rect 창 사각형, mon 모니터, mon_rect 그 모니터 전체,
    style 창 스타일(GWL_STYLE, 32비트 부호 없는 값), zoomed 최대화됐는지(IsZoomed)). 앞 창이 없으면 None.
    모두 이 프로세스 안에서 끝나는 호출이다(창 데이터를 읽기만 하고 다른 프로그램에 메시지를 보내지 않음)"""
    m = _mon_api()
    fg = m.u.GetForegroundWindow()
    if not fg:
        return None
    buf = m.ct.create_unicode_buffer(256)
    m.u.GetClassNameW(fg, buf, 256)
    pid = m.W.DWORD(0)
    m.u.GetWindowThreadProcessId(fg, m.ct.byref(pid))
    r = m.W.RECT()
    rect = (r.left, r.top, r.right, r.bottom) if m.u.GetWindowRect(fg, m.ct.byref(r)) else None
    hm = m.u.MonitorFromWindow(fg, 2)
    mi = m.MI()
    mi.cbSize = m.ct.sizeof(mi)
    mr = None
    if hm and m.u.GetMonitorInfoW(hm, m.ct.byref(mi)):
        mr = (mi.rcMonitor.left, mi.rcMonitor.top, mi.rcMonitor.right, mi.rcMonitor.bottom)
    style = m.u.GetWindowLongW(fg, -16) & 0xFFFFFFFF          # GWL_STYLE
    return dict(hwnd=fg, cls=buf.value, ours=pid.value == os.getpid(), rect=rect, mon=hm, mon_rect=mr,
                style=style, zoomed=bool(m.u.IsZoomed(fg)))


def looks_fullscreen(info, pet_mon):
    """(계산만) 앞 창(_fg_info)이 캐릭터 모니터(pet_mon)를 다 덮은 전체 화면 창으로 보이는지.
    바탕 화면·작업 표시줄·우리 창이면 아님. 제목 줄 있는 최대화 창(zoomed 이고 WS_CAPTION)도 아님 — 작업 표시줄 자리가 없는
    모니터(자동 숨김·작업 표시줄을 안 둔 둘째 모니터)에서는 보통 최대화 창도 테두리만큼(±8px) 넘쳐 모니터를 다 덮는다(12/10 2차).
    WS_POPUP 경계 없는 창(게임·F11 브라우저·전체 화면 영상)은 최대화돼 있어도 그대로 후보.
    창 ∩ 모니터 == 모니터(창이 모니터 전체를 덮음)이고 같은 모니터일 때만 True"""
    if not info or info.get("ours") or info.get("cls") in NOT_FULLSCREEN_CLASSES:
        return False
    if info.get("zoomed") and ((info.get("style") or 0) & WS_CAPTION) == WS_CAPTION:
        return False
    r, mr = info.get("rect"), info.get("mon_rect")
    if not r or not mr or not pet_mon or info.get("mon") != pet_mon or mr[2] <= mr[0] or mr[3] <= mr[1]:
        return False
    return r[0] <= mr[0] and r[1] <= mr[1] and r[2] >= mr[2] and r[3] >= mr[3]


def fullscreen_app_beside(x, y, w, h):
    """(윈도우) 창(x,y,w,h)과 같은 모니터에서 전체 화면 앱·게임이 앞 창이면 True. 모르면 None.
    먼저 이 프로세스 안에서 앞 창이 정말 그 모니터를 다 덮는 전체 화면 모양인지 보고(looks_fullscreen — 제목 줄 있는 최대화 창은
    작업 표시줄 없는 모니터에서 다 덮어도 뺀다), 그럴 때만 탐색기에 알림 상태(2·3)를 묻는다.
    그래서 「작업 표시줄이 없거나 답이 없어서 2」·발표 설정·다른 모니터의 전체 화면·보통 최대화 창으로는 멈추지 않고,
    탐색기에 보내는 동기 메시지(최대 7초)도 전체 화면처럼 보이는 창이 앞에 있을 때만 간다"""
    if not WIN:
        return False
    try:
        info = _fg_info()
        if info is None:
            return None                                  # 앞 창이 잠깐 없음(창 바꾸는 중 등)
        if not looks_fullscreen(info, _monitor_of(x, y, w, h)):
            return False
    except Exception:
        return None
    return user_notification_state() in (2, 3)


def tip_place(mx, my, w, h, area, gx, gy, gup):
    """설명 풍선 자리: 마우스 오른쪽 아래(gx, gy 만큼 떨어져). 모니터 작업 영역(area = L,T,R,B)을 넘으면
    마우스 왼쪽·위로 뒤집고, 그래도 넘치면 안으로 맞춘다(맥 .help 는 시스템이 화면 안에 둔다)"""
    L, T, R, B = area
    x, y = mx + gx, my + gy
    if x + w > R:
        x = mx - w - gx
    if y + h > B:
        y = my - h - gup
    return int(max(L, min(x, R - w))), int(max(T, min(y, B - h)))


def reveal_y(cur, view, top, bot):
    """목록 맨 위가 cur 이고 보이는 높이가 view 일 때, 칸 [top, bot] 이 보이도록 최소한으로 옮긴 새 맨 위.
    이미 다 보이면 그대로, 위로 넘치면 위끝을 맞추고, 아래로 넘치면 아래끝을 맞춘다(칸이 view 보다 길면 위끝)"""
    if top < cur:
        return top
    if bot > cur + view:
        return min(top, bot - view)
    return cur


# ---- 한글 입력(IME). Tk 9 는 조합 중인 글자를 칸 내용에 넣지 않고(확정된 글자만 키 입력으로 넣음) 스스로 확정하지도 않는다.
#      그래서 「우유 사기」의 「기」를 조합하는 채로 마우스로 저장을 누르면 「우유 사」로 저장됐다(12/10 점검).
#      → 단추·다른 칸을 누를 때 먼저 확정한다(맥 입력 칸은 시스템이 알아서 한다).
_IMM = None


def _imm():
    global _IMM
    if _IMM is None:
        import ctypes
        from ctypes import wintypes as W
        imm = ctypes.WinDLL("imm32")
        imm.ImmGetContext.argtypes = [W.HWND]
        imm.ImmGetContext.restype = W.HANDLE
        imm.ImmReleaseContext.argtypes = [W.HWND, W.HANDLE]
        imm.ImmReleaseContext.restype = W.BOOL
        imm.ImmNotifyIME.argtypes = [W.HANDLE, W.DWORD, W.DWORD, W.DWORD]
        imm.ImmNotifyIME.restype = W.BOOL
        imm.ImmGetCompositionStringW.argtypes = [W.HANDLE, W.DWORD, W.LPVOID, W.DWORD]
        imm.ImmGetCompositionStringW.restype = ctypes.c_long
        _IMM = imm
    return _IMM


def focused_field(w):
    """지금 키보드를 받는 글 쓰는 칸(Entry·Text). 없으면 None"""
    try:
        f = w.focus_get()
    except (tk.TclError, KeyError):
        return None
    return f if isinstance(f, (tk.Entry, tk.Text)) else None


def ime_composing(w):
    """(윈도우) 칸 w 에 조합 중인(아직 확정 안 된) 글자가 있으면 True"""
    if not WIN or w is None:
        return False
    try:
        imm, hwnd = _imm(), w.winfo_id()
        h = imm.ImmGetContext(hwnd)
        if not h:
            return False
        try:
            return imm.ImmGetCompositionStringW(h, 0x8, None, 0) > 0       # GCS_COMPSTR(바이트 수)
        finally:
            imm.ImmReleaseContext(hwnd, h)
    except Exception:
        return False


def commit_ime(w):
    """(윈도우) 칸 w 에서 조합 중인 글자를 확정한다. 확정된 글자는 IME 가 보내고 Tk 가 키 입력으로 그 칸에 넣는다(조금 뒤,
    지금 처리 중인 이벤트 다음). 조합 중인 글자가 있었으면 True"""
    if not ime_composing(w):
        return False
    try:
        imm, hwnd = _imm(), w.winfo_id()
        h = imm.ImmGetContext(hwnd)
        if h:
            try:
                imm.ImmNotifyIME(h, 0x15, 0x1, 0)        # NI_COMPOSITIONSTR, CPS_COMPLETE
            finally:
                imm.ImmReleaseContext(hwnd, h)
        return True
    except Exception:
        return False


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
    tmp = path + ".tmp"       # 다 쓴 뒤 한 번에 바꿔치기(쓰다 꺼져 반쪽 파일이 남으면 아이콘을 영영 못 읽는다)
    with open(tmp, "wb") as f:
        f.write(out + b"".join(images))
    for i in range(10):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:   # 탐색기가 막 읽는 중이면 잠깐 뒤 다시
            if i == 9:
                os.remove(tmp)
                raise
            time.sleep(0.05)


def make_icon(path):
    """--make-icon: 바로 가기(시작 메뉴·시작프로그램)용 앱 아이콘(.ico, 숫자 없음)을 쓴다. 창은 띄우지 않는다."""
    try:
        path = os.path.abspath(path)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        write_ico(path, 0, APP_ICON_FG, sizes=(16, 20, 24, 32, 40, 48, 64))
        return 0
    except Exception as ex:
        print(f"아이콘을 못 만듦: {ex}", file=sys.stderr)
        return 1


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


def win_noactivate(w):
    """(윈도우) 눌러도 앞 창이 되지 않는 창(WS_EX_NOACTIVATE) — 캐릭터 창용. 게임·문서 창이 비활성되지 않고,
    Alt+F4 도 이 창으로 오지 않는다. Tk 가 보이기·숨기기 때 스타일을 다시 쓰므로 deiconify 뒤마다 다시 부른다."""
    if not WIN:
        return
    try:
        u = _win_api()
        hwnd = u.GetParent(w.winfo_id()) or w.winfo_id()
        u.SetWindowLongW(hwnd, -20, u.GetWindowLongW(hwnd, -20) | 0x08000000)     # GWL_EXSTYLE, WS_EX_NOACTIVATE
    except Exception:
        pass


def win_foreground(w):
    """(윈도우) Tk 창 w 를 앞 창으로. 방금 사용자가 누른 우리 창이라 윈도우가 허락한다(마지막 입력을 받은 프로세스).
    눌러도 앞 창이 안 되는 캐릭터 창에서 메뉴를 띄우기 전에 부른다. 됐으면 True"""
    if not WIN:
        return False
    try:
        import ctypes
        from ctypes import wintypes as W
        u = ctypes.WinDLL("user32")          # 따로 불러 형 지정이 다른 코드(ctypes.windll)에 번지지 않게
        u.GetParent.argtypes = [W.HWND]
        u.GetParent.restype = W.HWND
        u.SetForegroundWindow.argtypes = [W.HWND]
        u.SetForegroundWindow.restype = W.BOOL
        return bool(u.SetForegroundWindow(u.GetParent(w.winfo_id()) or w.winfo_id()))
    except Exception:
        return False


def fg_before_menu(w):
    """(윈도우) 캐릭터 메뉴를 띄우기 직전(win_foreground 전): (w 의 바깥 창, 지금 앞 창 = 쓰던 창). 메뉴가 닫힌 뒤
    win_give_back 에 넘긴다. 창 번호를 읽기만 한다. 모르면 None"""
    if not WIN:
        return None
    try:
        m = _mon_api()
        wid = w.winfo_id()
        return m.u.GetParent(wid) or wid, m.u.GetForegroundWindow()
    except Exception:
        return None


def give_back_ok(fg, outer, prev, prev_alive, prev_pid, my_pid):
    """(계산만) 캐릭터 메뉴가 닫힌 뒤 앞 창을 prev(메뉴 전에 쓰던 창)로 돌려줄지. 지금 앞 창(fg)이 아직 메뉴 때문에 앞으로 만든
    캐릭터 바깥 창(outer)이고, prev 가 아직 있는(prev_alive = IsWindow) 다른 프로세스(prev_pid ≠ my_pid) 창일 때만.
    메뉴 명령이 목록을 펴거나 탐색기를 띄워 앞 창이 바뀌었거나, 바깥을 눌러 닫아 그 창이 이미 앞이면 건드리지 않는다"""
    return (bool(fg) and bool(outer) and bool(prev) and fg == outer and prev != outer and bool(prev_alive)
            and bool(prev_pid) and prev_pid != my_pid)


def win_give_back(outer, prev):
    """(윈도우) 캐릭터 메뉴가 닫힌 뒤(popup 이 0.2초 뒤 부름): give_back_ok 이면 앞 창을 prev 로 돌려준다.
    캐릭터 창은 눌러도 앞 창이 안 되는 창(NOACTIVATE)인데 메뉴를 띄우려고 앞 창으로 만든 것이 메뉴가 닫힌 뒤에도 남아,
    쓰던 창(메모장·게임)의 키보드 포커스를 뺏고 Alt+F4 가 캐릭터로 왔다(12/10 2차). 아직 우리가 앞 창이라 윈도우가 허락한다.
    돌려줬으면 True"""
    if not WIN:
        return False
    try:
        m = _mon_api()
        fg = m.u.GetForegroundWindow()
        alive = bool(prev) and bool(m.u.IsWindow(prev))
        pid = m.W.DWORD(0)
        if alive:
            m.u.GetWindowThreadProcessId(prev, m.ct.byref(pid))
        if not give_back_ok(fg, outer, prev, alive, pid.value, os.getpid()):
            return False
        return bool(m.u.SetForegroundWindow(prev))
    except Exception:
        return False


def left_button_down():
    """(윈도우) 마우스 왼쪽 버튼(왼손잡이 설정이면 바뀐 쪽)이 지금 눌려 있는지 — 커서가 창 밖에 있어도 안다. 모르면 False"""
    if not WIN:
        return False
    try:
        import ctypes
        u = ctypes.windll.user32
        u.GetAsyncKeyState.restype = ctypes.c_short
        return bool(u.GetAsyncKeyState(0x02 if u.GetSystemMetrics(23) else 0x01) & 0x8000)   # SM_SWAPBUTTON
    except Exception:
        return False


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


# ---- 알림 영역 아이콘이 창 메시지를 받는 함수(WNDPROC)
# ★ WNDPROC 안에서는 Tk/Tcl 을 절대 부르지 않는다(after·after_idle·event_generate·setvar 무엇이든).
#   윈도우는 이 함수를 Tk 이벤트 처리 바깥(Tcl 스레드 상태가 빈 때)에서도 부르는데, 그때 Tk 를 부르면 파이썬이
#   Py_FatalError(PyEval_RestoreThread)로 abort 한다 — 기록도 없이 위젯이 사라진다(12/10 확인: 아이콘 클릭 10번에 10번).
#   그래서 할 일은 파이썬 목록(Tray.pending)에 넣기만 하고, Tk 쪽 Tray.poll()(80ms마다)이 꺼내서 처리한다.
_TRAYS = {}        # 창 번호(hwnd) → Tray
_TRAY_NS = None    # ctypes 준비물(한 번만 만든다). 썽크(proc)를 여기 붙잡아 둔다 — 사라지면 튕김


def _tray_wndproc(hwnd, msg, wparam, lparam):
    t = _TRAYS.get(hwnd)
    try:
        if t is not None:
            if msg == Tray.WM_TRAY:
                ev = lparam & 0xFFFF
                if ev == 0x0201:                      # WM_LBUTTONDOWN
                    t.dbl = False
                elif ev == 0x0203:                    # WM_LBUTTONDBLCLK: 두 번 누르기 → 뒤따르는 UP 은 「보이기」만
                    t.dbl = True
                elif ev == 0x0202:                    # WM_LBUTTONUP → 숨기기·보이기
                    t.pending.append("show" if t.dbl else "toggle")
                    t.dbl = False
                elif ev in (0x0205, 0x007B):          # WM_RBUTTONUP · WM_CONTEXTMENU → 메뉴
                    if not t.pending or t.pending[-1] != "menu":
                        t.pending.append("menu")
                return 0
            if msg == t.taskbar_created:              # 탐색기가 다시 켜짐 → 아이콘을 다시 단다
                t.pending.append("readd")
                return 0
            if msg == 0x0010:                         # WM_CLOSE(/F 없는 taskkill 등): 이 창이 지워지면 아이콘이 먹통 → 무시
                return 0
    except Exception:
        pass
    return _TRAY_NS.u.DefWindowProcW(hwnd, msg, wparam, lparam)


def _tray_ns():
    """알림 영역 아이콘에 쓸 윈도우 함수·구조체를 한 번만 준비하고, 창 클래스도 한 번만 등록한다"""
    global _TRAY_NS
    if _TRAY_NS is not None:
        return _TRAY_NS
    import ctypes
    import types
    from ctypes import wintypes as W
    u, k32, sh = ctypes.windll.user32, ctypes.windll.kernel32, ctypes.windll.shell32
    LRESULT = ctypes.c_ssize_t
    WNDPROC = ctypes.WINFUNCTYPE(LRESULT, W.HWND, W.UINT, W.WPARAM, W.LPARAM)

    class WNDCLASSW(ctypes.Structure):
        _fields_ = [("style", W.UINT), ("lpfnWndProc", WNDPROC), ("cbClsExtra", ctypes.c_int),
                    ("cbWndExtra", ctypes.c_int), ("hInstance", W.HINSTANCE), ("hIcon", W.HICON),
                    ("hCursor", W.HANDLE), ("hbrBackground", W.HANDLE), ("lpszMenuName", W.LPCWSTR),
                    ("lpszClassName", W.LPCWSTR)]

    class NOTIFYICONDATAW(ctypes.Structure):
        _fields_ = [("cbSize", W.DWORD), ("hWnd", W.HWND), ("uID", W.UINT), ("uFlags", W.UINT),
                    ("uCallbackMessage", W.UINT), ("hIcon", W.HICON), ("szTip", W.WCHAR * 128),
                    ("dwState", W.DWORD), ("dwStateMask", W.DWORD), ("szInfo", W.WCHAR * 256),
                    ("uVersion", W.UINT), ("szInfoTitle", W.WCHAR * 64), ("dwInfoFlags", W.DWORD),
                    ("guidItem", ctypes.c_ubyte * 16), ("hBalloonIcon", W.HICON)]
    u.DefWindowProcW.argtypes = [W.HWND, W.UINT, W.WPARAM, W.LPARAM]
    u.DefWindowProcW.restype = LRESULT
    u.RegisterClassW.argtypes = [ctypes.POINTER(WNDCLASSW)]
    u.RegisterClassW.restype = W.ATOM
    u.RegisterWindowMessageW.argtypes = [W.LPCWSTR]
    u.RegisterWindowMessageW.restype = W.UINT
    u.CreateWindowExW.argtypes = [W.DWORD, W.LPCWSTR, W.LPCWSTR, W.DWORD, ctypes.c_int, ctypes.c_int,
                                  ctypes.c_int, ctypes.c_int, W.HWND, W.HMENU, W.HINSTANCE, W.LPVOID]
    u.CreateWindowExW.restype = W.HWND
    u.DestroyWindow.argtypes = [W.HWND]
    u.ChangeWindowMessageFilterEx.argtypes = [W.HWND, W.UINT, W.DWORD, W.LPVOID]
    u.LoadImageW.argtypes = [W.HINSTANCE, W.LPCWSTR, W.UINT, ctypes.c_int, ctypes.c_int, W.UINT]
    u.LoadImageW.restype = W.HANDLE
    u.CreatePopupMenu.restype = W.HMENU
    u.AppendMenuW.argtypes = [W.HMENU, W.UINT, ctypes.c_size_t, W.LPCWSTR]
    u.TrackPopupMenu.argtypes = [W.HMENU, W.UINT, ctypes.c_int, ctypes.c_int, ctypes.c_int, W.HWND, W.LPVOID]
    u.DestroyMenu.argtypes = [W.HMENU]
    u.DestroyIcon.argtypes = [W.HICON]
    u.SetForegroundWindow.argtypes = [W.HWND]
    u.GetCursorPos.argtypes = [ctypes.POINTER(W.POINT)]
    u.PostMessageW.argtypes = [W.HWND, W.UINT, W.WPARAM, W.LPARAM]
    sh.Shell_NotifyIconW.argtypes = [W.DWORD, ctypes.POINTER(NOTIFYICONDATAW)]
    k32.GetModuleHandleW.argtypes = [W.LPCWSTR]
    k32.GetModuleHandleW.restype = W.HMODULE
    ns = types.SimpleNamespace(ct=ctypes, W=W, u=u, sh=sh, NID=NOTIFYICONDATAW, proc=WNDPROC(_tray_wndproc),
                               hinst=k32.GetModuleHandleW(None))
    wc = WNDCLASSW()
    wc.lpfnWndProc = ns.proc
    wc.hInstance = ns.hinst
    wc.lpszClassName = "ClTodoTray"
    u.RegisterClassW(ctypes.byref(wc))
    _TRAY_NS = ns
    return ns


class Tray:
    """알림 영역 아이콘(맥 메뉴 막대 아이콘과 같은 구실). 왼쪽 클릭 = 위젯 숨기기·보이기(두 번 누르면 늘 보이기),
    오른쪽 클릭 = 맥 메뉴 막대와 같은 메뉴. 윈도우 API(Shell_NotifyIcon)를 ctypes 로 직접 부른다 — 따로 깔 것 없음.
    아이콘 달기가 실패하면(로그인 직후 탐색기가 아직 준비 안 됨 등) 5·15·60초 뒤 다시 해 본다.
    test=True(selftest): 아이콘은 진짜로 달지 않고 메뉴도 띄우지 않는다 — 창 메시지 → poll 흐름만 진짜로."""
    WM_TRAY = 0x8000 + 1
    POLL_MS = 80

    def __init__(self, app, test=False):
        ns = _tray_ns()
        self.app, self.test = app, test
        self.count = self.light = self.icon = None
        self.tip = "클투두"
        self.added = False
        self.pending = []           # WNDPROC 가 넣고 poll() 이 꺼낸다(파이썬 목록만 — Tk 는 안 부른다)
        self.dbl = False
        self.alive = True
        self.job = self.retry_job = None
        self.fails = 0
        self.last_menu = self.last_balloon = None    # 시험용 기록
        self.taskbar_created = ns.u.RegisterWindowMessageW("TaskbarCreated")
        self.hwnd = ns.u.CreateWindowExW(0, "ClTodoTray", "클투두", 0, 0, 0, 0, 0, None, None, ns.hinst, None)
        if not self.hwnd:
            raise OSError("트레이 창을 못 만듦")
        _TRAYS[self.hwnd] = self
        try:
            for m in (self.taskbar_created, self.WM_TRAY):   # 관리자 권한으로 떠도 탐색기 메시지를 받게(UIPI)
                ns.u.ChangeWindowMessageFilterEx(self.hwnd, m, 1, None)    # MSGFLT_ALLOW
            self.update(len(app.store.urgent()))
            self.job = app.root.after(self.POLL_MS, self.poll)
        except Exception:
            self.remove()
            raise

    def poll(self):
        """WNDPROC 가 넣어 둔 일을 Tk 쪽에서 처리한다. 무슨 일이 있어도 다시 예약한다."""
        self.job = None
        try:
            while self.pending and self.alive:
                what = self.pending.pop(0)
                try:
                    if what == "toggle":
                        self.app.toggle_visible(tip=False)
                    elif what == "show":
                        self.app.show_widget()
                    elif what == "menu":
                        self.menu()
                    elif what == "readd":
                        self.added = False
                        self.update(self.count or 0, force=True)
                except Exception as ex:
                    dlog_exc("알림 영역", type(ex), ex, ex.__traceback__)
        finally:
            if self.alive:
                try:
                    self.job = self.app.root.after(self.POLL_MS, self.poll)
                except tk.TclError:
                    pass

    def _nid(self):
        ns = _tray_ns()
        n = ns.NID()
        n.cbSize = ns.ct.sizeof(ns.NID)
        n.hWnd = self.hwnd
        n.uID = 1
        n.uFlags = 0x1 | 0x2 | 0x4                          # NIF_MESSAGE | NIF_ICON | NIF_TIP
        n.uCallbackMessage = self.WM_TRAY
        n.hIcon = self.icon
        n.szTip = self.tip
        return n

    def _load_icon(self, count, light):
        ns = _tray_ns()
        path = os.path.join(core.SUPPORT, f"tray-{min(count, 10)}-{'l' if light else 'd'}.ico")
        if not os.path.exists(path):
            os.makedirs(core.SUPPORT, exist_ok=True)
            write_ico(path, count, "#1f1f1f" if light else "#ffffff")
        sz = ns.u.GetSystemMetrics(49)                         # SM_CXSMICON(화면 배율 반영)
        icon = ns.u.LoadImageW(None, path, 1, sz, sz, 0x10)    # IMAGE_ICON, LR_LOADFROMFILE
        if not icon:
            try:
                os.remove(path)                                # 깨진 파일이면 다음에 새로 만든다
            except OSError:
                pass
            raise OSError(f"아이콘 파일을 못 읽음: {path}")
        return icon

    def update(self, count, force=False):
        """급한 일 수가 바뀌면 아이콘(빨간 숫자)·설명을 바꾼다(맥 메뉴 막대 숫자). 실패해도 위젯은 그대로 — 나중에 다시."""
        light = taskbar_light()
        if not force and count == self.count and light == self.light and (self.added or self.retry_job):
            return
        self.count, self.light = count, light
        if self.test:
            self.added = True
            return
        ns = _tray_ns()
        try:
            icon = self._load_icon(count, light)
            old, self.icon = self.icon, icon
            self.tip = f"클투두 — 오늘·밀림 {count}" if count else "클투두"
            n = self._nid()
            ok = ns.sh.Shell_NotifyIconW(1 if self.added else 0, ns.ct.byref(n))     # NIM_MODIFY / NIM_ADD
            if not ok:   # 붙어 있던 게 사라졌으면 다시 달고, 「달기 실패」였는데 실제로는 붙어 있으면(시간 초과) 바꾸기로
                ok = ns.sh.Shell_NotifyIconW(0 if self.added else 1, ns.ct.byref(n))
            if old:
                ns.u.DestroyIcon(old)
            self.added = bool(ok)
            if not ok:
                raise OSError("Shell_NotifyIcon 실패")
            self.fails = 0
        except Exception as ex:
            self.fails += 1
            delay = (5, 15, 60)[min(self.fails, 3) - 1]
            if self.fails <= 3 or self.fails % 30 == 0:
                dlog(f"알림 영역 아이콘 달기 실패({self.fails}번째: {ex}) → {delay}초 뒤 다시")
            if self.alive and not self.retry_job:
                try:
                    self.retry_job = self.app.root.after(delay * 1000, self._retry)
                except tk.TclError:
                    pass

    def _retry(self):
        self.retry_job = None
        if self.alive and not self.added:
            self.update(self.count or 0, force=True)

    def balloon(self, title, text):
        """알림 풍선(윈도우 10·11 은 알림 센터 알림). 포커스를 뺏지 않는다. 됐으면 True"""
        if not self.added:
            return False
        if self.test:
            self.last_balloon = (title, text)
            return True
        ns = _tray_ns()
        n = self._nid()
        n.uFlags = 0x10                                     # NIF_INFO
        n.szInfoTitle = title[:63]
        n.szInfo = text[:255]
        n.dwInfoFlags = 0x1 | 0x10 | 0x80                   # NIIF_INFO | NIIF_NOSOUND | NIIF_RESPECT_QUIET_TIME
        return bool(ns.sh.Shell_NotifyIconW(1, ns.ct.byref(n)))   # NIM_MODIFY

    def _entries(self):
        """메뉴 항목: ⋯ 메뉴와 같은 목록(App.menu_entries) — 맨 위만 「위젯 숨기기/보이기」"""
        return self.app.menu_entries(tray=True)

    def menu(self):
        """오른쪽 클릭 메뉴. 만들다 실패해도(창이 부서졌거나 등) 「클투두 종료」가 든 최소 메뉴는 뜬다."""
        try:
            self._popup(self._entries())
        except Exception as ex:
            dlog_exc("알림 영역 메뉴", type(ex), ex, ex.__traceback__)
            self._popup([("위젯 보이기", self.app.show_widget), None, ("클투두 종료", self.app.quit)])

    def _popup(self, entries):
        """항목 목록으로 윈도우 메뉴를 만들어 마우스 자리에 띄우고, 고른 것을 Tk 쪽에서 부른다.
        항목: (글, 할 일[, 체크]) · (글, [하위 항목…]) · (글, None) = 흐린 글 · None = 구분선"""
        ns = _tray_ns()
        u, ct = ns.u, ns.ct
        items = {}

        def build(h, es):
            for e in es:
                if e is None:
                    u.AppendMenuW(h, 0x800, 0, None)                  # MF_SEPARATOR
                elif isinstance(e[1], list):
                    sub = u.CreatePopupMenu()
                    build(sub, e[1])
                    u.AppendMenuW(h, 0x10, sub, e[0])                 # MF_POPUP(위 메뉴를 지울 때 같이 지워짐)
                elif e[1] is None:
                    u.AppendMenuW(h, 0x1, 0, e[0])                    # MF_GRAYED
                else:
                    items[len(items) + 1] = e[1]
                    u.AppendMenuW(h, 0x8 if len(e) > 2 and e[2] else 0, len(items), e[0])   # MF_CHECKED
        m = u.CreatePopupMenu()
        cmd = 0
        try:
            build(m, entries)
            if self.test:            # 시험: 만들어 보기만 하고 띄우지 않는다(띄우면 사람이 닫을 때까지 멈춤)
                self.last_menu = [e[0] for e in entries if e]
                return
            pt = ns.W.POINT()
            u.GetCursorPos(ct.byref(pt))
            u.SetForegroundWindow(self.hwnd)                # 이래야 메뉴 밖을 누르면 메뉴가 닫힌다(윈도우 규칙)
            cmd = u.TrackPopupMenu(m, 0x100 | 0x2, pt.x, pt.y, 0, self.hwnd, None)   # TPM_RETURNCMD | TPM_RIGHTBUTTON
            u.PostMessageW(self.hwnd, 0, 0, 0)
        finally:
            u.DestroyMenu(m)
        if cmd in items:
            self.app.root.after(0, items[cmd])

    def remove(self):
        """아이콘을 떼고 창을 지운다(끌 때). added 와 상관없이 늘 NIM_DELETE — 「실패」로 알았지만 실제로는 붙은 아이콘도 떼게"""
        self.alive = False
        for job in (self.job, self.retry_job):
            if job:
                try:
                    self.app.root.after_cancel(job)
                except Exception:
                    pass
        self.job = self.retry_job = None
        try:
            ns = _tray_ns()
            if not self.test:
                ns.sh.Shell_NotifyIconW(2, ns.ct.byref(self._nid()))   # NIM_DELETE
            if self.icon:
                ns.u.DestroyIcon(self.icon)
            _TRAYS.pop(self.hwnd, None)
            ns.u.DestroyWindow(self.hwnd)
        except Exception:
            pass
        self.added = False
        self.icon = None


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
        lab = tk.Label(tw, text=self.text, bg=c["section"], fg=c["fg"], font=a.font("small"), justify="left",
                       padx=a.I(6), pady=a.I(3), relief="solid", bd=1, wraplength=a.I(300))
        lab.pack()
        # 마우스 오른쪽 아래. 모니터 끝을 넘으면 왼쪽·위로 뒤집는다(예전엔 오른쪽 끝 단추 설명이 화면 밖으로 잘렸다).
        # 크기는 라벨이 만들 때 바로 정한 값으로 잰다 — 창은 다음 틈(idle)에 그 자리에 처음 뜬다
        nx, ny = tip_place(x, y, lab.winfo_reqwidth(), lab.winfo_reqheight(), a.work_area(x, y, 1, 1),
                           a.I(10), a.I(16), a.I(6))
        tw.geometry(f"+{nx}+{ny}")


BROKEN = "데이터 파일 형식이 깨졌어요 — 고칠 때까지 저장하지 않아요"


class Store:
    """데이터 파일 읽기·쓰기. 쓰기는 늘 잠금 안에서 최신 파일을 다시 읽고 한 항목만 고친다.
    읽기·쓰기가 안 돼도 위젯은 죽지 않는다: 옛 내용을 그대로 보이고 이유는 머리줄 아래 알림(problem)으로(맥 Store 와 같은 규칙:
    파일이 안 보이면 옛 내용 유지, 형식이 깨졌으면 저장 안 함, 저장 실패는 「저장 실패: …」)."""
    LOCK_WAIT = 1.5      # 잠금은 이만큼만 기다린다(화면이 얼지 않게). 못 잡으면 「다시 눌러 주세요」
    # 같은 파일을 잇달아 못 읽으면 다시 읽는 간격(초)을 늘린다: 처음 다섯 번은 1초(tick 마다), 그다음 2초·5초, 그 뒤로는 30초.
    # 파일이 바뀌면(stamp) 바로 다시 읽는다. 예전엔 매초 다시 읽으며 매번 기록 한 줄 + 50ms 멈춤이 끝없이 이어졌다(12/10 검토)
    RETRY_GAPS = (1, 1, 1, 1, 1, 2, 5)
    RETRY_LATE = 30
    FAIL_NOTICE_AFTER = 5    # 이만큼 잇달아 못 읽으면(약 5초) 머리줄 알림 — 한 번도 못 읽었으면 첫 실패부터

    def __init__(self):
        self.path = core.DATA
        self.data = {"categories": list(core.DEFAULT_CATS), "items": []}
        self.problem = None      # 머리줄 아래 빨간 알림(깨짐·연결 끊김·저장 실패). 다시 잘 읽으면 지운다
        self.offline = False     # 데이터 위치(드라이브)에 닿지 않음 → tick 이 recover() 로 다시 해 본다
        self.stamp = None
        self.notify = lambda text: dlog(f"알림: {text}")   # 잠깐 알림(App 이 화면 알림으로 바꿔 끼운다)
        self._fail_kind = None   # 읽기 실패 기억: 종류(오류 이름, 번호) · 잇달은 횟수 · 그때 파일 stamp · 다음에 다시 읽을 때(monotonic)
        self._fail_same = 0
        self._fail_run = 0
        self._fail_stamp = None
        self._next_try = 0.0
        self._ensure_file()
        self.reload(force=True)

    def _stamp(self):
        try:
            st = os.stat(self.path)
            return (st.st_mtime_ns, st.st_size)
        except OSError:
            return None

    def place_ok(self):
        """데이터 폴더가 있는 드라이브에 닿는지. 구글 드라이브(G:)·네트워크 드라이브가 아직 안 붙었거나 USB 를 뺐으면 False"""
        folder = os.path.dirname(os.path.abspath(self.path))
        if os.path.isdir(folder):
            return True
        drive = os.path.splitdrive(folder)[0]
        return not drive or os.path.isdir(drive + os.sep)

    def _go_offline(self):
        if not self.offline:
            dlog(f"데이터 위치에 닿지 않음: {self.path}")
        self.offline = True
        self.problem = f"데이터 위치({os.path.dirname(self.path)})를 열 수 없어요 — 연결되면 다시 읽어요"
        return True

    def _ensure_file(self):
        """데이터 파일이 없으면 빈 파일을 만든다(처음 켤 때). 위치에 닿지 않으면 만들지 않고 알림만.
        닿는데 못 만들면 「저장 실패: …」 알림 + offline 으로 두어 tick 의 recover() 가 만들어질 때까지 다시 해 본다."""
        if os.path.exists(self.path):
            return
        if not self.place_ok():
            self._go_offline()
            return
        try:
            with core.locked(timeout=self.LOCK_WAIT):
                if not os.path.exists(self.path):
                    core.save({"categories": list(core.DEFAULT_CATS), "items": []})
        except core.Busy:
            pass                                    # 다른 쪽이 지금 쓰는 중 → 곧 생긴다(tick 이 읽음)
        except OSError as ex:
            if not self.place_ok():
                self._go_offline()
            else:
                # 드라이브는 닿는데 아직 못 만듦(예: G:\ 는 붙었는데 「내 드라이브」 폴더가 늦게 보임) → offline 으로 두어
                # tick 이 recover() 로 3초마다 다시 만들어 보게 한다. 안 그러면 폴더가 (파일 없이) 나중에 생겨도 파일이 안 생기고
                # 「저장 실패」 알림이 항목을 고칠 때까지 남는다(12/10 2차 R1 검증). 같은 실패는 기록을 한 번만.
                text = f"저장 실패: {ex}"
                if self.problem != text:
                    dlog(f"데이터 파일 만들기 실패(3초마다 다시 해 봄): {ex!r}")
                self.problem = text
                self.offline = True

    def reload(self, force=False):
        """파일이 바뀌었으면 다시 읽는다. 화면을 다시 그릴 일이 생기면 True"""
        s = self._stamp()
        if s is None:
            # 파일이 안 보임: 옛 내용을 그대로 둔다(맥과 같게 — 빈 목록으로 바꾸지 않는다).
            # 드라이브째 안 보이면 알림을 띄우고, tick 이 recover() 로 다시 닿기를 기다린다.
            if not self.offline and not self.place_ok():
                return self._go_offline()
            return False
        if not force and s == self.stamp:
            return False
        if not force and self._fail_run and s == self._fail_stamp and time.monotonic() < self._next_try:
            return False         # 같은 파일을 방금 못 읽었음 → 정한 간격까지 기다린다(파일이 바뀌면 바로 다시)
        try:
            if os.path.isdir(self.path):     # 「data」·CLTODO_DATA 에 폴더까지만 적음 — 열어 보지 않는다(윈도우는 50ms 멈춤)
                raise IsADirectoryError(21, "파일이 아니라 폴더예요", self.path)
            d = core.load()
            if not isinstance(d, dict) or not isinstance(d.get("items"), list):
                raise ValueError("items")
        except OSError as ex:
            # 못 읽음(다른 쪽이 쓰는 중·잡고 있음·드라이브가 막 빠짐): 옛 내용 그대로. stamp 를 안 바꿔 다음에 다시 읽는다
            if not self.place_ok():
                return self._go_offline()
            return self._read_failed(s, ex)
        except Exception:                            # JSON·글자가 깨짐(ValueError) 등
            self._read_ok()
            self.stamp = s
            if self.problem != BROKEN:
                dlog("데이터 파일 형식이 깨짐 → 고칠 때까지 저장 안 함")
            self.problem = BROKEN
            return True
        self._read_ok()
        self.stamp, self.data = s, d
        self.problem, self.offline = None, False
        return True

    def _read_ok(self):
        """읽기가 됐음 → 실패 기억을 지운다(알림은 부른 쪽이 지운다)"""
        if self._fail_run:
            dlog(f"다시 읽힘({self._fail_run}번 잇달아 못 읽은 뒤)")
        self._fail_kind, self._fail_same, self._fail_run, self._fail_stamp, self._next_try = None, 0, 0, None, 0.0

    def _read_failed(self, s, ex):
        """다시 읽기가 OSError 로 실패. 같은 실패는 기록을 처음·10·100번째, 그 뒤 1000번째마다만 남기고(종류가 바뀌면 다시 처음),
        다시 읽는 간격을 늘린다(RETRY_GAPS). 한 번도 못 읽었으면 첫 실패부터, 아니면 FAIL_NOTICE_AFTER 번 잇달아 못 읽으면
        머리줄 알림 — 경로가 폴더면 고치는 법을 알린다. 다시 그릴 일이 생기면 True"""
        kind = (type(ex).__name__, getattr(ex, "winerror", None) or ex.errno)
        if kind != self._fail_kind:
            self._fail_kind, self._fail_same = kind, 0
        self._fail_same += 1
        self._fail_run += 1
        self._fail_stamp = s
        n, run = self._fail_same, self._fail_run
        gap = self.RETRY_GAPS[run - 1] if run <= len(self.RETRY_GAPS) else self.RETRY_LATE
        self._next_try = time.monotonic() + gap - 0.25      # tick(1초)이 조금 일찍 와도 그 tick 에 읽게
        if n == 1 or n in (10, 100) or n % 1000 == 0:
            dlog(f"읽기 실패 {n}번째(같은 실패는 10·100번째, 그 뒤 1000번째마다만 적음 · 다음은 {gap}초 뒤): {ex!r}")
        before = self.problem
        if isinstance(ex, PermissionError):
            why = "다른 프로그램이 파일을 잡고 있거나 권한이 없음"
        else:
            why_f = getattr(core, "_why", None)
            why = why_f(ex) if why_f else (ex.strerror or str(ex))
        if isinstance(ex, IsADirectoryError) or os.path.isdir(self.path):
            self.problem = self.folder_problem()
        elif self.stamp is None:
            self.problem = f"데이터 파일을 읽지 못했어요({why}) — 다시 읽는 중이에요"
        elif run >= self.FAIL_NOTICE_AFTER:
            self.problem = f"데이터 파일을 지금 못 읽어요({why}) — 마지막으로 읽은 내용이에요"
        return self.problem != before

    def folder_problem(self):
        """데이터 경로가 파일이 아니라 폴더일 때 알림(어디를 고치면 되는지까지)"""
        if os.environ.get("CLTODO_DATA"):
            fix = "CLTODO_DATA에 파일 이름(todos.json)까지 적어 주세요"
        elif os.path.normcase(os.path.abspath(self.path)) == os.path.normcase(
                os.path.abspath(os.path.join(core.SUPPORT, "todos.json"))):
            fix = "그 자리의 폴더를 옮기거나 이름을 바꿔 주세요"
        else:
            fix = 'config.json "data"에 파일 이름(todos.json)까지 적어 주세요'
        return f"데이터 위치가 폴더예요({self.path}) — {fix}"

    def recover(self):
        """(데이터 위치가 끊겼을 때 tick 이 몇 초마다) 다시 닿으면 파일을 (없으면 만들고) 다시 읽는다. 다시 그릴 일이 생기면 True.
        닿으면 곧바로 offline 을 풀고 「데이터 위치(…)」 알림도 지운다: 첫 읽기만 여기서 강제로 하고(파일이 그대로여도 다시 읽어
        알림이 풀리게), 그 뒤 읽기는 tick 의 보통 reload() 가 stamp 비교·간격(RETRY_GAPS·RETRY_LATE)대로 한다. 읽기가 실패하면
        알림은 _read_failed 규칙대로. 예전엔 읽기가 실패하면 offline 이 안 풀려 3초마다 강제로 다시 읽었다(간격 무시 — 12/10 2차)"""
        if not self.place_ok():
            return False
        before = self.problem
        self.offline = False
        if self.problem and self.problem.startswith("데이터 위치("):
            self.problem = None
        self._ensure_file()
        return self.reload(force=True) or self.problem != before

    def mutate(self, fn):
        """잠그고 → 최신 파일을 다시 읽고 → fn 적용 → 바뀌었으면 원자적으로 쓴다(맥 mutate 와 같은 규칙).
        저장했거나 바꿀 게 없었으면 True, 못 했으면 False — 이유는 알림으로(위젯은 죽지 않는다)."""
        try:
            with core.locked(timeout=self.LOCK_WAIT):
                try:
                    d = core.load()
                    if not isinstance(d, dict) or not isinstance(d.get("items"), list):
                        raise ValueError("items")
                except OSError:
                    raise
                except Exception:                    # 파일이 깨짐 → 고칠 때까지 저장하지 않는다
                    self.problem = BROKEN
                    return False
                if fn(d) is not False:
                    core.save(d)
        except core.Busy:
            self.notify("다른 곳에서 저장 중이에요 — 다시 눌러 주세요")
            return False
        except OSError as ex:
            if not self.place_ok():
                self._go_offline()
            elif os.path.isdir(self.path):           # 「Permission denied」 대신 고치는 법을
                self.problem = self.folder_problem()
                dlog(f"저장 실패(경로가 폴더): {ex!r}")
            else:
                self.problem = f"저장 실패: {ex}"
                dlog(f"저장 실패: {ex!r}")
            return False
        self.reload(force=True)
        return True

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
        return self.mutate(f)

    def add(self, cat, title, due=None, memo="", status="todo"):
        """새 항목. 저장했으면 id, 못 했으면 None"""
        iid = uuid.uuid4().hex[:6]

        def f(d):
            d["items"].append({"id": iid, "cat": cat, "title": title, "due": due, "status": status, "memo": memo,
                               "created": core.now_iso(), "done_at": core.now_iso() if status == "done" else None})
        return iid if self.mutate(f) else None

    def delete(self, iid):
        def f(d):
            n = len(d["items"])
            d["items"] = [i for i in d["items"] if i.get("id") != iid]
            return len(d["items"]) != n
        return self.mutate(f)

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
    # 상태 기본값(__init__ 이 바꾸는 것도 있다 — App.__new__ 로 만든 시험용 앱도 그대로 돌게 클래스에 둔다)
    _reveal = False          # 편집 칸을 막 열었음 → 다음 그리기에서 칸이 보이게 스크롤(draw_body)
    _ed_span = None          # 그린 편집 칸의 (위, 아래) 캔버스 y(위아래 여백 포함)
    _fake_popup = False      # 시험: 메뉴를 띄우지 않고 항목 글만 last_popup 에
    last_popup = None
    _give_back_job = None    # 캐릭터 메뉴가 닫힌 뒤 앞 창을 쓰던 창으로 돌려줄 예약(popup)
    _give_back_args = None   # 그 예약의 (캐릭터 바깥 창, 쓰던 창)
    _update_pos = 0          # 「업데이트」를 누른 때의 debug.log 크기(그 뒤에 붙은 결과 줄만 본다)
    _update_watch = None     # 띄운 get.ps1 지켜보기 dict(h 핸들, pid, pos, until·next = monotonic) — tick 이 2초마다
    _boot_watch = None       # 켠 뒤 2분: 메뉴 「업데이트」로 다시 켜졌으면 설치가 남기는 결과 줄을 한 번 알린다

    def __init__(self, selftest=False, demo=False):
        global _log_on
        self.selftest = selftest
        self.demo = demo             # 시연(영상 찍기): 저장은 안 하지만 움직임은 진짜처럼
        _log_on = not selftest
        self._notice = None          # 머리줄 아래 잠깐 알림 (글, 사라질 시각, 빨간색?) — flash()
        self._update_state = None    # 메뉴 「업데이트」: None · "busy" · (pid, 핸들) · "fail"(다른 스레드가 남기고 tick 이 봄)
        self._update_quiet = 0.0     # 띄운 뒤 이 시각까지는 다시 눌러도 또 띄우지 않는다(설치가 위젯을 껐다 켤 때까지)
        if not (selftest or demo) and installed_copy():
            self._boot_watch = dict(pos=debug_log_size(), until=time.monotonic() + 120, next=time.monotonic() + 3)
        self._fake_popup = selftest  # 시험: 메뉴를 띄우지 않는다(띄우면 사람이 닫을 때까지 멈춤) — 항목 글만 last_popup 에
        self._closing = False
        self.store = Store()         # 데이터 위치가 없거나 잠겨 있어도 죽지 않는다(알림만)
        self.store.notify = self.flash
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
        self._sy_steps = 0
        self._scrolling = False
        self._pet_paused = False     # (윈도우) 같은 모니터에 전체 화면 앱·게임 → 캐릭터 움직임만 멈춤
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
            px, py = self._pet_start(side)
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
        # 스크롤 막대 끌기: 한 번만 붙인다(예전엔 막대를 그릴 때마다 붙여 Tcl 명령이 쌓였다 — 12/10 점검)
        self.cv.tag_bind("sb", "<B1-Motion>", self._sb_drag)
        self.cv.tag_bind("sb", "<Button-1>", self._sb_press)
        self.tip = Tip(self)
        r.bind_all("<MouseWheel>", self._wheel)
        r.bind_all("<Button-4>", lambda e: self._wheel(e, 120))
        r.bind_all("<Button-5>", lambda e: self._wheel(e, -120))
        try:   # Tk 9(윈도우): 터치패드 두 손가락 스크롤은 <MouseWheel> 이 아니라 이 이벤트로 온다(Tk 8.6 에는 없는 이벤트)
            r.bind_all("<TouchpadScroll>", self._touch)
        except tk.TclError:
            pass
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
        # 창 닫기 요청(Alt+F4·/F 없는 taskkill)은 끄지 않는다(윈도우) — 끄면 지킴이가 「사용자가 끔」으로 보고 다시 안 켠다
        r.protocol("WM_DELETE_WINDOW", self._close_request if WIN else self.quit)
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
        """지금 보이는 창: 캐릭터 창이 떠 있으면 그 창, 아니면 목록 창(캐릭터 창이 부서졌으면 목록 창)"""
        pw = self.petwin
        if self._pet_shown and pw is not None:
            try:
                if pw.winfo_exists():
                    return pw
            except tk.TclError:
                pass
        return self.root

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

    # ---- 모니터: 주 화면(winfo_screenwidth)이 아니라 창이 있는 모니터의 작업 영역 기준(맥 panel.screen.visibleFrame).
    #      예전엔 오른쪽 모니터에서 캐릭터를 펴면 주 모니터로 튀고, 화면 아래쪽에서 펴면 아래가 잘렸다(12/10 점검)
    def work_area(self, x=None, y=None, w=1, h=1):
        """창(기본: 지금 창)이 있는 모니터 — 어디에도 없으면 가장 가까운 모니터 — 의 작업 영역 (L, T, R, B).
        윈도우가 아니거나 못 구하면 주 화면 전체"""
        if x is None:
            x, y, w, h = self.geo()
        a = monitor_work_area(x, y, w, h)
        if a:
            return a
        r = self.root
        return 0, 0, r.winfo_screenwidth(), r.winfo_screenheight()

    def _pet_start(self, side):
        """캐릭터로 켤 때 자리: 기억한 자리(pet_xy). 어느 화면에도 없으면(모니터를 뺐음) 목록 창 오른쪽 위"""
        r = self.root
        fallback = (r.winfo_x() + r.winfo_width() - side, r.winfo_y())
        try:
            px, py = (int(v) for v in self.ui.get("pet_xy"))
        except (TypeError, ValueError):
            return fallback
        if not on_some_screen(px, py, side, side):
            dlog(f"기억한 캐릭터 자리가 어느 화면에도 없음({px},{py}) → 목록 창 오른쪽 위로")
            return fallback
        return px, py

    def ensure_on_screen(self):
        """(윈도우) 창이 어느 모니터에도 없으면(모니터를 뺌·해상도 바뀜) 가장 가까운 모니터 작업 영역 안으로 옮긴다.
        캐릭터는 펴지 않고 그대로 옮긴다. 움직이는 중·끌어 크기 바꾸는 중에는 두고 다음에. 옮겼으면 True"""
        if not WIN or self._anim or getattr(self, "_rs", None):
            return False
        x, y, w, h = self.geo()
        if w < 2 or h < 2 or on_some_screen(x, y, w, h):
            return False
        L, T, R, B = self.work_area(x, y, w, h)
        nx, ny = max(L, min(x, R - w)), max(T, min(y, B - h))
        dlog(f"창이 어느 화면에도 없음({x},{y} {w}x{h}) → 가까운 화면 안({nx},{ny})으로")
        self.set_geo(nx, ny)
        self._remember()
        return True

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
            a["right"](e)                    # 항목 줄 → 항목 메뉴(그대로)
        elif WIN and e.widget is self.hc:
            # (윈도우만) 머리줄(전체·접힘)·바 어디든 오른쪽 클릭 = ⋯ 메뉴(맥은 메뉴 막대 아이콘이 그 구실)
            self.tip.hide()
            self.menu(e.x_root, e.y_root)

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
        # 쌓는 순서: 머리줄 · (알림) · 선 · 본문 — 바뀔 때만 다시 쌓는다
        ban = self.banner()
        want = ("p" if ban else "") + ("" if mini else "b")
        if getattr(self, "_stack", None) != want:
            for w in (self.problem, self.div, self.cv):
                w.pack_forget()
            if ban:
                self.problem.pack(fill="x", padx=self.I(14), pady=(0, self.I(5)))
            if not mini:
                self.div.pack(fill="x")
                self.cv.pack(fill="both", expand=True)
            self._stack = want
        if ban:   # 긴 알림(데이터 위치 경로 등)은 창 폭에서 줄을 바꾼다
            self.problem.configure(text=ban[0], bg=self.c["bg"], fg=self.c["red" if ban[1] else "blue"],
                                   font=self.font("smallBold"), wraplength=max(self.I(80), W - 2 * self.I(14)))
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
            if WIN:   # 바에도 맨 오른쪽 ⋯ — 전체 모드와 같은 자리라 − 단추가 모드를 바꿔도 안 옮겨 간다(맥은 메뉴 막대에 메뉴)
                btn("ellipsis", self.menu, "메뉴 (글자 크기·투명도·자동 실행…)")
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
        self._ed_span = None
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
        reveal, self._reveal = self._reveal, False
        view = cv.winfo_height()
        if self.mode == "full" and view > 1:
            self._scroll_to(max(0, min(y_view, total - view)))
            if reveal and self.editor and self._ed_span:
                # 막 연 편집 칸(＋ 새 항목·고치기)이 보이는 영역 밖이면 칸 전체(길면 위끝)가 보이게 최소한으로 스크롤.
                # 예전엔 할일이 많으면 칸이 화면 밖에서 열려 쓰는 줄이 안 보였다(12/10 selftest 「안내 글」 실패)
                cur = cv.canvasy(0)
                ny = max(0, min(reveal_y(cur, view, *self._ed_span), int(total + 0.5) - view))
                if ny != cur:
                    self._sy_target = None                  # 굴러가던 휠 스크롤은 멈춘다
                    self._scroll_to(ny)
        elif reveal and self.mode == "full" and self.editor:
            self._reveal = True                             # 캔버스 크기가 아직 안 정해짐 → 다음에 그릴 때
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
        end = y + 2 * pad + h + self.P(S["edit_py"])
        self._ed_span = (y - self.P(S["edit_py"]), end)     # 칸 + 위아래 여백(막 열었을 때 보이게 스크롤하는 범위)
        return end

    # ---- 스크롤(부드럽게) · 얇은 막대
    SCROLL_MAX_STEPS = 60      # 부드러운 스크롤은 어떤 일이 있어도 이만큼(약 1초) 안에 끝난다
    _SBX = dict(left=None, right=None, tip=None, drag=False, double=None)   # 막대를 눌러도 아래 항목이 안 눌리게

    def _scroll_to(self, y):
        """목록 맨 위를 y(px)로. Tk 는 스크롤 영역 높이를 정수로 반올림해 쓰므로 같은 수로 나눠야 딱 그 자리에 선다"""
        self.cv.yview_moveto(y / max(1, int(self._total + 0.5)))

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
        limit = max(0, int(total + 0.5) - view)            # Tk 가 실제로 갈 수 있는 맨 아래
        self._sy_target = max(0, min(limit, base - step))
        self._sy_steps = 0
        if not self._scrolling:
            self._scrolling = True
            self._scroll_step()

    def _touch(self, e):
        """(Tk 9) 터치패드 두 손가락 스크롤: %D 에 가로(위 16비트)·세로(아래 16비트) 움직임이 같이 온다. 세로만 쓴다.
        단위는 휠과 같다(120 = 한 칸) — 조금씩 자주 온다"""
        try:
            dy = int(e.delta) & 0xFFFF
        except (TypeError, ValueError, AttributeError):
            return
        if dy >= 0x8000:
            dy -= 0x10000
        if dy:
            self._wheel(e, delta=dy)

    def _scroll_step(self):
        """남은 거리의 35%씩(적어도 1px) → 끝에서 느려짐(약 0.12초). 1.5px 안이면 그 자리에 딱 맞추고 끝.
        더 못 가면(맨 끝·창이 줄어듦) 바로 끝, 전체 모드가 아니면 끝, 아무리 길어도 SCROLL_MAX_STEPS 번 안에 끝.
        (예전엔 1px 남짓 남으면 35%가 0px 로 반올림돼 영영 돌았다 — 12/10 점검)"""
        tgt = self._sy_target
        done = True
        try:
            if tgt is not None and self.mode == "full":      # 다른 모드로 바뀌었으면 그냥 끝
                cur = self.cv.canvasy(0)
                gap = tgt - cur
                self._sy_steps += 1
                if abs(gap) < 1.5 or self._sy_steps > self.SCROLL_MAX_STEPS:
                    self._scroll_to(tgt)
                else:
                    step = gap * 0.35
                    if abs(step) < 1:
                        step = math.copysign(1, gap)
                    self._scroll_to(cur + step)
                    done = self.cv.canvasy(0) == cur          # 움직이지 못함 → 끝
            self.draw_scrollbar()
        except tk.TclError:
            done = True
        if done:
            self._sy_target = None
            self._scrolling = False
        else:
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
        self._actions["sbx"] = self._SBX                  # 늘 같은 꼬리표(그릴 때마다 새로 만들면 쌓였다)
        self.rrect(cv, x1 - w, y0, x1, y0 + h, w / 2, self.c["sb"], tags=("sb", "sbx"))

    def _sb_press(self, e):
        self._sy_target = None                             # 부드럽게 가는 중이면 멈춘다(잡은 손이 이긴다)
        self._sb0 = (e.y, self.cv.canvasy(0))

    def _sb_drag(self, e):
        s0 = getattr(self, "_sb0", None)
        view, total = self.cv.winfo_height(), getattr(self, "_total", 0)
        if not s0 or total <= view:
            return
        y0, top0 = s0
        nt = top0 + (e.y - y0) * total / max(view, 1)
        self._scroll_to(max(0, min(total - view, nt)))
        self.draw_scrollbar()

    # ---- 창 높이
    def fit(self, header_h=None, body_h=0):
        """접힘·바는 창 높이를 내용에 맞춘다(그린 값으로 바로 계산 — 맥처럼 재는 순서가 엇갈릴 일이 없다)"""
        if header_h is None:
            self.render()
            return
        if getattr(self, "_rs", None) or self._anim:   # 끄는 중·움직이는 중에는 건드리지 않는다
            return
        extra = self.problem.winfo_reqheight() + self.I(5) if self.banner() else 0
        if self.mode == "full":
            h = self.full_h
        elif self.mode == "mini":
            h = header_h + extra + 2
        else:   # 접힘: 창이 있는 모니터 작업 영역의 85%까지(맥 visibleFrame × 0.85)
            L, T, R, B = self.work_area()
            h = min(header_h + 1 + extra + int(round(body_h)) + 2, int((B - T) * 0.85))
        h = max(int(h), self.I(SPEC["mini_min_h"]))
        cur = self.geo()[3]
        if cur != h:
            dlog(f"높이 맞춤 모드={self.mode} {cur} → {h}")
            self.set_geo(h=h)

    def place_default(self):
        """창이 있는 모니터 작업 영역의 오른쪽 위(맥 「위치 처음으로」와 같게: 오른쪽 12).
        윈도우는 위를 40px(화면 배율만큼) 띄운다 — 최대화한 다른 창의 닫기·최소화 단추를 가리지 않게(맥은 메뉴 막대 아래라 8)"""
        r = self.root
        L, T, R, B = self.work_area()
        top = int(round(40 * self.k)) if WIN else self.I(8)
        w = min(self.I(SPEC["default_w"]), R - L - 24)
        if WIN:   # 작업 영역 아래로 넘치지 않게
            h = max(self.I(120), min(self.I(600), B - T - top - self.I(8)))
        else:
            h = min(self.I(600), B - T - 80)
        x, y = R - w - self.I(12), T + top
        if hasattr(self, "_geo_token"):
            self.set_geo(x, y, w, h)
        else:
            r.geometry(f"{w}x{h}+{x}+{y}")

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
        old = self.mode
        if m == old:
            return
        self._cancel_give_back()             # 캐릭터 메뉴에서 모드를 바꿈 → 펴진 창이 앞 창으로 남게(쓰던 창으로 돌려주지 않음)
        x, y, w, h = self.geo()
        L, T, R, B = self.work_area(x, y, w, h)
        right = x + w / 2 > (L + R) / 2     # 모니터 오른쪽 반에 있으면 오른쪽 위를 붙잡고 줄이고 편다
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
            nw = min(max(nw, self.I(SPEC["min_w"])), R - L)
            nh = self.full_h = min(self.full_h, B - T)     # 맥: 폭·높이는 작업 영역까지, 자리는 그 안으로
            nx = x + w - nw if right else x
            nx = max(L, min(nx, R - nw))
            ny = max(T, min(y, B - nh))      # 화면 아래쪽에서 펴도 아래가 안 잘리게 · 같은 모니터에서
            self._last_w = None
            self.render()                    # 목록을 먼저 보이고(맥: 캐릭터 꾸밈을 먼저 걷음)

            def opened():
                self.render()
                self._remember()             # 펼친 자리를 기억(다음에 켤 때 그 자리)
            self.animate((x, y, w, h), (nx, ny, nw, nh), done=opened)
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
        x, y, w, h = self.geo()
        L, T, R, B = self.work_area(x, y, w, h)
        right = x + w / 2 > (L + R) / 2     # 모니터 오른쪽 반이면 오른쪽 위 기준(맥과 같게)
        if self.mode == "pet":   # 캐릭터 크기만 바뀐다. 펼칠 폭은 같은 비율로 기억
            self.ui["pre_pet_w"] = int((self.ui.get("pre_pet_w") or w) * v / old)
            side = self.I(SPEC["pet"])
            nx = max(L, min(x + w - side if right else x, R - side))     # 커져도 작업 영역 안에
            self.set_geo(x=nx, y=max(T, min(y, B - side)), w=side, h=side)
            self.save_ui()
            self.render()
            self._remember()
            return
        nw = min(max(self.I(SPEC["min_w"]), int(round(w * v / old))), R - L)    # 맥: 작업 영역 폭까지
        self.full_h = min(max(self.I(120), int(round(self.full_h * v / old))), B - T)
        nx = x + w - nw if right else x
        nx = max(L, min(nx, R - nw))
        ny = max(T, min(y, B - self.full_h)) if self.mode == "full" else y     # 커져도 작업 영역 안에
        self.set_geo(x=nx, y=ny, w=nw)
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
        cv.bind("<Motion>", lambda e: self.tip.want(cv, self.pet_tip(), e.x_root, e.y_root))
        cv.bind("<Leave>", lambda e: self.tip.hide())
        cv.bind("<Button-3>", self._pet_rclick)
        return cv

    def _pet_rclick(self, e):
        """(윈도우만) 캐릭터 오른쪽 클릭 = ⋯ 메뉴(머리줄·바와 같은 메뉴). 왼쪽 버튼(누르면 펴기·끌어 옮기기)은 그대로.
        캐릭터 창은 눌러도 앞 창이 안 되므로(NOACTIVATE) 메뉴를 띄우기 전에 앞 창으로 만든다(popup)"""
        if not WIN:
            return
        self.tip.hide()
        self.menu(e.x_root, e.y_root, owner=self.win())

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
            # 닫기 요청(Alt+F4 등)이 와도 이 창만 부서지지 않게(그러면 숨은 목록 창만 남아 먹통) — 목록 창과 같은 처리
            pw.protocol("WM_DELETE_WINDOW", self._close_request if WIN else self.quit)
            pw.bind("<Destroy>", self._pet_destroyed)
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
            win_noactivate(pw)                      # 눌러도 게임·문서 창을 비활성시키지 않게(Alt+F4 도 이 창으로 안 옴)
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

    def _pet_destroyed(self, e):
        """캐릭터 창이 바깥 이유로 부서졌을 때: 다시 만들 수 있게 정리하고 다시 그린다(안 그러면 숨은 목록 창만 남아
        화면에 아무것도 없고, 알림 영역 메뉴도 부서진 창을 만지다 먹통 — 12/10 점검)"""
        if e.widget is not self.petwin:          # 안의 캔버스가 지워질 때도 불린다 — 창 자체일 때만
            return
        was = self._pet_shown
        self.petwin = self.pet = None
        self._pet_shown = False
        if self._closing:
            return
        self._stop_pet()
        dlog("캐릭터 창이 부서짐 → 다시 만듦")
        if was and self.mode == "pet":
            xy = self.ui.get("pet_xy")
            if xy:
                try:
                    self.set_geo(x=int(xy[0]), y=int(xy[1]))
                except (TypeError, ValueError, IndexError, tk.TclError):
                    pass
            self.root.after_idle(self.render)

    def _pet_down(self, e):
        self.tip.hide()
        self._pet_moved = False
        self._pet_released = False
        self._px, self._py = e.x_root, e.y_root
        g = self.geo()
        self._pdx, self._pdy = e.x_root - g[0], e.y_root - g[1]
        if WIN and self._pet_shown:
            if getattr(self, "_pet_watch", None):
                self.root.after_cancel(self._pet_watch)
            self._pet_watch = self.root.after(16, self._pet_drag_watch)

    def _pet_move(self, e):
        if abs(e.x_root - self._px) + abs(e.y_root - self._py) > 4:
            self._pet_moved = True
            self.set_geo(x=e.x_root - self._pdx, y=e.y_root - self._pdy)

    def _pet_drag_watch(self):
        """(윈도우) 캐릭터 끌기 보조. 캐릭터 창은 눌러도 앞 창이 되지 않아서(WS_EX_NOACTIVATE) 빨리 끌어 커서가
        캐릭터 밖(투명한 곳)으로 나가면 움직임·놓기 이벤트가 끊길 수 있다 → 버튼이 눌려 있는 동안은 커서 자리를 직접 읽어
        따라가고, 캐릭터 밖에서 놓아 놓기 이벤트가 안 오면 놓은 것으로 마무리(위치 기억)한다. 이벤트가 잘 오면 같은 일을 한 번 더 할 뿐."""
        self._pet_watch = None
        if not self._pet_shown or self._pet_released:
            return
        if left_button_down():
            x, y = self.root.winfo_pointerxy()
            self._pet_move(type("E", (), {"x_root": x, "y_root": y})())
            self._pet_watch = self.root.after(16, self._pet_drag_watch)
        elif self._pet_moved:     # 놓였는데 놓기 이벤트가 아직 없음 → 조금 기다려도 안 오면 마무리(펼치기는 하지 않는다)
            self._pet_watch = self.root.after(200, lambda: None if self._pet_released else self._pet_up(None))

    def _pet_up(self, e):
        self._pet_released = True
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
        if not once and self._pet_paused and getattr(self, "_pet_last", None):
            # 전체 화면 앱·게임 중(같은 모니터): 멈춘 그림 그대로. 급한 일 수·모양·크기가 바뀔 때만 그 모습으로 다시 그린다
            if self._pet_last[1] != (len(self.store.urgent()), self.square, cv.winfo_width()):
                self.draw_pet(self._pet_last[0])
            self._pet_job = self.root.after(500, self.draw_pet)
            return
        t = time.time() if t is None else t
        ops = []                 # 그릴 도형 (종류, 좌표, 모양) — 끝에서 pet_paint 가 한꺼번에 놓는다

        def put(kind, *xy, **o):
            ops.append((kind, xy[0] if len(xy) == 1 else xy, o))
        side = max(cv.winfo_width(), 40)
        u = side / 76
        n = len(self.store.urgent())
        self._pet_last = (t, (n, self.square, cv.winfo_width()))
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
                put("polygon", tk_smooth_points(x0, y0, x1, y1, rad), smooth=True, fill=fill, outline="")
            else:      # 둥글게: 맥 Buddy 와 같은 원호
                put("polygon", rr_points(x0, y0, x1, y1, rad), fill=fill, outline="")
        sw = (34 - lift / u * 1.6) * u
        # 그림자: 맥은 검정 18% 반투명. 투명색으로 뚫은 창은 반투명을 못 그려 회색 덩어리로 보였다(12/10 점검) →
        # 검정 점을 4개에 1개만 찍는다(점 사이로 바탕이 비침). 타원은 점무늬가 안 먹어서(윈도우 Tk) 꼭짓점으로 그린다
        pts = []
        for i in range(24):
            a_ = 2 * math.pi * i / 24
            pts += [cx + sw / 2 * math.cos(a_), ground + 0.5 * u + 2.5 * u * math.sin(a_)]
        put("polygon", pts, fill="black", stipple="gray25", outline="")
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
                put("oval", ex - 3 * u, ey - h / 2, ex + 3 * u, ey + h / 2, fill=dark, outline="")
            else:      # 급한 일 없음 → 눈웃음
                put("arc", ex - 4 * u, ey - 2 * u, ex + 4 * u, ey + 6 * u, start=20, extent=140,
                              style="arc", outline=dark, width=max(2, round(2.6 * u)))
            put("oval", cx + dx * 1.8 * u - 3.5 * u + look * 0.5, ey + 6 * u,
                           cx + dx * 1.8 * u + 3.5 * u + look * 0.5, ey + 10 * u, fill="#f6947f", outline="")
        if n:
            r0 = 9 * u
            bx, by = side - r0 - 3 * u, r0 + 3 * u
            put("rectangle" if boxy else "oval", bx - r0, by - r0, bx + r0, by + r0, fill="#db2929",
                                                             outline="white", width=max(1, round(1.5 * u)))
            put("text", bx, by, text=str(n), fill="white", font=(FONT, -max(9, round(11 * u)), "bold"))
        pet_paint(cv, ops)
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
        self._reveal = True                  # 칸이 보이는 영역 밖이면 보이게(draw_body)
        self.render()

    def start_new(self, cat):
        dlog(f"새 항목 칸 열림 {cat}")
        col = set(self.ui.get("collapsed", []))
        col.discard(cat)
        self.ui["collapsed"] = sorted(col)
        self.editing = None
        self.new_in = cat
        self._reveal = True                  # 칸이 보이는 영역 밖이면 보이게(draw_body)
        self.render()

    def close_editor(self, rerender=False):
        self.editing = None
        self.new_in = None
        if self.editor:
            self.editor.close()
            self.editor = None
        if rerender:
            self.render()

    # ---- 메뉴: 메뉴마다 하나를 만들어 두고 열 때마다 비우고 다시 채운다(예전엔 열 때마다 새로 만들어 창 자원이 쌓였다 — 12/10)
    def _menu(self, name):
        """다시 쓰는 tk 메뉴(이름마다 하나)"""
        m = getattr(self, name, None)
        if m is None:
            m = tk.Menu(self.root, tearoff=0)
            setattr(self, name, m)
        return m

    def _fill_menu(self, m, entries):
        """메뉴 m 을 비우고 항목으로 다시 채운다(비울 때 tkinter 가 항목 명령도 지운다). 하위 메뉴도 글마다 하나를 다시 쓴다.
        항목: (글, 할 일[, 체크]) · (글, [하위 항목…]) · (글, None) = 흐린 글 · None = 구분선 (알림 영역 메뉴와 같은 꼴)"""
        m.delete(0, "end")
        subs = getattr(m, "_subs", None)
        if subs is None:
            subs = m._subs = {}
        for e in entries:
            if e is None:
                m.add_separator()
            elif isinstance(e[1], list):
                sub = subs.get(e[0])
                if sub is None:
                    sub = subs[e[0]] = tk.Menu(m, tearoff=0)
                self._fill_menu(sub, e[1])
                m.add_cascade(label=e[0], menu=sub)
            elif e[1] is None:
                m.add_command(label=e[0], state="disabled")
            else:
                m.add_command(label=e[0] + ("  ✓" if len(e) > 2 and e[2] else ""), command=e[1])
        return m

    def item_menu(self, e, it):
        """맥 오른쪽 클릭 메뉴와 같은 순서·같은 말"""
        t = dt.date.today()
        es = [("할 일로", lambda: self.act(it, status="todo")),
              ("하는 중으로", lambda: self.act(it, status="doing")),
              ("답 기다림으로", lambda: self.act(it, status="waiting")),
              None,
              ("마감: 오늘", lambda: self.act(it, due=t.isoformat())),
              ("마감: 내일", lambda: self.act(it, due=(t + dt.timedelta(days=1)).isoformat())),
              ("마감 없애기", lambda: self.act(it, due=None)),
              None,
              ("안 끝난 걸로" if is_done(it) else "끝냄", lambda: self.act(it, status="todo" if is_done(it) else "done")),
              ("고치기", lambda: self.start_edit(it.get("cat"), it)),
              ("제목 복사", lambda: self.copy(it.get("title", "")))]
        if it.get("memo"):
            es.append(("제목·메모 복사", lambda: self.copy(it.get("title", "") + "\n" + it["memo"])))
        es.append(("삭제", lambda: (self.store.delete(it["id"]), self.render())))
        self.popup(self._fill_menu(self._menu("_item_menu"), es), e.x_root, e.y_root)

    def copy(self, text):
        self.root.clipboard_clear()
        self.root.clipboard_append(text)

    def act(self, it, **kw):
        self.store.set_fields(it["id"], **kw)
        self.render()

    def menu_entries(self, tray=False):
        """⋯ 메뉴·알림 영역 메뉴 항목: 맥 메뉴 막대 메뉴와 같은 항목·같은 순서(AppController.menuNeedsUpdate).
        tray=True: 알림 영역 메뉴(맨 위 「위젯 숨기기/보이기」)"""
        a = self
        comp = a.base == "compact" if a.mode in ("mini", "pet") else a.mode == "compact"
        cur = float(a.ui.get("opacity", 1.0))
        if tray:
            visible = a.win().state() != "withdrawn"
            es = [("위젯 숨기기" if visible else "위젯 보이기", lambda: a.toggle_visible(tip=False))]
        elif a.tray and a.tray.added:   # 숨겨도 알림 영역 아이콘으로 다시 부를 수 있을 때만
            es = [("위젯 숨기기 (알림 영역 아이콘으로 다시 보기)", a.toggle_visible), None]
        else:
            es = []
        # 첫 모드 항목: 동작도 라벨과 같은 판단(comp)을 쓴다 — 예전엔 캐릭터·돌아갈 곳=접힘에서 「펴기 (전체 보기)」가 접힘으로 폈다(12/10 2차)
        es += [("펴기 (전체 보기)" if comp else "접기 (오늘·밀린 것만)",
                lambda c=comp: a.set_mode("full" if c else "compact")),
               ("바 펴기" if a.mode == "mini" else "바로 줄이기 (맨 위 한 줄만)",
                lambda: a.set_mode(a.base if a.mode == "mini" else "mini")),
               ("캐릭터 펴기 (전체 보기)" if a.mode == "pet" else "캐릭터로 줄이기 (가장 작게)",
                lambda: a.set_mode("full" if a.mode == "pet" else "pet")),
               ("글자 크기 (Ctrl+= Ctrl+- Ctrl+0)", [(f"{round(v * 100)}%", lambda v=v: a.set_scale(v), abs(v - a.s) < 0.01)
                                                 for v in (0.9, 1.0, 1.15, 1.3, 1.5)]),
               ("투명도", [(f"{round(v * 100)}%", lambda v=v: a.set_opacity(v), abs(v - cur) < 0.01)
                        for v in (1.0, 0.85, 0.7)]),
               ("모양", [(label, lambda v=v: a.set_style(v), a.ui.get("style", "round") == v)
                       for v, label in (("round", "둥글게 (기본)"), ("square", "네모 (개발자 도구)"))]),
               ("위치 처음으로", a.reset_position),
               ("데이터 파일 보기", a.open_folder)]
        if WIN:
            st = startup_state()       # 작업 관리자에서 꺼 둔 것도 그대로 보인다
            es += [None, (startup_label(st), a.toggle_startup, st == "on")]
            if update_script():
                es.append(("업데이트", a.run_update))
        es += [None, ("클투두 종료", a.quit)]
        ver = app_version() if WIN else None
        if ver:                        # 맨 아래 흐린 글: 설치된 판(엄마 PC 원격 확인용)
            es += [None, (f"버전 {ver}", None)]
        return es

    def build_menu(self):
        """⋯ 메뉴를 지금 상태로 채워 돌려준다(띄우지는 않음 — 시험용으로도 씀)"""
        return self._fill_menu(self._menu("_main_menu"), self.menu_entries())

    def menu(self, x=None, y=None, owner=None):
        """⋯ 메뉴를 (x, y)(기본: 마우스 자리)에 띄운다. ⋯ 단추, (윈도우) 머리줄·바·캐릭터 오른쪽 클릭이 모두 이 메뉴"""
        if x is None:
            x, y = self.root.winfo_pointerx(), self.root.winfo_pointery()
        self.popup(self.build_menu(), x, y, owner)

    def popup(self, m, x, y, owner=None):
        """메뉴 m 을 (x, y)에 띄운다(사람이 닫을 때까지 여기서 멈춤). owner: 눌러도 앞 창이 안 되는 창(캐릭터)에서 띄우면
        먼저 그 창을 앞 창으로 — 그래야 메뉴 밖을 누르면 메뉴가 닫힌다(알림 영역 메뉴와 같은 윈도우 규칙).
        그때 쓰던 창을 기억해 두고, 메뉴가 닫힌 뒤 고른 명령이 돌 틈(0.2초)을 주고 캐릭터 창이 아직 앞 창이면 쓰던 창으로 돌려준다
        (win_give_back — Esc·투명도처럼 캐릭터가 그대로인 항목. 목록을 펴거나 바깥을 눌러 앞 창이 바뀌었으면 그대로).
        목록 창(전체·접힘·바)은 누르면 앞 창이 되는 보통 창이라(편집에 키보드가 필요) 메뉴 전에 이미 앞 창 → 돌려주지 않는다(12/10 실기).
        시험(_fake_popup)에서는 띄우지 않고 항목 글만 last_popup 에 남긴다"""
        if self._fake_popup:
            end = m.index("end")
            self.last_popup = [] if end is None else [m.entrycget(i, "label") for i in range(end + 1)
                                                      if m.type(i) not in ("separator", "tearoff")]
            return
        back = None
        if owner is not None:
            back = fg_before_menu(owner)
            old = self._cancel_give_back()       # 앞 메뉴가 닫힌 지 0.2초 안에 다시 띄움(메뉴가 열린 채 캐릭터를 또 오른쪽 클릭 등):
            if back and old and back[1] == back[0]:   # 지금 앞 창은 캐릭터 자신 → 그때 기억한 쓰던 창을 이어 쓴다
                back = (back[0], old[1])          # (안 거두면 새 메뉴가 열려 있는 동안 돌려주기가 돌아 메뉴가 닫힌다)
            win_foreground(owner)
        m.tk_popup(int(x), int(y))
        if back and back[1]:
            self._give_back_args = back
            self._give_back_job = self.root.after(200, self._give_back)

    def _give_back(self):
        """(popup 이 0.2초 뒤) 캐릭터 메뉴가 닫혔음 → 캐릭터 창이 아직 앞 창이면 쓰던 창으로(win_give_back)"""
        back, self._give_back_job, self._give_back_args = self._give_back_args, None, None
        if back and win_give_back(*back):
            dlog("캐릭터 메뉴가 닫힘 → 앞 창을 쓰던 창으로 돌려줌")

    def _cancel_give_back(self):
        """앞 창 돌려주기 예약을 거둔다(목록을 펴거나 탐색기처럼 새 창을 띄우는 명령 — 그 창이 0.2초 안에 앞으로 안 와도 그대로).
        거둔 예약의 (캐릭터 바깥 창, 쓰던 창) 또는 None"""
        job, back = self._give_back_job, self._give_back_args
        self._give_back_job = self._give_back_args = None
        if job:
            try:
                self.root.after_cancel(job)
            except tk.TclError:
                pass
        return back if job else None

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
            if self._anim:   # 펴는 움직임이 끝나며 기본 자리를 덮어쓰지 않게 멈추고 바로 기본 자리로
                self.root.after_cancel(self._anim)
                self._anim = None
        self.place_default()
        self.full_h = self.geo()[3]
        self.render()
        self._remember()

    def toggle_startup(self):
        want = startup_state() != "on"          # 꺼짐·작업 관리자에서 꺼짐 → 켬
        if set_startup(want):
            dlog(f"자동 실행 {'켬' if want else '끔'}")
        else:
            self.flash("자동 실행을 못 바꿨어요")
            self.render()

    UPDATING = "업데이트를 받는 중이에요…"

    def run_update(self):
        """메뉴 「업데이트」(윈도우만): get.ps1 -Update 를 job 밖(WMI)에서 창 없이 띄운다. 묻지 않고 바로.
        get.ps1 이 새 판을 받아 설치 스크립트를 돌리고 위젯을 껐다가 다시 켠다 — 위젯의 자식이면 같이 꺼지므로 job 밖에서.
        설치본(%APPDATA%\\ClTodo\\bin, 시험용 CLTODO_HOME·CLTODO_DATA 없음)에서만 — 메뉴에 안 보여도 한 번 더 확인한다
        (저장소 사본·시험 인스턴스에서 돌면 진짜 설치본을 덮고 사용자의 위젯을 끈다).
        띄운 get.ps1 은 tick 이 2초마다 지켜보다가(최대 10분) 끝나면 결과를 알린다(_watch_update)."""
        ps1 = update_script()
        if (not ps1 or not installed_copy() or self._update_state is not None or self._update_watch
                or time.time() < self._update_quiet):
            return                                 # 띄우는 중·결과를 아직 안 받음(tick 전)·지켜보는 중이면 또 띄우지 않는다
        import subprocess
        import threading
        cmd = subprocess.list2cmdline(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass",
                                       "-File", ps1, "-Update"])
        self._update_state = "busy"
        self._update_pos = debug_log_size()        # 이 뒤에 get.ps1·install.ps1 이 붙이는 결과 줄만 본다
        self._boot_watch = None                    # 결과는 이제 _watch_update 가 알린다(두 번 알리지 않게)
        self.flash(self.UPDATING, secs=120, warn=False)
        self.render()
        dlog(f"업데이트 시작: {cmd}")

        def work():   # 다른 스레드: Tk 는 부르지 않고 결과만 남긴다(tick 이 본다)
            try:
                pid = spawn_outside_job(cmd, HERE, hide=True)
                # 끝났는지·종료 코드를 보려고 바로 핸들을 잡는다(pid 가 다른 프로세스에 다시 쓰이기 전에). 못 잡으면 debug.log 만 본다
                self._update_state = (pid, open_process(pid)) if pid else "fail"
            except Exception:                      # 「busy」로 굳어 다시 못 누르는 일이 없게
                self._update_state = "fail"
        threading.Thread(target=work, daemon=True).start()

    def _update_tick(self):
        """(tick 마다) 메뉴 「업데이트」 진행: 띄운 결과 받기 → 끝날 때까지 지켜보기 · 켠 뒤 결과 줄 보기. 다시 그릴 일이 생기면 True"""
        changed = False
        us = self._update_state
        if us not in (None, "busy"):             # 「업데이트」를 띄운 결과(다른 스레드가 남김)
            self._update_state = None
            if us == "fail":                     # get.ps1 이 아예 못 돎 → 토스트도 없다(위젯만 앎)
                self.flash("업데이트를 못 띄웠어요 — 잠시 뒤 다시 해 주세요", balloon=True)
                changed = True
            else:
                pid, h = us
                dlog(f"업데이트 띄움 pid={pid}" + ("" if h else " (끝나는 것은 못 봄 — debug.log 결과 줄만 봄)"))
                self._update_quiet = time.time() + 90   # 두 번 눌러 업데이트가 겹치지 않게
                now = time.monotonic()
                self._update_watch = dict(h=h, pid=pid, pos=self._update_pos, until=now + 600, next=now + 2)
                if h and self._notice and self._notice[0] == self.UPDATING:
                    self._notice = (self.UPDATING, time.time() + 600, False)   # 끝날 때까지 「받는 중」
        if self._update_watch and time.monotonic() >= self._update_watch["next"]:
            changed = self._watch_update() or changed
        if self._boot_watch and time.monotonic() >= self._boot_watch["next"]:
            changed = self._watch_boot() or changed
        return changed

    def _watch_update(self):
        """(tick, 2초마다) 띄운 get.ps1 이 끝났으면 debug.log 에 새로 붙은 결과 줄로 알린다. 다시 그릴 일이 생기면 True.
        설치가 잘 되면 install.ps1 이 이 위젯을 끄고 새 판을 켜므로, 여기까지 오는 것은 대개 실패·「위젯을 못 끔」뿐이다.
        핸들이 없으면(프로세스를 못 잡음) 결과 줄이 생길 때까지만 본다. 둘 다 10분이 지나면 그만 본다."""
        w = self._update_watch
        now = time.monotonic()
        w["next"] = now + 2
        code = None
        if w["h"]:
            try:
                code = process_exit_code(w["h"])
            except Exception:
                code = None
            if code is None and now < w["until"]:
                return False                                # 아직 도는 중
        line = update_result_line(w["pos"])
        if not w["h"] and line is None and now < w["until"]:
            return False
        self._update_watch = None
        if w["h"]:
            close_handle(w["h"])
        self._update_quiet = 0.0
        out = update_outcome(line, alive=True)
        own = False                                         # 위젯만 아는 실패(결과 줄 없이 끝남 — get.ps1·install.ps1 토스트도 없음)
        if out is None and code not in (None, 0):
            out = (f"업데이트 실패: 알 수 없는 이유(코드 {code}) — update.log 를 봐 주세요", True)
            own = True
        why = f"끝남(코드 {code})" if code is not None else ("결과 줄이 생김" if line else "10분이 지나 그만 봄")
        dlog(f"업데이트 지켜보기: pid {w['pid']} {why} · 결과 줄 {'있음' if line else '없음'}")
        busy = bool(self._notice and self._notice[0] == self.UPDATING)
        if busy:
            self._notice = None
        if out:
            self.flash(out[0], secs=15, warn=out[1], balloon=own)
        return busy or bool(out)

    def _watch_boot(self):
        """(tick, 켠 뒤 2분 동안 3초마다) 메뉴 「업데이트」로 다시 켜졌으면 install.ps1 이 끝에 남기는 결과 줄
        (「업데이트(메뉴): 버전 a → b」, 켠 뒤 최대 30초쯤에 붙음)을 한 번 알린다 — 잘 됐으면 파랗게, 되돌림·문제면 빨갛게.
        다시 그릴 일이 생기면 True"""
        b = self._boot_watch
        now = time.monotonic()
        b["next"] = now + 3
        line = update_result_line(b["pos"])
        if line is None:
            if now >= b["until"]:
                self._boot_watch = None
            return False
        self._boot_watch = None
        out = update_outcome(line)
        if not out:
            return False
        self.flash(out[0], secs=15 if out[1] else 8, warn=out[1])
        return True

    def flash(self, text, secs=4.0, warn=True, balloon=False):
        """머리줄 아래에 잠깐(secs 초) 보이는 알림. 데이터 쪽 알림(store.problem)보다 먼저 보인다. 그리기는 부른 쪽이 한다.
        캐릭터 모드·숨김이면 머리줄이 안 보이므로(캐릭터에 마우스를 올리면 설명 풍선 첫 줄에 보임 — pet_tip),
        balloon=True(위젯만 아는 업데이트 실패 — get.ps1·install.ps1 이 토스트로 알리지 못한 것)면 알림 영역 풍선으로도 한 번 보낸다
        (Shell_NotifyIcon 알림이라 포커스를 뺏지 않고, 방해 금지·조용한 시간은 윈도우가 지킨다)"""
        self._notice = (text, time.time() + secs, warn)
        dlog(f"알림: {text}")
        if balloon and self.tray and not self.selftest and self.list_hidden():
            if self.tray.balloon("클투두", text):
                dlog("알림 영역 풍선으로도 보냄(목록 창이 안 보임)")

    def list_hidden(self):
        """목록 창(머리줄 알림이 그려지는 곳)이 지금 안 보이는지: 캐릭터 모드이거나 숨김(알림 영역 아이콘으로 숨김 등)"""
        if self.mode == "pet":
            return True
        try:
            return self.root.state() == "withdrawn"
        except tk.TclError:
            return True

    def pet_tip(self):
        """캐릭터 설명 풍선 글: 머리줄 알림(banner — 「받는 중」·업데이트 실패·데이터 알림)이 있으면 첫 줄에, 그 밑에 급한 일 제목들
        (없으면 「눌러서 펴기」). 캐릭터 모드에서는 머리줄이 안 보여 알림이 어디에도 안 보였다(12/10 2차)"""
        body = "\n".join("· " + i.get("title", "") for i in self.store.urgent()) or "눌러서 펴기"
        ban = self.banner()
        return f"{ban[0]}\n{body}" if ban else body

    def banner(self):
        """머리줄 아래 알림 (글, 빨간색?) 또는 None — 잠깐 알림 → 데이터 쪽 알림 → 설정 파일 문제 순"""
        n = self._notice
        if n and time.time() < n[1]:
            return n[0], n[2]
        if self.store.problem:
            return self.store.problem, True
        cfg = getattr(core, "CONFIG_PROBLEM", None)   # config.json 을 못 읽어 기본 위치를 쓰는 중(todo.py 가 알려 줌)
        return (cfg, True) if cfg else None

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
        self._cancel_give_back()     # 캐릭터 메뉴에서 눌렀으면 앞 창을 돌려주지 않는다(탐색기 창이 앞으로 와야 함)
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
            if self._ticks % 3 == 0:
                self._check_fullscreen()
            if self._ticks % 5 == 0 and self.win().state() != "withdrawn":
                self.ensure_on_screen()              # 모니터를 빼서 창이 화면 밖에 남았으면 안으로
            if os.path.exists(SHOW_FILE):            # 한 번 더 켜면(시작 메뉴 「클투두」 등) 떠 있는 위젯을 앞으로(맥과 같게)
                try:
                    os.remove(SHOW_FILE)
                except OSError:
                    pass
                dlog("다시 켜기 신호 → 앞으로")
                self.show_widget()
            changed = day_changed
            if self.store.offline:                   # 데이터 위치가 끊겨 있음 → 3초마다 다시 닿는지 본다
                if self._ticks % 3 == 0:
                    changed = self.store.recover() or changed
            elif self.store.reload():
                changed = True
            if self._notice and time.time() >= self._notice[1]:   # 잠깐 알림이 끝남
                self._notice = None
                changed = True
            changed = self._update_tick() or changed
            if changed:
                if self.editing and not any(i.get("id") == self.editing[1] for i in self.store.data["items"]):
                    self.close_editor()               # 고치던 항목이 바깥에서 지워짐
                self.render()
        finally:
            self.root.after(1000, self.tick)

    def _check_fullscreen(self):
        """(윈도우) 캐릭터와 같은 모니터에서 전체 화면 앱·게임이 앞에 있으면 캐릭터 움직임만 멈춘다(그림은 그대로 —
        창은 숨기지 않는다: 맥과 같게 늘 위). 다른 모니터·창 모드 게임이면 그대로 움직인다.
        전체 화면 판정은 fullscreen_app_beside(앞 창이 그 모니터를 다 덮는 전체 화면 모양일 때만 탐색기에 물음 — 제목 줄 있는
        최대화 창은 뺌). 캐릭터 창이 안 보이면 건너뛴다"""
        if self.mode != "pet":
            self._pet_paused = False
            return
        try:
            hidden = (PETWIN and not self._pet_shown) or self.win().state() == "withdrawn"
        except tk.TclError:
            hidden = True
        if hidden:                         # 캐릭터 창이 안 보임(숨김·바꾸는 중) → 확인하지 않는다(탐색기에 묻지도 않음)
            return
        x, y, w, h = self.geo()
        on = fullscreen_app_beside(x, y, w, h)
        if on is None:                     # 잠깐 모름(앞 창 바꾸는 중) → 그대로
            return
        if on != self._pet_paused:
            self._pet_paused = on
            dlog("전체 화면 앱·게임이 같은 모니터 → 캐릭터 움직임 멈춤" if on else "캐릭터 움직임 다시")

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

    def toggle_visible(self, tip=True):
        """위젯 숨기기·보이기(맥 메뉴 막대 「위젯 숨기기/보이기」, 알림 영역 아이콘 왼쪽 클릭).
        tip=False: 알림 영역에서 누른 것(아이콘 자리를 이미 앎) — 「다시 여는 곳」 풍선을 띄우지 않는다"""
        if self.win().state() == "withdrawn":
            self.show_widget()
        else:
            self.hide_widget(tip)

    def show_widget(self):
        """숨긴 위젯을 다시 보이고 앞으로(알림 영역 아이콘·두 번 누르기·시작 메뉴로 다시 켜기)"""
        r = self.win()
        was_hidden = r.state() == "withdrawn"
        self.ensure_on_screen()              # 숨긴 사이 모니터를 뺐으면 보이는 곳으로(캐릭터는 펴지 않고)
        r.deiconify()
        r.lift()
        r.attributes("-topmost", True)
        win_tool_window(r)
        if r is self.root:
            self.round_corners(True)
        else:
            win_noactivate(r)
        if was_hidden:
            dlog("위젯 보이기")

    def hide_widget(self, tip=True):
        self.tip.hide()
        self.win().withdraw()
        dlog("위젯 숨기기")
        if tip:
            self._hide_tip_once()

    def _hide_tip_once(self):
        """처음 숨길 때 한 번만, 다시 여는 곳을 알림 풍선으로 알려 준다(윈도우 11 은 새 아이콘을 ^ 안에 숨겨서 「꺼졌다」로 보이기 쉬움).
        방해 금지·전체 화면·발표 중이면 다음에. 아이콘을 작업 표시줄에 꺼내 뒀으면 안 띄운다."""
        t = self.tray
        if self.selftest or not t or not t.added or self.ui.get("hide_tip_shown"):
            return
        if user_notification_state() != 5 or tray_promoted():      # 5 = 보통(알림 받는 상태)
            return
        text = "아이콘은 작업 표시줄 ^ 안에 있어요"
        if os.path.exists(start_menu_link()):
            text += " · 시작 메뉴 「클투두」로도 다시 열 수 있어요"
        if t.balloon("위젯을 숨겼어요", text):
            dlog("숨김 안내 풍선 띄움(한 번만)")
            self.ui["hide_tip_shown"] = True
            self.save_ui()

    def _close_request(self):
        """창 닫기 요청(Alt+F4·/F 없는 taskkill 등, 윈도우). 끄지 않는다 — 끄기는 메뉴 「클투두 종료」로만
        (코드 0 으로 끝나면 지킴이가 「사용자가 끔」으로 보고 다시 안 켠다). 알림 영역 아이콘이 붙어 있으면 숨기고, 아니면 그대로 둔다."""
        if self.tray and self.tray.added:
            dlog("창 닫기 요청(Alt+F4 등) → 숨김")
            self.hide_widget()
        else:
            dlog("창 닫기 요청(Alt+F4 등) → 무시(알림 영역 아이콘이 없어 숨기면 다시 부를 곳이 없음)")

    def quit(self):
        dlog("종료 메뉴로 끔")
        self._closing = True
        self._remember()
        if self.tray:
            self.tray.remove()
        self.root.destroy()


def mix(a, b, t):
    """색 a 에 색 b 를 t 만큼 섞는다(맥의 반투명 색을 바탕에 섞은 값으로 바꿀 때)"""
    pa = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    pb = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * t) for x, y in zip(pa, pb))


def pet_paint(cv, ops):
    """캐릭터 도형을 놓는다. 매번 지우고 새로 만들지 않고, 만들어 둔 도형의 좌표·모양만 바꾼다.
    Tk 9.0.4 캔버스는 도형을 만들고 지울 때마다 약 80바이트가 새서(종류와 무관), 초당 30번 새로 그리던 때는
    사흘에 4.5GB 까지 불었다(12/29 측정). 도형 구성(눈 모양·배지 유무)이 바뀌면 그 구성의 묶음을 한 번만 만들어 두고
    안 쓰는 묶음은 숨긴다. 구성은 몇 가지뿐이라 더 늘지 않는다."""
    sets = cv.__dict__.setdefault("_pet_sets", {})
    sig = tuple(k for k, _, _ in ops)
    prev = getattr(cv, "_pet_sig", None)
    if prev is not None and prev != sig:
        for i, _ in sets[prev]:
            cv.itemconfigure(i, state="hidden")
    items = sets.get(sig)
    if items is None:
        sets[sig] = [(getattr(cv, "create_" + k)(*xy, **o), o) for k, xy, o in ops]
    else:
        for n, ((i, old), (_, xy, o)) in enumerate(zip(items, ops)):
            cv.coords(i, *xy)
            if o != old:
                cv.itemconfigure(i, **o)
                items[n] = (i, o)
            if prev != sig:
                cv.itemconfigure(i, state="normal")
    cv._pet_sig = sig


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
        self.hint = c["faint"]                               # 빈 칸 안내 글(맥 placeholder)


def idle_call(widget, fn):
    """밀린 이벤트를 다 처리한 다음(after_idle)에 fn — 그때 widget 이 없어졌으면 안 한다"""
    def run():
        try:
            alive = widget.winfo_exists()
        except tk.TclError:
            alive = False
        if alive:
            fn()
    widget.after_idle(run)


def after_ime(widget, fn):
    """누를 때: 조합 중인 한글을 먼저 확정하고, 확정된 글자가 칸에 들어간 다음에 fn(확정할 게 없으면 바로).
    확정된 글자는 IME 메시지 → 키 입력으로 이벤트 줄 끝에 들어오고, after_idle 은 그것까지 다 처리한 뒤에 돈다"""
    if commit_ime(focused_field(widget)):
        idle_call(widget, fn)
    else:
        fn()


class RoundButton(tk.Canvas):
    """둥근 단추(맥 Button). kind: plain(회색) · primary(파랑 흰 글씨).
    누르면 조합 중인 한글을 먼저 확정하고, 단추 안에서 손을 떼면 할 일을 한다(윈도우 단추와 같게) — 누르는 순간 저장하면
    마지막 글자(조합 중이던 「기」)가 빠졌다(12/10 점검). refresh: 할 일 직전에 부를 것(저장: 제목이 생겼는지 다시 봄).
    PRESS=True 면 누르는 순간 한다(메뉴를 여는 단추)"""
    PRESS = False

    def __init__(self, parent, app, ec, text, cmd, kind="plain", pt_h=23, radius=6, padx=11, refresh=None):
        self.app, self.ec, self.text, self.cmd, self.kind = app, ec, text, cmd, kind
        self.refresh = refresh
        self.enabled = True
        self._committed = False
        f = app.font("smallBold" if kind == "primary" else "small")
        self.f = f
        self.h = app.I(pt_h)
        self.w = int(f.measure(text) + 2 * app.P(padx))
        self.r = app.P(radius)
        super().__init__(parent, width=self.w, height=self.h, bg=ec.bg, highlightthickness=0, bd=0, cursor="hand2")
        self.bind("<Button-1>", self._press)
        self.bind("<ButtonRelease-1>", self._release)
        self.draw()

    def _press(self, e):
        if self.PRESS:
            after_ime(self, lambda: self.enabled and self.cmd())
        else:
            self._committed = commit_ime(focused_field(self))

    def _release(self, e):
        if self.PRESS or not (0 <= e.x < self.winfo_width() and 0 <= e.y < self.winfo_height()):
            return                           # 단추 밖에서 놓으면 안 누른 것

        def run():
            if self.refresh:
                self.refresh()
            if self.enabled:
                self.cmd()
        if self._committed:                  # 방금 확정한 글자가 칸에 다 들어간 뒤에
            self._committed = False
            idle_call(self, run)
        else:
            run()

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
    """둥근 테두리 입력 칸(맥 TextField .roundedBorder). 안에 Entry 나 Text 를 담는다. 누르면 테두리가 파래진다.
    hint: 비었을 때 흐리게 보이는 안내 글(맥 placeholder). on_change: 내용이 바뀔 때마다(붙여넣기·되돌리기 포함) 부를 것.
    오른쪽 클릭 = 잘라내기·복사·붙여넣기·모두 선택(여러 줄 칸은 실행 취소도) — 윈도우 입력 칸 기본 메뉴와 같게"""
    HINT_X = 1    # 한 줄 칸(Entry) 글자가 시작하는 자리(테두리 0일 때 Tk 가 1px 띄운다). 여러 줄 칸(Text)은 0

    def __init__(self, parent, app, ec, make, padx=6, pady=3, radius=5, h_pt=None, hint=None):
        """h_pt: 맥 실측 칸 높이(pt). 주면 글꼴 줄 간격과 상관없이 그 높이로 맞추고 글자를 가운데 둔다"""
        self.app, self.ec, self.h_pt = app, ec, h_pt
        self.on_change = None
        self.px, self.py, self.r = app.I(padx), app.P(pady), app.P(radius)
        super().__init__(parent, bg=ec.bg, highlightthickness=0, bd=0, height=10)
        self.inner = make(self)
        self.inner.configure(bd=0, relief="flat", highlightthickness=0, bg=ec.field, fg=ec.fg,
                             insertbackground=ec.fg)
        self.win = self.create_window(self.px, self.py, window=self.inner, anchor="nw")
        self.focused = False
        self.hint = None
        self.inner.bind("<FocusIn>", lambda e: self._focus(True), add="+")
        self.inner.bind("<FocusOut>", lambda e: self._focus(False), add="+")
        self.inner.bind("<Button-1>", self._press_inner, add="+")
        self.inner.bind("<Button-3>", self._context_menu)
        self.bind("<Configure>", lambda e: self.draw())
        self.bind("<Button-1>", self._press_border)
        self._trace = None
        if isinstance(self.inner, tk.Text):     # 바뀜 알림: 여러 줄 칸은 <<Modified>>, 한 줄 칸은 연결 변수
            self.inner.bind("<<Modified>>", self._modified, add="+")
        else:
            self._var = tk.StringVar(self)
            self.inner.configure(textvariable=self._var)
            self._trace = self._var.trace_add("write", lambda *_: self._changed())
            self.bind("<Destroy>", self._destroyed, add="+")
        if hint:
            self.hint = tk.Label(self, text=hint, font=self.inner.cget("font"), bg=ec.field, fg=ec.hint,
                                 bd=0, padx=0, pady=0, cursor="xterm")
            self.hint.bind("<Button-1>", self._press_border)
            self.hint.bind("<Button-3>", self._context_menu)
            self.inner.bind("<KeyRelease>", lambda e: self.update_hint(), add="+")   # 조합을 시작하면 숨긴다
        self.fit()
        self.update_hint()

    def text(self):
        w = self.inner
        return w.get("1.0", "end-1c") if isinstance(w, tk.Text) else w.get()

    def update_hint(self):
        """안내 글: 칸이 비었고 한글을 조합하는 중도 아니면 보인다(맥 placeholder 와 같게 눌러도 안 사라짐)"""
        if not self.hint:
            return
        try:
            show = not self.text() and not (self.focused and ime_composing(self.inner))
            placed = bool(self.hint.winfo_manager())
            if show and not placed:      # 칸 글자 자리(한 줄 칸은 세로 가운데, 여러 줄 칸은 맨 위)
                if isinstance(self.inner, tk.Text):
                    self.hint.place(in_=self.inner, x=self._hint_x(), y=0, anchor="nw")
                else:
                    self.hint.place(in_=self.inner, x=self._hint_x(), rely=0.5, anchor="w")
                self.hint.lift()
            elif placed and not show:
                self.hint.place_forget()
        except tk.TclError:
            pass

    def _hint_x(self):
        """안내 글 왼쪽 끝 = 글자 시작 자리 + 깜빡이는 커서의 오른쪽 반(커서는 글자 시작 자리를 가운데로 그려진다).
        안내 글은 칸 위에 얹은 창이라, 글자 시작 자리에 바로 두면 빈 칸을 눌러도 커서가 가려 안 보였다"""
        w = self.inner
        try:
            iw = int(w.cget("insertwidth"))
        except (tk.TclError, ValueError):
            iw = 2
        return (0 if isinstance(w, tk.Text) else self.HINT_X) + iw - iw // 2

    def _changed(self):
        self.update_hint()
        if self.on_change:
            self.on_change()

    def _destroyed(self, e):
        """칸이 없어질 때 변수 감시를 뗀다(안 떼면 감시 명령이 이 칸을 붙잡아 편집 칸을 열 때마다 쌓인다)"""
        if e.widget is self and self._trace:
            try:
                self._var.trace_remove("write", self._trace)
            except tk.TclError:
                pass
            self._trace = None

    def _modified(self, e=None):
        try:
            if not self.inner.edit_modified():
                return
            self.inner.edit_modified(False)      # 다음에 바뀔 때도 알림이 오게
        except tk.TclError:
            return
        self._changed()

    def _press_border(self, e=None):
        """테두리·안내 글을 누름: 안의 칸으로. 다른 칸에서 한글을 조합하는 중이면 먼저 확정하고(그 글자는 그 칸에) 옮긴다"""
        f = focused_field(self)
        if f is not None and f is not self.inner and commit_ime(f):
            idle_call(self.inner, self.inner.focus_set)
        else:
            self.inner.focus_set()

    def _press_inner(self, e):
        """다른 칸에서 한글을 조합하는 중에 이 칸을 누르면: 그 글자를 먼저 확정해 그 칸에 넣고 나서 이 칸으로 옮긴다
        (바로 옮기면 확정된 글자가 이 칸으로 들어갔다 — Tk 는 키 입력을 처리하는 순간의 칸에 넣는다). 아니면 Tk 기본 누르기"""
        f = focused_field(self)
        if f is None or f is self.inner or not commit_ime(f):
            return None
        w, x, y = self.inner, e.x, e.y

        def later():
            try:   # Tk 기본 누르기와 같은 일: 누른 자리에 커서, 고른 글 풀기, 이 칸으로
                if isinstance(w, tk.Text):
                    w.tk.call("tk::TextButton1", w._w, x, y)
                    w.tag_remove("sel", "1.0", "end")
                else:
                    w.tk.call("tk::EntryButton1", w._w, x)
                    w.selection_clear()
            except tk.TclError:
                w.focus_set()
        idle_call(w, later)
        return "break"

    def _context_menu(self, e):
        """오른쪽 클릭 메뉴(맥은 시스템이 띄운다). 고를 글이 없으면 잘라내기·복사, 클립보드가 비면 붙여넣기를 흐리게"""
        w = self.inner
        commit_ime(focused_field(self))
        text = isinstance(w, tk.Text)
        try:
            has_sel = bool(w.tag_ranges("sel")) if text else bool(w.selection_present())
        except tk.TclError:
            has_sel = False
        try:
            has_clip = bool(w.clipboard_get())
        except tk.TclError:
            has_clip = False

        def do(ev):
            return lambda: (w.focus_set(), w.event_generate(ev))
        es = []
        if text:
            try:
                can_undo = bool(int(w.edit("canundo")))
            except (tk.TclError, ValueError):
                can_undo = True
            es += [("실행 취소", do("<<Undo>>") if can_undo else None), None]
        es += [("잘라내기", do("<<Cut>>") if has_sel else None),
               ("복사", do("<<Copy>>") if has_sel else None),
               ("붙여넣기", do("<<Paste>>") if has_clip else None),
               None,
               ("모두 선택", do("<<SelectAll>>"))]
        self.app.popup(self.app._fill_menu(self.app._menu("_field_menu"), es), e.x_root, e.y_root)
        return "break"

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
        self.update_hint()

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
        self.bind("<Button-1>", lambda e: after_ime(self, self.toggle))     # 조합 중인 한글을 먼저 확정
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
                after_ime(self, lambda k=k: (self.set(k), self.on_change(k)))     # 조합 중인 한글을 먼저 확정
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
    """분류 고르기 단추(맥 Picker 메뉴): 「회사 ⌄」를 누르면(누르는 순간) 분류 목록이 뜬다. 목록 메뉴는 하나를 다시 쓴다"""
    PRESS = True

    def __init__(self, parent, app, ec, cats, value):
        self.cats, self.value = cats, value
        self._menu = None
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
        if self._menu is None:
            self._menu = tk.Menu(self, tearoff=0)
        m = self._menu
        m.delete(0, "end")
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
        self.tf = RoundField(f, a, ec, lambda p: tk.Entry(p, font=a.font("titleRegular")), padx=6, h_pt=25,
                             hint="할 일")
        self.title = self.tf.inner
        self.title.insert(0, (it or {}).get("title", ""))
        self.tf.pack(fill="x")
        # 메모(2~8줄). Enter = 저장, Shift+Enter(또는 Alt+Enter) = 줄바꿈(맥: ↩ 저장, ⌥↩ 줄바꿈), Ctrl+Z = 되돌리기
        self.mf = RoundField(f, a, ec, lambda p: tk.Text(p, font=a.font("memo"), height=2, wrap="word",
                                                         padx=0, pady=0, spacing2=a.I(1.5),
                                                         undo=True, autoseparators=True),
                             padx=6, h_pt=38, hint="세부 메모 (줄바꿈은 Shift+Enter)")
        self.memo = self.mf.inner
        self.memo.insert("1.0", (it or {}).get("memo") or "")
        self.memo.edit_reset()                  # 처음 넣은 메모는 되돌리기로 지워지지 않게
        self.mf.update_hint()
        self.mf.pack(fill="x", pady=(gap, 0))
        self.memo.bind("<KeyRelease>", lambda e: self._grow(), add="+")
        self.memo.bind("<Return>", lambda e: (self.save(), "break")[1])
        for k in ("<Shift-Return>", "<Alt-Return>"):
            self.memo.bind(k, self._newline)
        self.memo.bind("<Tab>", lambda e: self._tab(e, "tk_focusNext"))          # 여러 줄 칸도 Tab 은 다음 칸으로
        self.memo.bind("<Shift-Tab>", lambda e: self._tab(e, "tk_focusPrev"))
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
            b.bind("<Button-1>", lambda e, b=b, n=days: after_ime(b, lambda: self._set_due(n)))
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
        self.save_btn = RoundButton(brow, a, ec, "저장", self.save, kind="primary", refresh=self._can_save)
        self.save_btn.pack(side="right")
        RoundButton(brow, a, ec, "취소", self.cancel).pack(side="right", padx=(0, a.I(8)))
        for w in (self.title, self.due):
            w.bind("<Return>", lambda e: self.save())
        for w in (self.title, self.memo, self.due, f):
            w.bind("<Escape>", lambda e: self.cancel())
        self.title.bind("<KeyRelease>", lambda e: self._can_save(), add="+")
        self.tf.on_change = self._can_save      # 오른쪽 클릭 메뉴로 붙여넣기·잘라내기 해도
        self.mf.on_change = self._grow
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

    def _newline(self, e=None):
        """메모 줄바꿈(Shift+Enter·Alt+Enter). 고른 글이 있으면 지우고 넣는다(Tk 기본 Enter 와 같게)"""
        try:
            self.memo.tk.call("tk::TextInsert", self.memo._w, "\n")
        except tk.TclError:
            self.memo.insert("insert", "\n")
        self.memo.see("insert")
        self._grow()
        return "break"

    def _tab(self, e, which):
        """Tab·Shift+Tab: 다음·앞 칸으로(Tk 기본 칸 옮기기와 같게 — 한 줄 칸으로 가면 글을 다 고른다)"""
        try:
            nxt = e.widget.tk.call(which, e.widget._w)
            if nxt:
                e.widget.tk.call("tk::TabToWindow", nxt)
        except tk.TclError:
            pass
        return "break"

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
        """제목이 있어야 저장. 첫 글자를 조합하는 중이어도 글로 친다(저장을 누르면 확정된 다음에 저장)"""
        ok = bool(self.title.get().strip()) or (focused_field(self.title) is self.title and ime_composing(self.title))
        self.save_btn.set_enabled(ok)
        return ok

    def save(self):
        if not self._can_save():
            return
        a = self.app
        t = self.title.get().strip()
        if not t:     # 조합 중인 글자뿐이고 아직 칸에 안 들어옴(Enter 와 겹침 등) → 이번엔 저장 안 함
            return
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
            ok = a.store.set_fields(self.it["id"], title=t, memo=mv, due=dv, status=self.status, cat=self.cat.get())
        else:
            dlog(f"새 항목 저장 {self.cat.get()}")
            ok = a.store.add(self.cat.get(), t, dv, mv, status=self.status) is not None
        if not ok:    # 저장 못 함(잠김·연결 끊김 등) → 쓰던 글은 그대로 두고 알림만(다시 누르면 된다)
            a.render()
            return
        a.close_editor(rerender=True)

    def cancel(self):
        dlog("편집 취소")
        self.app.close_editor(rerender=True)

    def delete(self):
        if not self.app.store.delete(self.it["id"]):
            self.app.render()
            return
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
    # 기록·자동 실행 상태 읽기(창 없이)
    check("종료 코드를 16진수·이름으로", exit_name(0xC0000005) == "0xC0000005(충돌·접근 위반)"
          and exit_name(-1) == "0xFFFFFFFF(강제 종료)" and exit_name(0) == "0x00000000")
    check("작업 관리자에서 끈 자동 실행을 알아봄(첫 바이트 홀수 = 꺼짐)", startup_disabled(b"\x03\0\0\0")
          and not startup_disabled(b"\x02\0\0\0") and not startup_disabled(None))
    # 데이터 연결: 잠겨 있으면 1.5초만 기다리고 알림(위젯은 안 죽음) · 데이터 드라이브가 없어도 안 죽음
    if WIN:
        lid = st.add(st.cats()[0], "잠금 시험", None, "")
        t0 = time.time()
        with core.locked():
            ok_ = st.set_fields(lid, memo="잠겨 있음")
        waited = time.time() - t0
        ban = app.banner()
        check(f"잠겨 있으면 저장 안 하고 알림({waited:.1f}초 기다림)", ok_ is False and waited < 4
              and ban and "다시 눌러" in ban[0])
        app._notice = None
        st.delete(lid)
        gone = next((f"{c}:\\" for c in "QRSTUVWXYZ" if not os.path.exists(f"{c}:\\")), None)
        if gone:
            keep = core.DATA
            core.DATA = os.path.join(gone, "ClTodo", "todos.json")
            try:
                s2 = Store()
                check(f"데이터 드라이브({gone})가 없어도 안 죽고 알림", s2.offline and "열 수 없어요" in (s2.problem or ""))
                check("드라이브가 없는 동안 저장은 안 함(알림)", s2.add("일", "x") is None and s2.offline)
            finally:
                core.DATA = keep
    # 데이터 경로가 폴더(「data」에 폴더까지만 적음): 머리줄에 고치는 법 · 같은 실패는 기록 한 줄 · 다시 읽는 간격이 늘어남
    # (예전엔 빈 목록에 알림 없이 매초 기록 한 줄 + 50ms 멈춤 — 12/10 검토)
    keep, keep_log = core.DATA, globals()["dlog"]
    folder = os.path.join(os.path.dirname(os.path.abspath(keep)), "selftest-folder.json")
    logs = []
    try:
        os.makedirs(folder, exist_ok=True)
        core.DATA = folder
        globals()["dlog"] = logs.append                 # 시험 중에는 기록을 안 쓰므로 여기서 센다
        s3 = Store()
        first = s3.problem or ""
        for _ in range(6):                              # tick 6번(간격을 기다리지 않고)
            s3._next_try = 0.0
            s3.reload()
        wait, n_run = s3._next_try - time.monotonic(), s3._fail_run
        held = s3.reload() is False and s3._fail_run == n_run      # 간격 안 → 다시 읽지 않음
        s3._fail_stamp = None                                       # 파일이 바뀐 셈 → 간격과 상관없이 바로
        s3.reload()
        fails = [m_ for m_ in logs if m_.startswith("읽기 실패")]
        check(f"데이터 경로가 폴더면 고치는 법을 알림 · 같은 실패 기록은 한 줄({len(fails)}) · 간격이 늘어남({wait:.1f}초)",
              first.startswith("데이터 위치가 폴더예요(") and "파일 이름(todos.json)까지" in first and len(fails) == 1
              and n_run == 7 and 3 < wait <= 5 and held and s3._fail_run == n_run + 1)
    finally:
        core.DATA = keep
        globals()["dlog"] = keep_log
        try:
            os.rmdir(folder)
        except OSError:
            pass
    real_load = core.load

    def bad_load(*a, **k):
        raise PermissionError(13, "Permission denied")
    try:
        core.load = bad_load
        s4 = Store()                                    # 처음부터 못 읽음 → 첫 실패에 바로 알림(빈 목록만 보이지 않게)
        first = s4.problem or ""
        core.load = real_load
        s4.reload(force=True)
        back = s4.problem is None and s4._fail_run == 0
        items4 = list(s4.data["items"])
        core.load = bad_load
        seen = []
        for _ in range(5):                              # 읽던 중에 못 읽음 → 5번 잇달아 못 읽으면 알림(옛 내용 그대로)
            s4.reload(force=True)
            seen.append(s4.problem)
        check("처음부터 못 읽으면 바로 알림 · 다시 읽히면 지움 · 읽던 중엔 5번 잇달아 못 읽어야 알림(옛 내용 그대로)",
              first.startswith("데이터 파일을 읽지 못했어요(") and back and seen[:4] == [None] * 4
              and (seen[4] or "").startswith("데이터 파일을 지금 못 읽어요(") and s4.data["items"] == items4)
    finally:
        core.load = real_load
    # 부드러운 스크롤: 목표에 서면 끝난다(예전엔 1px 남짓 남으면 영영 돌았다 — 12/10) · 터치패드(Tk 9) · 꼬리표 안 쌓임
    app.set_mode("full")
    sids = [st.add(st.cats()[0], f"스크롤 시험 {i}", None, "") for i in range(14)]
    keep_h = app.full_h
    app.full_h = app.I(260)
    app.render()
    r.update()

    def settle():
        end = time.time() + 2
        while app._scrolling and time.time() < end:
            r.update()
            time.sleep(0.01)
    n_act = app._n_action
    res = []
    for d in (-120, -120 * 40, 120 * 40):          # 한 칸 · 맨 아래까지 · 맨 위까지
        app._wheel(type("E", (), {"widget": app.cv, "delta": d})())
        tgt = app._sy_target
        settle()
        res.append((tgt, app.cv.canvasy(0), app._scrolling))
    check(f"휠 스크롤이 목표에 서고 끝남 {res}", all(t is not None and abs(y - round(t)) <= 1 and not s for t, y, s in res))
    y0 = app.cv.canvasy(0)
    app._touch(type("E", (), {"widget": app.cv, "delta": 0xFFC4})())     # 터치패드: 세로 -60(아래로 반 칸)
    settle()
    check(f"터치패드 스크롤 → 아래로 ({y0} → {app.cv.canvasy(0)})", app.cv.canvasy(0) > y0)
    if tk.TkVersion >= 9:   # 진짜 이벤트로도: 묶임 → 처리기까지 닿음(Tk 8.6 에는 이 이벤트가 없다)
        y0 = app.cv.canvasy(0)
        try:
            app.cv.event_generate("<TouchpadScroll>", delta=0xFFC4)
            settle()
            moved = app.cv.canvasy(0)
        except tk.TclError as ex:
            moved = f"오류 {ex}"
        check(f"<TouchpadScroll> 이 묶여 있고 이벤트로 아래로 ({y0} → {moved})",
              "<TouchpadScroll>" in r.bind_all() and isinstance(moved, float) and moved > y0)
    check(f"스크롤해도 꼬리표가 안 쌓임 ({n_act} → {app._n_action})", app._n_action == n_act and not app._scrolling)

    # 막 연 편집 칸이 보이는 영역 밖이면 보이게 스크롤(할일이 많으면 칸이 화면 밖에서 열려 쓰는 줄이 안 보였다 — 12/10)
    def ed_in_view():
        view, cur = app.cv.winfo_height(), app.cv.canvasy(0)
        top, bot = app._ed_span or (-1, -1)
        if bot - top > view:                            # 칸이 보이는 높이보다 길면 위끝
            return abs(cur - top) <= 1, cur
        return app.editor is not None and cur - 1 <= top and bot <= cur + view + 1, cur
    app._scroll_to(10 ** 6)                             # 맨 아래에서 첫 분류 ＋ → 칸은 위쪽 밖
    r.update()
    c0 = app.cv.canvasy(0)
    app.start_new(st.cats()[0])
    r.update()
    up_ok, c1 = ed_in_view()
    app.close_editor(rerender=True)
    app._scroll_to(0)                                   # 맨 위에서 아래쪽 항목 고치기 → 칸은 아래쪽 밖
    r.update()
    low = st.in_cat(st.cats()[0])[-1]
    app.start_edit(st.cats()[0], low)
    r.update()
    down_ok, c2 = ed_in_view()
    app.close_editor(rerender=True)
    r.update()
    check(f"막 연 편집 칸이 보이게 스크롤(위로 {c0:.0f}→{c1:.0f} · 아래로 0→{c2:.0f})",
          up_ok and c1 < c0 and down_ok and c2 > 0)
    for i_ in sids:
        st.delete(i_)
    app.full_h = keep_h
    app.render()
    r.update()
    # 메뉴는 열 때마다 새로 만들지 않는다(12/10: 창 자원이 쌓임)
    m1 = app.build_menu()
    kids, subs = len(r.winfo_children()), len(m1.winfo_children())
    cmds = len(r.tk.call("info", "commands"))
    for _ in range(5):
        m2 = app.build_menu()
    check(f"⋯ 메뉴를 다시 씀(열 때마다 새로 안 만듦 · 하위 메뉴 {subs}→{len(m1.winfo_children())} · "
          f"Tcl 명령 {cmds}→{len(r.tk.call('info', 'commands'))})",
          m2 is m1 and len(r.winfo_children()) == kids and len(m1.winfo_children()) == subs
          and len(r.tk.call("info", "commands")) == cmds
          and "클투두 종료" in [m1.entrycget(i, "label") for i in range(m1.index("end") + 1) if m1.type(i) == "command"])
    # 설명 풍선: 모니터 오른쪽 아래 끝에서도 화면 안(왼쪽·위로 뒤집힘)
    L, T, R, B = app.work_area()
    app.tip.text = "설명 " * 40
    app.tip._show(R - 3, B - 3)
    tw = app.tip.tw
    tw.update()
    tg = (tw.winfo_rootx(), tw.winfo_rooty(), tw.winfo_width(), tw.winfo_height())
    app.tip.hide()
    check(f"오른쪽 아래 끝의 설명 풍선도 작업 영역 안 {tg} ⊂ {(L, T, R, B)}",
          L <= tg[0] and T <= tg[1] and tg[0] + tg[2] <= R and tg[1] + tg[3] <= B)
    # 새 항목 칸: 빈 칸에 흐린 안내 글(맥 placeholder), 쓰면 숨김. 안내 글이 놓였는지(place)로 본다 — 화면에 보이는지
    # (ismapped)는 칸이 보이는 영역 안일 때만 참이라 데이터 양에 따라 달라졌다(12/10). 보이는지는 칸을 보이게 스크롤한 뒤 따로 본다
    app.start_new(st.cats()[0])
    r.update()
    ed = app.editor
    check("빈 제목·메모에 안내 글", ed is not None and ed.tf.hint.winfo_manager() == "place"
          and ed.mf.hint.winfo_manager() == "place")
    if ed:
        check("편집 칸이 보이는 곳에 열려 안내 글이 실제로 보임", ed_in_view()[0] and ed.tf.hint.winfo_ismapped()
              and ed.mf.hint.winfo_ismapped())
        ed.title.insert(0, "안내 글 시험")
        r.update()
        check("글을 쓰면 안내 글 숨김 · 저장 켜짐", ed.tf.hint.winfo_manager() == "" and ed.save_btn.enabled)
    app.close_editor(rerender=True)
    r.update()
    if WIN:   # 바에도 맨 오른쪽 ⋯ → − 단추가 전체·바에서 같은 자리
        def btn_x(tip):
            for tag, a_ in app._actions.items():
                if a_.get("tip") == tip and app.hc.bbox(tag):
                    return app.hc.bbox(tag)[0]
        x_full = btn_x("바로 줄이기 (맨 위 한 줄만)")
        app.set_mode("mini")
        r.update()
        x_mini = btn_x("더 줄이기 (캐릭터만)")
        check(f"− 단추가 전체·바에서 같은 자리 ({x_full}·{x_mini})", x_full is not None and x_full == x_mini)
        app.set_mode("full")
        r.update()
    if WIN:   # 오른쪽 클릭: 머리줄(전체·접힘)·바·캐릭터 = ⋯ 메뉴(윈도우만) · 항목 줄은 그대로 항목 메뉴. 메뉴는 띄우지 않고 글만 본다
        def rev(w, x, y):
            e = type("E", (), {})()
            e.widget, e.x, e.y = w, int(x), int(y)
            e.x_root, e.y_root = w.winfo_rootx() + int(x), w.winfo_rooty() + int(y)
            return e

        def menu_labels():
            m_ = app.build_menu()
            return [m_.entrycget(i, "label") for i in range(m_.index("end") + 1) if m_.type(i) != "separator"]
        got = {}
        for mode_ in ("full", "compact", "mini"):
            app.set_mode(mode_)
            r.update()
            app.last_popup = None
            app._rclick(rev(app.hc, app.P(SPEC["header_px"]) + 2, app.hc.winfo_height() / 2))    # 「할일」 글자 위
            got[mode_] = app.last_popup is not None and app.last_popup == menu_labels()
        app.set_mode("pet")
        r.update()
        app.last_popup = None
        app._pet_rclick(rev(app.pet, 5, 5))
        got["pet"] = (app.mode == "pet" and app.last_popup is not None and app.last_popup == menu_labels()
                      and "캐릭터 펴기 (전체 보기)" in app.last_popup and bool(app.pet.bind("<Button-3>")))
        app.set_mode("full")
        r.update()
        row = next((t_ for t_, a_ in app._actions.items() if a_.get("right") and app.cv.bbox(t_)), None)
        app.last_popup = None
        if row:
            bx = app.cv.bbox(row)
            app._rclick(rev(app.cv, (bx[0] + bx[2]) / 2, (bx[1] + bx[3]) / 2 - app.cv.canvasy(0)))
        got["항목 줄"] = bool(row) and (app.last_popup or [None])[0] == "할 일로"
        check(f"오른쪽 클릭: 머리줄·접힘·바·캐릭터 = ⋯ 메뉴, 항목 줄 = 항목 메뉴 {got}", all(got.values()))
        # 첫 모드 항목(「펴기 (전체 보기)」·「접기 (오늘·밀린 것만)」)은 라벨대로 간다 — 캐릭터·바에서 돌아갈 곳이 접힘이어도 「펴기」는 전체로
        # (12/10 2차: 캐릭터·base=compact 에서 「펴기 (전체 보기)」가 접힘으로 폈다)
        went = {}
        for name_, path_ in (("캐릭터·base=compact", ("compact", "pet")), ("바·base=compact", ("compact", "mini")),
                             ("접힘", ("full", "compact")), ("전체", ("compact", "full"))):
            for mode_ in path_:
                app.set_mode(mode_)
            r.update()
            first_ = next(e_ for e_ in app.menu_entries() if e_ and e_[0] in ("펴기 (전체 보기)", "접기 (오늘·밀린 것만)"))
            first_[1]()
            r.update()
            went[name_] = (first_[0], app.mode)
        check(f"첫 모드 항목은 라벨대로(캐릭터·바·접힘에서 「펴기」 → 전체, 전체에서 「접기」 → 접힘) {went}",
              went == {"캐릭터·base=compact": ("펴기 (전체 보기)", "full"), "바·base=compact": ("펴기 (전체 보기)", "full"),
                       "접힘": ("펴기 (전체 보기)", "full"), "전체": ("접기 (오늘·밀린 것만)", "compact")})
        app.set_mode("full")
        r.update()
    if WIN:   # 「업데이트」는 설치본(%APPDATA%\ClTodo\bin · 시험용 CLTODO_* 없음)에서만 · get.ps1·install.ps1 결과 줄 읽기
        import shutil
        base = os.path.join(os.path.dirname(os.path.abspath(core.DATA)), "selftest-appdata")   # 가짜 APPDATA(시험 폴더 안)
        binp = os.path.join(base, "ClTodo", "bin")
        env0 = {"APPDATA": base}
        keep_dbg = DEBUG_LOG
        try:
            os.makedirs(binp, exist_ok=True)
            open(os.path.join(binp, "get.ps1"), "w").close()
            cases = [update_script(binp, env0) == os.path.join(binp, "get.ps1"),
                     update_script(binp.upper() + os.sep, env0) is not None,          # 대소문자·끝 \ 는 같은 곳
                     update_script(binp, dict(env0, CLTODO_DATA="x")) is None,
                     update_script(binp, dict(env0, CLTODO_HOME="x")) is None,
                     update_script(HERE, env0) is None,                               # 저장소 사본
                     update_script(binp, {}) is None,
                     "업데이트" not in [e[0] for e in app.menu_entries() if e]]        # 시험은 CLTODO_DATA 가 있어 늘 안 보임
            lg = os.path.join(base, "debug.log")
            globals()["DEBUG_LOG"] = lg
            with open(lg, "w", encoding="utf-8") as f:
                f.write("12-10 10:00:00.000 업데이트 실패: 앞 판 줄(누르기 전)\n")
            pos = debug_log_size()
            with open(lg, "a", encoding="utf-8") as f:
                f.write("12-10 10:00:01.000 업데이트: 받는 중(https://x)\n"
                        "12-10 10:00:02.000 업데이트 실패(받기): 원격 이름을 확인할 수 없습니다\n"
                        "12-10 10:00:03.000 알림: 업데이트 실패: 위젯이 남긴 줄\n")
            line = update_result_line(pos)
            outs = [update_outcome(line), update_outcome("이미 설치·업데이트 중이에요."),
                    update_outcome("업데이트(메뉴): 버전 a (새 버전 b 은 안 켜져서 되돌림)"),
                    update_outcome("업데이트(메뉴): 버전 a → b — 문제: 바로 가기"),
                    update_outcome("업데이트(메뉴): 버전 a → b", alive=True), update_outcome(None)]
            cases += [line == "업데이트 실패(받기): 원격 이름을 확인할 수 없습니다",
                      outs[0] == (line, True),
                      outs[1] == ("업데이트 실패: 이미 설치·업데이트 중이에요.", True),
                      outs[2] is not None and outs[2][1] and outs[2][0].startswith("업데이트 실패: 버전 a ("),
                      outs[3] is not None and outs[3][1] and outs[3][0].startswith("업데이트 실패: 버전 a → b — 문제:"),
                      outs[4] == ("업데이트했어요: 버전 a → b — 다시 켜면 새 버전이에요", False),
                      outs[5] is None]
            check(f"「업데이트」는 설치본에서만(시험용 CLTODO_*·저장소 사본은 안 보임) · 결과 줄 읽기 "
                  f"(틀린 것 {[i for i, c in enumerate(cases) if not c]})", all(cases))
        finally:
            globals()["DEBUG_LOG"] = keep_dbg
            shutil.rmtree(base, ignore_errors=True)
    if WIN:   # 전체 화면 판정: 앞 창이 캐릭터 모니터를 다 덮을 때만 탐색기(SHQueryUserNotificationState, 동기)에 묻는다
        g_ = app.geo()
        pm = _monitor_of(*g_)
        mapi = _mon_api()
        mi = mapi.MI()
        mi.cbSize = mapi.ct.sizeof(mi)
        mapi.u.GetMonitorInfoW(pm, mapi.ct.byref(mi))
        mr = (mi.rcMonitor.left, mi.rcMonitor.top, mi.rcMonitor.right, mi.rcMonitor.bottom)
        # 진짜 경계 없는 전체 화면(게임·F11 브라우저·영상)은 WS_POPUP 이라 사각형이 모니터와 같다(테두리만큼 넘쳐도 WS_POPUP 이면 후보).
        # 제목 줄 있는 최대화 창은 작업 표시줄 자리가 없는 모니터(자동 숨김·둘째 모니터)에서 ±8px 로 모니터를 다 덮어도 묻지 않는다(12/10 2차)
        full = dict(hwnd=1, cls="UnityWndClass", ours=False, rect=mr, mon=pm, mon_rect=mr, style=WS_POPUP, zoomed=False)
        over8 = (mr[0] - 8, mr[1] - 8, mr[2] + 8, mr[3] + 8)
        maxed = dict(full, cls="Chrome_WidgetWin_1", style=WS_OVERLAPPEDWINDOW, zoomed=True)
        asked, state = [], [3]
        keep_fg, keep_uns = _fg_info, user_notification_state
        res = {}
        try:
            real_fg = keep_fg()                         # 진짜 앞 창 정보(이 프로세스 안에서만 — 탐색기에 묻지 않음)
            globals()["user_notification_state"] = lambda: asked.append(1) or state[0]
            for name, info, st_ in (("전체 화면", full, 3),
                                    ("테두리가 모니터 밖으로 8px(WS_POPUP 경계 없는 창)", dict(full, rect=over8), 3),
                                    ("최대화된 WS_POPUP 창", dict(full, zoomed=True), 3),
                                    ("제목 줄 있는 최대화 창 · 작업 표시줄 없는 모니터(±8)", dict(maxed, rect=over8), 2),
                                    ("최대화(아래가 덜 덮임)", dict(maxed, rect=(mr[0] - 8, mr[1] - 8, mr[2] + 8, mr[3] - 40)), 3),
                                    ("WS_POPUP 창이 아래를 덜 덮음", dict(full, rect=(mr[0], mr[1], mr[2], mr[3] - 40)), 3),
                                    ("바탕 화면", dict(full, cls="WorkerW"), 3), ("작업 표시줄", dict(full, cls="Shell_TrayWnd"), 2),
                                    ("우리 창", dict(full, ours=True), 3), ("다른 모니터", dict(full, mon=(pm or 0) + 1), 3),
                                    ("앞 창 없음", None, 3), ("전체 화면·알림 상태 5", full, 5)):
                globals()["_fg_info"] = lambda info=info: info
                state[0], n0 = st_, len(asked)
                res[name] = (fullscreen_app_beside(*g_), len(asked) - n0)
        finally:
            globals()["_fg_info"], globals()["user_notification_state"] = keep_fg, keep_uns
        want = {"전체 화면": (True, 1), "테두리가 모니터 밖으로 8px(WS_POPUP 경계 없는 창)": (True, 1),
                "최대화된 WS_POPUP 창": (True, 1), "제목 줄 있는 최대화 창 · 작업 표시줄 없는 모니터(±8)": (False, 0),
                "최대화(아래가 덜 덮임)": (False, 0), "WS_POPUP 창이 아래를 덜 덮음": (False, 0), "바탕 화면": (False, 0),
                "작업 표시줄": (False, 0), "우리 창": (False, 0), "다른 모니터": (False, 0), "앞 창 없음": (None, 0),
                "전체 화면·알림 상태 5": (False, 1)}
        check(f"전체 화면 판정: 앞 창이 캐릭터 모니터를 다 덮는 전체 화면 모양일 때만 탐색기에 물음(제목 줄 있는 최대화 창은 뺌) {res}",
              res == want and (real_fg is None or (isinstance(real_fg, dict) and isinstance(real_fg.get("style"), int)
                                                    and isinstance(real_fg.get("zoomed"), bool))))
    if WIN:   # 모니터 오른쪽 아래 구석에서 캐릭터를 펴도 그 모니터 작업 영역 안(12/10: 아래가 잘리고 주 모니터로 튐)
        L, T, R, B = app.work_area()
        app.set_mode("pet")
        r.update()
        side = app.I(SPEC["pet"])
        app.set_geo(x=R - side - 2, y=B - side - 2)
        r.update()
        app._pet_down(type("E", (), {"x_root": R - 20, "y_root": B - 20})())
        app._pet_up(None)
        r.update()
        g_ = app.geo()
        check(f"구석에서 캐릭터 펴기 → 작업 영역 안 {g_} ⊂ {(L, T, R, B)}", app.mode == "full" and L <= g_[0] and T <= g_[1]
              and g_[0] + g_[2] <= R and g_[1] + g_[3] <= B)
        app.place_default()
        app.full_h = app.geo()[3]
        app.render()
        r.update()
    if WIN:   # 알림 영역 아이콘 창 메시지(누르기·두 번 누르기·오른쪽 클릭·탐색기 다시 켜짐)가 와도 죽지 않음(12/10 abort)
        import ctypes
        app.set_mode("full")
        r.update()
        tray = Tray(app, test=True)
        u = ctypes.windll.user32
        for lp in (0x0201, 0x0202, 0x0203, 0x0202, 0x0205):    # DOWN·UP·DBLCLK·UP(두 번 누르기) · 오른쪽 UP
            u.PostMessageW(tray.hwnd, Tray.WM_TRAY, 1, lp)
        u.PostMessageW(tray.hwnd, tray.taskbar_created, 0, 0)
        end = time.time() + 0.8
        while time.time() < end:
            r.update()
            time.sleep(0.02)
        check("알림 영역 아이콘 메시지 처리 후 살아 있음 · 두 번 누르면 보이는 채", not tray.pending
              and r.state() != "withdrawn" and tray.last_menu and "클투두 종료" in tray.last_menu)
        tray.remove()
        r.update()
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
    if "--make-icon" in sys.argv:   # 설치 스크립트용: 바로 가기 아이콘(.ico)만 쓰고 끝(창·잠금 없음)
        i = sys.argv.index("--make-icon")
        sys.exit(make_icon(sys.argv[i + 1] if i + 1 < len(sys.argv) else os.path.join(HERE, "cltodo.ico")))
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    if "--demo" in sys.argv:
        sys.exit(demo())
    if "--keepalive" in sys.argv:
        sys.exit(keepalive())
    if not take_instance_lock():
        dlog("이미 떠 있음 → 앞으로 나오라는 신호만 남기고 끝(코드 0)")
        try:   # 이미 떠 있음 → 그쪽에 「앞으로 나와」 신호만 남기고 끝낸다
            with open(SHOW_FILE, "w", encoding="utf-8") as f:
                f.write(str(time.time()))
        except OSError:
            pass
        return
    # 꺼진 이유를 남긴다: 파이썬 오류는 debug.log 에 traceback, 파이썬 밖(Tk 등)에서 죽으면 faulthandler 가 crash.log 에 스택을.
    # crash.log 를 따로 두는 건 열어 둔 채로는 윈도우에서 debug.log 를 1MB 때 넘길(이름 바꿀) 수 없어서.
    # 200KB 넘으면 crash.log.1 로 넘긴다(지우면 바로 앞 판의 충돌 흔적이 사라졌다). 못 넘겨도(누가 열고 있음) 이어 쓰고 faulthandler 는 켠다
    rotate_log(CRASH_LOG, 200_000)
    try:
        import faulthandler
        _fault_log = open(CRASH_LOG, "a", encoding="utf-8")
        _fault_log.write(dt.datetime.now().strftime("%m-%d %H:%M:%S") + f" 켜짐 pid={os.getpid()}\n")
        _fault_log.flush()
        faulthandler.enable(file=_fault_log)
    except Exception:
        pass
    install_log_hooks("시작·종료")
    dlog(f"켜짐 pid={os.getpid()} 부모={os.getppid()} job={'안' if in_job() else '밖'}")
    app = App()
    # Tk 콜백 오류는 위젯을 죽이지 않지만(기본 동작 그대로) 흔적은 남긴다
    app.root.report_callback_exception = lambda t, v, tb: dlog_exc("화면 처리", t, v, tb)
    app.root.mainloop()


if __name__ == "__main__":
    main()
