# CSR SpMV Engine — Винахід 2: Manifold Core

**Автор:** Винахідник Миронов Михайло Вікторович
**Модулі:** `core/csr_qubo.py`, `core/amplitude_variable_selector.py`, `core/theta_lut.py`
**Класифікація:** ULTRA-SECRET
**Дата:** Серпень 2026
**Версія:** 8.0.0 (CSR-SpMV Full Integration)
**Джерело:** "Нова Ера Обчислювальної Свободи" — Винахід 2 (Manifold Core)

---

## 1. Призначення

CSR SpMV Engine реалізує другий винахід з документу "Нова Ера Обчислювальної Свободи":
трансформація O(n²) щільної архітектури → O(V+E) розріджена парадигма.

| Компонент | Модуль | Складність | Призначення |
|-----------|--------|------------|-------------|
| **CSRQMatrix** | `core/csr_qubo.py` | O(V+E) | CSR формат QUBO + SpMV оператор |
| **AmplitudeVariableSelector** | `core/amplitude_variable_selector.py` | O(n) | Двоетапний Grover відбір змінних |
| **ThetaLUT** | `core/theta_lut.py` | O(1) | LUT прискорення asin/theta/amplitude |

**Ключові досягнення:**
- Gradient: O(V+E) замість O(n²) — 4.1× прискорення на MIS (sparse)
- Energy: O(nnz) замість O(n²) — 5.7× прискорення на MIS (sparse)
- flip_delta: O(degree(i)) з контигуентним доступом до пам'яті
- PageRank diffusion: O(k × (V+E)) для визначення "важливості" змінних
- Кристалізація Мортоном: A' = PAP^T зберігає власні значення, покращує locality

---

## 2. Математичний фундамент

### 2.1 CSR Формат (Compressed Sparse Row)

QUBO матриця Q ∈ R^{n×n} зберігається у CSR форматі:

```
row_ptrs[i]..row_ptrs[i+1]  → діапазон off-diagonal елементів рядка i
col_indices[k]               → індекс стовпця k-го ненульового елемента
edge_weights[k]              → вага k-го ненульового елемента
diag[i]                      → діагональний елемент Q[i][i]
morton_keys[i]               → Morton Z-order ключ для кристалізації
```

**CSR Інваріант:** `col_indices[row_ptrs[i]..row_ptrs[i+1]]` відсортовані за зростанням.

### 2.2 SpMV Оператор (Sparse Matrix-Vector Multiply)

Градієнт ∇E(x) обчислюється через SpMV:

```
y[i] = diag[i] * x[i] + Σ_{j ∈ neighbors(i)} (Q[i][j] + Q[j][i]) * x[j]
```

Складність: O(V + E) замість O(n²) для dense.

### 2.3 Morton Кристалізація (Z-Order Curve)

Similarity transform A' = PAP^T де P — перестановка за Morton ключами:

1. Обчислити morton_key[i] = interleave(row_i, col_i) для структурних координат
2. Відсортувати змінні за Morton keys: O(V log V)
3. Перемапити col_indices: O(E)
4. Відновити CSR інваріант: O(E log d_max)

**Результат:** кешлайни завантажують цілі просторові сусідства → менше cache misses.

### 2.4 Iterative Diff (PageRank Diffusion)

```
scores_{k+1} = damping × A_norm × scores_k + (1 - damping) / n
```

Де A_norm — нормалізована CSR матриця. Ітерації до збіжності: ||scores_{k+1} - scores_k||_∞ < tol.

Складність: O(k × (V + E)), де k — кількість ітерацій (зазвичай k < 20).

### 2.5 Двоетапна амплітудна модель (Invention 1 + 2 Fusion)

**Етап 1 (Пошук):** P_i = cos²(2ε_i · θ_i) для кожного flip-кандидата

```
delta_i → N_eff_i = f(|delta_i|, n) → θ_i = arcsin(1/√N_eff_i)
k*_i = ⌊π/(4θ_i) - 0.5⌉ → ε_i = k*_i - (π/(4θ_i) - 0.5)
P_i = cos²(2ε_i · θ_i)
```

**Етап 2 (Ідентифікація):** j = argmax P_i → flip variable j

**Формула мосту:** Δ_opt = π/(4θ_j) - ⌊π/(4θ_j)⌉

---

