#!/usr/bin/env python3
"""클투두 데이터(todos.json)를 고치는 명령. Claude 세션과 터미널에서 쓴다.

위젯은 1초마다 파일을 다시 읽으므로, 여기서 고치면 바로 화면에 보인다.

  todo.py list [--all] [--cat 분류]          지금 할 일(--all: 끝낸 것도)
  todo.py add <분류> <제목> [--due 12/7] [--status 하는중] [--memo "세부"]
  todo.py done <id|제목 일부>                 끝냄
  todo.py undo <id|제목 일부>                 끝낸 것 되돌리기
  todo.py set <id|제목 일부> key=값 ...       key: title cat due status memo
  todo.py rm <id|제목 일부>                   지우기
  todo.py cats                                분류 목록
  todo.py cats add <이름> / cats rm <이름>     분류 추가 / 지우기(안 끝난 일이 없을 때만)
  todo.py scan [폴더…] [--depth 3]            할일이 적힌 파일 찾기(- [ ] 체크박스, TODO.md 등). 읽기만 함
  todo.py import <파일> [--cat 분류] [--project 이름] [--dry-run]   체크 안 된 항목을 가져오기(같은 제목은 건너뜀)
  todo.py setup [done|declined|status]        처음 설정 상태 기록

add·set 에 --project 이름 / project=이름 으로 어느 프로젝트 일인지 붙일 수 있다(list --project 이름).

마감: 12/7, 2026-12-07, 오늘, 내일, 모레, 금요일(다가오는 금요일, 오늘 포함), 없음
상태: 할일(todo) · 하는중(doing) · 기다림/답기다림(waiting) · 끝(done)
분류는 앞부분만 써도 된다(예: 회 → 회사).
안 되면 이유를 한국어로 알리고 코드 1로 끝난다(잠겨 있음·데이터 위치를 못 엶·파일 형식이 깨짐 등).
"""
import codecs
import contextlib
import datetime as dt
import errno
import json
import locale
import os
import re
import sys
import unicodedata
import time
# argparse·tempfile·uuid 는 쓰는 곳에서 불러온다: 훅이 메시지마다 이 파일을 불러오니(이것만 약 40ms) 가볍게

try:
    import fcntl          # 맥·리눅스
except ImportError:       # 윈도우
    fcntl = None
    import msvcrt

for _s in (sys.stdout, sys.stderr):   # 윈도우 콘솔·파이프에서도 한글이 깨지지 않게(못 쓰는 글자는 ?로 — 죽지 않게)
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


class Busy(RuntimeError):
    """잠금을 timeout 안에 못 잡음(윈도우). 명령은 이 문구로 끝내고(코드 1), 위젯은 잡아서 잠깐 알린다."""


class DataError(ValueError):
    """데이터 파일 형식이 깨짐(JSON 오류·맨 위가 { } 가 아님 등)."""


class ConfigError(ValueError):
    """config.json 을 못 읽어서 고치지 않음(덮어쓰지 않고 사본 .bak-시각 을 남김)."""


def support_dir():
    """설정·데이터 기본 폴더: 맥 ~/Library/Application Support/ClTodo · 윈도우 %APPDATA%\\ClTodo · 그 밖 ~/.config/cltodo"""
    if os.environ.get("CLTODO_HOME"):      # 시험·측정용: 설정·데이터 폴더를 통째로 다른 곳으로
        return os.path.expanduser(os.environ["CLTODO_HOME"])
    home = os.path.expanduser("~")
    if sys.platform == "darwin":
        return os.path.join(home, "Library", "Application Support", "ClTodo")
    if os.name == "nt":
        return os.path.join(os.environ.get("APPDATA") or os.path.join(home, "AppData", "Roaming"), "ClTodo")
    return os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.join(home, ".config"), "cltodo")


SUPPORT = support_dir()


def decode_text(raw):
    """바이트 → 글자. BOM(utf-8·utf-16)이 있으면 그대로 따르고, 없으면 utf-8(아니면 UnicodeDecodeError = ValueError).
    PowerShell 5.1·예전 메모장이 붙인 BOM 때문에 멈추지 않게."""
    if raw.startswith(codecs.BOM_UTF8):
        return raw[len(codecs.BOM_UTF8):].decode("utf-8")
    if raw.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return raw.decode("utf-16")
    return raw.decode("utf-8")


def read_bytes(path):
    """파일을 바이트로. 윈도우는 다른 쪽이 그 파일을 바꿔치는 찰나에 열면 PermissionError → 50ms 뒤 한 번 더."""
    try:
        with open(path, "rb") as f:
            return f.read()
    except PermissionError:
        if os.name != "nt":
            raise
        time.sleep(0.05)
        with open(path, "rb") as f:
            return f.read()


