# RealityForge Pricing Catalog Integration

## Overview
This document describes the integration of the RealityForge pricing catalog with the web interface and chat assistant. The system enables automatic service recommendations and pricing information delivery through the RealityForge chat interface.

## Components

### 1. Pricing Catalog (`pricing_catalog.json`)
- Contains comprehensive service information with pricing, descriptions, and technical details
- Organized by segments: Formal Verification, Quantum Optimization, Digital Specnaz Agents, Data Protection & Privacy, and Expert Support
- Each service includes code, price, complexity (O(√N)), and mathematical certainty (100%)

### 2. Pricing Module (`pricing_module.py`)
- Handles service lookups, recommendations, and pricing calculations
- Provides API for natural language queries about services
- Calculates bundle prices with volume discounts
- Maps common queries to relevant services

### 3. Web Server Integration (`website/server.py`)
- Adds `/api/pricing-query` endpoint for chat interface
- Integrates pricing assistant with HTTP request handling
- Maintains token balance and HWID security checks
- Provides catalog availability information via `/api/pricing-catalog`

### 4. Chat Interface Integration (`website/public/chat/script.js`)
- Detects pricing-related queries in user input
- Calls pricing API to retrieve relevant service information
- Displays pricing information in chat format
- Maintains token balance and action cost tracking

## API Endpoints

### POST /api/pricing-query
- Accepts JSON payload: `{"query": "your query here"}`
- Returns service recommendations based on query
- Example response:
```json
{
  "response": "Based on your query, here are relevant RealityForge services...",
  "query": "My software slows down on large matrices",
  "status": "success"
}
```

### GET /api/token-balance
- Returns current user token balance
- Requires HWID authorization
- Example response:
```json
{
  "balance": 90,
  "hwid": "ABCDEF1234567890",
  "status": "success"
}
```

### GET /api/pricing-catalog
- Returns catalog availability information
- Example response:
```json
{
  "status": "available",
  "message": "Pricing catalog available via pricing-query API",
  "catalog_features": [...]
}
```

## Service Segments

### 1. Formal Verification (Core Security)
- **Deterministic Logical Audit** ($10/action): Logic error detection
- **Mathematical Passport Generation** ($25/document): Formal security proofs
- **Matrix Computation Verification** ($30/system): Accuracy verification
- **NIST Post-Quantum Cryptography Audit** ($100/audit): Compliance verification

### 2. Quantum Optimization (Performance)
- **Fractal Code Refactoring** ($50/block): Radical acceleration
- **Transcendent Mathematical Processing** ($40/request): Simplified computations
- **RAM Resource Optimization** ($20/session): Low-resource optimization

### 3. Digital Specnaz Agents (Autonomous Ops)
- **Mission Sentinel** ($15/scan): Anomaly detection
- **Autonomous Quantum Patch** ($45/fix): Self-patching systems
- **Dependencies Sanitation** ($5/library): Third-party verification

### 4. Data Protection & Privacy (DLP)
- **HWID Binding** ($15/device): Hardware-specific access
- **Steganographic Water Marking** ($20/file): Invisible marking
- **Total Seclusion Mode** ($200/month or $50/session): Maximum isolation

### 5. Expert Support (Consulting)
- **Oracle Anomaly Interpretation** ($20/request): Human-readable explanations
- **RealityForge Architectural Design** ($150/hour): Integration consulting

## Integration Features

### Natural Language Processing
The system recognizes common queries and maps them to relevant services:
- "slow" → Fractal Refactoring, Transcendent Processing
- "security" → Audits, Sentinel, PQC services
- "AI/ML" → Adversarial testing, bias detection
- "verify" → Logical audits, matrix verification

### Bundle Pricing
- Volume discounts applied automatically (up to 25%)
- Mathematical advantage highlighted (50-65% performance gains)
- Recommendations bundled for convenience

### Token Integration
- Service costs deducted from user token balance
- Real-time balance updates
- Insufficient funds handling

## Mathematical Foundation
All services are built on Linear Mathematics with O(√N) complexity, ensuring:
- Mathematical certainty (100% deterministic verification)
- Post-Quantum Cryptography compliance
- Zero Trust architecture
- Air-Gap readiness
- Digital Specnaz Agents coordination