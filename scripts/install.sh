#!/bin/zsh
# 클투두 설치 (처음 까는 사람용). 받은 폴더에서 한 번 실행하면 된다.
#   scripts/install.sh               앱 설치 + 로그인 자동 실행 + Claude 연결 + 켜기
#   scripts/install.sh --no-claude   Claude 연결은 빼고
#   scripts/install.sh --no-launch   파일만 놓고 켜지는 않음(시험용)
#   scripts/install.sh --yes         처음 설정 물음에 「예」(묻지 않음) / --no 는 「아니오」
#
# 설치 끝에 한 번 묻는다(터미널일 때만): 처음 설정을 할지.
#   예 → ① todo.py 실행 허용 규칙 추가 ② 다음 Claude 대화에서 이미 적어 둔 할일을 찾아 목록으로 보여 주고
#        고른 것만 가져오기 ③ 할일에 프로젝트 이름 붙이기
#   아니오 → 아무것도 안 함(나중에 Claude에게 「클투두 설정」이라고 하면 됨)
#
# 놓는 곳
#   앱         ~/Applications/클투두.app
#   명령·훅    ~/Library/Application Support/ClTodo/bin/{todo.py,claude_hook.py,claude_setup.py}
#   데이터     ~/Library/Application Support/ClTodo/todos.json   (없을 때만 새로 만듦)
#   자동 실행  ~/Library/LaunchAgents/io.github.lie-0022.cltodo.plist
#   Claude     ~/.claude/settings.json 의 hooks (백업 남김)
# 이미 깔려 있으면 앱·명령만 새것으로 바꾼다. 데이터와 설정(config.json)은 건드리지 않는다.
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$PWD"
CLAUDE=1; LAUNCH=1; ANSWER=""
for a in "$@"; do
  case "$a" in
    --no-claude) CLAUDE=0 ;;
    --no-launch) LAUNCH=0 ;;
    --yes) ANSWER=y ;;
    --no) ANSWER=n ;;
    *) echo "모르는 옵션: $a"; exit 2 ;;
  esac
done

LABEL="io.github.lie-0022.cltodo"
SUPPORT="$HOME/Library/Application Support/ClTodo"
APPDIR="$HOME/Applications"
APP="$APPDIR/클투두.app"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"

# 1) 앱: 받은 묶음에 빌드된 앱이 있으면 그걸 쓰고, 없으면 여기서 빌드(Xcode 명령줄 도구 필요)
SRC=""
for c in "$ROOT/클투두.app" "$ROOT/build/클투두.app"; do
  [[ -x "$c/Contents/MacOS/ClTodo" ]] && { SRC="$c"; break; }
done
if [[ -z "$SRC" ]]; then
  if ! command -v swiftc >/dev/null; then
    echo "빌드된 앱이 없고 swiftc도 없어요. 터미널에서 'xcode-select --install' 후 다시 실행해 주세요."; exit 1
  fi
  echo "앱 빌드 중…"; "$ROOT/scripts/build.sh"; SRC="$ROOT/build/클투두.app"
fi

# 2) 떠 있는 것 끄기(자동 실행 포함) → 앱 바꿔 놓기
if [[ $LAUNCH -eq 1 ]]; then
  launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
  pkill -x ClTodo 2>/dev/null || true
  sleep 0.5
fi
mkdir -p "$APPDIR" "$SUPPORT/bin"
rm -rf "$APP.new"; cp -R "$SRC" "$APP.new"
rm -rf "$APP"; mv "$APP.new" "$APP"
xattr -dr com.apple.quarantine "$APP" 2>/dev/null || true   # 내려받은 앱의 「확인되지 않은 개발자」 막힘 풀기
codesign -s - --force "$APP" >/dev/null 2>&1 || true

# 3) 명령·훅
for f in todo.py claude_hook.py claude_setup.py; do cp "$ROOT/scripts/$f" "$SUPPORT/bin/$f"; done
mkdir -p "$SUPPORT/bin/skill"; cp "$ROOT/skill/SKILL.md" "$SUPPORT/bin/skill/SKILL.md"
chmod +x "$SUPPORT/bin/"*.py

# 4) 데이터: 없을 때만 빈 파일(분류 3개). 있는 데이터·config.json은 그대로
DATA="$(python3 "$SUPPORT/bin/todo.py" path)"
if [[ ! -e "$DATA" ]]; then
  mkdir -p "$(dirname "$DATA")"
  print -r -- '{"categories": ["일", "개인", "기타"], "items": []}' > "$DATA"
  NEWDATA=1
