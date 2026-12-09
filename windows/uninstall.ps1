# 클투두 지우기 (윈도우). 할일 데이터(todos.json)·config.json 은 남긴다. -All 이면 같이 지움.
param([switch]$All)
$support = Join-Path $env:APPDATA "ClTodo"
$bin = Join-Path $support "bin"
Get-CimInstance Win32_Process -Filter "Name like 'python%'" |
    Where-Object { $_.CommandLine -like "*cltodo.pyw*" } |
    Sort-Object { $_.CommandLine -notlike "*--keepalive*" } |   # 지킴이 먼저(위젯을 다시 띄우지 않게)
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
Remove-Item (Join-Path ([Environment]::GetFolderPath("Startup")) "클투두.lnk") -ErrorAction SilentlyContinue
$setup = Join-Path $bin "claude_setup.py"
if (Test-Path $setup) { python $setup uninstall; python $setup disallow; python $setup skill uninstall }
if ($All) {
    Remove-Item $support -Recurse -Force -ErrorAction SilentlyContinue
    Write-Host "지웠어요(데이터 포함)"
} else {
    foreach ($p in @($bin, (Join-Path $support "claude"), (Join-Path $support "widget.lock"), (Join-Path $support "ui.json"))) {
        Remove-Item $p -Recurse -Force -ErrorAction SilentlyContinue
    }
    Write-Host "지웠어요. 할일 데이터는 남겨 뒀어요: $support"
}
