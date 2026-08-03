# Multi-stage build for production security
# Stage 1: Build dependencies
FROM python:3.11-slim-bookworm AS builder

WORKDIR /build

# Install build dependencies (lightweight — no torch/CUDA)
COPY requirements.docker.txt .
RUN pip install --prefix=/install -r requirements.docker.txt

# Stage 2: Production image
FROM python:3.11-slim-bookworm

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1 \
  PYTHONUNBUFFERED=1 \
  PIP_NO_CACHE_DIR=1

# libxrender1 + libxext6: rdkit.Chem.Draw links against X11 render extensions
# for Cairo-based 2D structure rendering even in this headless container —
# without them, `from rdkit.Chem import Draw` raises ImportError at runtime
# despite `rdkit` itself importing fine (confirmed empirically 2026-08-03).
RUN apt-get update && apt-get install -y --no-install-recommends \
    libxrender1 \
    libxext6 \
    libexpat1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copy installed dependencies from builder
COPY --from=builder /install /usr/local

# Copy application code
COPY . .

# Seed databases: copy to a separate location so entrypoint can init named volume
RUN mkdir -p /app/data-seed && \
    cp data/*.db /app/data-seed/ 2>/dev/null || true

# Create non-root user with proper data directory
RUN useradd -m -s /bin/false appuser && \
    mkdir -p /app/data /app/logs && \
    chown -R appuser:appuser /app

# Make entrypoint executable
RUN chmod +x /app/docker-entrypoint.sh

USER appuser

# Expose port
EXPOSE 8000

# Health check using Python (no curl dependency)
HEALTHCHECK --interval=30s --timeout=10s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')" || exit 1

ENTRYPOINT ["/app/docker-entrypoint.sh"]
CMD ["uvicorn", "api.gateway:app", "--host", "0.0.0.0", "--port", "8000"]