else
  NEWDATA=0
fi

# 5) 로그인 자동 실행
mkdir -p "$HOME/Library/LaunchAgents"
cat > "$PLIST" <<PL
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key><array><string>$APP/Contents/MacOS/ClTodo</string></array>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><dict><key>SuccessfulExit</key><false/></dict>
  <key>ProcessType</key><string>Interactive</string>
  <key>LimitLoadToSessionType</key><string>Aqua</string>
</dict></plist>
PL

# 6) Claude 연결
if [[ $CLAUDE -eq 1 ]]; then
  # 실패해도(settings.json 이 깨짐 등 — 이유는 위에 나옴) 멈추지 않고 7) 켜기까지 간다(set -e). 실행 이름은 python3 로 정해 둔다
  python3 "$SUPPORT/bin/claude_setup.py" install --hook "$SUPPORT/bin/claude_hook.py" --python python3 \
    || echo "  Claude 연결을 켜지 못했어요 — 위 안내대로 고친 뒤 설치를 다시 해 주세요(위젯은 그대로 켜요)"
  python3 "$SUPPORT/bin/claude_setup.py" skill install --skill "$SUPPORT/bin/skill" --python python3 \
    || echo "  cltodo 스킬을 놓지 못했어요 — 위 안내를 확인해 주세요"
  # 처음 설정: 한 번만 묻는다(이미 답했으면 안 묻는다)
  STATE="$(python3 "$SUPPORT/bin/todo.py" setup status)" || STATE=""
  if [[ "$STATE" == "pending" ]]; then
    if [[ -z "$ANSWER" && -t 0 ]]; then
      echo
      echo "처음 설정을 할까요?"
      echo "  ① Claude가 todo.py 를 실행할 때 매번 허락을 묻지 않게 허용 규칙 추가"
      echo "  ② 다음 Claude 대화에서, 이미 적어 둔 할일(TODO.md·메모의 체크박스)을 찾아 목록으로 보여 주고 고른 것만 가져오기"
      echo "  ③ 할일에 프로젝트 이름 붙이기"
      read "ANSWER?한 번에 진행할까요? [Y/n] "
      ANSWER="${ANSWER:-y}"
    fi
    case "$ANSWER" in
      y|Y|yes|예|ㅇ)
        python3 "$SUPPORT/bin/claude_setup.py" allow --todo "$SUPPORT/bin/todo.py" --python python3 \
          || echo "  허용 규칙을 넣지 못했어요 — Claude가 todo.py 를 쓸 때 한 번씩 물을 수 있어요"
        python3 "$SUPPORT/bin/todo.py" setup consented \
          || echo "  처음 설정 답을 적지 못했어요 — 위 안내대로 config.json 을 고친 뒤 다시 설치하거나, 다음 Claude 대화에서 답하면 돼요" ;;
      n|N|no|아니오|ㄴ)
        python3 "$SUPPORT/bin/todo.py" setup declined \
          || echo "  처음 설정 답을 적지 못했어요 — 위 안내대로 config.json 을 고친 뒤 다시 설치하거나, 다음 Claude 대화에서 답하면 돼요" ;;
      *) : ;;   # 터미널이 아니면 그대로 둔다 → Claude가 대화에서 한 번 묻는다
    esac
  fi
fi

# 7) 켜기
if [[ $LAUNCH -eq 1 ]]; then
  launchctl bootstrap "gui/$(id -u)" "$PLIST" 2>/dev/null || open "$APP"
fi

echo
echo "설치 끝"
echo "  앱      $APP"
echo "  데이터  $DATA $([[ $NEWDATA -eq 1 ]] && echo '(새로 만듦)' || echo '(있던 것 그대로)')"
echo "  명령    python3 \"$SUPPORT/bin/todo.py\" list"
echo
echo "처음이면:"
echo "  1) 분류 만들기   python3 \"$SUPPORT/bin/todo.py\" cats add 회사"
echo "  2) Claude에게 「클투두에 이거 넣어 줘」「그거 끝냈어」라고 말하면 알아서 반영해요(새 대화부터)"
echo "  3) 데이터를 다른 곳(예: iCloud)에 두려면  $SUPPORT/config.json 에 {\"data\": \"경로\"}"
