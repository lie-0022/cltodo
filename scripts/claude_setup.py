#!/usr/bin/env python3
"""클투두 ↔ Claude Code 연결을 켜고 끈다 (~/.claude/settings.json 의 hooks).

  claude_setup.py install [--hook 경로] [--settings 경로] [--python 이름]   훅 2개 등록(이미 있으면 새 모양으로 바꿈)
  claude_setup.py uninstall [--settings 경로]               클투두 훅만 지움(다른 훅은 그대로)
  claude_setup.py status [--settings 경로] [--json] [--todo 경로] [--python 이름]
                                           --json: 설치 스크립트용 JSON 한 줄(아래)
  claude_setup.py allow [--todo 경로] [--python 이름]       todo.py 실행을 물어보지 않고 허용하는 규칙 추가(사용자가 직접 실행)
  claude_setup.py disallow [--todo 경로]   그 규칙 지움
  claude_setup.py skill install|uninstall [--skill 폴더] [--python 이름]   cltodo 스킬을 ~/.claude/skills/cltodo 에 놓기/지우기
                                           (놓을 때 SKILL.md 의 명령을 이 기기의 실행 이름·경로로 바꿔 넣는다)

--python 이름: 훅·허용 규칙·스킬에 쓸 파이썬 실행 이름(python·py 처럼 띄어쓰기 없이). 안 주면 이미 등록된
               클투두 훅의 것(py·python·python3 같은 파이썬 이름일 때만), 그것도 없으면 윈도우 python · 맥 python3.
클투두 훅으로 보는 것(고르고·바꾸고·지우는 것)은 SessionStart·UserPromptSubmit 의 명령 중
  ① 래퍼 표식(runpy.run_path)과 claude_hook.py 가 같이 있음 ② 옛 모양 `-I "…/claude_hook.py" session|prompt`
  ③ 경로가 …/ClTodo/bin/claude_hook.py · …/cltodo/scripts/claude_hook.py 인 것뿐이다. 이름만 같은 다른 도구의 훅은 그대로 둔다.
허용 규칙도 이 스크립트가 만드는 모양(Bash(<py> "<todo.py>":*) · PowerShell(<py> "<todo.py>" *))이면서 --todo 경로나
…/ClTodo/bin/todo.py 를 가리키는 것만 바꾸고 지운다(인자를 줄이는 등 손으로 고친 규칙·개발용 저장소 규칙은 그대로).
status --json: {"hooks":"on|off|partial","hooks_old_shape":true|false,"allow":"none|current|other"}
  hooks = 클투두 훅이 두 이벤트 다·없음·하나만 / hooks_old_shape = 옛 모양(스크립트가 없으면 코드 2로 프롬프트를 막는) 훅이 있음
  allow = current: 지금 `allow --todo … --python …` 가 쓸 규칙이 그대로 다 있음(순서는 상관없음) · other: 클투두 규칙이 있지만
          다름(실행 이름이 바뀜·PowerShell 규칙이 빠짐 등 — allow 를 다시 하면 맞춰짐) · none: 없음.
  settings.json 을 못 읽으면 코드 1 + stderr 한 줄.
고치기 전에 settings.json 옆에 백업(settings.json.bak-클투두-날짜시각)을 남긴다. settings.json 이 링크면 링크 대상을 고친다.
settings.json 이 깨져 있으면 아무것도 안 바꾸고 코드 1로 끝난다.
"""
import argparse
import codecs
import datetime as dt
import json
import os
import re
import shutil
import sys
import time

for _s in (sys.stdout, sys.stderr):   # 윈도우 파이프(cp949)에서도 「—」·한글 때문에 죽지 않게 UTF-8 로
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

