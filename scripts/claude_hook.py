#!/usr/bin/env python3
"""클투두 ↔ Claude Code 연결 훅 (읽기 전용).

  session : 세션을 시작할 때(SessionStart) 지금 할 일을 Claude 컨텍스트에 넣는다
  prompt  : 메시지를 보낼 때마다(UserPromptSubmit) 지난번 뒤로 바뀐 것만 넣는다.
            바뀐 게 없으면 아무것도 안 넣는다(컨텍스트 아낌)
            + 놓침 방지 한 줄: 메시지에 「했어·보냈어·끝냈어」 같은 말이 있거나, 대화가 길어졌을 때(20번째마다)

세션 시작 때 같이 넣는 것: 지금 프로젝트 이름(할일에 붙이라고), 처음 설정이 안 됐으면 그 안내.
목록이 60개를 넘으면 오늘·밀림 + 지금 프로젝트 일만 자세히, 나머지는 분류별 개수만 넣는다.

데이터 파일은 읽기만 한다. 고치는 건 늘 scripts/todo.py (잠금을 잡고 씀). 설정·데이터 읽기도 todo.py 것을 같이 쓴다.
못 읽으면(드라이브 없음·형식 깨짐·파일이 지금 없음) 세션 시작에만 알리고(파일만 없으면 0개 글·규칙 줄 + 한 줄),
메시지 때는 아무것도 넣지 않는다(스냅숏도 그대로 — 돌아오면 바뀐 것만).
~/.claude/settings.json 의 hooks 에 등록해서 쓴다(claude_setup.py install) — README 「Claude 연결」 참고.
  claude_hook.py session|prompt [실행 이름]   실행 이름(python·py·python3)은 Claude 에게 알려 줄 todo.py 명령에 쓴다
"""
import datetime as dt
import json
import os
import re
import sys
import time
import unicodedata
from pathlib import Path

for _s in (sys.stdout, sys.stderr):   # 윈도우에서도 UTF-8로 내보낸다(못 쓰는 글자는 ?로 — 예외로 출력이 통째로 빠지지 않게)
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

# -I(격리) 실행·runpy 래퍼는 스크립트 폴더를 sys.path 에 넣지 않는다 → 같은 폴더의 todo.py 를 쓰려고 넣는다
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import todo as core   # 설정(config.json)·데이터 읽기를 위젯·명령과 똑같이(BOM·~·%변수%(윈도우)·잠깐 못 읽음 처리)
except Exception:         # todo.py 가 없으면(반쯤 지운 설치 등) 아무것도 안 넣고 끝낸다 — 대화는 막지 않는다
    sys.exit(0)

SUPPORT = Path(core.SUPPORT)
CONFIG = core.read_config()
STATE = SUPPORT / "claude"
# Claude 에게 알려 줄 실행 이름: 훅 명령이 넘겨 준 것(설치 때 확인한 python·py) → 없으면 기본
_arg = sys.argv[2] if len(sys.argv) > 2 else ""
_py = _arg if re.fullmatch(r"[\w./][\w.:/~-]*", _arg) else ("python" if os.name == "nt" else "python3")
# 링크·정션을 따라가지 않은 경로(위 import 와 같은 기준). 훅 명령에 적힌 경로 그대로라서, 같은 경로로 만든
# 허용 규칙(claude_setup allow)·스킬 명령과 글자가 같다 — AppData·홈을 정션·링크로 옮긴 PC 에서도
_here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "todo.py")
if os.name == "nt":
    _here = _here.replace("\\", "/")
elif "codex" not in sys.argv[3:]:   # Codex 허용 규칙은 글자 그대로 맞춰 봐서 $HOME 으로 줄이지 않는다
    _here = _here.replace(str(Path.home()), "$HOME", 1)
TODO_PY = f'{_py} "{_here}"'
# 여러 명령을 한 번에: 윈도우는 Claude 가 PowerShell 도구로도 돌린다(Windows PowerShell 5.1 은 && 가 문법 오류)
MANY = ("(여러 건은 한 줄로: Bash는 &&, PowerShell은 ; 로 잇기. JSON 직접 수정 금지)" if os.name == "nt"
        else "(여러 건은 && 로 한 번에, JSON 직접 수정 금지)")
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


