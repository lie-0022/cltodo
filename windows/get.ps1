# ClTodo for Windows: one-line install and update, no git needed.
#   irm https://raw.githubusercontent.com/lie-0022/cltodo/main/windows/get.ps1 | iex
#   powershell -NoProfile -ExecutionPolicy Bypass -File "%APPDATA%\ClTodo\bin\get.ps1" -Update    (widget menu)
# Downloads the repository zip, unpacks it to %LOCALAPPDATA%\ClTodo\src and runs windows\install.ps1 from there.
#   -Update        from the widget menu: asks nothing, keeps current settings, result goes to debug.log (+ update.log)
#   -Branch name   another branch (default main)
#   -SourceZip f   test: use this local zip instead of downloading
#   -TestRoot dir  test: keep everything under this folder (passed on to install.ps1). Stops before doing anything when
#                  the value is empty or points at a real place (user folder, drive root, the real %APPDATA%\ClTodo or
#                  %LOCALAPPDATA%\ClTodo)
#   -NoClaude -NoLaunch -Yes -No   passed on to install.ps1
#   Relative paths (-SourceZip, -TestRoot) are taken from the current PowerShell location (cd).
# This file is ASCII only on purpose: "irm | iex" keeps a UTF-8 BOM as a character and then fails on the first line,
# and Windows PowerShell 5.1 reads a file without BOM in the ANSI code page, where Korean text can break the parser.
# Korean messages are therefore written as \uXXXX and decoded when shown.
# Everything runs inside one script block and the options are the parameters of a function in it: "irm | iex" then
# leaves no variables or functions behind in the user's session (and never overwrites ones with the same name),
# while -File passes its arguments on unchanged.
& {
function Invoke-ClTodoGet {
    [CmdletBinding()]   # an unknown option (a typo) stops before anything happens, instead of being ignored
    param(
        [switch]$Update, [switch]$NoClaude, [switch]$NoLaunch, [switch]$Yes, [switch]$No,
        [string]$Branch = "main",
        [ValidateNotNullOrEmpty()][string]$SourceZip,
        [ValidateNotNullOrEmpty()][string]$TestRoot
    )
    $ErrorActionPreference = "Stop"
    $ProgressPreference = "SilentlyContinue"
    $M = @{
        Get     = '\ud074\ud22c\ub450\ub97c \ubc1b\ub294 \uc911\u2026 {0}'
        GetFail = '\ubc1b\uae30 \uc2e4\ud328: {0}'
        Net     = '\uc778\ud130\ub137 \uc5f0\uacb0\uc744 \ud655\uc778\ud558\uace0 \ub2e4\uc2dc \ud574 \uc8fc\uc138\uc694.'
        Bad     = '\ubc1b\uc740 \ubb36\uc74c\uc774 \uc774\uc0c1\ud574\uc694({0} \uc5c6\uc74c).'
        Busy    = '\uc774\ubbf8 \uc124\uce58\u00b7\uc5c5\ub370\uc774\ud2b8 \uc911\uc774\uc5d0\uc694.'
        UpStart = '\uc5c5\ub370\uc774\ud2b8: \ubc1b\ub294 \uc911({0})'
        UpFail  = '\uc5c5\ub370\uc774\ud2b8 \uc2e4\ud328(\ubc1b\uae30): {0}'
        Fail    = '\uc124\uce58\ub97c \ub05d\ub0b4\uc9c0 \ubabb\ud588\uc5b4\uc694(\ucf54\ub4dc {0}). \uc704 \ub0b4\uc6a9\uc744 \ud655\uc778\ud574 \uc8fc\uc138\uc694.'
        Toast   = '\uc5c5\ub370\uc774\ud2b8\ud558\uc9c0 \ubabb\ud588\uc5b4\uc694'
        Old     = '\ubc1b\uc740 \ud310\uc774 \uc61b \ud310\uc774\ub77c {0} \uc744(\ub97c) \uc4f8 \uc218 \uc5c6\uc5b4\uc694(\uc544\ubb34\uac83\ub3c4 \uc548 \ubc14\uafe8\uc5b4\uc694).'
        Real    = '\uc9c4\uc9dc \uc124\uce58: {0}'
        Test    = '\uc2dc\ud5d8: {0}'
        Guard   = '\uc2dc\ud5d8 \ud3f4\ub354(-TestRoot)\uac00 \uc9c4\uc9dc \uc704\uce58\ub97c \uac00\ub9ac\ucf1c\uc694({0}): {1} \u2014 \uc544\ubb34\uac83\ub3c4 \uc548 \ubc14\uafe8\uc5b4\uc694.'
        Drive   = '\ub4dc\ub77c\uc774\ube0c \ub9e8 \uc704'
        Home    = '\uc0ac\uc6a9\uc790 \ud3f4\ub354'
        RealSup = '\uc9c4\uc9dc %APPDATA%\\ClTodo'
        RealLoc = '\uc9c4\uc9dc %LOCALAPPDATA%\\ClTodo'
        BadPath = '{0} \uacbd\ub85c\ub97c \uc54c \uc218 \uc5c6\uc5b4\uc694({1}): {2} \u2014 \uc544\ubb34\uac83\ub3c4 \uc548 \ubc14\uafe8\uc5b4\uc694.'
        NotFs   = '\ud3f4\ub354\u00b7\ud30c\uc77c \uacbd\ub85c\uac00 \uc544\ub2d8'
    }
    # Get: downloading {0}, GetFail: download failed, Net: check the connection,
    # Bad: the package looks wrong ({0} missing), Busy: an install or update is already running, UpStart/UpFail: debug.log lines,
    # Fail: install did not finish (code {0}), Toast: notification title, Old: the downloaded install.ps1 is too old for {0},
    # Real/Test: first line (real install into {0} / test under {0}), Guard: -TestRoot points at a real place ({0}: which ones),
    # Drive/Home/RealSup/RealLoc: those places, BadPath: cannot use the path given to option {0}, NotFs: not a file system path
    function T([string]$key) { [regex]::Unescape($M[$key]) }
    function Toast([string]$body) {
        # -Update only: show a failure as a Windows notification (app id of the Start menu shortcut); ignore any error
        if (-not $Update -or $TestRoot) { return }
        try {
            $null = [Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime]
            $null = [Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime]
            $x = New-Object Windows.Data.Xml.Dom.XmlDocument
            $x.LoadXml('<toast><visual><binding template="ToastGeneric"><text>' + [Security.SecurityElement]::Escape((T "Toast")) +
                '</text><text>' + [Security.SecurityElement]::Escape($body) + '</text></binding></visual></toast>')
            [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier("io.github.lie-0022.cltodo").Show(
                [Windows.UI.Notifications.ToastNotification]::new($x))
        } catch {}
    }
    $utf8 = New-Object Text.UTF8Encoding $false
    function Get-NormPath([string]$p) {
        # a path in the shape used to compare places (absolute, \, no trailing \); $null unless it starts with a drive or \\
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
    function Resolve-ArgPath([string]$p) {
        # relative to the current PowerShell location (cd); [IO.Path]::GetFullPath alone would use the process working
        # folder, which a PowerShell window does not move with cd. File system paths only
        $prov = $null
        $drv = $null
        $full = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($p, [ref]$prov, [ref]$drv)
        if (-not $prov -or $prov.Name -ne "FileSystem") { throw (T "NotFs") }
        [IO.Path]::GetFullPath($full)
    }

    # path options first, then one line saying where this goes, then (test only) refuse real places. Nothing written yet
    try { if ($TestRoot) { $TestRoot = Resolve-ArgPath $TestRoot } }
    catch { Write-Host ((T "BadPath") -f "-TestRoot", $_.Exception.Message, $TestRoot); return 1 }
    try { if ($SourceZip) { $SourceZip = Resolve-ArgPath $SourceZip } }
    catch { Write-Host ((T "BadPath") -f "-SourceZip", $_.Exception.Message, $SourceZip); return 1 }
    if ($TestRoot) {
        $local = Join-Path $TestRoot "LocalAppData\ClTodo"
        $support = Join-Path $TestRoot "AppData\Roaming\ClTodo"
        $tmpBase = Join-Path $TestRoot "Temp"
        Write-Host ((T "Test") -f $TestRoot)
        $bad = @()
        if (Test-SamePath $TestRoot ([IO.Path]::GetPathRoot($TestRoot))) { $bad += T "Drive" }
        if ((Test-SamePath $TestRoot $env:USERPROFILE) -or (Test-SamePath $TestRoot ([Environment]::GetFolderPath("UserProfile")))) { $bad += T "Home" }
        if ((Test-SamePath $support ([IO.Path]::Combine("$env:APPDATA", "ClTodo"))) -or
            (Test-SamePath $support ([IO.Path]::Combine([Environment]::GetFolderPath("ApplicationData"), "ClTodo")))) { $bad += T "RealSup" }
        if ((Test-SamePath $local ([IO.Path]::Combine("$env:LOCALAPPDATA", "ClTodo"))) -or
            (Test-SamePath $local ([IO.Path]::Combine([Environment]::GetFolderPath("LocalApplicationData"), "ClTodo")))) { $bad += T "RealLoc" }
        if ($bad.Count) { Write-Host ((T "Guard") -f ($bad -join ", "), $TestRoot); return 1 }
    } else {
        $local = Join-Path $env:LOCALAPPDATA "ClTodo"
        $support = Join-Path $env:APPDATA "ClTodo"
        $tmpBase = [IO.Path]::GetTempPath()
        Write-Host ((T "Real") -f $support)
    }
    function Note([string]$msg) {
        # one line in the widget's debug.log (same place and format), only for -Update
        if (-not $Update) { return }
        try {
            [void][IO.Directory]::CreateDirectory($support)
            [IO.File]::AppendAllText((Join-Path $support "debug.log"), (Get-Date).ToString("MM-dd HH:mm:ss.fff") + " " + $msg + "`r`n", $utf8)
        } catch {}
    }
    function Get-ZipVersion([string]$zip) {
        # "date commit" like install.ps1 makes from git: GitHub puts the commit id in the zip comment and the commit time on
        # every entry. The date is the commit time as a date on this PC's clock: read from the first entry's extended
        # timestamp (extra field 0x5455 "UT", seconds since 1970 UTC, written by git archive) in the central directory.
        # The entry's DOS time is only the fallback: it is the zip maker's local clock (UTC on GitHub), so a commit made
        # early in the morning here showed the day before. .NET Framework's ZipArchiveEntry does not expose extra fields,
        # so the bytes are read here
        try {
            $sha = $null
            $d = $null
            $fs = [IO.File]::OpenRead($zip)
            try {
                $n = [int][Math]::Min($fs.Length, 66000)
                [void]$fs.Seek(-$n, "End")
                $buf = New-Object byte[] $n
                $got = 0
                while ($got -lt $n) { $r = $fs.Read($buf, $got, $n - $got); if ($r -le 0) { break }; $got += $r }
                $cdAt = [long]-1
                for ($i = $n - 22; $i -ge 0; $i--) {
                    # end of central directory: PK 5 6 ... central directory offset at +16, comment length at +20, comment
                    if ($buf[$i] -eq 0x50 -and $buf[$i + 1] -eq 0x4B -and $buf[$i + 2] -eq 5 -and $buf[$i + 3] -eq 6) {
                        $len = [Math]::Min([int][BitConverter]::ToUInt16($buf, $i + 20), $n - $i - 22)
                        $sha = [Text.Encoding]::ASCII.GetString($buf, $i + 22, $len)
                        $cdAt = [long][BitConverter]::ToUInt32($buf, $i + 16)
                        break
                    }
                }
                if ($sha -notmatch '^[0-9a-f]{40}$') { return $null }
                # first central directory entry: PK 1 2, name length at +28, extra length at +30, name from +46, then the extra
                # fields (id, size, data). In the central directory the UT field holds the flags byte and the modification time
                if ($cdAt -ge 0 -and $cdAt -lt [uint32]::MaxValue -and $cdAt + 46 -le $fs.Length) {
                    [void]$fs.Seek($cdAt, "Begin")
                    $h = New-Object byte[] 46
                    $got = 0
                    while ($got -lt 46) { $r = $fs.Read($h, $got, 46 - $got); if ($r -le 0) { break }; $got += $r }
                    if ($got -eq 46 -and $h[0] -eq 0x50 -and $h[1] -eq 0x4B -and $h[2] -eq 1 -and $h[3] -eq 2) {
                        $nl = [int][BitConverter]::ToUInt16($h, 28)
                        $xl = [int][BitConverter]::ToUInt16($h, 30)
                        $x = New-Object byte[] ($nl + $xl)
                        $got = 0
                        while ($got -lt $x.Length) { $r = $fs.Read($x, $got, $x.Length - $got); if ($r -le 0) { break }; $got += $r }
                        $p = $nl
                        while ($p + 4 -le $got) {
                            $id = [int][BitConverter]::ToUInt16($x, $p)
                            $sz = [int][BitConverter]::ToUInt16($x, $p + 2)
                            if ($id -eq 0x5455 -and $sz -ge 5 -and $p + 9 -le $got -and ($x[$p + 4] -band 1)) {
                                $t = [BitConverter]::ToInt32($x, $p + 5)
                                $d = [DateTimeOffset]::FromUnixTimeSeconds([long]$t).ToLocalTime().DateTime
                                break
                            }
                            $p += 4 + $sz
                        }
                    }
                }
            } finally { $fs.Close() }
            if ($null -eq $d) {
                $z = [IO.Compression.ZipFile]::OpenRead($zip)
                try { $d = $z.Entries[0].LastWriteTime.DateTime } finally { $z.Dispose() }
            }
            return ($d.ToString("yyyy-MM-dd", [Globalization.CultureInfo]::InvariantCulture) + " " + $sha.Substring(0, 7))
        } catch { return $null }
    }

    try { [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12 } catch {}
    # the widget menu may start us inside bin; let go of it so install.ps1 can replace files there
    try {
        if ([Environment]::CurrentDirectory.StartsWith($support, [StringComparison]::OrdinalIgnoreCase)) {
            [void][IO.Directory]::CreateDirectory($tmpBase)
            [Environment]::CurrentDirectory = $tmpBase
        }
    } catch {}
    $canAsk = $false
    try { $canAsk = -not $Update -and [Environment]::UserInteractive -and -not [Console]::IsInputRedirected } catch {}
    foreach ($x in [Environment]::GetCommandLineArgs()) { if ($x -match '^[-/]noni') { $canAsk = $false } }

    # only one get.ps1 at a time (two clicks on the menu)
    [void][IO.Directory]::CreateDirectory($local)
    try { $lock = [IO.File]::Open((Join-Path $local "get.lock"), "OpenOrCreate", "ReadWrite", "None") }
    catch { Write-Host (T "Busy"); Note (T "Busy"); Toast (T "Busy"); return 1 }
    $tmp = Join-Path $tmpBase ("cltodo-get-" + [guid]::NewGuid().ToString("N"))
    $new = $null
    try {
        # leftovers of an earlier run that stopped half way
        Get-ChildItem -LiteralPath $local -Directory -Filter "src.new-*" -ErrorAction SilentlyContinue |
            ForEach-Object { Remove-Item -LiteralPath $_.FullName -Recurse -Force -ErrorAction SilentlyContinue }
        [void][IO.Directory]::CreateDirectory($tmp)
        $zip = Join-Path $tmp "cltodo.zip"
        $url = "https://github.com/lie-0022/cltodo/archive/refs/heads/$Branch.zip"
        $from = $url
        if ($SourceZip) { $from = $SourceZip }
        Write-Host ((T "Get") -f $from)
        Note ((T "UpStart") -f $from)
        try {
            if ($SourceZip) {
                Copy-Item -LiteralPath $from -Destination $zip
            } else {
                $wc = New-Object Net.WebClient
                $wc.Headers["User-Agent"] = "cltodo-get"
                if ($wc.Proxy) { $wc.Proxy.Credentials = [Net.CredentialCache]::DefaultNetworkCredentials }
                $wc.DownloadFile($url, $zip)
            }
            Add-Type -AssemblyName System.IO.Compression.FileSystem
            $new = Join-Path $local ("src.new-" + [guid]::NewGuid().ToString("N").Substring(0, 8))
            [IO.Compression.ZipFile]::ExtractToDirectory($zip, $new)
        } catch {
            Write-Host ((T "GetFail") -f $_.Exception.Message)
            Write-Host (T "Net")
            Note ((T "UpFail") -f $_.Exception.Message)
            Toast (T "Net")
            return 1
        }
        # GitHub zips hold one top folder (cltodo-main); a zip of the repo files themselves also works
        $srcRoot = $null
        if (Test-Path -LiteralPath (Join-Path $new "windows\install.ps1")) { $srcRoot = $new }
        else {
            $top = @(Get-ChildItem -LiteralPath $new -Directory | Where-Object { Test-Path -LiteralPath (Join-Path $_.FullName "windows\install.ps1") })
            if ($top.Count) { $srcRoot = $top[0].FullName }
        }
        if (-not $srcRoot) {
            Write-Host ((T "Bad") -f "windows\install.ps1")
            Note ((T "UpFail") -f ((T "Bad") -f "windows\install.ps1"))
            Toast ((T "Bad") -f "windows\install.ps1")
            return 1
        }
        $ver = Get-ZipVersion $zip
        if (-not $ver -and -not $SourceZip) {
            try {
                $c = Invoke-RestMethod -UseBasicParsing -Headers @{ "User-Agent" = "cltodo-get" } -Uri "https://api.github.com/repos/lie-0022/cltodo/commits/$Branch"
                $ver = "{0:yyyy-MM-dd} {1}" -f ([datetime]$c.commit.committer.date), $c.sha.Substring(0, 7)
            } catch {}
        }
        # keep the unpacked code in %LOCALAPPDATA%\ClTodo\src (replaced every time)
        $src = Join-Path $local "src"
        if (Test-Path -LiteralPath $src) { Remove-Item -LiteralPath $src -Recurse -Force -ErrorAction SilentlyContinue }
        if (-not (Test-Path -LiteralPath $src)) {
            Move-Item -LiteralPath $srcRoot -Destination $src
            $srcRoot = $src
        }
        # pass only what this install.ps1 knows (an older one stops on an unknown option);
        # -Update and -TestRoot are never dropped: an old installer would ask questions or touch the real profile
        $inst = Join-Path $srcRoot "windows\install.ps1"
        $known = @()
        try {
            $pb = [System.Management.Automation.Language.Parser]::ParseFile($inst, [ref]$null, [ref]$null).ParamBlock
            if ($pb) { $known = @($pb.Parameters | ForEach-Object { $_.Name.VariablePath.UserPath }) }
        } catch {}
        $must = @()
        if ($Update) { $must += "Update" }
        if ($TestRoot) { $must += "TestRoot" }
        foreach ($n in $must) {
            if ($known -notcontains $n) {
                $why = (T "Old") -f "-$n"
                Write-Host $why
                Note ((T "UpFail") -f $why)
                Toast $why
                return 1
            }
        }
        $ps = Join-Path $env:SystemRoot "System32\WindowsPowerShell\v1.0\powershell.exe"
        $a = @("-NoProfile", "-ExecutionPolicy", "Bypass")
        if (-not $canAsk) { $a += "-NonInteractive" }
        $a += @("-File", $inst)
        if ($ver -and $known -contains "Version") { $a += @("-Version", $ver) }
        if ($Update) { $a += "-Update" }
        if ($Update -and $known -contains "Log") { $a += @("-Log", (Join-Path $support "update.log")) }
        if ($NoClaude -and $known -contains "NoClaude") { $a += "-NoClaude" }
        if ($NoLaunch -and $known -contains "NoLaunch") { $a += "-NoLaunch" }
        if ($Yes -and $known -contains "Yes") { $a += "-Yes" }
        if ($No -and $known -contains "No") { $a += "-No" }
        if ($TestRoot) { $a += @("-TestRoot", $TestRoot.TrimEnd("\")) }
        # same console, not a pipe: install.ps1 talks to the user directly (questions, winget progress).
        # Process.WaitForExit waits for install.ps1 only (Start-Process -Wait would also wait for the widget it starts)
        $line = ($a | ForEach-Object { if ($_ -match '[\s"]') { '"' + ($_ -replace '"', '\"') + '"' } else { $_ } }) -join " "
        $psi = New-Object Diagnostics.ProcessStartInfo $ps, $line
        $psi.UseShellExecute = $false
        $p = [Diagnostics.Process]::Start($psi)
        $p.WaitForExit()
        $code = $p.ExitCode
        if ($code -ne 0) { Write-Host ((T "Fail") -f $code) }
        return $code
    } catch {
        Write-Host ((T "GetFail") -f $_.Exception.Message)
        Note ((T "UpFail") -f $_.Exception.Message)
        Toast $_.Exception.Message
        return 1
    } finally {
        Remove-Item -LiteralPath $tmp -Recurse -Force -ErrorAction SilentlyContinue
        if ($new -and (Test-Path -LiteralPath $new)) { Remove-Item -LiteralPath $new -Recurse -Force -ErrorAction SilentlyContinue }
        $lock.Close()
    }
}
$rc = $null
try { $rc = @(Invoke-ClTodoGet @args)[-1] } catch { Write-Host $_.Exception.Message }   # also a wrong option (empty -TestRoot ...)
if ($null -eq $rc) { $rc = 1 }
if ({}.File) { exit $rc }   # run with -File: exit code for the caller. Never under "irm | iex" (exit would close the window)
} @args
