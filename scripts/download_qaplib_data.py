# -*- coding: utf-8 -*-
"""
QAPLIB Real Data Downloader & Parser
=====================================
Downloads real QAPLIB instances from http://qaplib.mis.mpg.de/
Parses chr12a, chr15a, tho30 and saves to data/qaplib/

Format:
- Line 1: n (number of facilities)
- Lines 2..n+1: flow matrix (n×n)
- Lines n+2..2n+1: distance matrix (n×n)
"""
import os
import urllib.request
import sys

QAPLIB_BASE = "https://coral.ise.lehigh.edu/data-sets/qaplib/"
QAPLIB_INSTANCES = {
    "chr12a": {"n": 12, "optimal": 9552},
    "chr15a": {"n": 15, "optimal": 9178},
    "tho30": {"n": 30, "optimal": 6010},
}

OUTPUT_DIR = "data/qaplib"

def download_qaplib_instance(name):
    """Download a QAPLIB instance from the web."""
    url = f"{QAPLIB_BASE}{name}"
    print(f"Downloading {name} from {url}...")
    
    try:
        with urllib.request.urlopen(url, timeout=30) as response:
            content = response.read().decode('utf-8')
        return content
    except Exception as e:
        print(f"  ERROR: Could not download {name}: {e}")
        return None

def parse_qaplib(content, n):
    """Parse QAPLIB format into flow and distance matrices."""
    lines = content.strip().split('\n')
    idx = 0
    
    # Skip any header lines (comments, empty lines)
    while idx < len(lines):
        line = lines[idx].strip()
        if line and not line.startswith('#') and not line.startswith('%'):
            break
        idx += 1
    
    # Parse flow matrix (n×n)
    flow = []
    for i in range(n):
        row = []
        while len(row) < n and idx < len(lines):
            line = lines[idx].strip()
            if line:
                values = list(map(int, line.split()))
                row.extend(values)
                idx += 1
            else:
                idx += 1
        flow.append(row[:n])
    
    # Parse distance matrix (n×n)
    dist = []
    for i in range(n):
        row = []
        while len(row) < n and idx < len(lines):
            line = lines[idx].strip()
            if line:
                values = list(map(int, line.split()))
                row.extend(values)
                idx += 1
            else:
                idx += 1
        dist.append(row[:n])
    
    return flow, dist

def save_qaplib_instance(name, flow, dist, optimal):
    """Save parsed QAPLIB instance to file."""
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    filepath = os.path.join(OUTPUT_DIR, f"{name}.dat")
    
    with open(filepath, 'w') as f:
        f.write(f"# QAPLIB Instance: {name}\n")
        f.write(f"# Optimal solution: {optimal}\n")
        f.write(f"# Format: n, flow[n][n], dist[n][n]\n\n")
        
        n = len(flow)
        f.write(f"{n}\n\n")
        
        f.write("# Flow matrix\n")
        for row in flow:
            f.write(" ".join(map(str, row)) + "\n")
        
        f.write("\n# Distance matrix\n")
        for row in dist:
            f.write(" ".join(map(str, row)) + "\n")
    
    print(f"  Saved to {filepath}")

def main():
    print("="*80)
    print("  QAPLIB Real Data Downloader")
    print("  Downloading from: http://qaplib.mis.mpg.de/")
    print("="*80)
    
    results = {}
    
    for name, info in QAPLIB_INSTANCES.items():
        print(f"\n[{name}] n={info['n']}, optimal={info['optimal']}")
        
        content = download_qaplib_instance(name)
        if content is None:
            print(f"  SKIPPED (download failed)")
            continue
        
        flow, dist = parse_qaplib(content, info['n'])
        
        if len(flow) != info['n'] or len(dist) != info['n']:
            print(f"  ERROR: Parsed matrices have wrong size")
            print(f"    Flow: {len(flow)}×{len(flow[0]) if flow else 0}")
            print(f"    Dist: {len(dist)}×{len(dist[0]) if dist else 0}")
            continue
        
        save_qaplib_instance(name, flow, dist, info['optimal'])
        results[name] = {"flow": flow, "dist": dist, "optimal": info['optimal']}
        print(f"  SUCCESS: {len(flow)}×{len(flow[0])} matrices parsed")
    
    print("\n" + "="*80)
    print(f"  Download complete: {len(results)}/{len(QAPLIB_INSTANCES)} instances")
    print("="*80)
    
    return results

if __name__ == "__main__":
    main()