MARK = "claude_hook.py"
EVENTS = (("SessionStart", "session"), ("UserPromptSubmit", "prompt"))
TIMEOUT = {"session": 30, "prompt": 15}   # 초. 윈도우는 Git Bash 를 띄우는 데만 몇 초 걸릴 때가 있어 5초로는 가끔 잘렸다
# 훅 명령은 이 래퍼로 돈다: 스크립트가 없으면(폴더를 지움 등) 아무것도 안 하고 0으로 끝난다.
# 그냥 `python 없는파일` 은 코드 2 → Claude Code 는 UserPromptSubmit 의 코드 2를 「프롬프트 막기」로 봐서 모든 메시지가 막힌다.
# 경로·모드·실행 이름은 인자로 넘긴다(경로에 ' 가 있어도 코드가 안 깨지게). Git Bash·PowerShell·sh 어디서 돌아도 같은 모양.
WRAP = ("import os,runpy,sys;f=sys.argv[1];sys.argv=sys.argv[1:];"
        "os.path.isfile(f) and runpy.run_path(f,run_name='__main__')")
SAFE_PY = re.compile(r"[\w./][\w.:/~-]*")   # 띄어쓰기·따옴표 없는 한 낱말(어느 셸에서도 그대로 쓰게). ~ 는 8.3 짧은 이름
WRAP_MARK = "runpy.run_path"                # 래퍼 표식(WRAP 안에 있음)
OLD_SHAPE = re.compile(r'-I "[^"]*claude_hook\.py" (session|prompt)$')   # 12/9까지 만든 모양: python -I "…/claude_hook.py" session
OUR_HOOK = re.compile(r'(?i)[/\\]cltodo[/\\]+(?:bin|scripts)[/\\]+claude_hook\.py(?=$|[\s"\'])')   # 설치본·저장소의 훅
CODEX_HOOK = re.compile(r'claude_hook\.py"? (?:session|prompt) \S+ codex$')   # codex_setup.py 가 만드는 모양(윈도우는 따옴표·래퍼 없음, 어느 폴더든)
# 등록된 훅에서 실행 이름을 가져올 때는 파이썬 이름만(cd·bash·uv 같은 첫 낱말을 쓰면 -I 에서 코드 2 → 프롬프트가 막힌다)
PY_NAME = re.compile(r"(?i)(?:pyw?|pythonw?(?:3(?:\.\d+)?)?)(?:\.exe)?")
RULE = re.compile(r'Bash\(([^\s"]+) "([^"]+)":\*\)|PowerShell\(([^\s"]+) "([^"]+)" \*\)')   # allow 가 만드는 모양
BIN_TODO = re.compile(r"(?i)(?:^|/)ClTodo/bin/todo\.py$")   # 설치본 todo.py(맥·윈도우·옛 설치 위치)


def shown(path):
    """명령에 넣을 경로 모양: 윈도우는 / 로(Git Bash·PowerShell 둘 다 됨), 맥은 홈을 $HOME 으로."""
    p = os.path.abspath(os.path.expanduser(path))
    if os.name == "nt":
        return p.replace("\\", "/")
    home = os.path.expanduser("~")
    return "$HOME" + p[len(home):] if p.startswith(home + os.sep) else p


def read_text(path):
    """바이트로 읽어 BOM(utf-8·utf-16)을 벗긴다(PowerShell 5.1·메모장이 붙인 BOM 때문에 멈추지 않게)."""
    with open(path, "rb") as f:
        raw = f.read()
    if raw.startswith(codecs.BOM_UTF8):
        return raw[len(codecs.BOM_UTF8):].decode("utf-8")
    if raw.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return raw.decode("utf-16")
    return raw.decode("utf-8")


def why(e):
    if isinstance(e, json.JSONDecodeError):
        return f"{e.lineno}번째 줄 {e.colno}번째 글자: {e.msg}"
    if isinstance(e, UnicodeDecodeError):
        return "글자 인코딩이 UTF-8 이 아님"
    if isinstance(e, OSError):
        return e.strerror or str(e)
    return str(e)


