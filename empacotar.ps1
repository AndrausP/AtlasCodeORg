# Monta o aplicativo em desktop\Atlas\Atlas.exe e cria o atalho na area de trabalho.
# Uso: .\empacotar.ps1   (feche o Atlas e sessoes do Claude Code que usem o atlas-mcp antes)
param([switch]$SemAtalho)

$ErrorActionPreference = "Stop"
$raiz = $PSScriptRoot
$python = Join-Path $raiz "backend\.venv\Scripts\python.exe"

if (-not (Test-Path $python)) { throw "Rode .\iniciar.ps1 uma vez para preparar o Python." }
& $python -m pip install --quiet -r (Join-Path $raiz "backend\requirements.txt") -r (Join-Path $raiz "backend\requirements-desktop.txt")
if ($LASTEXITCODE -ne 0) { throw "Falha ao instalar os pacotes Python." }

Push-Location (Join-Path $raiz "frontend")
try {
    if (-not (Test-Path "node_modules")) {
        npm ci --ignore-scripts
        if ($LASTEXITCODE -ne 0) { throw "Falha no npm ci." }
    }
    npm run build
    if ($LASTEXITCODE -ne 0) { throw "Falha ao compilar a interface." }
} finally { Pop-Location }

Push-Location (Join-Path $raiz "backend")
try {
    & $python -m PyInstaller atlas.spec --noconfirm --log-level WARN `
        --distpath (Join-Path $raiz "desktop") --workpath (Join-Path $raiz "desktop\build")
    if ($LASTEXITCODE -ne 0) { throw "Falha ao empacotar." }
} finally { Pop-Location }

$exe = Join-Path $raiz "desktop\Atlas\Atlas.exe"
if (-not $SemAtalho) {
    $atalho = (New-Object -ComObject WScript.Shell).CreateShortcut(
        (Join-Path ([Environment]::GetFolderPath("Desktop")) "Atlas.lnk"))
    $atalho.TargetPath = $exe
    $atalho.WorkingDirectory = Split-Path $exe
    $atalho.Save()
}
Write-Host "Pronto: $exe"
