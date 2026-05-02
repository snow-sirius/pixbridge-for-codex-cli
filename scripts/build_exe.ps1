param(
    [switch]$OneFile = $true
)

$ErrorActionPreference = "Stop"

$ProjectRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
$EntryPoint = Join-Path $ProjectRoot "main.py"

$PyInstallerArgs = @(
    "--noconfirm",
    "--clean",
    "--windowed",
    "--name", "ClipOrb",
    "--paths", $ProjectRoot,
    $EntryPoint
)

if ($OneFile) {
    $PyInstallerArgs += "--onefile"
}

python -m PyInstaller @PyInstallerArgs

