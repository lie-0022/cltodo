# 클투두 설치 (윈도우). PowerShell에서:  powershell -ExecutionPolicy Bypass -File windows\install.ps1
#   -NoClaude   Claude 연결은 빼고
#   -NoLaunch   파일만 놓고 켜지는 않음
# 놓는 곳
#   프로그램  %APPDATA%\ClTodo\bin\  (cltodo.pyw, todo.py, claude_hook.py, claude_setup.py)
#   데이터    %APPDATA%\ClTodo\todos.json  (없을 때만 새로 만듦)
#   자동 실행 시작프로그램 폴더의 「클투두」 바로 가기
#   Claude    %USERPROFILE%\.claude\settings.json 의 hooks (백업 남김)
# 다시 실행하면 프로그램만 새것으로 바꾼다. 데이터·설정은 그대로.
param([switch]$NoClaude, [switch]$NoLaunch, [switch]$Yes, [switch]$No)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$support = Join-Path $env:APPDATA "ClTodo"
$bin = Join-Path $support "bin"

# 1) 파이썬 찾기 (창 없이 돌리는 pythonw 까지)
$py = $null
foreach ($c in @("python", "py")) {
    $cmd = Get-Command $c -ErrorAction SilentlyContinue
    if ($cmd) {
        $exe = & $cmd.Source -c "import sys; print(sys.executable)" 2>$null
        if ($LASTEXITCODE -eq 0 -and $exe -and (Test-Path $exe)) { $py = $exe; break }
    }
}
if (-not $py) {
    Write-Host "파이썬이 없어요. https://www.python.org 에서 깔고(설치 때 'Add python.exe to PATH' 체크) 다시 실행해 주세요."
    exit 1
}
& $py -c "import tkinter" 2>$null
if ($LASTEXITCODE -ne 0) { Write-Host "이 파이썬에 tkinter 가 없어요. python.org 설치본으로 다시 깔아 주세요."; exit 1 }
$pyw = Join-Path (Split-Path -Parent $py) "pythonw.exe"
if (-not (Test-Path $pyw)) { $pyw = $py }

# 2) 떠 있는 위젯 끄기 → 파일 놓기
if (-not $NoLaunch) {
    # 지킴이(--keepalive)를 먼저 꺼야 위젯을 끄자마자 다시 띄우지 않는다
    $procs = Get-CimInstance Win32_Process -Filter "Name like 'python%'" | Where-Object { $_.CommandLine -like "*cltodo.pyw*" }
    $procs | Sort-Object { $_.CommandLine -notlike "*--keepalive*" } |
        ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
}
New-Item -ItemType Directory -Force -Path $bin | Out-Null
Copy-Item (Join-Path $root "windows\cltodo.pyw") $bin -Force
foreach ($f in @("todo.py", "claude_hook.py", "claude_setup.py")) {
    Copy-Item (Join-Path $root "scripts\$f") $bin -Force
}
New-Item -ItemType Directory -Force -Path (Join-Path $bin "skill") | Out-Null
Copy-Item (Join-Path $root "skill\SKILL.md") (Join-Path $bin "skill") -Force

# 3) 로그인 때 자동 실행 (시작프로그램 바로 가기)
$startup = [Environment]::GetFolderPath("Startup")
$lnk = Join-Path $startup "클투두.lnk"
$sh = New-Object -ComObject WScript.Shell
$s = $sh.CreateShortcut($lnk)
$s.TargetPath = $pyw
# --keepalive: 위젯이 비정상으로 꺼지면 다시 켜는 지킴이로 띄움(종료 메뉴로 끄면 그대로 둠, 맥 KeepAlive 와 같게)
$s.Arguments = '"' + (Join-Path $bin "cltodo.pyw") + '" --keepalive'
$s.WorkingDirectory = $bin
$s.Description = "클투두 — 떠 있는 할일 창"
$s.Save()

# 4) Claude 연결
if (-not $NoClaude) {
    & $py (Join-Path $bin "claude_setup.py") install --hook (Join-Path $bin "claude_hook.py")
    & $py (Join-Path $bin "claude_setup.py") skill install --skill (Join-Path $bin "skill")
    # 처음 설정: 한 번만 묻는다
    $state = (& $py (Join-Path $bin "todo.py") setup status)
    if ("$state".Trim() -eq "pending") {
        $ans = if ($Yes) { "y" } elseif ($No) { "n" } else {
            Write-Host ""
            Write-Host "처음 설정을 할까요?"
            Write-Host "  1) Claude가 todo.py 를 실행할 때 매번 허락을 묻지 않게 허용 규칙 추가"
            Write-Host "  2) 다음 Claude 대화에서, 이미 적어 둔 할일(TODO.md, 메모의 체크박스)을 찾아 목록으로 보여 주고 고른 것만 가져오기"
            Write-Host "  3) 할일에 프로젝트 이름 붙이기"
            Read-Host "한 번에 진행할까요? [Y/n]"
        }
        if ($ans -eq "" -or $ans -match "^(y|Y|예)") {
            & $py (Join-Path $bin "claude_setup.py") allow --todo (Join-Path $bin "todo.py")
            & $py (Join-Path $bin "todo.py") setup consented
        } else {
            & $py (Join-Path $bin "todo.py") setup declined
        }
    }
}

# 5) 켜기 (데이터 파일이 없으면 위젯이 빈 파일을 만든다)
if (-not $NoLaunch) { Start-Process -FilePath $pyw -ArgumentList $s.Arguments -WorkingDirectory $bin }

Write-Host ""
Write-Host "설치 끝"
Write-Host "  프로그램  $bin"
Write-Host "  데이터    $(Join-Path $support 'todos.json')"
Write-Host "  명령      python `"$(Join-Path $bin 'todo.py')`" list"
Write-Host ""
Write-Host "처음이면:"
Write-Host "  1) 분류 만들기   python `"$(Join-Path $bin 'todo.py')`" cats add 회사"
Write-Host "  2) Claude에게 '클투두에 이거 넣어 줘', '그거 끝냈어' 라고 말하면 알아서 반영해요(새 대화부터)"
