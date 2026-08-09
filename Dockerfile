# Multi-stage build for production security
#
# Stage 0: Compile the Rust native extension (omega_core_native) for THIS
# container's own glibc/Python ABI (python:3.11-slim-bookworm, x86_64) — a
# native build, not a cross-compile, so it needs no special target beyond
# the Rust default. Found 2026-08-08: this step never existed before, so
# every deployed container silently fell back from the Rust tier (~1.3B
# ops/sec) to the WASM/Python fallback tiers (~20M/~7M ops/sec) for every
# compute call across every industry module (pharma/finance/logistics/
# government/chemistry) — a long-standing, silent production performance
# regression, not something introduced by this change.
FROM python:3.11-slim-bookworm AS rust-builder

RUN apt-get update && apt-get install -y --no-install-recommends \
    curl build-essential \
    && rm -rf /var/lib/apt/lists/*
RUN curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y --profile minimal
ENV PATH="/root/.cargo/bin:${PATH}"
RUN pip install --no-cache-dir "maturin>=1.0,<2.0"

# omega_core_native depends on the sibling aqoe_math crate via a relative
# path (core/native_extension/Cargo.toml: `aqoe_math = { path = "../aqoe_math" }`)
# — needs its own copy alongside, not just native_extension in isolation.
# (Cargo.toml/src only — not target/, which is host-OS build output.)
WORKDIR /build/core/aqoe_math
COPY core/aqoe_math/Cargo.toml core/aqoe_math/Cargo.lock ./
COPY core/aqoe_math/src ./src
WORKDIR /build/core/native_extension
COPY core/native_extension/Cargo.toml core/native_extension/Cargo.lock core/native_extension/pyproject.toml ./
COPY core/native_extension/src ./src
# .cargo/config.toml carries the target-cpu=x86-64-v3 RUSTFLAGS for this
# stage's actual build target (x86_64-unknown-linux-gnu) -- without this
# COPY it's silently absent from the build context and the flags never
# apply (confirmed missing here 2026-08-09; see the file's own comments).
COPY core/native_extension/.cargo ./.cargo
RUN maturin build --release --out /build/wheels

# Stage 1: Build dependencies
FROM python:3.11-slim-bookworm AS builder

WORKDIR /build

# Install build dependencies (lightweight — no torch/CUDA)
COPY requirements.docker.txt .
RUN pip install --prefix=/install -r requirements.docker.txt

# Install the Rust extension built in the rust-builder stage above.
COPY --from=rust-builder /build/wheels /wheels
RUN pip install --prefix=/install /wheels/*.whl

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
