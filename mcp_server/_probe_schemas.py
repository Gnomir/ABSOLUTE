import asyncio, httpx, json

async def probe():
    async with httpx.AsyncClient() as c:
        r = await c.get("http://localhost:8000/openapi.json")
        s = r.json()
        comps = s["components"]["schemas"]

        asset = comps.get("Asset", {})
        print("Asset required:", asset.get("required", []))
        for k, v in asset.get("properties", {}).items():
            t = v.get("type", "?")
            req = k in asset.get("required", [])
            print(f"  {k}: {t} {'REQUIRED' if req else ''}")

        fraud = comps.get("FraudRequest", {})
        tx_items = fraud.get("properties", {}).get("transactions", {}).get("items", {})
        ref_val = tx_items.get("$ref", "")
        tx_model = ref_val.split("/")[-1] if ref_val else ""
        print("\nFraud transaction model:", tx_model or str(tx_items))
        if tx_model:
            tx = comps.get(tx_model, {})
            print("required:", tx.get("required", []))
            for k, v in tx.get("properties", {}).items():
                req = k in tx.get("required", [])
                print(f"  {k}: {v.get('type', '?')} {'REQUIRED' if req else ''}")

asyncio.run(probe())
