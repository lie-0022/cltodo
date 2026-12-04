#!/usr/bin/env python3
"""클투두 ↔ Claude Code 연결을 켜고 끈다 (~/.claude/settings.json 의 hooks).

  claude_setup.py install [--hook 경로] [--settings 경로]   훅 2개 등록(이미 있으면 경로만 맞춤)
  claude_setup.py uninstall [--settings 경로]               클투두 훅만 지움(다른 훅은 그대로)
  claude_setup.py status [--settings 경로]
  claude_setup.py allow [--todo 경로]      todo.py 실행을 물어보지 않고 허용하는 규칙 추가(사용자가 직접 실행)
  claude_setup.py disallow                 그 규칙 지움
  claude_setup.py skill install|uninstall [--skill 폴더]   cltodo 스킬을 ~/.claude/skills/cltodo 에 놓기/지우기

고치기 전에 settings.json 옆에 백업(settings.json.bak-클투두-날짜시각)을 남긴다.
"""
import argparse
import datetime as dt
import json
import os
import shutil
import sys

MARK = "claude_hook.py"
EVENTS = (("SessionStart", "session"), ("UserPromptSubmit", "prompt"))


def load(path):
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as f:
        d = json.load(f)   # 깨져 있으면 여기서 멈춘다(덮어쓰지 않음)
    if not isinstance(d, dict):
        sys.exit(f"settings.json 형식이 이상해요: {path}")
    return d


def save(path, d):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if os.path.exists(path):
        shutil.copy2(path, f"{path}.bak-클투두-{dt.datetime.now():%Y%m%d-%H%M%S}")
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(tmp, path)


def strip(hooks):
    """클투두 훅만 걷어 낸다. 걷어 낸 개수를 돌려준다."""
    n = 0
    for ev, _ in EVENTS:
        groups = hooks.get(ev)
        if not isinstance(groups, list):
            continue
        kept = []
        for g in groups:
            hs = [h for h in g.get("hooks", []) if MARK not in h.get("command", "")]
            n += len(g.get("hooks", [])) - len(hs)
            if hs:
                kept.append({**g, "hooks": hs})
        if kept:
            hooks[ev] = kept
        else:
            hooks.pop(ev, None)
    return n


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["install", "uninstall", "status", "allow", "disallow", "skill"])
    ap.add_argument("sub", nargs="?")
    ap.add_argument("--todo", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "todo.py"))
    ap.add_argument("--skill", default=None, help="SKILL.md 가 있는 폴더")
    ap.add_argument("--hook", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "claude_hook.py"))
    ap.add_argument("--settings", default=os.path.expanduser("~/.claude/settings.json"))
    a = ap.parse_args()

    if a.cmd == "skill":
        dest = os.path.join(os.path.dirname(a.settings), "skills", "cltodo")
        if a.sub == "uninstall":
            shutil.rmtree(dest, ignore_errors=True)
            print("cltodo 스킬: 지웠어요")
            return
        here = os.path.dirname(os.path.abspath(__file__))
        src = a.skill or next((p for p in (os.path.join(here, "skill"), os.path.join(here, "..", "skill"))
                               if os.path.exists(os.path.join(p, "SKILL.md"))), None)
        if not src:
            sys.exit("SKILL.md 를 못 찾았어요 (--skill 폴더)")
        os.makedirs(dest, exist_ok=True)
        text = open(os.path.join(src, "SKILL.md"), encoding="utf-8").read()
        with open(os.path.join(dest, "SKILL.md"), "w", encoding="utf-8") as f:
            f.write(text)
        print(f"cltodo 스킬: 놓았어요 → {dest}")
        return

    d = load(a.settings)
    if a.cmd in ("allow", "disallow"):
        # todo.py 실행만 허용. 훅이 Claude에게 알려 주는 명령 모양과 똑같이 맞춘다
        todo = os.path.abspath(os.path.expanduser(a.todo))
        if os.name == "nt":
            shown, py = todo.replace("\\", "/"), "python"
        else:
            shown, py = todo.replace(os.path.expanduser("~"), "$HOME", 1), "python3"
        rules = [f'Bash({py} "{shown}":*)', f'Bash({py} "{todo}":*)']
        perms = d.get("permissions") if isinstance(d.get("permissions"), dict) else {}
        allow = perms.get("allow") if isinstance(perms.get("allow"), list) else []
        kept = [r for r in allow if not (isinstance(r, str) and "todo.py" in r and "ClTodo" in r.replace("cltodo", "ClTodo"))]
        new = kept + (list(dict.fromkeys(rules)) if a.cmd == "allow" else [])
        if new == allow:
            print("권한 규칙: 바뀐 것 없음")
            return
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
        for r in (rules if a.cmd == "allow" else []):
            print("  " + r)
        return
    hooks = d.get("hooks") if isinstance(d.get("hooks"), dict) else {}
    found = [h.get("command", "") for ev, _ in EVENTS for g in hooks.get(ev, []) for h in g.get("hooks", [])
             if MARK in h.get("command", "")]

    if a.cmd == "status":
        print("Claude 연결: " + ("켜짐" if len(found) == len(EVENTS) else "꺼짐" if not found else "일부만 등록됨"))
        for c in found:
            print("  " + c)
        return

    before = json.dumps(d, sort_keys=True)
    strip(hooks)
    if a.cmd == "install":
        hook = os.path.abspath(os.path.expanduser(a.hook))
        if not os.path.exists(hook):
            sys.exit(f"훅 스크립트가 없어요: {hook}")
        if os.name == "nt":   # 윈도우: python, 경로는 / 로(훅이 Git Bash·cmd 어느 쪽에서 돌아도 되게)
            py, shown = "python", hook.replace("\\", "/")
        else:
            py, shown = "python3", hook.replace(os.path.expanduser("~"), "$HOME", 1)
        for ev, mode in EVENTS:
            hooks.setdefault(ev, []).append(
                {"hooks": [{"type": "command", "command": f'{py} -I "{shown}" {mode}', "timeout": 5}]})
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
