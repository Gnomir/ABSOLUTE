# Web Dashboard Reference — Climate Module

## Access

**URL:** `http://localhost:3000/climate`  
**Navigation:** Dashboard → Climate Prediction & Optimization

## Features Overview

```
┌─────────────────────────────────────────────────────┐
│  🌍 Climate Prediction & Optimization               │
│  Quantum climate forecasting · Ocean · Urban heat   │
│  Badge: EU AI Act 2026                              │
├─────────────────────────────────────────────────────┤
│  [Prediction] [Ocean Turbulence] [Urban Heat]       │
├─────────────────────────────────────────────────────┤
│                                                      │
│  Tab Content (varies by selection)                  │
│                                                      │
├─────────────────────────────────────────────────────┤
│  History: Last 10 operations                        │
└─────────────────────────────────────────────────────┘
```

## Tab 1: Climate Prediction

### Input Form

| Field | Type | Default | Range |
|-------|------|---------|-------|
| Region | Select/Custom | gulf_stream | Any string |
| Horizon Hours | Slider | 72 | 1-168 |
| Disaster Types | Checkboxes | All | hurricane, flood, wildfire |
| Resolution (km) | Slider | 5.0 | 0.1-50.0 |
| Confidence Threshold | Slider | 0.97 | 0.90-0.999 |
| Qubits | Select | 512 | 64, 128, 256, 512, 1023 |
| Performance Priority | Radio | accuracy | accuracy, balanced, speed |

### Action Buttons

- **Run Prediction** — Execute climate prediction
- **Clear Form** — Reset all fields

### Result Display

```
┌─────────────────────────────────────────┐
│ ✅ Prediction Complete                  │
├─────────────────────────────────────────┤
│ Engine: Rust Native (SIMD)              │
│ Qubits: 512                             │
│ Execution: 45ms                         │
│ Confidence: 97.3%                       │
├─────────────────────────────────────────┤
│ Predictions:                            │
│                                         │
│ ⚠️ HURRICANE - CRITICAL                 │
│ ━━━━━━━━━━━━━━━━━━━━━━━━━ 94.5%        │
│ Warning: 72 hours                       │
│ Action: Immediate evacuation required   │
│                                         │
│ ⚡ FLOOD - HIGH                         │
│ ━━━━━━━━━━━━━━━━━━━━━ 89.2%            │
│ Warning: 48 hours                       │
│ Action: Prepare flood defenses          │
│                                         │
│ 🌿 WILDFIRE - LOW                       │
│ ━━━━━━━━━━━━━━━━ 78.1%                 │
│ Warning: 24 hours                       │
│ Action: Monitor conditions              │
├─────────────────────────────────────────┤
│ 🛡️ EU AI Act Verified                   │
│ Amplitude: 0.9987                       │
└─────────────────────────────────────────┘
```

### Visualization Components

- **Risk Level Badge:** Color-coded (green → red)
- **Confidence Bar:** Visual percentage
- **Timeline:** Warning hours remaining
- **Action Items:** Recommended responses

---

## Tab 2: Ocean Turbulence

### Input Form

| Field | Type | Default | Range |
|-------|------|---------|-------|
| Coordinates | Map Picker | 25.5, -70.3 | Valid lat/lon |
| Depth (m) | Slider | 100 | 1-1000 |
| Sensor Count | Select | 5000 | 100-10M |
| Qubits | Select | 256 | 64, 128, 256, 512, 1023 |

### Result Display

```
┌─────────────────────────────────────────┐
│ ✅ Ocean Analysis Complete              │
├─────────────────────────────────────────┤
│ Region: 25.5°N, 70.3°W                  │
│ Depth: 100m                             │
│ Sensors: 5,000                          │
│ Execution: 12ms                         │
├─────────────────────────────────────────┤
│ Metrics:                                │
│                                         │
│ Spiral Deviation: 0.0234 ✓             │
│ (Close to golden ratio φ)               │
│                                         │
│ Phi Resonance: 98.76%                   │
│ ████████████████████████████████       │
│                                         │
│ Turbulence Intensity: 0.65              │
│ [====░░░░░░] Medium                     │
│                                         │
│ ⚠️ Anomaly Detected: NO                │
│                                         │
│ Vortex: None                            │
├─────────────────────────────────────────┤
│ 🛡️ EU AI Act Verified                   │
└─────────────────────────────────────────┘
```

