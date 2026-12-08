#!/usr/bin/env python3
"""화면 비교용 예시 할일(개인 정보 없음). 맥 실측(docs/measure_mac.py)과 윈도우 시험(windows/devtest)이 같은 데이터를 쓴다.

  python3 docs/demo_data.py 저장할.json      (날짜는 오늘 기준: 오늘·내일·밀림·모레)
표준 라이브러리만 쓴다(컨테이너에서도 돈다).
"""
import datetime as dt
import json
import sys


def demo():
    t = dt.date.today()
    d = lambda n: (t + dt.timedelta(days=n)).isoformat()   # noqa: E731
    now = dt.datetime.now().astimezone().replace(microsecond=0).isoformat()
    rows = [("a1", "회사", "주간 보고서 메일 보내기", d(0), "todo", "팀장님 참조, 지난주 수치 첨부", None),
            ("a2", "회사", "디자인 시안 피드백 정리", d(0), "doing", "3번 화면 버튼 위치", "myapp"),
            ("a3", "회사", "서버 점검 일정 공지", d(2), "waiting", "인프라팀 답 기다리는 중", None),
            ("a4", "개인", "치과 예약", d(1), "todo", "", None),
            ("a5", "개인", "여권 사진 찍기", None, "todo", "", None),
            ("a6", "공부", "알고리즘 3문제", d(-1), "todo", "그래프 탐색", None),
            ("a7", "공부", "끝낸 일 예시", d(-2), "done", "", None)]
    items = []
    for i, c, ti, du, st, me, pr in rows:
        x = {"id": i, "cat": c, "title": ti, "due": du, "status": st, "memo": me, "created": now,
             "done_at": now if st == "done" else None}
        if pr:
            x["project"] = pr
        items.append(x)
    return {"categories": ["회사", "개인", "공부", "기타"], "items": items}


if __name__ == "__main__":
    with open(sys.argv[1], "w", encoding="utf-8") as f:
        json.dump(demo(), f, ensure_ascii=False)
