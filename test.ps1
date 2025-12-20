#!/usr/bin/env pwsh
<#
.SYNOPSIS
    Kör lokala tester för Lunna Heat Pump integration

.DESCRIPTION
    Validerar syntax, struktur och grundläggande funktionalitet
    innan commit/push till GitHub

.PARAMETER Quick
    Kör bara snabba syntax-tester

.EXAMPLE
    .\test.ps1
    
.EXAMPLE
    .\test.ps1 -Quick
#>

param(
    [switch]$Quick
)

Write-Host "🧪 Lunna Heat Pump - Lokala tester" -ForegroundColor Cyan
Write-Host "=" * 50 -ForegroundColor Gray

# Kontrollera att vi är i rätt katalog
if (-not (Test-Path "custom_components\lunna_heat_pump\manifest.json")) {
    Write-Error "Fel: Kör scriptet från projektets rot-katalog"
    exit 1
}

# Snabba syntax-tester
Write-Host "`n🐍 Snabba syntax-tester..." -ForegroundColor Yellow

$pythonFiles = Get-ChildItem "custom_components\lunna_heat_pump\*.py"
$syntaxErrors = 0

foreach ($file in $pythonFiles) {
    try {
        # Använd Python direkt utan emojis för att undvika encoding-problem
        $escapedPath = $file.FullName -replace '\\', '/'
        $result = python -c "
import ast
import sys
try:
    with open('$escapedPath', 'r', encoding='utf-8') as f:
        ast.parse(f.read())
    print('OK: $($file.Name)')
except SyntaxError as e:
    print('ERROR: $($file.Name) - line ' + str(e.lineno) + ': ' + str(e.msg))
    sys.exit(1)
"
        if ($LASTEXITCODE -eq 0) {
            Write-Host "✅ $($file.Name): Syntax OK" -ForegroundColor Green
        } else {
            Write-Host "❌ $($file.Name): Syntax Error!" -ForegroundColor Red
            $syntaxErrors++
        }
    }
    catch {
        Write-Host "❌ $($file.Name): Error testing syntax" -ForegroundColor Red
        $syntaxErrors++
    }
}

# Manifest.json test
Write-Host "`n📄 Testar manifest.json..." -ForegroundColor Yellow
try {
    $manifest = Get-Content "custom_components\lunna_heat_pump\manifest.json" | ConvertFrom-Json
    Write-Host "✅ manifest.json: Valid JSON (version: $($manifest.version))" -ForegroundColor Green
}
catch {
    Write-Host "❌ manifest.json: Invalid JSON!" -ForegroundColor Red
    $syntaxErrors++
}

# Version consistency test
Write-Host "`n🔢 Testar versionskonsistens..." -ForegroundColor Yellow
try {
    $constContent = Get-Content "custom_components\lunna_heat_pump\const.py" -Raw
    $constVersion = [regex]::Match($constContent, 'VERSION = "([^"]+)"').Groups[1].Value
    
    $manifest = Get-Content "custom_components\lunna_heat_pump\manifest.json" | ConvertFrom-Json
    $manifestVersion = $manifest.version
    
    if ($constVersion -eq $manifestVersion) {
        Write-Host "✅ Versioner konsekventa: $constVersion" -ForegroundColor Green
    } else {
        Write-Host "❌ Version mismatch: const.py=$constVersion, manifest.json=$manifestVersion" -ForegroundColor Red
        $syntaxErrors++
    }
}
catch {
    Write-Host "❌ Version check error: $_" -ForegroundColor Red
    $syntaxErrors++
}

if (-not $Quick) {
    # Kör mer omfattande Python-tester
    Write-Host "`n🔍 Kör omfattande tester..." -ForegroundColor Yellow
    try {
        python tests\test_local.py
        $pythonTestResult = $LASTEXITCODE
    }
    catch {
        Write-Host "❌ Python test error: $_" -ForegroundColor Red
        $pythonTestResult = 1
    }
    
    if ($pythonTestResult -ne 0) {
        $syntaxErrors++
    }
}

# Sammanfattning
Write-Host "`n" + ("=" * 50) -ForegroundColor Gray

if ($syntaxErrors -eq 0) {
    Write-Host "🎉 Alla tester passerade!" -ForegroundColor Green
    Write-Host "✅ Redo för commit/push!" -ForegroundColor Green
    exit 0
} else {
    Write-Host "❌ $syntaxErrors fel upptäckta!" -ForegroundColor Red
    Write-Host "🔧 Fixa felen innan commit!" -ForegroundColor Yellow
    exit 1
}