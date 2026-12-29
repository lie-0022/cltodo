# 클투두 지우기 (윈도우). 설정 > 앱 > 설치된 앱 「클투두」 → 제거, 또는 PowerShell에서
#   powershell -ExecutionPolicy Bypass -File "$env:APPDATA\ClTodo\bin\uninstall.ps1"
# 할일 데이터(todos.json)·config.json 은 남긴다. -All 이면 같이 지움.
#   -Pause      끝나고 Enter 를 기다림(앱 목록에서 지울 때 결과를 읽을 수 있게)
#   -TestRoot 폴더   시험용: install.ps1 -TestRoot 로 깐 것만 지움(위젯 끄기·Claude 연결 끄기는 안 함).
#                    빈 값이나, 진짜 위치(사용자 폴더·드라이브 맨 위·진짜 %APPDATA%\ClTodo 등)를 가리키면 아무것도 안 하고 멈춤
#   -ClaudeSettings 파일   다른 settings.json 에서 연결을 끔(시험·CLAUDE_CONFIG_DIR 용). 그 파일이 없거나, 시험인데 진짜
#                          ~\.claude(또는 CLAUDE_CONFIG_DIR) 안(하위 폴더 포함)이나 진짜 ~\.claude.json 을 가리키면 멈춤
#   경로 인자의 상대 경로는 지금 PowerShell 위치(cd) 기준
# Claude 연결(훅)을 끄지 못하면 프로그램 폴더(bin)를 남긴다 — 훅이 가리키는 파일이 없어지면 Claude Code 가 메시지마다 오류를 내거나 막힐 수 있어서.
# 지우는 순서: 위젯 끄기 → 바로 가기(시작 메뉴·시작프로그램) → Claude 연결 끄기 → bin(·bin.new·bin.old·bin.old.ok)·앱 목록 항목·
#   %LOCALAPPDATA%\ClTodo(get.ps1 이 받은 코드)
[CmdletBinding()]   # 모르는 옵션(오타)이면 아무것도 안 하고 멈춤 — 오타 난 -TestRoot 로 진짜 설치를 지우지 않게
param([switch]$All, [switch]$Pause, [ValidateNotNullOrEmpty()][string]$TestRoot, [ValidateNotNullOrEmpty()][string]$ClaudeSettings)
$ErrorActionPreference = "Stop"
$utf8 = New-Object Text.UTF8Encoding $false

function Say([string]$msg = "") { Write-Host $msg }

function Exit-Uninstall([int]$code) {
    # -Pause 면 결과를 읽을 수 있게 Enter 를 기다린 뒤 끝낸다(창 없이·입력 연결이면 안 기다림)
    $canPause = $false
    try { $canPause = $Pause -and [Environment]::UserInteractive -and -not [Console]::IsInputRedirected } catch {}
    if ($canPause) { try { [void](Read-Host "Enter 를 누르면 닫혀요") } catch {} }
    exit $code
}

function Resolve-ArgPath([string]$p, [string]$what) {
    # 경로 인자를 절대 경로로. 상대 경로는 지금 PowerShell 위치(cd) 기준(아래에서 위치를 C:\Windows 로 옮기기 전에 푼다).
    # 파일 시스템 경로만 받는다
    $prov = $null
    $drv = $null
    try {
        $full = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($p, [ref]$prov, [ref]$drv)
        if (-not $prov -or $prov.Name -ne "FileSystem") { throw "폴더·파일 경로가 아님" }
        return [IO.Path]::GetFullPath($full)
    } catch {
        Say "$what 경로를 알 수 없어요($($_.Exception.Message)): $p — 아무것도 안 지웠어요."
        Exit-Uninstall 1
    }
}

