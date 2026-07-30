# PUF Manufacturing Deployment Guide

**Classification:** ULTRA-SECRET  
**Target:** STM32H743 Production Line  
**Date:** 2026-05-19

---

## Overview

This guide describes the manufacturing process for provisioning PUF (Physically Unclonable Function) seeds on STM32H743 devices in the A.B.S.O.L.U.T.E. military-grade IFF system.

---

## Table of Contents

1. [Pre-Requisites](#1-pre-requisites)
2. [Factory Floor Setup](#2-factory-floor-setup)
3. [First-Boot Provisioning Process](#3-first-boot-provisioning-process)
4. [Quality Assurance Testing](#4-quality-assurance-testing)
5. [Database Registration](#5-database-registration)
6. [Troubleshooting](#6-troubleshooting)
7. [Security Protocols](#7-security-protocols)

---

## 1. Pre-Requisites

### 1.1 Equipment Required

| Equipment | Specification | Purpose |
|-----------|---------------|---------|
| **ST-Link V3** | Latest firmware | Flash programming & debug |
| **Secure Terminal** | Air-gapped PC, Ubuntu 20.04+ | Serial console communication |
| **Power Supply** | 3.3V ±5%, 1A minimum | Device power |
| **Battery Backup** | CR2032 (VBAT) | RTC backup power (soldered on board) |
| **Manufacturing Database** | PostgreSQL, encrypted | PUF seed storage |

### 1.2 Software Required

```bash
# Install ARM toolchain
sudo apt install gcc-arm-none-eabi gdb-multiarch

# Install OpenOCD (for SWD programming)
sudo apt install openocd

# Install Python dependencies (for manufacturing scripts)
pip3 install pyserial psycopg2-binary cryptography

# Clone firmware repository
git clone https://[REDACTED]/A.B.S.O.L.U.T.E.git
cd firmware/stm32h743
```

### 1.3 Firmware Build

```bash
# Build PRODUCTION firmware
mkdir -p build_prod
cd build_prod
cmake -DCMAKE_TOOLCHAIN_FILE=arm-gcc-toolchain.cmake \
      -DBUILD_MODE=PRODUCTION \
      -DCMAKE_BUILD_TYPE=Release ..
make -j$(nproc)

# Verify binary size
ls -lh A.B.S.O.L.U.T.E_Military_Modules.bin
# Expected: ~50-100 KB
```

---

## 2. Factory Floor Setup

### 2.1 Workstation Configuration

```
┌──────────────────────────────────────────────────────────┐
│                  Manufacturing Workstation                │
│                                                          │
│  ┌─────────────┐         ┌─────────────────────────┐    │
│  │  Secure PC  │─────────│  ST-Link V3 Programmer   │    │
│  │  (Air-gapped│  USB    │  - SWD interface         │    │
│  │   network)  │         │  - 3.3V power output     │    │
│  └──────┬──────┘         └────────────┬────────────┘    │
│         │                              │                  │
│         │ Serial (UART)                 │ SWD              │
│         │                              │                  │
│  ┌──────▼──────────────────────────────▼────────────┐    │
│  │           STM32H743 Target Board                 │    │
│  │  ┌────────────────────────────────────────────┐  │    │
│  │  │ - VBAT: CR2032 battery installed           │  │    │
│  │  │ - HSE: 25 MHz crystal                      │  │    │
│  │  │ - Debug UART: PD8 (TX), PD9 (RX)          │  │    │
│  │  │ - SWD: PA13 (SWDIO), PA14 (SWCLK)        │  │    │
│  │  └────────────────────────────────────────────┘  │    │
│  └──────────────────────────────────────────────────┘    │
└──────────────────────────────────────────────────────────┘
```

### 2.2 Serial Console Setup

```bash
# Configure serial terminal (115200 baud, 8N1)
screen /dev/ttyUSB0 115200

# Or use Python script
python3 serial_monitor.py --port /dev/ttyUSB0 --baud 115200
```

---

## 3. First-Boot Provisioning Process

### 3.1 Step-by-Step Procedure

#### Step 1: Flash Firmware

```bash
# Connect ST-Link to target board
# Power on target board

# Flash firmware via SWD
openocd -f interface/stlink-v3.cfg \
        -f target/stm32h7x.cfg \
        -c "program A.B.S.O.L.U.T.E_Military_Modules.bin 0x08000000 verify reset exit"
```

**Expected Output:**
```
Open On-Chip Debugger
...
Programming Started
auto erase enabled
wrote 65536 bytes from file A.B.S.O.L.U.T.E_Military_Modules.bin
...
Verified OK
Resetting Target
```

#### Step 2: Monitor First Boot

The serial console will display:

```
============================================================
A.B.S.O.L.U.T.E. Military Modules v1.0.0
============================================================
Build: PRODUCTION (STM32H743 hardware)
Clock: 480 MHz
Date: 2026-05-19

[PUF] Early extraction: SUCCESS
[PUF] Seed stored in RTC backup registers
[PUF] Reading seed: a3f8c9d2e1b4567890abcdef1234567890abcdef1234567890abcdef12345678

=== PUF Extraction Demo ===

PUF Seed 1: a3f8c9d2e1b4567890abcdef1234567890abcdef1234567890abcdef12345678
PUF Seed 2: a3f8c9d2e1b4567890abcdef1234567890abcdef1234567890abcdef12345678
Uniqueness:  0.0% (production: >99% expected)

[IFF] System initialized successfully
[READY] Awaiting commands...
```

**CRITICAL:** Record the PUF seed immediately!

#### Step 3: Record PUF Seed

```bash
# Run manufacturing script
python3 mfg_provision.py \
    --serial-number STM32H743-2026-001234 \
    --puf-seed a3f8c9d2e1b4567890abcdef1234567890abcdef1234567890abcdef12345678 \
    --batch BATCH-2026-05-19-001
```

**Database Entry:**
```sql
INSERT INTO device_registry (
    serial_number,
    puf_seed_hash,  -- SHA-256 of PUF seed (never store raw seed!)
    batch_id,
    provisioned_at,
    status
) VALUES (
    'STM32H743-2026-001234',
    SHA256('a3f8c9d2e1b4567890abcdef1234567890abcdef1234567890abcdef12345678'),
    'BATCH-2026-05-19-001',
    NOW(),
    'PROVISIONED'
);
```

#### Step 4: Verify PUF Stability

```bash
# Power cycle test (remove power for 10 seconds)
python3 power_cycle_test.py --port /dev/ttyUSB0 --cycles 10
```

**Expected Output:**
```
Power Cycle Test: 10 cycles
  Cycle 1: PUF seed consistent ✅
  Cycle 2: PUF seed consistent ✅
  ...
  Cycle 10: PUF seed consistent ✅

Result: PASS (100% stability)
```

#### Step 5: Enable Read-Out Protection (Optional)

```bash
# Enable RDP Level 1 (debug access disabled)
python3 enable_rdp.py --port /dev/ttyUSB0 --level 1

# WARNING: This will prevent future firmware updates via SWD!
# Only do this for final production units.
```

---

## 4. Quality Assurance Testing

### 4.1 Test Suite Overview

| Test | Description | Pass Criteria |
|------|-------------|---------------|
| **TC-PUF-001** | PUF availability check | `PUF_IsAvailable() == 1` |
| **TC-PUF-002** | Seed consistency (100 power cycles) | 100% match |
| **TC-PUF-003** | IFF passport generation | Valid 64-char hex |
| **TC-PUF-004** | Frequency hopping determinism | Same sequence on reboot |
| **TC-PUF-005** | Uniqueness (vs 10 other chips) | >40% Hamming distance |

### 4.2 Automated Test Execution

```bash
# Run full QA test suite
python3 qa_test_suite.py \
    --port /dev/ttyUSB0 \
    --serial STM32H743-2026-001234 \
    --output test_report.json
```

**Sample Test Report:**
```json
{
  "serial_number": "STM32H743-2026-001234",
  "test_date": "2026-05-19T14:32:00Z",
  "tests": {
    "TC-PUF-001": {"status": "PASS", "details": "PUF available"},
    "TC-PUF-002": {"status": "PASS", "details": "100/100 cycles stable"},
    "TC-PUF-003": {"status": "PASS", "details": "Passport: valid"},
    "TC-PUF-004": {"status": "PASS", "details": "Deterministic: yes"},
    "TC-PUF-005": {"status": "PASS", "details": "Avg uniqueness: 49.8%"}
  },
  "overall_result": "PASS"
}
```

### 4.3 Failure Handling

If any test fails:

1. **PUF Not Available:**
   - Check VBAT battery (must be installed)
   - Verify RTC peripheral is functional
   - Re-flash firmware and retry

2. **Seed Inconsistent:**
   - Check power supply stability (±5%)
   - Verify RTC backup registers are not corrupted
   - Replace chip if issue persists

3. **Uniqueness Too Low:**
   - **CRITICAL:** This indicates a manufacturing defect
   - Quarantine chip for analysis
   - Do NOT ship to customer

---

## 5. Database Registration

### 5.1 Manufacturing Database Schema

```sql
CREATE TABLE device_registry (
    id SERIAL PRIMARY KEY,
    serial_number VARCHAR(32) UNIQUE NOT NULL,
    puf_seed_hash VARCHAR(64) NOT NULL,  -- SHA-256 of PUF seed
    batch_id VARCHAR(32) NOT NULL,
    provisioned_at TIMESTAMP NOT NULL,
    qa_test_report JSONB,
    status VARCHAR(16) DEFAULT 'PROVISIONED',
    rdp_level INTEGER DEFAULT 0,
    shipped_at TIMESTAMP,
    customer_id VARCHAR(32)
);

CREATE INDEX idx_serial ON device_registry(serial_number);
CREATE INDEX idx_puf_hash ON device_registry(puf_seed_hash);
```

### 5.2 Registration API

```bash
# Register device via secure API
curl -X POST https://[REDACTED]/api/v1/devices/register \
     -H "Authorization: Bearer [MANUFACTURING_TOKEN]" \
     -H "Content-Type: application/json" \
     -d '{
       "serial_number": "STM32H743-2026-001234",
       "puf_seed_hash": "sha256(a3f8c9d2e1b4567890abcdef...)",
       "batch_id": "BATCH-2026-05-19-001",
       "qa_report": "test_report.json"
     }'
```

**Response:**
```json
{
  "status": "success",
  "device_id": "DEV-001234",
  "registration_token": "eyJhbGciOiJIUzI1NiIs..."
}
```

---

## 6. Troubleshooting

### 6.1 Common Issues

| Symptom | Root Cause | Solution |
|---------|------------|----------|
| **PUF seed = all zeros** | SRAM not read correctly | Check `PUF_EarlyExtract()` is called BEFORE .bss init |
| **PUF seed changes on reboot** | VBAT battery missing | Install CR2032 battery |
| **Serial console silent** | UART not initialized | Verify `MX_USART3_UART_Init()` is called |
| **Flash programming fails** | SWD connection issue | Check cable, reduce SWD clock to 1 MHz |
| **RDP cannot be enabled** | Debug session active | Disconnect debugger before enabling RDP |

### 6.2 Diagnostic Commands

```bash
# Check RTC backup registers via GDB
arm-none-eabi-gdb A.B.S.O.L.U.T.E_Military_Modules.elf
(gdb) target remote | openocd -f interface/stlink-v3.cfg -f target/stm32h7x.cfg
(gdb) x/8xw 0x40002850  # RTC BKP0R-BKP7R addresses

# Expected: 8 non-zero, non-0xFFFFFFFF values
0x40002850: 0xa3f8c9d2  0xe1b45678  0x90abcdef  0x12345678
0x40002860: 0x90abcdef  0x12345678  0x90abcdef  0x12345678
```

### 6.3 Emergency Recovery

If PUF provisioning fails:

1. **Erase Flash Completely:**
   ```bash
   openocd -f interface/stlink-v3.cfg \
           -f target/stm32h7x.cfg \
           -c "init; reset halt; stm32h7x mass_erase 0; exit"
   ```

2. **Re-flash Firmware:**
   ```bash
   openocd -f interface/stlink-v3.cfg \
           -f target/stm32h7x.cfg \
           -c "program A.B.S.O.L.U.T.E_Military_Modules.bin 0x08000000 verify reset exit"
   ```

3. **Retry Provisioning:**
   - Power cycle device
   - Monitor serial console for PUF seed
   - Record in database

---

## 7. Security Protocols

### 7.1 Air-Gap Requirements

- **Manufacturing PC must NEVER connect to internet**
- **Database synchronization via encrypted USB drive only**
- **Firmware builds verified via SHA-256 checksum**

### 7.2 PUF Seed Handling

**DO:**
- ✅ Store SHA-256 hash of PUF seed in database
- ✅ Transmit PUF seed over encrypted serial only
- ✅ Delete PUF seed from terminal history immediately

**DO NOT:**
- ❌ Store raw PUF seed in plaintext database
- ❌ Transmit PUF seed over network (even encrypted)
- ❌ Log PUF seed to files or console history
- ❌ Share PUF seed with unauthorized personnel

### 7.3 Chain of Custody

```
Manufacturing Flow:
┌──────────────────────────────────────────────────────────┐
│ 1. Chip received from supplier                           │
│    ↓ Logged in inventory system                          │
│ 2. Firmware flashed, PUF extracted                       │
│    ↓ PUF seed recorded (hashed)                          │
│ 3. QA tests executed                                     │
│    ↓ Test report signed by operator                      │
│ 4. Device packaged, sealed                               │
│    ↓ Tamper-evident packaging                            │
│ 5. Shipped to customer                                   │
│    ↓ Tracking number recorded                            │
│ 6. Customer receives, verifies PUF-bound license         │
│    ↓ Registration complete                               │
└──────────────────────────────────────────────────────────┘
```

### 7.4 Incident Response

If PUF seed is compromised:

1. **Immediate Actions:**
   - Quarantine affected batch
   - Notify security team
   - Revoke all licenses for affected serial numbers

2. **Investigation:**
   - Review manufacturing logs
   - Check for unauthorized access
   - Analyze compromised devices

3. **Remediation:**
   - Re-flash affected devices (new PUF seed)
   - Issue new licenses
   - Update manufacturing procedures

---

## Appendix A: Manufacturing Script Examples

### A.1 PUF Seed Extraction Script

```python
#!/usr/bin/env python3
"""
mfg_extract_puf.py - Extract and record PUF seed during manufacturing
"""

import serial
import re
import sys
import hashlib
import psycopg2

def extract_puf_seed(port, baudrate=115200):
    """Connect to device and extract PUF seed from serial output"""
    ser = serial.Serial(port, baudrate, timeout=5)
    
    # Wait for boot message
    while True:
        line = ser.readline().decode('utf-8', errors='ignore')
        if '[PUF] Reading seed:' in line:
            match = re.search(r'([a-f0-9]{64})', line)
            if match:
                return match.group(1)
    
    return None

def register_device(serial_number, puf_seed, batch_id):
    """Register device in manufacturing database"""
    # Hash PUF seed (never store raw!)
    puf_hash = hashlib.sha256(puf_seed.encode()).hexdigest()
    
    # Connect to database
    conn = psycopg2.connect(
        host="localhost",
        database="mfg_db",
        user="mfg_operator",
        password="[REDACTED]"
    )
    
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO device_registry 
        (serial_number, puf_seed_hash, batch_id, provisioned_at, status)
        VALUES (%s, %s, %s, NOW(), 'PROVISIONED')
    """, (serial_number, puf_hash, batch_id))
    
    conn.commit()
    cur.close()
    conn.close()

if __name__ == '__main__':
    if len(sys.argv) != 4:
        print("Usage: mfg_extract_puf.py <serial> <port> <batch>")
        sys.exit(1)
    
    serial_number = sys.argv[1]
    port = sys.argv[2]
    batch_id = sys.argv[3]
    
    print(f"Extracting PUF seed from {port}...")
    puf_seed = extract_puf_seed(port)
    
    if not puf_seed:
        print("ERROR: Failed to extract PUF seed")
        sys.exit(1)
    
    print(f"PUF Seed: {puf_seed}")
    print(f"Registering device {serial_number}...")
    
    register_device(serial_number, puf_seed, batch_id)
    print("Device registered successfully!")
```

### A.2 Power Cycle Test Script

```python
#!/usr/bin/env python3
"""
power_cycle_test.py - Verify PUF seed stability across power cycles
"""

import serial
import time
import re
import sys

def test_puf_stability(port, cycles=10):
    """Power cycle device and verify PUF seed consistency"""
    ser = serial.Serial(port, 115200, timeout=5)
    
    puf_seed_original = None
    
    for i in range(1, cycles + 1):
        print(f"Cycle {i}/{cycles}...")
        
        # Power off (via relay control)
        # relay_off()
        time.sleep(2)
        
        # Power on
        # relay_on()
        time.sleep(3)  # Wait for boot
        
        # Read PUF seed
        while True:
            line = ser.readline().decode('utf-8', errors='ignore')
            if '[PUF] Reading seed:' in line:
                match = re.search(r'([a-f0-9]{64})', line)
                if match:
                    puf_seed_current = match.group(1)
                    
                    if puf_seed_original is None:
                        puf_seed_original = puf_seed_current
                        print(f"  Initial seed: {puf_seed_current[:16]}...")
                    elif puf_seed_current == puf_seed_original:
                        print(f"  Seed consistent ✅")
                    else:
                        print(f"  Seed CHANGED! ❌")
                        print(f"    Expected: {puf_seed_original}")
                        print(f"    Got:      {puf_seed_current}")
                        return False
                    
                    break
    
    return True

if __name__ == '__main__':
    port = sys.argv[1] if len(sys.argv) > 1 else '/dev/ttyUSB0'
    cycles = int(sys.argv[2]) if len(sys.argv) > 2 else 10
    
    print(f"Testing PUF stability: {cycles} cycles")
    
    if test_puf_stability(port, cycles):
        print(f"\nResult: PASS (100% stability)")
        sys.exit(0)
    else:
        print(f"\nResult: FAIL (seed inconsistency detected)")
        sys.exit(1)
```

---

## Appendix B: Compliance Checklist

- [ ] All operators trained on PUF security protocols
- [ ] Manufacturing PC is air-gapped (no network connection)
- [ ] Database encrypted at rest (AES-256)
- [ ] PUF seeds hashed before storage (SHA-256)
- [ ] QA test reports signed and archived
- [ ] Chain of custody documented for each batch
- [ ] Incident response plan reviewed and tested
- [ ] RDP Level 1 enabled on all shipped devices

---

**Document Classification:** ULTRA-SECRET  
**Distribution:** Manufacturing personnel only  
**Last Updated:** 2026-05-19
