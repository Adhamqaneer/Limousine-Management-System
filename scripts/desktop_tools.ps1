function Find-DesktopPostgresBin {
    param([string]$ProjectRoot)

    $candidates = @(
        (Join-Path $ProjectRoot '.runtime\desktop-vendor\postgresql\pgsql\bin'),
        'C:\Program Files\PostgreSQL\18\bin'
    )
    $candidates | Where-Object {
        Test-Path -LiteralPath (Join-Path $_ 'initdb.exe') -PathType Leaf
    } | Select-Object -First 1
}
