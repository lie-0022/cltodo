# 클투두 (ClTodo)

다른 앱으로 넘어가도 화면 위에 늘 떠 있는 작은 할일 창. **Claude Code·Codex(ChatGPT)와 연결**되어, 대화 중에 생긴 일·끝낸 일이 저절로 반영된다.

- 맥: 네이티브 앱(Swift, 메뉴바 아이콘)
- 윈도우: 파이썬 Tkinter 위젯(따로 깔 것 없음, 파이썬만)
- 데이터는 JSON 파일 하나. 서버·계정 없음

## 토큰은 거의 안 쓴다
위젯은 내 컴퓨터의 파일만 읽는다(토큰 0). Claude 대화에 드는 것은 실제 대화를 돌려 쟀다([측정 결과](bench/RESULTS.md), `python3 bench/measure.py`로 다시 잴 수 있다).

| | 드는 양 |
|---|---|
| 새 대화를 시작할 때 | 입력 약 400~1,100토큰 (할일이 5,000개여도 약 860토큰에서 멈춘다) |
| 할일과 상관없는 메시지 | 0 |
| 할일 한 건 반영 | Haiku 약 $0.001 · Sonnet 약 $0.01 · Opus 약 $0.02 (API 기준 환산) |
| 처음 설정(한 번) | Haiku $0.01 · Sonnet $0.17 · Opus $0.38 |

하루에 새 대화 3번 + 할일 10건을 반영해도 일주일에 Pro 주간 한도의 약 0.04%(Haiku)~0.8%(Opus), Ultra에서는 0.1% 미만이다(한도는 공식 수치가 없어 사용자 측정값으로 역산한 추정). 반영 정확도는 Haiku·Sonnet·Opus 모두 6개 장면을 통과했다(장면마다 한 번씩 돌린 결과).

## Claude와 같이 쓰기
설치하면 Claude Code 훅 2개가 등록된다(`~/.claude/settings.json`, 모든 프로젝트). 넣고 빼는 것은 클투두 훅·규칙뿐이다 — 다른 훅·설정은 건드리지 않고(이름만 같은 다른 도구의 `claude_hook.py` 훅도), 바꿀 때마다 옆에 백업(`settings.json.bak-클투두-날짜시각`)을 남긴다. `settings.json`이 링크(dotfiles 등)면 링크는 두고 가리키는 파일을 고친다.

| 때 | 들어가는 것 |
|---|---|
| 새 대화를 시작할 때 | 지금 열린 일 전체(오늘·밀린 일은 메모까지) + 「일이 생기거나 끝나면 바로 반영」 규칙 |
| 메시지를 보낼 때마다 | 지난번 뒤로 바뀐 것만(추가·끝냄·바뀜·지움). 안 바뀌었으면 아무것도 안 넣는다 |

그래서 이렇게 된다.
- 「그 메일 보냈어」 → Claude가 제목이 아니라 **맥락**(메모·분류·대화 내용)으로 맞는 항목을 찾아 끝낸다. 후보가 여럿이면 묻는다
- 「금요일까지 보고서 내야 해」 → 마감과 함께 추가한다
- 위젯에서 직접 체크하면 → 다음 메시지 때 Claude가 안다

훅은 목록과 규칙을 대화에 넣어 줄 뿐이고 처리는 Claude가 판단한다. 놓치는 것을 줄이려고 세 가지를 같이 둔다.
- **한 줄 알림**: 메시지에 「했어·보냈어·끝냈어」 같은 말이 있으면, 그리고 대화가 길어지면(20번째 메시지마다) 「반영할 것이 있으면 반영」 한 줄을 넣는다(`config.json`의 `"nudge": false`로 끔)
- **cltodo 스킬**: 「할일 반영해」「할일 정리해」라고 하면 대화를 처음부터 훑어 끝난 일·새 일·바뀐 일을 한꺼번에 맞춘다(설치할 때 `~/.claude/skills/cltodo`에 놓인다)
- **되돌리기**: 잘못 끝낸 것은 위젯 「끝낸 것」에서 다시 누르면 된다(7일 동안 보임)

### Codex(ChatGPT)
이 컴퓨터에 Codex가 있으면 설치할 때 같은 훅 2개(`~/.codex/hooks.json`)와 스킬(`~/.agents/skills/cltodo`)을 놓는다. **새 훅은 Codex가 바로 돌리지 않으니 한 번 승인해야 한다**(터미널 `/hooks` · 앱 설정 > Hooks). 할일 파일은 하나라 Claude와 Codex를 같이 써도 된다. 빼려면 `install.sh --no-codex` / `install.ps1 -NoCodex`, 이미 켠 것은 `codex_setup.py uninstall`. 위 토큰 표는 Claude에서 잰 값이다.