def replace_file(src, dst):
    """os.replace. 윈도우는 다른 쪽이 대상 파일을 열고 있으면 PermissionError → 50ms 간격으로 20번까지 다시."""
    n = 20 if os.name == "nt" else 1
    for i in range(n):
        try:
            os.replace(src, dst)
            return
        except PermissionError:
            if i == n - 1:
                raise
            time.sleep(0.05)


def root_ok(path):
    """그 경로의 드라이브(루트)가 있는지. 윈도우에서 G:·Z:·\\\\서버\\공유 가 아직 안 붙었으면 False(맥·리눅스는 늘 True)."""
    drive = os.path.splitdrive(os.path.abspath(path))[0]
    return not drive or os.path.isdir(drive + os.sep)


def _unc(path):
    """\\\\서버\\공유\\… 같은 네트워크 경로인지(드라이브 문자 없이)."""
    return os.path.splitdrive(os.path.abspath(path))[0][:2] in ("\\\\", "//")


def is_offline(e):
    """이 오류가 「데이터 위치(드라이브·네트워크 공유)에 닿지 않음」인지. load 가 판단해 오류에 실어 둔 값(offline)을 먼저 쓴다:
    닿지 않는 네트워크 경로는 확인 한 번에 몇 분이 걸릴 수 있어 같은 확인을 되풀이하지 않게. 없으면 그때 한 번 본다."""
    off = getattr(e, "offline", None)
    if off is None:
        off = not root_ok(DATA)
        with contextlib.suppress(Exception):
            e.offline = off
    return off


def _real(path):
    """링크(심볼릭 링크·정션)를 따라간 실제 경로 — 저장할 때 링크 자리를 일반 파일로 바꾸지 않게.
    드물게 realpath 가 못 따라가 OSError 면(일부 가상·네트워크 드라이브) 예전처럼 그 경로 그대로."""
    try:
        return os.path.realpath(path)
    except OSError:
        return path


def _no_link_dir(link, target):
    """링크(link)가 가리키는 곳(target)의 폴더가 없으면(끊긴 링크) 새로 만들지 않고 FileNotFoundError.
    오류 글(명령의 「[Errno 2] …」·위젯 알림의 strerror 둘 다)에는 임시 파일 이름이 아니라 링크와 그 대상이 나오게"""
    if not os.path.isdir(os.path.dirname(target)):
        raise FileNotFoundError(errno.ENOENT, f"링크가 가리키는 폴더가 없어요: {link} → {target}"
                                " (동기화 폴더가 아직 안 붙었거나 옮겨졌는지 확인해 주세요)")


