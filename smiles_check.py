import requests, os
os.environ["PYTHONIOENCODING"] = "utf-8"
url = "https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/cid/176870,123631/property/ConnectivitySMILES,IsomericSMILES/JSON"
r = requests.get(url, timeout=15)
for p in r.json()["PropertyTable"]["Properties"]:
    cid = p["CID"]
    conn = p.get("ConnectivitySMILES", "")
    iso  = p.get("IsomericSMILES", "")
    print(f"CID {cid}:")
    print(f"  Connectivity: {conn[:80]}")
    print(f"  Isomeric:     {iso[:80]}")
    print(f"  arom_n Conn={conn.count('n')}  arom_n Iso={iso.count('n')}")
    print(f"  'N' Conn={conn.count('N')}  'N' Iso={iso.count('N')}")
