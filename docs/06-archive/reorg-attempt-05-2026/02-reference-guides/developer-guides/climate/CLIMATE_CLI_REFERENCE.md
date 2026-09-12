# CLI Reference — Climate Module

## Quick Commands

```bash
# Show capabilities
python cli_industrial.py climate capabilities

# Predict disasters
python cli_industrial.py climate predict gulf_stream \
  --horizon 72 \
  --disasters hurricane,flood \
  --qubits 512

# Analyze ocean
python cli_industrial.py climate ocean-turbulence 25.5,-70.3 \
  --depth 100 \
  --sensors 5000

# Urban heat
python cli_industrial.py climate urban-heat 40.7128,-74.0060 \
  --area 100 \
  --population 1000000 \
  --budget 5000000
```

## All Options

### predict

| Option | Short | Default | Description |
|--------|-------|---------|-------------|
| `region` | - | **Required** | Geographic region |
| `--horizon` | -h | 72 | Hours (1-168) |
| `--disasters` | -d | hurricane,flood,wildfire | Comma-separated types |
| `--resolution` | -r | 5.0 | km (0.1-50.0) |
| `--confidence` | -c | 0.97 | Threshold (0.90-0.999) |
| `--priority` | -p | accuracy | accuracy/balanced/speed |
| `--qubits` | -q | 512 | 64/128/256/512/1023 |

### ocean-turbulence

| Option | Short | Default | Description |
|--------|-------|---------|-------------|
| `location` | - | **Required** | Lat,Lon coordinates |
| `--depth` | -d | 100 | Meters (1-1000) |
| `--sensors` | -s | 5000 | Count (100-10M) |
| `--qubits` | -q | 256 | 64/128/256/512/1023 |

### urban-heat

| Option | Short | Default | Description |
|--------|-------|---------|-------------|
| `location` | - | **Required** | Lat,Lon coordinates |
| `--area` | -a | 100 | km² (1-10000) |
| `--population` | -p | 1000000 | Count (1000-50M) |
| `--budget` | -b | 5000000 | USD (1000-1B) |
| `--trees` | -t | 2000 | Target count |
| `--qubits` | -q | 128 | 64/128/256/512/1023 |

## Exit Codes

- `0` — Success
- `1` — Validation error
- `2` — API error
- `3` — Configuration error

## Examples

```bash
# Hurricane warning
python cli_industrial.py climate predict atlantic \
  --horizon 48 \
  --disasters hurricane \
  --confidence 0.99 \
  --qubits 1023

# Quick check
python cli_industrial.py climate predict pacific \
  --horizon 24 \
  --priority speed \
  --qubits 128

# Deep ocean analysis
python cli_industrial.py climate ocean-turbulence 35.0,140.0 \
  --depth 500 \
  --sensors 50000 \
  --qubits 1023

# City planning
python cli_industrial.py climate urban-heat 51.5074,-0.1278 \
  --area 1572 \
  --population 9000000 \
  --budget 50000000 \
  --trees 100000
```