def _persistent_home():
    """윈도우 영구 환경 변수 HOME(HKCU 의 Environment 가 먼저, 없으면 시스템) — 없거나 비었으면 None. 레지스트리는 읽기만.
    영구로 둔 HOME 은 위젯(탐색기·WMI 로 뜸)·Git Bash·PowerShell 이 모두 같은 값으로 받는다(위젯 persistent_env 와 같은 규칙)."""
    try:
        import winreg
    except ImportError:
        return None
    places = ((winreg.HKEY_CURRENT_USER, r"Environment"),
              (winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment"))
    for hive, sub in places:
        try:
            with winreg.OpenKey(hive, sub) as k:
                v, kind = winreg.QueryValueEx(k, "HOME")
        except OSError:
            continue
        v = str(v)
        if kind == winreg.REG_EXPAND_SZ:
            v = os.path.expandvars(v)
        return v.strip() or None
    return None


def _home_var():
    """윈도우 config "data" 의 %HOME% 값. 영구 환경 변수 HOME 이 있으면 그 값(모든 프로그램이 같게 받음),
    없으면 사용자 폴더(~ — Git Bash 가 HOME 이 없을 때 쓰는 기본값). 지금 프로세스의 HOME 은 보지 않는다:
    영구로 두지 않은 HOME 은 Git Bash(Claude 훅·Bash 도구)에만 있어 위젯·PowerShell 과 서로 다른 파일을 쓰게 된다."""
    return _persistent_home() or os.path.expanduser("~")


def _sync(f):
    """바꿔치기 전에 내용을 디스크까지 내린다(직후에 전원이 나가도 비거나 깨진 파일이 남지 않게). 못 하는 드라이브면 넘어간다."""
    f.flush()
    with contextlib.suppress(OSError):
        os.fsync(f.fileno())


def _why(e):
    """오류를 짧은 이유로."""
    if isinstance(e, json.JSONDecodeError):
        hint = " — 경로의 \\ 는 \\\\ 나 / 로 써야 해요" if e.msg.startswith("Invalid \\escape") else ""
        return f"{e.lineno}번째 줄 {e.colno}번째 글자: {e.msg}{hint}"
    if isinstance(e, UnicodeDecodeError):
        return "글자 인코딩이 UTF-8 이 아님"
    if isinstance(e, OSError):
        return e.strerror or str(e)
    return str(e)


CONFIG_PROBLEM = None   # config.json 을 못 읽은 이유(위젯 배너·훅 안내용). 문제없으면 None
_told = set()


def _tell(msg):
    """설정 문제를 stderr 에 한 번만 알린다(조용히 넘기지 않는다). pythonw 처럼 stderr 가 없으면 넘어간다."""
    if msg not in _told:
        _told.add(msg)
        print("클투두: " + msg, file=sys.stderr)


def read_config():
    """config.json → dict(없으면 {}). BOM(utf-8·utf-16)이 붙어 있어도 읽는다.
    "data" 는 ~ 를 풀고, 윈도우는 %변수% 도 푼다(맥은 위젯(Swift)과 같게 ~ 만). $변수 는 풀지 않는다 — 셸마다 값이 달라서
    (윈도우 HOME 은 Git Bash 에만 있음) 훅·명령과 위젯이 서로 다른 파일을 쓰게 된다.
    같은 까닭으로 윈도우 %HOME% 은 지금 프로세스의 환경변수가 아니라 영구 환경 변수 HOME(있으면)이나 사용자 폴더(~)로 푼다(_home_var).
    그 뒤 절대 경로가 아니면 빼고 알린다(실행한 폴더마다 다른 파일을 쓰지 않게).
    못 읽으면 {} 를 돌려주고 이유를 CONFIG_PROBLEM 에 두고 stderr 에 알린다."""
    global CONFIG_PROBLEM
    CONFIG_PROBLEM = None
    p = os.path.join(SUPPORT, "config.json")
    try:
        c = json.loads(decode_text(read_bytes(p)))
        if not isinstance(c, dict):
            raise ValueError("맨 위가 { } 가 아님")
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as e:
        CONFIG_PROBLEM = f"config.json 을 못 읽어 기본 설정으로 해요({_why(e)}): {p}"
        _tell(CONFIG_PROBLEM)
        return {}
    data = c.get("data")
    if data:
        q = os.path.expanduser(data) if isinstance(data, str) else ""
        if os.name == "nt":   # %APPDATA%·%USERPROFILE%·%OneDrive% 처럼 어디서 돌아도 같은 값. 모르는 변수는 그대로(→ 아래 경고)
            # %HOME% 만은 영구 HOME(있으면)이나 사용자 폴더로: 영구가 아닌 HOME 은 Git Bash(Claude 훅·Bash 도구)에만 있어
            # os.environ 으로 풀면 위젯·PowerShell 은 못 풀고 기본 위치를 써서 서로 다른 파일을 쓰게 된다
            q = re.sub(r"%([^%]+)%", lambda m: _home_var() if m[1].upper() == "HOME"
                       else os.environ.get(m[1], m[0]), q)
        if q and os.path.isabs(q):
            c["data"] = q
        else:
            c.pop("data", None)
            CONFIG_PROBLEM = f'config.json 의 "data" 는 절대 경로여야 해요({data}) — 기본 위치를 써요'
            if isinstance(data, str) and "$" in data:   # 어디서 돌아도 같은 값으로 풀리는 이름을 박아 적는다
                CONFIG_PROBLEM += (" ($변수는 풀지 않아요 — "
                                   + ("~ 나 %USERPROFILE%·%APPDATA% 를" if os.name == "nt" else "~ 를") + " 쓰세요)")
            _tell(CONFIG_PROBLEM)
    return c


def data_path():
    """① 환경변수 CLTODO_DATA ② config.json 의 "data" ③ 기본 위치. 위젯·훅도 같은 순서."""
    env = os.environ.get("CLTODO_DATA")
    if env:
        return os.path.abspath(os.path.expanduser(env))
    return read_config().get("data") or os.path.join(SUPPORT, "todos.json")


DATA = data_path()
DEFAULT_CATS = ["일", "개인", "기타"]
STATUS = {
    "todo": "todo", "할일": "todo", "할 일": "todo",
    "doing": "doing", "하는중": "doing", "하는 중": "doing", "진행": "doing",
    "waiting": "waiting", "기다림": "waiting", "답기다림": "waiting", "답 기다림": "waiting", "대기": "waiting",
    "done": "done", "끝": "done", "완료": "done",
}
LABEL = {"todo": "할 일", "doing": "하는 중", "waiting": "답 기다림", "done": "끝"}
WD = "월화수목금토일"


def now_iso():
    return dt.datetime.now().astimezone().replace(microsecond=0).isoformat()


def today():
    return dt.date.today()


def pretty(d):
    return f"{d.month}/{d.day}({WD[d.weekday()]})"


def parse_due(s):
    s = (s or "").strip()
    if s in ("", "없음", "none", "null", "-"):
        return None
    t = today()
    if s == "오늘":
        return t.isoformat()
    if s == "내일":
        return (t + dt.timedelta(days=1)).isoformat()
    if s == "모레":
        return (t + dt.timedelta(days=2)).isoformat()
    m = re.fullmatch(r"([월화수목금토일])요일", s)
    if m:                       # AI 가 요일을 날짜로 바꾸다 틀리지 않게 요일 그대로 받는다
        return (t + dt.timedelta(days=(WD.index(m[1]) - t.weekday()) % 7)).isoformat()
    try:
        m = re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", s)
        if m:
            return dt.date(int(m[1]), int(m[2]), int(m[3])).isoformat()
        m = re.fullmatch(r"(\d{1,2})[/.](\d{1,2})(?:\s*\(.\))?", s)
        if m:
            d = dt.date(t.year, int(m[1]), int(m[2]))
            if d < t - dt.timedelta(days=60):   # 12월에 「1/4」라고 쓰면 내년
                d = dt.date(t.year + 1, int(m[1]), int(m[2]))
            return d.isoformat()
    except ValueError:      # 13/40 처럼 없는 날짜
        pass
    sys.exit(f"마감 형식을 모르겠어요: {s}  (예: 12/7, 2026-12-07, 오늘, 내일, 금요일, 없음)")


def parse_status(s):
    key = (s or "").strip()
    if key in STATUS:
        return STATUS[key]
    sys.exit(f"상태를 모르겠어요: {s}  (할일, 하는중, 기다림, 끝)")


def due_text(due):
    if not due:
        return ""
    d = dt.date.fromisoformat(due)
    t = today()
    if d < t:
        return f"{pretty(d)} 밀림"
    if d == t:
        return "오늘"
    if d == t + dt.timedelta(days=1):
        return "내일"
    return pretty(d)


def load(missing_ok=True):
    """데이터 읽기. 파일만 없으면 기본 문서(분류 3개·빈 목록) — missing_ok=False 면 그 대신 FileNotFoundError(offline=False)
    (훅: 처음이라 없는지, 동기화·이동 중이라 잠깐 없는지 모르니 「0개」로 단정하지 않으려고).
    드라이브(루트)가 없으면 FileNotFoundError(「0개」로 착각하지 않게), 그 밖에 못 읽으면 OSError,
    형식이 깨졌으면 DataError(ValueError). 올리는 OSError 에는 판단한 「위치에 닿지 않음」을 offline 으로 실어 둔다(is_offline)."""
    try:
        raw = read_bytes(DATA)
    except FileNotFoundError as e:
        if not root_ok(DATA):
            err = FileNotFoundError(errno.ENOENT, "데이터 위치의 드라이브가 없어요", DATA)
            err.offline = True
            raise err from None
        if missing_ok:
            return {"categories": DEFAULT_CATS[:], "items": []}
        e.offline = False
        raise
    except OSError as e:
        if _unc(DATA) and not isinstance(e, (PermissionError, IsADirectoryError)):
            e.offline = True      # 닿지 않는 네트워크 공유(몇 분 뒤 EINVAL 등) — 같은 느린 확인을 한 번 더 하지 않는다
        raise
    try:
        d = json.loads(decode_text(raw))
    except ValueError as e:     # JSON 오류·UnicodeDecodeError
        raise DataError(f"데이터 파일 형식이 깨졌어요({_why(e)}): {DATA}") from e
    if not isinstance(d, dict) or not isinstance(d.setdefault("categories", DEFAULT_CATS[:]), list) \
            or not isinstance(d.setdefault("items", []), list):
        raise DataError(f"데이터 파일 형식이 이상해요(categories·items 가 목록이 아님): {DATA}")
    return d


def save(d):
    """같은 폴더의 임시 파일에 다 쓴 뒤 한 번에 바꿔치기. 끝내 못 바꾸면 임시 파일을 지우고 OSError 를 그대로 올린다.
    데이터 파일이 링크(동기화 폴더의 파일을 가리킴 등)면 링크 대상에 쓴다 — 링크 자리를 일반 파일로 바꿔 버리면
    대상(동기화 쪽)은 더 안 바뀐다. 임시 파일도 대상 옆. 대상 폴더가 없으면(끊긴 링크) 만들지 않고 OSError."""
    import tempfile
    os.makedirs(os.path.dirname(DATA), exist_ok=True)   # 데이터 자리(링크면 링크가 있는 폴더) — 잠금(.todos.lock)도 여기
    target = _real(DATA)
    if target != DATA:
        _no_link_dir(DATA, target)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(target), prefix=".todos-", suffix=".json")
    done = False
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=2)
            f.write("\n")
            _sync(f)
        replace_file(tmp, target)   # 한 번에 바꿔치기 → 위젯이 반쯤 쓴 파일을 읽을 일이 없다
        done = True
    finally:
        if not done:              # 할일 전체 사본(.todos-*.json)을 남기지 않는다
            with contextlib.suppress(OSError):
                os.remove(tmp)


