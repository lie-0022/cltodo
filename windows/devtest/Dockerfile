# 클투두 윈도우 위젯(Tkinter)을 맥에서 화면 없이 시험하는 컨테이너: 가상 화면(Xvfb) + 한글 글꼴 + 녹화(ffmpeg).
# 맥에서 Tk 창을 띄우면 사용자 커서를 가져가서, 시험은 여기서 한다. 윈도우 전용(맑은 고딕·Segoe 아이콘·DPI·투명)은 윈도우 PC에서.
FROM ubuntu:24.04
ENV DEBIAN_FRONTEND=noninteractive LANG=C.UTF-8
RUN apt-get update && apt-get install -y --no-install-recommends \
      python3 python3-tk xvfb x11-utils xdotool imagemagick fonts-noto-cjk ffmpeg ca-certificates \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /w
