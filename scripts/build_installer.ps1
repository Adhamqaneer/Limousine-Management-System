param(
    [string]$Compiler,
    [string]$WebViewBootstrapper
)

$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$tools = Join-Path $projectRoot '.local\installer-tools'
if (-not $Compiler) {
    $candidates = @(
        (Join-Path $tools 'Inno Setup 6.4.3\ISCC.exe'),
        'C:\Program Files\Inno Setup 7\ISCC.exe',
        'C:\Program Files (x86)\Inno Setup 6\ISCC.exe'
    )
    $Compiler = $candidates | Where-Object {
        Test-Path -LiteralPath $_ -PathType Leaf
    } | Select-Object -First 1
}
if (-not $Compiler) {
    throw 'Install Inno Setup or provide the path to ISCC.exe with -Compiler.'
}
if (-not $WebViewBootstrapper) {
    $WebViewBootstrapper = Join-Path $tools 'MicrosoftEdgeWebView2Setup.exe'
}
$bootstrapper = (Resolve-Path -LiteralPath $WebViewBootstrapper).Path
$signature = Get-AuthenticodeSignature -LiteralPath $bootstrapper
if (
    $signature.Status -ne 'Valid' -or
    $signature.SignerCertificate.Subject -notmatch '(?:^|, )CN=Microsoft Corporation(?:,|$)'
) {
    throw 'Provide the official signed Microsoft WebView2 Evergreen Bootstrapper.'
}

$dist = Join-Path $projectRoot 'dist'
$bundle = Join-Path $dist 'H SPACE'
$internal = Join-Path $bundle '_internal'
foreach ($folder in @($dist, $bundle, $internal)) {
    $item = Get-Item -LiteralPath $folder
    if (-not $item.PSIsContainer -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw 'Installer paths must be build directories inside the checkout.'
    }
}
$executable = Get-Item -LiteralPath (Join-Path $bundle 'H SPACE.exe')
if ($executable.PSIsContainer -or ($executable.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
    throw 'Run scripts/build_desktop.ps1 first.'
}
$output = Join-Path $dist 'H-SPACE-Setup.exe'
if (Test-Path -LiteralPath $output) {
    $entry = Get-Item -LiteralPath $output
    if ($entry.PSIsContainer -or ($entry.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw 'The setup executable path must be a regular build file.'
    }
}
$pending = [Collections.Generic.Stack[string]]::new()
$pending.Push($internal)
while ($pending.Count -gt 0) {
    $directory = $pending.Pop()
    foreach ($item in Get-ChildItem -LiteralPath $directory -Force) {
        if (
            ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -or
            $item.Name -match '^(\.env(?:\..*)?|desktop-settings\.json|active-data-profile\.txt|media|backups|postgres-data|postmaster\.pid|PG_VERSION|\.local|\.runtime)$|\.(dump|backup)$'
        ) {
            throw 'A private or redirected path was found in the bundle. Rebuild the desktop first.'
        }
        if ($item.PSIsContainer) {
            $pending.Push($item.FullName)
        }
    }
}

$script = Join-Path $projectRoot 'packaging\h-space.iss'
& $Compiler '/Q' ("/DWebViewBootstrapper=" + $bootstrapper) $script
exit $LASTEXITCODE
