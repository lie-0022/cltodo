"""(컨테이너 안) 진짜 마우스·키보드(xdotool)로 위젯을 써 보고 debug.log·데이터 파일로 확인한다.
자체 시험(--selftest)은 함수를 직접 부르지만, 이건 클릭·끌기·글자 입력이 실제로 전달되는지 본다.
  python3 interact.py /src/windows/cltodo.pyw /w/demo.json"""
import json
import os
import shutil
import subprocess
import sys
import time

src, demo = sys.argv[1], sys.argv[2]
cfg = "/w/icfg"
shutil.rmtree(cfg, ignore_errors=True)
os.makedirs(cfg)
shutil.copy(demo, "/w/int.json")
env = dict(os.environ, DISPLAY=":99", CLTODO_DATA="/w/int.json", XDG_CONFIG_HOME=cfg)
LOG = os.path.join(cfg, "cltodo", "debug.log")
out, ok = [], True


def x(*a):
    return subprocess.run(["xdotool", *map(str, a)], env=env, capture_output=True, text=True).stdout.strip()


def log():
    try:
        return open(LOG, encoding="utf-8").read()
    except OSError:
        return ""


def data():
    return {i["id"]: i for i in json.load(open("/w/int.json", encoding="utf-8"))["items"]}


def check(name, cond):
    global ok
    ok = ok and bool(cond)
    out.append(f"  {'✓' if cond else '✗'} {name}")


def wait_log(text, t=3.0):
    end = time.time() + t
    while time.time() < end:
        if text in log():
            return True
        time.sleep(0.1)
    return False


p = subprocess.Popen(["python3", src], env=env)
wid = ""
for _ in range(50):      # 한글 이름 검색(--name)은 안 돼서 Tk 창 중 이름이 클투두인 것을 고른다
    for w in x("search", "--onlyvisible", "--class", "Tk").split():
        if x("getwindowname", w) == "클투두":
            wid = w
    if wid:
        break
    time.sleep(0.2)
time.sleep(1.0)
geo = dict(ln.split("=") for ln in x("getwindowgeometry", "--shell", wid).splitlines())
X, Y, W, H = (int(geo[k]) for k in ("X", "Y", "WIDTH", "HEIGHT"))
out.append(f"    창 {W}x{H}+{X}+{Y}")


def click(dx, dy, button=1, n=1):
    x("mousemove", X + dx, Y + dy)
    time.sleep(0.15)
    x("click", "--repeat", n, "--delay", 80, button)
    time.sleep(0.4)


# 1) 바로 줄이기(−: 맨 오른쪽 아이콘, 리눅스엔 ⋯ 없음) → 바
click(W - 14 - 10, 20)
check("머리줄 − 누르면 바로 줄어듦", wait_log("모드 바꿈 full → mini"))
# 2) 바 머리줄 두 번 누르기 → 펴짐
click(60, 15, n=2)
check("바 머리줄 두 번 누르면 펴짐", wait_log("모드 바꿈 mini → full"))
time.sleep(0.5)
# 3) 급한 띠 첫 항목 제목을 누르면 그 자리 편집 → 글자 치고 Enter
click(120, 41 + 9 + 6 + 21 + 7 + 8)
check("항목 누르면 편집 칸 열림", wait_log("편집 칸 열림 urgent|a6"))
time.sleep(0.4)
x("key", "End")
x("type", "--delay", 40, " ok")
x("key", "Return")
time.sleep(0.6)
check("글자 치고 Enter → 저장", wait_log("편집 저장 a6") and data()["a6"]["title"].endswith(" ok"))
check("저장해도 메모·마감 그대로", data()["a6"]["memo"] == "그래프 탐색" and data()["a6"]["due"])
# 4) 왼쪽 가장자리를 바깥으로 끌어 넓히기(창이 화면 오른쪽 끝에 있어 오른쪽으로는 마우스가 못 나감)
x("mousemove", X + 2, Y + 300)
time.sleep(0.2)
x("mousedown", 1)
for k in range(1, 9):
    x("mousemove", X + 2 - k * 5, Y + 300)
    time.sleep(0.03)
x("mouseup", 1)
time.sleep(0.5)
check("왼쪽 가장자리를 끌면 넓어지고 오른쪽 변은 그대로", wait_log(f"끌어서 크기 조절 끝 {W + 40}x"))
X -= 40
W += 40
# 5) 체크 동그라미 → 끝냄 (급한 띠 첫 항목: 동그라미 x = 9+6+6+8.5)
click(9 + 6 + 6 + 8, 41 + 9 + 6 + 21 + 7 + 9)
check("동그라미 누르면 끝냄", wait_log("체크 a6 → 끝냄") and data()["a6"]["status"] == "done")
# 6) 캐릭터: 바(−) → 더 줄이기(−) → 캐릭터 → 캐릭터 누르면 펴짐 (CLTODO_PETWIN=1 이면 윈도우처럼 따로 띄운 창)
time.sleep(0.4)
click(W - 14 - 10, 20)
check("바로 줄이기", wait_log("모드 바꿈 full → mini"))
time.sleep(0.3)
click(W - 14 - 10, 15)
check("바에서 − 한 번 더 → 캐릭터", wait_log("모드 바꿈 mini → pet"))
time.sleep(0.8)
if os.environ.get("CLTODO_PETWIN") == "1":
    check("캐릭터는 따로 띄운 창", wait_log("캐릭터 창 보임"))
side = 76
px0, py0 = X + W - side // 2, Y + side // 2     # 오른쪽 위를 붙잡고 줄어든다(창이 화면 오른쪽)
x("mousemove", px0, py0)
time.sleep(0.2)
x("mousedown", 1)
for k in range(1, 7):
    x("mousemove", px0 - k * 10, py0 + k * 5)
    time.sleep(0.03)
x("mouseup", 1)
time.sleep(0.4)
check("캐릭터를 끌어 옮김", wait_log(f"캐릭터 옮김 → {X + W - side - 60},{Y + 30}"))
x("mousemove", px0 - 60, py0 + 30)
time.sleep(0.15)
x("click", 1)
check("캐릭터 누르면 펴짐", wait_log("모드 바꿈 pet → full"))
time.sleep(0.8)
if os.environ.get("CLTODO_PETWIN") == "1":
    check("펴면 캐릭터 창 숨고 목록 창", wait_log("캐릭터 창 숨김 → 목록 창"))
time.sleep(0.4)
subprocess.run(["import", "-window", "root", "-crop", f"{W}x{H}+{X}+{Y}", "+repage", "/w/out/interact.png"], env=env)
p.terminate()
try:
    p.wait(3)
except subprocess.TimeoutExpired:
    p.kill()
print("interact:\n" + "\n".join(out))
if not ok:
    print("--- debug.log ---\n" + log()[-1500:])
sys.exit(0 if ok else 1)