### 처음 설정 (한 번만 묻는다)
설치 끝에 터미널에서 한 번 묻는다. 「예」라고 하면:
1. Claude가 `todo.py`를 실행할 때 매번 허락을 묻지 않게 **허용 규칙**을 넣는다(`todo.py` 실행만 — 경로 모양마다 한 줄씩, 윈도우는 Bash·PowerShell 도구용까지. 되돌리기 `claude_setup.py disallow`). 규칙을 넣지 못하면(예: `settings.json` 형식 오류) 답을 적지 않고 그대로 칠 명령을 보여 준다 — 고친 뒤 설치를 다시 하면 다시 묻는다
2. 다음 Claude 대화에서 **이미 적어 둔 할일**(TODO.md·메모의 `- [ ]` 체크박스)을 찾아 목록으로 보여 주고, **고른 것만** 가져온다. 지금 프로젝트 폴더만 보고, 다른 폴더는 말해 준 곳만 본다. 원본 파일은 고치지 않는다
3. 할일에 **프로젝트 이름**을 붙인다(`@프로젝트`). 대화를 연 프로젝트의 일이 목록 앞에 온다

터미널 없이 깔았거나 그 물음에 답하지 않았으면(맥에서 Ctrl-D — 설치는 그대로 끝까지 한다) Claude가 첫 대화에서 한 번 묻는다. 「아니오」면 다시 묻지 않는다(나중에 「클투두 설정」이라고 하면 된다). 미리 답하려면 `install.sh --yes|--no` / `install.ps1 -Yes|-No`(다시 설치할 때 「꺼 둔 Claude 연결을 다시 켤까요」에도 같은 답).

### 안 되는 것
- **클라우드에서 도는 대화**(웹·다른 기기)는 이 컴퓨터의 파일을 못 봐서 클투두를 쓸 수 없다

