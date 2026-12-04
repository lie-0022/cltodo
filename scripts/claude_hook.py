#!/usr/bin/env python3
"""클투두 ↔ Claude Code 연결 훅 (읽기 전용).

  session : 세션을 시작할 때(SessionStart) 지금 할 일을 Claude 컨텍스트에 넣는다
  prompt  : 메시지를 보낼 때마다(UserPromptSubmit) 지난번 뒤로 바뀐 것만 넣는다.
            바뀐 게 없으면 아무것도 안 넣는다(컨텍스트 아낌)
            + 놓침 방지 한 줄: 메시지에 「했어·보냈어·끝냈어」 같은 말이 있거나, 대화가 길어졌을 때(20번째마다)

세션 시작 때 같이 넣는 것: 지금 프로젝트 이름(할일에 붙이라고), 처음 설정이 안 됐으면 그 안내.
목록이 60개를 넘으면 오늘·밀림 + 지금 프로젝트 일만 자세히, 나머지는 분류별 개수만 넣는다.

데이터 파일은 읽기만 한다. 고치는 건 늘 scripts/todo.py (잠금을 잡고 씀).
~/.claude/settings.json 의 hooks 에 등록해서 쓴다 — README 「Claude 연결」 참고.
"""
import datetime as dt
import json
import os
import sys
import time
import unicodedata
from pathlib import Path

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


SUPPORT = Path(support_dir())
for _s in (sys.stdout,):   # 윈도우에서도 UTF-8로 내보낸다
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass


def config():
    try:
        c = json.loads((SUPPORT / "config.json").read_text(encoding="utf-8"))
        return c if isinstance(c, dict) else {}
    except Exception:
        return {}


CONFIG = config()
# 데이터 위치: ① 환경변수 ② config.json 의 "data" ③ 기본 위치 (위젯·todo.py 와 같은 순서)
DATA = Path(os.path.expanduser(os.environ.get("CLTODO_DATA") or CONFIG.get("data")
                               or str(SUPPORT / "todos.json")))
STATE = SUPPORT / "claude"
_py = "python" if os.name == "nt" else "python3"
_here = str(Path(__file__).resolve().parent / "todo.py")
if os.name == "nt":
    _here = _here.replace("\\", "/")
else:
    _here = _here.replace(str(Path.home()), "$HOME", 1)
TODO_PY = f'{_py} "{_here}"'
WD = "월화수목금토일"
STATUS = {"todo": "", "doing": "하는 중", "waiting": "답 기다림", "done": "끝"}


def nfc(s):
    return unicodedata.normalize("NFC", s or "")


def day(s):
    try:
        d = dt.date.fromisoformat(s)
    except (TypeError, ValueError):
        return s or ""
    return f"{d.month}/{d.day}({WD[d.weekday()]})"


def load():
    try:
        return json.loads(DATA.read_text(encoding="utf-8"))
    except Exception:
        return None


def is_done(it):
    return it.get("status") == "done"


def due_note(it, today):
    due = it.get("due")
    if not due:
        return ""
    if due < today:
        return f"{day(due)} 밀림"
    if due == today:
        return "오늘"
    return day(due)


def project_of(cwd):
    """대화를 연 폴더 → 프로젝트 이름(git 저장소면 그 뿌리 폴더 이름, 아니면 폴더 이름). 홈·루트면 없음."""
    if not cwd:
        return None
    p = Path(cwd)
    try:
        if p == Path.home() or p == Path(p.anchor):
            return None
        for q in (p, *p.parents):
            if q == Path.home() or q == Path(q.anchor):
                break
            if (q / ".git").exists():
                return nfc(q.name)
    except OSError:
        pass
    return nfc(p.name) or None


DONE_WORDS = ("했어", "했음", "했다", "했습니다", "했어요", "보냈", "끝냈", "끝났", "완료", "올렸", "제출", "냈어", "마쳤",
              "처리했", "다녀왔", "받았", "done", "finished", "sent", "shipped", "submitted")


def line(it, today, memo=False):
    bits = [x for x in (due_note(it, today), STATUS.get(it.get("status"), "")) if x]
    s = f"- [{it['id']}] {nfc(it.get('title'))}" + (f" @{nfc(it['project'])}" if it.get("project") else "")
    if bits:
        s += " — " + " · ".join(bits)
    if memo and it.get("memo"):
        m = nfc(it["memo"]).replace("\n", " ")
        s += f"\n    {m[:90]}{'…' if len(m) > 90 else ''}"
    return s


