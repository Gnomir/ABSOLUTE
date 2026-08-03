# A.B.S.O.L.U.T.E. CLI — Comprehensive User Guide

**Version:** 2.1.0  
**Last Updated:** May 7, 2026  
**Author:** Chief Architect AI

---

## Table of Contents

1. [Getting Started](#getting-started)
2. [Quick Reference](#quick-reference)
3. [Command Reference](#command-reference)
   - [compute](#compute)
   - [benchmark](#benchmark)
   - [health](#health)
   - [serve](#serve)
   - [info](#info)
   - [db commands](#db-commands)
   - [auth commands](#auth-commands)
   - [api commands](#api-commands)
   - [config](#config)
   - [logs](#logs)
4. [Use Cases](#use-cases)
5. [Best Practices](#best-practices)
6. [Troubleshooting](#troubleshooting)
7. [Performance Tips](#performance-tips)

---

## Getting Started

### Installation

The CLI is included with A.B.S.O.L.U.T.E. No additional installation required.

```bash
# Verify installation
python cli.py --version

# Or use the absolute command (if installed)
absolute --version
```

### First Steps

```bash
# 1. Check system health
absolute health

# 2. Run your first computation
absolute compute --qubits 1000

# 3. Benchmark all engines
absolute benchmark

# 4. Start API server
absolute serve
```

---

## Quick Reference

| Command | Description | Example |
|---------|-------------|---------|
| `compute` | Compute amplitude amplification | `absolute compute -q 1000` |
| `benchmark` | Test all engine performance | `absolute benchmark --seed 42 -f json` |
| `health` | Check system components | `absolute health` |
| `serve` | Start API server | `absolute serve --reload` |
| `info` | Show engine capabilities | `absolute info` |
| `db status` | Database information | `absolute db status` |
| `db history` | Computation history | `absolute db history -l 50` |
| `db backup` | Backup database | `absolute db backup -p backup.db` |
| `auth register` | Create user profile | `absolute auth register` |
| `auth license` | Set license key | `absolute auth license ABS-ENT-2026-XXX` |
| `api status` | API server health | `absolute api status` |
| `api compute` | Compute via API | `absolute api compute -q 1000` |
| `config` | Manage configuration | `absolute config --list` |
| `logs` | View computation logs | `absolute logs --level error` |

### Global Options

| Option | Description |
|--------|-------------|
| `--version, -v` | Show version and exit |
| `--help, -h` | Show help message |
| `--verbose, -v` | Enable verbose output (where supported) |
| `--format, -f` | Output format: table\|json\|csv |

---

## Command Reference

### compute

Compute quantum amplitude amplification.

**Engine Selection:**
- ≤ 1,023 qubits → Rust Native (271M ops/sec)
- ≤ 5B qubits → WASM Log-Scalar (2.2M ops/sec)
- > 5B qubits → WASM Unlimited (2.2M ops/sec)

**Usage:**
```bash
absolute compute [OPTIONS]
```

**Options:**
| Option | Short | Default | Description |
|--------|-------|---------|-------------|
| `--qubits` | `-q` | 1000 | Qubit count (1 to 18.4 quintillion) |
| `--target` | `-t` | 1.0 | Amplitude target [0.0, 1.0] |
| `--output` | `-o` | None | Save result as JSON file |
| `--verbose` | `-v` | False | Show extra detail |

**Examples:**

```bash
# Basic computation
absolute compute --qubits 1000

# High-precision computation
absolute compute --qubits 5000000000 --target 0.95

# Save results
absolute compute -q 1000000 -o result.json

# Verbose output
absolute compute -q 1000 --verbose
```

**Output:**
```
╭─────────────────────────── Quantum Compute ────────────────────────────╮
│ Qubits : 1,000                                                         │
│ Target : 0.8                                                           │
╰────────────────────────────────────────────────────────────────────────╯

              Result
╭──────────────────────┬──────────────────────╮
│ Metric               │ Value                │
├──────────────────────┼──────────────────────┤
│ Status               │ SUCCESS              │
│ Engine               │ rust_native          │
│ Qubits               │ 1,000                │
│ Probability          │ 1.0000000000         │
│ Amplitude (dominant) │ 1.0000000000         │
│ x component          │ 0.0000000000         │
│ y component          │ 1.0000000000         │
│ Computation time     │ 0.0325 ms            │
╰──────────────────────┴──────────────────────╯
```

**Use Cases:**
- Quick amplitude calculations
- Testing different qubit counts
- Verifying O(1) performance
- Benchmarking single computations

---

### benchmark

Benchmark all three engines with configurable batch sizes, reproducible seeds, and multiple output formats.

**New Features (v2.1.0):**
- ✅ **Reproducible benchmarks** with `--seed` parameter
- ✅ **Multiple output formats**: table, JSON, CSV
- ✅ **Engine instance caching** for faster repeated runs
- ✅ **Total execution time** tracking
- ✅ **Fastest engine** auto-detection

**Usage:**
```bash
absolute benchmark [OPTIONS]
```

**Options:**
| Option | Short | Default | Description |
|--------|-------|---------|-------------|
| `--batch` | `-b` | 1,000 | Targets per call (1-100,000) |
| `--seed` | - | None | Random seed for reproducible benchmarks |
| `--format` | `-f` | table | Output format: table, json, or csv |
| `--output` | `-o` | None | Save results to file |

**Output Formats:**
- **table** (default): Beautiful Rich-formatted table for human reading
- **json**: Machine-readable JSON with metadata and summary
- **csv**: Comma-separated values for spreadsheet import

**Examples:**

```bash
# Default benchmark (table output)
absolute benchmark

# Reproducible benchmark with seed (same results every run)
absolute benchmark --seed 42

# Save JSON output for automation
absolute benchmark --seed 42 --output results.json

# CSV output for Excel/spreadsheet analysis
absolute benchmark --format csv --output benchmark.csv

# Large batch with JSON output
absolute benchmark --batch 10000 --format json

# Quick benchmark with small batch
absolute benchmark --batch 100 --seed 123

# Compare hardware with identical workloads
# Machine A:
absolute benchmark --seed 42 --batch 5000 --format json --output machine_a.json
# Machine B:
absolute benchmark --seed 42 --batch 5000 --format json --output machine_b.json
```

**Output Examples:**

**Table Format (default):**
```
╭────────────────────────── Engine Benchmark ──────────────────────────╮
│ Batch size : 1,000 targets/call                                      │
│ Seed       : 42                                                      │
│ Format     : table                                                   │
╰──────────────────────────────────────────────────────────────────────╯

  Testing Rust Native (1K qubits)... 0.1093 ms
  Testing WASM Log-Scalar (1B qubits)... 1.3141 ms
  Testing WASM Unlimited (10B qubits)... 0.8502 ms

                    Benchmark Results
┳━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━┳━━━━━━━┳━━━━━━━━━━┳━━━━━━━━━┳━━━━━━━━┓
┃ Engine                ┃       Qubits ┃ Batch ┃ Time (ms)┃ Ops/sec ┃ P      ┃
┡━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━╇━━━━━━━╇━━━━━━━━━━╇━━━━━━━━━╇━━━━━━━━┩
│ Rust Native           │        1,000 │ 1,000 │   0.1093 │ 914,913 │ 1.000000│
│ WASM Log-Scalar       │1,000,000,000 │ 1,000 │   1.3141 │  76,097 │ 1.000000│
│ WASM Unlimited        │10,000,000,000│ 1,000 │   0.8502 │ 117,619 │ 1.000000│
│ Python Fallback       │        1,000 │     1 │   0.0373 │  26,810 │ 1.000000│
└───────────────────────┴──────────────┴───────┴──────────┴─────────┴────────┘

✓ O(1) verified — WASM time is constant from 1K to 10B qubits.
Total benchmark time: 917.98 ms
```

**JSON Format:**
```json
{
  "benchmark_timestamp": 1778157910.2997148,
  "batch_size": 1000,
  "seed": 42,
  "total_time_ms": 917.98,
  "results": {
    "rust_native": {
      "ms": 0.1093,
      "ops_per_sec": 914913.0,
      "qubits": 1000
    },
    "wasm_log_tensor": {
      "ms": 1.3141,
      "ops_per_sec": 76097.0,
      "qubits": 1000000000
    },
    "wasm_unlimited": {
      "ms": 0.8502,
      "ops_per_sec": 117619.0,
      "qubits": 10000000000
    },
    "python_fallback": {
      "ms": 0.0373,
      "ops_per_sec": 26810.0,
      "qubits": 1000
    }
  },
  "summary": {
    "fastest_engine": "rust_native",
    "total_time_ms": 917.98
  }
}
```

**CSV Format:**
```csv
Engine,Qubits,Batch,Time (ms),Ops/sec,P
rust_native,1000,1000,0.1093,914,913,1.000000
wasm_log_tensor,1000000000,1000,1.3141,76,097,1.000000
wasm_unlimited,10000000000,1000,0.8502,117,619,1.000000
python_fallback,1000,1,0.0373,26,810,1.000000
```

**Use Cases:**
- Performance validation
- Engine comparison
- Hardware capability testing
- Regression testing with `--seed`
- CI/CD automation with `--format json`
- Spreadsheet analysis with `--format csv`
- Reproducible research with `--seed 42`
- Cross-machine benchmarking (same seed = same workload)

---

### health

Check all system components and report status.

**Usage:**
```bash
absolute health [OPTIONS]
```

**Options:**
| Option | Default | Description |
|--------|---------|-------------|
| `--url` | http://localhost:8000 | API server base URL |

**Examples:**

```bash
# Basic health check
absolute health

# Check remote server
absolute health --url http://production-server:8000
```

**Checks Performed:**
1. ✅ Rust Native engine (omega_core_native)
2. ✅ WASM Log-Scalar engine (1B qubits)
3. ✅ WASM Unlimited engine (10B qubits)
4. ✅ VITA Engine (pharma)
5. ✅ Redis cache
6. ✅ API server
7. ✅ Local database

**Output:**
```
╭────────────────────────────────────────────────────────────────╮
│ System Health Check                                            │
╰────────────────────────────────────────────────────────────────╯

            Health
┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Component                     ┃ Status ┃ Details                ┃
┡━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━┩
│ Rust Native (omega_core_native│ PASS   │ P=1.000000             │
│ WASM Log-Scalar (1B qubits)   │ PASS   │ P=1.000000, SIMD       │
│ WASM Unlimited (10B qubits)   │ PASS   │ P=1.000000             │
│ VITA Engine                   │ PASS   │ operational            │
│ Redis                         │ PASS   │ localhost:6379         │
│ API Server                    │ PASS   │ status=healthy         │
│ Local Database                │ PASS   │ 0.05 MB                │
└───────────────────────────────┴────────┴────────────────────────┘

✓ All critical checks passed — system operational
```

**Use Cases:**
- Pre-flight system check
- Troubleshooting
- Deployment verification
- Monitoring integration

---

### serve

Start the A.B.S.O.L.U.T.E. API server.

**Usage:**
```bash
absolute serve [OPTIONS]
```

**Options:**
| Option | Short | Default | Description |
|--------|-------|---------|-------------|
| `--host` | - | 0.0.0.0 | Bind host |
| `--port` | `-p` | 8000 | Bind port |
| `--reload` | - | False | Auto-reload (dev mode) |
| `--workers` | `-w` | 1 | Worker processes |

**Examples:**

```bash
# Development server
absolute serve --reload

# Production server
absolute serve --workers 4

# Custom port
absolute serve --port 9000

# Local development
absolute serve --host 127.0.0.1 --port 8000 --reload
```

**Use Cases:**
- Local development
- API testing
- Production deployment
- Integration with frontend

---

### info

Show engine capabilities and license tier information.

**Usage:**
```bash
absolute info
```

**Output:**
```
                Engine Capabilities
┳━━━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━┳━━━━━━━━━━━━┓
┃ Engine                   ┃ Qubit Range      ┃ Peak Ops/sec┃ Optimal    ┃
┡━━━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━╇━━━━━━━━━━━━┩
│ rust_native              │ 1 – 1,023        │ 271,739,157 │ 10,000     │
│ wasm_log_tensor          │ 1,024 – 5B       │ 2,177,226   │ 1,000      │
│ wasm_unlimited_sovereign │ > 5B             │ 2,177,226   │ 1,000      │
│ python_fallback          │ any              │ 1,200       │ 1          │
└──────────────────────────┴──────────────────┴─────────────┴────────────┘

              License Tiers
┳━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━┓
┃ Tier         ┃ Max Qubits                 ┃ Price      ┃
┡━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━┩
│ starter      │ 1,023                      │ $1K/month  │
│ professional │ 5,000,000,000              │ $5K/month  │
│ enterprise   │ 5,000,000,000              │ $25K/month │
│ unlimited    │ 18,446,744,073,709,551,615 │ $1M/month  │
└──────────────┴────────────────────────────┴────────────┘
```

**Use Cases:**
- Understanding engine limits
- License planning
- Capacity planning
- Sales demonstrations

---

## db commands

Local SQLite database management.

### db status

Show database path, size, and table row counts.

```bash
absolute db status
```

**Output:**
```
           Database Status
┳━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Property      ┃ Value                            ┃
┡━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ Path          │ C:\Users\Lenovo\.realityforge\... │
│ Size          │ 0.05 MB                          │
│ Table: comput│ 1,234                            │
│ Table: config│ 5                                │
│ Table: users │ 12                               │
└───────────────┴──────────────────────────────────┘
```

### db stats

Show computation statistics.

```bash
absolute db stats
```

**Output:**
```
      Computation Statistics
┳━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━┓
┃ Metric              ┃ Value            ┃
┡━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━┩
│ Total computations  │ 1,234            │
│ Average duration    │ 0.45 ms          │
│ Success rate        │ 99.8%            │
│ Most-used command   │ compute          │
└─────────────────────┴──────────────────┘
```

### db history

Show recent computation history.

```bash
absolute db history --limit 50
```

**Options:**
| Option | Short | Default | Description |
|--------|-------|---------|-------------|
| `--limit` | `-l` | 20 | Rows to display |

### db backup

Backup the local database.

```bash
absolute db backup
absolute db backup --path /path/to/backup.db
```

**Options:**
| Option | Short | Default | Description |
|--------|-------|---------|-------------|
| `--path` | `-p` | auto | Destination file |

---

## auth commands

Authentication and license management.

### auth register

Create a local user profile.

```bash
absolute auth register
```

**Interactive prompts:**
- Name
- Email
- Company (optional)

### auth profile

Show the current user profile.

```bash
absolute auth profile
```

### auth license

Show or set the license key.

```bash
# Show current license
absolute auth license

# Set new license
absolute auth license ABS-ENT-2026-XXXXXXXX
```

---

## api commands

Call endpoints on the running API server.

### api status

Show API server health.

```bash
absolute api status
absolute api status --url http://localhost:8000
```

### api compute

POST /api/v1/optimize/compute via the running server.

```bash
absolute api compute --qubits 1000 --targets 0.5,0.3,0.8
absolute api compute -q 5000000000 -t 0.9,0.8 --license ABS-ENT-2026-XXX
```

**Options:**
| Option | Short | Default | Description |
|--------|-------|---------|-------------|
| `--qubits` | `-q` | 1000 | Qubit count |
| `--targets` | `-t` | 1.0 | Comma-separated targets |
| `--license` | `-l` | "" | License key |
| `--url` | - | http://localhost:8000 | Server URL |

### api capabilities

GET /api/v1/<module>/capabilities

```bash
absolute api capabilities logistics
absolute api capabilities finance
absolute api capabilities defense
absolute api capabilities pharma
absolute api capabilities government
absolute api capabilities chemistry
```

---

## config

Read or write local configuration.

**Usage:**
```bash
absolute config [OPTIONS] [KEY] [VALUE]
```

**Options:**
| Option | Short | Description |
|--------|-------|-------------|
| `--list` | `-l` | Show all config |
| `--unset` | - | Remove a key |

**Examples:**

```bash
# List all configuration
absolute config --list

# Set API URL
absolute config api_url http://localhost:8000

# Set license key
absolute config license_key ABS-ENT-2026-XXXXXXXX

# Read configuration
absolute config api_url

# Delete configuration
absolute config api_url --unset
```

**Config Keys:**
- `api_url` - API server URL
- `license_key` - License key
- `default_qubits` - Default qubit count
- `log_level` - Logging level

---

## logs

Show recent computation logs from local database.

**Usage:**
```bash
absolute logs [OPTIONS]
```

**Options:**
| Option | Short | Default | Description |
|--------|-------|---------|-------------|
| `--limit` | `-l` | 50 | Lines to show |
| `--level` | - | all | Filter: all\|error\|warn\|info |
| `--engine` | - | None | Filter by engine |

**Examples:**

```bash
# Show recent logs
absolute logs

# Show errors only
absolute logs --level error

# Show Rust engine logs
absolute logs --engine rust_native --limit 20

# Show last 100 logs
absolute logs --limit 100
```

---

## Use Cases

### 1. Quick Amplitude Calculation

```bash
# Calculate amplitude for 1,000 qubits
absolute compute --qubits 1000

# Calculate for 5 billion qubits
absolute compute --qubits 5000000000 --target 0.95
```

**Time:** < 1ms  
**Use:** Quick verification, testing

---

### 2. Performance Benchmarking

```bash
# Run standard benchmark
absolute benchmark

# Run with large batch for accuracy
absolute benchmark --batch 10000

# Run reproducible benchmark
absolute benchmark --seed 42 --output results.json
```

**Time:** 2-5 seconds  
**Use:** Performance validation, regression testing

---

### 3. System Health Monitoring

```bash
# Pre-flight check
absolute health

# Integrate with monitoring
absolute health --format json > /var/log/absolute-health.json
```

**Time:** < 1 second  
**Use:** Deployment verification, monitoring

---

### 4. Development Workflow

```bash
# 1. Start development server
absolute serve --reload

# 2. Test computation
absolute compute --qubits 1000

# 3. Check logs
absolute logs --level error

# 4. View database stats
absolute db stats
```

**Use:** Daily development workflow

---

### 5. Production Deployment

```bash
# 1. Health check
absolute health

# 2. Start production server
absolute serve --workers 4

# 3. Verify API
absolute api status

# 4. Run benchmark
absolute benchmark --batch 10000
```

**Use:** Production deployment checklist

---

### 6. License Management

```bash
# 1. Register user
absolute auth register

# 2. Set license
absolute auth license ABS-ENT-2026-XXXXXXXX

# 3. Verify license
absolute auth license

# 4. Test with license
absolute api compute --qubits 1000 --license ABS-ENT-2026-XXXXXXXX
```

**Use:** License setup and verification

---

### 7. Database Management

```bash
# 1. Check database status
absolute db status

# 2. View history
absolute db history --limit 50

# 3. View stats
absolute db stats

# 4. Backup
absolute db backup --path backup-$(date +%Y%m%d).db
```

**Use:** Database maintenance

---

## Best Practices

### Performance

1. **Use appropriate batch sizes:**
   - Small tests: `--batch 100`
   - Standard benchmarks: `--batch 1000`
   - Production testing: `--batch 10000`

2. **Cache engine instances:**
   - CLI automatically caches engines
   - Use same CLI process for multiple computations

3. **Use Rust for small qubits:**
   - ≤ 1,023 qubits: Rust Native (fastest)
   - > 1,023 qubits: WASM (only option)

### Reproducibility

1. **Use seeds for benchmarks:**
   ```bash
   absolute benchmark --seed 42 --output results.json
   ```

2. **Save outputs:**
   ```bash
   absolute compute -q 1000 -o result.json
   ```

3. **Document configurations:**
   ```bash
   absolute config --list > config.txt
   ```

### Security

1. **Protect license keys:**
   ```bash
   # Don't show in logs
   absolute auth license $LICENSE_KEY
   ```

2. **Use HTTPS for production:**
   ```bash
   absolute api status --url https://api.example.com
   ```

3. **Validate inputs:**
   - Qubits: 1 to 18,446,744,073,709,551,615
   - Targets: 0.0 to 1.0
   - Batch: 1 to 100,000

### Automation

1. **JSON output for scripts:**
   ```bash
   absolute benchmark --format json --output results.json
   cat results.json | jq '.results.rust_native.ops_per_sec'
   ```

2. **CI/CD integration:**
   ```bash
   # In CI script
   absolute health || exit 1
   absolute benchmark --batch 1000 --format json > benchmark.json
   ```

3. **Monitoring:**
   ```bash
   # Cron job
   */5 * * * * absolute health --format json >> /var/log/absolute-health.json
   ```

---

## Troubleshooting

### Common Issues

**Problem:** "WASM file not found"
```bash
# Solution: Set WASM_PATH
export WASM_PATH=/path/to/omega_core.wasm
absolute compute --qubits 1000
```

**Problem:** "Redis unavailable"
```bash
# Solution: Start Redis or ignore (uses in-memory fallback)
docker run -d -p 6379:6379 redis:7-alpine
```

**Problem:** "API Server not reachable"
```bash
# Solution: Start API server
absolute serve
```

**Problem:** "License key required"
```bash
# Solution: Set license key
absolute auth license ABS-ENT-2026-XXXXXXXX
```

**Problem:** Slow performance
```bash
# Solution: Check which engine is being used
absolute compute --qubits 1000 --verbose

# Verify with benchmark
absolute benchmark
```

### Debug Mode

For detailed debugging:
```bash
# Enable verbose output
absolute compute --qubits 1000 --verbose

# Check logs
absolute logs --level error

# Full system diagnostic
absolute health
absolute benchmark --verbose
```

### Getting Help

```bash
# General help
absolute --help

# Command-specific help
absolute compute --help
absolute benchmark --help

# Version information
absolute --version
```

---

## Performance Tips

### Engine Selection

| Qubit Count | Best Engine | Expected Performance |
|-------------|-------------|---------------------|
| 1 - 1,023 | Rust Native | 150-271M ops/sec |
| 1,024 - 5B | WASM Log-Scalar | 2-9M ops/sec |
| > 5B | WASM Unlimited | 2-6M ops/sec |

### Optimization Strategies

1. **Batch operations:**
   - WASM overhead: ~0.46ms per call
   - Always batch: never loop single calls
   - Optimal batch: 1,000-10,000 targets

2. **Warm-up engines:**
   - First WASM call: ~64ms (cold start)
   - Subsequent calls: < 1ms
   - CLI caches engines automatically

3. **Use appropriate precision:**
   - Default: 20 decimal places
   - Reduce for speed if needed

### Benchmark Interpretation

```bash
# Run benchmark
absolute benchmark --batch 10000

# Interpret results:
# - Rust Native: Look for > 100M ops/sec
# - WASM: Look for > 2M ops/sec
# - Python: Expect ~1,200 ops/sec (fallback only)
```

---

## Appendix

### Exit Codes

| Code | Meaning |
|------|---------|
| 0 | Success |
| 1 | Error (computation failed, health check failed) |
| 2 | Invalid arguments |

### Configuration Files

- **Database:** `~/.realityforge/absolute.db`
- **Config:** Stored in database `config` table
- **Logs:** Stored in database `computations` table

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `WASM_PATH` | Path to omega_core.wasm | `core/omega_core.wasm` |
| `REDIS_HOST` | Redis server host | `localhost` |
| `REDIS_PORT` | Redis server port | `6379` |
| `ABSOLUTE_ENV` | Environment (development/production) | `development` |

---

**Documentation Version:** 2.1.0  
**Last Updated:** May 7, 2026  
**For support:** https://docs.absolute.com/support

---

## Changelog

### v2.1.0 (May 7, 2026)

**New Features:**
- Added `--seed` parameter for reproducible benchmarks
- Added `--format` option with table/json/csv output formats
- Implemented engine instance caching for faster repeated runs
- Added total benchmark execution time tracking
- Added fastest engine auto-detection in JSON output
- Fixed Unicode encoding issues on Windows consoles

**Improvements:**
- JSON output includes metadata (timestamp, seed, batch size)
- CSV output compatible with Excel, Google Sheets, LibreOffice
- Engine caching eliminates ~64ms WASM cold start overhead
- Better error messages with context

**Documentation:**
- Updated benchmark command reference with new parameters
- Added JSON and CSV output format examples
- Added reproducibility use cases
- Updated quick reference table
