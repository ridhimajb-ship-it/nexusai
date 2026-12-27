param([ValidateSet('start','stop','restart')][string]$Action='start')
$ErrorActionPreference='Stop'
Set-Location "$PSScriptRoot/.."
$bin=(Get-ChildItem .venv/pg -Recurse -Filter initdb.exe | Select-Object -First 1).DirectoryName
$dir=Join-Path (Get-Location) '.local/postgres'
if (!(Test-Path $dir)) {
  if ((Test-Path .env) -or $Action -ne 'start') {throw 'Expected fresh local configuration'}
  New-Item -ItemType Directory -Force .local | Out-Null
  $pw=[guid]::NewGuid().ToString('N')
  $pw | Set-Content -Encoding ascii .local/db.pw
  & "$bin/initdb.exe" -D $dir -U nexus -A scram-sha-256 --pwfile=.local/db.pw -E UTF8 --locale=C
  if ($LASTEXITCODE) {throw 'initdb failed'}
  "DATABASE_URL=postgresql+asyncpg://nexus:$pw@127.0.0.1:55438/postgres","JWT_SECRET=$([guid]::NewGuid().ToString('N'))" | Set-Content -Encoding ascii .env
}
& "$bin/pg_ctl.exe" -D $dir -l "$dir/server.log" -o "-h 127.0.0.1 -p 55438" -w $Action
if ($LASTEXITCODE) {throw 'pg_ctl failed'}
