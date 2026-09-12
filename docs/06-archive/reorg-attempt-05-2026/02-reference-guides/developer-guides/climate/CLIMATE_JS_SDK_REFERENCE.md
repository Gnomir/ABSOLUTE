# JavaScript SDK Reference — Climate Module

## Installation

```bash
npm install absolute-sdk
# or
yarn add absolute-sdk
```

## Import

```typescript
import { AbsoluteClient } from 'absolute-sdk';
// Types
import type {
  ClimatePredictionResult,
  OceanTurbulenceResult,
  UrbanHeatResult
} from 'absolute-sdk';
```

## Initialize

```typescript
const client = new AbsoluteClient({
  apiUrl: 'http://localhost:8000',
  apiKey: 'your-key' // optional
});

const climate = client.climate;
```

## Methods

### predict()

```typescript
async predict(options: {
  region: string;
  horizonHours?: number;        // default: 72
  disasterTypes?: string[];     // default: ['hurricane', 'flood', 'wildfire']
  resolutionKm?: number;        // default: 5.0
  confidenceThreshold?: number; // default: 0.97
  performancePriority?: 'accuracy' | 'balanced' | 'speed'; // default: 'accuracy'
  qubits?: number;              // default: 512
}): Promise<ClimatePredictionResult>
```

**Example:**
```typescript
const result = await climate.predict({
  region: 'gulf_stream',
  horizonHours: 72,
  disasterTypes: ['hurricane', 'flood'],
  resolutionKm: 5.0,
  confidenceThreshold: 0.97,
  performancePriority: 'accuracy',
  qubits: 512
});

console.log(`Predictions: ${result.predictions.length}`);
console.log(`Confidence: ${(result.confidenceScore * 100).toFixed(1)}%`);
console.log(`Engine: ${result.engine}`);
console.log(`Time: ${result.executionTimeMs.toFixed(0)}ms`);

// Iterate predictions
result.predictions.forEach(pred => {
  console.log(`${pred.disasterType}: ${pred.riskLevel}`);
  console.log(`  Confidence: ${(pred.confidence * 100).toFixed(1)}%`);
  console.log(`  Action: ${pred.recommendedAction}`);
});
```

### analyzeOceanTurbulence()

```typescript
async analyzeOceanTurbulence(options: {
  latitude: number;
  longitude: number;
  depthM?: number;          // default: 100
  sensorCount?: number;     // default: 5000
  qubits?: number;          // default: 256
}): Promise<OceanTurbulenceResult>
```

**Example:**
```typescript
const ocean = await climate.analyzeOceanTurbulence({
  latitude: 25.5,
  longitude: -70.3,
  depthM: 100,
  sensorCount: 5000,
  qubits: 256
});

console.log(`Spiral deviation: ${ocean.spiralDeviation.toFixed(4)}`);
console.log(`Phi resonance: ${ocean.phiResonance.toFixed(4)}`);
console.log(`Anomaly: ${ocean.anomalyDetected}`);

if (ocean.vortexCenter) {
  console.log(`Vortex at: (${ocean.vortexCenter.lat}, ${ocean.vortexCenter.lon})`);
  console.log(`Radius: ${ocean.vortexRadiusKm.toFixed(1)} km`);
}
```

### analyzeUrbanHeat()

```typescript
async analyzeUrbanHeat(options: {
  latitude: number;
  longitude: number;
  cityAreaKm2: number;
  population: number;
  budgetUsd: number;
  greenZones?: number;    // default: 50
  targetTrees?: number;   // default: 2000
  qubits?: number;        // default: 128
}): Promise<UrbanHeatResult>
```

**Example:**
```typescript
const urban = await climate.analyzeUrbanHeat({
  latitude: 40.7128,
  longitude: -74.0060,
  cityAreaKm2: 100,
  population: 1_000_000,
  budgetUsd: 5_000_000,
  greenZones: 150,
  targetTrees: 2000,
  qubits: 128
});

console.log(`Heat reduction: ${urban.heatReductionPct.toFixed(1)}%`);
console.log(`Planting sites: ${urban.recommendedPlantingSites.length}`);
console.log(`Cost: $${urban.estimatedCostUsd.toLocaleString()}`);
console.log(`Lives impacted: ${urban.livesImpacted.toLocaleString()}`);
```

## TypeScript Types

### ClimatePredictionResult

```typescript
interface ClimatePredictionResult {
  region: string;
  horizonHours: number;
  disasterTypes: string[];
  predictions: Array<{
    disasterType: string;
    probability: number;
    confidence: number;
    riskLevel: 'minimal' | 'low' | 'medium' | 'high' | 'critical';
    earlyWarningHours: number;
    recommendedAction: string;
    timestamp: number;
  }>;
  confidenceScore: number;
  engine: string;
  executionTimeMs: number;
}
```

### OceanTurbulenceResult

```typescript
interface OceanTurbulenceResult {
  region: { lat: number; lon: number };
  spiralDeviation: number;
  phiResonance: number;
  turbulenceIntensity: number;
  anomalyDetected: boolean;
  vortexCenter: { lat: number; lon: number } | null;
  vortexRadiusKm: number;
  rotationSpeedMs: number;
  engine: string;
  computationTimeMs: number;
}
```

### UrbanHeatResult

```typescript
interface UrbanHeatResult {
  cityName: string;
  currentHeatIndex: number;
  optimizedHeatIndex: number;
  heatReductionPct: number;
  recommendedPlantingSites: Array<{
    lat: number;
    lon: number;
    priority: 'high' | 'medium' | 'low';
    trees: number;
  }>;
  voronoiCellsCount: number;
  hexagonalSymmetryScore: number;
  estimatedCostUsd: number;
  livesImpacted: number;
  engine: string;
  computationTimeMs: number;
}
```

## Error Handling

```typescript
try {
  const result = await climate.predict({ region: 'invalid' });
} catch (error) {
  if (error instanceof Error) {
    console.error(`Error: ${error.message}`);
  }
}
```

## Validation

SDK validates before sending:

- Coordinates: -90 to 90 (lat), -180 to 180 (lon)
- Horizon: 1 to 168 hours
- Qubits: 64, 128, 256, 512, or 1023
- Confidence: 0.90 to 0.999

## React Example

```tsx
import { useState } from 'react';
import { AbsoluteClient } from 'absolute-sdk';

const client = new AbsoluteClient({ apiUrl: 'http://localhost:8000' });

function ClimatePrediction() {
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<ClimatePredictionResult | null>(null);

  const handlePredict = async () => {
    setLoading(true);
    try {
      const prediction = await client.climate.predict({
        region: 'gulf_stream',
        horizonHours: 72,
        qubits: 512
      });
      setResult(prediction);
    } catch (error) {
      console.error(error);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div>
      <button onClick={handlePredict} disabled={loading}>
        {loading ? 'Predicting...' : 'Predict'}
      </button>
      
      {result && (
        <div>
          <h3>Results</h3>
          <p>Confidence: {(result.confidenceScore * 100).toFixed(1)}%</p>
          {result.predictions.map((pred, i) => (
            <div key={i}>
              <h4>{pred.disasterType}: {pred.riskLevel}</h4>
              <p>{pred.recommendedAction}</p>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
```
