#!/bin/zsh
# 클투두 지우기. 할일 데이터(todos.json)와 config.json은 남긴다(--all 이면 같이 지움).
set -uo pipefail
LABEL="io.github.lie-0022.cltodo"
SUPPORT="$HOME/Library/Application Support/ClTodo"
launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null
pkill -x ClTodo 2>/dev/null
rm -f "$HOME/Library/LaunchAgents/$LABEL.plist"
[[ -f "$SUPPORT/bin/codex_setup.py" ]] && python3 "$SUPPORT/bin/codex_setup.py" uninstall
if [[ -f "$SUPPORT/bin/claude_setup.py" ]]; then
  python3 "$SUPPORT/bin/claude_setup.py" uninstall
  python3 "$SUPPORT/bin/claude_setup.py" disallow
  python3 "$SUPPORT/bin/claude_setup.py" skill uninstall
fi
rm -rf "$HOME/Applications/클투두.app" "$SUPPORT/bin" "$SUPPORT/claude" "$SUPPORT/instance.lock"
if [[ "${1:-}" == "--all" ]]; then
  rm -rf "$SUPPORT"; defaults delete "$LABEL" 2>/dev/null
  echo "지웠어요(데이터 포함)"
else
  echo "지웠어요. 할일 데이터는 남겨 뒀어요: $SUPPORT"
fi