### Visualization

- **Spiral Deviation Meter:** How close to ideal φ spiral
- **Phi Resonance Bar:** Golden ratio alignment
- **Turbulence Gauge:** Low/Medium/High indicator
- **Anomaly Alert:** Red warning if detected
- **Vortex Map:** Shows location if vortex found

---

## Tab 3: Urban Heat Island

### Input Form

| Field | Type | Default | Range |
|-------|------|---------|-------|
| City Name | Text Input | Auto-detected | Any |
| Coordinates | Map Picker | 40.71, -74.00 | Valid lat/lon |
| City Area (km²) | Number | 100 | 1-10,000 |
| Population | Number | 1,000,000 | 1K-50M |
| Budget (USD) | Currency | $5,000,000 | $1K-$1B |
| Existing Green Zones | Number | 150 | 0-10,000 |
| Target Trees | Number | 2,000 | 100-100K |
| Qubits | Select | 128 | 64, 128, 256, 512, 1023 |

### Result Display

```
┌─────────────────────────────────────────┐
│ ✅ Urban Heat Analysis Complete         │
├─────────────────────────────────────────┤
│ City: New York City                     │
│ Area: 100 km²                           │
│ Population: 1,000,000                   │
│ Execution: 8ms                          │
├─────────────────────────────────────────┤
│ Heat Index:                             │
│                                         │
│ Current:  0.8500 ████████████████      │
│ Optimized: 0.7200 █████████████        │
│                                         │
│ 📉 Heat Reduction: 15.3%               │
│                                         │
│ Planting Sites: 50                      │
│ Estimated Cost: $4,500,000              │
│ Budget Remaining: $500,000              │
│                                         │
│ Lives Impacted: 250,000                 │
│                                         │
│ Voronoi Cells: 50                       │
│ Symmetry Score: 94.2%                   │
├─────────────────────────────────────────┤
│ 📍 Top 3 Priority Sites:                │
│ 1. (40.72, -74.01) - HIGH - 500 trees  │
│ 2. (40.73, -74.02) - HIGH - 450 trees  │
│ 3. (40.71, -74.00) - MED  - 300 trees  │
├─────────────────────────────────────────┤
│ 🛡️ EU AI Act Verified                   │
└─────────────────────────────────────────┘
```

### Visualization

- **Heat Index Comparison:** Before/after bars
- **Reduction Percentage:** Large prominent display
- **Cost Breakdown:** Budget utilization
- **Impact Metrics:** Lives affected
- **Site Map:** Recommended planting locations
- **Symmetry Score:** Hexagonal pattern quality

---

## History Panel

### Location

Bottom of page, always visible

### Features

- **Last 10 Operations:** Most recent climate operations
- **Operation Type:** predict, ocean, urban
- **Label:** Quick description (region, parameters)
- **Qubits Used:** Computational resources
- **Execution Time:** Performance metric
- **Verify Badge:** EU AI Act compliance status

### Example History Entry

```
┌──────────────────────────────────────────┐
│ 🌍 predict: gulf_stream · 72h            │
│ Qubits: 512 | Time: 45ms                 │
│ 🛡️ Verified | Confidence: 97.3%         │
└──────────────────────────────────────────┘
```

### History Actions

- **Click Entry:** View full result details
- **Clear History:** Remove all entries
- **Export:** Download history as JSON

---

## Pipeline Progress

During execution, shows real-time status:

