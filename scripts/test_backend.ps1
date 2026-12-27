param([switch]$LiveDemo,[switch]$Browser)
$ErrorActionPreference='Stop'
$bin=(Get-ChildItem .venv/pg -Recurse -Filter initdb.exe | Select-Object -First 1).DirectoryName
$dir=Join-Path (Resolve-Path .venv) ('test-'+[guid]::NewGuid())
$pw=[guid]::NewGuid().ToString('N')
$pw | Set-Content -Encoding ascii "$dir.pw"
& "$bin\initdb.exe" -D $dir -U nexus -A scram-sha-256 --pwfile="$dir.pw" -E UTF8 --locale=C
if ($LASTEXITCODE) {throw 'initdb failed'}
& "$bin\pg_ctl.exe" -D $dir -l "$dir/server.log" -o "-h 127.0.0.1 -p 55439" -w start
if ($LASTEXITCODE) {Get-Content "$dir/server.log"; throw 'startup failed'}
try {
$env:DATABASE_URL="postgresql+asyncpg://nexus:$pw@127.0.0.1:55439/postgres"
$env:JWT_SECRET=[guid]::NewGuid().ToString('N')
$env:QDRANT_PATH="$dir-vectors"
$env:NEXUS_TEST_DATABASE=$env:DATABASE_URL
Push-Location backend
..\.venv\Scripts\python.exe -m alembic upgrade head
if ($LASTEXITCODE) {throw 'migration failed'}
if ($Browser) {
  ..\.venv\Scripts\python.exe ../scripts/browser_test.py
} elseif ($LiveDemo) {
  $env:GEMINI_ENABLED="true"
  $env:NEXUS_LIVE_DEMO="1"
  ..\.venv\Scripts\python.exe -m pytest -q -s --tb=short tests/live_demo.py
} else {
  $env:GEMINI_ENABLED="false"
  $env:NEXUS_LIVE_DEMO="0"
  ..\.venv\Scripts\python.exe -m pytest -q -s --tb=short
}
if ($LASTEXITCODE) {throw 'tests failed'}
} finally {
Pop-Location
& "$bin\pg_ctl.exe" -D $dir -w stop
}
