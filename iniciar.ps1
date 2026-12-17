# Sobe o Atlas em http://127.0.0.1:8777. Na primeira vez instala o que falta.
# Uso: .\iniciar.ps1            (abre o navegador)
#      .\iniciar.ps1 -Refazer   (recompila a interface)
param([switch]$Refazer, [switch]$SemNavegador)

$ErrorActionPreference = "Stop"
$raiz = $PSScriptRoot
$python = Join-Path $raiz "backend\.venv\Scripts\python.exe"

if (-not (Test-Path $python)) {
    Write-Host "Preparando o Python (so na primeira vez)..."
    python -m venv (Join-Path $raiz "backend\.venv")
    & $python -m pip install --quiet -r (Join-Path $raiz "backend\requirements.txt")
    if ($LASTEXITCODE -ne 0) { throw "Falha ao instalar os pacotes Python." }
}

$interface = Join-Path $raiz "frontend"
if ($Refazer -or -not (Test-Path (Join-Path $interface "dist\index.html"))) {
    Write-Host "Montando a interface..."
    Push-Location $interface
    try {
        if (-not (Test-Path "node_modules")) {
            npm ci --ignore-scripts
            if ($LASTEXITCODE -ne 0) { throw "Falha no npm ci." }
        }
        npm run build
        if ($LASTEXITCODE -ne 0) { throw "Falha ao compilar a interface." }
    } finally { Pop-Location }
}

$endereco = "http://127.0.0.1:8777"
if (-not $SemNavegador) { Start-Process $endereco }
Write-Host "Atlas em $endereco  (Ctrl+C para parar)"
Push-Location (Join-Path $raiz "backend")
try { & $python -m uvicorn atlas.api:app --host 127.0.0.1 --port 8777 --log-level warning }
finally { Pop-Location }
