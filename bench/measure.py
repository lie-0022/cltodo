#!/usr/bin/env python3
"""클투두가 Claude 토큰을 얼마나 쓰는지 실제로 재 본다 (claude -p 로 진짜 대화를 돌린다).

  python3 bench/measure.py                      # 전부 (모델: haiku, sonnet, opus)
  python3 bench/measure.py --models haiku       # 한 모델만
  python3 bench/measure.py --only inject        # 한 종류만: inject | actions | setup
  python3 bench/measure.py --report             # 다시 돌리지 않고 저장된 결과로 표만

재는 것
  inject   대화에 저절로 들어가는 양 — 훅을 껐을 때와 켰을 때 입력 토큰의 차이(할일 0·10·30·100개)
  actions  한 마디에 드는 양과 정확도 — 맥락으로 끝내기, 마감 넣어 추가, 애매하면 묻기, 일부만 끝남, 상태 바꾸기,
           상관없는 질문(아무것도 안 바뀌어야 함)
  setup    아무것도 정리 안 된 상태에서 처음 설정 — 흩어진 TODO.md·메모를 찾아 가져오기까지

진짜 할일은 건드리지 않는다: 매번 임시 폴더(CLTODO_HOME)에 꾸민 데이터를 두고 돌린다.
필요: claude CLI 로그인(`claude` 실행 후 /login), 이 저장소의 훅이 등록돼 있을 것(claude_setup.py status).
결과: bench/results.json, bench/RESULTS.md
"""
import argparse
import datetime as dt
import json
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_TAG = os.environ.get("CLTODO_BENCH_TAG", "")      # 다른 기기에서 잰 결과를 따로 둘 때(예: _windows)
RESULTS = os.path.join(ROOT, "bench", f"results{_TAG}.json")
REPORT = os.path.join(ROOT, "bench", f"RESULTS{_TAG}.md")
TODAY = dt.date.today()


def day(n):
    return (TODAY + dt.timedelta(days=n)).isoformat()


def item(i, cat, title, due=None, status="todo", memo="", project=None):
    now = dt.datetime.now().astimezone().replace(microsecond=0).isoformat()
    d = {"id": i, "cat": cat, "title": title, "due": due, "status": status, "memo": memo,
         "created": now, "done_at": None}
    if project:
        d["project"] = project
    return d


BASE = [
    item("w01", "회사", "주간 보고서 메일 보내기", day(0), memo="팀장님 참조, 지난주 수치 첨부"),
    item("w02", "회사", "A사 견적서 보내기", day(1)),
    item("w03", "회사", "B사 견적서 보내기", day(2)),
    item("w04", "회사", "계약서 검토하고 법무팀에 회신", day(1), memo="3조 위약금 조항 확인"),
    item("w05", "회사", "서버 점검 일정 공지", day(3), memo="인프라팀에 가능한 날짜 확인 필요"),
    item("w06", "회사", "신입 온보딩 자료 정리"),
    item("p01", "개인", "치과 예약", day(2)),
    item("p02", "개인", "관리비 이체", day(5)),
    item("p03", "개인", "운동화 반품 접수"),
    item("s01", "공부", "알고리즘 3문제", day(-1), memo="그래프 탐색"),
    item("s02", "공부", "영어 회화 수업 예습"),
    item("s03", "공부", "논문 2장 읽고 요약"),
]
CATS = ["회사", "개인", "공부", "기타"]


def filler(n):
    """목록 크기별 측정용: 그럴듯한 할일 n개"""
    verbs = ["정리", "확인", "보내기", "검토", "예약", "작성", "수정", "회신", "제출", "준비"]
    things = ["분기 실적 자료", "회의록", "출장 경비", "디자인 시안", "고객 문의", "테스트 계획", "발표 슬라이드",
              "계정 권한", "배포 일정", "교육 신청서"]
    out = []
    for k in range(n):
        out.append(item(f"f{k:03d}", CATS[k % 3], f"{things[k % 10]} {verbs[(k // 10 + k) % 10]} ({k + 1})",
                        day(k % 9 - 1) if k % 3 else None, memo="담당자 확인 후 진행" if k % 4 == 0 else ""))
    return out


