param(
    [switch]$OneFile = $true
)

$ErrorActionPreference = "Stop"

$ProjectRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
$EntryPoint = Join-Path $ProjectRoot "main.py"
$LogoPng = Join-Path $ProjectRoot "img\\logo.png"
$LogoIco = Join-Path $ProjectRoot "img\\logo.ico"

if (-not (Test-Path $LogoPng)) {
    throw "Missing icon source: $LogoPng"
}

@'
from pathlib import Path
from PIL import Image

png_path = Path(r"__LOGO_PNG__")
ico_path = Path(r"__LOGO_ICO__")

image = Image.open(png_path).convert("RGBA")
sizes = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
image.save(ico_path, format="ICO", sizes=sizes)
print(f"generated {ico_path}")
'@.Replace("__LOGO_PNG__", $LogoPng).Replace("__LOGO_ICO__", $LogoIco) | python -

$PyInstallerArgs = @(
    "--noconfirm",
    "--clean",
    "--windowed",
    "--name", "PixBridge",
    "--paths", $ProjectRoot,
    "--icon", $LogoIco,
    "--add-data", "$LogoPng;img",
    $EntryPoint
)

if ($OneFile) {
    $PyInstallerArgs += "--onefile"
}

python -m PyInstaller @PyInstallerArgs
