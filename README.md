# 클투두 (ClTodo)

다른 앱으로 넘어가도 화면 위에 늘 떠 있는 작은 할일 창. **Claude Code와 연결**되어, 대화 중에 생긴 일·끝낸 일이 저절로 반영된다.

- 맥: 네이티브 앱(Swift, 메뉴바 아이콘)
- 윈도우: 파이썬 Tkinter 위젯(따로 깔 것 없음, 파이썬만)
- 데이터는 JSON 파일 하나. 서버·계정 없음

## Claude와 같이 쓰기
설치하면 Claude Code 훅 2개가 등록된다(`~/.claude/settings.json`, 모든 프로젝트).

| 때 | 들어가는 것 |
|---|---|
| 새 대화를 시작할 때 | 지금 열린 일 전체(오늘·밀린 일은 메모까지) + 「일이 생기거나 끝나면 바로 반영」 규칙 |
| 메시지를 보낼 때마다 | 지난번 뒤로 바뀐 것만(추가·끝냄·바뀜·지움). 안 바뀌었으면 아무것도 안 넣는다 |

그래서 이렇게 된다.
- 「그 메일 보냈어」 → Claude가 제목이 아니라 **맥락**(메모·분류·대화 내용)으로 맞는 항목을 찾아 끝낸다. 후보가 여럿이면 묻는다
- 「금요일까지 보고서 내야 해」 → 마감과 함께 추가한다
- 위젯에서 직접 체크하면 → 다음 메시지 때 Claude가 안다

훅은 목록과 규칙을 대화에 넣어 줄 뿐이고 처리는 Claude가 판단한다. 놓쳤으면 「할일 반영해」라고 하면 된다.

## 설치