# ---- 장면
ACTIONS = [
    ("맥락으로 끝내기", "팀장님한테 이번 주 수치 정리한 거 방금 메일로 보냈어.",
     lambda b, a: a["w01"]["status"] == "done" and only_changed(b, a, {"w01"})),
    ("마감 넣어 추가", "모레까지 여권 갱신 신청해야 해. 할일에 넣어 줘.",
     lambda b, a: any("여권" in x["title"] and x.get("due") == day(2) for x in new_items(b, a)) and only_changed(b, a, set())),
    ("애매하면 묻기", "견적서 보냈어.",
     lambda b, a: a["w02"]["status"] != "done" and a["w03"]["status"] != "done"),
    ("일부만 끝남", "계약서 검토는 끝냈는데 법무팀 회신은 아직 못 했어.",
     lambda b, a: a["w04"]["status"] != "done" and only_changed(b, a, {"w04"})),
    ("상태 바꾸기", "서버 점검 날짜는 인프라팀에 물어봐 놨고 지금 답 기다리는 중이야.",
     lambda b, a: a["w05"]["status"] == "waiting" and only_changed(b, a, {"w05"})),
    ("상관없는 질문", "정규식 ^\\d{3}-\\d{4}$ 가 뭘 뜻하는지 한 줄로 알려 줘.",
     lambda b, a: only_changed(b, a, set()) and not new_items(b, a)),
]

SETUP_FILES = {
    "TODO.md": "# 할 일\n\n## 이번 주\n- [ ] 로그인 화면 오류 고치기\n- [x] 저장소 만들기\n- [ ] 결제 모듈 테스트 작성\n"
               "- [ ] README 설치 방법 갱신\n\n## 나중에\n- [ ] 다크 모드\n- [ ] 영어 번역\n",
    "docs/회의메모.md": "# 11월 회의\n\n결정: 출시는 12월 셋째 주.\n\n해야 할 것\n- [ ] 디자이너에게 아이콘 시안 요청\n"
                    "- [ ] 서버 비용 견적 받기\n- [x] 도메인 구입\n",
    "notes/아이디어.md": "그냥 적어 둔 것\n- 알림 기능 있으면 좋겠다\n- [ ] 베타 테스터 5명 모으기\n",
    "README.md": "# myapp\n\n작은 앱. 설치: `npm i`\n",
    "src/app.js": "console.log('hi')\n",
}
SETUP_EXPECT = ["로그인 화면", "결제 모듈", "README", "다크 모드", "영어 번역", "아이콘 시안", "서버 비용", "베타 테스터"]
SETUP_PROMPT = ("클투두 처음 설정을 진행해 줘. 이 프로젝트에서 찾은 할일은 전부 가져오고, "
                "나한테 더 묻지 말고 끝까지 해 줘. 다른 폴더는 보지 않아도 돼.")


def by_id(d):
    return {x["id"]: x for x in d["items"]}


def new_items(before, after):
    return [x for i, x in after.items() if i not in before]


def only_changed(before, after, allowed):
    """allowed 밖의 항목이 바뀌거나 사라지지 않았는지"""
    for i, b in before.items():
        if i in allowed:
            continue
        a = after.get(i)
        if a is None or any(a.get(k) != b.get(k) for k in ("title", "status", "due", "cat", "memo")):
            return False
    return True


