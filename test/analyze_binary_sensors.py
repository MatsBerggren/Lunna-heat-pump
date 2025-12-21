#!/usr/bin/env python3
"""
Analysera pg60 data för att hitta binära status-flaggor

Analyseringsscript för att identifiera var följande statusflaggor finns:
- Avfrostning aktiv (defrost)
- Cirkulationspump i drift (pump_sta)
- Frostskydd aktivt (freeze)
- Larmindikering (fault_flag)
- Skyddsfunktion aktiv (protect_flag)  
- Ventil aktiv (valve)
"""

# Testdata från ditt API
test_pg60_data = {
    'pg60_status_0': 23,   # Varmvattentemperatur
    'pg60_status_1': 43,   # Ackumulatortankens temperatur
    'pg60_status_2': 41,   # Ackumulatortankens inloppstemperatur
    'pg60_status_3': 44,   # Ackumulatortankens utloppstemperatur
    'pg60_status_4': 1,    # Kondensorns temperatur (låg - kanske statusflagg?)
    'pg60_status_5': 23,   # Kylvärmeväxlarens temperatur
    'pg60_status_6': 39,   # Förångarens utgående temperatur
    'pg60_status_7': 21,   # Förångartemperatur
    'pg60_status_8': 2,    # Utomhustemperatur (låg - kanske statusflagg?)
    'pg60_status_9': 270,  # Expansionsventilens position
    'pg60_status_10': 0,   # EVI inloppstemperatur
    'pg60_status_11': 0,   # Solvärme vattentemperatur
    'pg60_status_12': 40,  # IPM-temperatur
    'pg60_status_13': 0,   # Kompressorfrekvens (0 = ej i drift?)
    'pg60_status_14': 0,   # Kompressorström (0 = ej i drift?)
    'pg60_status_15': 3,   # Kompressortyp (eller statusflagg?)
    'pg60_status_16': 0,   # EVI utloppstemperatur
    'pg60_status_17': 0,   # EVI-ventilens position
    'pg60_status_18': 560, # Likspänning (DC)
    'pg60_status_19': 0,   # Likspänning (DC) A
    'pg60_status_20': 0,   # Likspänning (DC) B
    'pg60_status_21': 3,   # Lågtryck
    'pg60_status_22': 4,   # Högtryck
    'pg60_status_23': 1,   # Låg temperatur (köldmedium) (flagga?)
    'pg60_status_24': 3,   # Hög temperatur (köldmedium) (flagga?)
    'pg60_status_25': 0,   # Köldbärare in (BT1)
    'pg60_status_26': 0,   # Köldbärare ut (BT2)
    'pg60_status_27': 16,  # Cirkulationspump drifttimmar
    'pg60_status_28': 13,  # Kompressor drifttimmar
    'pg60_status_29': 0,   # Tillskott steg 1 drifttimmar
    'pg60_status_30': 0,   # Tillskott steg 2 drifttimmar
    'pg60_status_31': 0,   # Varmvatten tillskott drifttimmar
    'pg60_status_32': 29,  # Cirkulationspump startcykler
    'pg60_status_33': 29,  # Kompressor startcykler
    'pg60_status_34': 0,   # Tillskott steg 1 startcykler
    'pg60_status_35': 0,   # Tillskott steg 2 startcykler
    'pg60_status_36': 0,   # Varmvatten tillskott startcykler
    'pg60_status_37': 0,   # Köldmediepump drifttimmar
    'pg60_status_38': 0,   # Köldmediepump startcykler
    'pg60_status_39': 0,   # Ström (AC)
    'pg60_status_40': 0,   # Spänning (AC)
    'pg60_status_41': 0,   # Aktuell effekt
    'pg60_status_42': 0,   # Värmeeffekt
    'pg60_status_43': 0,   # COP
    'pg60_status_44': 0,   # Värmebärarflöde
    'pg60_status_45': 0,   # Värmekrets 2 temperatur
    'pg60_status_46': 0,   # Värmekrets 3 temperatur
    'pg60_status_47': 0,   # Värmekrets 2 ventil
    'pg60_status_48': 0,   # Värmekrets 3 ventil
    'pg60_status_49': 43,  # Frostskyddstemperatur
    'pg60_status_50': -50, # Total utloppsvattentemperatur
    'pg60_status_51': 101, # Huvudversion (programvara)
    'pg60_status_52': 0,   # Modellberoende
    'pg60_status_53': 0,   # Modellberoende
    'pg60_status_54': 0,   # Modellberoende
    'pg60_status_55': 0,   # Modellberoende
    'pg60_status_56': 0,   # Modellberoende
    'pg60_status_57': 0,   # Modellberoende
    'pg60_status_58': 0,   # Modellberoende
    'pg60_status_59': 0,   # Modellberoende
}

