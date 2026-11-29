param(
    [string]$PostgresBin,
    [string]$Profile
)

$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
. (Join-Path $PSScriptRoot 'desktop_tools.ps1')

if (-not $PostgresBin) {
    $PostgresBin = Find-DesktopPostgresBin -ProjectRoot $projectRoot
}
if (
    -not $PostgresBin -or
    -not (Test-Path -LiteralPath (Join-Path $PostgresBin 'initdb.exe'))
) {
    throw 'Provide the PostgreSQL bin directory with -PostgresBin.'
}
if (-not $Profile) {
    $Profile = Join-Path $projectRoot '.local\desktop-preview'
}

$pythonCandidates = @(
    (Join-Path $projectRoot '.runtime\desktop-python\python.exe'),
    (Join-Path $projectRoot '.venv\Scripts\python.exe')
)
$python = $pythonCandidates | Where-Object {
    Test-Path -LiteralPath $_
} | Select-Object -First 1
if (-not $python) {
    $python = (Get-Command python -ErrorAction Stop).Source
}

& $python (Join-Path $projectRoot 'desktop.py') --profile $Profile --postgres $PostgresBin
exit $LASTEXITCODE