def snapshot(d):
    return {it["id"]: {"t": nfc(it.get("title")), "s": it.get("status"), "d": it.get("due"),
                       "c": nfc(it.get("cat"))} for it in d.get("items", [])}


def state_file(sid):
    safe = "".join(ch for ch in (sid or "default") if ch.isalnum() or ch in "-_")[:80]
    return STATE / f"{safe}.json"


def save_state(sid, d):
    STATE.mkdir(parents=True, exist_ok=True)
    tmp = state_file(sid).with_suffix(".tmp")
    tmp.write_text(json.dumps(snapshot(d), ensure_ascii=False), encoding="utf-8")
    tmp.replace(state_file(sid))
    # 7일 넘은 세션 기록은 지운다
    cutoff = time.time() - 7 * 86400
    for f in list(STATE.glob("*.json")) + list(STATE.glob("*.n")):
        try:
            if f.stat().st_mtime < cutoff:
                f.unlink()
        except OSError:
            pass


ONBOARD = {
    # 설치할 때 터미널에서 이미 허락함 → 바로 진행
    "consented": "[클투두 처음 설정] 사용자가 설치할 때 허락했다. 이번 대화 첫 답에서 cltodo 스킬의 「처음 설정」 절차를 "
                 "진행한다(이미 적어 둔 할일 찾아서 목록 보여 주기 → 고른 것만 가져오기 → 프로젝트 표시).",
    # 아직 안 물어봄 → 한 번만 묻는다
    "pending": "[클투두 처음 설정] 아직 안 했다. 이번 대화 첫 답 끝에 한 번만 물어본다: 「클투두 처음 설정을 할까요? "
               "① 이미 적어 둔 할일(TODO.md·메모의 체크박스)을 찾아 목록으로 보여 드리고 고른 것만 가져오기 "
               "② 할일에 프로젝트 이름 붙이기. 허락하시면 한 번에 진행해요.」 허락하면 cltodo 스킬의 「처음 설정」 절차를 따르고, "
               "거절하면 `todo.py setup declined` 로 기록해 다시 묻지 않는다. 사용자가 급한 일을 하는 중이면 그 일을 먼저 한다.",
}


def session_text(d, cwd=None):
    today = dt.date.today().isoformat()
    proj = project_of(cwd)
    items = [it for it in d.get("items", []) if not is_done(it)]
    urgent = sorted([it for it in items if it.get("due") and it["due"] <= today], key=lambda x: x["due"])
    out = [f"[클투두] 사용자의 할일 위젯 — {day(today)} 기준 열린 일 {len(items)}개, 오늘·밀림 {len(urgent)}개"]
    if urgent:
        out.append("■ 오늘·밀림")
        out += [line(it, today, memo=True) for it in urgent]
    cats = d.get("categories") or sorted({it.get("cat") for it in items})
    rest_all = [it for it in items if it not in urgent]
    mine = [it for it in rest_all if proj and nfc(it.get("project")) == proj]
    if mine:
        out.append(f"■ 지금 프로젝트(@{proj})")
        out += [line(it, today) for it in sorted(mine, key=lambda x: (x.get("due") or "9999", nfc(x.get("title"))))]
    others = [it for it in rest_all if it not in mine]
    if len(items) > 60:      # 너무 많으면 나머지는 개수만(필요하면 todo.py list 로 읽는다)
        counts = {}
        for it in others:
            counts[nfc(it.get("cat"))] = counts.get(nfc(it.get("cat")), 0) + 1
        out.append("■ 그 밖 " + str(len(others)) + "개 — " + " · ".join(f"{k} {v}" for k, v in counts.items())
                   + f"  (자세히: `{TODO_PY} list`)")
    else:
        out.append("■ 분류별 (마감 없는 것·나중 것)")
        for c in cats:
            rest = [it for it in others if nfc(it.get("cat")) == nfc(c)]
            if rest:
                rest.sort(key=lambda x: (x.get("due") or "9999", nfc(x.get("title"))))
                out.append(f"{nfc(c)}:")
                out += ["  " + line(it, today) for it in rest]
    out.append(
        "규칙: 대화 중 할 일이 새로 생기거나·끝나거나·상태/마감이 바뀌면 묻지 말고 "
        f"`{TODO_PY} add|done|set|rm` 로 바로 고친다(JSON 직접 수정 금지, 날짜는 요일 계산해 확인). "
        "사용자가 「그거 했어」처럼 말하면 제목이 아니라 맥락(메모·분류·대화 내용)으로 맞는 항목을 찾고, "
        "후보가 둘 이상이라 헷갈릴 때만 묻는다. 고친 뒤 한 줄로 알린다. 분류 추가는 `cats add 이름`. "
        "사용자가 「할일 반영해·정리해」라고 하거나 한꺼번에 맞춰야 할 때는 cltodo 스킬을 쓴다."
    )
    if proj:
        out.append(f"지금 프로젝트: {proj} — 이 프로젝트 일로 새로 넣을 때는 `add … --project \"{proj}\"` 를 붙인다"
                   "(프로젝트와 상관없는 개인 일에는 붙이지 않는다).")
    ob = CONFIG.get("onboard", "pending")
    if ob in ONBOARD:
        out.append(ONBOARD[ob])
    extra = (CONFIG.get("rules") or "").strip()   # 사람마다 다른 규칙(config.json 의 "rules")
    if extra:
        out.append("개인 규칙: " + extra)
    return "\n".join(out)


