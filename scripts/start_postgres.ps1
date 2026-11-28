# Starts the portable PostgreSQL in .tools\ and makes sure it really ANSWERS (an open port is not enough).
# - Started with its own hidden console, so Ctrl+C or closing the backend window cannot kill it.
# - A hung server from this data folder (port open, no answer) is stopped and started again; PostgreSQL
#   recovers its data from the write-ahead log.
# Exit code 0 = ready.
$root = Split-Path -Parent $PSScriptRoot
$bin = Join-Path $root '.tools\pgsql\bin'
$data = Join-Path $root '.tools\pgdata'
$log = Join-Path $root '.tools\pg.log'

function Test-Ready { & (Join-Path $bin 'pg_isready.exe') -h 127.0.0.1 -p 5432 -t 5 | Out-Null; return $LASTEXITCODE -eq 0 }
function Wait-Ready([int]$seconds) {
    $until = (Get-Date).AddSeconds($seconds)
    do { if (Test-Ready) { return $true }; Start-Sleep -Seconds 1 } while ((Get-Date) -lt $until)
    return $false
}

if (Test-Ready) { exit 0 }

# Processes of THIS project's PostgreSQL only (matched by the full path of the executable).
# Matched on the command line too: orphaned child processes often report an empty ExecutablePath.
function Get-OwnServer {
    $exe = (Join-Path $bin 'postgres.exe').Replace('\', '/').ToLowerInvariant()
    Get-CimInstance Win32_Process -Filter "Name='postgres.exe'" | Where-Object {
        ("$($_.ExecutablePath) $($_.CommandLine)").Replace('\', '/').ToLowerInvariant().Contains($exe)
    }
}

if (Get-OwnServer) {
    if (Wait-Ready 15) { exit 0 }   # still starting up or recovering
    # Hung, or an orphaned child still holds the port after the main process died.
    Write-Host '[!] PostgreSQL is running but not answering - restarting it...'
    Get-OwnServer | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    Start-Sleep -Seconds 3
}

Write-Host '[*] Starting portable PostgreSQL...'
$arguments = '-D "{0}" -l "{1}" start' -f $data, $log
Start-Process -FilePath (Join-Path $bin 'pg_ctl.exe') -ArgumentList $arguments -WindowStyle Hidden
if (Wait-Ready 60) { exit 0 }
Write-Host "[ERROR] PostgreSQL did not become ready. See $log"
exit 1