@contextlib.contextmanager
def locked(timeout=10.0):
    """위젯과 같은 잠금 파일(데이터 옆 .todos.lock). 잠근 동안 「다시 읽기 → 한 항목 고치기 → 원자적 쓰기」를 해서
    위젯이 같은 때 다른 항목을 고쳐도 서로 지우지 않는다.
    윈도우: timeout 초 안에 못 잡으면 Busy(위젯은 짧게 줘서 화면이 오래 멈추지 않게). 맥·리눅스: 풀릴 때까지 기다린다."""
    folder = os.path.dirname(DATA)
    os.makedirs(folder, exist_ok=True)
    fd = os.open(os.path.join(folder, ".todos.lock"), os.O_CREAT | os.O_RDWR, 0o644)
    got = False
    try:
        if fcntl:
            fcntl.flock(fd, fcntl.LOCK_EX)
        else:   # 윈도우: 첫 바이트를 잠근다. 다른 쪽이 잡고 있으면 timeout 까지 기다린다
            end = time.monotonic() + timeout
            while True:
                try:
                    os.lseek(fd, 0, os.SEEK_SET)
                    msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
                    break
                except OSError:
                    if time.monotonic() >= end:
                        raise Busy("데이터 파일이 잠겨 있어요. 잠시 뒤 다시 해 주세요.") from None
                    time.sleep(0.05)
        got = True
        yield
    finally:
        if got:
            try:
                if fcntl:
                    fcntl.flock(fd, fcntl.LOCK_UN)
                else:
                    os.lseek(fd, 0, os.SEEK_SET)
                    msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
            except OSError:
                pass
        os.close(fd)


