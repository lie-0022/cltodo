#!/usr/bin/env python3
"""클투두 ↔ Codex(GPT) 연결을 켜고 끈다. Claude 쪽 claude_setup.py 와 같은 구실이고, 훅·스킬 원본도 같은 파일을 쓴다.

  codex_setup.py install [--python 이름]     훅 2개(~/.codex/hooks.json) + cltodo 스킬(~/.agents/skills/cltodo)
  codex_setup.py uninstall                   클투두 것만 지움(훅·스킬·허용 규칙)
  codex_setup.py allow [--python 이름]       todo.py 실행을 물어보지 않고 허용하는 규칙(~/.codex/rules/cltodo.rules). 사용자가 직접 실행
  codex_setup.py disallow                    그 규칙 지움
  codex_setup.py hint                        켜져 있는데 허용 규칙이 없으면 allow 하는 명령을 알려 줌(설치기가 끝에 부름)
  codex_setup.py status                      on | off | partial 한 낱말

새 훅은 Codex 가 바로 돌리지 않는다: 사용자가 한 번 검토·신뢰해야 한다(터미널은 /hooks, 앱은 설정 > Hooks). 이 스크립트가 대신 하지 않는다.
신뢰는 훅 내용마다 기억되므로 훅 명령 모양을 바꾸면 모든 사용자가 다시 승인해야 한다 → 되도록 바꾸지 않는다.
CODEX_HOME 이 있으면 ~/.codex 대신 그 폴더. 고치기 전에 옆에 백업을 남기고, hooks.json 이 깨져 있으면 아무것도 안 바꾸고 코드 1.
"""
import argparse
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import claude_setup as cs   # noqa: E402  (훅 고르기·백업·저장·실행 이름을 같이 쓴다)

RULE_HEAD = "# 클투두: todo.py 실행만 묻지 않고 허용 (codex_setup.py allow 가 만듦, 지우기: disallow)\n"


def plain(path):
    """따옴표 안에서도 풀리는 것($HOME) 없이 그대로인 절대 경로 — Codex 규칙은 글자 그대로 맞춰 본다."""
    p = os.path.abspath(path)
    return p.replace("\\", "/") if os.name == "nt" else p


def command(py, hook, mode):
    """훅 명령. 끝의 codex 는 claude_hook.py 가 Codex 모양(JSON·절대 경로)으로 내보내게 한다.
    윈도우는 어느 셸이 받아도 깨지지 않게 따옴표 없이(띄어쓰기 든 경로는 8.3 짧은 이름)."""
    if os.name == "nt":
        p = cs.short_path(hook) if " " in hook else hook
        if " " not in p:
            return f"{py} -I -X utf8 {plain(p)} {mode} {py} codex"
    return cs.hook_command(py, hook, mode) + " codex"


def rule_text(py, todo):
    pats = [plain(todo)] + ([os.path.abspath(todo)] if os.name == "nt" else [])
    return RULE_HEAD + "prefix_rule(\n    pattern = [%s, %s],\n    decision = \"allow\",\n)\n" % (
        json.dumps(py), json.dumps(pats, ensure_ascii=False))


def skill_text(py, todo):
    """SKILL.md 의 명령을 절대 경로로(T=… 변수를 쓰면 허용 규칙과 안 맞는다), Claude 설정 안내는 Codex 것으로."""
    src = next((p for p in (os.path.join(HERE, "skill", "SKILL.md"), os.path.join(HERE, "..", "skill", "SKILL.md"))
                if os.path.exists(p)), None)
    if not src:
        sys.exit("SKILL.md 를 못 찾았어요")
    out = []
    for ln in cs.read_text(src).splitlines(True):
        if ln.startswith('T="'):
            continue
        if ln.startswith("python3 ") and "claude_setup.py" in ln:
            ln = f'{py} "{plain(os.path.join(HERE, "codex_setup.py"))}" allow\n'
        out.append(ln)
    t = "".join(out).replace('python3 "$T"', f'{py} "{plain(todo)}"')
    if os.name == "nt":    # 까닭은 claude_hook.py codex_main
        t += '\n윈도우 명령 모양: 값은 번호·분류·날짜까지 모두 큰따옴표로(`done "1a2b3c"`, `--due "1/2"`), 여러 건은 `;` 로 잇고 변수·파이프·`&` 는 쓰지 않는다. 그래야 허용 규칙이 맞는다.\n'
    return t.replace("~/.claude/settings.json", "~/.codex/rules/cltodo.rules").replace("Claude", "Codex")


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)


