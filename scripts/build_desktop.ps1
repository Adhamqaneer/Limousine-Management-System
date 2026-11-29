param(
    [string]$PostgresBin,
    [string]$Python
)

$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
. (Join-Path $PSScriptRoot 'desktop_tools.ps1')

if (-not $PostgresBin) {
    $PostgresBin = Find-DesktopPostgresBin -ProjectRoot $projectRoot
}
if (-not $PostgresBin) {
    throw 'Provide the PostgreSQL Windows binary distribution with -PostgresBin.'
}

if (-not $Python) {
    $candidates = @(
        (Join-Path $projectRoot '.venv\Scripts\python.exe'),
        (Join-Path $projectRoot '.runtime\desktop-python\python.exe')
    )
    $Python = $candidates | Where-Object {
        Test-Path -LiteralPath $_ -PathType Leaf
    } | Select-Object -First 1
}
if (-not $Python) {
    $Python = (Get-Command python -ErrorAction Stop).Source
}

$spec = Join-Path $projectRoot 'packaging\h-space.spec'
$dist = Join-Path $projectRoot 'dist'
$work = Join-Path $projectRoot '.local\pyinstaller-build'
$outputPaths = @(
    (Join-Path $projectRoot '.local'),
    $work,
    (Join-Path $work 'h-space'),
    $dist,
    (Join-Path $dist 'H SPACE')
)
foreach ($outputPath in $outputPaths) {
    if (Test-Path -LiteralPath $outputPath) {
        $entry = Get-Item -LiteralPath $outputPath -Force
        if (
            -not $entry.PSIsContainer -or
            $entry.FullName -ne $outputPath -or
            ($entry.Attributes -band [IO.FileAttributes]::ReparsePoint)
        ) {
            throw 'Build output must be in the project and must not be a redirected directory.'
        }
    }
}
$postgres = (Resolve-Path -LiteralPath $PostgresBin).Path
$arguments = @(
    '-m', 'PyInstaller',
    '--noconfirm',
    '--distpath', $dist,
    '--workpath', $work,
    $spec,
    '--',
    '--postgres-bin', $postgres
)
& $Python @arguments
exit $LASTEXITCODE
