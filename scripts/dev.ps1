param([switch]$ExternalDatabase, [switch]$Check)
$ErrorActionPreference = 'Stop'
Push-Location "$PSScriptRoot/.."
try {
    Write-Host '[NexusAI] Checking Windows prerequisites...'
    $python = Join-Path (Get-Location) '.venv/Scripts/python.exe'
    if (!(Test-Path -LiteralPath $python)) { throw 'Missing .venv Python. See Windows x64 setup in README.md.' }
    if (!(Get-Command node.exe -ErrorAction SilentlyContinue)) { throw 'Node.js is missing from PATH.' }
    if (!(Test-Path frontend/node_modules/next/dist/bin/next)) { throw 'Next.js missing. Run npm.cmd ci --prefix frontend.' }
    & $python --version
    if ($LASTEXITCODE) { throw "Cannot start .venv Python (exit $LASTEXITCODE)." }
    node.exe --version
    if ($LASTEXITCODE) { throw "Cannot start Node.js (exit $LASTEXITCODE)." }

    $listeners = netstat.exe -ano -p TCP
    foreach ($line in $listeners) {
        if ($line -match '^\s*TCP\s+(?:127\.0\.0\.1|0\.0\.0\.0|\[::\]):(3000|8000)\s+\S+\s+LISTENING\s+(\d+)') {
            $portNumber = $Matches[1]
            $ownerId = $Matches[2]
            $ownerName = (Get-Process -Id $ownerId -ErrorAction SilentlyContinue).ProcessName
            throw "Port $portNumber is already listening ($ownerName, PID $ownerId). Check for a running NexusAI instance. No processes were stopped."
        }
    }

    if (!$ExternalDatabase) {
        Write-Host '[PostgreSQL] Checking local cluster on 127.0.0.1:55438...'
        $pg = (Get-ChildItem .venv/pg -Recurse -Filter pg_ctl.exe | Select-Object -First 1).FullName
        if (!$pg) { throw 'Missing PostgreSQL binaries. See README.md or use -ExternalDatabase with a configured database.' }
        $running = $false
        if (Test-Path .local/postgres/postmaster.pid) {
            & $pg -D .local/postgres status | Out-Null
            $running = $LASTEXITCODE -eq 0
        }
        if (!$running) {
            powershell -NoProfile -ExecutionPolicy Bypass -File scripts/local_db.ps1 start
            if ($LASTEXITCODE) { throw "PostgreSQL failed to start (exit $LASTEXITCODE). Check port 55438 and .local/postgres/server.log." }
        }
        Write-Host '[PostgreSQL] Local cluster running.'
    }
    $options = @()
    if ($Check) { $options += '--check' }
    if ($ExternalDatabase) { $options += '--external' }
    Set-Location backend
    & $python -u ../scripts/dev.py @options
    $code = $LASTEXITCODE
    if ($code -eq 130) { Write-Host '[NexusAI] Launch interrupted.'; exit 130 }
    if ($code) { throw "NexusAI exited with code $code. See the last stage above and .local/dev.log." }
} catch {
    [Console]::Error.WriteLine("[NexusAI] " + $_.Exception.Message)
    exit 1
} finally {
    Pop-Location
}