def main():
    home = os.path.abspath(os.path.expanduser(os.environ.get("CODEX_HOME") or "~/.codex"))
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["install", "uninstall", "status", "hint", "allow", "disallow"])
    ap.add_argument("--python", default=None)
    a = ap.parse_args()
    path = os.path.join(home, "hooks.json")
    skill = os.path.join(os.path.expanduser("~"), ".agents", "skills", "cltodo")
    rules = os.path.join(home, "rules", "cltodo.rules")
    todo, hook = os.path.join(HERE, "todo.py"), os.path.join(HERE, "claude_hook.py")

    if a.cmd == "disallow":
        if os.path.exists(rules):
            os.remove(rules)
        print("Codex 허용 규칙: 지웠어요")
        return
    try:
        d = json.loads(cs.read_text(path)) if os.path.exists(path) else {}
        if not isinstance(d, dict) or not isinstance(d.get("hooks", {}), dict):
            raise ValueError("모양이 이상함")
    except (OSError, ValueError) as e:
        sys.exit(f"hooks.json 을 못 읽어서 아무것도 안 바꿨어요({cs.why(e)}): {path}")
    found = {ev for ev, _ in cs.hook_commands(d)}
    if a.cmd == "status":
        print("off" if not found else "on" if len(found) == len(cs.EVENTS) else "partial")
        return
    if a.cmd == "hint":
        if found and not os.path.exists(rules):
            exe = f'& "{sys.executable}"' if os.name == "nt" else "python3"
            print("Codex가 할일을 고칠 때마다 승인을 물어요. 매번 묻지 않게 하려면 터미널에서 한 번:")
            print(f'  {exe} "{os.path.join(HERE, "codex_setup.py")}" allow')
        return
    py = cs.pick_python(a.python, d)
    if a.cmd == "allow":
        write(rules, rule_text(py, todo))
        print(f"Codex 허용 규칙: todo.py 실행을 허용했어요 → {rules}")
        return

    before = json.dumps(d, sort_keys=True)
    hooks = d.get("hooks", {})
    cs.strip(hooks)
    if a.cmd == "install":
        for ev, mode in cs.EVENTS:
            if not isinstance(hooks.setdefault(ev, []), list):
                sys.exit(f"hooks.json 의 {ev} 모양이 이상해서 안 바꿨어요: {path}")
            hooks[ev].append({"hooks": [{"type": "command", "command": command(py, hook, mode),
                                         "timeout": cs.TIMEOUT[mode]}]})
    if hooks:
        d["hooks"] = hooks
    else:
        d.pop("hooks", None)
    if json.dumps(d, sort_keys=True) != before:
        cs.save(path, d)
    if a.cmd == "uninstall":
        shutil.rmtree(skill, ignore_errors=True)
        if os.path.exists(rules):
            os.remove(rules)
        print("Codex 연결: 껐어요")
        return
    write(os.path.join(skill, "SKILL.md"), skill_text(py, todo))
    print("Codex 연결: 켰어요. 마지막으로 한 번만 승인해 주세요 — 승인 전에는 할일이 저절로 안 들어가요")
    print("  터미널 Codex: /hooks 를 쳐서 클투두 훅 2개를 신뢰(trust) · Codex 앱: 설정 > Hooks 에서 신뢰")


if __name__ == "__main__":
    main()