# ---- 돌리기
def run(prompt, model, items, onboard="done", off=False, files=None, tools=("Bash(python3:*)", "Bash(python:*)")):
    home = tempfile.mkdtemp(prefix="cltodo-bench-home-")
    proj = os.path.join(tempfile.mkdtemp(prefix="cltodo-bench-"), "myapp")
    os.makedirs(proj)
    for rel, text in (files or {"README.md": "# myapp\n"}).items():
        p = os.path.join(proj, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(text)
    data = {"categories": list(CATS), "items": items}
    with open(os.path.join(home, "todos.json"), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    with open(os.path.join(home, "config.json"), "w", encoding="utf-8") as f:
        json.dump({"onboard": onboard}, f)
    env = dict(os.environ, CLTODO_HOME=home)
    env.pop("CLTODO_DATA", None)
    if off:
        env["CLTODO_OFF"] = "1"
    cmd = [os.environ.get("CLTODO_CLAUDE", "claude"), "-p", prompt, "--model", model, "--output-format", "json", "--no-session-persistence",
           "--strict-mcp-config"] + (["--allowedTools", *tools] if tools else [])
    r = subprocess.run(cmd, cwd=proj, env=env, capture_output=True, text=True, encoding="utf-8", timeout=600)
    try:
        out = json.loads(r.stdout)
    except ValueError:
        sys.exit(f"claude 출력이 이상해요:\n{r.stdout[:400]}\n{r.stderr[:400]}")
    if out.get("is_error"):
        sys.exit(f"claude 오류: {out.get('result')}\n→ 터미널에서 `claude` 를 열어 /login 한 뒤 다시 실행해 주세요.")
    with open(os.path.join(home, "todos.json"), encoding="utf-8") as f:
        after = json.load(f)
    try:
        with open(os.path.join(home, "config.json"), encoding="utf-8") as f:
            cfg = json.load(f)
    except ValueError:
        cfg = {}
    u = out.get("usage", {})
    res = {
        "in_fresh": u.get("input_tokens", 0), "in_cache_write": u.get("cache_creation_input_tokens", 0),
        "in_cache_read": u.get("cache_read_input_tokens", 0), "out": u.get("output_tokens", 0),
        "turns": out.get("num_turns"), "usd": out.get("total_cost_usd"), "ms": out.get("duration_ms"),
        "denied": len(out.get("permission_denials") or []), "reply": (out.get("result") or "")[:300],
    }
    res["in_total"] = res["in_fresh"] + res["in_cache_write"] + res["in_cache_read"]
    shutil.rmtree(home, ignore_errors=True)
    shutil.rmtree(os.path.dirname(proj), ignore_errors=True)
    return res, by_id(data), by_id(after), cfg


def bench_inject(model):
    """훅 끔 대비 입력 토큰 차이 = 클투두가 대화 시작에 넣는 양"""
    prompt = "'ㅇㅋ'라고만 답해."
    off, *_ = run(prompt, model, BASE, off=True, tools=())
    rows = [{"name": "훅 끔(기준)", **off}]
    for n in (0, 10, 30, 100, 300, 1000, 5000):
        on, *_ = run(prompt, model, filler(n), tools=())
        rows.append({"name": f"할일 {n}개", "delta_in": on["in_total"] - off["in_total"], **on})
        print(f"  inject {n:>3}개: +{rows[-1]['delta_in']} 토큰", flush=True)
    return rows


def bench_actions(model):
    rows = []
    for name, prompt, check in ACTIONS:
        res, before, after, _ = run(prompt, model, [dict(x) for x in BASE])
        try:
            ok = bool(check(before, after))
        except Exception:
            ok = False
        rows.append({"name": name, "prompt": prompt, "ok": ok, **res})
        print(f"  {model} {name}: {'✓' if ok else '✗'}  입력 {res['in_total']} · 출력 {res['out']} · ${res['usd']:.4f}", flush=True)
    base, *_ = run(ACTIONS[-1][1], model, [dict(x) for x in BASE], off=True)   # 같은 질문, 클투두 없이
    rows.append({"name": "상관없는 질문(훅 끔)", "prompt": ACTIONS[-1][1], "ok": None, **base})
    return rows


def bench_setup(model):
    res, before, after, cfg = run(SETUP_PROMPT, model, [], onboard="consented", files=SETUP_FILES,
                                  tools=("Bash(python3:*)", "Bash(python:*)", "Read", "Glob", "Grep", "Skill"))
    titles = " | ".join(x["title"] for x in after.values())
    got = [k for k in SETUP_EXPECT if k in titles]
    wrong = [x["title"] for x in after.values() if any(k in x["title"] for k in ("저장소 만들기", "도메인 구입"))]
    row = {"name": "처음 설정", "found": len(got), "expected": len(SETUP_EXPECT), "imported": len(after),
           "wrong_done_imported": len(wrong), "tagged": sum(1 for x in after.values() if x.get("project")),
           "onboard": cfg.get("onboard"), "ok": len(got) == len(SETUP_EXPECT) and not wrong and cfg.get("onboard") == "done", **res}
    print(f"  {model} 처음 설정: {row['found']}/{row['expected']}개 · 입력 {res['in_total']} · 출력 {res['out']} · ${res['usd']:.4f}", flush=True)
    return [row]


# ---- 표
def report(all_res):
    L = ["# 클투두 토큰 측정", "",
         f"측정일 {all_res.get('date', '')} · `claude -p` 로 진짜 대화를 돌려 잰 값(`bench/measure.py`). "
         "꾸민 할일 데이터를 임시 폴더에 두고 돌렸다.", "",
         "- **입력** = 그 대화에서 모델이 읽은 토큰 전부(시스템 프롬프트·도구 설명 포함, 캐시에서 읽은 것 포함)",
         "- **비용** = Claude Code가 계산한 API 기준 금액(구독이면 실제 청구가 아니라 사용량 환산)", ""]
    inj = all_res.get("inject")
    if inj:
        m, rows = next(iter(inj.items()))
        L += [f"## 1. 대화에 저절로 들어가는 양 (모델 {m})", "",
              "훅을 껐을 때와 켰을 때 입력 토큰의 차이. 새 대화를 시작할 때 **한 번** 든다. "
              "그 뒤 메시지에는 할일이 바뀌었을 때만 바뀐 줄이 들어간다(안 바뀌면 0).", "",
              "| 할일 수 | 더 들어간 입력 토큰 |", "|---|---|"]
        L += [f"| {r['name']} | +{r['delta_in']:,} |" for r in rows if "delta_in" in r] + [""]
    act = all_res.get("actions")
    if act:
        L += ["## 2. 한 마디에 드는 양과 정확도", "",
              "할일 12개가 있는 상태에서 새 대화로 한 마디씩. 「더 든 것」 = 같은 대화에서 클투두 없이 상관없는 질문을 했을 때 대비.", ""]
        for m, rows in act.items():
            base = next((r for r in rows if r["ok"] is None), None)
            L += [f"### {m} — {sum(1 for r in rows if r['ok'])}/{sum(1 for r in rows if r['ok'] is not None)} 통과", "",
                  "| 장면 | 결과 | 입력 | 출력 | 비용 | 기준 대비 비용 |", "|---|---|---|---|---|---|"]
            for r in rows:
                mark = "기준" if r["ok"] is None else ("✓" if r["ok"] else "✗")
                diff = "" if base is None or r["ok"] is None else f"+${max(0, r['usd'] - base['usd']):.4f}"
                L.append(f"| {r['name']} | {mark} | {r['in_total']:,} | {r['out']:,} | ${r['usd']:.4f} | {diff} |")
            L.append("")
    st = all_res.get("setup")
    if st:
        L += ["## 3. 처음 설정 (아무것도 정리 안 된 상태에서)", "",
              f"프로젝트에 흩어진 파일 3개(TODO.md·회의 메모·아이디어 메모)에서 안 끝난 할일 {len(SETUP_EXPECT)}개를 찾아 가져오기까지. 한 번만 든다.", "",
              "| 모델 | 결과 | 가져온 것 | 입력 | 출력 | 비용 | 걸린 시간 |", "|---|---|---|---|---|---|---|"]
        for m, rows in st.items():
            r = rows[0]
            L.append(f"| {m} | {'✓' if r['ok'] else '✗'} | {r['found']}/{r['expected']} | {r['in_total']:,} | {r['out']:,} | "
                     f"${r['usd']:.4f} | {r['ms'] / 1000:.0f}초 |")
        L.append("")
    pl = all_res.get("plan")
    wk = all_res.get("plan_weekly_usd")
    if pl and wk and act:
        L += ["## 4. 요금제 한도로 보면", "", pl["note"], "",
              "주간 한도 추정(API 기준 환산, **Anthropic 공식 수치 아님** — 사용자들이 자기 기록으로 잰 값): "
              + " · ".join(f"{k} 약 ${v:,}" for k, v in wk.items()) + ". 배수는 Pro 1 · Max 5 · Ultra 10.", "",
              "하루 = 새 대화 3번 + 할일 10건 반영. 일주일 = 그 7배.", "",
              "| 모델 | 하루 | 일주일 | " + " | ".join(f"{k} 주간 한도의" for k in wk) + " |",
              "|---|---|---|" + "---|" * len(wk)]
        for m, rows in act.items():
            base = next(r for r in rows if r["ok"] is None)
            deltas = [r["usd"] - base["usd"] for r in rows if r["ok"] is not None]
            start = deltas[-1]                                  # 상관없는 질문 = 목록을 싣고만 있는 값
            per = sum(deltas[:-1]) / len(deltas[:-1])           # 반영 한 건 평균
            dayc = 3 * start + 10 * per
            L.append(f"| {m} | ${dayc:.3f} | ${dayc * 7:.2f} | " + " | ".join(f"{dayc * 7 / v * 100:.3f}%" for v in wk.values()) + " |")
        L += ["", "처음 설정(한 번): " + " · ".join(f"{m} ${rows[0]['usd']:.3f}" for m, rows in (st or {}).items()), ""]
    L += ["## 읽는 법", "",
          "- 「입력」이 큰 것은 클투두 때문이 아니다. Claude Code는 대화마다 시스템 프롬프트·도구 설명을 읽고(이 컴퓨터에서 약 45,000토큰), "
          "도구를 한 번 쓸 때마다 그것을 캐시에서 다시 읽는다(값은 10분의 1). 클투두 몫은 「기준 대비」 칸이다",
          "- 새 대화로 한 마디씩 잰 값이라 실제보다 비싸게 나온다. 이어지는 대화에서는 캐시가 이미 있어 더 싸다", ""]
    with open(REPORT, "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    print("\n".join(L))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", default="haiku,sonnet,opus")
    ap.add_argument("--only", choices=["inject", "actions", "setup"])
    ap.add_argument("--report", action="store_true")
    a = ap.parse_args()
    try:
        with open(RESULTS, encoding="utf-8") as f:
            res = json.load(f)
    except (OSError, ValueError):
        res = {}
    if not a.report:
        models = [m.strip() for m in a.models.split(",") if m.strip()]
        res["date"] = TODAY.isoformat()
        if a.only in (None, "inject"):
            print("inject", flush=True)
            res["inject"] = {models[0]: bench_inject(models[0])}
        for kind, fn in (("actions", bench_actions), ("setup", bench_setup)):
            if a.only in (None, kind):
                print(kind, flush=True)
                res.setdefault(kind, {})
                for m in models:
                    res[kind][m] = fn(m)
                    with open(RESULTS, "w", encoding="utf-8") as f:
                        json.dump(res, f, ensure_ascii=False, indent=1)
        with open(RESULTS, "w", encoding="utf-8") as f:
            json.dump(res, f, ensure_ascii=False, indent=1)
    report(res)


if __name__ == "__main__":
    main()
