# Lokala Tester för Lunna Heat Pump

Detta test-system hjälper dig att validera koden lokalt innan commit/push för att undvika fel i Home Assistant.

## Snabbstart

```powershell
# Kör snabba tester (rekommenderat innan varje commit)
.\test.ps1 -Quick

# Kör alla tester (mer omfattande)
.\test.ps1

# Kör Python test-suite
python tests\test_local.py
```

## Vad testas?

### Snabba tester (`-Quick`)
✅ **Python syntax** - Validerar all Python-kod  
✅ **JSON struktur** - Kontrollerar manifest.json  
✅ **Version konsistens** - Matchar const.py och manifest.json  
⚡ **< 10 sekunder** - Perfekt för pre-commit

### Omfattande tester (default)
✅ Alla snabba tester  
✅ **Filstruktur** - Kontrollerar att alla filer finns  
✅ **Import validering** - Testar grundläggande imports  
✅ **Manifest innehåll** - Validerar alla required fields  
⏱️ **~30 sekunder** - Kör innan push

## Automatisk Pre-commit Hook

Pre-commit hooken körs automatiskt vid `git commit` och förhindrar commits med fel:

```bash
git commit -m "fix something"
🔍 Kör pre-commit tester...
❌ Pre-commit tester misslyckades!
🔧 Fixa felen och försök igen.
```

**Skippa hook** (ej rekommenderat):
```bash
git commit --no-verify -m "emergency fix"
```

## Workflow

### 1. Utveckling
```powershell
# Gör dina ändringar
# ...

# Testa lokalt
.\test.ps1 -Quick

# Om OK, committa
git add .
git commit -m "your changes"  # Pre-commit hook körs automatiskt
```

### 2. Före större releases
```powershell
# Kör alla tester
.\test.ps1

# Uppdatera version
.\scripts\update-version.ps1 -Version "X.Y.Z" -Push
```

## Test-resultat förklaring

### ✅ Framgångsrik körning
```
🎉 Alla tester passerade!
✅ Redo för commit/push!
```

### ❌ Fel upptäckta
```
❌ 2 fel upptäckta!
🔧 Fixa felen innan commit!
```

**Vanliga fel:**
- **Syntax Error**: Python syntax-fel som måste fixas
- **Version mismatch**: const.py och manifest.json har olika versioner  
- **Missing files**: Nödvändiga filer saknas
- **Invalid JSON**: manifest.json har fel format

## Fördelar

✅ **Snabb feedback** - Upptäck fel inom sekunder  
✅ **Undvik GitHub errors** - Inga fler iterativa fixes  
✅ **Automatisk validering** - Pre-commit hook förhindrar dåliga commits  
✅ **Spara tid** - Ingen väntan på GitHub Actions  
✅ **Lokal utveckling** - Jobba offline

## Anpassning

Editera `test.ps1` eller `tests\test_local.py` för att lägga till fler tester:

```python
# I test_local.py - lägg till ny test-funktion
def test_custom_validation():
    # Din custom validering här
    return True

# Lägg till i main():
test_results.append(test_custom_validation())
```

Nu kan du utveckla med trygghet! 🚀