```
┌─────────────────────────────────────────┐
│ ⚙️ Running Climate Prediction...        │
├─────────────────────────────────────────┤
│ [████████░░░░] 65%                      │
│                                         │
│ ✓ Compute: Completed (30ms)             │
│ ⏳ Verify: In Progress...               │
│ ⏸  Certify: Pending                     │
│                                         │
│ Engine: Rust Native                     │
│ Qubits: 512                             │
└─────────────────────────────────────────┘
```

### Stages

1. **Compute** — Quantum-inspired calculation
2. **Verify** — Mathematical proof validation
3. **Certify** — EU AI Act compliance check

---

## Responsive Design

### Desktop (>1024px)

- Full 3-column layout
- All inputs visible
- Side-by-side comparisons

### Tablet (768px - 1024px)

- 2-column layout
- Collapsible sections
- Touch-friendly inputs

### Mobile (<768px)

- Single column
- Stacked cards
- Swipe between tabs

---

## Keyboard Shortcuts

| Shortcut | Action |
|----------|--------|
| `Ctrl+Enter` | Run prediction |
| `Esc` | Cancel operation |
| `Ctrl+1` | Switch to Prediction tab |
| `Ctrl+2` | Switch to Ocean tab |
| `Ctrl+3` | Switch to Urban Heat tab |
| `?` | Show keyboard shortcuts |

---

## Integration Points

### ModuleLayout

```typescript
<ModuleLayout
  title="Climate Prediction & Optimization"
  subtitle="Quantum climate forecasting · Ocean turbulence · Urban heat modeling"
  accentColor="cyan"
  icon={<Cloud className="w-6 h-6" />}
  badge="EU AI Act 2026"
  stats={stats}
  tabs={tabs}
  historyModule="climate"
>
  {/* Tab content */}
</ModuleLayout>
```

### usePipeline Hook

```typescript
const pipeline = usePipeline<ClimatePredictionResult>();

await pipeline.run(
  async () => {
    const response = await apiClient.post('/api/v1/climate/predict', params);
    return response.data;
  },
  {
    taskType: 'climate_prediction',
    module: 'climate',
    operation: 'predict',
    params: { region, horizon_hours: 72 }
  }
);
```

### useHistory Hook

```typescript
const history = useHistory('climate');

// Auto-save on completion
useEffect(() => {
  if (pipeline.state.phase === 'done' && pipeline.state.result) {
    history.addItem({
      operation: 'predict',
      label: `${region} · ${horizonHours}h`,
      qubits: qubits,
      amplitude: pipeline.state.result.compute.precision_proof?.amplitude,
      verify: pipeline.state.result.verify,
      compute_ms: pipeline.state.result.compute.computation_time_ms
    });
  }
}, [pipeline.state.phase]);
```

---

## Customization

### Theme Colors

```typescript
// Climate module uses cyan accent
accentColor: 'cyan'

// Can be customized in ModuleLayout props
// Available: cyan, blue, green, orange, purple, red
```

### Icon

```typescript
// Main icon: Cloud
import { Cloud, Waves, Thermometer } from 'lucide-react';

// Tab icons
{ id: 'predict', icon: <Cloud /> }
{ id: 'ocean', icon: <Waves /> }
{ id: 'urban', icon: <Thermometer /> }
```

---

## Performance

| Metric | Value |
|--------|-------|
| Initial Load | < 2 seconds |
| Tab Switch | < 100ms |
| API Call | 10-100ms (varies by qubits) |
| Result Render | < 50ms |
| History Update | < 10ms |

---

## Browser Support

- ✅ Chrome 90+
- ✅ Firefox 88+
- ✅ Safari 14+
- ✅ Edge 90+
- ❌ Internet Explorer (not supported)

---

## Accessibility

- ✅ WCAG 2.1 AA compliant
- ✅ Keyboard navigation
- ✅ Screen reader support
- ✅ High contrast mode
- ✅ Focus indicators
- ✅ ARIA labels

---

**Status:** Production-Ready  
**Last Updated:** May 13, 2026  
**Framework:** Next.js 14 + React 18