def match_cat(d, name):
    cats = d["categories"]
    if name in cats:
        return name
    hits = [c for c in cats if c.lower().startswith(name.lower())] or [c for c in cats if name.lower() in c.lower()]
    if len(hits) == 1:
        return hits[0]
    sys.exit(f"분류를 모르겠어요: {name}  (있는 분류: {', '.join(cats)})")


def find(d, key):
    items = d["items"]
    for i in items:
        if i.get("id") == key:
            return i
    hits = [i for i in items if key in i.get("title", "")]
    open_hits = [i for i in hits if i.get("status") != "done"]
    if len(hits) == 1:
        return hits[0]
    if len(open_hits) == 1:
        return open_hits[0]
    if not hits:
        sys.exit(f"못 찾았어요: {key}")
    sys.exit("여러 개가 맞아요. id로 골라 주세요:\n" + "\n".join(f"  {i['id']}  {i.get('title', '')}" for i in hits))


def sort_key(i):
    return (i.get("due") or "9999-12-31", i.get("created") or "")


def fmt(i, show_cat=False):
    head = f"  [{i['id']}] "
    if show_cat:
        head += f"<{i.get('cat', '')}> "
    meta = [x for x in (due_text(i.get("due")), LABEL.get(i.get("status", "todo"), i.get("status", ""))) if x]
    line = head + i.get("title", "") + (f"  @{i['project']}" if i.get("project") else "") + "  — " + " · ".join(meta)
    memo = (i.get("memo") or "").strip()
    if memo:
        line += "\n        " + memo.replace("\n", "\n        ")
    return line


def cmd_list(d, show_all=False, only_cat=None):
    t = today().isoformat()
    open_items = [i for i in d["items"] if i.get("status") != "done"]
    out = [f"할일 {pretty(today())} · 전체 {len(open_items)}개"]
    if not only_cat:
        urgent = sorted([i for i in open_items if i.get("due") and i["due"] <= t], key=sort_key)
        out.append(f"■ 오늘·밀린 것 ({len(urgent)})")
        out += [fmt(i, show_cat=True) for i in urgent]
    cats = d["categories"] + sorted({i.get("cat", "") for i in d["items"]} - set(d["categories"]))
    for c in cats:
        if only_cat and c != only_cat:
            continue
        its = sorted([i for i in open_items if i.get("cat") == c], key=sort_key)
        out.append(f"■ {c} ({len(its)})")
        out += [fmt(i) for i in its]
    if show_all:
        done = sorted([i for i in d["items"] if i.get("status") == "done"], key=lambda i: i.get("done_at") or "", reverse=True)
        out.append(f"■ 끝낸 것 ({len(done)})")
        out += [fmt(i, show_cat=True) for i in done]
    print("\n".join(out))


SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", "build", "dist", "Library", ".Trash",
             "Pods", "DerivedData", ".next", "target", ".cache"}
BOX = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+\[( |x|X)\]\s+(.+?)\s*$")
TODO_NAME = re.compile(r"(todo|할\s*일|to-do|tasks?)", re.I)
PLAIN = ("utf-8", "utf-8-sig")   # 이 둘은 따로 표시하지 않는다


