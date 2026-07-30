# Multi-stage Dockerfile for RealityForge system
FROM python:3.11-slim AS base

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    LINEAR_MATHEMATICS_ENABLED=1 \
    DETERMINISTIC_VERIFICATION=1 \
    NIST_PQC_COMPLIANT=1 \
    UKRAINIAN_LOCALIZATION=1

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    libffi-dev \
    libssl-dev \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements and install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Install additional packages for Linear Mathematics and quantum computing
RUN pip install --no-cache-dir \
    numpy>=1.24.0 \
    scipy>=1.10.0 \
    scikit-learn>=1.3.0 \
    sympy>=1.12 \
    cryptography>=41.0.0 \
    PyNaCl>=1.5.0 \
    structlog>=21.0.0 \
    psutil>=5.8.0

# Production stage
FROM base AS production

# Copy application code
COPY . .

# Create non-root user for security
RUN useradd --create-home --shell /bin/bash app \
    && chown -R app:app /app
USER app

# Expose ports for different components
EXPOSE 8000 8001 8002

# Define build argument to determine which service to run
ARG SERVICE_TYPE=quantum-engine
ENV SERVICE_TYPE=${SERVICE_TYPE}

# Health check varies by service type
HEALTHCHECK --interval=30s --timeout=30s --start-period=5s --retries=3 \
    CMD python -c "import requests; import os; port = os.environ.get('PORT', '8000'); r = requests.get(f'http://localhost:{port}/health'); exit(0 if r.status_code == 200 else 1)"

# Default to quantum engine, but can be overridden
CMD ["python", "start_quantum_engine.py"]