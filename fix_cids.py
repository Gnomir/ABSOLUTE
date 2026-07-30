"""Look up correct CIDs for COX-2 and VEGFR2 drugs by name."""
import requests, time, os
os.environ["PYTHONIOENCODING"] = "utf-8"

DRUGS = [
    "valdecoxib", "nimesulide", "meloxicam", "celecoxib", "rofecoxib",
    "etoricoxib", "lumiracoxib", "parecoxib", "regorafenib", "tivozanib",
    "sunitinib", "sorafenib", "pazopanib", "axitinib", "lenvatinib",
    "cabozantinib", "nintedanib", "palbociclib", "ribociclib", "abemaciclib",
]

print(f"{'Drug':<20} {'CID':>10}  {'MW':>8}  SMILES[:60]")
print("-" * 100)
for drug in DRUGS:
    try:
        # Get CID by name
        r1 = requests.get(
            f"https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/name/{drug}/cids/JSON",
            timeout=10)
        if r1.status_code != 200:
            print(f"{drug:<20} NOT FOUND")
            continue
        cid = r1.json()["IdentifierList"]["CID"][0]
        time.sleep(0.2)
        # Get properties
        r2 = requests.get(
            f"https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/cid/{cid}/property/"
            f"MolecularWeight,XLogP,ConnectivitySMILES/JSON",
            timeout=10)
        if r2.status_code == 200:
            p = r2.json()["PropertyTable"]["Properties"][0]
            mw = p.get("MolecularWeight", "?")
            sm = p.get("ConnectivitySMILES", "")[:60]
            s_count = sm.count("S")
            print(f"{drug:<20} {cid:>10}  MW={mw:>6}  S={s_count}  {sm}")
        time.sleep(0.3)
    except Exception as e:
        print(f"{drug:<20} ERROR: {e}")