def _locale_encoding():
    """이 PC 의 지역 인코딩(한국어 윈도우 cp949). UTF-8 모드(PYTHONUTF8=1·-X utf8)여도 진짜 값을 돌려준다:
    3.9·3.10 의 getpreferredencoding 은 그때 utf-8 을 돌려주므로 윈도우는 GetACP 를 직접 본다."""
    if os.name == "nt":
        try:
            import ctypes
            return f"cp{ctypes.windll.kernel32.GetACP()}"
        except Exception:
            pass
    try:
        return locale.getencoding()      # 3.11+: UTF-8 모드여도 진짜 지역 인코딩
    except AttributeError:
        return locale.getpreferredencoding(False)


def read_any_text(path):
    """할일 파일 읽기: BOM(utf-8·utf-16) → utf-8 → 이 PC 지역 인코딩(한국어 윈도우 cp949) 순. (글자, 읽은 인코딩).
    못 여는 파일은 OSError."""
    raw = read_bytes(path)
    if raw.startswith(codecs.BOM_UTF8):
        return raw[len(codecs.BOM_UTF8):].decode("utf-8", "replace"), "utf-8-sig"
    if raw.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return raw.decode("utf-16", "replace"), "utf-16"
    try:
        return raw.decode("utf-8"), "utf-8"
    except UnicodeDecodeError:
        pass
    enc = _locale_encoding()
    try:
        if codecs.lookup(enc).name != "utf-8":
            return raw.decode(enc), enc
    except (LookupError, UnicodeDecodeError):
        pass
    return raw.decode("utf-8", "replace"), "utf-8(깨진 글자 있음)"


def read_boxes(path):
    """마크다운 체크박스 줄을 ([(끝났는지, 제목)], 읽은 인코딩) 으로. 못 여는 파일은 OSError."""
    text, enc = read_any_text(path)
    out = []
    for ln in re.split(r"\r\n|\r|\n", text):
        m = BOX.match(ln)
        if m:
            title = re.sub(r"[*_`~]", "", m[2]).strip()
            if title:
                out.append((m[1] != " ", title[:200]))
    return out, enc


def cmd_scan(dirs, depth):
    """할일이 적혀 있을 만한 파일을 찾는다(읽기만). 체크 안 된 항목 수가 많은 순."""
    found = []
    for root in dirs or ["."]:
        root = os.path.abspath(os.path.expanduser(root))
        base = root.rstrip(os.sep).count(os.sep)
        for cur, sub, files in os.walk(root):
            sub[:] = [x for x in sub if x not in SKIP_DIRS and not x.startswith(".")]
            if cur.count(os.sep) - base >= depth:
                sub[:] = []
            for fn in files:
                if not fn.lower().endswith((".md", ".markdown", ".txt")):
                    continue
                p = os.path.join(cur, fn)
                try:
                    if os.path.getsize(p) > 2_000_000:
                        continue
                    boxes, enc = read_boxes(p)
                except OSError:
                    continue
                n_open = sum(1 for done, _ in boxes if not done)
                if n_open or (TODO_NAME.search(fn) and boxes):
                    found.append((n_open, len(boxes), p, [t for done, t in boxes if not done][:3], enc))
    found.sort(key=lambda x: (-x[0], x[2]))
    if not found:
        print("할일이 적힌 파일을 못 찾았어요.")
        return
    print(f"할일이 적힌 파일 {len(found)}개 (안 끝난 항목 수 순)")
    for n_open, n_all, p, sample, enc in found[:40]:
        note = "" if enc in PLAIN else f" · {enc}"
        print(f"- {p.replace(os.path.expanduser('~'), '~', 1)}  — 안 끝난 것 {n_open}개 / 전체 {n_all}개{note}")
        for t in sample:
            print(f"    · {t[:70]}")


def new_items(d, boxes, path, cat, project):
    """체크 안 된 항목 중 아직 없는 제목만 새 항목으로. (새 항목들, 건너뛴 수)"""
    import uuid
    have = {unicodedata.normalize("NFC", i.get("title", "")).strip() for i in d["items"]}
    new, skipped = [], 0
    for done, title in boxes:
        title = unicodedata.normalize("NFC", title)
        if done:
            continue
        if title in have:
            skipped += 1
            continue
        have.add(title)
        it = {"id": uuid.uuid4().hex[:6], "cat": cat, "title": title, "due": None, "status": "todo",
              "memo": f"가져옴: {os.path.basename(path)}", "created": now_iso(), "done_at": None}
        if project:
            it["project"] = project
        new.append(it)
    return new, skipped