def load(path):
    if not os.path.exists(path):
        return {}
    try:
        d = json.loads(read_text(path))
    except (OSError, ValueError) as e:   # 깨져 있으면 여기서 멈춘다(덮어쓰지 않음)
        sys.exit(f"settings.json 을 못 읽어서 아무것도 안 바꿨어요({why(e)}): {path}")
    if not isinstance(d, dict):
        sys.exit(f"settings.json 형식이 이상해요: {path}")
    return d


def peek(path):
    """실행 이름을 짐작하려고 읽기만 한다(못 읽으면 빈 것)."""
    try:
        d = json.loads(read_text(path))
    except (OSError, ValueError):
        return {}
    return d if isinstance(d, dict) else {}


def save(path, d):
    """백업을 남기고 임시 파일에 다 쓴 뒤 바꿔치기. BOM 없는 UTF-8.
    settings.json 이 링크(dotfiles 등)면 링크 대상을 고친다 — 링크를 일반 파일로 바꿔 버리지 않게(임시 파일·백업도 대상 옆)."""
    path = os.path.realpath(path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if os.path.exists(path):
        now = dt.datetime.now()
        bak = f"{path}.bak-클투두-{now:%Y%m%d-%H%M%S}"
        if os.path.exists(bak):   # 같은 초에 또 고치면(설치가 install·allow 를 잇달아 부름) 앞 백업(설치 전 원본)을 덮지 않게
            bak += f"-{now:%f}"
        shutil.copy2(path, bak)
    tmp = path + ".tmp"
    n = 20 if os.name == "nt" else 1   # 윈도우: Claude Code 가 그 파일을 읽는 찰나면 PermissionError → 50ms 뒤 다시
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=2)
            f.write("\n")
            f.flush()
            try:
                os.fsync(f.fileno())   # 바꿔치기 직후 전원이 나가도 빈 settings.json 이 남지 않게(못 하는 드라이브면 넘어감)
            except OSError:
                pass
        for i in range(n):
            try:
                os.replace(tmp, path)
                return
            except PermissionError:
                if i == n - 1:
                    raise
                time.sleep(0.05)
    finally:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass


def ours(c):
    """클투두가 만든 훅 명령인지: ① 래퍼 표식과 claude_hook.py ② 옛 모양 `python -I ".../claude_hook.py" session`
    ③ 경로가 …/ClTodo/bin/claude_hook.py · …/cltodo/scripts/claude_hook.py. claude_hook.py 는 흔한 이름이라
    글자만 보고 고르면 다른 도구의 훅을 지우거나 그 첫 낱말(cd·bash…)을 실행 이름으로 쓰게 된다."""
    return MARK in c.lower() and (WRAP_MARK in c or bool(OLD_SHAPE.search(c)) or bool(OUR_HOOK.search(c))
                                    or bool(CODEX_HOOK.search(c)))


def mine(h):
    """클투두 훅(딕셔너리)인지."""
    return isinstance(h, dict) and isinstance(h.get("command"), str) and ours(h["command"])


def hook_commands(d):
    """등록된 클투두 훅 [(이벤트, 명령)]."""
    hooks = d.get("hooks") if isinstance(d.get("hooks"), dict) else {}
    out = []
    for ev, _ in EVENTS:
        groups = hooks.get(ev)
        for g in groups if isinstance(groups, list) else []:
            hs = g.get("hooks") if isinstance(g, dict) else None
            out += [(ev, h["command"]) for h in (hs if isinstance(hs, list) else []) if mine(h)]
    return out


def strip(hooks):
    """클투두 훅만 걷어 낸다. 걷어 낸 개수를 돌려준다."""
    n = 0
    for ev, _ in EVENTS:
        groups = hooks.get(ev)
        if not isinstance(groups, list):
            continue
        kept = []
        for g in groups:
            hs = g.get("hooks") if isinstance(g, dict) else None
            if not isinstance(hs, list):
                kept.append(g)       # 모르는 모양은 그대로 둔다
                continue
            rest = [h for h in hs if not mine(h)]
            n += len(hs) - len(rest)
            if rest:
                kept.append({**g, "hooks": rest})
        if kept:
            hooks[ev] = kept
        else:
            hooks.pop(ev, None)
    return n