def read_payload():
    """훅 입력 JSON. Claude Code 는 UTF-8 로 넘기므로 바이트로 읽어 UTF-8 로 푼다
    (윈도우 파이프 기본값 cp949 로 읽으면 한글 프롬프트·한글 경로가 깨진다)."""
    try:
        p = json.loads(sys.stdin.buffer.read().decode("utf-8-sig", "replace"))
    except Exception:
        return {}
    return p if isinstance(p, dict) else {}


def load():
    """할일 읽기(읽기만). (데이터, None) 또는 못 읽으면 (None, 오류).
    파일만 없어도 못 읽은 것으로 본다(missing): 처음이라 없는지, 동기화·이동 중이라 잠깐 없는지 훅은 모른다 —
    빈 목록으로 읽으면 Claude 에게 「전부 지움」, 돌아오면 「전부 추가」로 알리게 된다."""
    try:
        return core.load(missing_ok=False), None
    except (OSError, ValueError) as e:
        return None, e


def missing(e):
    """드라이브는 있는데 데이터 파일만 없음(core.load 가 offline=False 로 알려 줌)."""
    return isinstance(e, FileNotFoundError) and getattr(e, "offline", None) is False


def problem_text(e):
    """할일을 못 읽었을 때 세션 시작에 한 줄(「할일 0개」로 오해하지 않게)."""
    if isinstance(e, ValueError):
        return "[클투두] 할일 데이터 파일 형식이 깨져 못 읽었어요 — 고치지 말고 사용자에게 알린다."
    if core.is_offline(e):      # load 가 판단해 둔 것(네트워크 경로의 느린 확인을 되풀이하지 않게)
        return f"[클투두] 할일 데이터 위치({core.DATA})의 드라이브가 아직 없어 못 읽었어요 — 할일이 0개인 게 아니다."
    return f"[클투두] 할일 데이터를 지금 못 읽었어요({getattr(e, 'strerror', None) or e}) — 할일이 0개인 게 아니다."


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
    "consented": "[클투두 처음 설정] 설치 때 허락받음 → 첫 답에서 cltodo 스킬의 「처음 설정」을 진행한다.",
    # 아직 안 물어봄 → 한 번만 묻는다
    "pending": "[클투두 처음 설정] 아직 안 함 → 첫 답 끝에 한 번만 묻는다: 「클투두 처음 설정을 할까요? 이미 적어 둔 할일"
               "(TODO.md·메모 체크박스)을 찾아 목록으로 보여 드리고 고른 것만 가져오고, 프로젝트 이름을 붙여요.」 "
               "예 → cltodo 스킬 「처음 설정」, 아니오 → `setup declined`(다시 안 물음).",
}


MAX_URGENT, MAX_MINE, MAX_FULL = 15, 15, 60    # 이보다 많으면 줄여서 넣는다(토큰이 할일 수만큼 늘지 않게)


def short(it, today, cat=False):
    """한 항목을 가장 짧게: id 제목(마감,상태[,분류])"""
    bits = [x for x in (due_note(it, today), STATUS.get(it.get("status"), ""),
                        nfc(it.get("cat")) if cat else "") if x]
    return f"{it['id']} {nfc(it.get('title'))}" + (f"({','.join(bits)})" if bits else "")


