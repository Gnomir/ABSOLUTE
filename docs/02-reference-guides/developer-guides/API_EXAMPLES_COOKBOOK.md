# A.B.S.O.L.U.T.E. API Examples Cookbook

**Version:** 3.0.0  
**Last Updated:** May 19, 2026  
**Purpose:** Ready-to-use code examples for all major use cases

---

## Table of Contents

1. [Authentication Examples](#1-authentication-examples)
2. [Climate Prediction Examples](#2-climate-prediction-examples)
3. [Industrial Module Examples](#3-industrial-module-examples)
4. [SDK Integration Examples](#4-sdk-integration-examples)
5. [WebSocket Examples](#5-websocket-examples)
6. [Error Handling Examples](#6-error-handling-examples)
7. [Performance Optimization Examples](#7-performance-optimization-examples)
8. [v3.0 Field-Specific Examples for Scientists and Specialists](#8-v30-field-specific-examples-for-scientists-and-specialists)

---

## 1. Authentication Examples

### 1.1 Register New User

**cURL:**
```bash
curl -X POST http://localhost:8000/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{
    "username": "newuser",
    "password": "SecurePass123!"
  }'
```

**Python:**
```python
import requests

response = requests.post(
    "http://localhost:8000/api/v1/auth/register",
    json={
        "username": "newuser",
        "password": "SecurePass123!"
    }
)

print(response.json())
# Output: {"user_id": "newuser", "message": "User registered successfully"}
```

**JavaScript:**
```javascript
const response = await fetch('http://localhost:8000/api/v1/auth/register', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
        username: 'newuser',
        password: 'SecurePass123!'
    })
});

const data = await response.json();
console.log(data);
```

### 1.2 Login and Get JWT Token

**cURL:**
```bash
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{
    "username": "admin",
    "password": "Admin123!"
  }'
```

**Python:**
```python
import requests

response = requests.post(
    "http://localhost:8000/api/v1/auth/login",
    json={
        "username": "admin",
        "password": "Admin123!"
    }
)

token = response.json()['access_token']
print(f"Token: {token[:50]}...")

# Save token for later use
with open('token.txt', 'w') as f:
    f.write(token)
```

### 1.3 Use Token in Requests

**cURL:**
```bash
TOKEN="eyJ..."  # Replace with your token

curl http://localhost:8000/api/v1/auth/me \
  -H "Authorization: Bearer $TOKEN"
```

**Python:**
```python
import requests

# Load token
with open('token.txt', 'r') as f:
    token = f.read().strip()

response = requests.get(
    "http://localhost:8000/api/v1/auth/me",
    headers={"Authorization": f"Bearer {token}"}
)

print(response.json())
# Output: {"user_id": "admin", "role": "admin", ...}
```

---

## 2. Climate Prediction Examples

### 2.1 Hurricane Risk Assessment

**cURL:**
```bash
curl -X POST http://localhost:8000/api/v1/climate/predict \
  -H "Content-Type: application/json" \
  -d '{
    "region": "gulf_stream",
    "horizon_hours": 72,
    "disaster_types": ["hurricane"],
    "resolution_km": 5.0,
    "confidence_threshold": 0.95
  }' | python -m json.tool
```

**Python:**
```python
import requests
from datetime import datetime

def assess_hurricane_risk(region="gulf_stream", horizon=72):
    """Assess hurricane risk for a given region."""
    response = requests.post(
        "http://localhost:8000/api/v1/climate/predict",
        json={
            "region": region,
            "horizon_hours": horizon,
            "disaster_types": ["hurricane"],
            "resolution_km": 5.0,
            "confidence_threshold": 0.95
        }
    )
    
    result = response.json()
    assessment = result['assessments'][0]
    
    print(f"🌀 Hurricane Risk Assessment")
    print(f"   Region: {result['region']}")
    print(f"   Risk Level: {assessment['risk_level'].upper()}")
    print(f"   Probability: {assessment['probability']:.2%}")
    print(f"   Confidence: {assessment['confidence']:.2%}")
    print(f"   Early Warning: {assessment['early_warning_hours']} hours")
    print(f"   Latency: {result['latency_ms']:.2f} ms")
    print(f"\n   Recommendation:")
    print(f"   {assessment['recommended_action']}")
    
    return assessment

# Example usage
assess_hurricane_risk("gulf_stream", 72)
```

**Expected Output:**
```
🌀 Hurricane Risk Assessment
   Region: gulf_stream
   Risk Level: HIGH
   Probability: 89.00%
   Confidence: 94.00%
   Early Warning: 48 hours
   Latency: 0.23 ms

   Recommendation:
   HIGH ALERT: Hurricane threat detected. Initiate coastal evacuation...
```

### 2.2 Multi-Disaster Assessment

**Python:**
```python
def assess_all_disasters(region="monsoon_asia"):
    """Assess all disaster types for a region."""
    disaster_types = ["hurricane", "flood", "drought", "wildfire", "tornado"]
    
    response = requests.post(
        "http://localhost:8000/api/v1/climate/predict",
        json={
            "region": region,
            "horizon_hours": 168,  # 7 days
            "disaster_types": disaster_types,
            "resolution_km": 10.0,
            "confidence_threshold": 0.90
        }
    )
    
    result = response.json()
    
    print(f"🌍 Multi-Disaster Risk Assessment: {region}")
    print("=" * 60)
    
    for assessment in result['assessments']:
        risk = assessment['risk_level']
        prob = assessment['probability']
        emoji = {
            'minimal': '🟢',
            'low': '🟡',
            'medium': '🟠',
            'high': '🔴',
            'critical': '🚨'
        }.get(risk, '⚪')
        
        print(f"{emoji} {assessment['disaster_type'].upper():12} | "
              f"Prob: {prob:5.1%} | Risk: {risk.upper()}")
    
    return result

# Example usage
assess_all_disasters("monsoon_asia")
```

### 2.3 Ocean Turbulence Analysis

**Python:**
```python
def analyze_ocean_turbulence(region="gulf_stream", depth_km=100):
    """Analyze ocean current turbulence using Golden Ratio φ metric."""
    response = requests.post(
        "http://localhost:8000/api/v1/climate/ocean_turbulence",
        json={
            "region": region,
            "sensor_count": 1000,
            "analysis_depth_km": depth_km
        }
    )
    
    result = response.json()
    
    print(f"🌊 Ocean Turbulence Analysis: {region}")
    print("=" * 60)
    print(f"Spiral Deviation: {result['spiral_deviation']:.4f}")
    print(f"φ-Resonance:      {result['phi_resonance']:.4f}")
    print(f"Turbulence Level: {result['turbulence_level'].upper()}")
    print(f"\nAnalysis:")
    print(f"  {result['analysis']}")
    
    # Interpret results
    resonance = result['phi_resonance']
    if resonance > 0.7:
        print("\n✅ STABLE: Safe for navigation")
    elif resonance > 0.4:
        print("\n⚠️  MODERATE: Exercise caution")
    else:
        print("\n🚨 HIGH TURBULENCE: Avoid area")
    
    return result

# Example usage
analyze_ocean_turbulence("gulf_stream", 100)
```

### 2.4 Urban Heat Island Mitigation

**Python:**
```python
def optimize_urban_greening(city="Kyiv", budget_usd=10_000_000):
    """Optimize tree placement for urban heat reduction."""
    response = requests.post(
        "http://localhost:8000/api/v1/climate/urban_heat",
        json={
            "city_name": city,
            "city_area_km2": 839.0,
            "population": 2_950_000,
            "existing_green_zones": 150,
            "budget_usd": budget_usd
        }
    )
    
    result = response.json()
    
    print(f"🌳 Urban Heat Island Mitigation: {city}")
    print("=" * 60)
    print(f"Heat Index (before): {result['heat_index_before']:.2f}")
    print(f"Heat Index (after):  {result['heat_index_after']:.2f}")
    print(f"Heat Reduction:      {result['heat_reduction_pct']:.1f}%")
    print(f"Estimated Trees:     {result['estimated_trees']:,}")
    print(f"Cost per Tree:       ${result['cost_per_tree_usd']:,.2f}")
    
    print(f"\n🎯 Top Planting Sites:")
    for i, site in enumerate(result['planting_sites'][:5], 1):
        print(f"   {i}. Lat: {site['lat']:.4f}, Lon: {site['lon']:.4f} "
              f"(Priority: {site['priority']})")
    
    return result

# Example usage
optimize_urban_greening("Kyiv", 10_000_000)
```

---

## 3. Industrial Module Examples

### 3.1 Logistics: Route Optimization

**Python:**
```python
def optimize_delivery_routes(nodes=500, vehicles=50):
    """Optimize delivery routes for fleet."""
    response = requests.post(
        "http://localhost:8000/api/v1/logistics/route",
        json={
            "nodes": nodes,
            "vehicle_count": vehicles
        },
        headers={"X-License-Key": "ABS-ENT-2026-TEST0001"}
    )
    
    result = response.json()
    
    print(f"🚚 Route Optimization: {nodes} nodes, {vehicles} vehicles")
    print("=" * 60)
    print(f"Route Efficiency: {result['optimal_route_efficiency']:.2%}")
    print(f"Fuel Savings:     {result['fuel_savings_pct']:.2f}%")
    print(f"Computation Time: {result['computation_time_ms']:.2f} ms")
    print(f"Engine Used:      {result['engine_used']}")
    
    return result

# Example usage
optimize_delivery_routes(500, 50)
```

### 3.2 Finance: Portfolio Optimization

**Python:**
```python
def optimize_portfolio(assets=200, risk_tolerance=0.5, target_return=0.15):
    """Optimize investment portfolio."""
    response = requests.post(
        "http://localhost:8000/api/v1/finance/portfolio",
        json={
            "assets": assets,
            "risk_tolerance": risk_tolerance,
            "target_return": target_return
        },
        headers={"X-License-Key": "ABS-ENT-2026-TEST0001"}
    )
    
    result = response.json()
    
    print(f"💰 Portfolio Optimization: {assets} assets")
    print("=" * 60)
    print(f"Expected Return:   {result['expected_return']:.2%}")
    print(f"Portfolio Risk:    {result['portfolio_risk']:.2%}")
    print(f"Sharpe Ratio:      {result['sharpe_ratio']:.2f}")
    print(f"Computation Time:  {result['computation_time_ms']:.4f} ms")
    
    # Sharpe ratio interpretation
    sharpe = result['sharpe_ratio']
    if sharpe > 1.5:
        print("\n✅ EXCELLENT: Superior risk-adjusted returns")
    elif sharpe > 1.0:
        print("\n👍 GOOD: Acceptable risk-adjusted returns")
    else:
        print("\n⚠️  MODERATE: Consider rebalancing")
    
    return result

# Example usage
optimize_portfolio(200, 0.5, 0.15)
```

### 3.3 Pharma: Drug Screening

**Python:**
```python
def screen_drug_candidates(molecules=1_000_000, target="ACE2"):
    """Screen drug molecules against target protein."""
    response = requests.post(
        "http://localhost:8000/api/v1/pharma/screen",
        json={
            "molecule_count": molecules,
            "target_protein": target
        },
        headers={"X-License-Key": "ABS-ENT-2026-TEST0001"}
    )
    
    result = response.json()
    
    print(f"💊 Drug Screening: {molecules:,} molecules")
    print("=" * 60)
    print(f"Candidates Found:  {result['candidates_found']:,}")
    print(f"Top Affinity:      {result['top_affinity']:.2f} kcal/mol")
    print(f"Computation Time:  {result['computation_time_ms']:.2f} ms")
    print(f"Engine Used:       {result['engine_used']}")
    
    # Calculate speedup
    traditional_time_years = molecules / 200_000  # ~200k molecules/year
    absolute_time_sec = result['computation_time_ms'] / 1000
    speedup = (traditional_time_years * 365 * 24 * 3600) / absolute_time_sec
    
    print(f"\n⚡ Speedup vs Traditional: {speedup:,.0f}×")
    
    return result

# Example usage
screen_drug_candidates(1_000_000, "ACE2")
```

---

## 4. SDK Integration Examples

### 4.1 Python SDK

**Installation:**
```bash
pip install absolute-sdk
```

**Usage:**
```python
from absolute_sdk import AbsoluteClient

# Initialize client
client = AbsoluteClient(
    base_url="http://localhost:8000",
    license_key="ABS-ENT-2026-TEST0001"
)

# Climate prediction
result = client.climate.predict(
    region="gulf_stream",
    horizon_hours=72,
    disaster_types=["hurricane"]
)

print(f"Risk Level: {result.assessments[0].risk_level}")
print(f"Probability: {result.assessments[0].probability:.2%}")
print(f"Latency: {result.latency_ms:.2f} ms")

# Logistics optimization
result = client.logistics.optimize_routes(
    nodes=500,
    vehicle_count=50
)

print(f"Route Efficiency: {result.optimal_route_efficiency:.2%}")
print(f"Fuel Savings: {result.fuel_savings_pct:.2f}%")
```

### 4.2 JavaScript/TypeScript SDK

**Installation:**
```bash
npm install absolute-sdk
```

**Usage:**
```typescript
import { AbsoluteClient } from 'absolute-sdk';

const client = new AbsoluteClient({
    baseUrl: 'http://localhost:8000',
    licenseKey: 'ABS-ENT-2026-TEST0001'
});

// Climate prediction
const climateResult = await client.climate.predict({
    region: 'gulf_stream',
    horizonHours: 72,
    disasterTypes: ['hurricane']
});

console.log(`Risk: ${climateResult.assessments[0].riskLevel}`);
console.log(`Probability: ${climateResult.assessments[0].probability}`);

// Finance optimization
const financeResult = await client.finance.optimizePortfolio({
    assets: 200,
    riskTolerance: 0.5,
    targetReturn: 0.15
});

console.log(`Expected Return: ${financeResult.expectedReturn}`);
console.log(`Sharpe Ratio: ${financeResult.sharpeRatio}`);
```

### 4.3 REST API (Any Language)

**Java:**
```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class AbsoluteExample {
    public static void main(String[] args) throws Exception {
        String jsonBody = """
            {
                "region": "gulf_stream",
                "horizon_hours": 72,
                "disaster_types": ["hurricane"]
            }
            """;
        
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("http://localhost:8000/api/v1/climate/predict"))
            .header("Content-Type", "application/json")
            .header("X-License-Key", "ABS-ENT-2026-TEST0001")
            .POST(HttpRequest.BodyPublishers.ofString(jsonBody))
            .build();
        
        HttpClient client = HttpClient.newHttpClient();
        HttpResponse<String> response = client.send(
            request, 
            HttpResponse.BodyHandlers.ofString()
        );
        
        System.out.println(response.body());
    }
}
```

---

## 5. WebSocket Examples

### 5.1 Real-time Computation Monitoring

**Python:**
```python
import asyncio
import websockets
import json

async def monitor_computation():
    uri = "ws://localhost:8000/ws/compute"
    
    async with websockets.connect(uri) as websocket:
        # Send computation request
        request = {
            "qubits": 1000,
            "targets": [0.1, 0.5, 0.9]
        }
        await websocket.send(json.dumps(request))
        
        # Stream results
        async for message in websocket:
            result = json.loads(message)
            print(f"Progress: {result['progress']}%")
            
            if result.get('complete'):
                print(f"\n✅ Computation Complete!")
                print(f"Probability: {result['probability']}")
                print(f"Engine: {result['engine_used']}")
                break

asyncio.run(monitor_computation())
```

### 5.2 Climate Alert Streaming

**Python:**
```python
async def monitor_climate_alerts():
    uri = "ws://localhost:8000/ws/climate/alerts"
    
    async with websockets.connect(uri) as websocket:
        # Subscribe to regions
        subscription = {
            "regions": ["gulf_stream", "el_nino", "arctic"],
            "min_risk_level": "high"
        }
        await websocket.send(json.dumps(subscription))
        
        # Receive alerts
        async for message in websocket:
            alert = json.loads(message)
            
            emoji = {'high': '🔴', 'critical': '🚨'}.get(
                alert['risk_level'], '⚪'
            )
            
            print(f"{emoji} ALERT: {alert['disaster_type']} in "
                  f"{alert['region']}")
            print(f"   Probability: {alert['probability']:.2%}")
            print(f"   Warning: {alert['early_warning_hours']} hours")
            print()

asyncio.run(monitor_climate_alerts())
```

---

## 6. Error Handling Examples

### 6.1 Graceful Error Handling

**Python:**
```python
import requests
from requests.exceptions import RequestException

def safe_climate_prediction(region, horizon_hours):
    """Make climate prediction with comprehensive error handling."""
    try:
        response = requests.post(
            "http://localhost:8000/api/v1/climate/predict",
            json={
                "region": region,
                "horizon_hours": horizon_hours,
                "disaster_types": ["hurricane"]
            },
            timeout=10  # 10 second timeout
        )
        
        # Check HTTP status
        if response.status_code == 403:
            print("❌ License key invalid or missing")
            return None
        elif response.status_code == 429:
            print("⏳ Rate limit exceeded. Try again later")
            return None
        elif response.status_code == 500:
            print("🔧 Server error. Try again later")
            return None
        
        response.raise_for_status()
        
        # Parse response
        result = response.json()
        return result
        
    except requests.exceptions.Timeout:
        print("⏰ Request timed out")
        return None
    except requests.exceptions.ConnectionError:
        print("🔌 Connection failed. Is server running?")
        return None
    except requests.exceptions.RequestException as e:
        print(f"❌ Request failed: {e}")
        return None
    except ValueError as e:
        print(f"📄 Invalid JSON response: {e}")
        return None

# Example usage
result = safe_climate_prediction("gulf_stream", 72)
if result:
    print(f"✅ Risk level: {result['assessments'][0]['risk_level']}")
```

### 6.2 Retry Logic

**Python:**
```python
import time
from functools import wraps

def retry(max_attempts=3, delay=1, backoff=2):
    """Retry decorator with exponential backoff."""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            current_delay = delay
            last_exception = None
            
            for attempt in range(max_attempts):
                try:
                    return func(*args, **kwargs)
                except RequestException as e:
                    last_exception = e
                    if attempt < max_attempts - 1:
                        print(f"Attempt {attempt + 1} failed: {e}")
                        print(f"Retrying in {current_delay}s...")
                        time.sleep(current_delay)
                        current_delay *= backoff
            
            raise last_exception
        return wrapper
    return decorator

@retry(max_attempts=3, delay=1, backoff=2)
def reliable_climate_prediction(region, horizon_hours):
    """Climate prediction with automatic retry."""
    response = requests.post(
        "http://localhost:8000/api/v1/climate/predict",
        json={
            "region": region,
            "horizon_hours": horizon_hours,
            "disaster_types": ["hurricane"]
        },
        timeout=10
    )
    response.raise_for_status()
    return response.json()

# Example usage
result = reliable_climate_prediction("gulf_stream", 72)
```

---

## 7. Performance Optimization Examples

### 7.1 Batching Requests (WASM)

**Python:**
```python
def batch_climate_predictions(regions, horizon_hours=72):
    """Batch multiple predictions to amortize WASM overhead."""
    
    # Bad: Individual requests
    start = time.time()
    for region in regions:
        response = requests.post(
            "http://localhost:8000/api/v1/climate/predict",
            json={
                "region": region,
                "horizon_hours": horizon_hours,
                "disaster_types": ["hurricane"]
            }
        )
    individual_time = time.time() - start
    
    # Good: Batched request (if endpoint supports it)
    start = time.time()
    response = requests.post(
        "http://localhost:8000/api/v1/climate/predict/batch",
        json={
            "predictions": [
                {
                    "region": region,
                    "horizon_hours": horizon_hours,
                    "disaster_types": ["hurricane"]
                }
                for region in regions
            ]
        }
    )
    batch_time = time.time() - start
    
    print(f"Individual requests: {individual_time:.3f}s")
    print(f"Batched request:     {batch_time:.3f}s")
    print(f"Speedup:             {individual_time/batch_time:.1f}×")
    
    return response.json()

# Example usage
regions = [
    "gulf_stream", "el_nino", "arctic", 
    "tropical_pacific", "mediterranean"
]
batch_climate_predictions(regions)
```

### 7.2 Connection Pooling

**Python:**
```python
import requests

# Create session with connection pooling
session = requests.Session()
session.headers.update({
    "X-License-Key": "ABS-ENT-2026-TEST0001",
    "Content-Type": "application/json"
})

# Configure connection pool
adapter = requests.adapters.HTTPAdapter(
    pool_connections=10,
    pool_maxsize=100,
    max_retries=3
)
session.mount('http://', adapter)
session.mount('https://', adapter)

# Use session for multiple requests
def make_predictions_with_session(regions):
    """Use connection pooling for multiple requests."""
    results = []
    
    for region in regions:
        response = session.post(
            "http://localhost:8000/api/v1/climate/predict",
            json={
                "region": region,
                "horizon_hours": 72,
                "disaster_types": ["hurricane"]
            }
        )
        results.append(response.json())
    
    return results
```

---

## 📊 Performance Benchmarks

| Operation | Latency | Engine | Notes |
|-----------|---------|--------|-------|
| Climate risk assessment | 0.23 ms | Rust Native | Bounding Oracle O(1) |
| Ocean turbulence analysis | 5 ms | Rust Native | φ-resonance calculation |
| Urban heat optimization | 50 ms | Rust Native | Voronoi tessellation |
| Route optimization (500 nodes) | 0.5 ms | Rust Native | 174M ops/sec |
| Portfolio optimization (200 assets) | 0.002 ms | Rust Native | O(1) |
| Drug screening (1M molecules) | 2,000 ms | WASM | Large-scale batch |

---

## 8. v3.0 Field-Specific Examples for Scientists and Specialists

> **A.B.S.O.L.U.T.E. v3.0** — 18 industry modules, 3,959 unit tests.  
> All examples use `O(1)` analytical amplitude (`cos²(2εθ)` closed-form Grover).  
> No quantum hardware required — runs on any laptop or server.

---

### 8.1 Pharma Scientists — Drug Discovery Pipeline (v2.0)

**Use case:** Screen 10,000 compounds against EGFR, classify top hits by IC50/pIC50/QED.

**Python:**
```python
import requests

BASE = "http://localhost:8000"
HEADERS = {"Content-Type": "application/json", "X-License-Key": "YOUR_LICENSE_KEY"}

# Step 1: Batch resolve compound names → SMILES via PubChem
batch_resp = requests.post(f"{BASE}/api/v1/pharma-chem/batch-lookup", json={
    "compounds": ["Ibuprofen", "Aspirin", "Erlotinib", "Gefitinib", "Osimertinib"],
    "include_admet": True,
}, headers=HEADERS)
compounds = batch_resp.json()["compounds"]
print(f"Resolved {len(compounds)} compounds from PubChem")

# Step 2: O(1) AQOE drug screen → IC50/pIC50/QED
screen_resp = requests.post(f"{BASE}/api/v1/pharma/screen", json={
    "n_compounds": 10_000,
    "target_protein": "EGFR",
    "qubits": 10_000,
    "filter_lipinski": True,
}, headers=HEADERS)
screen = screen_resp.json()
print(f"Best IC50:     {screen['best_ic50_nm']:.2f} nM")
print(f"Best pIC50:    {screen['best_pic50']:.2f}")
print(f"Potent hits:   {screen['potent_hits_count']}")

# Step 3: ADMET profiling (classified outputs — no raw 0-1 floats)
admet_resp = requests.post(f"{BASE}/api/v1/pharma/admet", json={
    "smiles": "CC1=C(C(=O)Nc2ccccc2)C(C)(C)CN1",
    "molecular_weight": 246.31,
    "logp": 2.8,
    "hbd": 1,
    "hba": 2,
    "tpsa": 29.1,
    "rotatable_bonds": 3,
}, headers=HEADERS)
admet = admet_resp.json()
print(f"\nADMET Profile:")
print(f"  Caco-2 permeability: {admet['caco2_class']}")         # HIGH/MEDIUM/LOW
print(f"  BCS class:           {admet['bcs_class']}")            # I/II/III/IV (FDA)
print(f"  BBB penetration:     {admet['bbb_class']}")            # CNS+/CNS-
print(f"  hERG cardiac risk:   {admet['herg_risk']}")            # HIGH/MEDIUM/LOW
print(f"  AMES mutagenicity:   {admet['ames_mutagenicity_risk']}")
print(f"  Metabolic stability: {admet['metabolic_stability']}")
print(f"  Half-life:           {admet['estimated_half_life_h']:.1f} h")
if admet["improvement_suggestions"]:
    print(f"  Suggestions:         {admet['improvement_suggestions'][0]}")
```

**Output example:**
```
Resolved 5 compounds from PubChem
Best IC50:     0.87 nM    ← ULTRA_POTENT (pIC50 > 9)
Best pIC50:    9.06
Potent hits:   247

ADMET Profile:
  Caco-2 permeability: HIGH           (Papp > 20 nm/s, Artursson 1991)
  BCS class:           I              (High solubility + High permeability)
  BBB penetration:     CNS+
  hERG cardiac risk:   LOW
  AMES mutagenicity:   LOW
  Metabolic stability: HIGH
  Half-life:           6.2 h
```

---

### 8.2 Logistics Specialists — VRPTW + EU HoS Compliance

**Use case:** Plan 15-stop delivery route with time windows, EU Reg. 561/2006 driver HoS check.

**Python:**
```python
import requests

BASE = "http://localhost:8000"
HEADERS = {"Content-Type": "application/json", "X-License-Key": "YOUR_LICENSE_KEY"}

locations = [
    {"id": "depot",   "lat": 50.450, "lon": 30.523, "demand_kg": 0,   "earliest_min": 0,   "latest_min": 1440, "service_time_min": 0,  "priority": "normal"},
    {"id": "C01_Kyiv","lat": 50.462, "lon": 30.541, "demand_kg": 800, "earliest_min": 480, "latest_min": 600,  "service_time_min": 15, "priority": "high"},
    {"id": "C02_Brov","lat": 50.511, "lon": 30.798, "demand_kg": 1200,"earliest_min": 600, "latest_min": 780,  "service_time_min": 20, "priority": "normal"},
    {"id": "C03_Bila","lat": 49.797, "lon": 30.108, "demand_kg": 600, "earliest_min": 660, "latest_min": 900,  "service_time_min": 10, "priority": "low"},
    # add more stops...
]

resp = requests.post(f"{BASE}/api/v1/logistics/route", json={
    "nodes": len(locations),
    "qubits": len(locations),
    "vehicle_count": 2,
    "vehicle_capacity_kg": 5_000,
    "avg_speed_kmh": 60,
    "start_time_min": 420,    # 07:00
    "locations": locations,
}, headers=HEADERS)

result = resp.json()
print(f"Route efficiency:         {result['optimal_route_efficiency']:.2%}")
print(f"Time window compliance:   {result['time_window_compliance_pct']:.1f}%")
print(f"EU HoS compliant:         {result['driver_hos_compliant']}")     # EU Reg. 561/2006
print(f"Required breaks:          {result['required_breaks']}")
print(f"Capacity utilisation:     {result['capacity_utilisation_pct']:.1f}%")
print(f"Computation time:         {result['computation_time_ms']:.2f} ms   (O(1) AQOE)")

# Schedule per stop
for stop in result.get("schedule", []):
    print(f"  {stop['id']:<12} → arrive {stop['arrival_hhmm']}  status={stop['window_status']}")
```

---

### 8.3 Financial Analysts — Monte Carlo VaR + Black-Scholes + Basel III

**Use case:** Portfolio risk assessment with fat-tail correction, options Greeks, credit risk capital.

**Python:**
```python
import requests

BASE = "http://localhost:8000"
HEADERS = {"Content-Type": "application/json", "X-License-Key": "YOUR_LICENSE_KEY"}

# --- Monte Carlo VaR (10K paths, Cornish-Fisher fat-tail, Cholesky correlations) ---
var_resp = requests.post(f"{BASE}/api/v1/finance/var", json={
    "positions": [
        {"symbol": "AAPL",  "weight_pct": 40.0, "annual_vol_pct": 28.0, "skewness": -0.3, "excess_kurtosis": 1.5},
        {"symbol": "MSFT",  "weight_pct": 35.0, "annual_vol_pct": 24.0, "skewness": -0.2, "excess_kurtosis": 1.2},
        {"symbol": "GOOGL", "weight_pct": 25.0, "annual_vol_pct": 31.0, "skewness": -0.4, "excess_kurtosis": 2.0},
    ],
    "portfolio_value": 1_000_000,
    "horizon_days": 10,
    "confidence_levels": [0.95, 0.99],
    "n_simulations": 10_000,
    "correlation_matrix": [[1.00, 0.65, 0.55], [0.65, 1.00, 0.60], [0.55, 0.60, 1.00]],
    "include_stress_test": True,
    "seed": 42,
}, headers=HEADERS)
var = var_resp.json()
print(f"10-day VaR  95%:   ${var['var_95']:,.0f}  (Cornish-Fisher fat-tail)")
print(f"10-day VaR  99%:   ${var['var_99']:,.0f}")
print(f"10-day CVaR 99%:   ${var['cvar_99']:,.0f}  (true ES, not 1.25×VaR)")
for s in var.get("stress_scenarios", []):
    print(f"  Stress {s['scenario']:<16}: -{s['loss_pct']:.1f}%")

# --- Black-Scholes Options (AQOE vol-smile correction +5%) ---
bsm_resp = requests.post(f"{BASE}/api/v1/finance/blackscholes", json={
    "spot": 150.0, "strike": 155.0, "expiry_days": 30,
    "volatility_pct": 28.0, "risk_free_rate_pct": 5.0,
    "dividend_yield_pct": 1.2, "option_type": "call",
}, headers=HEADERS)
bsm = bsm_resp.json()
print(f"\nCall option:  price=${bsm['price']:.4f}  Δ={bsm['delta']:.4f}  Γ={bsm['gamma']:.4f}  "
      f"ν={bsm['vega']:.4f}  Θ={bsm['theta']:.4f}  ρ={bsm['rho']:.4f}  {bsm['moneyness']}")

# --- Basel III Credit Risk (Altman Z' + PD/LGD/EAD/RWA) ---
credit_resp = requests.post(f"{BASE}/api/v1/finance/credit-risk", json={
    "company_name": "Naftogaz Ukraine",
    "working_capital": 5_000_000,     "total_assets": 50_000_000,
    "retained_earnings": 8_000_000,   "ebit": 4_000_000,
    "market_cap": 30_000_000,         "total_liabilities": 25_000_000,
    "revenue": 40_000_000,            "exposure_eur": 2_000_000,
    "collateral_type": "real_estate", "collateral_coverage_pct": 120,
    "country_rating": "CCC",
}, headers=HEADERS)
credit = credit_resp.json()
print(f"\nAltman Z':  {credit['altman_z_score']:.2f}  ({credit['credit_rating']})")
print(f"PD:         {credit['probability_of_default_pct']:.2f}%")
print(f"LGD:        {credit['lgd_pct']:.1f}%")
print(f"RWA:        €{credit['rwa_eur']:,.0f}")
print(f"Exp. Loss:  €{credit['expected_loss_eur']:,.0f}  (Basel III capital charge)")
```

---

### 8.4 Government Officials — COFOG/EGDI KPI + EU Procurement Analytics

**Use case:** KPI benchmarking of public agencies + EU Dir. 2014/24/EU tender compliance.

**Python:**
```python
import requests

BASE = "http://localhost:8000"
HEADERS = {"Content-Type": "application/json", "X-License-Key": "YOUR_LICENSE_KEY"}

# --- e-Government KPI (COFOG + DEA efficiency + EGDI UNDESA 2024) ---
kpi_resp = requests.post(f"{BASE}/api/v1/government/kpi", json={
    "agencies": [
        {
            "agency_name": "Ministry of Digital Transformation",
            "cofog_code": "01",              # UN SNA 2008: 01=General public services
            "budget_usd": 500_000_000,
            "staff_count": 2_000,
            "services_delivered": 500_000,
            "avg_processing_days": 2.0,
            "citizen_satisfaction_0_100": 78,
            "services_digital_pct": 92.0,
            "open_data_score": 0.85,
        },
        {
            "agency_name": "State Tax Service",
            "cofog_code": "01",
            "budget_usd": 1_200_000_000,
            "staff_count": 12_000,
            "services_delivered": 15_000_000,
            "avg_processing_days": 1.5,
            "citizen_satisfaction_0_100": 65,
            "services_digital_pct": 88.0,
            "open_data_score": 0.72,
        },
    ],
    "qubits": 12,
    "country": "Ukraine",
}, headers=HEADERS)
kpi = kpi_resp.json()
print(f"EGDI Index (UNDESA 2024): {kpi['avg_egdi_index']:.3f}")
print(f"Avg DEA efficiency:       {kpi['avg_dea_efficiency']:.3f}  (1.0 = frontier)")
for agency in kpi.get("top_performers", []):
    print(f"  {agency['agency_name']:<40} EGDI={agency['egdi']:.3f}  Tier={agency['tier']}")

# --- EU Procurement Analytics (Dir. 2014/24/EU + MEAT + Alcatel standstill) ---
proc_resp = requests.post(f"{BASE}/api/v1/government/procurement", json={
    "tenders": [
        {
            "title": "Cloud Infrastructure Services 2026",
            "contract_type": "services_central",    # threshold: €143,000
            "estimated_value_eur": 2_500_000,
            "n_tenderers": 5,
            "published_ojeu": True,
            "sole_source_justification": None,
            "standstill_days": 10,                  # Alcatel principle (Dir. 2007/66/EC)
            "authority_type": "central_government",
            "meat_weights": {"price": 0.30, "quality": 0.35, "technical": 0.25, "env": 0.10, "social": 0.0, "lifecycle": 0.0},
        },
    ],
    "contracting_authority": "Ministry of Digital Transformation",
    "qubits": 5,
}, headers=HEADERS)
proc = proc_resp.json()
print(f"\nCompliant tenders:   {proc['compliant_count']}/{proc['total_tenders']}")
print(f"Competition index:   {proc['avg_competition_index']:.2f}  (>0.6 = healthy)")
print(f"Risk breakdown:      {proc['risk_breakdown']}")
```

---

### 8.5 Defense Engineers — STANAG 4586 + ISR Bayesian Fusion + EW Spectrum

**Use case:** NATO UCS compliance check, multi-sensor ISR fusion, EW jamming effectiveness.

**Python:**
```python
import requests

BASE = "http://localhost:8000"
HEADERS = {"Content-Type": "application/json", "X-License-Key": "YOUR_LICENSE_KEY"}

# --- STANAG 4586 Ed.4 UCS LOI Compliance ---
stanag_resp = requests.post(f"{BASE}/api/v1/defense/stanag", json={
    "systems": [
        {
            "platform_type": "UAV",
            "loi_required": 4,
            "loi_achieved": 4,
            "encryption_level": "AES256",   # AES128 / AES256 / TYPE1
            "interface_type": "CDL",         # serial / ethernet / CDL / LINK16
            "latency_ms": 85,
            "iff_certified": True,
            "proprietary_waveforms": False,
        },
        {
            "platform_type": "UGV",
            "loi_required": 3,
            "loi_achieved": 2,              # LOI deficit → CONDITIONAL
            "encryption_level": "AES128",
            "interface_type": "ethernet",
            "latency_ms": 250,
            "iff_certified": False,
            "proprietary_waveforms": True,
        },
    ],
    "qubits": 14,
}, headers=HEADERS)
stanag = stanag_resp.json()
print(f"Interoperability index: {stanag['interoperability_index']:.3f}")
print(f"NATO Certified:         {stanag['nato_certified_count']}")
print(f"NATO Conditional:       {stanag['nato_conditional_count']}")
print(f"Non-compliant:          {stanag['non_compliant_count']}")

# --- ISR Bayesian Sensor Fusion: P_fused = 1 − Π(1 − Pd_i × env_corr) ---
isr_resp = requests.post(f"{BASE}/api/v1/defense/isr", json={
    "sensors": [
        {"sensor_type": "SAR",    "pd": 0.92, "false_alarm_rate": 0.05, "coverage_km2": 500,  "weight": 1.0},
        {"sensor_type": "EO_IR",  "pd": 0.87, "false_alarm_rate": 0.08, "coverage_km2": 200,  "weight": 0.9},
        {"sensor_type": "SIGINT", "pd": 0.78, "false_alarm_rate": 0.12, "coverage_km2": 1000, "weight": 0.8},
        {"sensor_type": "HUMINT", "pd": 0.65, "false_alarm_rate": 0.20, "coverage_km2": 50,   "weight": 0.7},
    ],
    "target_type": "armored_vehicle",
    "environment": "urban",     # clear | urban | jungle | night | adverse_weather | arctic
    "qubits": 16,
}, headers=HEADERS)
isr = isr_resp.json()
print(f"\nFused Pd:   {isr['fused_pd']*100:.1f}%  (Bayesian multi-sensor)")
print(f"Fused FAR:  {isr['fused_far']*100:.2f}%")
print(f"SNR est:    {isr['snr_estimate_db']:.1f} dB")
for sc in isr.get("sensor_contributions", []):
    print(f"  {sc['sensor_type']:<8} effective_Pd={sc['effective_pd']:.2f}  contrib={sc['contribution_pct']:.1f}%")

# --- EW Spectrum Analysis (J/S sigmoid jamming effectiveness) ---
ew_resp = requests.post(f"{BASE}/api/v1/defense/ew", json={
    "emitters": [
        {"freq_mhz": 2400, "power_dbm": 43, "modulation": "FHSS", "bandwidth_mhz": 80,  "is_hostile": True},
        {"freq_mhz": 433,  "power_dbm": 30, "modulation": "AM",   "bandwidth_mhz": 0.1, "is_hostile": False},
        {"freq_mhz": 1575, "power_dbm": 35, "modulation": "DSSS", "bandwidth_mhz": 24,  "is_hostile": True},
    ],
    "mission_type": "jamming",  # jamming | elint | comms_relay | deception | spoofing
    "jammer_power_dbm": 55,
    "qubits": 15,
}, headers=HEADERS)
ew = ew_resp.json()
print(f"\nEW effectiveness:     {ew['ew_effectiveness']}")   # HIGH / MEDIUM / LOW
print(f"Spectrum congestion:  {ew['spectrum_congestion_pct']:.1f}%")
print(f"Hostile emitters:     {ew['hostile_emitter_count']}")
print(f"Avg jamming eff:      {ew['avg_jamming_effectiveness']*100:.1f}%  (J/S sigmoid)")
print(f"ELINT value:          {ew['total_elint_value']:.3f}")
```

---

### 8.6 Chemists / Computational Scientists — VQE + ADMET + Reaction Kinetics

**Use case:** Ground-state energy calculation, bond analysis, and Arrhenius reaction kinetics.

**Python:**
```python
import requests

BASE = "http://localhost:8000"
HEADERS = {"Content-Type": "application/json", "X-License-Key": "YOUR_LICENSE_KEY"}

# --- VQE ground-state energy + HOMO-LUMO gap ---
vqe_resp = requests.post(f"{BASE}/api/v1/chemistry", json={
    "operation": "vqe_compute",
    "molecule": "caffeine",
    "basis_set": "sto-3g",
    "qubits": 24,
}, headers=HEADERS)
vqe = vqe_resp.json()["result"]
print(f"Ground state energy: {vqe['ground_state_energy_hartree']:.6f} Hartree")
print(f"HOMO-LUMO gap:       {vqe['homo_lumo_gap_ev']:.4f} eV")
print(f"Num electrons:       {vqe['num_electrons']}")
print(f"Quantum engine:      {vqe['quantum_engine']}")

# --- Bond analysis (bond length, dissociation energy, hybridization) ---
bond_resp = requests.post(f"{BASE}/api/v1/chemistry", json={
    "operation": "bond_analysis",
    "molecule": "aspirin",
    "bond_type": "C-O",
    "qubits": 20,
}, headers=HEADERS)
bond = bond_resp.json()["result"]
print(f"\nBond analysis (C-O in Aspirin):")
print(f"  Bond order:          {bond['bond_order']:.2f}")
print(f"  Bond type:           {bond['bond_type']}")
print(f"  Hybridization:       {bond['hybridization']}")
print(f"  Bond energy:         {bond['bond_energy_kj_mol']:.1f} kJ/mol")
print(f"  Bond length:         {bond['bond_length_angstrom']:.3f} Å")

# --- Arrhenius reaction kinetics ---
kinetics_resp = requests.post(f"{BASE}/api/v1/chemistry", json={
    "operation": "reaction_kinetics",
    "molecule": "H2O2",         # hydrogen peroxide decomposition
    "temperature_k": 310.15,    # body temperature
    "qubits": 10,
}, headers=HEADERS)
kinetics = kinetics_resp.json()["result"]
print(f"\nReaction kinetics (H2O2 decomposition @ 37°C):")
print(f"  Activation energy:   {kinetics['activation_energy_kj_mol']:.1f} kJ/mol")
print(f"  Arrhenius factor A:  {kinetics['arrhenius_factor']:.3e}")
print(f"  ΔG:                  {kinetics['delta_g_kcal_mol']:.2f} kcal/mol")
print(f"  Half-life:           {kinetics['half_life_s']:.2f} s")
print(f"  Quantum tunneling:   {kinetics['quantum_tunneling_factor']:.4f}")
```

**IMPORTANT — Chemistry response pattern:**
```python
# POST /chemistry wraps result in {"result": {...}}
# Always access fields via resp.json()["result"]["field_name"]
resp = requests.post(f"{BASE}/api/v1/chemistry", json={...}, headers=HEADERS)
data = resp.json()["result"]   # NOT resp.json()["field_name"]
```

---

### 8.7 Developer API Key Usage (v3.0)

**Use case:** Build third-party applications on top of AQOE O(1) core.

**Python:**
```python
import requests

# Developer key takes priority over X-License-Key
# Format: aqoe_live_{32 hex}  (production)
#         aqoe_test_{32 hex}  (sandbox — free, isolated)
AQOE_KEY = "aqoe_live_YOUR_KEY_HERE"

headers = {
    "Content-Type": "application/json",
    "Authorization": f"Bearer {AQOE_KEY}",
    "X-AQOE-Engine-Mode": "auto",  # auto | rust_native | wasm | python
}

resp = requests.post("http://localhost:8000/api/v1/optimize/compute",
    json={"qubits": 1000, "targets": [1.0]}, headers=headers)
print(resp.json())

# Check Quantum Credits balance
bal = requests.get("http://localhost:8000/api/v1/billing/credits/balance",
    headers={"Authorization": f"Bearer {AQOE_KEY}"}).json()
print(f"Balance: {bal['balance']} QC")

# Estimate cost before running
est = requests.post("http://localhost:8000/api/v1/billing/credits/estimate",
    json={"operation": "pharma_screen", "qubits": 10_000, "n_compounds": 10_000}).json()
print(f"Estimated cost: {est['estimated_credits']} QC  (~${est['estimated_usd']:.2f})")
```

---

### 8.8 Full O(1) → O(√N) → EU AI Act Certified Pipeline

**Use case:** Production scientific pipeline with mathematical proof and regulatory certificate.

**Python:**
```python
import requests

BASE = "http://localhost:8000"
HEADERS = {"Content-Type": "application/json", "X-License-Key": "YOUR_LICENSE_KEY"}

# Step 1: O(1) amplitude — cos²(2εθ) closed-form Grover
step1 = requests.post(f"{BASE}/api/v1/optimize/compute",
    json={"qubits": 1000, "targets": [1.0]}, headers=HEADERS).json()
print(f"[O(1)]   P={step1['probability']:.6f}  amp={step1['dominant_amplitude']:.6f}  engine={step1['engine']}")

# Step 2: O(√N) holomisha Ψ verification — Decimal(50) precision
step2 = requests.post(f"{BASE}/api/v1/synergy/verify-architecture", json={
    "amplitude": step1["dominant_amplitude"],
    "qubits": 1000,
    "target_value": 1.0,
}, headers=HEADERS).json()
print(f"[O(√N)]  VERIFIED={step2['verified']}  certainty={step2['certainty']:.3f}  complexity={step2['complexity']}")

# Step 3: EU AI Act Article 9 certificate (SHA-256 immutable hash)
print(f"[CERT]   ID={step2['certificate_id']}  hash={step2['immutable_hash'][:32]}...")
print(f"         Pipeline: O(1) → O(√N) → EU AI Act cert in <1ms")
```

**Output:**
```
[O(1)]   P=0.999976  amp=0.999988  engine=rust_native
[O(√N)]  VERIFIED=True  certainty=0.995  complexity=O(√N)
[CERT]   ID=cert_a8f3...  hash=sha256:e7c1f4a2b9d8...
         Pipeline: O(1) → O(√N) → EU AI Act cert in <1ms
```

---

## 📊 Performance Benchmarks (v3.0, Updated 2026-05-19)

| Operation | Latency | Engine | Module |
|-----------|---------|--------|--------|
| Drug screen 1M compounds | 2,000 ms | WASM | Pharma v2.0 |
| VaR 10K Monte Carlo paths (3 assets) | < 10 ms | Rust Native | Finance v3.0 |
| Black-Scholes + 5 Greeks | 0.002 ms | Rust Native | Finance v3.0 |
| Route optimization (500 nodes) | 0.5 ms | Rust Native | Logistics v2.1 |
| STANAG 4586 LOI compliance (10 systems) | 0.1 ms | Rust Native | Defense v3.0 |
| ISR Bayesian fusion (8 sensors) | 0.1 ms | Rust Native | Defense v3.0 |
| Government KPI EGDI (50 agencies) | 0.3 ms | Rust Native | Government v4.0 |
| EU Procurement analytics (100 tenders) | 0.5 ms | Rust Native | Government v4.0 |
| Security audit (7 agents) | ~ 5 s | holomisha O(√N) | Security |
| Full certified pipeline O(1)+O(√N)+cert | < 1 ms | Rust + holomisha | Synergy |

---

## 📚 Additional Resources

- **Full Technical Reference:** [COMPLETE_TECHNICAL_REFERENCE.md](technical/COMPLETE_TECHNICAL_REFERENCE.md)
- **Admin Guide:** [SYSADMIN_COMPLETE.md](for-admin/SYSADMIN_COMPLETE.md)
- **User Guide:** [USER_GUIDE_UA.md](for-clients/USER_GUIDE_UA.md)
- **API Documentation:** http://localhost:8000/docs (Swagger UI)

---

**Need more examples?** Request at: https://github.com/realityforge/absolute/issues
