#!/bin/zsh
# 클투두 설치 (처음 까는 사람용). 받은 폴더에서 한 번 실행하면 된다.
#   scripts/install.sh               앱 설치 + 로그인 자동 실행 + Claude 연결 + 켜기
#   scripts/install.sh --no-claude   Claude 연결은 빼고
#   scripts/install.sh --no-codex    Codex(GPT) 연결은 빼고 (Claude·Codex 는 이 컴퓨터에 있는 것만 연결한다)
#   scripts/install.sh --no-launch   파일만 놓고 켜지는 않음(시험용)
#   scripts/install.sh --yes         물음(처음 설정·꺼 둔 Claude 연결 켜기)에 「예」(묻지 않음) / --no 는 「아니오」
#
# 설치 끝에 한 번 묻는다(터미널일 때만): 처음 설정을 할지.
#   예 → ① todo.py 실행 허용 규칙 추가 ② 다음 Claude 대화에서 이미 적어 둔 할일을 찾아 목록으로 보여 주고
#        고른 것만 가져오기 ③ 할일에 프로젝트 이름 붙이기
#        (허용 규칙을 못 넣으면 답을 적지 않는다 — 고친 뒤 다시 설치하면 다시 묻는다)
#   아니오 → 아무것도 안 함(나중에 Claude에게 「클투두 설정」이라고 하면 됨)
# 다시 설치할 때 Claude 연결(훅·스킬)을 꺼 두었으면(클투두 훅이 하나도 없고 스킬 폴더도 없음) 켤지 먼저 묻는다
# (터미널일 때만, 기본은 아니오 · 터미널이 아니면 꺼 둔 그대로). 처음 설치이거나 켜져 있으면 묻지 않고 새것으로 맞춘다.
# 스킬 폴더가 없는데 settings.json 을 못 읽어 꺼 두었는지 모르면 켜 보되, 훅을 못 켰으면 스킬도 놓지 않는다
# (스킬만 놓이면 고친 뒤 다시 설치할 때 「켜져 있음」으로 보여 묻지 않고 켜 버린다).
#
# 놓는 곳
#   앱         ~/Applications/클투두.app
#   명령·훅    ~/Library/Application Support/ClTodo/bin/{todo.py,claude_hook.py,claude_setup.py,codex_setup.py}
#   데이터     ~/Library/Application Support/ClTodo/todos.json   (없을 때만 새로 만듦)
#   자동 실행  ~/Library/LaunchAgents/io.github.lie-0022.cltodo.plist
#   Claude     ~/.claude/settings.json 의 hooks (백업 남김)
#   Codex      ~/.codex/hooks.json · ~/.agents/skills/cltodo · (동의하면) ~/.codex/rules/cltodo.rules
# 이미 깔려 있으면 앱·명령만 새것으로 바꾼다. 데이터와 설정(config.json)은 건드리지 않는다.
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$PWD"
CLAUDE=1; CODEX=1; LAUNCH=1; ANSWER=""
for a in "$@"; do
  case "$a" in
    --no-claude) CLAUDE=0 ;;
    --no-codex) CODEX=0 ;;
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

# 1-0) 이 컴퓨터에 있는 것만 연결한다
if [[ $CLAUDE -eq 1 && ! -d "$HOME/.claude" ]] && ! command -v claude >/dev/null; then
  CLAUDE=0; echo "Claude Code가 없어서 Claude 연결은 건너뛰어요"
fi
if [[ $CODEX -eq 1 && ! -d "${CODEX_HOME:-$HOME/.codex}" ]] && ! command -v codex >/dev/null; then
  CODEX=0
fi
# 전에 Codex 연결을 할 수 있는 판을 깔았는데 지금 꺼져 있으면 사용자가 끈 것 → 그대로 둔다
if [[ $CODEX -eq 1 && -f "$SUPPORT/bin/codex_setup.py" && "$(python3 "$ROOT/scripts/codex_setup.py" status 2>/dev/null)" == off ]]; then
  CODEX=0; echo "Codex 연결은 꺼 둔 그대로예요(켜려면: python3 \"$SUPPORT/bin/codex_setup.py\" install)"
fi