def session_text(d, cwd=None):
    """세션 시작 때 넣는 글. 토큰을 아끼려고 한 줄에 여러 항목을 붙이고 메모는 뺀다(메모는 `list`로 본다)."""
    today = dt.date.today().isoformat()
    proj = project_of(cwd)
    items = [it for it in d.get("items", []) if not is_done(it)]
    urgent = sorted([it for it in items if it.get("due") and it["due"] <= today], key=lambda x: x["due"], reverse=True)
    out = [f"[클투두] {day(today)} 사용자 할일 {len(items)}개(오늘·밀림 {len(urgent)}). 형식: id 제목(마감,상태)"]
    if urgent:
        more = f" …외 {len(urgent) - MAX_URGENT}개" if len(urgent) > MAX_URGENT else ""
        out.append("오늘·밀림: " + " · ".join(short(it, today, cat=True) for it in urgent[:MAX_URGENT]) + more)
    uid = {it["id"] for it in urgent}
    rest_all = [it for it in items if it["id"] not in uid]
    key = lambda x: (x.get("due") or "9999", nfc(x.get("title")))   # noqa: E731
    mine = sorted([it for it in rest_all if proj and nfc(it.get("project")) == proj], key=key)
    if mine:
        more = f" …외 {len(mine) - MAX_MINE}개" if len(mine) > MAX_MINE else ""
        out.append(f"@{proj}: " + " · ".join(short(it, today) for it in mine[:MAX_MINE]) + more)
    mid = {it["id"] for it in mine}
    others = [it for it in rest_all if it["id"] not in mid]
    cats = [nfc(c) for c in (d.get("categories") or [])]
    cats += sorted({nfc(it.get("cat")) for it in others} - set(cats))
    if len(items) > MAX_FULL:    # 너무 많으면 나머지는 개수만(필요할 때 list 로 읽는다)
        counts = {}
        for it in others:
            counts[nfc(it.get("cat"))] = counts.get(nfc(it.get("cat")), 0) + 1
        out.append(f"그 밖 {len(others)}개: " + " · ".join(f"{k} {v}" for k, v in counts.items())
                   + " — 여기 없는 일은 `list --cat 분류`로 찾는다")
    else:
        for c in cats:
            rest = sorted([it for it in others if nfc(it.get("cat")) == c], key=key)
            if rest:
                out.append(f"{c}: " + " · ".join(short(it, today) for it in rest))
    out.append(
        f"규칙: 할일이 생김·끝남·바뀜 → 묻지 말고 바로 `{TODO_PY} …` {MANY}. "
        "`done ID` · `add 분류 \"제목\" [--due 12/7|내일] [--memo …] [--project P]` · "
        "`set ID status=하는중|기다림 due=… memo=… title=…` · `list` (메모까지). "
        "「했어」는 제목 글자가 아니라 맥락으로 찾고, 후보가 여럿이면 고치지 말고 묻는다. 일부만 끝났으면 끝내지 말고 memo에 남은 것. "
        "답을 기다리게 됐으면 status=기다림. 고친 뒤 한 줄로 알린다. 한꺼번에 정리·처음 설정은 cltodo 스킬."
    )
    if proj:
        out.append(f"지금 프로젝트 {proj}: 이 프로젝트 일은 --project \"{proj}\" (개인 일에는 안 붙임).")
    ob = CONFIG.get("onboard", "pending")
    if ob in ONBOARD:
        out.append(ONBOARD[ob])
    extra = (CONFIG.get("rules") or "").strip()   # 사람마다 다른 규칙(config.json 의 "rules")
    if extra:
        out.append("개인 규칙: " + extra)
    if core.CONFIG_PROBLEM:                       # config.json 이 깨졌으면 알려서 사용자에게 전하게
        out.append("[클투두] " + core.CONFIG_PROBLEM)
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
                added.append(short(byid[i], today))
        elif n["s"] == "done" and o["s"] != "done":
            done.append(n["t"])
        elif n != o:
            changed.append(short(byid[i], today))
    for i, o in old.items():
        if i not in new and o["s"] != "done":
            removed.append(o["t"])
    if not (added or done or changed or removed):
        return ""
    out = ["[클투두] 위젯·다른 대화에서 바뀜"]
    for name, xs in (("추가", added), ("끝냄", done), ("바뀜", changed), ("지움", removed)):
        if xs:      # 한꺼번에 많이 바뀌면(가져오기 등) 앞의 몇 개만
            out.append(f"{name}: " + " · ".join(xs[:8]) + (f" …외 {len(xs) - 8}개" if len(xs) > 8 else ""))
    return "\n".join(out)


def nudge(sid, prompt, d):
    """놓침 방지 한 줄(config.json 의 "nudge": false 로 끈다). 열린 일이 없으면 안 넣는다."""
    if CONFIG.get("nudge") is False or not any(not is_done(it) for it in d.get("items", [])):
        return
    cf = STATE / (state_file(sid).stem + ".n")
    try:
        n = int(cf.read_text(encoding="utf-8")) + 1
    except Exception:
        n = 1
    try:
        cf.write_text(str(n), encoding="utf-8")
    except OSError:
        pass
    low = nfc(prompt).lower()
    if any(w in low for w in DONE_WORDS):
        print("[클투두] 끝낸 일을 말한 듯 — 맞는 할일이 있으면 반영(없으면 넘어감).")
    elif n % 20 == 0:
        print("[클투두] 대화가 길어짐 — 끝났거나 새로 생긴 일 중 안 넣은 것이 있으면 지금 반영.")


