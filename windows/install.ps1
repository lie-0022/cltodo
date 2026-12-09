# 클투두 설치·업데이트 (윈도우). PowerShell에서:  powershell -ExecutionPolicy Bypass -File windows\install.ps1
#   git 없이 한 줄로:  irm https://raw.githubusercontent.com/lie-0022/cltodo/main/windows/get.ps1 | iex
#   -NoClaude   Claude 연결은 빼고(이미 켠 연결은 그대로 — 끄려면 claude_setup.py uninstall)
#   -NoLaunch   파일만 놓고 켜지는 않음
#   -Yes / -No  처음 설정 물음에 미리 답함. 안 주면 터미널에서 한 번 묻고, 물을 수 없으면(창 없이 실행) 다음 Claude 대화에서 묻는다
#   -Update     위젯 메뉴 「업데이트」(get.ps1 -Update)용: 아무것도 묻지 않고 지금 설정 그대로, 결과는 debug.log 한 줄 + 윈도우 알림
#   -Version 글  버전 글(get.ps1 이 넘김). 없으면 git 커밋(날짜 해시 — 놓을 파일을 커밋 없이 고쳤으면 끝에 「+수정」), 그것도 없으면 오늘 날짜
#   -Log 파일   하는 일을 그 파일에도 적음
#   -TestRoot 폴더   시험용: 쓰는 곳을 모두 그 폴더 아래로(레지스트리는 파일로), 위젯 끄기·켜기와 Claude 연결은 안 함.
#                    빈 값이나, 진짜 위치(사용자 폴더·드라이브 맨 위·진짜 %APPDATA%\ClTodo·시작 메뉴)를 가리키면 아무것도 안 하고 멈춤
#   -ClaudeSettings 파일   다른 settings.json 에 연결(시험·CLAUDE_CONFIG_DIR 용). 시험인데 진짜 ~\.claude(또는 CLAUDE_CONFIG_DIR)
#                          안(하위 폴더 포함)이나 진짜 ~\.claude.json 을 가리키면 아무것도 안 하고 멈춤
#   경로 인자(-TestRoot·-ClaudeSettings·-Log)의 상대 경로는 지금 PowerShell 위치(cd) 기준
# 놓는 곳
#   프로그램  %APPDATA%\ClTodo\bin\  (cltodo.pyw, todo.py, claude_hook.py, claude_setup.py, uninstall.ps1, get.ps1, version.txt, cltodo.ico)
#   데이터    %APPDATA%\ClTodo\todos.json  (없으면 위젯이 처음 켤 때 만듦)
#   바로 가기 시작 메뉴 「클투두」(다시 켜기·보이기) · 시작프로그램 「클투두」(로그인 때 켜기). 둘 다 지킴이(--keepalive)로 띄움
#   앱 목록   설정 > 앱 > 설치된 앱 「클투두」(제거 = bin\uninstall.ps1)
#   Claude    %USERPROFILE%\.claude\settings.json 의 hooks (백업 남김). Claude Code가 없으면 건너뜀
# 다시 실행하면 프로그램만 새것으로 바꾼다. 데이터·설정(자동 실행을 꺼 둔 것도)은 그대로.
# 순서: 새 파일을 bin.new 에 놓고 검사 → 물을 것은 미리 묻기 → 위젯 끄기 → 바꿔 넣기 → 무슨 일이 있어도 다시 켜기
#       → 제대로 안 켜지면(시작하다 죽기를 되풀이해도) 예전 파일로 되돌림
[CmdletBinding()]   # 모르는 옵션(오타)이면 아무것도 안 하고 멈춤 — 오타 난 -TestRoot 로 진짜 설치가 되지 않게
param(
    [switch]$NoClaude, [switch]$NoLaunch, [switch]$Yes, [switch]$No, [switch]$Update,
    [string]$Version,
    [ValidateNotNullOrEmpty()][string]$Log,
    [ValidateNotNullOrEmpty()][string]$TestRoot,
    [ValidateNotNullOrEmpty()][string]$ClaudeSettings
)
if ($ExecutionContext.SessionState.LanguageMode -ne "FullLanguage") {
    Write-Host "이 PC의 PowerShell 이 제한 모드(회사 보안 정책 등)라 설치할 수 없어요."
    exit 1
}
$ErrorActionPreference = "Stop"
$utf8 = New-Object Text.UTF8Encoding $false
$root = Split-Path -Parent $PSScriptRoot
$appId = "io.github.lie-0022.cltodo"   # 알림·시작 메뉴 바로 가기의 앱 ID
$logFile = $null    # -Log 를 푼 경로(못 쓰면 비움)
$support = $null
$stage = $null

function Say([string]$msg = "") {
    Write-Host $msg
    if ($logFile) { try { [IO.File]::AppendAllText($logFile, $msg + "`r`n", $utf8) } catch {} }
}

function Write-DebugLine([string]$msg) {
    # 위젯 debug.log 와 같은 자리·형식(꺼지고 켜진 까닭을 한곳에서 읽게)
    if (-not $support) { return }
    try {
        [void][IO.Directory]::CreateDirectory($support)
        $msg = $msg.Trim() -replace '\s*[\r\n]+\s*', " / "   # 기록 한 건은 한 줄로
        [IO.File]::AppendAllText((Join-Path $support "debug.log"), (Get-Date).ToString("MM-dd HH:mm:ss.fff") + " " + $msg + "`r`n", $utf8)
    } catch {}
}

