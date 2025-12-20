#!/usr/bin/env python3
"""
Decode pg60 data from Arçelik/Beko heat pump
"""
import base64
import struct

def decode_pg60(b64_data):
    """Decode base64 pg60 data into readable values"""
    try:
        raw_data = base64.b64decode(b64_data)
        print(f"Raw bytes length: {len(raw_data)}")
        print(f"Raw bytes (hex): {raw_data.hex()}")
        
        # Try to decode as sequence of 32-bit integers (common format)
        values = []
        for i in range(0, len(raw_data), 4):
            if i + 4 <= len(raw_data):
                # Try both little-endian and big-endian
                try:
                    val_le = struct.unpack('<I', raw_data[i:i+4])[0]  # Little endian
                    val_be = struct.unpack('>I', raw_data[i:i+4])[0]  # Big endian
                    values.append((i//4, val_le, val_be))
                except:
                    pass
        
        print(f"\nDecoded as 32-bit integers:")
        print("Index | Little-End | Big-End    | Hex")
        print("------|------------|------------|----------")
        for idx, le, be in values:
            print(f"{idx:5d} | {le:10d} | {be:10d} | {raw_data[idx*4:(idx+1)*4].hex()}")
            
        return values
        
    except Exception as e:
        print(f"Error decoding: {e}")
        return None

# Test data from your heat pump
pg60_status = "AAAAGAAAADEAAAAxAAAAMgAAAAcAAAAWAAAAEQAAAA8AAAAHAAABDgAAAAAAAAAAAAAAKAAAAAAAAAAAAAAAAwAAAAAAAAAAAAACNgAAAAAAAAAAAAAABAAAAAUAAAAHAAAACQAAAAAAAAAAAAAACAAAAAYAAAAAAAAAAAAAAAAAAAAKAAAADgAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAADL////OAAAAZQAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"

pg60_group1 = "AAAAOAAAADIAAAAIAAAAFAAAABQAAAAtAAAABQAAAAUAAAA8AAAAPAAAABMAAAAHAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"

print("🔍 DECODING PG60_STATUS:")
print("=" * 50)
decode_pg60(pg60_status)

print("\n🔍 DECODING PG60_GROUP1:")
print("=" * 50)
decode_pg60(pg60_group1)

print("\nℹ️ Common temperature mappings for heat pumps:")
print("- Inlet water temp (often index 0-2)")
print("- Outlet water temp (often index 3-5)")
print("- Ambient temp (often index 6-8)")
print("- Tank temp (often index 9-11)")
print("- Compressor frequency (often index 12-15)")
print("- Voltage/Current readings (often index 16-20)")