## 3. Архітектура

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                    CSR SpMV ENGINE (Invention 2)                             │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                     CSRQMatrix (core/csr_qubo.py)                    │   │
│  │                                                                     │   │
│  │  row_ptrs: array('I')     col_indices: array('I')                   │   │
│  │  edge_weights: array('d')  diag: array('d')                         │   │
│  │  morton_keys: array('Q')   n: int, nnz: int                         │   │
│  │                                                                     │   │
│  │  Methods:                                                           │   │
│  │    from_dense(Q, n) → CSRQMatrix                                    │   │
│  │    from_sparse(SparseQMatrix) → CSRQMatrix                          │   │
│  │    spmv(x) → y           [O(V+E)]                                   │   │
│  │    gradient_spmv(x) → g  [O(V+E)]                                   │   │
│  │    compute_energy_csr(x) → E  [O(nnz)]                              │   │
│  │    flip_delta_csr(x, i) → dE  [O(degree(i))]                        │   │
│  │    swap_delta_csr(x, i, j) → dE [O(deg(i)+deg(j))]                  │   │
│  │    crystallize()          [O(E log d_max)]                           │   │
│  │    iterative_diff(scores) → importance [O(k(V+E))]                   │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
│  ┌──────────────────────────────┐  ┌──────────────────────────────────┐   │
│  │ AmplitudeVariableSelector    │  │ ThetaLUT (core/theta_lut.py)     │   │
│  │ (core/amplitude_variable_    │  │                                  │   │
│  │  selector.py)                │  │ ASIN_LUT[65536]: O(1) asin       │   │
│  │                              │  │ _theta_cache: Dict[int, float]   │   │
│  │ select_best_flip(deltas)     │  │                                  │   │
│  │ select_top_k(deltas, k)      │  │ fast_asin(x) → float            │   │
│  │ compute_amplitude(delta)     │  │ cached_theta_lut(N) → float     │   │
│  │ bridge_formula(delta)        │  │ compute_amplitude_lut(N) → P    │   │
│  └──────────────────────────────┘  └──────────────────────────────────┘   │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                    INTEGRATION LAYER                                 │   │
│  │                                                                     │   │
│  │  core/qubo_ops.py: Triple-dispatch                                  │   │
│  │    hasattr(Q, 'row_ptrs') → CSR path                               │   │
│  │    hasattr(Q, 'adj')      → SparseQMatrix path                     │   │
│  │    else                   → Dense path                              │   │
│  │                                                                     │   │
│  │  core/alo_enhanced.py: CSR gradient (use_csr=True)                  │   │
│  │  core/omega_solver.py: CSR pipeline + PageRank refinement           │   │
│  │  core/omega_ultimate.py: Amplitude-weighted ensemble selection      │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 4. API Reference

### 4.1 CSRQMatrix

```python
from core.csr_qubo import CSRQMatrix

# Побудова з dense матриці
csr = CSRQMatrix.from_dense(Q, n)  # Q: List[List[float]], n: int

# Побудова з SparseQMatrix
csr = CSRQMatrix.from_sparse(sparse_q)

# SpMV оператор y = (Q + Q^T) × x
gradient = csr.gradient_spmv(x)  # x: List[float] → List[float]

# Обчислення енергії
energy = csr.compute_energy_csr(x)  # x: List[int] → float

# Flip delta (O(degree))
delta = csr.flip_delta_csr(x, idx)  # x: List[int], idx: int → float

# Swap delta (O(degree(i) + degree(j)))
delta = csr.swap_delta_csr(x, i, j)  # x: List[int], i,j: int → float

# Morton кристалізація
csr.crystallize()  # In-place reordering

# PageRank diffusion
importance = csr.iterative_diff(scores, damping=0.85, max_iter=20, tol=1e-6)

# Утиліти
csr.n          # Кількість змінних
csr.nnz        # Кількість ненульових елементів (off-diagonal)
csr.sparsity() # Частка нульових елементів
csr.degree(i)  # Ступінь вершини i
```

### 4.2 AmplitudeVariableSelector

```python
from core.amplitude_variable_selector import AmplitudeVariableSelector

selector = AmplitudeVariableSelector(n, scale=10.0)

# Обчислити амплітуду для одного delta
P = selector.compute_amplitude(delta)

# Обчислити амплітуди для всіх deltas
amplitudes = selector.compute_amplitudes_batch(deltas)

# Вибрати найкращий flip (argmax P серед delta < 0)
best_idx = selector.select_best_flip(deltas)  # -1 якщо немає покращення

# Вибрати top-k кандидатів
top_k = selector.select_top_k(deltas, k=5)  # List[Tuple[int, float]]

# Формула мосту
bridge = selector.bridge_formula(delta)  # Optional[float]

# Скинути кеш
selector.reset_cache()
```

### 4.3 ThetaLUT

