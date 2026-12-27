$ErrorActionPreference = 'Stop'
foreach ($tool in 'git','uv','python','node','npm.cmd','docker','psql','code.cmd') {
  if (Get-Command $tool -ErrorAction SilentlyContinue) { & $tool --version }
  else { Write-Output "$tool unavailable on PATH" }
}
$python = Join-Path $PSScriptRoot '..\.venv\Scripts\python.exe'
if (Test-Path $python) { & $python --version; if ($LASTEXITCODE) { exit 1 } }
if (Get-Command docker -ErrorAction SilentlyContinue) {
  docker compose version
  docker info --format "{{.ServerVersion}}"
}
Get-CimInstance Win32_OperatingSystem | Format-List Caption,TotalVisibleMemorySize
Get-PSDrive -Name (Get-Location).Drive.Name
