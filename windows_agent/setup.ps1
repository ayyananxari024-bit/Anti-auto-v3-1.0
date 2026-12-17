# Portable setup script for Windows 10/11
$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ScriptDir

Write-Host "[1/4] Checking Python 3.11+..."
$PyVersion = python --version 2>&1
Write-Host "  Found: $PyVersion"

if (-Not (Test-Path ".venv")) {
    Write-Host "[2/4] Creating isolated .venv..."
    python -m venv .venv
} else {
    Write-Host "[2/4] Using existing .venv..."
}

Write-Host "[3/4] Installing minimal dependencies..."
& .\.venv\Scripts\python.exe -m pip install --upgrade pip -q
& .\.venv\Scripts\pip.exe install -r requirements.txt -q

if (-Not (Test-Path "sandbox")) {
    New-Item -ItemType Directory -Path "sandbox" | Out-Null
}

Write-Host "[4/4] Setup complete! Run verification with:"
Write-Host "  .\.venv\Scripts\python.exe step1_verify.py"