function Show-Toast([string]$title, [string]$body) {
    # 메뉴 「업데이트」의 결과를 윈도우 알림으로(시작 메뉴 바로 가기의 앱 ID 로 뜸). 안 되면 그냥 넘어감
    if (-not $Update -or $TestRoot) { return }
    $body = $body.Trim() -replace '\s*[\r\n]+\s*', " "
    if ($body.Length -gt 200) { $body = $body.Substring(0, 200) + "…" }
    try {
        $null = [Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime]
        $null = [Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime]
        $x = New-Object Windows.Data.Xml.Dom.XmlDocument
        $x.LoadXml('<toast><visual><binding template="ToastGeneric"><text>' + [Security.SecurityElement]::Escape($title) +
            '</text><text>' + [Security.SecurityElement]::Escape($body) + '</text></binding></visual></toast>')
        [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($appId).Show([Windows.UI.Notifications.ToastNotification]::new($x))
    } catch {}
}

function Fail([string]$why) {
    Say $why
    if ($stage) { Remove-Item -LiteralPath $stage -Recurse -Force -ErrorAction SilentlyContinue }
    if ($Update) {
        Write-DebugLine "업데이트 실패: $why"
        Show-Toast "업데이트하지 못했어요" $why
    }
    exit 1
}

function Resolve-ArgPath([string]$p, [string]$what) {
    # 경로 인자를 절대 경로로. 상대 경로는 지금 PowerShell 위치(cd) 기준 — [IO.Path]::GetFullPath 는 cd 와 따로 노는
    # 프로세스 작업 폴더를 써서, 시험 폴더에서 「.」을 줘도 사용자 폴더가 될 수 있었다. 파일 시스템 경로만 받는다.
    # 멈출 때 문구는 uninstall.ps1·get.ps1 과 같은 모양(무엇을 못 풀었는지 + 「— 아무것도 안 바꿨어요.」)
    $prov = $null
    $drv = $null
    try {
        $full = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($p, [ref]$prov, [ref]$drv)
        if (-not $prov -or $prov.Name -ne "FileSystem") { throw "폴더·파일 경로가 아님" }
        return [IO.Path]::GetFullPath($full)
    } catch {
        Fail "$what 경로를 알 수 없어요($($_.Exception.Message)): $p — 아무것도 안 바꿨어요."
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
    # $p 가 $dir 자체이거나 그 아래(몇 단계든)인지. 비교 모양은 Test-SamePath 와 같다
    $x = Get-NormPath $p
    $y = Get-NormPath $dir
    if (-not $x -or -not $y) { return $false }
    [bool]([string]::Equals($x, $y, [StringComparison]::OrdinalIgnoreCase) -or $x.StartsWith($y + "\", [StringComparison]::OrdinalIgnoreCase))
}

# ---- 경로 인자 풀기 → 쓸 곳 정하기 → 진짜/시험 한 줄 → 시험인데 진짜 위치면 멈춤(여기까지 아무것도 안 바꿈)
if ($TestRoot) { $TestRoot = Resolve-ArgPath $TestRoot "-TestRoot" }
if ($ClaudeSettings) { $ClaudeSettings = Resolve-ArgPath $ClaudeSettings "-ClaudeSettings" }
if ($Log) { $logFile = Resolve-ArgPath $Log "-Log" }
if ($TestRoot) {
    $support = Join-Path $TestRoot "AppData\Roaming\ClTodo"
    $startupDir = Join-Path $TestRoot "Startup"
    $programsDir = Join-Path $TestRoot "Programs"
} else {
    $support = Join-Path $env:APPDATA "ClTodo"
    $startupDir = [Environment]::GetFolderPath("Startup")
    $programsDir = [Environment]::GetFolderPath("Programs")
}
$bin = Join-Path $support "bin"
$backup = Join-Path $support "bin.old"     # 바꿔 넣기 전 파일(새 것이 안 켜지면 되돌림)
$pyFile = Join-Path $bin "cltodo.pyw"
$lnkName = "클투두.lnk"
$desc = "클투두 — 떠 있는 할일 창"
$appKey = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\ClTodo"
$approvedKey = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\StartupFolder"
$psExe = Join-Path $env:SystemRoot "System32\WindowsPowerShell\v1.0\powershell.exe"
$settings = if ($ClaudeSettings) { $ClaudeSettings } else { Join-Path $env:USERPROFILE ".claude\settings.json" }
$mode = if ($TestRoot) {
    "시험: $TestRoot" + $(if ($ClaudeSettings) { " · Claude 설정 $settings" } else { " · Claude 연결은 안 건드림" })
} else {
    "진짜 설치: $support" + $(if ($ClaudeSettings) { " · Claude 설정 $settings" } else { "" })
}
Write-Host $mode
if ($TestRoot) {
    # 빈 값·상대 경로·%USERPROFILE% 같은 실수로 시험이 진짜 설치·진짜 Claude 설정을 건드리지 않게
    $bad = @()
    if (Test-SamePath $TestRoot ([IO.Path]::GetPathRoot($TestRoot))) { $bad += "드라이브 맨 위" }
    if ((Test-SamePath $TestRoot $env:USERPROFILE) -or (Test-SamePath $TestRoot ([Environment]::GetFolderPath("UserProfile")))) { $bad += "사용자 폴더" }
    if ((Test-SamePath $support ([IO.Path]::Combine("$env:APPDATA", "ClTodo"))) -or
        (Test-SamePath $support ([IO.Path]::Combine([Environment]::GetFolderPath("ApplicationData"), "ClTodo")))) { $bad += "진짜 %APPDATA%\ClTodo" }
    if ((Test-SamePath $startupDir ([Environment]::GetFolderPath("Startup"))) -or
        (Test-SamePath $programsDir ([Environment]::GetFolderPath("Programs")))) { $bad += "진짜 시작 메뉴" }
    if ($bad.Count) {
        $support = $null   # Fail 이 debug.log 에 「업데이트 실패」를 적지 않게(-Update 면 그 자리가 진짜 위치일 수 있음)
        Fail ("시험 폴더(-TestRoot)가 진짜 위치를 가리켜요(" + ($bad -join ", ") + "): $TestRoot — 아무것도 안 바꿨어요.")
    }
    if ($ClaudeSettings) {
        # 진짜 Claude 폴더 안이면 몇 단계 아래든 멈춘다. 바로 아래만 보면 ~\.claude\skills\cltodo\settings.json 같은 하위 폴더를
        # 줄 때 그 안에 훅·백업·스킬(settings 옆 skills\cltodo)을 썼다. Claude Code 전역 설정 파일 ~\.claude.json 도 진짜 파일
        $realHomes = @("$env:USERPROFILE", [Environment]::GetFolderPath("UserProfile"))
        $realClaude = @($realHomes | ForEach-Object { [IO.Path]::Combine($_, ".claude") })
        if ($env:CLAUDE_CONFIG_DIR) { $realClaude += $env:CLAUDE_CONFIG_DIR }
        foreach ($d in $realClaude) {
            if (Test-InsidePath $settings $d) {
                $support = $null   # 위와 같음: 멈출 때는 정말 아무것도 쓰지 않는다
                Fail "시험인데 -ClaudeSettings 가 진짜 Claude 설정 폴더($d) 안을 가리켜요: $settings — 아무것도 안 바꿨어요."
            }
        }
        foreach ($d in $realHomes) {
            if (Test-SamePath $settings ([IO.Path]::Combine($d, ".claude.json"))) {
                $support = $null
                Fail "시험인데 -ClaudeSettings 가 진짜 Claude 설정 파일을 가리켜요: $settings — 아무것도 안 바꿨어요."
            }
        }
    }
}
if ($logFile) {
    try {
        [void][IO.Directory]::CreateDirectory((Split-Path -Parent $logFile))
        [IO.File]::WriteAllText($logFile, (Get-Date).ToString("yyyy-MM-dd HH:mm:ss") + " install.ps1`r`n" + $mode + "`r`n", $utf8)
    } catch { $logFile = $null }
}
$stage = Join-Path $support "bin.new"      # 새 파일을 먼저 놓고 검사하는 곳

function Invoke-Native([string]$Exe, [string[]]$Arguments) {
    # 네이티브 명령 실행. PS 5.1 은 Stop 상태에서 stderr 를 오류로 바꿔 멈추므로 잠깐 Continue, 한글은 utf-8 로 받는다
    $oldPref = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    $envs = @{ PYTHONIOENCODING = "utf-8"; PYTHON_MANAGER_AUTOMATIC_INSTALL = "false" }   # 파이썬 설치 관리자가 몰래 내려받지 않게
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

function Test-Py([string]$Exe, [string[]]$Pre = @(), [switch]$Tk) {
    # 돌아가는 파이썬(3.9 이상, -Tk 면 tkinter 까지)이면 그 python.exe 경로. 스토어 가짜 python 은 여기서 걸러진다
    $c = "import sys; assert sys.version_info >= (3, 9)"
    if ($Tk) { $c += "; import tkinter; tkinter.Tcl()" }
    $r = Invoke-Native $Exe ($Pre + @("-c", "$c; print(sys.executable)"))
    if ($r.Code -ne 0) { return $null }
    $p = @($r.Out | Where-Object { "$_".Trim() }) | Select-Object -Last 1
    if ($p) { $p = "$p".Trim() }
    if ($p -and (Test-Path -LiteralPath $p)) { return $p }
    $null
}

function Get-RegPython {
    # 설치된 파이썬 목록(PEP 514 레지스트리): PATH 와 상관없고 방금 깐 것도 보인다. 3.9 이상, 공식·64비트·높은 버전부터
    $found = @()
    foreach ($h in "HKCU:\Software\Python", "HKLM:\Software\Python", "HKLM:\Software\WOW6432Node\Python") {
        foreach ($co in @(Get-ChildItem -LiteralPath $h -ErrorAction SilentlyContinue)) {
            if ($co.PSChildName -eq "PyLauncher") { continue }
            foreach ($k in @(Get-ChildItem -LiteralPath $co.PSPath -ErrorAction SilentlyContinue)) {
                if ($k.PSChildName -notmatch '^(\d+)\.(\d+)') { continue }
                $v = [version]("{0}.{1}" -f $matches[1], $matches[2])
                if ($v -lt [version]"3.9") { continue }
                $ip = Get-ItemProperty -LiteralPath (Join-Path $k.PSPath "InstallPath") -ErrorAction SilentlyContinue
                if (-not $ip) { continue }
                $exe = $ip.ExecutablePath
                if (-not $exe -and $ip.'(default)') { $exe = Join-Path $ip.'(default)' "python.exe" }
                if (-not $exe -or -not (Test-Path -LiteralPath $exe)) { continue }
                $rank = 0
                if ($co.PSChildName -ne "PythonCore") { $rank += 2 }
                if ($k.PSChildName -match '-32|t$') { $rank += 1 }
                $found += New-Object psobject -Property @{ Exe = $exe; Pyw = $ip.WindowedExecutablePath; Ver = $v; Rank = $rank }
            }
        }
    }
    $found | Sort-Object Rank, @{ Expression = "Ver"; Descending = $true }
}

function Find-Python {
    # 위젯용(tkinter 되는 python.exe + 창 없는 pythonw.exe)과 Claude 훅·명령에 쓸 이름을 함께 찾는다
    $pick = $null
    foreach ($c in @(Get-RegPython)) {
        if (Test-Py $c.Exe -Tk) { $pick = $c; break }
    }
    if (-not $pick) {
        foreach ($t in "py -3", "python", "python3") {
            $parts = @($t -split " ")
            if (-not (Get-Command $parts[0] -ErrorAction SilentlyContinue)) { continue }
            $p = Test-Py $parts[0] @($parts | Select-Object -Skip 1) -Tk
            if ($p) { $pick = New-Object psobject -Property @{ Exe = $p; Pyw = $null }; break }
        }
    }
    if (-not $pick) { return $null }
    $pyw = $pick.Pyw
    if (-not $pyw -or -not (Test-Path -LiteralPath $pyw)) { $pyw = Join-Path (Split-Path -Parent $pick.Exe) "pythonw.exe" }
    if (-not (Test-Path -LiteralPath $pyw)) { $pyw = $pick.Exe }
    # 훅·명령: py(파이썬을 올려도 그대로 됨) → python → 찾은 python.exe 절대 경로
    $hook = $pick.Exe
    if ((Get-Command py -ErrorAction SilentlyContinue) -and (Test-Py "py")) { $hook = "py" }
    elseif ((Get-Command python -ErrorAction SilentlyContinue) -and (Test-Py "python")) { $hook = "python" }
    New-Object psobject -Property @{ Exe = $pick.Exe; Pyw = $pyw; Hook = $hook }
}

function Test-CanAsk {
    # 터미널에서 직접 돌릴 때만 묻는다(맥 install.sh 의 -t 0 과 같게). 창 없이·입력 연결·-NonInteractive 면 묻지 않음
    if ($Update) { return $false }
    try { if (-not [Environment]::UserInteractive -or [Console]::IsInputRedirected) { return $false } } catch { return $false }
    foreach ($a in [Environment]::GetCommandLineArgs()) { if ($a -match '^[-/]noni') { return $false } }
    $true
}

function Ask([string]$q) { try { Read-Host $q } catch { $null } }

function Get-Answer($a) {
    # 맥 install.sh 와 같은 말: 빈칸(Enter)·y·yes·예·ㅇ = 예, n·no·아니오·ㄴ = 아니오, 그 밖은 답 없음
    if ($null -eq $a) { return $null }
    $a = "$a".Trim()
    if ($a -eq "" -or $a -match '^(y|yes|예|네|ㅇ)$') { return "y" }
    if ($a -match '^(n|no|아니오|아니요|ㄴ)$') { return "n" }
    $null
}

function Get-SourceVersion {
    # 버전 글 = "날짜 커밋"(git 저장소면 git, 아니면 오늘 날짜만).
    # 놓을 파일에 커밋 안 한 변경(또는 아직 커밋 안 한 새 파일)이 있으면 끝에 「+수정」 — 그 커밋과 내용이 달라서
    if ((Test-Path -LiteralPath (Join-Path $root ".git")) -and (Get-Command git -ErrorAction SilentlyContinue)) {
        $r = Invoke-Native "git" @("-C", $root, "log", "-1", "--format=%cs %h")
        $v = @($r.Out) | Select-Object -Last 1
        if ($r.Code -eq 0 -and "$v" -match '^\d{4}-\d\d-\d\d [0-9a-f]+$') {
            $s = Invoke-Native "git" (@("-C", $root, "status", "--porcelain", "--") + @($files.Values | ForEach-Object { $_ -replace '\\', '/' }))
            if ($s.Code -eq 0 -and @($s.Out | Where-Object { "$_" -match '^[ MADRCUT?!]{2} \S' }).Count) { $v = "$v+수정" }
            return "$v"
        }
    }
    Get-Date -Format "yyyy-MM-dd"
}

function Copy-Into([string]$from, [string]$to) {
    [void][IO.Directory]::CreateDirectory($to)
    foreach ($i in @(Get-ChildItem -LiteralPath $from -Force)) { Copy-Item -LiteralPath $i.FullName -Destination $to -Recurse -Force }
}

function Restore-Backup {
    # 예전 파일(bin.old)로 되돌린다. 덮어쓰기라 새 판에만 있는 파일은 남는다: version.txt 는 예전 판에 없었으면 지우고
    # (남으면 다음 설치의 「이전 → 새」가 틀림), uninstall.ps1·get.ps1·cltodo.ico 는 둔다(이번에 만든 앱 목록·바로 가기가 가리킴)
    Copy-Into $backup $bin
    $vf = Join-Path $bin "version.txt"
    if (-not (Test-Path -LiteralPath (Join-Path $backup "version.txt")) -and (Test-Path -LiteralPath $vf)) {
        Remove-Item -LiteralPath $vf -Force
    }
}

function Get-ScriptArg([string]$cmd) {
    # 명령줄에서 …cltodo.pyw 인자(따옴표 있든 없든)를 비교할 모양으로. 상대 경로처럼 어디인지 모르면 $null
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

function Stop-Widget {
    # 지킴이(--keepalive)를 먼저 꺼야 위젯을 끄자마자 다시 띄우지 않는다
    $ps = @(Get-WidgetProcess)
    if ($ps.Count) { Write-DebugLine "설치·업데이트로 끔(install.ps1)" }
    $ps | Sort-Object { $_.CommandLine -notlike "*--keepalive*" } |
        ForEach-Object { try { Stop-Process -Id $_.ProcessId -Force -ErrorAction Stop } catch {} }
}

function Test-Locked {
    # 위젯이 widget.lock 을 잡고 있으면 $true. 읽어 보기만 하므로 막 켜지는 위젯의 잠금과 엇갈리지 않는다
    $p = Join-Path $support "widget.lock"
    if (-not (Test-Path -LiteralPath $p)) { return $false }
    try { $fs = [IO.File]::Open($p, "Open", "Read", "ReadWrite, Delete") } catch { return $false }
    try { [void]$fs.Read((New-Object byte[] 1), 0, 1); $false } catch [IO.IOException] { $true } catch { $false } finally { $fs.Close() }
}

function Wait-Locked([bool]$want, [int]$sec) {
    $end = (Get-Date).AddSeconds($sec)
    while ((Get-Date) -lt $end) {
        if ((Test-Locked) -eq $want) { return $true }
        Start-Sleep -Milliseconds 300
    }
    (Test-Locked) -eq $want
}

function Get-LogMark {
    # debug.log 의 지금 길이(켠 뒤에 새로 붙는 줄만 보려고)
    try { [long](Get-Item -LiteralPath (Join-Path $support "debug.log") -ErrorAction Stop).Length } catch { [long]0 }
}

function Get-LogSince([long]$mark) {
    # debug.log 에서 mark 뒤에 붙은 글. 그사이 debug.log.1 로 넘어가 짧아졌으면 처음부터
    try {
        $fs = [IO.File]::Open((Join-Path $support "debug.log"), "Open", "Read", "ReadWrite, Delete")
        try {
            if ($fs.Length -lt $mark) { $mark = 0 }
            $n = [int][Math]::Min($fs.Length - $mark, 4MB)
            if ($n -le 0) { return "" }
            [void]$fs.Seek($mark, "Begin")
            $buf = New-Object byte[] $n
            $got = 0
            while ($got -lt $n) { $k = $fs.Read($buf, $got, $n - $got); if ($k -le 0) { break }; $got += $k }
            $utf8.GetString($buf, 0, $got)
        } finally { $fs.Close() }
    } catch { "" }
}

function Wait-Running([long]$mark) {
    # 켜졌는지: 30초 안에 위젯 잠금이 6초 넘게 끊김 없이 잡히고(250ms 마다 봄) 그동안 지킴이가 「비정상 종료」를 적지 않아야 한다.
    # 시작하다 죽는 판도 지킴이가 3초 뒤 다시 띄울 때마다 잠금을 잠깐씩 잡으므로 잠깐 잡힌 것만으로는 켜졌다고 보지 않는다.
    # 켜졌으면 $null, 아니면 까닭 한마디. 30초 때 잡혀 있으면 6초를 채울 때까지만 더 본다
    $sw = [Diagnostics.Stopwatch]::StartNew()
    $since = $null
    $ever = $false
    while ($true) {
        $t = $sw.Elapsed.TotalSeconds
        if ((Get-LogSince $mark) -match '지킴이: 위젯이 비정상 종료\(') { return "켜지자마자 꺼지기를 되풀이함" }
        if (Test-Locked) {
            $ever = $true
            if ($null -eq $since) { $since = $t }
            if ($t - $since -gt 6) { return $null }
        } else {
            $since = $null
        }
        if ($t -ge 30 -and ($null -eq $since -or $t -ge 37)) { break }
        Start-Sleep -Milliseconds 250
    }
    if ($ever) { "켜졌다가 곧 꺼짐" } else { "30초 안에 켜지지 않음" }
}

function Start-Widget {
    # Claude 앱(MSIX) 안에서 돌려도 위젯이 그 job 에 묶이지 않게 WMI 로 띄운다(Claude 업데이트 때 같이 꺼지던 원인)
    $line = '"' + $py.Pyw + '" "' + $pyFile + '" --keepalive'
    try {
        $r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -OperationTimeoutSec 30 `
            -Arguments @{ CommandLine = $line; CurrentDirectory = $bin }
        if ($r.ReturnValue -eq 0) { return }
        Say "  (WMI 로 못 띄움: 코드 $($r.ReturnValue) — 그냥 띄움)"
    } catch { Say "  (WMI 로 못 띄움: $($_.Exception.Message) — 그냥 띄움)" }
    try { Start-Process -FilePath $py.Pyw -ArgumentList ('"' + $pyFile + '" --keepalive') -WorkingDirectory $bin }
    catch { Say "  위젯을 띄우지 못했어요: $($_.Exception.Message)" }
}

function New-Icon([string]$src, [string]$ico) {
    # cltodo.pyw --make-icon: 아이콘만 쓰고 바로 끝나야 정상. 20초 안에 안 끝나면 그 프로세스만 끈다. 못 만들면 까닭을 돌려줌
    try {
        $psi = New-Object Diagnostics.ProcessStartInfo
        $psi.FileName = $py.Exe
        $psi.Arguments = '"' + $src + '" --make-icon "' + $ico + '"'
        $psi.UseShellExecute = $false
        $psi.CreateNoWindow = $true
        $psi.RedirectStandardOutput = $true
        $psi.RedirectStandardError = $true
        $psi.StandardErrorEncoding = $utf8
        $psi.EnvironmentVariables["PYTHONIOENCODING"] = "utf-8"
        if ($TestRoot) { $psi.EnvironmentVariables["CLTODO_HOME"] = $support }
        $p = [Diagnostics.Process]::Start($psi)
        [void]$p.StandardOutput.ReadToEndAsync()
        $err = $p.StandardError.ReadToEndAsync()
        if (-not $p.WaitForExit(20000)) {
            try { $p.Kill() } catch {}
            return "20초 안에 안 끝남"
        }
        if ($p.ExitCode -ne 0) { return ("코드 {0} {1}" -f $p.ExitCode, $err.Result).Trim() }
        if (-not (Test-Path -LiteralPath $ico)) { return "파일이 안 생김" }
        return $null
    } catch { return $_.Exception.Message }
}

function Show-LogTail {
    $f = Join-Path $support "debug.log"
    if (Test-Path -LiteralPath $f) { Get-Content -LiteralPath $f -Tail 15 -Encoding UTF8 | ForEach-Object { Say "    $_" } }
}

$linkCode = @'
using System;
using System.Runtime.InteropServices;
using System.Runtime.InteropServices.ComTypes;
using System.Text;
namespace ClTodoSetup {
    [ComImport, Guid("000214F9-0000-0000-C000-000000000046"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IShellLinkW {
        void GetPath([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder f, int cch, IntPtr fd, uint flags);
        void GetIDList(out IntPtr pidl);
        void SetIDList(IntPtr pidl);
        void GetDescription([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder s, int cch);
        void SetDescription([MarshalAs(UnmanagedType.LPWStr)] string s);
        void GetWorkingDirectory([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder s, int cch);
        void SetWorkingDirectory([MarshalAs(UnmanagedType.LPWStr)] string s);
        void GetArguments([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder s, int cch);
        void SetArguments([MarshalAs(UnmanagedType.LPWStr)] string s);
        void GetHotkey(out short k);
        void SetHotkey(short k);
        void GetShowCmd(out int c);
        void SetShowCmd(int c);
        void GetIconLocation([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder s, int cch, out int i);
        void SetIconLocation([MarshalAs(UnmanagedType.LPWStr)] string s, int i);
        void SetRelativePath([MarshalAs(UnmanagedType.LPWStr)] string s, uint r);
        void Resolve(IntPtr hwnd, uint flags);
        void SetPath([MarshalAs(UnmanagedType.LPWStr)] string s);
    }
    [ComImport, Guid("886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IPropertyStore {
        void GetCount(out uint n);
        void GetAt(uint i, out PropKey k);
        void GetValue(ref PropKey k, IntPtr v);
        void SetValue(ref PropKey k, ref PropVar v);
        void Commit();
    }
    [StructLayout(LayoutKind.Sequential, Pack = 4)]
    struct PropKey { public Guid fmtid; public uint pid; }
    [StructLayout(LayoutKind.Explicit, Size = 24)]
    struct PropVar { [FieldOffset(0)] public ushort vt; [FieldOffset(8)] public IntPtr p; }
    [ComImport, Guid("00021401-0000-0000-C000-000000000046")]
    class CShellLink { }
    public static class Link {
        public static void Save(string lnk, string target, string args, string dir, string desc, string icon, string appId) {
            IShellLinkW l = (IShellLinkW)new CShellLink();
            try {
                l.SetPath(target);
                l.SetArguments(args);
                l.SetWorkingDirectory(dir);
                l.SetDescription(desc);
                if (!String.IsNullOrEmpty(icon)) l.SetIconLocation(icon, 0);
                if (!String.IsNullOrEmpty(appId)) {
                    IPropertyStore ps = (IPropertyStore)l;
                    PropKey k = new PropKey();
                    k.fmtid = new Guid("9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3");   // System.AppUserModel.ID
                    k.pid = 5;
                    PropVar v = new PropVar();
                    v.vt = 31;   // VT_LPWSTR
                    v.p = Marshal.StringToCoTaskMemUni(appId);
                    try { ps.SetValue(ref k, ref v); ps.Commit(); }
                    finally { Marshal.FreeCoTaskMem(v.p); }
                }
                ((IPersistFile)l).Save(lnk, true);
            } finally { Marshal.ReleaseComObject(l); }
        }
    }
}
'@

function New-Link([string]$lnk, [string]$icon, [string]$id) {
    # 바로 가기는 유니코드 그대로(IShellLinkW). WScript.Shell 은 ANSI 를 거쳐 「—」·코드 페이지 밖 경로가 깨진다
    $arg = '"' + $pyFile + '" --keepalive'
    $dir = Split-Path -Parent $lnk
    [void][IO.Directory]::CreateDirectory($dir)
    $why = ""
    try {
        if (-not ("ClTodoSetup.Link" -as [type])) { Add-Type -TypeDefinition $linkCode -Language CSharp }
        [ClTodoSetup.Link]::Save($lnk, $py.Pyw, $arg, $bin, $desc, $icon, $id)
        return $true
    } catch { $why = $_.Exception.Message }
    $tmp = $null
    try {
        # C# 를 못 쓰면: WScript.Shell 로 ASCII 이름의 빈 바로 가기만 만들고 Shell.Application(유니코드)으로 채운다.
        # 임시 바로 가기(대상 explorer.exe)는 중간에 실패해도 finally 에서 지운다(시작프로그램에 남으면 로그인 때마다 탐색기가 열림)
        $tmpName = "cltodo-" + [guid]::NewGuid().ToString("N") + ".lnk"
        $tmp = Join-Path $dir $tmpName
        $w = (New-Object -ComObject WScript.Shell).CreateShortcut($tmp)
        $w.TargetPath = Join-Path $env:SystemRoot "explorer.exe"
        $w.Save()
        $l = (New-Object -ComObject Shell.Application).NameSpace($dir).ParseName($tmpName).GetLink
        $l.Path = $py.Pyw
        $l.Arguments = $arg
        $l.WorkingDirectory = $bin
        $l.Description = $desc
        if ($icon) { $l.SetIconLocation($icon, 0) }
        $l.Save()
        Move-Item -LiteralPath $tmp -Destination $lnk -Force
        return $true
    } catch {
        Say "  바로 가기를 못 만들었어요($lnk): $why / $($_.Exception.Message)"
        return $false
    } finally {
        if ($tmp -and (Test-Path -LiteralPath $tmp)) { Remove-Item -LiteralPath $tmp -Force -ErrorAction SilentlyContinue }
    }
}

function Set-AppEntry([string]$ver) {
    # 설정 > 앱 > 설치된 앱 의 「클투두」(이 사용자만, 관리자 권한 필요 없음). 시험이면 레지스트리 대신 파일
    $ico = Join-Path $bin "cltodo.ico"
    $size = 0
    try { $size = [int](((Get-ChildItem -LiteralPath $bin -Recurse -File | Measure-Object Length -Sum).Sum) / 1024) } catch {}
    $since = $null   # 처음 설치한 날은 업데이트해도 그대로
    if (-not $TestRoot) { $since = (Get-ItemProperty -LiteralPath $appKey -Name InstallDate -ErrorAction SilentlyContinue).InstallDate }
    if (-not $since) { $since = Get-Date -Format "yyyyMMdd" }
    $v = [ordered]@{
        DisplayName = "클투두"
        DisplayVersion = $ver
        Publisher = "lie-0022"
        DisplayIcon = $(if (Test-Path -LiteralPath $ico) { $ico } else { $py.Pyw + ",0" })
        InstallLocation = $bin
        UninstallString = '"' + $psExe + '" -NoProfile -ExecutionPolicy Bypass -File "' + (Join-Path $bin "uninstall.ps1") + '" -Pause'
        URLInfoAbout = "https://github.com/lie-0022/cltodo"
        InstallDate = "$since"
        NoModify = 1
        NoRepair = 1
        EstimatedSize = $size
    }
    if ($TestRoot) {
        [IO.File]::WriteAllText((Join-Path $TestRoot "registry-Uninstall-ClTodo.json"), ($v | ConvertTo-Json), $utf8)
        return
    }
    if (-not (Test-Path -LiteralPath $appKey)) { New-Item -Path $appKey | Out-Null }
    foreach ($k in $v.Keys) {
        $t = if ($v[$k] -is [int]) { "DWord" } else { "String" }
        New-ItemProperty -LiteralPath $appKey -Name $k -Value $v[$k] -PropertyType $t -Force | Out-Null
    }
}

function Test-StartupBlocked {
    # 작업 관리자 「시작 앱」에서 끄면 바로 가기는 그대로 두고 여기에 첫 바이트 홀수(03 = 꺼짐)를 적는다
    try {
        $b = (Get-ItemProperty -LiteralPath $approvedKey -Name $lnkName -ErrorAction Stop).$lnkName
        return ($b -and $b.Length -gt 0 -and ($b[0] % 2) -eq 1)
    } catch { return $false }
}

function Get-ClaudeState([string]$setupPy) {
    # Claude 쪽 지금 상태(claude_setup.py status --json):
    #   {"hooks":"on|off|partial","hooks_old_shape":참/거짓,"allow":"none|current|other"}. 클투두 훅·클투두 모양 허용 규칙만 센다
    # 못 읽으면(settings.json 이 깨짐 등) 까닭을 보여 주고 $null
    $a = @($setupPy, "status", "--json", "--todo", (Join-Path $bin "todo.py"), "--hook", (Join-Path $bin "claude_hook.py")) + $more
    $r = Invoke-Native $py.Exe $a
    $j = $null
    if ($r.Code -eq 0) {
        $line = @($r.Out | ForEach-Object { "$_".Trim() } | Where-Object { $_.StartsWith("{") }) | Select-Object -Last 1
        if ($line) { try { $j = $line | ConvertFrom-Json } catch { $j = $null } }
    }
    if (-not $j -or -not $j.hooks) {
        foreach ($l in @($r.Out | Where-Object { "$_".Trim() } | Select-Object -Last 3)) { Say "  $l" }
        Say "  Claude 설정 상태를 읽지 못했어요(코드 $($r.Code)) — 켜 둔 연결·허용 규칙은 그대로 둬요."
        return $null
    }
    $j
}

function Set-SetupAnswer([string]$answer) {
    # 처음 설정 답을 config.json 에 적는다. config.json 이 깨져 있으면 todo.py 는 덮어쓰지 않고(사본만 남김) 코드 1 → 까닭을 보여 줌
    $r = Invoke-Native $py.Exe @((Join-Path $bin "todo.py"), "setup", $answer)
    if ($r.Code -ne 0) {
        foreach ($l in @($r.Out | Where-Object { "$_".Trim() })) { Say "  $l" }
        Say "  처음 설정 답은 기록하지 못했어요 — config.json 을 고치면 다음 Claude 대화에서 다시 물어봐요."
    }
}

# ---- 0) 시작 전 확인(여기까지는 아무것도 바꾸지 않는다)
if (-not $TestRoot) {
    # 시험용 환경 변수(CLTODO_HOME·CLTODO_DATA 등)는 진짜 설치에서 무시: 남기면 끝 안내의 데이터 경로가 틀리고,
    # WMI 대신 Start-Process 로 켜면 위젯이 그 시험 데이터를 열고 지킴이도 job 밖으로 안 옮긴다
    $testVars = @(Get-ChildItem Env: | Where-Object { $_.Name -like "CLTODO_*" })
    if ($testVars.Count) {
        Say ("(시험용 환경 변수는 이번 설치에서 무시해요: " + (($testVars | ForEach-Object { "$($_.Name)=$($_.Value)" }) -join ", ") + ")")
        foreach ($v in $testVars) { Remove-Item -LiteralPath ("Env:\" + $v.Name) -ErrorAction SilentlyContinue }
    }
}
$files = [ordered]@{
    "cltodo.pyw" = "windows\cltodo.pyw"; "uninstall.ps1" = "windows\uninstall.ps1"; "get.ps1" = "windows\get.ps1"
    "todo.py" = "scripts\todo.py"; "claude_hook.py" = "scripts\claude_hook.py"; "claude_setup.py" = "scripts\claude_setup.py"
    "skill\SKILL.md" = "skill\SKILL.md"
}
$missing = @($files.Values | Where-Object { -not (Test-Path -LiteralPath (Join-Path $root $_)) })
if ($missing.Count) { Fail ("받은 폴더에 파일이 빠져 있어요(압축을 모두 풀었는지 확인해 주세요): " + ($missing -join ", ")) }
if (-not $TestRoot) {
    try {
        # UAC 가 켜진 PC에서 「관리자 권한으로 실행」한 창일 때만(탐색기는 보통 권한이라 위젯과 권한이 어긋남).
        # 기본 제공 Administrator 계정은 탐색기도 같은 권한이라 괜찮다
        $id = [Security.Principal.WindowsIdentity]::GetCurrent()
        $me = New-Object Security.Principal.WindowsPrincipal $id
        $pol = Get-ItemProperty -LiteralPath "HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System" -ErrorAction Stop
        $builtin = $id.User.Value -match '-500$' -and $pol.FilterAdministratorToken -ne 1
        if ($me.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator) -and $pol.EnableLUA -ne 0 -and -not $builtin) {
            Say "주의: 관리자 권한 창에서 설치하고 있어요. 위젯도 관리자 권한으로 떠서 알림 영역 아이콘 클릭이 막힐 수 있어요."
            Say "      되도록 일반 PowerShell 창에서 다시 실행해 주세요."
        }
    } catch {}
}

# ---- 1) 파이썬 찾기: tkinter 가 되는 것(위젯) + Claude 훅·명령에 쓸 이름
Say "파이썬 찾는 중…"
$py = Find-Python
if (-not $py -and (Test-CanAsk) -and (Get-Command winget -ErrorAction SilentlyContinue)) {
    Say "파이썬(3.9 이상, tkinter 포함)을 못 찾았어요."
    if ((Get-Answer (Ask "지금 파이썬을 설치할까요? winget 으로 몇 분 걸려요 [Y/n]")) -eq "y") {
        $oldPref = $ErrorActionPreference
        $ErrorActionPreference = "Continue"
        try { & winget install -e --id Python.Python.3.13 --scope user --source winget } catch { Say "  winget 실패: $($_.Exception.Message)" }
        finally { $ErrorActionPreference = $oldPref }
        # 이 창의 PATH 는 예전 그대로라 새로 읽는다(레지스트리 목록에는 바로 보임)
        $env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User")
        $py = Find-Python
    }
}
if (-not $py) {
    Fail "파이썬(3.9 이상, tkinter 포함)을 못 찾았어요. https://www.python.org/downloads/ 에서 깔고 이 설치를 다시 실행해 주세요."
}
Say "  위젯  $($py.Pyw)"
Say "  명령  $($py.Hook)"
if ($py.Pyw -eq $py.Exe) { Say "  (pythonw.exe 가 없어 위젯과 함께 검은 창이 뜰 수 있어요)" }

# ---- 2) 새 파일을 bin.new 에 놓고 검사(떠 있는 위젯은 아직 그대로)
$wasInstalled = Test-Path -LiteralPath $pyFile
$oldVer = $null
if (Test-Path -LiteralPath (Join-Path $bin "version.txt")) {
    $oldVer = "$(Get-Content -LiteralPath (Join-Path $bin 'version.txt') -TotalCount 1 -Encoding UTF8)".Trim()
}
if (-not $Version) { $Version = Get-SourceVersion }
try {
    if (Test-Path -LiteralPath $stage) { Remove-Item -LiteralPath $stage -Recurse -Force }
    [void][IO.Directory]::CreateDirectory((Join-Path $stage "skill"))
    foreach ($k in $files.Keys) { Copy-Item -LiteralPath (Join-Path $root $files[$k]) -Destination (Join-Path $stage $k) -Force }
    [IO.File]::WriteAllText((Join-Path $stage "version.txt"), $Version + "`r`n", $utf8)
} catch { Fail "새 파일을 놓지 못했어요: $($_.Exception.Message)" }
$chk = Invoke-Native $py.Exe (@("-c", "import sys; [compile(open(f, 'rb').read(), f, 'exec') for f in sys.argv[1:]]") +
    @("cltodo.pyw", "todo.py", "claude_hook.py", "claude_setup.py" | ForEach-Object { Join-Path $stage $_ }))
if ($chk.Code -ne 0) {
    foreach ($l in $chk.Out) { Say "  $l" }
    Fail ("새 파일 검사에서 오류가 났어요(아무것도 안 바꿨어요): " + (@($chk.Out | Where-Object { "$_".Trim() }) | Select-Object -Last 1))
}
# 바로 가기·앱 목록 아이콘: cltodo.pyw --make-icon(창 없이 .ico 만 쓰고 끝남).
# 그 옵션을 모르는 옛 파일은 위젯을 띄워 버리므로 옵션을 읽는 줄이 있을 때만 부른다
$newIco = Join-Path $stage "cltodo.ico"
if (Select-String -LiteralPath (Join-Path $stage "cltodo.pyw") -Pattern '--make-icon.*argv|argv.*--make-icon' -Quiet) {
    $why = New-Icon (Join-Path $stage "cltodo.pyw") $newIco
    if ($why) { Say "  아이콘을 못 만들었어요(바로 가기는 파이썬 아이콘으로): $why" }
}

# ---- 2-1) 물을 것은 위젯을 끄기 전에 다 묻고 답만 받아 둔다(답을 기다리는 동안 위젯이 꺼져 있지 않게 — 그 창을 닫아도 위젯은 그대로)
$startLnk = Join-Path $startupDir $lnkName
$makeStartup = -not ($wasInstalled -and -not (Test-Path -LiteralPath $startLnk))   # 설치돼 있는데 바로 가기가 없으면 사용자가 끈 것
$startupBlocked = $makeStartup -and -not $TestRoot -and (Test-StartupBlocked)
$reenable = $false
if ($startupBlocked -and (Test-CanAsk)) {
    $reenable = (Get-Answer (Ask "작업 관리자에서 「클투두」 자동 실행이 꺼져 있어요. 다시 켤까요? [Y/n]")) -eq "y"
}
$doClaude = -not $NoClaude
if ($doClaude -and $TestRoot -and -not $ClaudeSettings) {
    Say "  (시험) Claude 연결은 건너뜀"
    $doClaude = $false
}
if ($doClaude -and -not (Test-Path -LiteralPath (Split-Path -Parent $settings)) -and -not (Get-Command claude -ErrorAction SilentlyContinue)) {
    Say "  Claude Code가 없어서 Claude 연결은 건너뛰었어요(나중에 Claude Code를 깔면 이 설치를 다시 실행)."
    $doClaude = $false
}
$more = @()
$claude = $null
$state = $null
$ans = $null
$fixAllow = $false
if ($doClaude) {
    if (Select-String -LiteralPath (Join-Path $stage "claude_setup.py") -SimpleMatch -Pattern "--python" -Quiet) {
        # 훅 명령은 띄어쓰기 없는 한 낱말만 받는다(claude_setup.py). 띄어쓰기 든 경로는 8.3 짧은 이름으로, 그것도 안 되면 기본 이름(python)으로
        $name = $py.Hook
        if ($name -match '\s' -and (Test-Path -LiteralPath $name -PathType Leaf)) {
            try { $name = (New-Object -ComObject Scripting.FileSystemObject).GetFile($name).ShortPath } catch {}
        }
        $name = $name -replace '\\', '/'
        if ($name -match '^[\w./][\w.:/~-]*$') { $more += @("--python", $name) }
        else { $more += @("--python", "python"); Say "  파이썬 경로에 띄어쓰기가 있어 Claude 훅에는 「python」으로 넣어요. 할일이 안 들어가면 파이썬을 PATH 에 넣고(설치 때 Add to PATH) 다시 설치해 주세요." }
    }
    if ($ClaudeSettings) { $more += @("--settings", $settings) }
    # 지금 켜져 있는 클투두 훅·허용 규칙(업데이트는 켜져 있는 것만 새것으로, 허용 규칙은 모양이 다를 때만 맞춤)
    $claude = Get-ClaudeState (Join-Path $stage "claude_setup.py")
    # 처음 설정: 한 번만 묻는다. 물을 수 없으면 기록하지 않고 둔다 → 다음 Claude 대화에서 한 번 묻는다
    $st = Invoke-Native $py.Exe @((Join-Path $stage "todo.py"), "setup", "status")
    foreach ($l in $st.Out) { if ("$l".Trim() -match '^클투두: ') { Say "  $("$l".Trim())" } }   # config.json 을 못 읽음 등
    $state = @($st.Out) | ForEach-Object { "$_".Trim() } |
        Where-Object { $_ -match '^(pending|consented|declined|done)$' } | Select-Object -Last 1
    if (-not $state) { Say "  처음 설정 상태를 읽지 못했어요(todo.py setup status)." }
    if ($state -eq "pending") {
        if ($Yes) { $ans = "y" }
        elseif ($No) { $ans = "n" }
        elseif (Test-CanAsk) {
            Say ""
            Say "처음 설정을 할까요?"
            Say "  1) Claude가 todo.py 를 실행할 때 매번 허락을 묻지 않게 허용 규칙 추가"
            Say "  2) 다음 Claude 대화에서, 이미 적어 둔 할일(TODO.md, 메모의 체크박스)을 찾아 목록으로 보여 주고 고른 것만 가져오기"
            Say "  3) 할일에 프로젝트 이름 붙이기"
            $ans = Get-Answer (Ask "한 번에 진행할까요? [Y/n]")
        }
    } elseif ($state -match '^(consented|done)$' -and $claude -and $claude.allow -eq "other") {
        # 예전에 동의해서 넣은 허용 규칙이 지금 모양과 다를 때만(실행 이름이 바뀜 등) 맞춘다. 없거나(사용자가 지움) 같으면 그대로
        $fixAllow = $true
    }
}

# ---- 3) 위젯 끄기 → 바꿔 넣기 → 바로 가기·앱 목록·Claude. 여기부터는 무슨 일이 있어도 끝에서 다시 켠다
$launch = -not $NoLaunch -and -not $TestRoot
$stuck = $false
$swapped = $false
$failed = $null
$rollingBack = $false   # 되돌리기를 시작함(그러면 bin.old 는 지우지 않는다 — 되돌리기가 실패하면 그것이 유일한 예전 파일)
$rolledBack = $false    # 되돌리기를 마침
$allowFixed = $false
try {
    if ($launch) {
        Stop-Widget
        if (-not (Wait-Locked $false 6)) {
            $stuck = $true
            Say "떠 있는 위젯을 끄지 못했어요(관리자 권한으로 떠 있을 수 있어요). 파일만 바꾸고, 새 버전은 다음에 켤 때부터예요."
        }
    }
    if ($wasInstalled) {
        if (Test-Path -LiteralPath $backup) { Remove-Item -LiteralPath $backup -Recurse -Force }
        Copy-Item -LiteralPath $bin -Destination $backup -Recurse
    }
    try {
        Copy-Into $stage $bin
        $swapped = $true
    } catch {
        $why = "$($_.Exception.Message)".Trim()
        if (-not ($wasInstalled -and (Test-Path -LiteralPath $backup))) { Fail "파일을 바꿔 넣지 못했어요: $why" }
        $rollingBack = $true
        try { Restore-Backup; $rolledBack = $true } catch { $why2 = "$($_.Exception.Message)".Trim() }
        if ($rolledBack) { Fail "파일을 바꿔 넣지 못했어요(예전 파일로 되돌림): $why" }
        Fail "파일을 바꿔 넣지 못했고 예전 파일로 되돌리지도 못했어요: $why / $why2 — 예전 파일은 $backup 에 남겨 뒀어요."
    }

    # 바로 가기: 시작 메뉴(다시 켜기·보이기 — 떠 있을 때 누르면 앞으로 나옴) + 시작프로그램(로그인 때)
    $ico = Join-Path $bin "cltodo.ico"
    if (-not (Test-Path -LiteralPath $ico)) { $ico = "" }
    [void](New-Link (Join-Path $programsDir $lnkName) $ico $appId)
    if (-not $makeStartup) {
        Say "  로그인 때 자동 실행은 꺼 둔 그대로예요(위젯 메뉴에서 켬)."
    } else {
        [void](New-Link $startLnk $ico "")
        if ($startupBlocked) {
            if ($reenable) {
                Remove-ItemProperty -LiteralPath $approvedKey -Name $lnkName -ErrorAction SilentlyContinue   # 값이 없으면 켜짐
                Say "  자동 실행을 다시 켰어요."
            } else {
                Say "  작업 관리자에서 자동 실행이 꺼져 있어요(그대로 둠). 위젯 메뉴에서 다시 켤 수 있어요."
            }
        }
    }
    try { Set-AppEntry $Version } catch { Say "  앱 목록(설정 > 앱)에 넣지 못했어요: $($_.Exception.Message)" }

    # Claude 연결(물을 것은 2-1 에서 이미 물었다)
    if ($doClaude) {
        $setup = Join-Path $bin "claude_setup.py"
        $todo = Join-Path $bin "todo.py"
        $hooksOn = [bool]($claude -and ($claude.hooks -in @("on", "partial")))
        $skillOn = Test-Path -LiteralPath (Join-Path (Split-Path -Parent $settings) "skills\cltodo")
        # 업데이트(-Update)는 지금 켜져 있는 것만 새것으로 맞춘다(사용자가 꺼 둔 클투두 훅은 그대로)
        $steps = @()
        if (-not $Update -or $hooksOn) { $steps += , @("install", "--hook", (Join-Path $bin "claude_hook.py")) }
        if (-not $Update -or $skillOn) { $steps += , @("skill", "install", "--skill", (Join-Path $bin "skill")) }
        foreach ($s in $steps) {
            $r = Invoke-Native $py.Exe (@($setup) + $s + $more)
            foreach ($l in $r.Out) { Say "  $l" }
            if ($r.Code -ne 0) { Say "  Claude 연결 중 오류(코드 $($r.Code)) — 위젯은 그대로 써요." }
        }
        $allow = @($setup, "allow", "--todo", $todo) + $more
        if ($state -eq "pending") {
            if ($ans -eq "y") {
                $r = Invoke-Native $py.Exe $allow
                foreach ($l in $r.Out) { Say "  $l" }
                if ($r.Code -ne 0) { Say "  허용 규칙을 넣지 못했어요(코드 $($r.Code)) — Claude가 todo.py 를 쓸 때 한 번씩 물을 수 있어요." }
                Set-SetupAnswer "consented"
            } elseif ($ans -eq "n") {
                Set-SetupAnswer "declined"
            } else {
                Say "  처음 설정은 다음 Claude 대화에서 한 번 물어봐요."
            }
        } elseif ($fixAllow) {
            $r = Invoke-Native $py.Exe $allow
            $rules = @($r.Out | ForEach-Object { "$_".Trim() } | Where-Object { $_ -match '^(Bash|PowerShell)\(' })
            if ($r.Code -eq 0 -and $rules.Count) {
                $allowFixed = $true
                Say ("  허용 규칙을 지금 모양으로 맞췄어요(" + $rules[0] + $(if ($rules.Count -gt 1) { " 외 $($rules.Count - 1)개" } else { "" }) + ")")
            } elseif ($r.Code -ne 0) {
                foreach ($l in @($r.Out | Where-Object { "$_".Trim() })) { Say "  $l" }
                Say "  허용 규칙을 지금 모양으로 맞추지 못했어요(코드 $($r.Code)) — 예전 규칙은 그대로예요."
            }
        }
    }
} catch {
    $failed = "$($_.Exception.Message)".Trim()
    if (-not $failed) { $failed = "알 수 없는 오류" }
    Say "설치 중 문제가 생겼어요: $failed"
} finally {
    # 바꿔 넣었거나 예전 판이 있을 때만 켠다(처음 설치가 반쯤 놓인 채면 켜지 않음)
    if ($launch -and -not $stuck -and ($swapped -or $wasInstalled)) {
        try {
            $mark = Get-LogMark
            Start-Widget
            $notUp = Wait-Running $mark
            if (-not $notUp) {
                Say "위젯을 켰어요."
            } else {
                Say "위젯이 제대로 켜지지 않았어요($notUp). debug.log 마지막 줄:"
                Show-LogTail
                if ($swapped -and (Test-Path -LiteralPath $backup)) {
                    Say "예전 파일로 되돌리고 다시 켜요."
                    Stop-Widget
                    [void](Wait-Locked $false 6)
                    $rollingBack = $true
                    try {
                        Restore-Backup
                        $rolledBack = $true
                        try { Set-AppEntry $(if ($oldVer) { $oldVer } else { "이전 판" }) } catch {}
                    } catch {
                        $rb = "되돌리기 실패: $("$($_.Exception.Message)".Trim()) — 예전 파일은 $backup 에 남겨 뒀어요"
                        $failed = if ($failed) { "$failed / $rb" } else { $rb }
                        Say $rb
                    }
                    $mark = Get-LogMark
                    Start-Widget
                    if (-not (Wait-Running $mark)) { Say $(if ($rolledBack) { "예전 버전으로 다시 켰어요." } else { "위젯을 다시 켰어요." }) }
                    else { Say "그래도 안 켜졌어요. 시작 메뉴에서 「클투두」를 눌러 보세요." }
                }
            }
        } catch { Say "위젯을 다시 켜다 문제가 생겼어요: $($_.Exception.Message)" }
    }
    Remove-Item -LiteralPath $stage -Recurse -Force -ErrorAction SilentlyContinue
    if (-not $rollingBack) { Remove-Item -LiteralPath $backup -Recurse -Force -ErrorAction SilentlyContinue }
}

# ---- 4) 끝
$oldShown = if ($oldVer) { $oldVer } else { "이전 판" }
$shownVer = if ($rolledBack) { "$oldShown (새 버전 $Version 은 안 켜져서 되돌림)" }
    elseif ($rollingBack) { "$Version (안 켜져서 되돌리려 했지만 못 함)" }
    elseif ($oldVer -and $oldVer -ne $Version) { "$oldVer → $Version" }
    else { $Version }
$how = if ($Update) { "업데이트(메뉴)" } else { "설치(install.ps1)" }
Write-DebugLine ("{0}: 버전 {1}{2}" -f $how, $shownVer, $(if ($failed) { " — 문제: $failed" } else { "" }))
$allowNote = if ($allowFixed) { " · 허용 규칙을 지금 모양으로 맞췄어요" } else { "" }
if ($rolledBack) { Show-Toast "업데이트하지 못했어요" "새 버전이 켜지지 않아 예전 버전으로 되돌렸어요." }
elseif ($failed) { Show-Toast "업데이트를 다 끝내지 못했어요" $failed }
elseif ($stuck) { Show-Toast "업데이트했어요" ("버전 $Version — 위젯을 다시 켜면 새 버전이에요." + $allowNote) }
else { Show-Toast "업데이트했어요" ("버전 $Version" + $allowNote) }
if ($failed -or $rolledBack) { exit 1 }

$cmd = if ($py.Hook -match '\s') { "& `"$($py.Hook)`"" } else { $py.Hook }
$data = @((Invoke-Native $py.Exe @((Join-Path $bin "todo.py"), "path")).Out) | Select-Object -Last 1
if (-not $data) { $data = Join-Path $support "todos.json" }
Say ""
Say "설치 끝 (버전 $shownVer)"
Say "  프로그램  $bin"
Say "  데이터    $data"
Say "  다시 켜기 시작 메뉴 → 클투두 (숨겼을 때 다시 보이기도 이걸로)"
Say "  명령      $cmd `"$(Join-Path $bin 'todo.py')`" list"
if (-not $wasInstalled) {
    Say ""
    Say "처음이면:"
    Say "  1) 분류 만들기   $cmd `"$(Join-Path $bin 'todo.py')`" cats add 회사"
    Say "  2) Claude에게 '클투두에 이거 넣어 줘', '그거 끝냈어' 라고 말하면 알아서 반영해요(새 대화부터)"
    Say "  3) 알림 영역 아이콘은 작업 표시줄 오른쪽 ^ 안에 있을 수 있어요"
}