## 설치
**AI에게 맡기기(가장 쉬움)**: [설치 프롬프트](docs/SETUP_PROMPT.md)를 Claude Code나 Codex에 붙여 넣는다.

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
PowerShell에 한 줄(git 없이 받아서 설치):
```powershell
irm https://raw.githubusercontent.com/lie-0022/cltodo/main/windows/get.ps1 | iex
```
git으로 받아서 설치하려면:
```powershell
git clone https://github.com/lie-0022/cltodo.git
cd cltodo
powershell -ExecutionPolicy Bypass -File windows\install.ps1
```
- 관리자 권한이 아닌 보통 PowerShell 창에서 실행한다(관리자 창에서 깔면 위젯도 관리자 권한으로 떠서 알림 영역 아이콘 클릭이 막힐 수 있다)
- 파이썬은 [python.org](https://www.python.org) 설치본(tkinter 포함)을 쓴다. 못 찾으면 설치 중에 winget으로 깔지 묻는다
- 놓는 곳: 프로그램 `%APPDATA%\ClTodo\bin\` · 데이터 `%APPDATA%\ClTodo\todos.json` · 시작 메뉴와 시작프로그램에 「클투두」 바로 가기 · 설정 > 앱 > 설치된 앱(윈도우 10은 「앱 및 기능」)에 「클투두」
- **다시 켜기·보이기**: 시작 메뉴 「클투두」. 떠 있을 때 누르면 숨긴 창이 앞으로 나온다
- **업데이트**: 위젯 메뉴(⋯ 또는 알림 영역 아이콘)의 「업데이트」(설치한 위젯에만 있다 — 환경 변수 `CLTODO_DATA`·`CLTODO_HOME`을 두면 안 보이니 데이터 위치는 아래 `config.json`으로 옮긴다). 묻지 않고 새 버전을 받아 바꾸고 다시 켠다. 받는 동안 위젯 맨 위 줄 아래에 「업데이트를 받는 중이에요…」, 끝나면 윈도우 알림과 위젯 알림(잘 되면 「업데이트했어요: 버전 …」, 안 되면 빨간 「업데이트 실패: …」 — 바꾸기 전에 멈췄는지, 예전 판 그대로인지, 되돌린 위젯도 안 켜졌는지, 되돌리기까지 못 해 예전·새 파일이 섞였는지(「섞인 판」 — 예전 파일은 `bin.old`에 남는다)까지). 캐릭터 모드라 목록 창이 안 보일 때는 캐릭터에 마우스를 올리면 설명 풍선 맨 위에 알림이 보이고, 업데이트를 아예 못 띄웠거나 알 수 없는 이유로 실패했으면 알림 영역 풍선으로도 알린다(목록 창을 숨겼을 때도). 새 버전이 켜지지 않으면 예전 버전으로 되돌린다(되돌린 위젯도 안 켜지면 시작 메뉴 「클투두」로 켜라고 알린다). 기록은 `debug.log`·`update.log`. 위 한 줄을 다시 실행해도 된다(꺼 둔 Claude 연결이 있으면 켤지 묻는다 — 메뉴 업데이트는 묻지 않고 꺼 둔 채 둔다). 데이터·설정은 그대로이고, 지금 버전(「날짜 커밋」 — 날짜는 이 PC 시각의 커밋 날짜)은 메뉴 맨 아래에 보인다
- 알림 영역 아이콘은 작업 표시줄 오른쪽 `^`(숨겨진 아이콘) 안에 있을 수 있다. 끌어서 밖으로 꺼내 두면 늘 보인다
- 작업 관리자 「프로세스」에는 「클투두」가 아니라 「Python」(pythonw)으로 보인다
- 로그인하면 켜지고, 쓰다가 위젯이 비정상으로 꺼지면 3초 뒤 다시 켜진다(비정상일 때만 다시 켜는 건 맥과 같은 규칙 — 맥은 launchd가 켜고, 켠 지 10초 안에 꺼졌으면 10초를 채운 뒤). 계속 꺼지면(윈도우만) 5분 안에 5번이면 5분, 또 그러면 30분씩 쉬고 다시 켠다. 위젯을 띄우는 것 자체가 잠깐 실패해도(메모리 부족 등) 같은 규칙으로 쉬었다가 다시 해 본다. 「클투두 종료」로 끄면 다시 안 켜진다. Alt+F4(창 닫기)는 끄지 않고 숨긴다(알림 영역 아이콘이 없으면 무시) — 시작 메뉴 「클투두」로 다시 보이기. 꺼진 이유는 `%APPDATA%\ClTodo\debug.log`·`crash.log`·`stderr.log`(크면 앞 판이 `.1`로 남는다)
- 알려진 한계: 배율(DPI)이 다른 모니터를 함께 쓰면 위젯 글자가 조금 흐릿할 수 있다
- 윈도우 11 · 파이썬 3.14에서 확인했다(2026-12-04): `install.ps1` 설치, 위젯 시험 9개(전체·접힘·바·캐릭터), 동시 수정, 그리고 Claude Code 안에서의 반영 — 토큰도 맥과 같게 나왔다([윈도우 측정](bench/RESULTS_windows.md)). 윈도우에서는 Claude가 명령을 다른 모양으로 부를 때가 있어 허락을 한 번 더 물을 수 있다

### 공통
- 설치할 때 Claude 연결을 빼려면 `scripts/install.sh --no-claude` / `install.ps1 -NoClaude`(이미 켠 연결은 그대로 — 끄려면 `claude_setup.py uninstall`·`skill uninstall`·`disallow`)
- 다시 실행하면 프로그램만 새것으로 바뀐다(업데이트). 데이터·설정은 그대로. Claude 연결을 꺼 뒀으면(훅이 꺼져 있고 스킬도 없음) 다시 켤지 묻는다 — 엔터·아니오면 꺼 둔 그대로, 못 물으면(터미널이 아님) 꺼 둔 그대로 두고 한 줄로 알린다. `--yes`/`-Yes`는 켜고 `--no`/`-No`는 그대로. Claude 설정(`settings.json`)을 못 읽어 꺼 둔 것인지 모르면 켜 보되, 훅을 못 켜면 스킬도 놓지 않는다(「cltodo 스킬도 놓지 않았어요(꺼 두었던 연결일 수 있어서) — 고친 뒤 다시 설치하면 켤지 물어요」). 윈도우 메뉴 「업데이트」는 묻지 않고 켜져 있는 것만 새것으로 맞춘다
- 지우기: 맥 `scripts/uninstall.sh` · 윈도우 설정 > 앱 > 설치된 앱 「클투두」 → 제거(또는 PowerShell에서 `powershell -ExecutionPolicy Bypass -File "$env:APPDATA\ClTodo\bin\uninstall.ps1"`). 할일 데이터는 남긴다(`--all` / `-All`이면 같이 지움). Claude 연결은 클투두 훅·규칙·스킬만 끈다. 윈도우는 클투두 훅을 끄지 못하면 프로그램 폴더를 남기고 알린다(훅이 없는 파일을 가리키면 Claude Code가 메시지마다 오류를 내거나 막힐 수 있어서 — 훅을 지운 뒤 다시 지우기)

## 화면
- **전체**: 맨 위 「오늘·밀린 것」(붉은 띠) → 분류별 → 끝낸 것(최근 7일)
- **접힘**(▴): 오늘·밀린 것만, 창 높이가 내용에 맞게 줄어든다
- **바**(—): 맨 위 한 줄만. 가장 급한 일 하나와 오늘·밀림 개수. 두 번 누르면 펴진다
- **캐릭터**(바에서 — 한 번 더): 가장 작게. 통통 뛰는 캐릭터만 남고, 급한 일이 있으면 빨간 숫자를 단다. 누르면 전체로 쫙 펼쳐진다

| 하고 싶은 것 | 방법 |
|---|---|
| 끝냄 | 왼쪽 동그라미 |
| 고치기 | 줄을 누른다 → 그 자리에서 제목·메모·마감·상태·분류 (Enter 저장, Esc 취소, 메모 줄바꿈은 맥 ⌥↩ · 윈도우 Shift+Enter) |
| 빨리 바꾸기 | 줄 오른쪽 클릭 → 상태 · 마감 오늘/내일 · 삭제 |
| 새로 추가 | 분류 이름 옆 `+` |
| 글자 크기 | 맥 ⌘= ⌘- ⌘0 · 윈도우 Ctrl+= Ctrl+- Ctrl+0 (90~150%) |
| 옮기기·크기 | 맨 위 줄을 끈다 · 가장자리(왼쪽·오른쪽·아래·모서리)를 끈다 |
| 모양 | 둥글게(기본) · 네모(개발자 도구) — 맥 메뉴 막대 · 윈도우 ⋯ 또는 알림 영역 아이콘 메뉴 「모양」 |
| 숨기기·메뉴 | 맥 메뉴 막대 할일 아이콘 · 윈도우 알림 영역(시계 옆, 안 보이면 `^` 안) 할일 아이콘(빨간 숫자 = 오늘·밀림 수, 누르면 숨기기·보이기). 윈도우는 맨 위 줄 ⋯ 단추나 맨 위 줄·바·캐릭터 오른쪽 클릭으로도 같은 메뉴 |

상태: 할 일 · 하는 중 · 답 기다림 · 끝. 마감: 오늘 · 내일 · `12/7(월)` · 지난 건 「밀림」.

## 명령 (`todo.py`)
Claude가 쓰는 것과 같은 명령이다. 터미널에서 직접 써도 된다.
```bash
T="$HOME/Library/Application Support/ClTodo/bin/todo.py"     # 윈도우: %APPDATA%\ClTodo\bin\todo.py, python3 대신 python 또는 py
python3 "$T" list                      # 지금 할 일 (--all: 끝낸 것까지)
python3 "$T" add 회사 "보고서 내기" --due 12/7 --status 하는중 --memo "초안은 공유 폴더"
python3 "$T" done "보고서"              # 제목 일부나 id
python3 "$T" set a1b2c3 due=내일 status=기다림
python3 "$T" rm a1b2c3
python3 "$T" cats add 회사             # 분류 추가 (cats rm 회사: 안 끝난 일이 없을 때만)
python3 "$T" scan [폴더]                # 할일이 적힌 파일 찾기(읽기만)
python3 "$T" import TODO.md --cat 회사 --project myapp [--dry-run]   # 체크 안 된 항목 가져오기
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
- `data`: 데이터 파일을 다른 곳에 둘 때(동기화 폴더에 두면 여러 기기에서 같이 쓴다). 파일 이름까지 적은 절대 경로로 쓴다: `~` 가능, 윈도우는 `%APPDATA%`·`%USERPROFILE%` 같은 `%변수%`도 된다(`%HOME%`은 어디서 돌든 같은 값 — 영구 환경 변수 `HOME`을 두었으면 그 값, 아니면 사용자 폴더(`~`와 같다). Git Bash에만 있는 `HOME`은 보지 않는다). `$HOME` 같은 `$변수`는 풀지 않는다(실행 환경마다 값이 달라 위젯과 Claude가 서로 다른 파일을 쓸 수 있어서 — `~`·`%APPDATA%`·`%USERPROFILE%`를 쓴다). 절대 경로가 아니면 기본 위치를 쓰고 알린다(명령줄·윈도우 위젯 맨 위 — 맥 앱은 `~`만 풀고 따로 알리지 않는다). 찾는 순서: 환경변수 `CLTODO_DATA` → `config.json` → 기본 위치(윈도우는 `CLTODO_DATA`가 있으면 메뉴 「업데이트」가 안 보인다)
- `rules`: Claude에게 줄 개인 규칙. 새 대화를 시작할 때 같이 들어간다

## 데이터가 안전한 이유
- 위젯과 `todo.py` 모두 잠금 파일을 잡고 「최신 파일 다시 읽기 → 그 항목의 바뀐 칸만 고치기 → 한 번에 바꿔치기」로 쓴다. 위젯과 Claude가 같은 때 고쳐도 서로 지우지 않는다
- `todo.py`와 윈도우 위젯은 바꿔치기 전에 디스크에 확실히 쓴다(fsync — 전원이 나가도 비거나 반쯤 쓴 파일이 남지 않게. 맥 앱은 시스템의 원자적 쓰기 그대로)
- `todos.json`·`config.json`을 링크(동기화 폴더·dotfiles)로 두었으면 `todo.py`와 윈도우 위젯은 링크는 두고 가리키는 파일에 쓴다. 맥 앱은 아직 저장할 때 링크를 일반 파일로 바꿀 수 있으니, 맥에서는 링크 대신 `config.json`의 `"data"`로 위치를 옮긴다
- 파일 형식이 깨져 있으면 위젯은 저장하지 않는다(덮어써서 날리지 않음)
- 위젯이 파일을 잠깐 못 읽으면(다른 프로그램이 잡고 있음 등) 마지막으로 읽은 내용을 그대로 보인다. 윈도우 위젯은 처음부터 못 읽거나 계속 못 읽으면 맨 위 줄 아래에 알린다(데이터 위치가 폴더면 고치는 법도)
- Claude 훅은 데이터를 읽기만 한다. 못 읽으면 「할일이 0개인 게 아니다」라고 알리고, 데이터 파일만 잠깐 없으면(동기화·이동 중) 「전부 지움」으로 알리지 않는다(메시지 때는 아무것도 안 넣고, 새 대화 때는 「데이터 파일이 지금 없어요」 한 줄)

## 개발
```bash
scripts/build.sh --run                                  # 맥 앱 빌드하고 다시 켜기 (Sources/main.swift 한 파일)
build/클투두.app/Contents/MacOS/ClTodo --snapshot 화면.png [--compact|--mini|--pet --phase 0.6] [--dark]
python3 trailer/make.py                                 # 예시 화면으로 소개 영상(mp4) 만들기: 앱 스냅샷 + 꾸민 데이터, Pillow·ffmpeg 필요
CLTODO_DATA=사본.json build/클투두.app/Contents/MacOS/ClTodo --selftest-merge   # 동시 수정 시험
CLTODO_DATA=사본.json python3 windows/cltodo.pyw --selftest                    # Tk 위젯 시험(맥에서도 돈다)
python3 scripts/claude_setup.py status|install|uninstall                       # Claude 훅만 넣고 빼기(클투두 훅만, status --json 은 설치 스크립트용 한 줄)
powershell -ExecutionPolicy Bypass -File windows\install.ps1 -TestRoot 시험폴더 -NoClaude     # 윈도우 설치 시험(진짜 프로필·레지스트리는 안 건드림)
powershell -ExecutionPolicy Bypass -File windows\get.ps1 -SourceZip 묶음.zip -TestRoot 시험폴더 # 한 줄 설치(get.ps1) 시험, 내려받지 않고 그 zip으로
powershell -ExecutionPolicy Bypass -File windows\uninstall.ps1 -TestRoot 시험폴더              # 지우기 시험(위젯은 안 끔)
```
윈도우 설치·지우기 스크립트는 첫 줄에 「시험: …」 또는 「진짜 설치: …」를 찍는다. `-TestRoot`가 빈 값이거나 진짜 위치(사용자 폴더·드라이브 맨 위·진짜 `%APPDATA%\ClTodo` 등)를 가리키거나 옵션 이름을 잘못 쓰면 아무것도 안 바꾸고 멈춘다. 상대 경로는 지금 PowerShell 위치(cd) 기준이다.
왜 이렇게 만들었는지는 `CLAUDE.md`에 적어 둔다.

## 라이선스
MIT