def short_path(p):
    """윈도우: 띄어쓰기가 든 경로(Program Files 아래, 이름에 띄어쓰기가 있는 사용자 폴더 등)를 8.3 짧은 이름으로.
    짧은 이름이 없으면(그 드라이브에서 꺼 둠) 그대로."""
    try:
        import ctypes
        get = ctypes.windll.kernel32.GetShortPathNameW
        n = get(p, None, 0)
        buf = ctypes.create_unicode_buffer(n or 1)
        if n and get(p, buf, n):
            return buf.value
    except Exception:
        pass
    return p


def py_word(c):
    """훅 명령의 첫 낱말이 파이썬 실행 이름(py·python·python3·python3.N, w·.exe 붙은 것도, 경로여도 됨)이면 그것."""
    w = (c.split() or [""])[0]
    return w if SAFE_PY.fullmatch(w) and PY_NAME.fullmatch(re.split(r"[/\\]", w)[-1]) else None


def pick_python(want, d):
    """훅·허용 규칙·스킬에 쓸 실행 이름: --python > 이미 등록된 클투두 훅의 것(파이썬 이름일 때만) > 기본(윈도우 python · 맥 python3)."""
    if want:
        py = want
        if os.name == "nt" and not SAFE_PY.fullmatch(py.replace("\\", "/")) and os.path.isfile(py):
            py = short_path(os.path.abspath(py))   # 띄어쓰기 든 절대 경로 → 따옴표 없이 쓰게(Git Bash·PowerShell 둘 다)
        py = py.replace("\\", "/")
        if not SAFE_PY.fullmatch(py):
            sys.exit(f"--python 에는 띄어쓰기·따옴표 없는 실행 이름을 주세요(예: python, py): {want}")
        return py
    for _, c in hook_commands(d):
        w = py_word(c)
        if w:
            return w
    return "python" if os.name == "nt" else "python3"


def want_rules(py, todo):
    """allow 가 넣는 규칙(훅이 Claude 에게 알려 주는 명령 모양과 똑같이)."""
    rules = [f'Bash({py} "{shown(todo)}":*)', f'Bash({py} "{todo}":*)']
    if os.name == "nt":   # Claude Code 의 PowerShell 도구용(권한 문서: Bash 규칙과 같은 모양, 끝의 「 *」가 나머지 인자)
        rules += [f'PowerShell({py} "{shown(todo)}" *)', f'PowerShell({py} "{todo}" *)']
    return list(dict.fromkeys(rules))


def same_path(a, b):
    """경로 글자 둘이 같은 파일인지($HOME/…·/·\\ 차이 무시, 윈도우는 대소문자도)."""
    def norm(p):
        if p.startswith(("$HOME/", "$HOME\\")):
            p = os.path.expanduser("~") + p[5:]
        p = p.replace("\\", "/")
        return p.lower() if os.name == "nt" else p
    return norm(a) == norm(b)


def our_rule(r, todo):
    """allow 가 만드는 모양의 규칙이면서 todo(--todo) 나 …/ClTodo/bin/todo.py 를 가리키는지.
    인자를 줄이는 등 손으로 고친 규칙, 다른 todo.py(개발용 저장소 등) 규칙은 아니다."""
    m = RULE.fullmatch(r) if isinstance(r, str) else None
    if not m:
        return False
    t = m[2] or m[4]
    return same_path(t, todo) or bool(BIN_TODO.search(t.replace("\\", "/")))


