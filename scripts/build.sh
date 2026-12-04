#!/bin/zsh
# 클투두 빌드: Sources/main.swift → build/클투두.app (ad-hoc 서명)
#   scripts/build.sh          빌드만
#   scripts/build.sh --run    빌드 후 떠 있는 것 끄고 다시 켜기
set -euo pipefail
cd "$(dirname "$0")/.."
APP="build/클투두.app"
BIN="$APP/Contents/MacOS/ClTodo"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
cp Resources/Info.plist "$APP/Contents/Info.plist"
swiftc -O -swift-version 5 -target arm64-apple-macos14.0 \
  -framework AppKit -framework SwiftUI \
  Sources/main.swift -o "$BIN.new"
mv -f "$BIN.new" "$BIN"
codesign -s - --force "$APP" >/dev/null 2>&1
echo "빌드 완료: $APP"
if [[ "${1:-}" == "--run" ]]; then
  pkill -x ClTodo 2>/dev/null || true
  sleep 0.5
  open "$APP"
  echo "실행함"
fi