# Analysera pg60_group data också
test_pg60_group_data = {
    'pg60_group4_0': 2,    # Logg-nivå
    'pg60_group4_1': 8,    # Testläge (bitmask?)
    'pg60_group4_2': 2,    # IO-status (bitmask?)
    'pg60_group4_3': 1,    # Intern state (möjlig statusflagg)
    'pg60_group4_4': 1,    # Debug / ej använda
    'pg60_group4_5': 60,   # Debug / ej använda
    'pg60_group4_6': -35,  # Debug / ej använda
}

def analyze_binary_flags():
    """Analysera möjliga binära flaggor"""
    print("🔍 ANALYS AV BINÄRA STATUSFLAGGOR")
    print("=" * 60)
    
    print("\n📊 Värden som kan vara statusflaggor (0/1 eller små värden):")
    
    binary_candidates = []
    
    # Sök efter värden som kan vara binära flaggor
    for key, value in test_pg60_data.items():
        if value in [0, 1]:
            binary_candidates.append((key, value, "Binär (0/1)"))
        elif 1 <= value <= 10:  # Små värden kan vara statusnummer
            binary_candidates.append((key, value, "Lågt värde (status?)"))
    
    for key, value in test_pg60_group_data.items():
        if value in [0, 1]:
            binary_candidates.append((key, value, "Binär (0/1)"))
        elif 1 <= value <= 10:  # Små värden kan vara statusnummer
            binary_candidates.append((key, value, "Lågt värde (status?)"))
    
    # Sortera för bättre presentation
    binary_candidates.sort(key=lambda x: (x[0], x[1]))
    
    for key, value, description in binary_candidates:
        print(f"  {key:<25} = {value:>3} ({description})")
    
    print(f"\n📈 Totalt {len(binary_candidates)} kandidater för statusflaggor")
    
    # Analysera baserat på kompressorstatus
    print(f"\n🔧 KOMPRESSORSTATUS ANALYS:")
    comp_freq = test_pg60_data.get('pg60_status_13', 0)
    comp_current = test_pg60_data.get('pg60_status_14', 0)
    
    print(f"  Kompressorfrekvens: {comp_freq} Hz")
    print(f"  Kompressorström: {comp_current} A")
    
    if comp_freq == 0 and comp_current == 0:
        print("  → Kompressor är INTE i drift")
        print("  → Lågt/nej värden på pump_sta kan vara korrekt")
    else:
        print("  → Kompressor är i drift") 
        print("  → Höga värden på pump_sta förväntas")
    
    # Förslag på mappningar
    print(f"\n💡 FÖRSLAG PÅ STATUSFLAGG-MAPPNINGAR:")
    
    suggestions = [
        ("pump_sta", "pg60_status_13", "Kompressorfrekvens > 0", "Cirkulationspump i drift"),
        ("defrost", "pg60_status_23", "Låg temp köldmedium = 1?", "Avfrostning aktiv"), 
        ("valve", "pg60_status_9", "Expansionsventil > 0", "Ventil aktiv"),
        ("freeze", "pg60_status_49", "Frostskyddstemperatur aktiv", "Frostskydd aktivt"),
        ("protect_flag", "pg60_group4_3", "Intern state = 1", "Skyddsfunktion aktiv"),
        ("fault_flag", "pg60_group4_1", "Testläge bitmask", "Larmindikering"),
    ]
    
    for sensor, pg60_key, logic, description in suggestions:
        if pg60_key in test_pg60_data:
            value = test_pg60_data[pg60_key]
        elif pg60_key in test_pg60_group_data:
            value = test_pg60_group_data[pg60_key]
        else:
            value = "N/A"
        
        print(f"  {sensor:<12} ← {pg60_key:<15} (värde: {value:>3}) | {description}")
        print(f"    Logic: {logic}")
    
    print(f"\n📋 NÄSTA STEG:")
    print(f"  1. Testa dessa mappningar när värmepumpen är i olika lägen")
    print(f"  2. Observera när kompressorn startar/stoppar")
    print(f"  3. Kolla om avfrostning aktiveras vid låga temperaturer")
    print(f"  4. Validera att värdena ändras över tid")

if __name__ == "__main__":
    analyze_binary_flags()