def cmd_import(a):
    """원본 파일은 잠그기 전에 읽는다(온라인 전용 파일을 내려받느라 오래 걸려도 잠금을 쥐고 있지 않게).
    미리 보기(--dry-run)는 읽기만 하므로 잠그지 않는다. 알리는 글은 잠금을 놓은 뒤에."""
    path = os.path.expanduser(a.file)
    if not os.path.isfile(path):
        sys.exit(f"파일이 없어요: {path}")
    boxes, enc = read_boxes(path)

    def pick(d):
        cat = match_cat(d, a.cat) if a.cat else ("기타" if "기타" in d["categories"] else d["categories"][-1])
        return (cat,) + new_items(d, boxes, path, cat, a.project)

    if a.dry_run:
        cat, new, skipped = pick(load())
    else:
        with locked():
            d = load()
            cat, new, skipped = pick(d)
            if new:
                d["items"] += new
                save(d)
    note = "" if enc in PLAIN else f", 읽은 인코딩 {enc}"
    print(f"{'가져올 것' if a.dry_run else '가져옴'} {len(new)}개 · 이미 있어 건너뜀 {skipped}개  "
          f"({os.path.basename(path)} → {cat}{note})")
    for it in new:
        print(f"  · {it['title'][:80]}")


def config_update(**kw):
    """config.json 의 몇 칸만 고친다(다른 칸은 쓰인 그대로).
    못 읽는 파일이면 덮어쓰지 않는다: config.json.bak-<시각> 사본을 남기고 ConfigError.
    config.json 이 링크(dotfiles 등)면 링크 대상을 고친다(임시 파일·사본도 대상 옆 — claude_setup.save 와 같게).
    대상 폴더가 없으면(끊긴 링크) 만들지 않고 OSError."""
    link = os.path.join(SUPPORT, "config.json")
    p = _real(link)
    c = {}
    try:
        raw = read_bytes(p)
    except FileNotFoundError:
        raw = None
    if raw is not None:
        try:
            c = json.loads(decode_text(raw))
            if not isinstance(c, dict):
                raise ValueError("맨 위가 { } 가 아님")
        except ValueError as e:
            bak = f"{p}.bak-{dt.datetime.now():%Y%m%d-%H%M%S}"
            with open(bak, "wb") as f:
                f.write(raw)
            raise ConfigError(f"config.json 을 못 읽어서 고치지 않았어요({_why(e)}). 고친 뒤 다시 해 주세요 — 사본: {bak}") from e
    c.update(kw)
    os.makedirs(SUPPORT, exist_ok=True)
    if p != link:
        _no_link_dir(link, p)
    tmp = p + ".tmp"
    done = False
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(c, f, ensure_ascii=False, indent=2)
            f.write("\n")
            _sync(f)
        replace_file(tmp, p)
        done = True
    finally:
        if not done:
            with contextlib.suppress(OSError):
                os.remove(tmp)
    return c


def set_status(item, st):
    item["status"] = st
    item["done_at"] = now_iso() if st == "done" else None


