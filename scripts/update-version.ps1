#!/usr/bin/env pwsh
<#
.SYNOPSIS
    Update version across all files and create a new release

.DESCRIPTION
    This script updates version information in const.py and manifest.json,
    commits the changes, creates a git tag, and optionally pushes to GitHub.

.PARAMETER Version
    The new version number (e.g., "2.1.0")

.PARAMETER CreateTag
    Create a git tag for the release (default: true)

.PARAMETER Push
    Push changes and tags to origin (default: false)

.PARAMETER DryRun
    Show what would be done without making changes (default: false)

.EXAMPLE
    .\scripts\update-version.ps1 -Version "2.1.0" -Push
    
.EXAMPLE
    .\scripts\update-version.ps1 -Version "2.1.0" -DryRun
#>

param(
    [Parameter(Mandatory=$true)]
    [string]$Version,
    
    [bool]$CreateTag = $true,
    [bool]$Push = $false,
    [bool]$DryRun = $false
)

# Validate version format
if (-not ($Version -match '^\d+\.\d+\.\d+$')) {
    Write-Error "Version must be in format X.Y.Z (e.g., 2.1.0)"
    exit 1
}

$RootPath = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$ConstPath = Join-Path $RootPath "custom_components\lunna_heat_pump\const.py"
$ManifestPath = Join-Path $RootPath "custom_components\lunna_heat_pump\manifest.json"

Write-Host "🔍 Updating Lunna Heat Pump to version $Version" -ForegroundColor Cyan

# Verify files exist
if (-not (Test-Path $ConstPath)) {
    Write-Error "const.py not found at: $ConstPath"
    exit 1
}

if (-not (Test-Path $ManifestPath)) {
    Write-Error "manifest.json not found at: $ManifestPath"
    exit 1
}

# Get current version
$CurrentConstContent = Get-Content $ConstPath -Raw
if ($CurrentConstContent -match 'VERSION = "([^"]+)"') {
    $CurrentVersion = $Matches[1]
    Write-Host "📋 Current version: $CurrentVersion" -ForegroundColor Yellow
} else {
    Write-Error "Could not find current version in const.py"
    exit 1
}

if ($Version -eq $CurrentVersion) {
    Write-Warning "Version $Version is already current. Nothing to do."
    exit 0
}

if ($DryRun) {
    Write-Host "🔍 DRY RUN - No changes will be made" -ForegroundColor Magenta
    Write-Host "Would update version from $CurrentVersion to $Version"
    Write-Host "Would update: $ConstPath"
    Write-Host "Would update: $ManifestPath"
    if ($CreateTag) {
        Write-Host "Would create git tag: v$Version"
    }
    if ($Push) {
        Write-Host "Would push to origin"
    }
    exit 0
}

# Update const.py
Write-Host "📝 Updating const.py..." -ForegroundColor Green
$NewConstContent = $CurrentConstContent -replace 'VERSION = "[^"]+"', "VERSION = `"$Version`""
Set-Content -Path $ConstPath -Value $NewConstContent -NoNewline

# Update manifest.json
Write-Host "📝 Updating manifest.json..." -ForegroundColor Green
$ManifestContent = Get-Content $ManifestPath -Raw | ConvertFrom-Json
$ManifestContent.version = $Version
$ManifestContent | ConvertTo-Json -Depth 10 | Set-Content -Path $ManifestPath

# Verify changes
Write-Host "✅ Version updated in:" -ForegroundColor Green
Write-Host "  - const.py: VERSION = `"$Version`""
Write-Host "  - manifest.json: `"version`": `"$Version`""

# Git operations
try {
    # Check if we're in a git repository
    git status 2>$null
    if ($LASTEXITCODE -ne 0) {
        Write-Warning "Not in a git repository. Skipping git operations."
        exit 0
    }

    # Stage changes
    Write-Host "📦 Staging changes..." -ForegroundColor Cyan
    git add $ConstPath $ManifestPath
    
    # Commit
    Write-Host "💾 Committing version update..." -ForegroundColor Cyan
    git commit -m "chore: bump version to $Version"
    
    if ($CreateTag) {
        # Create tag
        Write-Host "🏷️  Creating tag v$Version..." -ForegroundColor Cyan
        git tag -a "v$Version" -m "Release v$Version"
    }
    
    if ($Push) {
        # Push changes and tags
        Write-Host "🚀 Pushing to origin..." -ForegroundColor Cyan
        git push origin main
        if ($CreateTag) {
            git push origin "v$Version"
        }
        Write-Host "✅ Release v$Version pushed to GitHub!" -ForegroundColor Green
    } else {
        Write-Host "💡 To push changes run: git push origin main" -ForegroundColor Yellow
        if ($CreateTag) {
            Write-Host "💡 To push tag run: git push origin v$Version" -ForegroundColor Yellow
        }
    }
    
} catch {
    Write-Error "Git operation failed: $_"
    exit 1
}

Write-Host ""
Write-Host "🎉 Version update complete!" -ForegroundColor Green
Write-Host "📋 Summary:" -ForegroundColor Cyan
Write-Host "  - Version: $CurrentVersion → $Version" 
Write-Host "  - Files updated: const.py, manifest.json"
if ($CreateTag) {
    Write-Host "  - Git tag created: v$Version"
}
Write-Host ""
Write-Host "💡 Next steps for HACS release:"
Write-Host "  1. Create GitHub release from tag v$Version"
Write-Host "  2. Add release notes describing changes"
Write-Host "  3. HACS will automatically detect the new release"