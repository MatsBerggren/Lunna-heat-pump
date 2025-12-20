#!/usr/bin/env python3
"""
Lokala tester för Lunna Heat Pump integration
Validerar syntax, imports och grundläggande funktionalitet
"""
import ast
import sys
import os
import importlib.util
from pathlib import Path

def test_syntax(file_path):
    """Testa Python syntax för en fil"""
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
        ast.parse(content)
        print(f"✅ {file_path.name}: Syntax OK")
        return True
    except SyntaxError as e:
        print(f"❌ {file_path.name}: Syntax Error på rad {e.lineno}: {e.msg}")
        return False
    except Exception as e:
        print(f"❌ {file_path.name}: Error: {e}")
        return False

def test_imports(file_path):
    """Testa att alla imports fungerar"""
    try:
        spec = importlib.util.spec_from_file_location("module", file_path)
        if spec and spec.loader:
            module = importlib.util.module_from_spec(spec)
            # Lägg till mock för Home Assistant imports
            sys.modules['homeassistant'] = type(sys)('homeassistant')
            sys.modules['homeassistant.core'] = type(sys)('homeassistant.core')
            sys.modules['homeassistant.helpers'] = type(sys)('homeassistant.helpers')
            sys.modules['homeassistant.helpers.entity'] = type(sys)('homeassistant.helpers.entity')
            sys.modules['homeassistant.helpers.entity_platform'] = type(sys)('homeassistant.helpers.entity_platform')
            sys.modules['homeassistant.helpers.update_coordinator'] = type(sys)('homeassistant.helpers.update_coordinator')
            sys.modules['homeassistant.components.sensor'] = type(sys)('homeassistant.components.sensor')
            sys.modules['homeassistant.components.binary_sensor'] = type(sys)('homeassistant.components.binary_sensor')
            sys.modules['homeassistant.components.switch'] = type(sys)('homeassistant.components.switch')
            sys.modules['homeassistant.components.number'] = type(sys)('homeassistant.components.number')
            sys.modules['homeassistant.components.select'] = type(sys)('homeassistant.components.select')
            sys.modules['homeassistant.config_entries'] = type(sys)('homeassistant.config_entries')
            sys.modules['homeassistant.const'] = type(sys)('homeassistant.const')
            sys.modules['homeassistant.exceptions'] = type(sys)('homeassistant.exceptions')
            
            spec.loader.exec_module(module)
            print(f"✅ {file_path.name}: Imports OK")
            return True
    except Exception as e:
        print(f"❌ {file_path.name}: Import Error: {e}")
        return False

def test_structure():
    """Testa att alla nödvändiga filer finns"""
    base_path = Path("custom_components/lunna_heat_pump")
    
    required_files = [
        "__init__.py",
        "const.py", 
        "coordinator.py",
        "config_flow.py",
        "manifest.json",
        "sensor.py",
        "binary_sensor.py",
        "switch.py",
        "number.py",
        "select.py",
        "strings.json"
    ]
    
    all_good = True
    for file_name in required_files:
        file_path = base_path / file_name
        if file_path.exists():
            print(f"✅ {file_name}: Fil finns")
        else:
            print(f"❌ {file_name}: Fil saknas!")
            all_good = False
    
    return all_good

def test_manifest():
    """Testa manifest.json struktur"""
    try:
        import json
        with open("custom_components/lunna_heat_pump/manifest.json", 'r') as f:
            manifest = json.load(f)
        
        required_keys = ["domain", "name", "version", "requirements", "codeowners"]
        missing = [key for key in required_keys if key not in manifest]
        
        if missing:
            print(f"❌ manifest.json: Saknade nycklar: {missing}")
            return False
        else:
            print(f"✅ manifest.json: Struktur OK (version: {manifest['version']})")
            return True
    except Exception as e:
        print(f"❌ manifest.json: Error: {e}")
        return False

def test_version_consistency():
    """Testa att versioner är konsekventa"""
    try:
        # Läs version från const.py
        with open("custom_components/lunna_heat_pump/const.py", 'r') as f:
            const_content = f.read()
        
        import re
        const_match = re.search(r'VERSION = "([^"]+)"', const_content)
        if not const_match:
            print("❌ const.py: VERSION inte hittad")
            return False
        const_version = const_match.group(1)
        
        # Läs version från manifest.json
        import json
        with open("custom_components/lunna_heat_pump/manifest.json", 'r') as f:
            manifest = json.load(f)
        manifest_version = manifest.get('version')
        
        if const_version == manifest_version:
            print(f"✅ Versioner konsekventa: {const_version}")
            return True
        else:
            print(f"❌ Version mismatch: const.py={const_version}, manifest.json={manifest_version}")
            return False
    except Exception as e:
        print(f"❌ Version check error: {e}")
        return False

def main():
    print("🧪 Lunna Heat Pump - Lokala tester")
    print("=" * 50)
    
    test_results = []
    
    # Test 1: Filstruktur
    print("\n📁 Testar filstruktur...")
    test_results.append(test_structure())
    
    # Test 2: Manifest
    print("\n📄 Testar manifest.json...")
    test_results.append(test_manifest())
    
    # Test 3: Version consistency
    print("\n🔢 Testar versionskonsistens...")
    test_results.append(test_version_consistency())
    
    # Test 4: Syntax för alla Python-filer
    print("\n🐍 Testar Python syntax...")
    python_files = Path("custom_components/lunna_heat_pump").glob("*.py")
    for py_file in python_files:
        test_results.append(test_syntax(py_file))
    
    # Test 5: Basic imports (kan vara flaky men vi provar)
    print("\n📦 Testar grundläggande imports...")
    critical_files = [
        "custom_components/lunna_heat_pump/const.py",
        # Vi skippar andra för nu eftersom de behöver mer mocking
    ]
    
    for file_path in critical_files:
        if Path(file_path).exists():
            test_results.append(test_imports(Path(file_path)))
    
    # Sammanfattning
    print("\n" + "=" * 50)
    passed = sum(test_results)
    total = len(test_results)
    
    if passed == total:
        print(f"🎉 Alla tester passerade! ({passed}/{total})")
        print("✅ Redo för commit/push!")
        sys.exit(0)
    else:
        print(f"❌ {total - passed} tester misslyckades! ({passed}/{total})")
        print("🔧 Fixa felen innan commit!")
        sys.exit(1)

if __name__ == "__main__":
    main()