def allow_state(d, todo, py):
    """허용 규칙 상태(status --json): none · current(지금 allow 가 쓸 규칙 그대로) · other(클투두 규칙이 있지만 다름)."""
    perms = d.get("permissions")
    allow = perms.get("allow") if isinstance(perms, dict) else None
    have = [r for r in allow if our_rule(r, todo)] if isinstance(allow, list) else []
    if not have:
        return "none"
    return "current" if sorted(have) == sorted(want_rules(py, todo)) else "other"


def hook_command(py, hook, mode):
    """훅 명령 한 줄: 스크립트가 없으면 0으로 끝냄(래퍼), 입출력 UTF-8(-X utf8), 환경변수·사용자 패키지 안 봄(-I).
    끝의 실행 이름은 훅이 Claude 에게 알려 주는 todo.py 명령에 쓴다."""
    return f'{py} -I -X utf8 -c "{WRAP}" "{shown(hook)}" {mode} {py}'


def fill_skill(text, py, todo, setup):
    """SKILL.md 의 맥 기준 명령을 이 기기의 실제 실행 이름·경로로 바꾼다.
    윈도우는 T=…·"$T" 를 PowerShell 이 못 쓰니 명령마다 경로를 바로 넣는다(Bash·PowerShell 어디에 붙여도 됨)."""
    out = []
    for ln in text.splitlines(True):
        if ln.startswith('T="'):
            if os.name == "nt":
                continue
            ln = re.sub(r'^T="[^"]*"', lambda m: f'T="{shown(todo)}"', ln)
        out.append(ln)
    text = "".join(out)
    text = text.replace('python3 "$T"', f'{py} "{shown(todo)}"' if os.name == "nt" else f'{py} "$T"')
    return re.sub(r'python3 "[^"\n]*/claude_setup\.py"', lambda m: f'{py} "{shown(setup)}"', text)


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["install", "uninstall", "status", "allow", "disallow", "skill"])
    ap.add_argument("sub", nargs="?")
    ap.add_argument("--todo", default=os.path.join(here, "todo.py"))
    ap.add_argument("--skill", default=None, help="SKILL.md 가 있는 폴더")
    ap.add_argument("--hook", default=os.path.join(here, "claude_hook.py"))
    ap.add_argument("--settings", default=os.path.expanduser("~/.claude/settings.json"))
    ap.add_argument("--python", default=None, help="훅·허용 규칙·스킬에 쓸 파이썬 실행 이름(예: python, py)")
    ap.add_argument("--json", action="store_true", help="status 를 설치 스크립트용 JSON 한 줄로")
    a = ap.parse_args()
    a.settings = os.path.abspath(os.path.expanduser(a.settings))
    todo = os.path.abspath(os.path.expanduser(a.todo))

    if a.cmd == "skill":
        dest = os.path.join(os.path.dirname(a.settings), "skills", "cltodo")
        if a.sub == "uninstall":
            shutil.rmtree(dest, ignore_errors=True)
            if os.path.exists(dest):
                sys.exit(f"cltodo 스킬을 못 지웠어요: {dest}")
            print("cltodo 스킬: 지웠어요")
            return
        src = a.skill or next((p for p in (os.path.join(here, "skill"), os.path.join(here, "..", "skill"))
                               if os.path.exists(os.path.join(p, "SKILL.md"))), None)
        if not src:
            sys.exit("SKILL.md 를 못 찾았어요 (--skill 폴더)")
        py = pick_python(a.python, {} if a.python else peek(a.settings))
        text = fill_skill(read_text(os.path.join(src, "SKILL.md")), py, a.todo, os.path.abspath(__file__))
        os.makedirs(dest, exist_ok=True)
        with open(os.path.join(dest, "SKILL.md"), "w", encoding="utf-8", newline="") as f:   # 줄바꿈은 원본 그대로
            f.write(text)
        print(f"cltodo 스킬: 놓았어요 → {dest}")
        return

    d = load(a.settings)
    if a.cmd in ("allow", "disallow"):
        # todo.py 실행만 허용. 훅이 Claude에게 알려 주는 명령 모양과 똑같이 맞춘다
        rules = want_rules(pick_python(a.python, d), todo) if a.cmd == "allow" else []
        perms = d.get("permissions", {})
        allow = perms.get("allow", []) if isinstance(perms, dict) else None
        if not isinstance(allow, list):   # 모르는 모양이면 덮어쓰지 않는다
            sys.exit(f"settings.json 의 permissions 모양이 이상해서 안 바꿨어요: {a.settings}")
        if sorted(r for r in allow if our_rule(r, todo)) == sorted(rules):   # 순서만 다르면 다시 쓰지 않는다(백업도 안 쌓임)
            print("권한 규칙: 바뀐 것 없음")
            return
        new, put = [], False
        for r in allow:                   # 클투두 규칙은 첫 클투두 규칙 자리에(없으면 맨 뒤에). 다른 규칙은 그대로
            if not our_rule(r, todo):
                new.append(r)
            elif not put:
                new += rules
                put = True
        if not put:
            new += rules
        if new:
            perms["allow"] = new
        else:
            perms.pop("allow", None)
        if perms:
            d["permissions"] = perms
        else:
            d.pop("permissions", None)
        save(a.settings, d)
        print("권한 규칙: " + ("todo.py 실행을 허용했어요" if a.cmd == "allow" else "지웠어요"))
        for r in rules:
            print("  " + r)
        return

    found = hook_commands(d)
    if a.cmd == "status":
        on = {ev for ev, _ in found}
        hooks = "on" if len(on) == len(EVENTS) else "off" if not found else "partial"
        old = any(WRAP_MARK not in c for _, c in found)   # 스크립트가 없으면 코드 2(프롬프트 막힘)로 끝나는 모양
        if a.json:   # 설치 스크립트용(install.ps1·uninstall.ps1·맥 install.sh): 한 줄
            print(json.dumps({"hooks": hooks, "hooks_old_shape": old,
                              "allow": allow_state(d, todo, pick_python(a.python, d))}, separators=(",", ":")))
            return
        print("Claude 연결: " + {"on": "켜짐", "off": "꺼짐", "partial": "일부만 등록됨"}[hooks])
        for _, c in found:
            print("  " + c)
        if old:
            print("  (옛 모양 — install 을 다시 하면 새 모양으로 바뀌어요)")
        return

    if "hooks" in d and not isinstance(d["hooks"], dict):
        sys.exit(f"settings.json 의 hooks 모양이 이상해서 안 바꿨어요: {a.settings}")
    py = pick_python(a.python, d) if a.cmd == "install" else None   # 옛 훅을 걷어 내기 전에 실행 이름을 짐작
    hooks = d.get("hooks", {})
    before = json.dumps(d, sort_keys=True)
    strip(hooks)
    if a.cmd == "install":
        hook = os.path.abspath(os.path.expanduser(a.hook))
        if not os.path.exists(hook):
            sys.exit(f"훅 스크립트가 없어요: {hook}")
        for ev, mode in EVENTS:
            groups = hooks.setdefault(ev, [])
            if not isinstance(groups, list):
                sys.exit(f"settings.json 의 hooks.{ev} 모양이 이상해서 안 바꿨어요: {a.settings}")
            groups.append({"hooks": [{"type": "command", "command": hook_command(py, hook, mode),
                                      "timeout": TIMEOUT[mode]}]})
    if hooks:
        d["hooks"] = hooks
    else:
        d.pop("hooks", None)
    if json.dumps(d, sort_keys=True) == before:
        print("Claude 연결: 바뀐 것 없음")
        return
    save(a.settings, d)
    print("Claude 연결: " + ("켰어요 — 새 대화부터 할일이 들어가요" if a.cmd == "install" else "껐어요"))


if __name__ == "__main__":
    main()