function Get-NormPath([string]$p) {
    # 같은 곳인지 비교할 모양(절대 경로, \ 로, 끝 \ 없이). 드라이브·UNC 로 시작하지 않으면(상대 경로 등) $null
    if (-not $p) { return $null }
    $p = $p.Trim().Trim('"').Replace('/', '\')
    if ($p -notmatch '^([A-Za-z]:\\|\\\\)') { return $null }
    try { [IO.Path]::GetFullPath($p).TrimEnd('\') } catch { $null }
}

function Test-SamePath([string]$a, [string]$b) {
    $x = Get-NormPath $a
    $y = Get-NormPath $b
    [bool]($x -and $y -and [string]::Equals($x, $y, [StringComparison]::OrdinalIgnoreCase))
}

function Test-InsidePath([string]$p, [string]$dir) {
    # install.ps1 과 같음: $p 가 $dir 자체이거나 그 아래(몇 단계든)인지
    $x = Get-NormPath $p
    $y = Get-NormPath $dir
    if (-not $x -or -not $y) { return $false }
    [bool]([string]::Equals($x, $y, [StringComparison]::OrdinalIgnoreCase) -or $x.StartsWith($y + "\", [StringComparison]::OrdinalIgnoreCase))
}

# 경로 인자 풀기 → 지울 곳 정하기 → 진짜/시험 한 줄 → 시험인데 진짜 위치면 멈춤(여기까지 아무것도 안 바꿈)
if ($TestRoot) { $TestRoot = Resolve-ArgPath $TestRoot "-TestRoot" }
if ($ClaudeSettings) { $ClaudeSettings = Resolve-ArgPath $ClaudeSettings "-ClaudeSettings" }
if ($TestRoot) {
    $support = Join-Path $TestRoot "AppData\Roaming\ClTodo"
    $local = Join-Path $TestRoot "LocalAppData\ClTodo"
    $startupDir = Join-Path $TestRoot "Startup"
    $programsDir = Join-Path $TestRoot "Programs"
} else {
    $support = Join-Path $env:APPDATA "ClTodo"
    $local = Join-Path $env:LOCALAPPDATA "ClTodo"
    $startupDir = [Environment]::GetFolderPath("Startup")
    $programsDir = [Environment]::GetFolderPath("Programs")
}
$bin = Join-Path $support "bin"
$pyFile = Join-Path $bin "cltodo.pyw"
$lnkName = "클투두.lnk"
$appKey = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\ClTodo"
$approvedKey = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\StartupFolder"
$settings = if ($ClaudeSettings) { $ClaudeSettings } else { Join-Path $env:USERPROFILE ".claude\settings.json" }
if ($TestRoot) {
    Say ("시험: $TestRoot" + $(if ($ClaudeSettings) { " · Claude 설정 $settings" } else { " · Claude 연결은 안 건드림" }))
} else {
    Say ("진짜 설치: $support" + $(if ($ClaudeSettings) { " · Claude 설정 $settings" } else { "" }))
}
if ($ClaudeSettings -and -not (Test-Path -LiteralPath $ClaudeSettings -PathType Leaf)) {
    # 없는 파일을 주면 「바뀐 것 없음」으로 지나가 진짜 settings.json 의 훅은 그대로인 채 bin 만 지워진다
    Say "-ClaudeSettings 파일이 없어요: $ClaudeSettings — 아무것도 안 지웠어요."
    Exit-Uninstall 1
}
if ($TestRoot) {
    # 빈 값·상대 경로·%USERPROFILE% 같은 실수로 시험이 진짜 설치(할일 데이터 포함)를 지우지 않게
    $bad = @()
    if (Test-SamePath $TestRoot ([IO.Path]::GetPathRoot($TestRoot))) { $bad += "드라이브 맨 위" }
    if ((Test-SamePath $TestRoot $env:USERPROFILE) -or (Test-SamePath $TestRoot ([Environment]::GetFolderPath("UserProfile")))) { $bad += "사용자 폴더" }
    if ((Test-SamePath $support ([IO.Path]::Combine("$env:APPDATA", "ClTodo"))) -or
        (Test-SamePath $support ([IO.Path]::Combine([Environment]::GetFolderPath("ApplicationData"), "ClTodo")))) { $bad += "진짜 %APPDATA%\ClTodo" }
    if ((Test-SamePath $local ([IO.Path]::Combine("$env:LOCALAPPDATA", "ClTodo"))) -or
        (Test-SamePath $local ([IO.Path]::Combine([Environment]::GetFolderPath("LocalApplicationData"), "ClTodo")))) { $bad += "진짜 %LOCALAPPDATA%\ClTodo" }
    if ((Test-SamePath $startupDir ([Environment]::GetFolderPath("Startup"))) -or
        (Test-SamePath $programsDir ([Environment]::GetFolderPath("Programs")))) { $bad += "진짜 시작 메뉴" }
    if ($bad.Count) {
        Say ("시험 폴더(-TestRoot)가 진짜 위치를 가리켜요(" + ($bad -join ", ") + "): $TestRoot — 아무것도 안 지웠어요.")
        Exit-Uninstall 1
    }
    if ($ClaudeSettings) {
        # install.ps1 과 같음: 진짜 Claude 폴더 안이면 몇 단계 아래든(그 옆 skills\cltodo 도 지우게 되니까), 진짜 ~\.claude.json 도 멈춤
        $realHomes = @("$env:USERPROFILE", [Environment]::GetFolderPath("UserProfile"))
        $realClaude = @($realHomes | ForEach-Object { [IO.Path]::Combine($_, ".claude") })
        if ($env:CLAUDE_CONFIG_DIR) { $realClaude += $env:CLAUDE_CONFIG_DIR }
        foreach ($d in $realClaude) {
            if (Test-InsidePath $settings $d) {
                Say "시험인데 -ClaudeSettings 가 진짜 Claude 설정 폴더($d) 안을 가리켜요: $settings — 아무것도 안 지웠어요."
                Exit-Uninstall 1
            }
        }
        foreach ($d in $realHomes) {
            if (Test-SamePath $settings ([IO.Path]::Combine($d, ".claude.json"))) {
                Say "시험인데 -ClaudeSettings 가 진짜 Claude 설정 파일을 가리켜요: $settings — 아무것도 안 지웠어요."
                Exit-Uninstall 1
            }
        }
    }
}
# 지울 폴더(bin)를 이 창이 붙잡고 있지 않게
try { Set-Location -LiteralPath $env:SystemRoot; [Environment]::CurrentDirectory = $env:SystemRoot } catch {}

function Invoke-Native([string]$Exe, [string[]]$Arguments) {
    # install.ps1 과 같음: stderr 때문에 멈추지 않게 잠깐 Continue, 한글은 utf-8 로 받는다
    $oldPref = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    $envs = @{ PYTHONIOENCODING = "utf-8"; PYTHON_MANAGER_AUTOMATIC_INSTALL = "false" }
    if ($TestRoot) { $envs.CLTODO_HOME = $support }
    $saved = @{}
    foreach ($k in $envs.Keys) { $saved[$k] = [Environment]::GetEnvironmentVariable($k); [Environment]::SetEnvironmentVariable($k, $envs[$k]) }
    $enc = $null
    try { $enc = [Console]::OutputEncoding; [Console]::OutputEncoding = $utf8 } catch {}
    $global:LASTEXITCODE = -1
    try {
        $out = @(& $Exe @Arguments 2>&1 | ForEach-Object { "$_" })
        $code = $global:LASTEXITCODE
    } catch {
        $out = @($_.Exception.Message)
        $code = -1
    } finally {
        if ($enc) { try { [Console]::OutputEncoding = $enc } catch {} }
        foreach ($k in $saved.Keys) { [Environment]::SetEnvironmentVariable($k, $saved[$k]) }
        $ErrorActionPreference = $oldPref
    }
    New-Object psobject -Property @{ Code = $code; Out = $out }
}

function Test-Py([string]$Exe, [string[]]$Pre = @()) {
    # install.ps1 과 같음(여기선 tkinter 는 필요 없음)
    $r = Invoke-Native $Exe ($Pre + @("-c", "import sys; assert sys.version_info >= (3, 9); print(sys.executable)"))
    if ($r.Code -ne 0) { return $null }
    $p = @($r.Out | Where-Object { "$_".Trim() }) | Select-Object -Last 1
    if ($p) { $p = "$p".Trim() }
    if ($p -and (Test-Path -LiteralPath $p)) { return $p }
    $null
}

function Find-AnyPython {
    # install.ps1 과 같은 순서: 설치된 파이썬 목록(PEP 514) → py → python. 스토어 가짜 python 은 Test-Py 에서 걸러짐
    foreach ($h in "HKCU:\Software\Python", "HKLM:\Software\Python", "HKLM:\Software\WOW6432Node\Python") {
        foreach ($co in @(Get-ChildItem -LiteralPath $h -ErrorAction SilentlyContinue)) {
            if ($co.PSChildName -eq "PyLauncher") { continue }
            foreach ($k in @(Get-ChildItem -LiteralPath $co.PSPath -ErrorAction SilentlyContinue)) {
                $ip = Get-ItemProperty -LiteralPath (Join-Path $k.PSPath "InstallPath") -ErrorAction SilentlyContinue
                if (-not $ip) { continue }
                $exe = $ip.ExecutablePath
                if (-not $exe -and $ip.'(default)') { $exe = Join-Path $ip.'(default)' "python.exe" }
                if ($exe -and (Test-Path -LiteralPath $exe) -and (Test-Py $exe)) { return $exe }
            }
        }
    }
    foreach ($n in "py", "python") {
        if ((Get-Command $n -ErrorAction SilentlyContinue) -and (Test-Py $n)) { return $n }
    }
    $null
}

function Get-ScriptArg([string]$cmd) {
    # install.ps1 과 같음: 명령줄에서 …cltodo.pyw 인자를 비교할 모양으로. 어디인지 모르면 $null
    foreach ($m in [regex]::Matches("$cmd", '"([^"]*)"|(\S+)')) {
        $a = if ($m.Groups[1].Success) { $m.Groups[1].Value } else { $m.Groups[2].Value }
        if ($a -match '(^|[\\/])cltodo\.pyw$') { return (Get-NormPath $a) }
    }
    $null
}

function Get-WidgetProcess {
    # 이 세션에서 이 설치본(bin\cltodo.pyw)을 돌리는 위젯·지킴이만. 다른 사용자 세션·저장소 사본·시험 위젯은 건드리지 않는다
    try {
        $sess = (Get-Process -Id $PID).SessionId
        @(Get-CimInstance Win32_Process -Filter "Name like 'python%'" |
            Where-Object { $_.SessionId -eq $sess -and (Test-SamePath (Get-ScriptArg $_.CommandLine) $pyFile) })
    } catch { @() }
}

function Test-ClTodoHook([string]$c) {
    # 클투두 훅 명령인지(claude_setup.py 와 같은 표지): ① 래퍼(runpy.run_path)와 claude_hook.py 가 함께
    # ② 옛 모양 -I "…claude_hook.py" session|prompt ③ 경로가 …/ClTodo/bin/claude_hook.py · …/cltodo/scripts/claude_hook.py.
    # 이름만 같은 남의 claude_hook.py 훅은 아니다
    # 대소문자도 claude_setup.py 와 같게: 래퍼 표식·옛 모양은 그대로(-cmatch), 경로는 대소문자 무시
    if ("$c" -notmatch 'claude_hook\.py') { return $false }
    if ($c -cmatch 'runpy\.run_path') { return $true }
    if ($c -cmatch '-I "[^"]*claude_hook\.py" (session|prompt)$') { return $true }
    $c -match '[/\\]cltodo[/\\]+(bin|scripts)[/\\]+claude_hook\.py(?=$|[\s"''])'
}

function Test-ClTodoHooksLeft([string]$file) {
    # 파이썬 없이: settings.json 의 SessionStart·UserPromptSubmit 에 클투두 훅이 남았는지. 못 읽으면 남았다고 본다(bin 을 남기는 쪽)
    if (-not (Test-Path -LiteralPath $file)) { return $false }
    try { $j = [IO.File]::ReadAllText($file) | ConvertFrom-Json } catch { return $true }
    foreach ($ev in "SessionStart", "UserPromptSubmit") {
        foreach ($g in @($j.hooks.$ev)) {
            foreach ($h in @($g.hooks)) { if ($h -and (Test-ClTodoHook "$($h.command)")) { return $true } }
        }
    }
    $false
}

function Get-ClaudeState([string]$py, [string]$setupPy, [string[]]$more) {
    # Claude 쪽 지금 상태(claude_setup.py status --json): {"hooks":"on|off|partial","hooks_old_shape":…,"allow":"none|current|other"}.
    # 클투두 훅·클투두 모양 허용 규칙만 센다(이름만 같은 남의 claude_hook.py 훅은 아님). 못 읽으면 $null
    $r = Invoke-Native $py (@($setupPy, "status", "--json", "--todo", (Join-Path $bin "todo.py"), "--hook", (Join-Path $bin "claude_hook.py")) + $more)
    if ($r.Code -ne 0) { return $null }
    $line = @($r.Out | ForEach-Object { "$_".Trim() } | Where-Object { $_.StartsWith("{") }) | Select-Object -Last 1
    $j = $null
    if ($line) { try { $j = $line | ConvertFrom-Json } catch { $j = $null } }
    if (-not $j -or -not $j.hooks) { return $null }
    $j
}

# 1) 위젯 끄기 — 이 세션에서 이 설치본을 돌리는 것만(지킴이 먼저 — 위젯을 다시 띄우지 않게)
if (-not $TestRoot) {
    try {
        $ps = @(Get-WidgetProcess | Sort-Object { $_.CommandLine -notlike "*--keepalive*" })
        $ps | ForEach-Object { try { Stop-Process -Id $_.ProcessId -Force -ErrorAction Stop } catch {} }
        if ($ps.Count) { Wait-Process -Id ($ps | ForEach-Object { $_.ProcessId }) -Timeout 5 -ErrorAction SilentlyContinue }   # 다 꺼져야 bin 을 지울 수 있다
    } catch {}
}

# 2) 바로 가기(시작 메뉴·시작프로그램)와 작업 관리자 자동 실행 기록
foreach ($d in $startupDir, $programsDir) {
    Remove-Item -LiteralPath (Join-Path $d $lnkName) -Force -ErrorAction SilentlyContinue
    # 바로 가기를 만들다 멈춘 찌꺼기(install.ps1 대체 경로의 임시 이름 cltodo-<32자리>.lnk)
    Get-ChildItem -LiteralPath $d -Filter "cltodo-*.lnk" -File -ErrorAction SilentlyContinue |
        Where-Object { $_.Name -match '^cltodo-[0-9a-f]{32}\.lnk$' } |
        ForEach-Object { Remove-Item -LiteralPath $_.FullName -Force -ErrorAction SilentlyContinue }
}
if (-not $TestRoot) { Remove-ItemProperty -LiteralPath $approvedKey -Name $lnkName -ErrorAction SilentlyContinue }

# 3) Claude 연결 끄기 — 클투두 훅이 정말 꺼졌는지 확인한 뒤에만 bin 을 지운다.
#    허용 규칙·스킬을 못 지운 것은 따로 알리기만 한다(남아 있어도 프롬프트를 막지 않으니 bin 은 지움)
$skillDir = Join-Path (Split-Path -Parent $settings) "skills\cltodo"
$claudeOk = $true
if ($TestRoot -and -not $ClaudeSettings) {
    Say "(시험) Claude 연결은 건드리지 않음"
} else {
    # 이 지우기와 같은 판의 claude_setup.py 로 끈다: 설치본이면 bin 의 것, 저장소에서 돌리면 scripts 의 것(bin 이 옛 판이어도
    # 클투두 훅만 골라 끔). 둘 다 없으면 bin 의 것
    $setup = @((Join-Path $PSScriptRoot "claude_setup.py"), (Join-Path (Split-Path -Parent $PSScriptRoot) "scripts\claude_setup.py"),
        (Join-Path $bin "claude_setup.py")) | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
    $py = $null
    if ($setup) { $py = Find-AnyPython }
    if ($py) {
        $more = @()
        if ($ClaudeSettings) { $more = @("--settings", $settings) }
        foreach ($sub in "uninstall", "disallow", "skill uninstall") {
            $a = @($setup) + @($sub -split " ") + $more
            if ($sub -eq "disallow") { $a += @("--todo", (Join-Path $bin "todo.py")) }
            $r = Invoke-Native $py $a
            foreach ($l in $r.Out) { Say "  $l" }
        }
        # bin 을 지울지는 클투두 훅이 정말 꺼졌는지로만 정한다. 허용 규칙·스킬이 남은 것은 따로 알린다
        $st = Get-ClaudeState $py $setup $more
        if ($st) {
            if ($st.hooks -ne "off") { $claudeOk = $false }
            if ($st.allow -ne "none") { Say "  todo.py 허용 규칙이 남아 있어요 — $settings 의 permissions.allow 에서 지워 주세요." }
        } elseif (Test-ClTodoHooksLeft $settings) {
            $claudeOk = $false
        }
    } else {
        if ($setup) { Say "파이썬을 못 찾아서 Claude 연결을 직접 끄지 못했어요." }
        Remove-Item -LiteralPath $skillDir -Recurse -Force -ErrorAction SilentlyContinue
        if (Test-ClTodoHooksLeft $settings) { $claudeOk = $false }
    }
    if (Test-Path -LiteralPath $skillDir) { Say "  cltodo 스킬 폴더를 지우지 못했어요: $skillDir" }
}

# 3-1) Codex 연결 끄기(훅·스킬·허용 규칙). 훅이 남으면 bin 도 남긴다(훅이 가리키는 파일이 없어지지 않게)
$cxSetup = Join-Path $bin "codex_setup.py"
if (-not $TestRoot -and (Test-Path -LiteralPath $cxSetup)) {
    $cxPy = Find-AnyPython
    if ($cxPy) {
        $r = Invoke-Native $cxPy @($cxSetup, "uninstall")
        foreach ($l in $r.Out) { Say "  $l" }
        if ($r.Code -ne 0) { $claudeOk = $false }
    } else { $claudeOk = $false }
}

# 4) 파일·앱 목록
$code = 0
if ($claudeOk) {
    if ($All) {
        Remove-Item -LiteralPath $support -Recurse -Force -ErrorAction SilentlyContinue
    } else {
        # 프로그램이 만든 것만 지운다. 할일·설정·기록(debug.log 등)은 남김.
        # bin.old.ok = 설치기가 bin.old 를 다 만들었다는 표시(bin.old 보다 먼저 — bin.old 가 덜 지워져도 다음 설치가 백업으로 쓰지 않게)
        foreach ($n in "bin", "bin.new", "bin.old.ok", "bin.old", "claude", "widget.lock", "ui.json", "show.signal", "cltodo.ico") {
            Remove-Item -LiteralPath (Join-Path $support $n) -Recurse -Force -ErrorAction SilentlyContinue
        }
        Get-ChildItem -LiteralPath $support -Filter "tray-*.ico" -File -ErrorAction SilentlyContinue |
            ForEach-Object { Remove-Item -LiteralPath $_.FullName -Force -ErrorAction SilentlyContinue }
    }
    Remove-Item -LiteralPath $local -Recurse -Force -ErrorAction SilentlyContinue   # get.ps1 이 받아 둔 코드(src)
    if ($TestRoot) { Remove-Item -LiteralPath (Join-Path $TestRoot "registry-Uninstall-ClTodo.json") -Force -ErrorAction SilentlyContinue }
    else { Remove-Item -LiteralPath $appKey -Recurse -Force -ErrorAction SilentlyContinue }
    if (Test-Path -LiteralPath $bin) { Say "프로그램 폴더를 다 지우지 못했어요(쓰는 중인 파일): $bin"; $code = 1 }
    if ($All) { Say "지웠어요(데이터 포함)" }
    else { Say "지웠어요. 할일 데이터는 남겨 뒀어요: $support" }
} else {
    Say ""
    Say "Claude 연결(훅)을 끄지 못해서 프로그램 폴더는 남겨 뒀어요: $bin"
    Say "  $settings 에서 클투두 훅(claude_hook.py 를 부르는 SessionStart·UserPromptSubmit 훅)을 지운 뒤 이 지우기를 다시 실행해 주세요."
    $code = 1
}
Exit-Uninstall $code