def run():
    import argparse
    import uuid
    ap = argparse.ArgumentParser(description="클투두 데이터 고치기", formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog=__doc__)
    sub = ap.add_subparsers(dest="cmd")

    p = sub.add_parser("list", help="목록")
    p.add_argument("--all", action="store_true", help="끝낸 것도")
    p.add_argument("--cat", help="한 분류만")
    p.add_argument("--project", help="한 프로젝트만")

    p = sub.add_parser("add", help="추가")
    p.add_argument("cat")
    p.add_argument("title")
    p.add_argument("--due")
    p.add_argument("--status", default="todo")
    p.add_argument("--memo", default="")
    p.add_argument("--project", help="어느 프로젝트 일인지")

    for name in ("done", "undo", "rm"):
        p = sub.add_parser(name)
        p.add_argument("key")

    p = sub.add_parser("set", help="고치기")
    p.add_argument("key")
    p.add_argument("pairs", nargs="+", help="key=값 (title cat due status memo)")

    p = sub.add_parser("cats", help="분류 목록 · cats add 이름 · cats rm 이름")
    p.add_argument("action", nargs="?", choices=["add", "rm"])
    p.add_argument("name", nargs="?")

    sub.add_parser("path", help="데이터 파일 위치")

    p = sub.add_parser("scan", help="할일이 적힌 파일 찾기(읽기만)")
    p.add_argument("dirs", nargs="*")
    p.add_argument("--depth", type=int, default=3)

    p = sub.add_parser("import", help="마크다운 체크박스 가져오기")
    p.add_argument("file")
    p.add_argument("--cat")
    p.add_argument("--project")
    p.add_argument("--dry-run", action="store_true")

    p = sub.add_parser("setup", help="처음 설정 상태")
    p.add_argument("state", nargs="?", choices=["done", "declined", "status", "pending", "consented"], default="status")

    # 맥에서 넘어온 한글이 자모 분리형(NFD)이면 「기다림」 같은 말을 못 알아본다 → 합친 형태(NFC)로
    a = ap.parse_args([unicodedata.normalize("NFC", x) for x in sys.argv[1:]])

    if a.cmd == "path":
        print(DATA)
        return
    if a.cmd == "scan":
        cmd_scan(a.dirs, a.depth)
        return
    if a.cmd == "setup":
        if a.state == "status":
            print(read_config().get("onboard", "pending"))
        else:
            config_update(onboard=a.state)
            print(f"처음 설정: {a.state}")
        return
    if a.cmd == "import":
        cmd_import(a)
        return

    if a.cmd in (None, "list"):
        d = load()
        only = match_cat(d, a.cat) if getattr(a, "cat", None) else None
        if getattr(a, "project", None):
            d = dict(d, items=[i for i in d["items"] if i.get("project") == a.project])
        cmd_list(d, getattr(a, "all", False), only)
        return

    if a.cmd == "cats" and not a.action:
        print("\n".join(load()["categories"]))
        return
    if a.cmd == "cats":
        if not a.name:
            sys.exit("분류 이름을 써 주세요: cats add 이름 / cats rm 이름")
        with locked():
            d = load()
            if a.action == "add":
                if a.name in d["categories"]:
                    sys.exit(f"이미 있는 분류예요: {a.name}")
                # 「기타」는 늘 맨 끝에 둔다
                at = d["categories"].index("기타") if "기타" in d["categories"] else len(d["categories"])
                d["categories"].insert(at, a.name)
            else:
                name = match_cat(d, a.name)
                left = [i for i in d["items"] if i.get("cat") == name and i.get("status") != "done"]
                if left:
                    sys.exit(f"안 끝난 일이 {len(left)}개 있어 못 지워요: {name}")
                d["categories"].remove(name)
            save(d)
        print("\n".join(d["categories"]))
        return

    # 고치는 명령: 잠그고 최신 파일을 다시 읽은 뒤 한 항목만 고쳐서 쓴다.
    # 알리는 글은 잠금을 놓은 뒤에 낸다(출력이 막혀도 잠금을 쥐고 있지 않게 — 위젯이 기다리다 멈추지 않게)
    with locked():
        d = load()
        if a.cmd == "add":
            st = parse_status(a.status)
            item = {
                "id": uuid.uuid4().hex[:6],
                "cat": match_cat(d, a.cat),
                "title": a.title.strip(),
                "due": parse_due(a.due) if a.due else None,
                "status": st,
                "memo": a.memo.replace("\\n", "\n").strip(),
                "created": now_iso(),
                "done_at": now_iso() if st == "done" else None,
            }
            if a.project:
                item["project"] = a.project.strip()
            d["items"].append(item)
            save(d)
            msg = "추가:\n" + fmt(item, show_cat=True)
        else:
            item = find(d, a.key)
            if a.cmd == "done":
                set_status(item, "done")
                save(d)
                msg = "끝냄:\n" + fmt(item, show_cat=True)
            elif a.cmd == "undo":
                set_status(item, "todo")
                save(d)
                msg = "되돌림:\n" + fmt(item, show_cat=True)
            elif a.cmd == "rm":
                d["items"] = [i for i in d["items"] if i is not item]
                save(d)
                msg = f"지움: [{item['id']}] {item.get('title', '')}"
            else:   # set
                for pair in a.pairs:
                    if "=" not in pair:
                        sys.exit(f"key=값 형식이 아니에요: {pair}")
                    k, v = pair.split("=", 1)
                    k = k.strip()
                    if k == "due":
                        item["due"] = parse_due(v)
                    elif k == "status":
                        set_status(item, parse_status(v))
                    elif k == "cat":
                        item["cat"] = match_cat(d, v)
                    elif k in ("title", "memo"):
                        item[k] = v.replace("\\n", "\n").strip()
                    elif k == "project":
                        if v.strip() in ("", "없음", "none", "-"):
                            item.pop("project", None)
                        else:
                            item["project"] = v.strip()
                    else:
                        sys.exit(f"고칠 수 없는 칸: {k}  (title cat due status memo project)")
                save(d)
                msg = "고침:\n" + fmt(item, show_cat=True)
    print(msg)


def main():
    """명령줄 진입점. 알 만한 실패는 traceback 대신 한국어 한 줄 + 코드 1."""
    try:
        run()
    except Busy as e:                      # 다른 쪽이 잠금을 오래 쥐고 있음(윈도우)
        sys.exit(str(e))
    except (DataError, ConfigError) as e:  # 데이터·설정 파일 형식이 깨짐
        sys.exit(str(e))
    except OSError as e:
        if isinstance(e, BrokenPipeError):
            raise
        if is_offline(e):                  # G:·네트워크 드라이브가 아직 안 붙음 → 「0개」로 보이지 않게 오류로
            sys.exit(f"데이터 위치를 열 수 없어요: {DATA} — 드라이브가 연결된 뒤 다시 해 주세요")
        sys.exit(f"파일을 읽거나 쓰지 못했어요: {e}")


if __name__ == "__main__":
    main()
