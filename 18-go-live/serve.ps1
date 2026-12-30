# Video 18: run the assistant as a service on one Windows computer (nothing to install). The Windows twin of serve.sh.
#   .\serve.ps1 start     makes orders.db and the index only if they are missing, starts the app in the background,
#                         starts it again if it stops on its own (a crash), and waits until /health says it is ready
#   .\serve.ps1 restart   stop, then start: the index (vectordb\), orders.db and traces\ stay on disk, nothing is rebuilt
#   .\serve.ps1 stop      stops it (and does not start it again)
#   .\serve.ps1 status    what /health says
# Settings: the same environment variables as app.py (PORT, LLM_*, ...). The key comes from the environment or from
# KEY_FILE (default .env, a file with lines like LLM_API_KEY=...), never from this script. HOST stays 127.0.0.1:
# only this computer can reach the app.
# Windows PowerShell 5.1 (built into Windows 10 and 11) or PowerShell 7. NOT YET TESTED ON WINDOWS.
param([string]$Command = "")

Set-Location -LiteralPath $PSScriptRoot
$PY = if ($env:PY) { $env:PY } else { ".venv\Scripts\python.exe" }
$PORT = if ($env:PORT) { $env:PORT } else { "8200" }
$DATA = if ($env:TRACE_DIR) { $env:TRACE_DIR } else { "traces" }
$KEY_FILE = if ($env:KEY_FILE) { $env:KEY_FILE } else { ".env" }
$RUN = Join-Path $DATA "run"
New-Item -ItemType Directory -Force -Path $RUN | Out-Null
$env:PORT = $PORT
$env:TRACE_DIR = $DATA
# Python on Windows reads and writes text files in the old Windows encoding unless UTF-8 mode is on; this
# folder's pages, traces and log are UTF-8 (docs.python.org, "Using Python on Windows", UTF-8 mode). serve.sh needs no line.
if (-not $env:PYTHONUTF8) { $env:PYTHONUTF8 = "1" }
$KEEPER_PID = Join-Path $RUN "keeper.pid"
$APP_PID = Join-Path $RUN "app.pid"
$STOPPING = Join-Path $RUN "stopping"
$LOG = Join-Path $DATA "app.log"

function Get-Health {
    # the text /health gives, or $null when the app isn't ready (503) or isn't there
    try { return (Invoke-WebRequest -UseBasicParsing -TimeoutSec 2 -Uri "http://127.0.0.1:$PORT/health").Content }
    catch { return $null }
}

function Test-Running {
    if (-not (Test-Path $KEEPER_PID)) { return $false }
    $id = "$(Get-Content $KEEPER_PID -Raw)".Trim()
    if (-not $id) { return $false }
    return [bool](Get-Process -Id $id -ErrorAction SilentlyContinue)
}

function Import-KeyFile {
    # lines NAME=value; a value in "double" or 'single' quotes loses them; lines starting with # are skipped.
    # Windows can't hold an empty variable: NAME= (nothing after =) removes NAME instead.
    if (-not (Test-Path $KEY_FILE)) { return }
    foreach ($line in Get-Content $KEY_FILE) {
        if ($line -match '^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)=(.*)$') {
            $name = $Matches[1]; $value = $Matches[2].Trim()
            if ($value -match '^"(.*)"$' -or $value -match "^'(.*)'$") { $value = $Matches[1] }
            [Environment]::SetEnvironmentVariable($name, $value, "Process")
        }
    }
}

function Invoke-Keeper {
    # the keeper: starts app.py, and when it stops without ".\serve.ps1 stop", starts it again after 2 s
    Import-KeyFile
    while ($true) {
        # cmd.exe appends the app's output and errors to app.log, like ">> app.log 2>&1" in serve.sh
        $line = "/d /s /c `"`"$PY`" -u app.py >> `"$LOG`" 2>&1`""
        $p = Start-Process -FilePath "cmd.exe" -ArgumentList $line -WindowStyle Hidden -PassThru -WorkingDirectory $PSScriptRoot
        $null = $p.Handle   # keeps the exit code readable after it stops
        Set-Content -Path $APP_PID -Value $p.Id
        $p.WaitForExit()
        $code = $p.ExitCode
        if (Test-Path $STOPPING) { break }
        Add-Content -Path $LOG -Value "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') app stopped (exit $code): starting it again in 2 s"
        Start-Sleep -Seconds 2
    }
}

function Start-App {
    if (Test-Running) { Write-Host "already running (keeper $((Get-Content $KEEPER_PID -Raw).Trim()))"; return 0 }
    if (-not (Test-Path $PY)) { Write-Host "no Python at $PY (make the virtual environment first, or set PY)"; return 1 }
    $clock = [Diagnostics.Stopwatch]::StartNew()
    if (-not (Test-Path "orders.db")) { & $PY orders.py | Out-Host; if ($LASTEXITCODE -ne 0) { return 1 } }
    if (-not (Test-Path "vectordb")) {
        Write-Host "no index yet: building it"
        & $PY ingest.py > (Join-Path $DATA "ingest.txt"); if ($LASTEXITCODE -ne 0) { return 1 }
        & $PY index.py | Out-Host; if ($LASTEXITCODE -ne 0) { return 1 }
    }
    Remove-Item -Force -ErrorAction SilentlyContinue $STOPPING
    $shell = (Get-Process -Id $PID).Path   # the same PowerShell that runs this script
    $keeper = Start-Process -FilePath $shell -WindowStyle Hidden -PassThru -ArgumentList @(
        "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", "`"$PSCommandPath`"", "keeper")
    Set-Content -Path $KEEPER_PID -Value $keeper.Id
    for ($i = 0; $i -lt 600; $i++) {
        $h = Get-Health
        if ($h) { Write-Host "ready after $([int]$clock.Elapsed.TotalSeconds) s: $h"; return 0 }
        if (-not (Test-Running)) { Write-Host "it stopped: see $LOG"; return 1 }
        Start-Sleep -Milliseconds 500
    }
    Write-Host "not ready after 300 s: see $LOG"; return 1
}

function Stop-App {
    if (-not (Test-Running)) { Write-Host "not running"; return 0 }
    New-Item -ItemType File -Force -Path $STOPPING | Out-Null
    if (Test-Path $APP_PID) {
        # /T: cmd.exe and the python.exe it started; /F: Windows has no polite stop for a program with no window
        & taskkill.exe /PID ((Get-Content $APP_PID -Raw).Trim()) /T /F 2>&1 | Out-Null
    }
    for ($i = 0; $i -lt 40; $i++) { if (-not (Test-Running)) { break }; Start-Sleep -Milliseconds 250 }
    if (Test-Running) { Stop-Process -Id ((Get-Content $KEEPER_PID -Raw).Trim()) -Force -ErrorAction SilentlyContinue }
    Remove-Item -Force -ErrorAction SilentlyContinue $KEEPER_PID, $APP_PID
    Write-Host "stopped"; return 0
}

switch ($Command) {
    "start"   { exit (Start-App) }
    "stop"    { exit (Stop-App) }
    "restart" { $null = Stop-App; exit (Start-App) }
    "status"  { $h = Get-Health; if ($h) { Write-Output $h; exit 0 } else { Write-Host "not ready"; exit 1 } }
    "keeper"  { Invoke-Keeper; exit 0 }
    default   { Write-Output "usage: .\serve.ps1 start|stop|restart|status"; exit 2 }
}