```python
from core.theta_lut import (
    fast_asin,           # O(1) asin через LUT інтерполяцію
    cached_theta_lut,    # Мемоізований theta(N)
    compute_amplitude_lut,  # Повна формула P = cos²(2εθ) через LUT
    precompute_range,    # Попереднє заповнення кешу
    ASIN_LUT_SIZE,       # 65536 entries
    FRAC_PI_4,           # π/4 константа
)

# O(1) asin
result = fast_asin(0.5)  # ≈ 0.5236 (max error < 1e-4)

# Кешований theta
theta = cached_theta_lut(100)  # arcsin(1/√100)

# Повна амплітуда через LUT
P = compute_amplitude_lut(N_eff=100)  # cos²(2ε·θ)

# Попереднє заповнення кешу (warming)
added = precompute_range(1, 1000)  # Кешувати theta для N=1..1000
```

---

## 5. Інтеграція в Pipeline

### 5.1 OmegaSolver (6-Phase Pipeline з CSR)

```python
# Phase 0: Build CSR
csr = CSRQMatrix.from_dense(Q, n)  # Одноразова побудова

# Phase 2: Incremental Refinement з CSR flip_delta
Q_phase2 = csr if csr is not None else Q
best_x, best_energy, passes = solver._incremental_refinement(Q_phase2, n, x, passes)

# Phase 3: PageRank refinement для HARD задач
if csr is not None and embedding.difficulty_index > 0.5:
    best_x, best_energy, extra = solver._pagerank_refinement(csr, n, x, energy, passes)
```

### 5.2 EnhancedALO (CSR Gradient)

```python
# Config
config = EnhancedLandscapeConfig(use_csr=True)

# Автоматичне використання CSR gradient:
landscape = EnhancedAmplitudeLandscape(Q, n, config)
# Внутрішньо: self._csr = CSRQMatrix.from_dense(Q, n)
# gradient_spmv(x) замість O(n²) dense gradient
```

### 5.3 Triple-Dispatch (core/qubo_ops.py)

```python
from core.qubo_ops import compute_energy, flip_delta, swap_delta

# Автоматичне визначення формату:
# 1. hasattr(Q, 'row_ptrs') → CSR path (O(nnz), O(degree))
# 2. hasattr(Q, 'adj')      → SparseQMatrix path (O(degree))
# 3. else                   → Dense path (O(n²), O(n))
```

### 5.4 OmegaUltimate (Amplitude-Weighted Selection)

```python
# Adaptive budget з LUT:
from core.theta_lut import compute_amplitude_lut

# Для кожного кандидата-солвера:
N_eff = max(1, min(int(ceil(10.0 * abs(energy) + n)), 10**18))
P = compute_amplitude_lut(N_eff)
score = P * 1000.0 - energy  # Амплітудно-зважений score
```

---

## 6. Тести та Інваріанти

### 6.1 Інваріанти

| ID | Інваріант | Верифікація |
|----|-----------|-------------|
| **I1** | compute_energy_csr(x) == compute_energy(Q_dense, x, n) | Бітова ідентичність для all x |
| **I2** | spmv(x) == dense_matmul((Q+Q^T), x) | Числова рівність (atol=1e-10) |
| **I3** | energy_before_crystallize == energy_after | Для довільного x |
| **I4** | crystallize() preserves nnz | Ненульові елементи не втрачаються |
| **I5** | col_indices sorted within each row | CSR structural invariant |
| **I6** | select_best_flip вибирає найбільш негативний delta | Детерміністичний вибір |

### 6.2 Test Coverage

| Тестовий файл | Тести | Статус |
|---------------|-------|--------|
| `tests/unit/test_csr_qubo.py` | 32 | ✅ PASS |
| `tests/unit/test_amplitude_selector.py` | 17 | ✅ PASS |

### 6.3 Запуск тестів

```bash
# CSR Engine тести
python -m pytest tests/unit/test_csr_qubo.py -v

# Amplitude Selector тести
python -m pytest tests/unit/test_amplitude_selector.py -v

# Повна інтеграція (включає CSR в pipeline)
python -m pytest tests/unit/test_omega_solver.py tests/unit/test_alo_enhanced.py -v
```

---

## 7. Benchmark Results

### 7.1 CSR vs Dense (Intel i5-13420H, 16 GB DDR5)

**MIS (very sparse, density ~0.03):**

| n | Gradient (Dense→CSR) | Energy (Dense→CSR) |
|---|---------------------|-------------------|
| 50 | 1.1ms → 0.6ms (2.0×) | 0.2ms → 0.1ms (2.6×) |
| 100 | 4.6ms → 1.5ms (3.0×) | 1.1ms → 0.3ms (4.1×) |
| 200 | 20.5ms → 6.6ms (3.1×) | 4.9ms → 0.9ms (5.4×) |
| 500 | 148.6ms → 36.5ms (4.1×) | 35.3ms → 6.2ms (5.7×) |

**MaxCut (sparse, density ~0.1):**

| n | Gradient (Dense→CSR) | Energy (Dense→CSR) |
|---|---------------------|-------------------|
| 200 | 20.7ms → 18.1ms (1.1×) | 5.2ms → 2.5ms (2.1×) |
| 500 | 136.2ms → 114.4ms (1.2×) | 38.5ms → 16.2ms (2.4×) |