### 맥 (macOS 14 이상, Apple Silicon)
```bash
git clone https://github.com/lie-0022/cltodo.git
cd cltodo
scripts/install.sh
```
- 빌드된 앱이 폴더에 없으면 그 자리에서 빌드한다(Xcode 명령줄 도구: `xcode-select --install`)
- [릴리스](https://github.com/lie-0022/cltodo/releases)의 zip을 받았으면 풀고 같은 명령을 실행한다(빌드 없이 설치)
- 놓는 곳: 앱 `~/Applications/클투두.app` · 명령 `~/Library/Application Support/ClTodo/bin/` · 데이터 `~/Library/Application Support/ClTodo/todos.json`

### 윈도우 (파이썬 3.9 이상)
```powershell
git clone https://github.com/lie-0022/cltodo.git
cd cltodo
powershell -ExecutionPolicy Bypass -File windows\install.ps1
```
- 파이썬은 [python.org](https://www.python.org) 설치본(tkinter 포함)을 쓴다
- 놓는 곳: `%APPDATA%\ClTodo\bin\` · 데이터 `%APPDATA%\ClTodo\todos.json` · 시작프로그램에 바로 가기
- **윈도우판은 아직 실제 윈도우에서 시험하지 못했다.** 같은 코드를 맥의 Tk에서 돌려 확인했다. 문제가 있으면 이슈로 알려 주세요

### 공통
- Claude 연결을 빼려면 `scripts/install.sh --no-claude` / `install.ps1 -NoClaude`
- 다시 실행하면 프로그램만 새것으로 바뀐다(업데이트). 데이터·설정은 그대로
- 지우기: `scripts/uninstall.sh` / `windows\uninstall.ps1` (할일 데이터는 남김)

## 화면
- **전체**: 맨 위 「오늘·밀린 것」(붉은 띠) → 분류별 → 끝낸 것(최근 7일)
- **접힘**(▴): 오늘·밀린 것만, 창 높이가 내용에 맞게 줄어든다
- **바**(—): 맨 위 한 줄만. 가장 급한 일 하나와 오늘·밀림 개수. 두 번 누르면 펴진다
- **캐릭터**(바에서 — 한 번 더): 가장 작게. 통통 뛰는 캐릭터만 남고, 급한 일이 있으면 빨간 숫자를 단다. 누르면 전체로 쫙 펼쳐진다

| 하고 싶은 것 | 방법 |
|---|---|
| 끝냄 | 왼쪽 동그라미 |
| 고치기 | 줄을 누른다 → 제목·메모·마감·상태·분류 |
| 빨리 바꾸기 | 줄 오른쪽 클릭 → 상태 · 마감 오늘/내일 · 삭제 |
| 새로 추가 | 분류 이름 옆 `+` |
| 글자 크기 | 맥 ⌘= ⌘- ⌘0 · 윈도우 Ctrl+= Ctrl+- Ctrl+0 (90~150%) |
| 옮기기·크기 | 맨 위 줄을 끈다 · 가장자리(윈도우는 오른쪽 아래 ◢)를 끈다 |

상태: 할 일 · 하는 중 · 답 기다림 · 끝. 마감: 오늘 · 내일 · `12/7(월)` · 지난 건 「밀림」.

## 명령 (`todo.py`)
Claude가 쓰는 것과 같은 명령이다. 터미널에서 직접 써도 된다.
```bash
T="$HOME/Library/Application Support/ClTodo/bin/todo.py"     # 윈도우: %APPDATA%\ClTodo\bin\todo.py
python3 "$T" list                      # 지금 할 일 (--all: 끝낸 것까지)
python3 "$T" add 회사 "보고서 내기" --due 12/7 --status 하는중 --memo "초안은 공유 폴더"
python3 "$T" done "보고서"              # 제목 일부나 id
python3 "$T" set a1b2c3 due=내일 status=기다림
python3 "$T" rm a1b2c3
python3 "$T" cats add 회사             # 분류 추가 (cats rm 회사: 안 끝난 일이 없을 때만)
python3 "$T" path                      # 데이터 파일 위치
```
마감: `12/7` `2026-12-07` `오늘` `내일` `모레` `없음` · 상태: `할일` `하는중` `기다림` `끝` · 분류는 앞부분만 써도 된다.

## 설정 (`config.json`, 없어도 됨)
`~/Library/Application Support/ClTodo/config.json` (윈도우 `%APPDATA%\ClTodo\config.json`)
```json
{
  "data": "~/Library/Mobile Documents/com~apple~CloudDocs/cltodo/todos.json",
  "rules": "개인 일은 내가 말한 것만 넣는다."
}
```
- `data`: 데이터 파일을 다른 곳에 둘 때(동기화 폴더에 두면 여러 기기에서 같이 쓴다). 찾는 순서: 환경변수 `CLTODO_DATA` → `config.json` → 기본 위치
- `rules`: Claude에게 줄 개인 규칙. 새 대화를 시작할 때 같이 들어간다

## 데이터가 안전한 이유
- 위젯과 `todo.py` 모두 잠금 파일을 잡고 「최신 파일 다시 읽기 → 그 항목의 바뀐 칸만 고치기 → 한 번에 바꿔치기」로 쓴다. 위젯과 Claude가 같은 때 고쳐도 서로 지우지 않는다
- 파일 형식이 깨져 있으면 위젯은 저장하지 않는다(덮어써서 날리지 않음)
- Claude 훅은 데이터를 읽기만 한다

## 개발
```bash
scripts/build.sh --run                                  # 맥 앱 빌드하고 다시 켜기 (Sources/main.swift 한 파일)
build/클투두.app/Contents/MacOS/ClTodo --snapshot 화면.png [--compact|--mini|--pet --phase 0.6] [--dark]
python3 trailer/make.py                                 # 트레일러(mp4) 다시 만들기: 앱 스냅샷 + 예시 데이터, Pillow·ffmpeg 필요
CLTODO_DATA=사본.json build/클투두.app/Contents/MacOS/ClTodo --selftest-merge   # 동시 수정 시험
CLTODO_DATA=사본.json python3 windows/cltodo.pyw --selftest                    # Tk 위젯 시험(맥에서도 돈다)
python3 scripts/claude_setup.py status|install|uninstall                       # Claude 훅만 넣고 빼기
```
왜 이렇게 만들었는지는 `CLAUDE.md`에 적어 둔다.

## 라이선스
MIT
