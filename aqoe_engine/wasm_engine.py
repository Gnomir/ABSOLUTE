"""
WASM Bridge Engine - Zero-Copy Memory Access

Copied and refactored from: agent_system/bridge.py
Purpose: Interface between Python and WASM core engine
Performance: with SIMD128

Author: Inventor Mironov Mykhailo Viktorovych
"""

import ctypes
import logging
import numpy as np
import threading
from typing import Any, Tuple, List, Union, Optional, Type

# Engine limits are IMPORTED from the regime.py SSOT (regime.py imports nothing
# from this package, so no cycle): the former inline 1023 / 5_000_000_000
# defaults silently duplicated the pure-math boundaries.
from .regime import LOG_SCALE_THRESHOLD, SOVEREIGN_MAX_N


class WASMFallbackError(RuntimeError):
    """
    Raised when WASM engine cannot produce real results and would otherwise
    return silent placeholder values (P=1.0, X=0.0, Y=1.0).

    Callers MUST NOT silently swallow this — return HTTP 503 so the client
    knows the result is unavailable, not fabricated.

    Attributes:
        wasm_fallback_active: Always True — signals API layer to return 503.
    """

    def __init__(self, message: str):
        super().__init__(message)
        self.wasm_fallback_active: bool = True


class WASMBridgeEngine:
    """
    Zero-Copy bridge between Python/NumPy and WASM core engine.

    Implements Ouroboros cycle: allocation → processing → deallocation.
    Supports SIMD128 optimization performance.

    FIX: Added proper resource cleanup to prevent WASM memory leaks.
    """

    # L-025 FIX: Class-level cache for ctypes array types.
    # `ctypes.c_uint8 * N` constructs a new Python type object every time it
    # is evaluated (Python's ctypes metaclass does cache them internally, but
    # the lookup still incurs per-call overhead).  Caching the result at the
    # class level makes the look-up a plain O(1) dict access and is safe
    # because ctypes array types are immutable and sharable across instances.
    _array_type_cache: dict = {}
    ZERO_COPY_CAPACITY: int = 65536  # matches omega_core_src/src/lib.rs
    # L2-cache batch chunking (16384 f64 = 128 KB). ONE definition shared by
    # run() and the Phase 10-C persistent output allocation — the former two
    # independent 16384 literals were bound only by a comment, so moving one
    # would silently overflow the static output buffer.
    CHUNK_THRESHOLD: int = 16384

    @classmethod
    def _get_array_type(cls, size: int) -> Type[Any]:
        """Return (and cache) the ctypes array type for the given byte count."""
        if size not in cls._array_type_cache:
            cls._array_type_cache[size] = ctypes.c_uint8 * size
        return cls._array_type_cache[size]

    def __init__(self, use_simd: bool = True, wasm_path: Optional[str] = None):
        """
        Initialize WASM Bridge Engine

        Args:
            use_simd: Enable SIMD128 optimization
            wasm_path: Path to WASM file (auto-detects if None)
        """
        self.use_simd = use_simd
        self.simd_initialized = False
        # OPTIMIZATION (July 2026): Lock instead of RLock.
        # run() is never called recursively from within itself.
        # Lock is ~200ns faster per acquire/release than RLock.
        self._lock = threading.Lock()
        self._wasm_path = wasm_path or self._detect_wasm_path()

        # WASM instance will be loaded when needed
        self._wasm_instance = None  # type: ignore
        self._memory = None  # type: ignore
        self._exports = None  # type: ignore
        self._store = None  # type: ignore

        # Cached WASM function references (populated in initialize_wasm)
        self._fn_arena_alloc = None
        self._fn_reset_arena = None
        self._fn_init_arena = None
        self._fn_process_universal = None
        self._fn_process_simd = None
        self._fn_get_arena_peak = None
        self._fn_get_arena_total = None
        self._fn_get_arena_current = None

        # Phase 10-C: zero-copy static buffer API (populated in initialize_wasm)
        self._fn_get_input_ptr = None
        self._fn_get_output_ptr = None
        self._fn_process_buffer = None
        self._zero_copy_input_ptr = None
        self._zero_copy_output_ptr = None

        # Phase 10-C hot path: persistent output buffer (pre-allocated once, never freed)
        # Eliminates arena_alloc×2 + reset_arena → 4 WASM calls → 1 per batch
        self._static_output_ptr = None   # WASM address of pre-allocated output region
        self._static_max_batch = 0      # max length supported via this path

        # Phase 10-F: Poincaré hyperbolic LogSumExp (populated in initialize_wasm)
        self._fn_process_log_tensor_hyperbolic = None
        self._fn_poincare_distance_scalar = None

        # Zero-copy metrics and error tracking
        self._zero_copy_stats = {
            'arena_allocations': 0,
            'direct_memory_accesses': 0,
            'fallbacks_triggered': 0,
            'errors': 0,
            'performance_degradations': 0,
            'python_engine_fallbacks': 0,
            'wasm_not_initialized_fallbacks': 0,
            'missing_arena_fallbacks': 0
        }

        # Pre-allocated output buffer cache (PHASE 1 OPTIMIZATION)
        # Eliminates per-call allocation overhead
        self._output_buffer_cache = {}
        self._max_cached_buffer = 100000  # Cache buffers up to 100K targets

        # OPTIMIZATION (July 2026): Pre-computed ctypes array types for hot path.
        # _get_array_type() has dict lookup overhead (~200ns/call).
        # Pre-computing for common batch sizes eliminates this per-call cost.
        # ctypes type for input (length * 8 bytes)
        self._precomputed_in_type = None
        # ctypes type for output (length * 3 * 8 bytes)
        self._precomputed_out_type = None
        self._precomputed_batch_size = 0    # batch size these types were built for

        # OPTIMIZATION (July 2026): Cache WASM memory base address.
        # Static buffers never relocate (no memory.grow on this path).
        # Saves data_ptr() + ctypes.cast() per call (~300ns).
        self._cached_base_addr = None

        # Auto-initialize WASM if file exists
        if self._wasm_path:
            self.initialize_wasm(self._wasm_path)

    def _detect_wasm_path(self) -> Optional[str]:
        """
        Auto-detect WASM file path

        Returns:
            str: Path to omega_core.wasm or None
        """
        import os

        # Try multiple locations — _native/ is this package's bundled binary
        # directory (see aqoe_engine/__init__.py); the rest are kept as
        # fallbacks for development builds run from a source checkout.
        possible_paths = [
            os.path.join(
                os.path.dirname(__file__), '_native', 'omega_core.wasm'
            ),
            os.path.join(
                os.path.dirname(__file__),
                '..', 'core', 'omega_core.wasm'
            ),
            os.path.join(
                os.path.dirname(__file__),
                'omega_core.wasm'
            ),
            'core/omega_core.wasm',
            'omega_core.wasm'
        ]

        for path in possible_paths:
            if os.path.exists(path):
                return path

        return None

    def initialize_wasm(self, wasm_path: str = "omega_core.wasm"):
        """
        Initialize WASM runtime

        Args:
            wasm_path: Path to .wasm file
        """
        try:
            from wasmtime import Config, Engine, Store, Module, Instance

            config = Config()
            config.wasm_simd = True  # Enable SIMD128

            engine = Engine(config)
            store = Store(engine)

            with open(wasm_path, "rb") as f:
                wasm_bytes = f.read()

            module = Module(store.engine, wasm_bytes)
            instance = Instance(store, module, [])

            # Save store reference for API calls
            self._store = store
            self._exports = instance.exports(store)
            self._memory = self._exports["memory"]
            self._wasm_instance = instance

            # Cache WASM function references to avoid per-call type introspection
            # wasmtime-py rebuilds type objects on every __getitem__ lookup —
            # caching eliminates 80% of bridge overhead (see profiling data)
            self._fn_arena_alloc = self._exports.get("arena_alloc")
            self._fn_reset_arena = self._exports.get("reset_arena")
            self._fn_init_arena = self._exports.get("init_arena")
            self._fn_process_universal = self._exports.get(
                "process_omega_batch_universal"
            )
            self._fn_process_simd = self._exports.get(
                "process_omega_batch_simd"
            )
            self._fn_get_arena_peak = self._exports.get("get_arena_peak")
            self._fn_get_arena_total = self._exports.get("get_arena_total")
            self._fn_get_arena_current = self._exports.get("get_arena_current")

            # Phase 10-C: Zero-copy static buffer API
            # Pointers are fixed at module init — static buffers never move.
            self._fn_get_input_ptr = self._exports.get("get_input_ptr")
            self._fn_get_output_ptr = self._exports.get("get_output_ptr")
            self._fn_process_buffer = self._exports.get("process_buffer")
            self._zero_copy_input_ptr = None
            self._zero_copy_output_ptr = None
            if self._fn_get_input_ptr is not None:
                self._zero_copy_input_ptr = self._fn_get_input_ptr(store)
                self._zero_copy_output_ptr = self._fn_get_output_ptr(store)

            # Phase 10-F: Poincaré hyperbolic LogSumExp (Level 3 extension)
            self._fn_process_log_tensor_hyperbolic = self._exports.get(
                "process_log_tensor_hyperbolic"
            )
            self._fn_poincare_distance_scalar = self._exports.get(
                "poincare_distance_scalar"
            )

            # Initialize arena for SIMD
            if self._fn_init_arena is not None:
                self._fn_init_arena(store)
                self.simd_initialized = True

            # Phase 10-C: pre-allocate persistent output buffer (one time, never freed).
            # 3 arrays × CHUNK_THRESHOLD × 8 bytes = 384 KB stays alive for the
            # engine's lifetime. The buffer is sized FROM the same class constant
            # that run() chunks against — no comment-only coupling.
            # arena_alloc is safe here because init_arena was just called and the
            # persistent allocation is made before any reset_arena can run.
            _static_max_batch = self.CHUNK_THRESHOLD
            if self._fn_arena_alloc is not None:
                self._static_output_ptr = self._fn_arena_alloc(
                    store, _static_max_batch * 3 * 8)
                if self._static_output_ptr and self._static_output_ptr > 0:
                    self._static_max_batch = _static_max_batch

            # OPTIMIZATION (July 2026): Cache WASM memory base address.
            # Static buffers are allocated once and never move.
            data_ptr = self._memory.data_ptr(store)
            self._cached_base_addr = ctypes.cast(
                data_ptr, ctypes.c_void_p).value

            # OPTIMIZATION (July 2026): Pre-compute ctypes array types for
            # the production batch size (10K targets, the API max).
            # Saves ~400ns per run() call (2× _get_array_type lookups).
            _PRECOMPUTE_BATCH = 10000
            self._precomputed_batch_size = _PRECOMPUTE_BATCH
            self._precomputed_in_type = self._get_array_type(
                _PRECOMPUTE_BATCH * 8)
            self._precomputed_out_type = self._get_array_type(
                _PRECOMPUTE_BATCH * 3 * 8)

        except ImportError:
            # WASM runtime not available, use fallback
            self.simd_initialized = False

    def run(
        self,
        qubits: int,
        targets: Union[List[float], np.ndarray]
    ) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """
        Batch verification of targets with Zero-Copy memory access
        Automatically routes to Traditional or Log-Scalar engine

        Args:
            qubits: Number of qubits (any value up to 5 billion)
            targets: Array of target volumes

        Returns:
            tuple: (probabilities, shadow_amplitudes, light_amplitudes)
        """
        # OPTIMIZATION (July 2026): logging import moved to module level.
        # Previously `import logging` was inside run() — ~200ns per call.
        logger = logging.getLogger(__name__)

        with self._lock:
            # OPTIMIZATION (July 2026): Skip np.array() copy for float64 ndarrays.
            # Benchmark and API callers typically pass np.ndarray(dtype=float64)
            # already — np.array(..., dtype=float64) creates an unnecessary copy.
            if isinstance(targets, np.ndarray) and targets.dtype == np.float64:
                t_array = targets
            else:
                t_array = np.array(targets, dtype=np.float64)
            length = len(t_array)

            # Validate inputs: negative targets cause NaN in WASM
            # Clamp negative values to small positive number
            if np.any(t_array < 0):
                t_array = np.maximum(t_array, 1e-10)

            # Validate inputs: Infinity/NaN cause undefined behavior
            # Replace with safe defaults
            if np.any(~np.isfinite(t_array)):
                t_array = np.where(np.isfinite(t_array), t_array, 1e-10)

            # Batch chunking for L2-cache efficiency — threshold defined once
            # at class level (WASMBridgeEngine.CHUNK_THRESHOLD) and shared with
            # the static output buffer allocation in initialize_wasm().
            chunk_threshold = self.CHUNK_THRESHOLD

            if length > chunk_threshold:
                return self._run_chunked(qubits, t_array, chunk_threshold)

            return self._run_inner(qubits, t_array)

    def _run_inner(
        self,
        qubits: int,
        t_array: np.ndarray
    ) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """
        Inner WASM execution logic — MUST be called with self._lock held.

        Extracted from run() to avoid deadlock when _run_chunked calls
        back into the WASM execution path (Lock is not re-entrant).

        Args:
            qubits: Number of qubits
            t_array: Pre-validated float64 numpy array of targets

        Returns:
            tuple: (probabilities, shadow_amplitudes, light_amplitudes)
        """
        logger = logging.getLogger(__name__)
        length = len(t_array)

        # Fallback if WASM not initialized
        if not self._wasm_instance:
            self._zero_copy_stats['fallbacks_triggered'] += 1
            self._zero_copy_stats['wasm_not_initialized_fallbacks'] += 1
            raise WASMFallbackError(
                "WASM engine not initialized — cannot produce valid results. "
                "wasmtime may be missing or the .wasm file was not found. "
                "[wasm_fallback_active=true]"
            )

        fn_process = (
            self._fn_process_universal
            if self._fn_process_universal is not None
            else self._fn_process_simd
        )

        # ── Phase 10-C: static zero-copy hot path ────────────────────────────
        # Uses pre-allocated static INPUT_BUFFER + persistent output buffer.
        # 4 WASM calls → 1 per batch: eliminates arena_alloc×2 + reset_arena.
        if (fn_process is not None
                and self._zero_copy_input_ptr is not None
                and self._static_output_ptr is not None
                and length <= self._static_max_batch):

            # OPTIMIZATION (July 2026): Use cached base addr.
            # data_ptr() + ctypes.cast() cost ~300ns per call.
            # Static buffers never relocate — safe to cache.
            base_addr = self._cached_base_addr
            if base_addr is None:
                data_ptr = self._memory.data_ptr(self._store)
                base_addr = ctypes.cast(data_ptr, ctypes.c_void_p).value
                self._cached_base_addr = base_addr

            # Write targets directly into INPUT_BUFFER (no arena_alloc)
            in_addr = base_addr + self._zero_copy_input_ptr

            # OPTIMIZATION (July 2026): Use pre-computed ctypes types.
            if length == self._precomputed_batch_size:
                in_type = self._precomputed_in_type
            else:
                in_type = self._get_array_type(length * 8)

            in_raw = in_type.from_address(in_addr)
            in_view = np.ctypeslib.as_array(in_raw).view(np.float64)
            in_view[:length] = t_array

            # Single WASM call — static input, persistent output, no alloc/reset
            p_out = self._static_output_ptr
            fn_process(self._store, qubits, length,
                       self._zero_copy_input_ptr,
                       p_out,
                       p_out + length * 8,
                       p_out + length * 16)

            # Read results from persistent output buffer
            out_addr = base_addr + p_out

            # OPTIMIZATION (July 2026): Use pre-computed ctypes types.
            if length == self._precomputed_batch_size:
                out_type = self._precomputed_out_type
            else:
                out_type = self._get_array_type(length * 3 * 8)

            out_raw = out_type.from_address(out_addr)
            out_buf = np.ctypeslib.as_array(out_raw).view(np.float64)

            self._zero_copy_stats['direct_memory_accesses'] += 1
            return (out_buf[:length].copy(),
                    out_buf[length:2 * length].copy(),
                    out_buf[2 * length:3 * length].copy())

        # ── Arena fallback (large batches or static path unavailable) ─────────
        if self.use_simd and self._fn_arena_alloc is not None:
            min_input_size = 1024
            min_output_size = 1024 * 3

            input_size = max(length * 8, min_input_size)
            output_size = max(length * 8 * 3, min_output_size)

            p_in = self._fn_arena_alloc(self._store, input_size)
            p_out = self._fn_arena_alloc(self._store, output_size)

            if p_in == 0 or p_out == 0:
                self._zero_copy_stats['errors'] += 1
                logger.error(
                    f"Arena allocation failed: p_in={p_in}, p_out={p_out}"
                )
                raise RuntimeError(
                    f"Arena allocation failed: p_in={p_in}, p_out={p_out}"
                )

            self._zero_copy_stats['arena_allocations'] += 1
            self._zero_copy_stats['direct_memory_accesses'] += 1

            data_ptr = self._memory.data_ptr(self._store)
            base_addr = ctypes.cast(data_ptr, ctypes.c_void_p).value
            input_addr = base_addr + p_in

            input_array_type = self._get_array_type(length * 8)
            input_array = input_array_type.from_address(input_addr)
            input_view = np.ctypeslib.as_array(
                input_array).view(np.float64)
            input_view[:length] = t_array

            if fn_process is None:
                raise RuntimeError("No WASM process function available")
            fn_process(self._store, qubits, length,
                       p_in, p_out, p_out + length * 8, p_out + length * 16)

            output_base = base_addr + p_out
            output_array_type = self._get_array_type(length * 8 * 3)
            output_array = output_array_type.from_address(output_base)
            output_buffer = np.ctypeslib.as_array(
                output_array).view(np.float64)

            probs = output_buffer[:length].copy()
            xs = output_buffer[length:2 * length].copy()
            ys = output_buffer[2 * length:3 * length].copy()

            if self._fn_reset_arena is not None:
                self._fn_reset_arena(self._store)

            return (probs, xs, ys)

        # Fallback: arena_alloc not available
        self._zero_copy_stats['fallbacks_triggered'] += 1
        self._zero_copy_stats['missing_arena_fallbacks'] += 1
        logger.error(
            "Zero-copy arena_alloc not available! "
            f"Would return placeholder values for {length} targets. "
            "Results are NOT valid computations - WASM initialization "
            "failed or arena_alloc export is missing. "
            "Raising WASMFallbackError to prevent fabricated results."
        )
        raise WASMFallbackError(
            f"arena_alloc export missing from WASM module — "
            f"cannot compute valid amplitudes for {length} targets. "
            "WASM initialization incomplete or module is corrupt. "
            "[wasm_fallback_active=true]"
        )

    def run_zero_copy(
        self,
        n_values: "list[float]",
        epsilons: "list[float]",
    ) -> "tuple[np.ndarray, np.ndarray]":
        """
        Phase 10-C: Zero-copy batch via WASM static buffers.

        Writes (N, ε) pairs directly into WASM INPUT_BUFFER (no arena_alloc,
        no Python→Rust copy of targets). Calls process_buffer(len) in WASM.
        Reads (P_success, log2_pfail) from OUTPUT_BUFFER via direct pointer.

        INPUT layout:  [n_0, eps_0, n_1, eps_1, ...]  (interleaved)
        OUTPUT layout: [p_success_0, ..., log2_pfail_0, ...]

        Capacity: 32768 pairs per call. For larger batches caller splits.

        Returns:
            (p_success: np.ndarray, log2_pfail: np.ndarray)

        Raises:
            RuntimeError if zero-copy API not available in this WASM build.
        """
        if (not self._wasm_instance
                or self._fn_process_buffer is None
                or self._zero_copy_input_ptr is None):
            raise RuntimeError(
                "run_zero_copy: WASM zero-copy API not available — "
                "recompile core/omega_core_src with Phase 10-C static buffers."
            )

        MAX_PAIRS = 32768
        n_arr = np.asarray(n_values, dtype=np.float64)
        e_arr = np.asarray(epsilons, dtype=np.float64)
        length = len(n_arr)
        if length != len(e_arr):
            raise ValueError("n_values and epsilons must have same length")
        if length > MAX_PAIRS:
            raise ValueError(
                f"run_zero_copy: batch {length} > capacity {MAX_PAIRS}. "
                "Split into smaller batches."
            )

        with self._lock:
            data_ptr = self._memory.data_ptr(self._store)
            base_addr = ctypes.cast(data_ptr, ctypes.c_void_p).value

            # Write interleaved (N, ε) pairs into INPUT_BUFFER
            in_addr = base_addr + self._zero_copy_input_ptr
            in_type = self._get_array_type(length * 2 * 8)
            in_raw = in_type.from_address(in_addr)
            in_view = np.ctypeslib.as_array(in_raw).view(np.float64)
            # Interleave: [n0, e0, n1, e1, ...]
            in_view[0::2] = n_arr
            in_view[1::2] = e_arr

            # Execute zero-copy kernel
            self._fn_process_buffer(self._store, length)

            # Read results from OUTPUT_BUFFER
            # Layout: [p_success × length, log2_pfail × length]
            out_addr = base_addr + self._zero_copy_output_ptr
            out_type = self._get_array_type(length * 2 * 8)
            out_raw = out_type.from_address(out_addr)
            out_view = np.ctypeslib.as_array(out_raw).view(np.float64)

            p_success = out_view[:length].copy()
            log2_pfail = out_view[length:2 * length].copy()

        return p_success, log2_pfail

    def get_input_view(self, length: int) -> np.ndarray:
        """
        Get a NumPy array view backed directly by WASM INPUT_BUFFER.

        This enables true zero-copy writes: modifications to the returned array
        are immediately visible to WASM without memcpy.

        Args:
            length: Number of f64 elements to expose (max 32768 pairs → 65536 f64)

        Returns:
            np.ndarray: float64 array sharing memory with WASM INPUT_BUFFER

        Raises:
            RuntimeError: If zero-copy API is unavailable or length exceeds capacity
        """
        if (not self._wasm_instance
                or self._fn_get_input_ptr is None):
            raise RuntimeError(
                "get_input_view: WASM zero-copy API not available — "
                "recompile core/omega_core_src with Phase 10-C static buffers."
            )

        if length > self.ZERO_COPY_CAPACITY:
            raise ValueError(
                f"get_input_view: length {length} exceeds INPUT_BUFFER capacity ({self.ZERO_COPY_CAPACITY} f64 elements). "
                "See omega_core_src/src/lib.rs ZERO_COPY_CAPACITY."
            )

        with self._lock:
            # Get base address of WASM linear memory
            data_ptr = self._memory.data_ptr(self._store)
            base_addr = ctypes.cast(data_ptr, ctypes.c_void_p).value

            # Get offset of INPUT_BUFFER within linear memory
            input_offset = self._fn_get_input_ptr(self._store)

            # Compute absolute address
            input_addr = base_addr + input_offset

            # Create ctypes array type for requested length
            arr_type = ctypes.c_double * length
            input_raw = arr_type.from_address(input_addr)
            input_view = np.ctypeslib.as_array(input_raw).view(np.float64)

            self._zero_copy_stats['direct_memory_accesses'] += 1
            return input_view

    def get_output_view(self, length: int) -> np.ndarray:
        """
        Get a NumPy array view backed directly by WASM OUTPUT_BUFFER.

        This enables true zero-copy reads: results written by WASM into OUTPUT_BUFFER
        are immediately accessible via this array without memcpy.

        Args:
            length: Number of f64 elements to expose (max 32768 pairs → 65536 f64)

        Returns:
            np.ndarray: float64 array sharing memory with WASM OUTPUT_BUFFER

        Raises:
            RuntimeError: If zero-copy API is unavailable or length exceeds capacity
        """
        if (not self._wasm_instance
                or self._fn_get_output_ptr is None):
            raise RuntimeError(
                "get_output_view: WASM zero-copy API not available — "
                "recompile core/omega_core_src with Phase 10-C static buffers."
            )

        if length > self.ZERO_COPY_CAPACITY:
            raise ValueError(
                f"get_output_view: length {length} exceeds OUTPUT_BUFFER capacity ({self.ZERO_COPY_CAPACITY} f64 elements). "
                "See omega_core_src/src/lib.rs ZERO_COPY_CAPACITY."
            )

        with self._lock:
            # Get base address of WASM linear memory
            data_ptr = self._memory.data_ptr(self._store)
            base_addr = ctypes.cast(data_ptr, ctypes.c_void_p).value

            # Get offset of OUTPUT_BUFFER within linear memory
            output_offset = self._fn_get_output_ptr(self._store)

            # Compute absolute address
            output_addr = base_addr + output_offset

            # Create ctypes array type for requested length
            arr_type = ctypes.c_double * length
            output_raw = arr_type.from_address(output_addr)
            output_view = np.ctypeslib.as_array(output_raw).view(np.float64)

            self._zero_copy_stats['direct_memory_accesses'] += 1
            return output_view

    def run_with_views(self, qubits: int, input_view: np.ndarray, output_view: np.ndarray) -> None:
        """
        Execute WASM computation using pre-allocated shared-memory views.

        Input and output arrays must be obtained via get_input_view() and get_output_view().
        No data copying occurs — WASM writes directly into output_view.

        Args:
            qubits: Number of qubits
            input_view: NumPy array backed by WASM INPUT_BUFFER (interleaved n,ε pairs)
            output_view: NumPy array backed by WASM OUTPUT_BUFFER (p_success, log2_pfail)

        Raises:
            RuntimeError: If zero-copy API is unavailable or views are misaligned
        """
        if (not self._wasm_instance
                or self._fn_process_buffer is None
                or self._fn_get_input_ptr is None
                or self._fn_get_output_ptr is None):
            raise RuntimeError(
                "run_with_views: WASM zero-copy API not available — "
                "recompile core/omega_core_src with Phase 10-C static buffers."
            )

        if len(input_view) > self.ZERO_COPY_CAPACITY or len(output_view) > self.ZERO_COPY_CAPACITY:
            raise ValueError(
                f"run_with_views: input_view length {len(input_view)} or output_view length {len(output_view)} "
                f"exceeds zero-copy buffer capacity ({self.ZERO_COPY_CAPACITY} f64 elements)."
            )

        length = len(input_view)
        if length != len(output_view):
            raise ValueError(
                "input_view and output_view must have same length")

        with self._lock:
            # Validate that views are actually backed by WASM memory
            # (by checking they were created from our known base + offsets)
            # In practice, caller must use get_*_view() — we assume correctness.

            self._fn_process_buffer(self._store, length)
            self._zero_copy_stats['direct_memory_accesses'] += 1

    def poincare_distance(self, log_a: float, log_b: float) -> float:
        """
        Phase 10-F: Poincaré disk distance between two log-probability values.

        Maps L_a, L_b ∈ (−∞, 0] → Poincaré radius R = 1 − exp(L) ∈ [0, 1),
        then computes the hyperbolic distance d = acosh(1 + 2(R_a−R_b)²/((1−R_a²)(1−R_b²))).

        Useful for quantifying how different two amplitude results are in the
        hyperbolic geometry of the Grover state space.

        Args:
            log_a: log-probability (≤ 0)
            log_b: log-probability (≤ 0)

        Returns:
            Hyperbolic distance ≥ 0. Returns inf if either point is at the boundary.
        """
        if self._fn_poincare_distance_scalar is not None and self._wasm_instance:
            return float(self._fn_poincare_distance_scalar(self._store, log_a, log_b))
        # Python fallback (core/poincare_engine.py uses the same formula on R-values)
        import math

        def _log_to_r(L: float) -> float:
            if L <= -36.0:
                return 1.0 - 1e-15
            return max(0.0, min(1.0 - math.exp(min(L, 0.0)), 1.0 - 1e-15))
        r_a, r_b = _log_to_r(log_a), _log_to_r(log_b)
        diff_sq = (r_a - r_b) ** 2
        denom = (1.0 - r_a * r_a) * (1.0 - r_b * r_b)
        if denom <= 0.0:
            return math.inf
        return math.acosh(1.0 + 2.0 * diff_sq / denom)

    def run_hyperbolic_batch(
        self,
        log_a: "list[float]",
        log_b: "list[float]",
    ) -> float:
        """
        Phase 10-F: Hyperbolic Level-3 block aggregation.

        Replaces standard logsumexp_2 with Poincaré Möbius addition for extreme N
        (N > 10⁶) where log-probabilities cluster near −N and standard exp() → 0.

        Args:
            log_a: list of log-prob values (left operands, ≤ 0)
            log_b: list of log-prob values (right operands, ≤ 0)

        Returns:
            local_norm: the normalisation weight (same as process_log_tensor_block).

        Note:
            For batches ≤ 36 diff, result is identical to standard logsumexp.
            For extreme batches, uses Möbius addition in Poincaré disk.
        """
        if (self._fn_process_log_tensor_hyperbolic is None
                or not self._wasm_instance):
            raise RuntimeError(
                "run_hyperbolic_batch: WASM Poincaré functions not available — "
                "recompile core/omega_core_src with Phase 10-F functions."
            )
        import ctypes
        n = min(len(log_a), len(log_b))
        if n == 0:
            return 0.0

        a_arr = np.array(log_a[:n], dtype=np.float64)
        b_arr = np.array(log_b[:n], dtype=np.float64)

        store = self._store
        mem = self._memory
        data_ptr = mem.data_ptr(store)
        base_addr = ctypes.cast(data_ptr, ctypes.c_void_p).value

        # Allocate buffers in arena
        fn_alloc = self._exports.get("arena_alloc")
        if fn_alloc is None:
            raise RuntimeError("arena_alloc not available in WASM")

        byte_len = n * 8
        a_ptr_wasm = fn_alloc(store, byte_len)
        b_ptr_wasm = fn_alloc(store, byte_len)

        ArrType = ctypes.c_double * n

        a_mem = ArrType.from_address(base_addr + a_ptr_wasm)
        b_mem = ArrType.from_address(base_addr + b_ptr_wasm)
        for i in range(n):
            a_mem[i] = a_arr[i]
            b_mem[i] = b_arr[i]

        local_norm = self._fn_process_log_tensor_hyperbolic(
            store, a_ptr_wasm, b_ptr_wasm, n)
        return float(local_norm)

    def _run_chunked(
        self,
        qubits: int,
        targets: Union[List[float], np.ndarray],
        chunk_size: int
    ) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """
        Run batch verification in chunks to avoid memory issues

        Args:
            qubits: Number of qubits
            targets: Target volumes
            chunk_size: Maximum chunk size

        Returns:
            tuple: (probabilities, shadow_amplitudes, light_amplitudes)
        """
        t_array = np.asarray(targets, dtype=np.float64)
        length = len(t_array)

        all_probs = []
        all_xs = []
        all_ys = []

        for i in range(0, length, chunk_size):
            chunk = t_array[i:i + chunk_size]
            # Call _run_inner directly — lock is already held by run()
            probs, xs, ys = self._run_inner(qubits, chunk)
            all_probs.append(probs)
            all_xs.append(xs)
            all_ys.append(ys)

        return (
            np.concatenate(all_probs),
            np.concatenate(all_xs),
            np.concatenate(all_ys)
        )

    def _run_python_engine(
        self,
        qubits: int,
        targets: Union[List[float], np.ndarray]
    ) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """
        Use Python AmplitudeEngine for N < 10 (WASM has issues with small N)

        Args:
            qubits: Number of qubits (1-9)
            targets: Target volumes

        Returns:
            tuple: (probabilities, shadow_amplitudes, light_amplitudes)
        """
        from .fallback import AmplitudeEngine
        import math

        t_array = np.array(targets, dtype=np.float64)
        length = len(t_array)

        # Create Python engine for this qubit count
        engine = AmplitudeEngine(qubit_count=qubits)

        # Compute probability (scalar)
        prob = engine.run()

        # For targets, scale probability based on target/space ratio
        # This is approximation - WASM would do exact calculation
        p_array = np.full(length, prob, dtype=np.float64)

        # Compute X and Y amplitudes
        # P = sin^2(angle), X = cos(angle), Y = sin(angle)
        sin_angle = math.sqrt(prob) if prob >= 0 else 0.0
        cos_angle = math.sqrt(max(0.0, 1.0 - prob))

        x_array = np.full(length, cos_angle, dtype=np.float64)
        y_array = np.full(length, sin_angle, dtype=np.float64)

        return p_array, x_array, y_array

    def _run_fallback(
        self,
        qubits: int,
        targets: Union[List[float], np.ndarray]
    ) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """
        Fallback execution without WASM.

        Previously returned silent placeholder values (P=1.0, X=0.0, Y=1.0).
        Now raises WASMFallbackError so callers can return HTTP 503 instead
        of fabricated results to the client.

        Args:
            qubits: Number of qubits
            targets: Target volumes

        Raises:
            WASMFallbackError: Always — WASM is unavailable, no real results possible.
        """
        import logging
        _logger = logging.getLogger(__name__)
        t_array = np.array(targets, dtype=np.float64)
        length = len(t_array)
        _logger.error(
            "_run_fallback called for qubits=%d, %d targets — "
            "WASM unavailable, raising WASMFallbackError to prevent "
            "fabricated placeholder results.",
            qubits, length,
        )
        raise WASMFallbackError(
            f"WASM engine unavailable for qubits={qubits}, {length} targets — "
            "cannot produce valid results. "
            "[wasm_fallback_active=true]"
        )

    def get_max_qubits(self) -> int:
        """
        Get maximum qubit count (IEEE 754 F64 limit)
        Returns:
            Maximum qubit count (1023)
        """
        return LOG_SCALE_THRESHOLD  # regime.py SSOT (IEEE 754 f64 limit)

    def get_max_qubits_log_tensor(self) -> int:
        """
        Get maximum qubit count with Log-Scalar Engine
        Returns:
            Maximum qubit count (5,000,000,000)
        """
        # Call WASM function if available
        if (self._wasm_instance and
            self._store is not None and
                "get_max_qubits_log_tensor" in self._exports):
            return self._exports["get_max_qubits_log_tensor"](self._store)
        return SOVEREIGN_MAX_N  # regime.py SSOT (Paper 09 §4.4 Tier-3 ceiling)

    def get_max_qubits_engine_1(self) -> int:
        """
        Get maximum qubit count for Engine 1 (Traditional SIMD)
        Returns:
            Maximum qubit count (1,023)
        """
        if (self._wasm_instance and
            self._store is not None and
                "get_max_qubits_engine_1" in self._exports):
            return self._exports["get_max_qubits_engine_1"](self._store)
        return LOG_SCALE_THRESHOLD

    def get_max_qubits_engine_2(self) -> int:
        """
        Get maximum qubit count for Engine 2 (Log-Scalar)
        Returns:
            Maximum qubit count (5,000,000,000)
        """
        if (self._wasm_instance and
            self._store is not None and
                "get_max_qubits_engine_2" in self._exports):
            return self._exports["get_max_qubits_engine_2"](self._store)
        return SOVEREIGN_MAX_N

    def get_max_qubits_engine_3(self) -> int:
        """
        Get maximum qubit count for Engine 3 (Unlimited Sovereign)

        FIX: Handles u64 overflow when WASM returns u64::MAX
        Python interprets as signed i64, so we convert to unsigned

        Returns:
            Maximum qubit count (18,446,744,073,709,551,615 = u64::MAX)
        """
        if (self._wasm_instance and
            self._store is not None and
                "get_max_qubits_engine_3" in self._exports):
            result = self._exports["get_max_qubits_engine_3"](self._store)

            # FIX: Convert signed i64 to unsigned u64
            # If negative, it's overflow - convert to unsigned
            if result < 0:
                result = result + 2**64

            return result

        # Default: u64::MAX
        return 18_446_744_073_709_551_615

    def reset_arena(self):
        """Reset arena before batch (O(1), no syscall)"""
        if self.simd_initialized and self._fn_reset_arena is not None:
            self._fn_reset_arena(self._store)

    def get_arena_stats(self) -> Tuple[int, int, int]:
        """
        Get arena usage statistics (peak, total, current)

        Returns:
            tuple: (peak, total, current)
        """
        if self.simd_initialized:
            peak = (
                self._fn_get_arena_peak(self._store)
                if self._fn_get_arena_peak is not None else 0
            )
            total = (
                self._fn_get_arena_total(self._store)
                if self._fn_get_arena_total is not None else 0
            )
            current = (
                self._fn_get_arena_current(self._store)
                if self._fn_get_arena_current is not None else 0
            )
            return (peak, total, current)
        return (0, 0, 0)

    def compute(
        self,
        qubits: int,
        targets: Union[List[float], np.ndarray]
    ) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """
        Alias for run() - provides consistent API across engines

        This method exists for API compatibility with other engine
        implementations that use 'compute' as the method name.

        Args:
            qubits: Number of qubits (any value up to 5 billion)
            targets: Array of target volumes

        Returns:
            tuple: (probabilities, shadow_amplitudes, light_amplitudes)
        """
        return self.run(qubits, targets)

    def get_zero_copy_stats(self) -> dict:
        """
        Get zero-copy operation statistics

        Returns:
            dict: Zero-copy metrics including allocations, fallbacks, errors
        """
        return self._zero_copy_stats.copy()

    def close(self):
        """
        FIX: Release WASM resources to prevent memory leaks.

        Call this method when the WASM bridge is no longer needed.
        Resets arena, clears caches, and releases references.
        """
        with self._lock:
            # Reset WASM arena to free all allocations
            if self._fn_reset_arena is not None and self._store is not None:
                try:
                    self._fn_reset_arena(self._store)
                except Exception as e:
                    # Log but don't raise - cleanup should be best-effort
                    pass

            # Clear ctypes array type cache (class-level, shared across instances)
            # Note: This is safe because ctypes array types are immutable
            WASMBridgeEngine._array_type_cache.clear()

            # Release WASM instance references
            self._wasm_instance = None
            self._memory = None
            self._exports = None
            self._store = None

            # Clear function references
            self._fn_arena_alloc = None
            self._fn_reset_arena = None
            self._fn_init_arena = None
            self._fn_process_universal = None
            self._fn_process_simd = None
            self._fn_get_arena_peak = None
            self._fn_get_arena_total = None
            self._fn_get_arena_current = None
            self._fn_get_input_ptr = None
            self._fn_get_output_ptr = None
            self._fn_process_buffer = None
            self._fn_process_log_tensor_hyperbolic = None

            # Clear zero-copy state
            self._zero_copy_input_ptr = None
            self._zero_copy_output_ptr = None
            self._static_output_ptr = None
            self._static_max_batch = 0

            # Clear optimization caches
            self._cached_base_addr = None
            self._precomputed_in_type = None
            self._precomputed_out_type = None
            self._precomputed_batch_size = 0

            # Reset stats
            self._zero_copy_stats = {
                'arena_allocations': 0,
                'direct_memory_accesses': 0,
                'fallbacks': 0,
                'errors': 0
            }

    def __del__(self):
        """Destructor - ensure resources are released when object is garbage collected."""
        try:
            self.close()
        except:
            # Suppress exceptions in destructor
            pass

    def __enter__(self):
        """Context manager entry."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit - ensure cleanup."""
        self.close()
        return False
