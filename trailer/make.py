#!/usr/bin/env python3
"""클투두 트레일러 만들기 (맥에서만: 앱의 --snapshot 으로 진짜 화면을 뽑아 쓴다).

  python3 trailer/make.py [--out trailer/cltodo-trailer.mp4] [--work 작업폴더]

필요: 빌드된 앱(build/클투두.app), Pillow, ffmpeg. 화면에 나오는 할일은 전부 꾸민 예시다(진짜 데이터 안 씀).
장면: ① 제목 ② 늘 위에 떠 있음 ③ Claude에게 말하면 반영 ④ 접힘 → 바 → 캐릭터 ⑤ 누르면 펼쳐짐 ⑥ 끝 카드
"""
import argparse
import datetime as dt
import json
import math
import os
import subprocess
import sys
import tempfile

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(ROOT, "build", "클투두.app", "Contents", "MacOS", "ClTodo")
W, H, FPS = 1280, 720, 30
TTC = "/System/Library/Fonts/AppleSDGothicNeo.ttc"


def font(size, bold=False):
    return ImageFont.truetype(TTC, size, index=6 if bold else 2)


def ease(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def out_back(x):
    x = max(0.0, min(1.0, x))
    c = 1.70158
    return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2


# ---------- 예시 데이터 → 앱 스냅샷
def demo(done_mail):
    t = dt.date.today()
    d = lambda n: (t + dt.timedelta(days=n)).isoformat()   # noqa: E731
    now = dt.datetime.now().astimezone().replace(microsecond=0).isoformat()
    items = [
        ("a1", "회사", "주간 보고서 메일 보내기", d(0), "todo", "팀장님 참조, 지난주 수치 첨부"),
        ("a2", "회사", "디자인 시안 피드백 정리", d(0), "doing", "3번 화면 버튼 위치"),
        ("a3", "회사", "서버 점검 일정 공지", d(2), "waiting", "인프라팀 답 기다리는 중"),
        ("a4", "개인", "치과 예약", d(1), "todo", ""),
        ("a5", "개인", "여권 사진 찍기", None, "todo", ""),
        ("a6", "공부", "알고리즘 3문제", d(-1), "todo", "그래프 탐색"),
    ]
    out = []
    for i, c, title, due, st, memo in items:
        if done_mail and i == "a1":
            st = "done"
        out.append({"id": i, "cat": c, "title": title, "due": due, "status": st, "memo": memo,
                    "created": now, "done_at": now if st == "done" else None})
    return {"categories": ["회사", "개인", "공부", "기타"], "items": out}


def snap(work, name, data, *flags):
    path = os.path.join(work, name + ".png")
    dj = os.path.join(work, name + ".json")
    with open(dj, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    env = dict(os.environ, CLTODO_DATA=dj)
    r = subprocess.run([APP, "--snapshot", path, *flags], env=env, capture_output=True, text=True)
    if r.returncode != 0 or not os.path.exists(path):
        sys.exit(f"스냅샷 실패: {name} {r.stdout} {r.stderr}")
    return Image.open(path).convert("RGBA")


def rounded(im, radius):
    """모서리를 둥글게 + 그림자 깔린 카드로"""
    m = Image.new("L", im.size, 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, im.width - 1, im.height - 1), radius, fill=255)
    im = im.copy()
    im.putalpha(m)
    pad = 40
    card = Image.new("RGBA", (im.width + pad * 2, im.height + pad * 2), (0, 0, 0, 0))
    sh = Image.new("RGBA", card.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((pad, pad + 10, pad + im.width, pad + im.height + 10), radius, fill=(0, 0, 0, 110))
    card.alpha_composite(sh.filter(ImageFilter.GaussianBlur(16)))
    card.alpha_composite(im, (pad, pad))
    return card, pad


def fit(im, w=None, h=None):
    k = min((w or 1e9) / im.width, (h or 1e9) / im.height)
    return im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)


# ---------- 배경·소품
def background():
    bg = Image.new("RGB", (W, H))
    px = bg.load()
    for y in range(H):
        for x in range(0, W):
            k = (x / W * 0.45 + y / H * 0.55)
            px[x, y] = (round(22 + 20 * k), round(26 + 16 * k), round(40 + 34 * k))
    return bg.convert("RGBA")


def fake_window(w, h, title):
    """뒤에 깔리는 「다른 앱」 창(편집기처럼 보이는 회색 줄)"""
    im = Image.new("RGBA", (w, h), (246, 246, 248, 255))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, w, 38), fill=(228, 228, 232, 255))
    for i, c in enumerate(((255, 95, 86), (255, 189, 46), (39, 201, 63))):
        d.ellipse((16 + i * 22, 13, 28 + i * 22, 25), fill=c)
    d.text((w // 2, 19), title, font=font(15), fill=(90, 90, 96), anchor="mm")
    y = 70
    import random
    rnd = random.Random(7)
    while y < h - 30:
        indent = rnd.choice((0, 0, 28, 56))
        ln = rnd.randint(140, w - 150 - indent)
        d.rounded_rectangle((34 + indent, y, 34 + indent + ln, y + 10), 5,
                            fill=rnd.choice(((205, 208, 216), (190, 200, 226), (214, 206, 198))))
        y += rnd.choice((24, 24, 24, 42))
    return im


def chat_window(w, h, user_text, typed, reply, reply_k):
    """Claude와 대화하는 창(글자만). typed: 0~1 입력 진행, reply_k: 0~1 답 나타남"""
    im = Image.new("RGBA", (w, h), (28, 27, 31, 255))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, w, 38), fill=(42, 41, 46, 255))
    for i, c in enumerate(((255, 95, 86), (255, 189, 46), (39, 201, 63))):
        d.ellipse((16 + i * 22, 13, 28 + i * 22, 25), fill=c)
    d.text((w // 2, 19), "Claude Code", font=font(15), fill=(170, 168, 176), anchor="mm")
    # 입력 줄
    shown = user_text[: round(len(user_text) * typed)]
    d.text((34, 78), ">", font=font(22, True), fill=(217, 119, 87))
    d.text((62, 78), shown + ("▍" if typed < 1 else ""), font=font(22), fill=(240, 238, 244))
    if reply_k > 0:
        a = round(255 * ease(reply_k))
        lay = Image.new("RGBA", im.size, (0, 0, 0, 0))
        ld = ImageDraw.Draw(lay)
        y = 140
        ld.ellipse((34, y + 6, 46, y + 18), fill=(217, 119, 87, a))
        for i, line in enumerate(reply):
            if line.startswith("✔"):       # 체크는 글꼴에 없어 직접 그린다
                yy = y + i * 36
                ld.line([(64, yy + 13), (71, yy + 20), (84, yy + 5)], fill=(150, 220, 160, a), width=4, joint="curve")
                ld.text((94, yy), line[1:], font=font(21), fill=(150, 220, 160, a))
            else:
                ld.text((62, y + i * 36), line, font=font(21), fill=(226, 224, 232, a))
        im.alpha_composite(lay)
    return im


def caption(frame, text, k, sub=None):
    if k <= 0:
        return
    lay = Image.new("RGBA", frame.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    a = round(255 * ease(k))
    y = H - 92 + round((1 - ease(k)) * 14)
    d.text((70, y), text, font=font(40, True), fill=(255, 255, 255, a))
    if sub:
        d.text((72, y + 52), sub, font=font(21), fill=(200, 205, 220, a))
    frame.alpha_composite(lay)


def cursor(frame, x, y, press=0.0):
    d = ImageDraw.Draw(frame)
    if press > 0:
        r = 10 + 26 * press
        d.ellipse((x - r, y - r, x + r, y + r), outline=(255, 255, 255, round(200 * (1 - press))), width=3)
    pts = [(x, y), (x, y + 24), (x + 6, y + 18), (x + 11, y + 28), (x + 15, y + 26), (x + 10, y + 16), (x + 18, y + 16)]
    d.polygon(pts, fill=(255, 255, 255, 255), outline=(20, 20, 20, 255))


def paste_card(frame, im, x, y, radius=16, alpha=1.0):
    card, pad = rounded(im, radius)
    if alpha < 1:
        card.putalpha(card.getchannel("A").point(lambda v: round(v * alpha)))
    frame.alpha_composite(card, (round(x) - pad, round(y) - pad))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(ROOT, "trailer", "cltodo-trailer.mp4"))
    ap.add_argument("--work")
    ap.add_argument("--still", type=float, action="append", help="이 시각(초)의 그림만 PNG로(확인용)")
    a = ap.parse_args()
    if not os.path.exists(APP):
        sys.exit("먼저 scripts/build.sh 로 앱을 빌드해 주세요")
    work = a.work or tempfile.mkdtemp(prefix="cltodo-trailer-")
    os.makedirs(os.path.join(work, "f"), exist_ok=True)

    before, after = demo(False), demo(True)
    full_b = fit(snap(work, "full_b", before), h=600)
    full_a = fit(snap(work, "full_a", after), h=600)
    kx = full_a.width / snap(work, "full_a2", after).width           # 화면에 놓는 배율(스냅샷 → 영상)
    comp = snap(work, "comp", after, "--compact")
    comp = comp.resize((full_a.width, round(comp.height * kx)), Image.LANCZOS)
    mini = snap(work, "mini", after, "--mini")
    mini = mini.resize((full_a.width, round(mini.height * kx)), Image.LANCZOS)
    PET_N = 120                                                       # 4초치 캐릭터 그림(되풀이해서 씀)
    pets = [snap(work, f"pet{i:03d}", after, "--pet", "--phase", f"{i / FPS:.4f}", "--scale", "3") for i in range(PET_N)]
    pet_side = 150

    bg = background()
    editor = fake_window(820, 500, "기획서.md")
    WX, WY = W - full_a.width - 70, 50          # 위젯 자리(오른쪽 위)

    T = [0, 3.0, 7.5, 14.0, 19.0, 23.0, 27.0]   # 장면 경계(초)
    total = round(T[-1] * FPS)
    user_text = "주간 보고서 메일 보냈어"
    reply = ["✔「주간 보고서 메일 보내기」 끝냈어요.", "오늘 남은 일은 2개예요."]

    def pet_img(t, size=pet_side):
        return pets[round(t * FPS) % PET_N].resize((size, size), Image.LANCZOS)

    def draw(t):
        f = bg.copy()
        if t < T[1]:                                     # ① 제목
            k = ease(t / 0.8)
            f.alpha_composite(pet_img(t, 220), (W // 2 - 110, 150 + round((1 - k) * 30)))
            d = ImageDraw.Draw(f)
            a = round(255 * k)
            lay = Image.new("RGBA", f.size, (0, 0, 0, 0))
            ld = ImageDraw.Draw(lay)
            ld.text((W // 2, 430), "클투두", font=font(96, True), fill=(255, 255, 255, a), anchor="mm")
            ld.text((W // 2, 520), "늘 떠 있는 할일, Claude가 같이 챙긴다", font=font(30),
                    fill=(205, 210, 226, round(255 * ease((t - 0.6) / 0.8))), anchor="mm")
            f.alpha_composite(lay)
            del d
        elif t < T[2]:                                   # ② 늘 위에
            u = t - T[1]
            paste_card(f, editor, 60 - (1 - ease(u / 0.7)) * 40, 70, 12, ease(u / 0.7))
            k = out_back((u - 0.5) / 0.8) if u > 0.5 else 0
            if k > 0:
                paste_card(f, full_b, WX + (1 - k) * 420, WY)
            caption(f, "다른 앱을 써도 늘 위에", (u - 1.2) / 0.6, "창을 바꿔도 가려지지 않는 작은 할일 창")
        elif t < T[3]:                                   # ③ 말하면 반영
            u = t - T[2]
            typed = min(1, max(0, (u - 0.6) / 1.6))
            rk = (u - 2.7) / 0.5
            win = chat_window(820, 500, user_text, typed, reply, rk)
            paste_card(f, win, 60, 70, 12)
            sw = ease((u - 3.3) / 0.6)                   # 위젯이 바뀐다
            paste_card(f, full_b, WX, WY)
            if sw > 0:
                paste_card(f, full_a, WX, WY, alpha=sw)
            if 3.3 < u < 4.6:                            # 바뀐 걸 알리는 테두리 반짝
                p = (u - 3.3) / 1.3
                d = ImageDraw.Draw(f)
                d.rounded_rectangle((WX - 6, WY - 6, WX + full_a.width + 6, WY + full_a.height + 6), 20,
                                    outline=(120, 220, 150, round(255 * (1 - p))), width=4)
            caption(f, "말하면 알아서 반영", (u - 0.2) / 0.6, "제목이 아니라 맥락으로 찾아 끝내고, 새 일은 마감까지 넣는다")
        elif t < T[4]:                                   # ④ 작게
            u = t - T[3]
            paste_card(f, editor, 60, 70, 12)
            stages = [(full_a, 0.0), (comp, 1.1), (mini, 2.3)]
            cur = max(i for i, (_, s0) in enumerate(stages) if u >= s0)
            im, s0 = stages[cur]
            if u < 3.5:
                if cur > 0 and u - s0 < 0.35:            # 앞 모양에서 줄어드는 중
                    prev = stages[cur - 1][0]
                    k = ease((u - s0) / 0.35)
                    hh = round(prev.height + (im.height - prev.height) * k)
                    paste_card(f, prev.crop((0, 0, prev.width, max(hh, im.height))) if k < 0.5 else im, WX, WY)
                else:
                    paste_card(f, im, WX, WY)
            else:                                        # 바 → 캐릭터
                k = ease((u - 3.5) / 0.45)
                if k < 1:
                    wv = round(mini.width + (pet_side - mini.width) * k)
                    paste_card(f, mini.crop((mini.width - max(wv, 60), 0, mini.width, mini.height)),
                               WX + mini.width - max(wv, 60), WY, alpha=1 - k)
                if k > 0.3:
                    p = pet_img(t)
                    p.putalpha(p.getchannel("A").point(lambda v: round(v * min(1, (k - 0.3) / 0.5))))
                    f.alpha_composite(p, (WX + full_a.width - pet_side, WY - 20))
            names = ["전체", "접힘 — 오늘·밀린 것만", "바 — 한 줄", "캐릭터 — 가장 작게"]
            idx = 3 if u >= 3.5 else cur
            caption(f, "필요 없을 땐 작게", (u - 0.1) / 0.5, names[idx])
        elif t < T[5]:                                   # ⑤ 누르면 쫙
            u = t - T[4]
            paste_card(f, editor, 60, 70, 12)
            px0, py0 = WX + full_a.width - pet_side, WY - 20
            click = 1.6
            if u < click + 0.12:
                f.alpha_composite(pet_img(t), (px0, py0))
            else:
                k = out_back((u - click - 0.12) / 0.5)
                wv, hv = max(40, round(full_a.width * k)), max(40, round(full_a.height * k))
                im = full_a.resize((wv, hv), Image.LANCZOS)
                paste_card(f, im, WX + full_a.width - wv, WY, alpha=min(1, k * 1.6))
            ck = ease(u / 1.3)                           # 커서가 캐릭터로 간다
            cx = 620 + (px0 + pet_side * 0.55 - 620) * ck
            cy = 520 + (py0 + pet_side * 0.6 - 520) * ck
            if u < click + 1.2:
                cursor(f, round(cx), round(cy), press=min(1, max(0, (u - click) / 0.4)) if click <= u < click + 0.4 else 0)
            caption(f, "누르면 쫙 펼쳐진다", (u - 0.1) / 0.5, "급한 일이 있으면 캐릭터가 숫자를 달고 알려 준다")
        else:                                            # ⑥ 끝 카드
            u = t - T[5]
            k = ease(u / 0.7)
            a = round(255 * k)
            f.alpha_composite(pet_img(t, 170), (W // 2 - 85, 120))
            lay = Image.new("RGBA", f.size, (0, 0, 0, 0))
            ld = ImageDraw.Draw(lay)
            ld.text((W // 2, 360), "클투두", font=font(80, True), fill=(255, 255, 255, a), anchor="mm")
            ld.text((W // 2, 440), "macOS · Windows · Claude Code", font=font(28), fill=(205, 210, 226, a), anchor="mm")
            ld.rounded_rectangle((W // 2 - 250, 500, W // 2 + 250, 560), 30, fill=(217, 119, 87, a))
            ld.text((W // 2, 530), "github.com/lie-0022/cltodo", font=font(28, True), fill=(255, 255, 255, a), anchor="mm")
            f.alpha_composite(lay)
        # 처음·끝 페이드
        fade = min(1, t / 0.4, (T[-1] - t) / 0.5)
        if fade < 1:
            f = Image.blend(Image.new("RGBA", f.size, (0, 0, 0, 255)), f, max(0, fade))
        return f.convert("RGB")

    if a.still:
        for t in a.still:
            p = os.path.join(work, f"still_{t:05.2f}.png")
            draw(t).save(p)
            print(p)
        return
    for i in range(total):
        draw(i / FPS).save(os.path.join(work, "f", f"{i:05d}.jpg"), quality=93)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", os.path.join(work, "f", "%05d.jpg"),
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-movflags", "+faststart", a.out], check=True)
    print(f"만듦: {a.out}  ({T[-1]:.0f}초, {W}x{H})")


if __name__ == "__main__":
    main()