# 1-1) Claude 연결을 꺼 둔 채 다시 설치하는지 — 파일을 놓기 전·위젯을 끄기 전에 본다(묻는 동안 위젯이 꺼져 있지 않게).
#      이미 깔려 있고(bin 이 있음) 클투두 훅이 하나도 없고 스킬 폴더도 없으면 사용자가 끈 것으로 보고 켤지 묻는다.
#      --yes 면 켜고 --no 면 그대로, 물을 수 없으면(터미널 아님) 그대로. 상태를 못 읽으면(settings.json 이 깨짐 등) 지금처럼
#      켜 보되 UNSURE=1 — 6)에서 훅을 못 켰으면 스킬도 놓지 않아, 고친 뒤 다시 설치할 때 다시 묻게 한다
UNSURE=0
if [[ $CLAUDE -eq 1 && -d "$SUPPORT/bin" && ! -e "$HOME/.claude/skills/cltodo" ]]; then
  HOOKS="$(python3 "$ROOT/scripts/claude_setup.py" status --json 2>/dev/null)" || HOOKS=""
  if [[ -z "$HOOKS" ]]; then
    UNSURE=1
  elif [[ "$HOOKS" == *'"hooks":"off"'* ]]; then
    if [[ "$ANSWER" == y ]]; then
      :
    elif [[ "$ANSWER" == n ]]; then
      CLAUDE=0; echo "Claude 연결은 꺼 둔 그대로예요"
    elif [[ -t 0 ]]; then
      AGAIN=""
      read "AGAIN?Claude 연결(훅·스킬)이 꺼져 있어요. 켤까요? [y/N] " || AGAIN=""
      case "$AGAIN" in
        y|Y|yes|예|ㅇ) : ;;
        *) CLAUDE=0; echo "Claude 연결은 꺼 둔 그대로예요" ;;
      esac
    else
      CLAUDE=0; echo "Claude 연결은 꺼 둔 그대로예요(켜려면 터미널에서 다시 설치하고 y)"
    fi
  fi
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
for f in todo.py claude_hook.py claude_setup.py codex_setup.py; do cp "$ROOT/scripts/$f" "$SUPPORT/bin/$f"; done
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
  if python3 "$SUPPORT/bin/claude_setup.py" install --hook "$SUPPORT/bin/claude_hook.py" --python python3; then
    HOOKED=1
  else
    HOOKED=0; echo "  Claude 연결을 켜지 못했어요 — 위 안내대로 고친 뒤 설치를 다시 해 주세요(위젯은 그대로 켜요)"
  fi
  if [[ $HOOKED -eq 0 && $UNSURE -eq 1 ]]; then
    # 꺼 둔 연결일 수도 있다(스킬 폴더 없음 + 상태를 못 읽음) → 스킬만 놓아 「켜짐」처럼 보이게 하지 않는다
    echo "  cltodo 스킬도 놓지 않았어요(꺼 두었던 연결일 수 있어서) — 고친 뒤 다시 설치하면 켤지 물어요"
  else
    python3 "$SUPPORT/bin/claude_setup.py" skill install --skill "$SUPPORT/bin/skill" --python python3 \
      || echo "  cltodo 스킬을 놓지 못했어요 — 위 안내를 확인해 주세요"
  fi
fi
if [[ $CODEX -eq 1 ]]; then
  python3 "$SUPPORT/bin/codex_setup.py" install --python python3 \
    || { CODEX=0; echo "  Codex 연결을 켜지 못했어요 — 위젯은 그대로 써요"; }
fi
if [[ $CLAUDE -eq 1 || $CODEX -eq 1 ]]; then
  # 처음 설정: 한 번만 묻는다(이미 답했으면 안 묻는다)
  STATE="$(python3 "$SUPPORT/bin/todo.py" setup status)" || STATE=""
  if [[ "$STATE" == "pending" ]]; then
    if [[ -z "$ANSWER" && -t 0 ]]; then
      echo
      echo "처음 설정을 할까요?"
      echo "  ① Claude·Codex가 todo.py 를 실행할 때 매번 허락을 묻지 않게 허용 규칙 추가"
      echo "  ② 다음 대화에서, 이미 적어 둔 할일(TODO.md·메모의 체크박스)을 찾아 목록으로 보여 주고 고른 것만 가져오기"
      echo "  ③ 할일에 프로젝트 이름 붙이기"
      # 입력이 끝나면(Ctrl-D) 답하지 않은 것으로 — set -e 로 설치가 멈춰 7) 켜기를 건너뛰지 않게, 「예」로 치지도 않게
      if read "ANSWER?한 번에 진행할까요? [Y/n] "; then
        ANSWER="${ANSWER:-y}"
      else
        ANSWER=""; echo
      fi
    fi
    case "$ANSWER" in
      y|Y|yes|예|ㅇ)
        # 허용 규칙이 들어갔을 때만 동의를 적는다. 못 넣었으면 pending 그대로 → 고친 뒤 다시 설치하면 다시 묻고 넣는다
        # (적어 버리면 다시 설치해도 묻지 않아 허용 규칙이 영영 안 들어간다)
        if { [[ $CODEX -eq 0 ]] || python3 "$SUPPORT/bin/codex_setup.py" allow --python python3; } \
           && { [[ $CLAUDE -eq 0 ]] || python3 "$SUPPORT/bin/claude_setup.py" allow --todo "$SUPPORT/bin/todo.py" --python python3; }; then
          python3 "$SUPPORT/bin/todo.py" setup consented \
            || echo "  처음 설정 답을 적지 못했어요 — 위 안내대로 config.json 을 고친 뒤 다시 설치하거나, 다음 Claude 대화에서 답하면 돼요"
        else
          echo "  허용 규칙을 넣지 못해 처음 설정 답은 적지 않았어요 — 고친 뒤 설치를 다시 하면 다시 물어요"
          echo "  허용 규칙만 따로 넣으려면: python3 \"$SUPPORT/bin/claude_setup.py\" allow --todo \"$SUPPORT/bin/todo.py\" --python python3"
        fi ;;
      n|N|no|아니오|ㄴ)
        python3 "$SUPPORT/bin/todo.py" setup declined \
          || echo "  처음 설정 답을 적지 못했어요 — 위 안내대로 config.json 을 고친 뒤 다시 설치하거나, 다음 Claude 대화에서 답하면 돼요" ;;
      *) : ;;   # 터미널이 아니면 그대로 둔다 → Claude가 대화에서 한 번 묻는다
    esac
  fi
  if [[ $CODEX -eq 1 ]]; then python3 "$SUPPORT/bin/codex_setup.py" hint || true; fi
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
echo "  2) Claude나 Codex에게 「클투두에 이거 넣어 줘」「그거 끝냈어」라고 말하면 알아서 반영해요(새 대화부터)"
echo "  3) 데이터를 다른 곳(예: iCloud)에 두려면  $SUPPORT/config.json 에 {\"data\": \"경로\"}"
