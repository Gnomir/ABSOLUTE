# Python SDK Reference — Climate Module

## Installation

```bash
pip install absolute-sdk
```

## Import

```python
from absolute_sdk import AbsoluteClient
```

## Initialize

```python
client = AbsoluteClient(api_url="http://localhost:8000")
climate = client.climate
```

## Methods

### predict()

Predict disaster risk for a region.

**Signature:**
```python
def predict(
    region: str,
    horizon_hours: int = 72,
    disaster_types: list[str] | None = None,
    resolution_km: float = 5.0,
    confidence_threshold: float = 0.97,
    performance_priority: str = "accuracy",
    qubits: int = 512
) -> ClimatePredictionResult
```

**Example:**
```python
result = climate.predict(
    region="gulf_stream",
    horizon_hours=72,
    disaster_types=["hurricane", "flood"],
    resolution_km=5.0,
    confidence_threshold=0.97,
    performance_priority="accuracy",
    qubits=512
)

print(f"Predictions: {len(result.predictions)}")
print(f"Confidence: {result.confidence_score:.2%}")
print(f"Engine: {result.engine}")
print(f"Time: {result.execution_time_ms:.0f}ms")
```

**Return Type:**
```python
ClimatePredictionResult(
    region='gulf_stream',
    horizon_hours=72,
    disaster_types=['hurricane', 'flood'],
    predictions=[
        {
            'disaster_type': 'hurricane',
            'probability': 0.945,
            'confidence': 0.963,
            'risk_level': 'critical',
            'early_warning_hours': 72.0,
            'recommended_action': 'Immediate evacuation',
            'timestamp': 1715616000
        }
    ],
    confidence_score=0.973,
    engine='rust_native',
    execution_time_ms=45.2
)
```

### analyze_ocean_turbulence()

Analyze ocean current turbulence.

**Signature:**
```python
def analyze_ocean_turbulence(
    latitude: float,
    longitude: float,
    depth_m: float = 100,
    sensor_count: int = 5000,
    qubits: int = 256
) -> OceanTurbulenceResult
```

**Example:**
```python
ocean = climate.analyze_ocean_turbulence(
    latitude=25.5,
    longitude=-70.3,
    depth_m=100,
    sensor_count=5000,
    qubits=256
)

print(f"Spiral deviation: {ocean.spiral_deviation:.4f}")
print(f"Phi resonance: {ocean.phi_resonance:.4f}")
print(f"Anomaly: {ocean.anomaly_detected}")
```

**Return Type:**
```python
OceanTurbulenceResult(
    region={'lat': 25.5, 'lon': -70.3},
    spiral_deviation=0.0234,
    phi_resonance=0.9876,
    turbulence_intensity=0.65,
    anomaly_detected=False,
    vortex_center={'lat': 25.6, 'lon': -70.1},
    vortex_radius_km=45.2,
    rotation_speed_ms=1.5,
    engine='rust_native',
    computation_time_ms=12.5
)
```

### analyze_urban_heat()

Analyze urban heat island mitigation.

**Signature:**
```python
def analyze_urban_heat(
    latitude: float,
    longitude: float,
    city_area_km2: float,
    population: int,
    budget_usd: float,
    green_zones: int = 50,
    target_trees: int = 2000,
    qubits: int = 128
) -> UrbanHeatResult
```

**Example:**
```python
urban = climate.analyze_urban_heat(
    latitude=40.7128,
    longitude=-74.0060,
    city_area_km2=100,
    population=1_000_000,
    budget_usd=5_000_000,
    green_zones=150,
    target_trees=2000,
    qubits=128
)

print(f"Heat reduction: {urban.heat_reduction_pct:.1f}%")
print(f"Planting sites: {len(urban.recommended_planting_sites)}")
print(f"Cost: ${urban.estimated_cost_usd:,.2f}")
print(f"Lives impacted: {urban.lives_impacted:,}")
```

**Return Type:**
```python
UrbanHeatResult(
    cityName='New York City',
    current_heat_index=0.85,
    optimized_heat_index=0.72,
    heat_reduction_pct=15.3,
    recommended_planting_sites=[
        {'lat': 40.72, 'lon': -74.01, 'priority': 'high', 'trees': 500}
    ],
    voronoi_cells_count=50,
    hexagonal_symmetry_score=0.94,
    estimated_cost_usd=4500000.0,
    lives_impacted=250000,
    engine='rust_native',
    computation_time_ms=8.3
)
```

## Error Handling

```python
from absolute_sdk.exceptions import APIError

try:
    result = climate.predict(region="invalid")
except APIError as e:
    print(f"API Error {e.status_code}: {e.message}")
except Exception as e:
    print(f"Error: {e}")
```

## Validation

All methods validate inputs before sending:

- Coordinates: -90 to 90 (lat), -180 to 180 (lon)
- Horizon: 1 to 168 hours
- Qubits: 64, 128, 256, 512, or 1023
- Confidence: 0.90 to 0.999
- Population: 1,000 to 50,000,000

## Async Usage

Python SDK is synchronous. For async, use JavaScript SDK or direct API calls.
