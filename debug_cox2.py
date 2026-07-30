import json, os
os.environ["PYTHONIOENCODING"] = "utf-8"
with open("pubchem_props_cache.json") as f:
    cache = json.load(f)
check = {"2662": "Celecoxib", "5090": "Rofecoxib", "5479529": "Valdecoxib",
         "123619": "Etoricoxib", "151166": "Lumiracoxib", "3037": "Meloxicam",
         "5284616": "Deracoxib", "9908088": "Tilmacoxib", "5311178": "Parecoxib"}
print("COX-2 active CIDs analysis:")
for cid, name in check.items():
    if cid in cache:
        p = cache[cid]
        s = p["smiles"]
        s_count = s.count("S")
        so_count = s.count("S(=O)")
        print(f"  {name:15s} CID={cid:8s}: MW={p['mw']:5.0f} LogP={p['logp']:5.1f} HBD={p['hbd']} HBA={p['hba']} N={s.count('N')} S={s_count} S(=O)={so_count}")
        print(f"    SMILES: {s[:80]}")
    else:
        print(f"  {name} CID={cid}: NOT IN CACHE")

print()
# Also check inactives for spurious S
print("Inactives with S:")
inactives = {"3520": "Furosemide", "5311176": "Captopril", "126941": "Methotrexate",
             "2764": "Ciprofloxacin", "9883": "Tamoxifen"}
for cid, name in inactives.items():
    if cid in cache:
        p = cache[cid]
        s = p["smiles"]
        if "S" in s:
            print(f"  {name:15s}: MW={p['mw']:5.0f} HBA={p['hba']} S={s.count('S')} S(=O)={s.count('S(=O)')}")
            print(f"    SMILES: {s[:80]}")