def main():
    if os.environ.get("CLTODO_OFF"):       # 측정용: 훅을 잠깐 끈다(있을 때·없을 때 비교)
        return
    mode = sys.argv[1] if len(sys.argv) > 1 else "session"
    payload = read_payload()
    sid = str(payload.get("session_id") or "default")
    cwd = payload.get("cwd") if isinstance(payload.get("cwd"), str) else None
    d, err = load()
    if d is None:               # 못 읽음: 스냅숏·놓침 방지 세기는 그대로 둔다(옛 내용 유지 — 위젯과 같게)
        if mode != "session":   # 세션 시작 때만 알린다(메시지마다 넣지 않음)
            return
        if missing(err):        # 처음 쓰는 경우를 위해 0개 글·규칙 줄은 내되 「0개」로 단정하지 않게 한 줄
            print(session_text({"categories": list(core.DEFAULT_CATS), "items": []}, cwd))
            print(f"[클투두] 데이터 파일이 지금 없어요({core.DATA}) — 처음이 아니면 동기화·이동 중일 수 있어요")
        else:
            print(problem_text(err))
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
        prompt = payload.get("prompt")
        nudge(sid, prompt if isinstance(prompt, str) else "", d)


QUOTED = (("`done ID`", '`done "ID"`'), ("add 분류 ", 'add "분류" '), ("[--due 12/7|내일]", '[--due "12/7"|"내일"]'),
          ("`set ID status=하는중|기다림 due=…", '`set "ID" status=하는중|기다림 due=…'), ("`list --cat 분류`", '`list --cat "분류"`'))


def codex_main():
    """Codex: 같은 글을 JSON 으로 감싸 내보낸다. 「[클투두]…」처럼 [ 로 시작하는 글을 그냥 내보내면 깨진 JSON 으로 보고 버린다."""
    import contextlib
    import io
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            main()
    finally:
        text = buf.getvalue().strip()
        if text:
            if sys.argv[1:2] == ["session"]:   # 샌드박스는 할일 파일(작업 폴더 밖)을 못 쓰고, 윈도우에선 파이썬도 못 연다
                cats = (load()[0] or {}).get("categories") or core.DEFAULT_CATS
                text += ("\n분류는 이 중에서만: " + ", ".join(nfc(c) for c in cats) + " (프로젝트 이름은 분류가 아니라 --project). "
                         "마감이 요일이면 날짜로 계산하지 말고 --due \"금요일\" 처럼 그대로.")
                text += "\ntodo.py 는 샌드박스 밖에서 실행해야 한다: 처음부터 권한 상승(승인)을 요청해 실행하고, 샌드박스 안에서 되풀이하지 않는다."
                if os.name == "nt":    # Codex 는 따옴표 없이 숫자로 시작하는 낱말(1/1·396e33)이 있으면 PowerShell 명령을 못 풀어 허용 규칙이 안 맞는다
                    for a, b in QUOTED:            # 앞쪽 보기도 같은 모양으로(섞여 있으면 따옴표 없는 쪽을 따라 할 수 있다)
                        text = text.replace(a, b)
                    text += (f"\n명령 모양(그대로 지킨다): 값은 번호·분류·날짜까지 모두 큰따옴표, 여러 건은 ; 로, 변수·파이프·& 없이. "
                             f'예: {TODO_PY} done "1a2b3c"; {TODO_PY} add "일" "제목" --due "금요일"')
            ev = "UserPromptSubmit" if sys.argv[1:2] == ["prompt"] else "SessionStart"
            print(json.dumps({"hookSpecificOutput": {"hookEventName": ev, "additionalContext": text}}, ensure_ascii=False))


if __name__ == "__main__":
    try:
        codex_main() if "codex" in sys.argv[3:] else main()
    except Exception:
        pass  # 훅이 실패해도 대화는 막지 않는다
