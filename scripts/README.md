# Release Scripts

Detta är verktyg för att hantera versioner och releases för Lunna Heat Pump integration.

## Snabbstart

### Uppdatera version och skapa release

```powershell
# Testa först (dry run)
.\scripts\update-version.ps1 -Version "2.1.0" -DryRun

# Uppdatera version lokalt (utan tag)
.\scripts\update-version.ps1 -Version "2.1.0" -NoTag

# Uppdatera version och pusha till GitHub
.\scripts\update-version.ps1 -Version "2.1.0" -Push
```

## Workflow

### 1. Lokal utveckling
```powershell
# Gör dina ändringar
# ...

# Uppdatera version och committa
.\scripts\update-version.ps1 -Version "2.1.0" -Push
```

### 2. GitHub Release (automatisk)
När du pushar en tag (v2.1.0) så skapar GitHub Actions automatiskt:
- ✅ Release notes med changelog
- ✅ Validering av versionskonsistens
- ✅ Installationsinstruktioner

### 3. HACS upptäcker automatiskt
HACS upptäcker automatiskt nya releases och notifierar användare.

## Filstruktur

Scriptet uppdaterar version i:
- `custom_components/lunna_heat_pump/const.py` → `VERSION = "2.1.0"`
- `custom_components/lunna_heat_pump/manifest.json` → `"version": "2.1.0"`

## Versionsformat

Använd [Semantic Versioning](https://semver.org/):
- `X.Y.Z` format (t.ex., 2.1.0)
- **Major** (X): Breaking changes
- **Minor** (Y): Nya funktioner (bakåtkompatibla)
- **Patch** (Z): Bugfixar

### Exempel
- `2.0.0` → `2.0.1` (bugfix)
- `2.0.1` → `2.1.0` (ny funktion)
- `2.1.0` → `3.0.0` (breaking change)

## Felsökning

### "Not in a git repository"
Kör `git init` och skapa första commit:
```powershell
git init
git add .
git commit -m "Initial commit"
git branch -M main
git remote add origin https://github.com/MatsBerggren/Lunna-heat-pump.git
```

### "Git operation failed"
Kontrollera att du har:
- ✅ Git installerat
- ✅ Rätt remote konfigurerad
- ✅ Push-behörighet till repository

### Version redan finns
```powershell
# Kontrollera aktuell version
git tag -l
git log --oneline -5

# Välj nästa version
.\scripts\update-version.ps1 -Version "2.1.1"
```