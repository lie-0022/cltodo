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

마감: 12/7, 2026-12-07, 오늘, 내일, 모레, 없음
상태: 할일(todo) · 하는중(doing) · 기다림/답기다림(waiting) · 끝(done)
분류는 앞부분만 써도 된다(예: 회 → 회사).
"""
import argparse
import contextlib
import datetime as dt
import json
import os
import re
import sys
import tempfile
import unicodedata
import time
import uuid

try:
    import fcntl          # 맥·리눅스
except ImportError:       # 윈도우
    fcntl = None
    import msvcrt

for _s in (sys.stdout, sys.stderr):   # 윈도우 콘솔에서도 한글이 깨지지 않게
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass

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


def data_path():
    """① 환경변수 CLTODO_DATA ② config.json 의 "data" ③ 기본 위치. 위젯·훅도 같은 순서."""
    env = os.environ.get("CLTODO_DATA")
    if env:
        return os.path.expanduser(env)
    try:
        with open(os.path.join(SUPPORT, "config.json"), encoding="utf-8") as f:
            p = json.load(f).get("data")
        if p:
            return os.path.expanduser(p)
    except (OSError, ValueError, AttributeError):
        pass
    return os.path.join(SUPPORT, "todos.json")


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
    m = re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", s)
    if m:
        return dt.date(int(m[1]), int(m[2]), int(m[3])).isoformat()
    m = re.fullmatch(r"(\d{1,2})[/.](\d{1,2})(?:\s*\(.\))?", s)
    if m:
        d = dt.date(t.year, int(m[1]), int(m[2]))
        if d < t - dt.timedelta(days=60):   # 12월에 「1/4」라고 쓰면 내년
            d = dt.date(t.year + 1, int(m[1]), int(m[2]))
        return d.isoformat()
    sys.exit(f"마감 형식을 모르겠어요: {s}  (예: 12/7, 2026-12-07, 오늘, 내일, 없음)")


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


def load():
    if not os.path.exists(DATA):
        return {"categories": DEFAULT_CATS[:], "items": []}
    with open(DATA, encoding="utf-8") as f:
        d = json.load(f)
    d.setdefault("categories", DEFAULT_CATS[:])
    d.setdefault("items", [])
    return d


def save(d):
    folder = os.path.dirname(DATA)
    os.makedirs(folder, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=folder, prefix=".todos-", suffix=".json")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(tmp, DATA)   # 한 번에 바꿔치기 → 위젯이 반쯤 쓴 파일을 읽을 일이 없다


@contextlib.contextmanager
def locked():
    """위젯과 같은 잠금 파일(데이터 옆 .todos.lock). 잠근 동안 「다시 읽기 → 한 항목 고치기 → 원자적 쓰기」를 해서
    위젯이 같은 때 다른 항목을 고쳐도 서로 지우지 않는다."""
    folder = os.path.dirname(DATA)
    os.makedirs(folder, exist_ok=True)
    fd = os.open(os.path.join(folder, ".todos.lock"), os.O_CREAT | os.O_RDWR, 0o644)
    try:
        if fcntl:
            fcntl.flock(fd, fcntl.LOCK_EX)
        else:   # 윈도우: 첫 바이트를 잠근다. 다른 쪽이 잡고 있으면 풀릴 때까지(최대 약 10초) 기다린다
            for _ in range(100):
                try:
                    msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
                    break
                except OSError:
                    time.sleep(0.1)
            else:
                sys.exit("데이터 파일이 잠겨 있어요. 잠시 뒤 다시 해 주세요.")
        yield
    finally:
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


def parse_boxes(path):
    """마크다운 체크박스 줄을 (끝났는지, 제목) 으로. 못 읽는 파일은 빈 목록."""
    out = []
    try:
        with open(path, encoding="utf-8", errors="ignore") as f:
            for ln in f:
                m = BOX.match(ln)
                if m:
                    title = re.sub(r"[*_`~]", "", m[2]).strip()
                    if title:
                        out.append((m[1] != " ", title[:200]))
    except OSError:
        pass
    return out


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
                except OSError:
                    continue
                boxes = parse_boxes(p)
                n_open = sum(1 for done, _ in boxes if not done)
                if n_open or (TODO_NAME.search(fn) and boxes):
                    found.append((n_open, len(boxes), p, [t for done, t in boxes if not done][:3]))
    found.sort(key=lambda x: (-x[0], x[2]))
    if not found:
        print("할일이 적힌 파일을 못 찾았어요.")
        return
    print(f"할일이 적힌 파일 {len(found)}개 (안 끝난 항목 수 순)")
    for n_open, n_all, p, sample in found[:40]:
        print(f"- {p.replace(os.path.expanduser('~'), '~', 1)}  — 안 끝난 것 {n_open}개 / 전체 {n_all}개")
        for t in sample:
            print(f"    · {t[:70]}")


def cmd_import(d, path, cat, project, dry):
    path = os.path.expanduser(path)
    if not os.path.isfile(path):
        sys.exit(f"파일이 없어요: {path}")
    have = {unicodedata.normalize("NFC", i.get("title", "")).strip() for i in d["items"]}
    new, skipped = [], 0
    for done, title in parse_boxes(path):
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
    print(f"{'가져올 것' if dry else '가져옴'} {len(new)}개 · 이미 있어 건너뜀 {skipped}개  ({os.path.basename(path)} → {cat})")
    for it in new:
        print(f"  · {it['title'][:80]}")
    if not dry and new:
        d["items"] += new
        return True
    return False


def config_update(**kw):
    """config.json 의 몇 칸만 고친다(다른 칸은 그대로)."""
    p = os.path.join(SUPPORT, "config.json")
    try:
        with open(p, encoding="utf-8") as f:
            c = json.load(f)
        if not isinstance(c, dict):
            c = {}
    except (OSError, ValueError):
        c = {}
    c.update(kw)
    os.makedirs(SUPPORT, exist_ok=True)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(c, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(tmp, p)
    return c


def set_status(item, st):
    item["status"] = st
    item["done_at"] = now_iso() if st == "done" else None


def main():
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
            try:
                with open(os.path.join(SUPPORT, "config.json"), encoding="utf-8") as f:
                    print(json.load(f).get("onboard", "pending"))
            except (OSError, ValueError):
                print("pending")
        else:
            config_update(onboard=a.state)
            print(f"처음 설정: {a.state}")
        return
    if a.cmd == "import":
        with locked():
            d = load()
            cat = match_cat(d, a.cat) if a.cat else ("기타" if "기타" in d["categories"] else d["categories"][-1])
            if cmd_import(d, a.file, cat, a.project, a.dry_run):
                save(d)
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

    # 고치는 명령: 잠그고 최신 파일을 다시 읽은 뒤 한 항목만 고쳐서 쓴다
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
            print("추가:\n" + fmt(item, show_cat=True))
            return

        item = find(d, a.key)
        if a.cmd == "done":
            set_status(item, "done")
            save(d)
            print("끝냄:\n" + fmt(item, show_cat=True))
        elif a.cmd == "undo":
            set_status(item, "todo")
            save(d)
            print("되돌림:\n" + fmt(item, show_cat=True))
        elif a.cmd == "rm":
            d["items"] = [i for i in d["items"] if i is not item]
            save(d)
            print(f"지움: [{item['id']}] {item.get('title', '')}")
        elif a.cmd == "set":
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
            print("고침:\n" + fmt(item, show_cat=True))


if __name__ == "__main__":
    main()