**Random QUBO (dense, density ~0.8):** CSR не дає прискорення на dense задачах (очікувана поведінка — автоматичний fallback рекомендований).

### 7.2 LUT Acceleration

| Операція | math.asin | fast_asin (LUT) |
|----------|-----------|-----------------|
| 100K calls | 4.1ms | 24.7ms |

**Примітка:** Python LUT повільніший за C-реалізацію math.asin. LUT призначений для середовищ без C math library або для batch operations у Rust/WASM.

### 7.3 Amplitude Selector Performance

| n | select_best_flip × 100 | Per call |
|---|------------------------|----------|
| 100 | 3.8ms | 38μs |
| 500 | 21.9ms | 219μs |
| 1000 | 42.2ms | 422μs |

### 7.4 Theta Cache

Precomputation N=1..1000: **0.6ms** (1000 theta values cached).

---

## 8. Конфігурація

### 8.1 OmegaConfig

```python
@dataclass(frozen=True)
class OmegaConfig:
    use_csr: bool = True  # Увімкнути CSR SpMV (Invention 2)
    # ... інші параметри
```

### 8.2 EnhancedLandscapeConfig

```python
@dataclass
class EnhancedLandscapeConfig:
    use_csr: bool = True  # Увімкнути CSR gradient
    # ... інші параметри
```

### 8.3 Рекомендації щодо використання

| Тип задачі | Sparsity | CSR? | Очікуване прискорення |
|------------|----------|------|----------------------|
| MIS (sparse graph) | > 0.95 | **Так** | 4-6× |
| MaxCut (sparse) | > 0.85 | **Так** | 1.5-2.5× |
| Dense Random QUBO | < 0.30 | Ні (fallback) | 0.2-0.3× (повільніший) |
| Steiner Tree | > 0.90 | **Так** | 3-5× |
| QAP (повна) | < 0.10 | Ні | Без ефекту |

---

## 9. Обмеження та Ризики

| Обмеження | Мітигація |
|-----------|-----------|
| Dense задачі (sparsity < 0.3) повільніші з CSR | Автоматичний fallback через triple-dispatch |
| Кристалізація permutes ordering | Не використовується автоматично в pipeline; доступна для explicit use |
| Python array overhead для CSR | numpy arrays для внутрішніх структур |
| LUT asin повільніший за C math.asin | Призначений для Rust/WASM environments |
| PageRank refinement тільки для HARD задач | difficulty_index > 0.5 threshold |

---

## 10. Файлова структура

```
core/
  csr_qubo.py                     ← CSR QUBO Engine (628 рядків)
  amplitude_variable_selector.py  ← Two-Stage Grover Selection (262 рядки)
  theta_lut.py                    ← LUT Acceleration (232 рядки)
  qubo_ops.py                     ← Triple-dispatch (CSR + Sparse + Dense)
  alo_enhanced.py                 ← CSR gradient integration
  omega_solver.py                 ← CSR pipeline + PageRank refinement
  omega_ultimate.py               ← Amplitude-weighted ensemble

tests/unit/
  test_csr_qubo.py                ← 32 тести CSR інваріантів
  test_amplitude_selector.py      ← 17 тестів Two-Stage selection

experiments/
  csr_spmv_benchmark.py           ← Performance benchmark (Dense vs CSR)
```

---

## 11. Відтворюваність

```bash
# CSR Engine тести
python -m pytest tests/unit/test_csr_qubo.py -v

# Amplitude Selector тести
python -m pytest tests/unit/test_amplitude_selector.py -v

# Benchmark (Dense vs CSR)
python -X utf8 experiments/csr_spmv_benchmark.py

# Повний pipeline з CSR (includes omega_solver, alo_enhanced)
python -m pytest tests/unit/test_omega_solver.py tests/unit/test_alo_enhanced.py -v
```

---

## 12. Джерела

| Компонент | Джерело |
|-----------|---------|
| CSR формат | "Нова Ера Обчислювальної Свободи" — Винахід 2 (ManifoldArena) |
| Morton Z-order | Morton (1966), "A computer oriented geodetic data base" |
| PageRank | Brin & Page (1998), "The anatomy of a large-scale hypertextual web search engine" |
| Two-Stage Grover | Оновлення січня 2026: P_i = cos²(2ε_i·θ_i) двоетапна модель |
| LUT Acceleration | Винахід 1 (Omega Core): O(1) theta через таблицю 65536 entries |
| SpMV | Davis (2006), "Direct Methods for Sparse Linear Systems" |

---

**Це не оптимізація. Це обчислення істини на рівні пам'яті.**

*— Винахід 2: Manifold Core, O(V+E) парадигма*