def diff_text(old, d):
    today = dt.date.today().isoformat()
    new = snapshot(d)
    byid = {it["id"]: it for it in d.get("items", [])}
    added, done, changed, removed = [], [], [], []
    for i, n in new.items():
        o = old.get(i)
        if o is None:
            if n["s"] != "done":
                added.append(line(byid[i], today))
        elif n["s"] == "done" and o["s"] != "done":
            done.append(f"- {n['t']}")
        elif n != o:
            changed.append(line(byid[i], today))
    for i, o in old.items():
        if i not in new and o["s"] != "done":
            removed.append(f"- {o['t']}")
    if not (added or done or changed or removed):
        return ""
    out = ["[클투두] 지난 메시지 뒤로 바뀐 할일 (위젯이나 다른 세션에서 고친 것 포함)"]
    for name, xs in (("추가", added), ("끝냄", done), ("바뀜", changed), ("지움", removed)):
        if xs:
            out.append(f"{name}:")
            out += xs
    return "\n".join(out)


def nudge(sid, prompt, d):
    """놓침 방지 한 줄(config.json 의 "nudge": false 로 끈다). 열린 일이 없으면 안 넣는다."""
    if CONFIG.get("nudge") is False or not any(not is_done(it) for it in d.get("items", [])):
        return
    cf = STATE / (state_file(sid).stem + ".n")
    try:
        n = int(cf.read_text()) + 1
    except Exception:
        n = 1
    try:
        cf.write_text(str(n))
    except OSError:
        pass
    low = nfc(prompt).lower()
    if any(w in low for w in DONE_WORDS):
        print("[클투두] 끝낸 일을 말한 것 같다 — 할일 목록에 맞는 항목이 있으면 맥락으로 찾아 반영한다(없으면 그냥 넘어간다).")
    elif n % 20 == 0:
        print("[클투두] 대화가 길어졌다 — 이 대화에서 끝났거나 새로 생긴 일 중 아직 반영 안 한 것이 있으면 지금 반영한다.")


def main():
    if os.environ.get("CLTODO_OFF"):       # 측정용: 훅을 잠깐 끈다(있을 때·없을 때 비교)
        return
    mode = sys.argv[1] if len(sys.argv) > 1 else "session"
    try:
        payload = json.load(sys.stdin)
    except Exception:
        payload = {}
    sid = payload.get("session_id", "default")
    cwd = payload.get("cwd")
    d = load()
    if d is None:
        return
    if mode == "session":
        print(session_text(d, cwd))
        save_state(sid, d)
    elif mode == "prompt":
        f = state_file(sid)
        try:
            old = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            # 처음 보는 세션(훅 등록 전에 시작한 세션 등) → 전체를 한 번 넣는다
            print(session_text(d, cwd))
            save_state(sid, d)
            return
        t = diff_text(old, d)
        if t:
            print(t)
            save_state(sid, d)
        nudge(sid, payload.get("prompt") or "", d)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass  # 훅이 실패해도 대화는 막지 않는다
