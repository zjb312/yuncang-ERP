$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    $env:Path += ";$env:LOCALAPPDATA\Programs\DockerDesktop\resources\bin;$env:ProgramFiles\Docker\Docker\resources\bin"
}
docker info --format '{{.ServerVersion}}'
if ($LASTEXITCODE) { throw 'Start Docker Desktop first.' }
foreach ($name in 'python','node','nginx') {
    $archive = Join-Path $PSScriptRoot ".local\$name.tar"
    if (Test-Path $archive) {
        docker load -i $archive
        if ($LASTEXITCODE) { throw "Cannot load $archive" }
    }
}
docker compose build
if ($LASTEXITCODE) { throw 'Build failed.' }
$listener = Get-NetTCPConnection -LocalPort 8080 -State Listen -ErrorAction SilentlyContinue
foreach ($connection in $listener) {
    $process = Get-CimInstance Win32_Process -Filter "ProcessId=$($connection.OwningProcess)"
    if ($process.CommandLine.Contains("$PSScriptRoot\backend\.venv\Scripts\python.exe") -and $process.CommandLine -match 'preview\.py"?$') {
        Stop-Process -Id $process.ProcessId
    }
}
docker compose up -d --wait
if ($LASTEXITCODE) { throw 'Deployment failed.' }
Invoke-RestMethod http://127.0.0.1:8080/api/health

